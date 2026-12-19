import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_tac3d_dir = os.environ.get(
        'TAC3D_CORE_DIR',
        os.path.abspath(os.path.join(os.getcwd(), 'src', 'Tac3D-SDK-v3.3.0', 'Tac3D-Core')),
    )

    tac3d_dir = LaunchConfiguration('tac3d_core_dir')
    left_sn = LaunchConfiguration('left_sn')
    right_sn = LaunchConfiguration('right_sn')
    left_dev = LaunchConfiguration('left_dev')
    right_dev = LaunchConfiguration('right_dev')

    return LaunchDescription([
        DeclareLaunchArgument(
            'tac3d_core_dir',
            default_value=default_tac3d_dir,
            description='Path to Tac3D-Core directory containing the Tac3D binary and config/',
        ),
        DeclareLaunchArgument('left_sn', default_value='SENSOR_LEFT_SN', description='Left Tac3D sensor config folder name'),
        DeclareLaunchArgument('right_sn', default_value='SENSOR_RIGHT_SN', description='Right Tac3D sensor config folder name'),
        DeclareLaunchArgument('left_dev', default_value='2', description='Video device index for left sensor'),
        DeclareLaunchArgument('right_dev', default_value='4', description='Video device index for right sensor'),

        ExecuteProcess(
            cmd=['./Tac3D', '-c', ['config/', left_sn], '-d', left_dev, '-i', '127.0.0.1', '-p', '9988'],
            cwd=tac3d_dir,
            output='screen',
        ),
        ExecuteProcess(
            cmd=['./Tac3D', '-c', ['config/', right_sn], '-d', right_dev, '-i', '127.0.0.1', '-p', '9989'],
            cwd=tac3d_dir,
            output='screen',
        ),
        Node(package='haptic', executable='tac3d_r', name='tac3d_r_node', output='screen'),
        Node(package='haptic', executable='tac3d_l', name='tac3d_l_node', output='screen'),
    ])
