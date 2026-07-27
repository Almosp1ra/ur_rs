# UR10 机械臂控制与多模态数据采集系统

## 项目简介

本项目是一个基于 ROS 2 的 UR10 机械臂控制与实验数据采集系统，运行于
Ubuntu。系统支持人工拖动示教、轨迹记录与复现、夹爪控制，并可同步采集机械臂
状态、双目 RealSense 相机、海康威视工业 RGB 相机和麦克风数据。实验数据通过 rosbag2
以 MCAP 格式保存。

## 主要功能

- 通过 RTDE 连接 UR10，发布关节状态、末端位姿和末端力/力矩；
- 在 Freedrive 模式下记录人工示教轨迹和夹爪指令；
- 使用 `servoJ` 复现已记录的机械臂轨迹及夹爪动作；
- 通过键盘控制夹爪打开和闭合；
- 采集两台 Intel RealSense 相机的彩色图像、深度图像及相机参数；
- 通过 OpenCV/V4L2 采集一台海康威视工业 RGB 相机的视频流；
- 采集单声道麦克风音频；
- 将各传感器话题同步记录为 MCAP 数据包。

## 项目结构

```text
ur_ws/
├── experiment_data/                 # 轨迹文件与实验采集数据
├── src/my_robot_bringup/
│   ├── launch/
│   │   ├── record.launch.py         # 示教轨迹录制
│   │   ├── replay.launch.py         # 轨迹复现与多模态数据采集
│   │   └── experiment.launch.py     # 一体化实验启动文件
│   ├── my_robot_bringup/
│   │   ├── ur_driver_node.py        # UR10 驱动、轨迹记录与复现
│   │   ├── gripper_node.py          # 夹爪控制
│   │   ├── keyboard_teleop_node.py  # 键盘遥操作
│   │   ├── hik_camera_node.py       # 海康威视工业 RGB 相机采集
│   │   ├── mic_capture_node.py      # 麦克风采集
│   │   └── async_csv_writer.py      # 轨迹数据异步写入
│   ├── mcap_config.yaml             # MCAP 存储配置
│   ├── package.xml                  # ROS 2 软件包清单
│   └── setup.py                     # Python 软件包配置
└── README.md
```

## 运行环境

- Ubuntu 20.04 或更高版本；
- ROS 2；
- Python 3；
- UR10 机械臂及可用的 RTDE 网络连接；
- Modbus RTU 串口夹爪；
- Intel RealSense 相机及 `realsense2_camera`；
- 支持 UVC/V4L2 接口的海康威视工业 RGB 相机；
- ALSA/PulseAudio 可识别的音频输入设备。

Python 依赖列于 `src/my_robot_bringup/requirements.txt`，主要包括
`ur-rtde`、`minimalmodbus`、`pyserial`、`pynput`、`sounddevice`、
`numpy` 和 `opencv-python`。

## 安装与构建

1. 安装 ROS 2、colcon、RealSense ROS 2 驱动和 MCAP 存储插件。

   ```bash
   sudo apt install python3-colcon-common-extensions \
     ros-$ROS_DISTRO-realsense2-camera \
     ros-$ROS_DISTRO-rosbag2-storage-mcap \
     libportaudio2 v4l-utils xterm
   ```

2. 安装 Python 依赖。

   ```bash
   cd ~/ur_ws
   python3 -m pip install -r src/my_robot_bringup/requirements.txt
   ```

3. 构建并加载工作空间。

   ```bash
   colcon build --symlink-install
   source install/setup.bash
   ```

## 运行前配置

使用前请根据现场设备修改以下配置：

- `ur_driver_node.py` 中的 `robot_ip`：UR10 控制器地址，默认
  `192.168.192.200`；
- `gripper_node.py` 中的串口：默认 `/dev/ttyUSB0`；
- `experiment.launch.py` 和 `replay.launch.py` 中的 RealSense 序列号；
- `hik_camera_node.py` 中的 USB 相机名称或 `/dev/videoX` 设备路径；
- 确认当前用户具备串口和视频设备访问权限。

可通过以下命令查看设备信息：

```bash
rs-enumerate-devices -s
v4l2-ctl --list-devices
```

## 使用方法

### 1. 录制示教轨迹

启动后人工拖动机械臂完成任务，通过独立终端中的按键控制夹爪：

- `o`：打开夹爪；
- `c`：闭合夹爪；
- `q` 或 `Ctrl+C`：退出键盘控制。

```bash
ros2 launch my_robot_bringup record.launch.py
```

默认轨迹保存为 `experiment_data/trajectory.csv`。可通过环境变量指定文件：

```bash
TRAJECTORY_FILE=experiment_data/traj_001.csv \
  ros2 launch my_robot_bringup record.launch.py
```

### 2. 复现轨迹并采集数据

复现时应使用与录制阶段相同的轨迹文件：

```bash
ros2 launch my_robot_bringup replay.launch.py
```

指定轨迹文件：

```bash
TRAJECTORY_FILE=experiment_data/traj_001.csv \
  ros2 launch my_robot_bringup replay.launch.py
```

程序将启动机械臂、夹爪、相机和麦克风节点，并在 `experiment_data/` 下创建
带时间戳的 MCAP 数据目录。

### 3. 一体化实验启动

如需同时启动控制、传感器和 rosbag2 记录，可运行：

```bash
ros2 launch my_robot_bringup experiment.launch.py
```

## 主要 ROS 2 话题

| 话题 | 消息类型 | 说明 |
| --- | --- | --- |
| `/ur_joint_states` | `sensor_msgs/JointState` | 机械臂关节位置与电流 |
| `/ur_tcp_force` | `std_msgs/Float64MultiArray` | 末端力/力矩 |
| `/ur_tcp_pose` | `std_msgs/Float64MultiArray` | 末端笛卡尔位姿 |
| `/gripper_cmd` | `std_msgs/String` | 夹爪开合指令 |
| `/camera_01/camera_01/...` | RealSense 消息 | 第一台深度相机数据 |
| `/camera_02/camera_02/...` | RealSense 消息 | 第二台深度相机数据 |
| `/hikvision/color/image_raw` | `sensor_msgs/Image` | 海康威视工业 RGB 图像 |
| `/microphone/audio_raw` | `std_msgs/Int16MultiArray` | 原始音频数据 |

## 数据输出

- 轨迹文件：CSV 格式，包含时间戳、六个关节角和夹爪状态；
- 实验数据：rosbag2 MCAP 格式，保存在
  `experiment_data/data_YYYYMMDD_HHMMSS/`；
- 结束采集时请使用 `Ctrl+C` 正常退出，并等待 rosbag2 完成缓存刷新和索引写入。

## 安全说明

- 首次复现轨迹前应降低机械臂速度，并确保急停装置可随时使用；
- 复现前确认工作空间内无人员和障碍物；
- 确认轨迹对应当前机械臂、工具和工件安装状态；
- 不得在网络、串口或传感器连接异常时强行运行实验。

## 软件信息

- 软件名称：UR10 机械臂控制与多模态数据采集系统；
- ROS 2 软件包：`my_robot_bringup`；
- 当前版本：`0.0.0`。
