import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration

# On the Pi: ros2 launch rmitbot_bringup rpi.launch.py
# [NOTE] 
# - This launch file is meant to be lean, meaning only what the robot needs to work, heavy development modules like RViz stays on the PC.
# - Nav2 runs on the PC for the first tests. For the final run it must come here, else lost Wi-Fi connection will stop the robot.

def include(package, file, arguments={}):
    path = os.path.join(get_package_share_directory(package), "launch", file)
    return IncludeLaunchDescription(path, launch_arguments=arguments.items())
    

def generate_launch_description():
    rsp = include("rmitbot_description", "rsp.launch.py")
    controller = include("rmitbot_controller", "controller.launch.py")
    localization = include("rmitbot_localization", "localization.launch.py") 

    # [NOTE] The limiter runs here on the Pi, not on the PC because if the Wi-Fi drops, the robot still brakes gently.
    twistmux = include("rmitbot_navigation", "twistmux.launch.py", {"keyboard": "false", "joy": LaunchConfiguration("joy")})
    
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
        rsp, 
        controller,
        localization,
        twistmux,
        # [NOTE] Not started yet: add rplidar and slamtoolbox to this list once the lidar is on the robot (pc.launch.py expects SLAM on the Pi).
    ])
    