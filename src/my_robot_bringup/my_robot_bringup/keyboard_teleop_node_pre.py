import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from pynput import keyboard

class KeyboardTeleopNode(Node):
    def __init__(self):
        super().__init__('keyboard_teleop_node')
        
        # 创建发布者：往硬件节点发送指令
        self.publisher_ = self.create_publisher(String, 'gripper_cmd', 10)
        self.get_logger().info("[控制说明] 按 'o' 打开夹爪，按 'c' 关闭夹爪。")
        
        # 启动键盘监听
        self.listener = keyboard.Listener(on_press=self.on_press)
        self.listener.start()

    def on_press(self, key):
        try:
            msg = String()
            if key.char == 'o':
                msg.data = 'open'
                self.publisher_.publish(msg)
                self.get_logger().info("发送夹爪指令: open")
            elif key.char == 'c':
                msg.data = 'close'
                self.publisher_.publish(msg)
                self.get_logger().info("发送夹爪指令: close")
        except AttributeError:
            pass

    def destroy_node(self):
        self.listener.stop()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = KeyboardTeleopNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()