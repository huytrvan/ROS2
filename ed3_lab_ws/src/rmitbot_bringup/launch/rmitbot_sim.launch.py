import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction, RegisterEventHandler, ExecuteProcess
from ament_index_python.packages import get_package_share_directory
from launch.event_handlers import OnProcessExit
from launch.actions import DeclareLaunchArgument # ED3
from launch.substitutions import LaunchConfiguration # ED3

# Launch the file
# ros2 launch rmitbot_bringup rmitbot_sim.launch.py
# ED3: the Gazebo bringup, copied from lesson 6's rmitbot.launch.py, with every
# part started with use_sim_time:=true. The vision (apriltag) part is left out.
# The real robot still uses rmitbot.launch.py (PC side) as in lesson 10.

def generate_launch_description():
    
    # Path to the package 
    pkg_path_description =  get_package_share_directory("rmitbot_description")
    pkg_path_controller =   get_package_share_directory("rmitbot_controller")
    pkg_path_localization = get_package_share_directory("rmitbot_localization")
    pkg_path_mapping = get_package_share_directory("rmitbot_mapping")
    pkg_path_navigation = get_package_share_directory("rmitbot_navigation")
    
    sim = {"use_sim_time": "true"}.items()  # ED3
    
    # Launch rviz
    display = IncludeLaunchDescription(
        os.path.join(pkg_path_description,"launch","display.launch.py"),
        launch_arguments=sim,
    )  
    
    # Launch gazebo
    gazebo = IncludeLaunchDescription(
        os.path.join(pkg_path_description, "launch", "gazebo.launch.py"),
    )

    # Launch the controller
    controller = IncludeLaunchDescription(
        os.path.join(pkg_path_controller,"launch","controller.launch.py"),
        launch_arguments=sim,
    )
    
    controller_delayed = TimerAction(
        period = 3., 
        actions=[controller]
    )
    
    # Launch twist_mux, with the keyboard teleop (xterm window)
    twistmux = IncludeLaunchDescription(
        os.path.join(pkg_path_navigation,"launch","twistmux.launch.py"),
        launch_arguments={"use_sim_time": "true", "joy": LaunchConfiguration("joy")}.items(),
    )
    
    # Launch the localization (EKF: wheel odometry + IMU, publishes odom -> base_footprint)
    localization = IncludeLaunchDescription(
        os.path.join(pkg_path_localization,"launch","localization.launch.py"),
        launch_arguments=sim,
    )

    # Launch the slam
    mapping = IncludeLaunchDescription(
        os.path.join(pkg_path_mapping,"launch","mapping.launch.py"),
        launch_arguments=sim,
    )
    
    # Launch the navigation
    navigation = IncludeLaunchDescription(
        os.path.join(pkg_path_navigation,"launch","nav.launch.py"),
        launch_arguments=sim,
    )
    
    navigation_delayed = TimerAction(
        period = 10., 
        actions=[navigation]
    )
    
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'), # ED3: true = Xbox controller
        display, 
        gazebo,
        controller_delayed, 
        twistmux,
        localization, 
        mapping, 
        navigation_delayed, 
    ])
