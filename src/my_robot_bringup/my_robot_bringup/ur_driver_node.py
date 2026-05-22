import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray
import rtde_control, rtde_receive
import time

class URDriverNode(Node):
    def __init__(self):
        super().__init__('ur_driver_node')
        
        ip_address = "192.168.192.200"
        self.rtde_r = rtde_receive.RTDEReceiveInterface(ip_address)
        self.rtde_c = rtde_control.RTDEControlInterface(ip_address)
        
        # 发布者：发布机械臂实时状态 (供 rosbag 记录)
        self.state_pub = self.create_publisher(JointState, 'ur_joint_states', 10)
        self.force_pub = self.create_publisher(Float64MultiArray, 'ur_tcp_force', 10)
        
        # 订阅者：接收主控节点发来的目标关节角
        # self.cmd_sub = self.create_subscription(
        #     Float64MultiArray, 
        #     'ur_cmd_joints', 
        #     self.cmd_callback, 
        #     10)

        # 开启示教模式 (Freedrive)
        self.rtde_c.teachMode()
        self.get_logger().info("UR10 示教模式已开启，你可以拖动机械臂了！")

        # 定时器：125Hz 采集并发布数据
        self.timer = self.create_timer(0.008, self.publish_state)
        
        self.get_logger().info("UR10 驱动节点已启动")

    def publish_state(self):
        now = self.get_clock().now().to_msg()
        
        # 发布关节状态
        joint_msg = JointState()
        joint_msg.header.stamp = now
        joint_msg.position = self.rtde_r.getActualQ()
        joint_msg.effort = self.rtde_r.getActualCurrent()
        self.state_pub.publish(joint_msg)
        
        # 发布末端力矩
        force_msg = Float64MultiArray()
        force_msg.data = self.rtde_r.getActualTCPForce()
        self.force_pub.publish(force_msg)

    # def cmd_callback(self, msg):
    #     # 接收到目标点后，执行一次 servoJ。
    #     # 注意：实际生产中对于高频 servoJ，建议在驱动节点内部维持一个平滑队列，这里为保持与你原逻辑一致做极简处理。
    #     q_target = msg.data
    #     self.rtde_c.servoJ(q_target, 0, 0, 0.008, 0.1, 400)

    def destroy_node(self):
        # 节点关闭时，安全退出示教模式
        self.get_logger().info("正在退出示教模式...")
        self.rtde_c.endTeachMode()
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
        rclpy.shutdown()

if __name__ == '__main__':
    main()