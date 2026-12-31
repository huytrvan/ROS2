import os 
from ament_index_python.packages import get_package_share_directory 
from launch import LaunchDescription 
from launch.actions import DeclareLaunchArgument, LogInfo 
from launch.actions import DeclareLaunchArgument # ED3 (Duy)
from launch.substitutions import LaunchConfiguration # ED3 (Duy)
from launch_ros.actions import Node 
from launch.conditions import IfCondition # ED3 (Duy)
from launch.substitutions import LaunchConfiguration, PythonExpression

# ros2 launch rmitbot_controller twistmux.launch.py 

def generate_launch_description(): 
    # teleop_keyboard
    teleop_keyboard = Node( 
        package='teleop_twist_keyboard', 
        executable='teleop_twist_keyboard', 
        name='teleop_twist_keyboard', 
        output='screen', 
        prefix='xterm -e', 
        parameters=[ 
            {"use_sim_time": False}, 
            {'stamped': True},  
            {'frame_id': 'base_footprint'},
            {'speed': 0.1, 'turn': 0.3}, # [BUG] The keyboard's own default is 0.5 m/s, too fast for first key stroke.
        ],
        condition=IfCondition(LaunchConfiguration('keyboard')),
        remappings=[('cmd_vel', '/cmd_vel_keyboard')],  
    ) 

    # twist_stamper_node: navigation does not have time stamped
    twist_stamper_node = Node( 
        package='twist_stamper', 
        executable='twist_stamper', 
        name='twist_stamper', 
        parameters=[ 
            {'frame_id': 'base_footprint'},  
            {"use_sim_time": False}, ],  
        remappings=[ 
            ('/cmd_vel_in', '/cmd_vel'), 
            ('/cmd_vel_out','/cmd_vel_navigation'), ],  
    ) 

    # twist_mux_node: mixing keyboard and navigation
    twistmux_params = os.path.join(get_package_share_directory("rmitbot_navigation"), "config", "twistmux.yaml") 
    twistmux_node = Node( 
        package='twist_mux', 
        executable='twist_mux', 
        name='twist_mux_node', 
        output='screen', 
        parameters=[
            twistmux_params,  
            {"use_sim_time": False},
        ], 
        remappings=[ 
            ('/cmd_vel_out', PythonExpression(["'/cmd_vel_unguarded' if '", LaunchConfiguration('guard'), "'.lower() in ('true', '1') else '/cmd_vel_mux'"]))], 
    ) 

    # ED3 (Duy), from lesson 5: Xbox controller through twist_mux (joy:=true), hold LB to drive
    # (rmitbot_controller/config/xbox_teleop.yaml). teleop_twist_joy does not stamp, so twist_stamper does.
    config_teleop = os.path.join(get_package_share_directory("rmitbot_controller"), "config", "xbox_teleop.yaml")
    joy_node = Node(
        package=    'joy',
        executable= 'joy_node',
        name=       'joy_node',
        parameters=[
            config_teleop,
            {"use_sim_time": False}, ],
        condition=  IfCondition(LaunchConfiguration('joy')),
    )
    teleop_joy = Node(
        package=    'teleop_twist_joy',
        executable= 'teleop_node',
        name=       'teleop_twist_joy_node',
        parameters=[
            config_teleop,
            {"use_sim_time": False}, ],
        remappings=[('cmd_vel', '/cmd_vel_joystick_unstamped')],
        condition=  IfCondition(LaunchConfiguration('joy')),
    )
    twist_stamper_joystick = Node(
        package=    'twist_stamper',
        executable= 'twist_stamper',
        name=       'twist_stamper_joystick',
        parameters=[
            {'frame_id': 'base_footprint'},
            {"use_sim_time": False}, ],
        remappings=[
            ('/cmd_vel_in', '/cmd_vel_joystick_unstamped'),
            ('/cmd_vel_out','/cmd_vel_joystick'), ],
        condition=  IfCondition(LaunchConfiguration('joy')),
    )

    # [NOTE]
    # - 'accel_limit' runs after twist_mux to limit acceleration to 0.5 m/s^2 for all inputs (see our proposal and final report for the why).
    # - It also ramps speed down smoothly when commands stop.
    # -----------------------------------------
    # [BUG] In this workspace '/cmd_vel' is Nav2's output, so the result must go to '/rmitbot_controller/cmd_vel'.
    accel_limit = Node(
        package=    'rmitbot_controller',
        executable= 'accel_limit.py',
        name=       'accel_limit',
        output=     'screen',
        parameters=[{"use_sim_time": False}],
        remappings=[
            ('cmd_vel_mux', '/cmd_vel_mux'),
            ('cmd_vel', '/rmitbot_controller/cmd_vel'),
        ],
    )

    decide = Node(
        package = 'rmitbot_navigation',
        executable = 'decide.py',
        name= 'decide',
        output='screen',
        parameters=[{"use_sim_time": False}, {'keep': 'right'}],
        remappings=[
            ('odom', '/odometry/filtered'),
            ('cmd_vel_navigation_unstamped', '/cmd_vel'),
        ],
        condition= IfCondition(LaunchConfiguration('guard')),
    )

    return LaunchDescription([ 
        DeclareLaunchArgument('guard', default_value='false'), # [NOTE] true needs the lidar
        decide,
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
        DeclareLaunchArgument('keyboard', default_value='true'),
        accel_limit,
        twistmux_node,  
        teleop_keyboard,
        twist_stamper_node, 
        joy_node,
        teleop_joy,
        twist_stamper_joystick,
    ]) 