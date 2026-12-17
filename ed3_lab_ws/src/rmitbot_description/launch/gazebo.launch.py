import os
from pathlib import Path
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, SetEnvironmentVariable
from launch.substitutions import Command, LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

# Launch the file
# ros2 launch rmitbot_description gazebo.launch.py
# ED3: the sim version from lesson 6, with the ED3 room world. The apriltag and
# camera parts are left out (no camera on ED3 yet).
# robot_state_publisher (with use_sim:=true) is started by controller.launch.py.

def generate_launch_description():
    
    # Path to the package
    pkg_path = get_package_share_directory("rmitbot_description")
    world_path = os.path.join(pkg_path, 'world', 'ed3_room.sdf')
    
    # Resource path for gazebo. Required while using stl (robot CAD), and sdf (world)
    gz_resource_path = SetEnvironmentVariable(
        name="GZ_SIM_RESOURCE_PATH",
        value=[str(Path(pkg_path).parent.resolve())]
    )
    
    # Launch Gazebo with the world
    gz_sim = IncludeLaunchDescription(PythonLaunchDescriptionSource(
        [os.path.join(get_package_share_directory("ros_gz_sim"), "launch"), "/gz_sim.launch.py"]),
        launch_arguments={"gz_args": f"-r -v 4 {world_path}"}.items()
    )
    
    # Spawn the robot in Gazebo
    gz_spawn_entity = Node(
        package=    "ros_gz_sim",
        executable= "create",
        output=     "screen",
        arguments=  ["-topic", "robot_description","-name", "rmitbot"],
    )
    
    # Bridge between ROS2 and Gazebo
    gz_ros2_bridge = Node(
        package=    "ros_gz_bridge",
        executable= "parameter_bridge",
        arguments=[ "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock", 
                    "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU", 
                    "/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan",
                    ], 
    )

    return LaunchDescription([
        gz_resource_path,
        gz_sim,
        gz_spawn_entity,
        gz_ros2_bridge,
    ])
