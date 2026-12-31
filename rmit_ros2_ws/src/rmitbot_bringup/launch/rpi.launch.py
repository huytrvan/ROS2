import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration

# On the Pi: ros2 launch rmitbot_bringup rpi.launch.py
# [NOTE] 
# - This launch file is meant to be lean, meaning only what the robot needs to work, heavy development modules like RViz stays on the PC.
# - Nav2 runs here on the Pi, else a lost Wi-Fi connection would stop the robot.

def include(package, file, arguments={}, condition=None):
    path = os.path.join(get_package_share_directory(package), "launch", file)
    return IncludeLaunchDescription(path, launch_arguments=arguments.items(), condition=condition)
    

def generate_launch_description():
    rsp = include("rmitbot_description", "rsp.launch.py")
    controller = include("rmitbot_controller", "controller.launch.py")
    localization = include("rmitbot_localization", "localization.launch.py") 

    # [NOTE] The limiter runs here on the Pi, not on the PC because if the Wi-Fi drops, the robot still brakes gently.
    twistmux = include("rmitbot_navigation", "twistmux.launch.py", {"keyboard": LaunchConfiguration("keyboard"), "joy": LaunchConfiguration("joy"), "guard": LaunchConfiguration("full")})

    # [NOTE]
    # - 'full:=true' = the whole robot.
    # - Nav2 runs here on the Pi 5 and not on the PC, so that any lost Wi-Fi cannot stop a delivery half way.
    full = IfCondition(LaunchConfiguration("full"))
    rplidar = include("rmitbot_mapping", "rplidar.launch.py", condition=full)
    slam = include("rmitbot_mapping", "slam.launch.py", condition=full)
    navigation = include("rmitbot_navigation", "nav.launch.py", condition=full)
    
    return LaunchDescription([
        DeclareLaunchArgument('keyboard', default_value='false'),
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
        DeclareLaunchArgument('full', default_value='false'), # [NOTE] true = also lidar, SLAM, Nav2 and 'decide.py'
        rsp, 
        controller,
        localization,
        twistmux,
        rplidar,
        slam,
        navigation,
    ])
    