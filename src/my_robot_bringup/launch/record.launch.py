"""第一遍：录制轨迹 + 夹爪开合 (不采集传感器、不录 rosbag)。

人工拖动 UR10 完成装配，键盘控制夹爪开合；
ur_driver_node 以 record 模式把关节轨迹与夹爪指令写入轨迹 CSV。

用法：
    ros2 launch my_robot_bringup record.launch.py
    # 可选：指定轨迹输出文件
    ros2 launch my_robot_bringup record.launch.py trajectory_file:=experiment_data/traj_001.csv
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    os.makedirs('experiment_data', exist_ok=True)
    default_traj = os.path.join('experiment_data', 'trajectory.csv')

    trajectory_file = LaunchConfiguration('trajectory_file')

    return LaunchDescription([
        DeclareLaunchArgument(
            'trajectory_file',
            default_value=default_traj,
            description='录制轨迹的输出 CSV 路径 (第二遍复现时需指向同一文件)'),

        # 1. 夹爪节点 (执行键盘发来的开合指令)
        Node(
            package='my_robot_bringup',
            executable='gripper_node',
            name='gripper_node',
            output='screen'
        ),

        # 2. UR10 驱动节点 —— 录制模式 (示教拖动 + 记录轨迹/夹爪)
        Node(
            package='my_robot_bringup',
            executable='ur_driver_node',
            name='ur_driver_node',
            output='screen',
            parameters=[{
                'mode': 'record',
                'trajectory_file': trajectory_file,
            }]
        ),

        # 3. 键盘控制节点 (独立 xterm 窗口读取 stdin)
        Node(
            package='my_robot_bringup',
            executable='keyboard_teleop_node',
            name='keyboard_teleop_node',
            output='screen',
            prefix='xterm -e'
        ),
    ])
