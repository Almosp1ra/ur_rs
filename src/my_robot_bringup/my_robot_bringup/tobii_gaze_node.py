"""Tobii Eye Tracker 5 注视数据采集节点 (UDP 接收端)。

排查结论:
  Tobii Eye Tracker 5 是消费级设备，没有可用的 Linux SDK，
  也不被 Tobii Pro SDK (tobii_research) 支持，无法直接在 Ubuntu 虚拟机里取数。
  其唯一可靠的编程接口是 Windows 上的 Tobii Stream Engine。

因此采用"跨机桥接"架构 (推荐):
  [Windows 宿主机] Tobii 驱动 + Stream Engine 采集 gaze
        --(UDP/JSON)-->  [Ubuntu 虚拟机] 本 ROS2 节点接收并发布
  本节点本身不依赖任何 Tobii 库，只是一个 UDP 服务器，
  解析 JSON 后发布到 /tobii/gaze，从而与具体采集方式解耦。

  Windows 端的发送脚本见: tools/tobii_et5_udp_sender.py

期望接收的 UDP 报文为 JSON，字段如下 (缺省字段按 0 处理):
  {
    "device_time_stamp": <int 微秒, 设备时间戳>,
    "system_time_stamp": <int 微秒, 主机时间戳>,
    "x":     <float 注视点归一化横坐标 0~1>,
    "y":     <float 注视点归一化纵坐标 0~1>,
    "valid": <int 1=有效, 0=无效>
  }

发布话题 /tobii/gaze (std_msgs/Float64MultiArray)，data 为定长 5 元素，
顺序见 LAYOUT 常量。注: 消费级 ET5 仅提供 2D 归一化注视点与有效性，
不提供瞳孔直径/三维眼位等分析级数据。
"""

import json
import socket
import threading

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray, MultiArrayDimension


LAYOUT = ['device_time_stamp', 'system_time_stamp', 'gaze_x', 'gaze_y', 'valid']


class TobiiGazeNode(Node):
    def __init__(self):
        super().__init__('tobii_gaze_node')

        self.declare_parameter('udp_host', '0.0.0.0')  # 绑定地址，0.0.0.0 监听所有网卡
        self.declare_parameter('udp_port', 5005)        # 与 Windows 发送端约定一致
        self.declare_parameter('topic', '/tobii/gaze')

        host = str(self.get_parameter('udp_host').value)
        port = int(self.get_parameter('udp_port').value)
        topic = self.get_parameter('topic').value

        self.publisher_ = self.create_publisher(Float64MultiArray, topic, 50)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((host, port))
        self.sock.settimeout(0.5)

        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._recv_loop, daemon=True)
        self._thread.start()

        self.get_logger().info(
            f"Tobii 注视数据采集节点已启动，UDP 监听 {host}:{port}，发布话题: {topic}")

    @staticmethod
    def _safe(value, default=0.0):
        try:
            if value is None:
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    def _recv_loop(self):
        while not self._stop.is_set() and rclpy.ok():
            try:
                raw, _addr = self.sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break

            try:
                gaze = json.loads(raw.decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                self.get_logger().warn("收到无法解析的 UDP 报文", throttle_duration_sec=5.0)
                continue

            data = [
                self._safe(gaze.get('device_time_stamp')),
                self._safe(gaze.get('system_time_stamp')),
                self._safe(gaze.get('x')),
                self._safe(gaze.get('y')),
                self._safe(gaze.get('valid')),
            ]

            msg = Float64MultiArray()
            dim = MultiArrayDimension()
            dim.label = 'tobii_gaze_fields'
            dim.size = len(data)
            dim.stride = len(data)
            msg.layout.dim = [dim]
            msg.data = data
            self.publisher_.publish(msg)

    def destroy_node(self):
        self._stop.set()
        try:
            self.sock.close()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = TobiiGazeNode()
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
