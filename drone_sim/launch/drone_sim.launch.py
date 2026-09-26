import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node

def generate_launch_description():
    pkg_drone_sim = get_package_share_directory('drone_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    # Path to the world file
    world_file = os.path.join(pkg_drone_sim, 'worlds', 'drone_world.sdf')

    # Launch Gazebo Sim
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items(),
    )

    # ROS-GZ Bridge for cmd_vel
    # It bridges ROS 2 target '/cmd_vel' to Ignition target '/X3/gazebo/command/twist'
    # using the geometry_msgs/msg/Twist data type
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/X3/gazebo/command/twist@geometry_msgs/msg/Twist]ignition.msgs.Twist'
        ],
        remappings=[
            ('/X3/gazebo/command/twist', '/cmd_vel'),
        ],
        output='screen'
    )

    return LaunchDescription([
        gz_sim,
        bridge
    ])
