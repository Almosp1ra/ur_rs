from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess

import os
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    # 获取 realsense2_camera 包中 launch 文件的目录路径
    realsense_launch_dir = os.path.join(
        get_package_share_directory('realsense2_camera'), 'launch'
    )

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

        # 4. 启动 RealSense 相机节点（包含官方 rs_launch.py）
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(realsense_launch_dir, 'rs_launch.py')
            ),
            launch_arguments={
                # 在这里可以配置分辨率与帧率，格式为 <width>x<height>x<fps>
                'depth_module.depth_profile': '640x480x30',
                'rgb_camera.color_profile': '640x480x30',
                
                # 确保双流开启
                'enable_depth': 'true',
                'enable_color': 'true',

                # 带宽优化,显式关闭不需要的红外流和 IMU 惯导，为虚拟机腾出 USB 总线带宽
                'enable_infra1': 'false',
                'enable_infra2': 'false',
                'enable_gyro': 'false',
                'enable_accel': 'false'

                # 如果有需要，也可以在此处配置具体的话题 QoS
                # 'depth_qos': 'SENSOR_DATA'
            }.items()
        ),

        # 5. 启动麦克风采集节点
        Node(
            package='my_robot_bringup',
            executable='mic_capture_node',
            name='mic_capture_node',
            output='screen'
        ),
        
        # 6. 自动启动数据记录 (rosbag2)
        # 这会把所有指定的 topic 录制到当前目录下的 experiment_data 文件夹中
        ExecuteProcess(
            cmd=['ros2', 'bag', 'record',
                 '-o', 'experiment_data', 
                 '-s', 'mcap',
                 '--storage-config-file', 'src/my_robot_bringup/mcap_config.yaml',
                 # 状态与控制话题
                 '/ur_joint_states', '/ur_tcp_force', '/gripper_cmd',
                 # 视觉话题
                 '/camera/camera/depth/image_rect_raw',  # 深度图
                 '/camera/camera/color/image_raw',       # 色彩图
                 '/camera/camera/depth/camera_info',    # 深度相机内参
                 '/camera/camera/color/camera_info',    # 色彩相机内参
                 # 音频话题
                 '/microphone/audio_raw'],
            output='screen'
        )
    ])