import os
from launch import LaunchDescription
from launch_ros.actions import Node

from ament_index_python.packages import get_package_share_directory

from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration

# ED3 (Duy): Xbox controller teleop, from ed3_mecanum_description (gazebo.launch.py joy:=true)
# ros2 launch rmitbot_controller teleopjoy.launch.py
# - Left stick: forward/back and strafe, right stick: turn.
# - Hold LB to drive, also RB for max speed.
# - Lift: hold LB + Y to raise, LB + A to lower, release to stop.
# - Settings and stick mapping: config/xbox_teleop.yaml
# - Controller number: ros2 run joy joy_enumerate_devices

def generate_launch_description():

    use_sim_time = LaunchConfiguration('use_sim_time')

    # Path to the teleop config file
    pkg_path_controller = get_package_share_directory("rmitbot_controller")
    config_teleop = os.path.join(pkg_path_controller, 'config', 'xbox_teleop.yaml')

    # joy_node: read the Xbox controller, publish joy
    joy_node = Node(
        package=    'joy',
        executable= 'joy_node',
        name=       'joy_node',
        output=     'screen',
        parameters=[
            config_teleop,
            {"use_sim_time": use_sim_time}],
    )

    # teleop_twist_joy: joy -> Twist (not stamped)
    teleop_joy = Node(
        package=    'teleop_twist_joy',
        executable= 'teleop_node',
        name=       'teleop_twist_joy_node',
        output=     'screen',
        parameters=[
            config_teleop,
            {"use_sim_time": use_sim_time}],
        remappings=[('cmd_vel', 'cmd_vel_joystick_unstamped')],
    )

    # twist_stamper: the controller needs TwistStamped on cmd_vel
    twist_stamper_node = Node(
        package=    'twist_stamper',
        executable= 'twist_stamper',
        name=       'twist_stamper_joystick',
        parameters=[
            {'frame_id': 'base_footprint'},
            {"use_sim_time": use_sim_time}],
        remappings=[
            ('/cmd_vel_in', 'cmd_vel_joystick_unstamped'),
            ('/cmd_vel_out','cmd_vel'), ],
    )

    # [NOTE] Lift on the pad: hold LB + Y to raise, LB + A to lower, release to stop. teleop_twist_joy only makes a Twist, so this node turns the buttons into a /lift_goal (lift_ramp does the smooth motion).
    joy_lift = Node(
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_joy_lift.py',
        name=       'rmitbot_teleop_joy_lift',
        output=     'screen',
        parameters=[
            config_teleop,
            {"use_sim_time": use_sim_time}],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument('use_sim_time', default_value='True'),
            joy_node,
            teleop_joy,
            twist_stamper_node,
            joy_lift,
        ]
    )
