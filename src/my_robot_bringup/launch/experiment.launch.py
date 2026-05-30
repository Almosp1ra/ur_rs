from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess

import os
from datetime import datetime
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory


def _realsense_camera(realsense_launch_dir, camera_name, serial_no):
    """构造一个 RealSense 相机节点。

    camera_namespace 与 camera_name 都设为 camera_name，从而话题前缀为
    /<camera_name>/<camera_name>/... (与原单相机 /camera/camera/... 风格一致)。
    serial_no 用于把每个节点绑定到指定的物理相机 (通过 LaunchConfiguration 传入)。
    """
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(realsense_launch_dir, 'rs_launch.py')
        ),
        launch_arguments={
            'camera_namespace': camera_name,
            'camera_name': camera_name,
            'serial_no': serial_no,

            # 采集参数与原单相机保持一致
            'depth_module.depth_profile': '640x480x15',
            'rgb_camera.color_profile': '640x480x15',
            'enable_depth': 'true',
            'enable_color': 'true',

            # 带宽优化：关闭红外与 IMU，为虚拟机腾出 USB 总线带宽
            'enable_infra1': 'false',
            'enable_infra2': 'false',
            'enable_gyro': 'false',
            'enable_accel': 'false',
        }.items()
    )


def generate_launch_description():
    # 获取 realsense2_camera 包中 launch 文件的目录路径
    realsense_launch_dir = os.path.join(
        get_package_share_directory('realsense2_camera'), 'launch'
    )

    # 两台相机的序列号 (直接作为普通字符串传入，不声明为 launch 参数，
    # 以免被 realsense 的 rs_launch.py 当作节点参数转发而触发 "not supported" 警告)。
    # 用 `rs-enumerate-devices -s` 查看每台相机的 Serial Number 后填入，
    # 注意 realsense 要求序列号以 "_" 前缀传入 (例如 _831612073525)。
    cam1_serial = '_939622071008'
    cam2_serial = '_151222077847'

    # 为每次启动生成唯一的、带时间戳的 rosbag 输出目录，统一放在 experiment_data 下。
    # 这样既不需要每次启动前删除 experiment_data，多次录制之间也不会互相覆盖。
    # 目录结构示例: experiment_data/run_20260530_182233/run_20260530_182233_0.mcap
    os.makedirs('experiment_data', exist_ok=True)
    bag_output = os.path.join(
        'experiment_data', 'data_' + datetime.now().strftime('%Y%m%d_%H%M%S'))

    return LaunchDescription([
        # 1. 启动夹爪节点
        Node(
            package='my_robot_bringup',
            executable='gripper_node',
            name='gripper_node',
            output='screen'
        ),
        
        # 2. 启动 UR10 驱动节点
        Node(
            package='my_robot_bringup',
            executable='ur_driver_node',
            name='ur_driver_node',
            output='screen'
        ),
        
        # 3. 启动键盘控制节点（在独立的 xterm 窗口中运行，以便读取 stdin）
        Node(
            package='my_robot_bringup',
            executable='keyboard_teleop_node',
            name='keyboard_teleop_node',
            output='screen',
            prefix='xterm -e'
        ),

        # 4. 启动两台 RealSense 相机节点（各自独立命名空间）
        _realsense_camera(realsense_launch_dir, 'camera_01', cam1_serial),
        _realsense_camera(realsense_launch_dir, 'camera_02', cam2_serial),

        # 5. 启动麦克风采集节点
        Node(
            package='my_robot_bringup',
            executable='mic_capture_node',
            name='mic_capture_node',
            output='screen'
        ),

        # 6. 启动海康工业相机采集节点
        Node(
            package='my_robot_bringup',
            executable='hik_camera_node',
            name='hik_camera_node',
            output='screen'
        ),

        # 7. 启动 Tobii 眼动仪采集节点
        Node(
            package='my_robot_bringup',
            executable='tobii_gaze_node',
            name='tobii_gaze_node',
            output='screen'
        ),

        # 8. 自动启动数据记录 (rosbag2)
        # 这会把所有指定的 topic 录制到当前目录下的 experiment_data 文件夹中
        ExecuteProcess(
            cmd=['ros2', 'bag', 'record',
                 '-o', bag_output,
                 '-s', 'mcap',
                 '--storage-config-file', 'src/my_robot_bringup/mcap_config.yaml',
                 # 状态与控制话题
                 '/ur_joint_states', '/ur_tcp_force', '/ur_tcp_pose', '/gripper_cmd',
                 # 视觉话题 - RealSense 相机 1
                 '/camera_01/camera_01/depth/image_rect_raw',
                 '/camera_01/camera_01/color/image_raw',
                 '/camera_01/camera_01/depth/camera_info',
                 '/camera_01/camera_01/color/camera_info',
                 # 视觉话题 - RealSense 相机 2
                 '/camera_02/camera_02/depth/image_rect_raw',
                 '/camera_02/camera_02/color/image_raw',
                 '/camera_02/camera_02/depth/camera_info',
                 '/camera_02/camera_02/color/camera_info',
                 # 视觉话题 - 海康工业相机
                 '/hikvision/color/image_raw',
                 # 眼动话题 - Tobii
                 '/tobii/gaze',
                 # 音频话题
                 '/microphone/audio_raw'],
            output='screen'
        )
    ])
