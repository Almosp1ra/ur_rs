"""通过终端按键向 ``/gripper_cmd`` 话题发布夹爪控制指令"""

import sys
import tty
import termios
import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class KeyboardTeleopNode(Node):
    def __init__(self):
        super().__init__('keyboard_teleop_node')
        self.publisher_ = self.create_publisher(String, 'gripper_cmd', 10)
        self.get_logger().info(
            "\n-----------------------------\n"
            "  按 'o' 打开夹爪\n"
            "  按 'c' 关闭夹爪\n"
            "  按 'q' 或 Ctrl+C 退出\n"
            "-----------------------------"
        )

    def run(self):
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            while rclpy.ok():
                ch = sys.stdin.read(1)
                msg = String()
                if ch == 'o':
                    msg.data = 'open'
                    self.publisher_.publish(msg)
                    self.get_logger().info("发送夹爪指令: open")
                elif ch == 'c':
                    msg.data = 'close'
                    self.publisher_.publish(msg)
                    self.get_logger().info("发送夹爪指令: close")
                elif ch in ('q', '\x03'):  # q 或 Ctrl+C
                    break
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def main(args=None):
    rclpy.init(args=args)
    node = KeyboardTeleopNode()
    try:
        node.run()
    except Exception as e:
        node.get_logger().error(f"错误: {e}")
    finally:
        node.destroy_node()
        
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
