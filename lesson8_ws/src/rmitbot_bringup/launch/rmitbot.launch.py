import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, TimerAction, RegisterEventHandler
from ament_index_python.packages import get_package_share_directory
from launch.event_handlers import OnProcessExit

# Launch the file
# ros2 launch rmitbot_bringup rmitbot.launch.py

def generate_launch_description():
    
    # Path to the package 
    pkg_path_description =  get_package_share_directory("rmitbot_description")
    pkg_path_controller =   get_package_share_directory("rmitbot_controller")
    pkg_path_localization =   get_package_share_directory("rmitbot_localization")

    
    # Launch rviz
    display = IncludeLaunchDescription(
        os.path.join(pkg_path_description,"launch","display.launch.py"),
    )  

    # Launch the controller manager
    controller = IncludeLaunchDescription(
        os.path.join(pkg_path_controller,"launch","controller.launch.py"),
    )
    
    
    # Launch the teleop keyboard node
    teleopkeyboard = IncludeLaunchDescription(
        os.path.join(pkg_path_controller,"launch", "teleopkeyboard.launch.py"),
        launch_arguments={
            "use_sim_time": "False"
        }.items()
    )

    # ED3 (Duy): launch the Xbox controller teleop
    # Use it instead of teleopkeyboard (both publish on cmd_vel): swap the comments in the list below
    teleopjoy = IncludeLaunchDescription(
        os.path.join(pkg_path_controller,"launch", "teleopjoy.launch.py"),
        launch_arguments={
            "use_sim_time": "False"
        }.items()
    )
    
    localization = IncludeLaunchDescription(
        os.path.join(pkg_path_localization,"launch","localization.launch.py"),
    )
    
    # PC:   display, keyboard
    # RPI:  controller, localization
    return LaunchDescription([
        display,
        # [NOTE] controller and localization run on the Pi; to run everything on the PC, add them to this list (checklist L8-3 / L9-2).
        teleopkeyboard,
        # [NOTE] Keyboard and Xbox both publish '/cmd_vel' to run one at a time (twist_mux picks between them in lesson 5).
        # [NOTE] Xbox pad instead of the keyboard: put teleopjoy in this list in place of teleopkeyboard.
    ])