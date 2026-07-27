import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Float64MultiArray
import csv
import time

class MasterControlNode(Node):
    def __init__(self):
        super().__init__('master_control_node')
        
        # 向机械臂和夹爪节点发布控制指令
        self.ur_cmd_pub = self.create_publisher(Float64MultiArray, 'ur_cmd_joints', 10)
        self.gripper_cmd_pub = self.create_publisher(String, 'gripper_cmd', 10)
        
        self.filename = "record_tipe.csv"  # 待复现的轨迹文件
        self.trajectory_data = self.load_csv()
        self.current_idx = 0
        
        # 等待 ROS 2 发布者与订阅者完成发现
        self.get_logger().info("等待系统初始化...")
        time.sleep(2)
        
        # 以 125 Hz 的频率逐行发布轨迹
        self.timer = self.create_timer(0.008, self.playback_step)
        self.get_logger().info("开始轨迹回放")

    def load_csv(self):
        data = []
        try:
            with open(self.filename, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(row)
        except Exception as e:
            self.get_logger().error(f"读取CSV失败: {e}")
        return data

    def playback_step(self):
        if self.current_idx >= len(self.trajectory_data):
            self.get_logger().info("复现完成")
            self.timer.cancel()
            return
            
        row = self.trajectory_data[self.current_idx]
        
        # 1. 发送机械臂控制指令
        q_target = [float(row[f'q{i}']) for i in range(6)]
        ur_msg = Float64MultiArray()
        ur_msg.data = q_target
        self.ur_cmd_pub.publish(ur_msg)
        
        # 2. 发送夹爪控制指令
        gripper_command = row["gripper_command"]
        if gripper_command in ['open', 'close']:
            grip_msg = String()
            grip_msg.data = gripper_command
            self.gripper_cmd_pub.publish(grip_msg)
            
        self.current_idx += 1

def main(args=None):
    rclpy.init(args=args)
    node = MasterControlNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()