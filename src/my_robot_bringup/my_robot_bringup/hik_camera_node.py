"""USB 彩色相机 (UVC / V4L2) 采集节点。

排查结论:
  接入的相机 (lsusb: `2bdf:02a5 ... 2K USB Camera`) 是一台标准 UVC 摄像头，
  这也是它能被 cheese 直接打开的原因；它并不是 HIKROBOT/GenICam 机器视觉相机，
  因此海康 MVS SDK 无法枚举到它。
  这里改用 OpenCV 的 V4L2 后端直接从 /dev/video* 取流，并以 sensor_msgs/Image
  (bgr8) 发布到原话题 /hikvision/color/image_raw，供 rosbag 记录。

外部依赖:
  - OpenCV (Python): `pip install opencv-python` 或 `sudo apt install python3-opencv`
  - v4l-utils (用于查设备): `sudo apt install v4l-utils`
"""

import glob
import os

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Header

import cv2


def _find_device_by_name(name_substr: str) -> str:
    """扫描 /sys/class/video4linux/*/name，按名称子串匹配出 /dev/videoX。

    虚拟机里同时存在两台 RealSense，会占用多个 /dev/video* 节点，
    因此优先按相机名称('2K USB Camera') 自动定位，避免选错设备。
    """
    if not name_substr:
        return ""
    for name_path in sorted(glob.glob('/sys/class/video4linux/video*/name')):
        try:
            with open(name_path, 'r') as fh:
                dev_name = fh.read().strip()
        except OSError:
            continue
        if name_substr.lower() in dev_name.lower():
            video_node = os.path.basename(os.path.dirname(name_path))  # e.g. video2
            return os.path.join('/dev', video_node)
    return ""


class HikCameraNode(Node):
    def __init__(self):
        super().__init__('hik_camera_node')

        # 可配置参数
        self.declare_parameter('device_name', '2K USB Camera')  # 按名称自动定位
        self.declare_parameter('video_device', '')              # 显式指定 /dev/videoX (优先级最高)
        self.declare_parameter('device_index', -1)              # 退而求其次: OpenCV 索引
        self.declare_parameter('frame_id', 'hik_camera_color_optical_frame')
        self.declare_parameter('width', 640)                   # <=0 表示不设置, 用相机默认
        self.declare_parameter('height', 480)
        self.declare_parameter('fps', 15.0)
        self.declare_parameter('fourcc', 'MJPG')                # 高分辨率走 MJPG, 留空则不设置
        self.declare_parameter('topic', '/hikvision/color/image_raw')

        self.frame_id = self.get_parameter('frame_id').value
        topic = self.get_parameter('topic').value

        # 解析采集设备: 显式路径 > 名称匹配 > OpenCV 索引
        video_device = str(self.get_parameter('video_device').value or '')
        if not video_device:
            video_device = _find_device_by_name(
                str(self.get_parameter('device_name').value or ''))

        index = int(self.get_parameter('device_index').value)
        if video_device:
            self.get_logger().info(f"使用视频设备: {video_device}")
            self.cap = cv2.VideoCapture(video_device, cv2.CAP_V4L2)
        elif index >= 0:
            self.get_logger().info(f"使用 OpenCV 设备索引: {index}")
            self.cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
        else:
            raise RuntimeError(
                "未能定位 USB 相机: 请用 `v4l2-ctl --list-devices` 查看后，"
                "通过参数 video_device(如 /dev/video2) 或 device_index 指定，"
                "或确认 device_name 子串匹配正确。")

        if not self.cap.isOpened():
            raise RuntimeError("打开 USB 相机失败，请检查设备路径与权限(video 组)。")

        # 配置采集格式
        fourcc = str(self.get_parameter('fourcc').value or '')
        if fourcc:
            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fourcc))
        width = int(self.get_parameter('width').value)
        height = int(self.get_parameter('height').value)
        if width > 0:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        if height > 0:
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        fps = float(self.get_parameter('fps').value)
        if fps > 0:
            self.cap.set(cv2.CAP_PROP_FPS, fps)

        actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        actual_fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.get_logger().info(
            f"实际采集分辨率: {actual_w}x{actual_h} @ {actual_fps:.1f}fps")

        self.publisher_ = self.create_publisher(Image, topic, 10)

        period = 1.0 / fps if fps > 0 else 0.033
        self.timer = self.create_timer(period, self.grab_and_publish)
        self.get_logger().info(f"USB 相机采集节点已启动，发布话题: {topic}")

    def grab_and_publish(self):
        ok, frame = self.cap.read()
        if not ok or frame is None:
            self.get_logger().warn("读取相机帧失败", throttle_duration_sec=5.0)
            return

        height, width = frame.shape[0], frame.shape[1]
        msg = Image()
        msg.header = Header()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.height = height
        msg.width = width
        # OpenCV 默认输出 BGR，直接用 bgr8 编码，避免额外转换
        msg.encoding = 'bgr8'
        msg.is_bigendian = 0
        msg.step = width * 3
        msg.data = frame.tobytes()
        self.publisher_.publish(msg)

    def destroy_node(self):
        try:
            if self.cap is not None:
                self.cap.release()
        except Exception as exc:
            self.get_logger().warn(f"释放相机时出错: {exc}")
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = HikCameraNode()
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
