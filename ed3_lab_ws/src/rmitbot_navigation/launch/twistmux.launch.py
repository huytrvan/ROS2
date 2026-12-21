import os 
from ament_index_python.packages import get_package_share_directory 
from launch import LaunchDescription 
from launch.actions import DeclareLaunchArgument, LogInfo 
from launch_ros.actions import Node 
from launch.substitutions import LaunchConfiguration, AndSubstitution 
from launch.conditions import IfCondition, UnlessCondition # ED3

# ros2 launch rmitbot_controller twistmux.launch.py 

def generate_launch_description(): 
    # teleop_keyboard
    teleop_keyboard = Node( 
        package=    'teleop_twist_keyboard', 
        executable= 'teleop_twist_keyboard', 
        name=       'teleop_twist_keyboard', 
        output=     'screen', 
        prefix=     'xterm -e', 
        parameters=[ 
            {"use_sim_time": LaunchConfiguration('use_sim_time')}, 
            {'stamped': True},  
            {'frame_id': 'base_footprint'},],  
        remappings=[('cmd_vel', 'cmd_vel_keyboard')],  
        condition=  UnlessCondition(LaunchConfiguration('use_sim_time')), # Merge 17 Dec: simulation uses the lift keyboard below
    ) 

    # Merge 17 Dec: in the simulation use the keyboard with lift keys (r raise / f lower ->
    # /lift_goal), the same keys and steering as teleop_twist_keyboard. The real robot has no
    # lift_controller (the lift is on the second ESP32), so it keeps the plain keyboard above.
    teleop_keyboard_lift = Node( 
        package=    'rmitbot_controller', 
        executable= 'rmitbot_teleop_keyboard.py', 
        name=       'rmitbot_teleop_keyboard', 
        output=     'screen', 
        prefix=     'xterm -e', 
        parameters=[ 
            {"use_sim_time": LaunchConfiguration('use_sim_time')}, 
            {'stamped': True},  
            {'frame_id': 'base_footprint'},],  
        remappings=[('cmd_vel', 'cmd_vel_keyboard')],  
        condition=  IfCondition(LaunchConfiguration('use_sim_time')), 
    ) 

    # twist_stamper_node: navigation does not have time stamped
    twist_stamper_node = Node( 
        package=    'twist_stamper', 
        executable= 'twist_stamper', 
        name=       'twist_stamper', 
        parameters=[ 
            {'frame_id': 'base_footprint'},  
            {"use_sim_time": LaunchConfiguration('use_sim_time')}, ],  
        remappings=[ 
            # ('/cmd_vel_in', '/cmd_vel_joystick_unstamped'), 
            # ('/cmd_vel_out','/cmd_vel_joystick'),  
            ('/cmd_vel_in', 'cmd_vel_navigation_unstamped'), 
            ('/cmd_vel_out','cmd_vel_navigation'), ],  
    ) 

    # twist_mux_node: mixing keyboard and navigation
    # ED3: Xbox controller (joy:=true). teleop_twist_joy publishes a plain Twist,
    # which twist_stamper stamps for twist_mux, like the navigation input above.
    joystick_params = os.path.join(get_package_share_directory("rmitbot_navigation"), "config", "joystick.yaml") 
    joy_node = Node( 
        package=    'joy', 
        executable= 'joy_node', 
        name=       'joy_node', 
        parameters=[joystick_params, {"use_sim_time": LaunchConfiguration('use_sim_time')}], 
        condition=  IfCondition(LaunchConfiguration('joy')), 
    ) 
    teleop_joy_node = Node( 
        package=    'teleop_twist_joy', 
        executable= 'teleop_node', 
        name=       'teleop_twist_joy_node', 
        parameters=[joystick_params, {"use_sim_time": LaunchConfiguration('use_sim_time')}], 
        remappings=[('cmd_vel', 'cmd_vel_joystick_unstamped')], 
        condition=  IfCondition(LaunchConfiguration('joy')), 
    ) 
    joy_stamper_node = Node( 
        package=    'twist_stamper', 
        executable= 'twist_stamper', 
        name=       'twist_stamper_joy', 
        parameters=[ 
            {'frame_id': 'base_footprint'},  
            {"use_sim_time": LaunchConfiguration('use_sim_time')}, ],  
        remappings=[ 
            ('/cmd_vel_in', 'cmd_vel_joystick_unstamped'), 
            ('/cmd_vel_out','cmd_vel_joystick'), ],  
        condition=  IfCondition(LaunchConfiguration('joy')), 
    ) 

    # [NOTE] Lift on the pad: hold LB + Y to raise, LB + A to lower, release to stop (from lesson 2). Only in the simulation:
    # there lift_ramp drives the prismatic lift from /lift_goal; on the real robot the lift is on the second ESP32.
    joy_lift_node = Node(
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_joy_lift.py',
        name=       'rmitbot_teleop_joy_lift',
        output=     'screen',
        parameters=[joystick_params, {"use_sim_time": LaunchConfiguration('use_sim_time')}],
        condition=  IfCondition(AndSubstitution(LaunchConfiguration('joy'), LaunchConfiguration('use_sim_time'))),
    )

    twistmux_params = os.path.join(get_package_share_directory("rmitbot_navigation"), "config", "twistmux.yaml") 
    twistmux_node = Node( 
        package=    'twist_mux', 
        executable= 'twist_mux', 
        name=       'twist_mux_node', 
        output=     'screen', 
        parameters=[
            twistmux_params,  
            {"use_sim_time": LaunchConfiguration('use_sim_time')},
        ], 
        remappings=[ 
            # ('/cmd_vel_out', '/rmitbot_controller/cmd_vel')], 
            ('cmd_vel_out', 'cmd_vel')], 
    ) 

    return LaunchDescription([ 
        DeclareLaunchArgument('use_sim_time', default_value='false'), # ED3: true = Gazebo
        twistmux_node,  
        teleop_keyboard,
        teleop_keyboard_lift,
        twist_stamper_node, 
        DeclareLaunchArgument('joy', default_value='false'), # ED3: true = Xbox controller
        joy_node, 
        teleop_joy_node, 
        joy_stamper_node, 
        joy_lift_node,
    ]) 