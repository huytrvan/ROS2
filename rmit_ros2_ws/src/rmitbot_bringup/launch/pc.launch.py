import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import IncludeLaunchDescription, TimerAction, RegisterEventHandler
from launch.actions import DeclareLaunchArgument # ED3 (Duy)
from launch.substitutions import LaunchConfiguration # ED3 (Duy)
from ament_index_python.packages import get_package_share_directory
from launch.event_handlers import OnProcessExit

# Launch the file
# ros2 launch rmitbot_bringup pc.launch.py

def generate_launch_description():
    
    # Launch rviz
    rviz = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_description"),
            "launch", "rviz.launch.py"
        ),
    )
    
    navigation = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_navigation"),
            "launch","nav.launch.py"
        ),
    )
    
    # Delay the navigation node, to make sure that a map is available
    navigation_delayed = TimerAction(
        period = 5., 
        actions=[navigation]
    )
    
    # PC launches rviz, twistmux, and nav2
    # RPI launches rsp, controller, rplidar, slamtoolbox
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
        rviz, 
        # [BUG] twist_mux and accel_limit is designed to run on the Pi (rpi.launch.py). Adding a second "twistmux" here would send its own speeds to the wheels.
        navigation_delayed,         
    ])