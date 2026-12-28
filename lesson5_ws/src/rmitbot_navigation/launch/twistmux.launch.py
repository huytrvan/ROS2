import os 
from ament_index_python.packages import get_package_share_directory 
from launch import LaunchDescription 
from launch.actions import DeclareLaunchArgument, LogInfo 
from launch_ros.actions import Node 
from launch.conditions import IfCondition # ED3 (Duy)
from launch.substitutions import LaunchConfiguration 

# ros2 launch rmitbot_controller twistmux.launch.py 

def generate_launch_description(): 
    # teleop_keyboard
    teleop_keyboard = Node( 
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_keyboard.py',
        name=       'rmitbot_teleop_keyboard',
        output=     'screen', 
        prefix=     'xterm -e', 
        parameters=[ 
            {"use_sim_time": True}, 
            {'stamped': True},  
            {'frame_id': 'base_footprint'},],  
        remappings=[('cmd_vel', 'cmd_vel_keyboard')],  
    ) 

    # twist_stamper_node: navigation does not have time stamped
    twist_stamper_node = Node( 
        package=    'twist_stamper', 
        executable= 'twist_stamper', 
        name=       'twist_stamper', 
        parameters=[ 
            {'frame_id': 'base_footprint'},  
            {"use_sim_time": True}, ],  
        remappings=[ 
            ('/cmd_vel_in', 'cmd_vel_navigation_unstamped'), 
            ('/cmd_vel_out','cmd_vel_navigation'), ],  
    ) 

    # ED3 (Duy): Xbox controller teleop, hold LB to drive (rmitbot_controller/config/xbox_teleop.yaml)
    config_teleop = os.path.join(get_package_share_directory("rmitbot_controller"), "config", "xbox_teleop.yaml")
    joy_node = Node(
        package=    'joy',
        executable= 'joy_node',
        name=       'joy_node',
        parameters=[
            config_teleop,
            {"use_sim_time": True}, ],
        condition=  IfCondition(LaunchConfiguration('joy')), # ED3 (Duy): joy:=true
    )
    teleop_joy = Node(
        package=    'teleop_twist_joy',
        executable= 'teleop_node',
        name=       'teleop_twist_joy_node',
        parameters=[
            config_teleop,
            {"use_sim_time": True}, ],
        remappings=[('cmd_vel', 'cmd_vel_joystick_unstamped')],
        condition=  IfCondition(LaunchConfiguration('joy')), # ED3 (Duy): joy:=true
    )
    # twist_stamper for the joystick: teleop_twist_joy does not stamp either
    twist_stamper_joystick = Node(
        package=    'twist_stamper',
        executable= 'twist_stamper',
        name=       'twist_stamper_joystick',
        parameters=[
            {'frame_id': 'base_footprint'},
            {"use_sim_time": True}, ],
        remappings=[
            ('/cmd_vel_in', 'cmd_vel_joystick_unstamped'),
            ('/cmd_vel_out','cmd_vel_joystick'), ],
        condition=  IfCondition(LaunchConfiguration('joy')), # ED3 (Duy): joy:=true
    )

    # [NOTE] Lift on the pad: hold LB + Y to raise, LB + A to lower, release to stop (from lesson 2). It goes to /lift_goal, not through twist_mux (that only mixes velocities).
    joy_lift = Node(
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_joy_lift.py',
        name=       'rmitbot_teleop_joy_lift',
        output=     'screen',
        parameters=[config_teleop, {"use_sim_time": True}],
        condition=  IfCondition(LaunchConfiguration('joy')),
    )

    # twist_mux_node: mixing keyboard and navigation
    twistmux_params = os.path.join(get_package_share_directory("rmitbot_navigation"), "config", "twistmux.yaml") 
    twistmux_node = Node( 
        package=    'twist_mux', 
        executable= 'twist_mux', 
        name=       'twist_mux_node', 
        output=     'screen', 
        parameters=[
            twistmux_params,  
            {"use_sim_time": True},
        ], 
        remappings=[ 
            ('cmd_vel_out', 'cmd_vel_mux')], 
    ) 

    # [NOTE]
    # - 'accel_limit' runs after twist_mux to limit acceleration to 0.5 m/s^2 for all inputs (see our proposal and final report for the why).
    # - It also ramps speed down smoothly when commands stop.
    accel_limit = Node(
        package=    'rmitbot_controller',
        executable= 'accel_limit.py',
        name=       'accel_limit',
        output=     'screen',
        parameters=[{"use_sim_time": True}],
    )

    return LaunchDescription([ 
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
        accel_limit,
        twistmux_node,  
        teleop_keyboard,
        twist_stamper_node, 
        joy_node,
        teleop_joy,
        twist_stamper_joystick,
        joy_lift,
    ]) 