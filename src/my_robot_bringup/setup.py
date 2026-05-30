# from setuptools import find_packages, setup

# package_name = 'my_robot_bringup'

# setup(
#     name=package_name,
#     version='0.0.0',
#     packages=find_packages(exclude=['test']),
#     data_files=[
#         ('share/ament_index/resource_index/packages',
#             ['resource/' + package_name]),
#         ('share/' + package_name, ['package.xml']),
#     ],
#     install_requires=['setuptools'],
#     zip_safe=True,
#     maintainer='almosp1ra',
#     maintainer_email='almosp1ra@todo.todo',
#     description='TODO: Package description',
#     license='TODO: License declaration',
#     extras_require={
#         'test': [
#             'pytest',
#         ],
#     },
#     entry_points={
#         'console_scripts': [
#         ],
#     },
# )


import os
from glob import glob
from setuptools import setup

package_name = 'my_robot_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # 注册 launch 文件
        (os.path.join('share', package_name, 'launch'), glob(os.path.join('launch', '*launch.[pxy][yma]*'))),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='almosp1ra',
    maintainer_email='your@email.com',
    description='UR10 Multimodal Data Collection Bringup',
    license='Apache License 2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            # 注册你的可执行节点
            'gripper_node = my_robot_bringup.gripper_node:main',
            'ur_driver_node = my_robot_bringup.ur_driver_node:main',
            # 'master_control_node = my_robot_bringup.master_control_node:main',
            'keyboard_teleop_node = my_robot_bringup.keyboard_teleop_node:main',
            'mic_capture_node = my_robot_bringup.mic_capture_node:main',
            'hik_camera_node = my_robot_bringup.hik_camera_node:main',
            'tobii_gaze_node = my_robot_bringup.tobii_gaze_node:main',
        ],
    },
)