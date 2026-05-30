import rclpy
from rclpy.node import Node
from std_msgs.msg import Int16MultiArray
import sounddevice as sd
import numpy as np

class MicCaptureNode(Node):
    def __init__(self):
        super().__init__('mic_capture_node')
        # 创建发布话题
        self.publisher_ = self.create_publisher(Int16MultiArray, '/microphone/audio_raw', 10)

        # 配置音频参数（采样率16000Hz适合人声，单声道，16位整型）
        self.samplerate = 16000
        self.channels = 1

        # 关闭标志：退出时让回调尽快返回，避免在销毁过程中继续发布/打日志
        self._closing = False

        # 启动音频输入流
        self.stream = sd.InputStream(
            samplerate=self.samplerate,
            channels=self.channels,
            dtype='int16',
            callback=self.audio_callback,
            blocksize=1600  # 每 0.1 秒打包发布一次数据
        )
        self.stream.start()
        self.get_logger().info('无线麦克风采集节点已成功启动，正在监听音频流...')

    def audio_callback(self, indata, frames, time, status):
        if self._closing:
            return
        if status:
            self.get_logger().warn(str(status))
        # 打包为 ROS2 标准多维数组并发布
        msg = Int16MultiArray()
        msg.data = indata.flatten().tolist()
        self.publisher_.publish(msg)

    def destroy_node(self):
        # 用 abort() 而非 stop()：stop() 会等待缓冲区排空，在虚拟机的
        # ALSA/PulseAudio 后端上可能阻塞主线程，导致进程无法响应 SIGINT/SIGTERM。
        # abort(ignore_errors=True) 立即停止且不抛异常，保证退出不被卡住。
        self._closing = True
        try:
            self.stream.abort(ignore_errors=True)
            self.stream.close(ignore_errors=True)
        except Exception:
            pass
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = MicCaptureNode()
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