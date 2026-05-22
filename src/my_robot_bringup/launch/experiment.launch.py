from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess

def generate_launch_description():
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
        
        # 4. 自动启动数据记录 (rosbag2)
        # 这会把所有指定的 topic 录制到当前目录下的 experiment_data 文件夹中
        ExecuteProcess(
            cmd=['ros2', 'bag', 'record', '-o', 'experiment_data', 
                 '/ur_joint_states', '/ur_tcp_force', '/gripper_cmd'],
            output='screen'
        )
    ])