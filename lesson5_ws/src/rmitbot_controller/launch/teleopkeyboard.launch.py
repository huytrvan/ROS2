import os
from launch import LaunchDescription
from launch_ros.actions import Node

from ament_index_python.packages import get_package_share_directory

from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration

# [CLI command] ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args --remap cmd_vel:=/my_robot_controller/cmd_vel -p stamped:=True

def generate_launch_description():
    
    teleop_keyboard = Node(
        # package=    'teleop_twist_keyboard',
        package=    'rmitbot_controller',
        # [NOTE] Our copy of teleop_twist_keyboard with same driving keys as the built-in package but now has [r] (raise) / [f] (lower) for the lift.
        # executable= 'teleop_twist_keyboard',
        executable= 'rmitbot_teleop_keyboard.py',
        # name=       'teleop_twist_keyboard',
        name=       'rmitbot_teleop_keyboard',
        output=     'screen',
        prefix=     'xterm -e',
        parameters=[
            {"use_sim_time": True},
            {'stamped': True}], 
        # remappings=[
        #     ('cmd_vel', '/rmitbot_controller/cmd_vel')]
    )         
    
    return LaunchDescription(
        [
            teleop_keyboard, 
        ]
    )
    
    