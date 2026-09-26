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
    # Because we are in install space, the script is in lib/drone_sim, but we can also just call the generator statically ahead of time.
    # We will assume the world file has been generated and exists statically in `share/drone_sim/worlds/swarm_world.sdf`
    # Let's run the generator python script if it's available in the lib directory, just to be safe.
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

    # Generate bridges for 10 drones dynamically!
    # /drone_x/cmd_vel -> /drone_x/gazebo/command/twist
    for i in range(10):
        bridge = Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name=f'bridge_drone_{i}',
            arguments=[
                f'/drone_{i}/gazebo/command/twist@geometry_msgs/msg/Twist]ignition.msgs.Twist'
            ],
            remappings=[
                (f'/drone_{i}/gazebo/command/twist', f'/drone_{i}/cmd_vel'),
            ],
            output='screen'
        )
        ld.add_action(bridge)

    return ld
