import os
import csv
import time
import threading

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray, String
import rtde_control, rtde_receive

from .async_csv_writer import AsyncCSVWriter


class URDriverNode(Node):
    """UR10 驱动节点，支持两种工作模式：

    - mode = 'record'：开启示教模式 (Freedrive)，人工拖动机械臂，
      以 125Hz 把关节轨迹与夹爪开合指令记录到一个轨迹 CSV 中。
      夹爪指令来自订阅的 /gripper_cmd（键盘遥操作节点发布）。

    - mode = 'replay'：读取上一遍录制的轨迹 CSV，先 moveJ 到起点，
      再用 servoJ 流式复现关节轨迹，并在记录的时刻通过发布 /gripper_cmd
      让 gripper_node 复现夹爪动作。复现的同时仍发布机械臂状态，
      供 rosbag 与其它传感器话题一起记录。
    """

    def __init__(self):
        super().__init__('ur_driver_node')

        # ---- 参数 ----
        self.declare_parameter('mode', 'record')             # 'record' 或 'replay'
        self.declare_parameter('robot_ip', '192.168.192.200')
        self.declare_parameter('trajectory_file', 'experiment_data/trajectory.csv')
        self.declare_parameter('replay_start_delay', 3.0)    # 复现前等待 rosbag/传感器就绪的秒数

        self.mode = self.get_parameter('mode').get_parameter_value().string_value
        ip_address = self.get_parameter('robot_ip').get_parameter_value().string_value
        self.trajectory_file = self.get_parameter('trajectory_file').get_parameter_value().string_value
        self.replay_start_delay = self.get_parameter('replay_start_delay').get_parameter_value().double_value

        self.rtde_r = rtde_receive.RTDEReceiveInterface(ip_address)
        self.rtde_c = rtde_control.RTDEControlInterface(ip_address)

        # 发布者：机械臂实时状态 (两种模式都发布，供 rosbag 记录 / 监控)
        self.state_pub = self.create_publisher(JointState, 'ur_joint_states', 10)
        self.force_pub = self.create_publisher(Float64MultiArray, 'ur_tcp_force', 10)
        # 机械臂内部 TCP 位姿 (基座坐标系下的笛卡尔位姿)
        self.tcp_pose_pub = self.create_publisher(Float64MultiArray, 'ur_tcp_pose', 10)

        if self.mode == 'replay':
            self._init_replay()
        else:
            self._init_record()

        # 定时器：125Hz 采集并发布状态
        self.timer = self.create_timer(0.008, self.publish_state)

        self.get_logger().info(f"UR10 驱动节点已启动 (模式: {self.mode})")

    # ------------------------------------------------------------------
    # 录制模式
    # ------------------------------------------------------------------
    def _init_record(self):
        # 订阅夹爪指令，把当前开合状态记录进轨迹文件
        self._last_gripper_command = 'open'
        self.gripper_sub = self.create_subscription(
            String, 'gripper_cmd', self._gripper_cmd_cb, 10)

        # 准备轨迹 CSV (异步写入，避免磁盘 I/O 阻塞采集周期)
        out_dir = os.path.dirname(self.trajectory_file)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        header = ['timestamp', 'q0', 'q1', 'q2', 'q3', 'q4', 'q5', 'gripper_command']
        self._traj_writer = AsyncCSVWriter(self.trajectory_file, header)

        # 开启示教模式 (Freedrive)
        self.rtde_c.teachMode()
        self.get_logger().info(
            f"示教模式已开启，可拖动机械臂录制轨迹 -> {self.trajectory_file}")

    def _gripper_cmd_cb(self, msg):
        if msg.data in ('open', 'close'):
            self._last_gripper_command = msg.data

    # ------------------------------------------------------------------
    # 复现模式
    # ------------------------------------------------------------------
    def _init_replay(self):
        # 发布夹爪指令，由 gripper_node 执行 (并被 rosbag 记录)
        self.gripper_pub = self.create_publisher(String, 'gripper_cmd', 10)

        self._trajectory = self._load_trajectory(self.trajectory_file)
        if not self._trajectory:
            raise RuntimeError(f"轨迹文件为空或不存在: {self.trajectory_file}")

        self._replay_thread = threading.Thread(target=self._replay_loop, daemon=True)
        # 延迟启动复现，给 rosbag 与各传感器节点留出就绪时间
        self._start_timer = self.create_timer(
            max(0.1, self.replay_start_delay), self._start_replay_once)
        self.get_logger().info(
            f"复现模式：已加载 {len(self._trajectory)} 个轨迹点，"
            f"{self.replay_start_delay:.1f}s 后开始复现 <- {self.trajectory_file}")

    def _start_replay_once(self):
        self._start_timer.cancel()
        if not self._replay_thread.is_alive():
            self._replay_thread.start()

    def _load_trajectory(self, filename):
        data = []
        try:
            with open(filename, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(row)
        except Exception as e:
            self.get_logger().error(f"读取轨迹文件失败: {e}")
        return data

    def _publish_gripper(self, command):
        msg = String()
        msg.data = command
        self.gripper_pub.publish(msg)
        self.get_logger().info(f"复现夹爪指令: {command}")

    def _replay_loop(self):
        data = self._trajectory
        timestamps = [float(r['timestamp']) for r in data]
        first_q = [float(data[0][f'q{i}']) for i in range(6)]

        # 1. 移动到起始关节角
        self.get_logger().info("正在移动到轨迹起始点...")
        self.rtde_c.moveJ(first_q, 0.5, 0.5)

        # 2. 设置起始夹爪状态
        last_gripper_command = data[0].get('gripper_command', '')
        if last_gripper_command in ('open', 'close'):
            self._publish_gripper(last_gripper_command)
        time.sleep(1.0)

        # 3. servoJ 流式复现
        self.get_logger().info("开始轨迹复现...")
        try:
            for idx, row in enumerate(data):
                if not rclpy.ok():
                    break
                t_start = self.rtde_c.initPeriod()

                q_target = [float(row[f'q{i}']) for i in range(6)]
                gripper_command = row.get('gripper_command', '')

                if idx == 0:
                    servo_dt = 0.008
                else:
                    servo_dt = timestamps[idx] - timestamps[idx - 1]
                    servo_dt = max(0.008, min(0.2, servo_dt))

                self.rtde_c.servoJ(q_target, 0, 0, servo_dt, 0.1, 400)

                # 夹爪在状态发生变化时复现
                if gripper_command in ('open', 'close') and gripper_command != last_gripper_command:
                    self._publish_gripper(gripper_command)
                    last_gripper_command = gripper_command

                self.rtde_c.waitPeriod(t_start)
        except Exception as e:
            self.get_logger().error(f"复现中断: {e}")
        finally:
            self.rtde_c.servoStop()
            self.get_logger().info("轨迹复现完成 (可 Ctrl+C 结束本遍采集)")

    # ------------------------------------------------------------------
    # 通用：状态发布 (+ 录制模式下写轨迹)
    # ------------------------------------------------------------------
    def publish_state(self):
        now = self.get_clock().now().to_msg()

        # 发布关节状态
        q = self.rtde_r.getActualQ()
        joint_msg = JointState()
        joint_msg.header.stamp = now
        joint_msg.position = q
        joint_msg.effort = self.rtde_r.getActualCurrent()
        self.state_pub.publish(joint_msg)

        # 发布末端力/力矩
        force_msg = Float64MultiArray()
        force_msg.data = self.rtde_r.getActualTCPForce()
        self.force_pub.publish(force_msg)

        # 发布机械臂内部 TCP 位姿 [x, y, z, rx, ry, rz]
        # x/y/z 为基座坐标系下的位置 (米)，rx/ry/rz 为旋转矢量 (axis-angle, 弧度)。
        tcp_pose_msg = Float64MultiArray()
        tcp_pose_msg.data = self.rtde_r.getActualTCPPose()
        self.tcp_pose_pub.publish(tcp_pose_msg)

        # 录制模式：把关节轨迹 + 夹爪指令写入 CSV
        if self.mode == 'record':
            t = self.rtde_r.getTimestamp()
            row = [t] + list(q) + [self._last_gripper_command]
            self._traj_writer.write_row(row)

    def destroy_node(self):
        try:
            if self.mode == 'record':
                self.get_logger().info("正在退出示教模式...")
                self.rtde_c.endTeachMode()
                if hasattr(self, '_traj_writer'):
                    self._traj_writer.stop()
            elif self.mode == 'replay':
                self.rtde_c.servoStop()
        except Exception as e:
            self.get_logger().error(f"节点清理时出错: {e}")
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = URDriverNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
