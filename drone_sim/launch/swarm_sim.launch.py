import os
import subprocess
import launch
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_world(context, *args, **kwargs):
    # This runs the generator script before launching Gazebo
    pkg_drone_sim = get_package_share_directory('drone_sim')
    script_path = os.path.join(get_package_share_directory('drone_sim'), '..', '..', 'lib', 'drone_sim', 'generate_swarm_world.py')
    if os.path.exists(script_path):
        subprocess.run(['python3', script_path])
    
    return []

def generate_launch_description():
    pkg_drone_sim = get_package_share_directory('drone_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    # Path to the dynamically generated world file
    world_file = '/tmp/swarm_world.sdf'

    # Launch Gazebo Sim
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items(),
    )

    ld = LaunchDescription()
    
    # Fix Ignition Gazebo Multicast 'Network is unreachable' errors by forcing loopback
    ld.add_action(launch.actions.SetEnvironmentVariable('IGN_IP', '127.0.0.1'))
    
    # Optional dynamic generation hook
    ld.add_action(OpaqueFunction(function=generate_world))
    
    ld.add_action(gz_sim)

    # Generate bridges and decentralized agents for 10 drones dynamically!
    for i in range(10):
        # 1. Parameter Bridge for Gazebo physics commands and Odometry
        bridge = Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name=f'bridge_drone_{i}',
            arguments=[
                f'/drone_{i}/gazebo/command/twist@geometry_msgs/msg/Twist]ignition.msgs.Twist',
                # Flipped the bracket to '[' so Odometry flows from Gazebo -> ROS 2
                f'/model/drone_{i}/odometry@nav_msgs/msg/Odometry[ignition.msgs.Odometry'
            ],
            remappings=[
                (f'/drone_{i}/gazebo/command/twist', f'/drone_{i}/cmd_vel'),
                (f'/model/drone_{i}/odometry', f'/drone_{i}/odometry'),
            ],
            output='screen'
        )
        ld.add_action(bridge)
        
        # 2. Decentralized Drone Agent Brain
        agent = Node(
            package='drone_sim',
            executable='drone_agent.py',
            name=f'drone_agent_{i}',
            parameters=[
                {'drone_id': i}
            ],
            output='screen'
        )
        ld.add_action(agent)

    return ld