from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params_file = LaunchConfiguration('params_file')

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('robot_launch'),
                'config',
                'qualification_params.yaml'
            ])
        ),
        Node(package='mavpy', executable='camera_gate_node', name='camera_gate_node', output='screen', parameters=[params_file]),
        Node(package='mavpy', executable='depth_node', name='depth_node', output='screen', parameters=[params_file]),
        Node(package='mavpy', executable='attitude_node', name='attitude_node', output='screen', parameters=[params_file]),
        Node(package='mavpy', executable='proximity_node', name='proximity_node', output='screen', parameters=[params_file]),
        Node(package='mavpy', executable='control_bridge', name='control_bridge', output='screen', parameters=[params_file]),
        Node(package='mavpy', executable='qualification_mission', name='qualification_mission', output='screen', parameters=[params_file]),
    ])
