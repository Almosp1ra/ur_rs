"""接收 ROS 2 夹爪指令并控制 Modbus RTU 夹爪"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from .gripper_controller import ChangingTekGripper

class GripperNode(Node):
    def __init__(self):
        super().__init__('gripper_node')
        
        # 初始化 Modbus RTU 夹爪
        try:
            self.gripper = ChangingTekGripper(port='/dev/ttyUSB0')
            self.get_logger().info("夹爪初始化成功")
        except Exception as e:
            self.get_logger().error(f"夹爪初始化失败: {e}")

        # 接收键盘控制节点或轨迹复现节点发布的夹爪指令
        self.subscription = self.create_subscription(
            String,
            'gripper_cmd',
            self.cmd_callback,
            10)
            
        # 缓存当前指令，避免向夹爪重复发送相同命令
        self.last_command = None

    def cmd_callback(self, msg):
        command = msg.data
        if command == self.last_command:
            return
            
        if command == 'open':
            self.gripper.move(6000)
            self.last_command = 'open'
            self.get_logger().info("执行: 张开夹爪")
        elif command == 'close':
            self.gripper.move(9000)
            self.last_command = 'close'
            self.get_logger().info("执行: 闭合夹爪")

def main(args=None):
    rclpy.init(args=args)
    node = GripperNode()
    rclpy.spin(node)
    node.destroy_node()
        
    if rclpy.ok():
        rclpy.shutdown()

if __name__ == '__main__':
    main()