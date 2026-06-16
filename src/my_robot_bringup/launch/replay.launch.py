"""第二遍：复现轨迹 + 夹爪动作，并采集全部话题 (rosbag)。

ur_driver_node 以 replay 模式读取第一遍录制的轨迹 CSV，moveJ 到起点后用
servoJ 流式复现关节轨迹，并按记录时刻发布 /gripper_cmd 让 gripper_node 复现
夹爪开合。与此同时启动全部传感器节点，并用 rosbag 记录本项目需要的所有话题。

用法：
    ros2 launch my_robot_bringup replay.launch.py
    # 可选：指定要复现的轨迹文件 (需与第一遍 record 时一致)
    ros2 launch my_robot_bringup replay.launch.py trajectory_file:=experiment_data/traj_001.csv
"""

import os
from datetime import datetime

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def _realsense_camera(realsense_launch_dir, camera_name, serial_no):
    """构造一个 RealSense 相机节点 (与 experiment.launch.py 保持一致)。"""
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(realsense_launch_dir, 'rs_launch.py')
        ),
        launch_arguments={
            'camera_namespace': camera_name,
            'camera_name': camera_name,
            'serial_no': serial_no,

            'depth_module.depth_profile': '640x480x15',
            'rgb_camera.color_profile': '640x480x15',
            'enable_depth': 'true',
            'enable_color': 'true',

            'enable_infra1': 'false',
            'enable_infra2': 'false',
            'enable_gyro': 'false',
            'enable_accel': 'false',
        }.items()
    )


def generate_launch_description():
    realsense_launch_dir = os.path.join(
        get_package_share_directory('realsense2_camera'), 'launch'
    )

    cam1_serial = '_939622071008'
    cam2_serial = '_151222077847'

    os.makedirs('experiment_data', exist_ok=True)
    bag_output = os.path.join(
        'experiment_data', 'data_' + datetime.now().strftime('%Y%m%d_%H%M%S'))

    default_traj = os.path.join('experiment_data', 'trajectory.csv')
    trajectory_file = LaunchConfiguration('trajectory_file')

    return LaunchDescription([
        DeclareLaunchArgument(
            'trajectory_file',
            default_value=default_traj,
            description='要复现的轨迹 CSV 路径 (需与第一遍 record 时一致)'),

        # 1. 启动夹爪节点 (执行复现发来的开合指令)
        Node(
            package='my_robot_bringup',
            executable='gripper_node',
            name='gripper_node',
            output='screen'
        ),

        # 2. 启动 UR10 驱动节点 —— 复现模式 (servoJ 复现轨迹 + 发布夹爪指令)
        Node(
            package='my_robot_bringup',
            executable='ur_driver_node',
            name='ur_driver_node',
            output='screen',
            parameters=[{
                'mode': 'replay',
                'trajectory_file': trajectory_file,
            }]
        ),

        # 3. 启动两台 RealSense 相机节点（各自独立命名空间）
        _realsense_camera(realsense_launch_dir, 'camera_01', cam1_serial),
        _realsense_camera(realsense_launch_dir, 'camera_02', cam2_serial),

        # 4. 启动麦克风采集节点
        Node(
            package='my_robot_bringup',
            executable='mic_capture_node',
            name='mic_capture_node',
            output='screen'
        ),

        # 5. 启动海康工业相机采集节点
        Node(
            package='my_robot_bringup',
            executable='hik_camera_node',
            name='hik_camera_node',
            output='screen'
        ),

        # 6. 启动 Tobii 眼动仪采集节点
        Node(
            package='my_robot_bringup',
            executable='tobii_gaze_node',
            name='tobii_gaze_node',
            output='screen'
        ),

        # 7. 自动启动数据记录 (rosbag2) —— 记录本项目需要的所有话题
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
