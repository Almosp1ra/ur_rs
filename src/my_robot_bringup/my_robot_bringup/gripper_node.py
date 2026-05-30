import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from .gripper_controller import ChangingTekGripper # 把你的原文件放在同级目录

class GripperNode(Node):
    def __init__(self):
        super().__init__('gripper_node')
        
        # 初始化硬件
        try:
            self.gripper = ChangingTekGripper(port='/dev/ttyUSB0') # Ubuntu下通常是ttyUSB
            self.get_logger().info("夹爪初始化成功")
        except Exception as e:
            self.get_logger().error(f"夹爪初始化失败: {e}")

        # 创建订阅者：接收主控节点的命令
        self.subscription = self.create_subscription(
            String,
            'gripper_cmd',
            self.cmd_callback,
            10)
            
        # 记录夹爪当前状态以避免重复发送相同指令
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