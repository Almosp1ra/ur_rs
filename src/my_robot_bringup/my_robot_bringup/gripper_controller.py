import minimalmodbus
import serial
import queue
import threading

# --- 夹爪控制类 (基于手册 Modbus 协议) ---
class ChangingTekGripper:
    def __init__(self, port='COM4', slave_id=1):
        self.instrument = minimalmodbus.Instrument(port, slave_id)
        self.instrument.serial.baudrate = 115200
        self.instrument.serial.bytesize = 8
        self.instrument.serial.stopbits = 1
        self.instrument.serial.parity = serial.PARITY_NONE
        self.instrument.serial.timeout = 0.1
        
        # 上电使能 
        try:
            self.instrument.write_register(0x0100, 1)
            print("夹爪已使能")
        except Exception as e:
            print(f"夹爪初始化失败: {e}")

    def move(self, pos, speed=100, force=40):
        """
        pos: 目标位置
        speed/force: 0-100 百分比 
        """
        try:
            # 写入位置 (32位，分为高低寄存器) 
            self.instrument.write_register(0x0102, (pos >> 16) & 0xFFFF)
            self.instrument.write_register(0x0103, pos & 0xFFFF)
            # 写入速度和力矩 
            self.instrument.write_register(0x0104, speed)
            self.instrument.write_register(0x0105, force)
            # 触发运动 
            self.instrument.write_register(0x0108, 1)
        except Exception as e:
            print(f"夹爪移动失败: {e}")
            pass

    def get_status(self):
        """读取当前位置和力矩数据 """
        try:
            pos_h = self.instrument.read_register(0x0102)
            pos_l = self.instrument.read_register(0x0103)
            current = self.instrument.read_register(0x060C)
            actual_pos = (pos_h << 16) | pos_l
            return actual_pos, current
        except Exception:
            return 0, 0



class AsyncGripperController:
    POSITION_MAP = {
        "open": 6000,
        "close": 9000,
    }

    def __init__(self, gripper):
        self.gripper = gripper
        self.command_queue = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self.state_lock = threading.Lock()
        self.last_executed_command = None
        self.last_requested_command = None
        self.worker = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker.start()

    def _worker_loop(self):
        while not self.stop_event.is_set():
            try:
                command = self.command_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            try:
                self.gripper.move(self.POSITION_MAP[command])
                with self.state_lock:
                    self.last_executed_command = command
            except Exception as exc:
                print(f"\n[夹爪异步控制异常] {exc}")
            finally:
                self.command_queue.task_done()

    def request(self, command):
        if command not in self.POSITION_MAP:
            return

        with self.state_lock:
            if command == self.last_requested_command:
                return
            self.last_requested_command = command

        while True:
            try:
                self.command_queue.get_nowait()
                self.command_queue.task_done()
            except queue.Empty:
                break

        self.command_queue.put(command)

    def get_last_executed_command(self):
        with self.state_lock:
            return self.last_executed_command

    def stop(self):
        self.stop_event.set()
        self.worker.join(timeout=1.0)

        