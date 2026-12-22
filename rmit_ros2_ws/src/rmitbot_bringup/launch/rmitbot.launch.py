import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction, RegisterEventHandler
from launch.actions import DeclareLaunchArgument # ED3 (Duy)
from launch.substitutions import LaunchConfiguration # ED3 (Duy)
from ament_index_python.packages import get_package_share_directory
from launch.event_handlers import OnProcessExit

# Launch the file
# ros2 launch rmitbot_bringup rmitbot.launch.py

def generate_launch_description():
    
    # Launch rviz
    display = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_description"),
            "launch", "display.launch.py"
        ),
    )
    
    
    # Launch the controller manager spawner
    controller = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_controller"),
            "launch", "controller.launch.py"
        ),
    )
    
    
    # Launch the teleop keyboard node
    teleopkeyboard = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_controller"),
            "launch", "teleopkeyboard.launch.py"
        ),
        launch_arguments={
            "use_sim_time": "False"
        }.items()
    )
    
    localization = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_localization"),
            "launch",
            "localization.launch.py"
        ),
    )
    
    # Launch the rplidar hardware
    rplidar = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_mapping"),
            "launch", "rplidar.launch.py"
        ),
        launch_arguments={
            "use_sim_time": "False"
        }.items()
    )
    
    # Launch the slamtoolbox 
    slamtoolbox = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_mapping"),
            "launch", "slam.launch.py"
        ),
        launch_arguments={
            "use_sim_time": "False"
        }.items()
    )
    
        # Launch the twistmux instead of keyboard node only
    twistmux = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_navigation"),
            "launch",
            "twistmux.launch.py"
        ),
        launch_arguments={"joy": LaunchConfiguration("joy")}.items(), # ED3 (Duy): joy:=true
    )
    
    navigation = IncludeLaunchDescription(
        os.path.join(
            get_package_share_directory("rmitbot_navigation"),
            "launch",
            "nav.launch.py"
        ),
    )
    
    
    # Launch the navigation 10s after slamtoolbox, to make sure that a map is available
    navigation_delayed = TimerAction(
        period = 5., 
        actions=[navigation]
    )

    
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
        display,
        # [NOTE] controller and localization run on the Pi; to run everything on the PC, add them to this list (checklist L8-3 / L9-2).
        twistmux,
        localization,
        # [NOTE] rplidar and slamtoolbox run on the Pi too; for the all-on-the-PC test add them to this list (checklist L9-2).
        slamtoolbox, 
        navigation_delayed, 
    ])