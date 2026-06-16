import csv
import queue
import threading


class AsyncCSVWriter:
    """
    将 CSV 写入操作卸载到独立后台线程，避免 writerow 的磁盘 I/O
    阻塞主循环（录制时的 RTDE 控制/采集周期）。

    用法：
        writer = AsyncCSVWriter("output.csv", header)
        writer.write_row(row)   # 非阻塞，立即返回
        writer.stop()           # 等待所有行写完后关闭文件
    """

    _SENTINEL = object()

    def __init__(self, filename: str, header: list, mode: str = 'w'):
        self._queue = queue.Queue()
        self._file = open(filename, mode=mode, newline='')
        self._csv_writer = csv.writer(self._file)
        self._csv_writer.writerow(header)
        self._thread = threading.Thread(target=self._worker, daemon=True, name="AsyncCSVWriter")
        self._thread.start()

    def _worker(self):
        while True:
            row = self._queue.get()
            if row is self._SENTINEL:
                break
            self._csv_writer.writerow(row)
            self._queue.task_done()
        self._file.flush()
        self._file.close()

    def write_row(self, row: list):
        """将一行数据放入队列，立即返回，不阻塞调用方。"""
        self._queue.put(row)

    def stop(self):
        """
        阻塞直到队列中所有行都已写入磁盘，然后关闭文件。
        应在程序退出前（finally 块中）调用。
        """
        self._queue.join()
        self._queue.put(self._SENTINEL)
        self._thread.join()
