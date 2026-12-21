import os
from ament_index_python.packages import get_package_share_directory
from launch_ros.parameter_descriptions import ParameterValue
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.actions import RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, FindExecutable, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# ros2 launch rmitbot_controller controller.launch.py

def generate_launch_description():
    
    # Path to the controller config file
    pkg_path_controller = get_package_share_directory("rmitbot_controller")
    config_controller = os.path.join(pkg_path_controller, 'config', 'rmitbot_controller.yaml')

    # Path to the package
    pkg_path_description = get_package_share_directory("rmitbot_description")
    urdf_path = os.path.join(pkg_path_description, 'urdf', 'rmitbot.urdf.xacro')
    # [NOTE] payload_mass / payload_z go to the xacro, so a tipping run is: ros2 launch ... payload_mass:=2.5
    # [BUG] Command() glues its pieces together with no spaces, so 'xacro ' needs its trailing space.
    robot_description = ParameterValue(Command(['xacro ', urdf_path, ' payload_mass:=', LaunchConfiguration('payload_mass'), ' payload_z:=', LaunchConfiguration('payload_z')]), value_type=str)
    # Publish the robot static TF from the urdf
    robot_state_publisher = Node(
        package=    'robot_state_publisher',
        executable= 'robot_state_publisher',
        parameters=[{"robot_description": robot_description}]
        )

    # joint_state_broadcaster (jsb): dynamic TF of the motor joints 
    joint_state_broadcaster_spawner = Node(
        package=    'controller_manager',
        executable= 'spawner',
        arguments=[ 'joint_state_broadcaster'],
    )
    
    # controller: IK from Cartesian speed to motor speed command
    controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            'mecanum_drive_controller','--param-file', config_controller,
            '--controller-ros-args', '-r mecanum_drive_controller/tf_odometry:=tf',
            '--controller-ros-args', '-r mecanum_drive_controller/reference:=cmd_vel',
            '--controller-ros-args', '-r mecanum_drive_controller/odometry:=odom',
            '--controller-ros-args', '-r mecanum_drive_controller/controller_state:=controller_state',
        ],
        parameters=[{'use_sim_time': True}], 
    )
    
    # controller must be spawned after the jsb
    #---------------------------------------------------------------------------------
    # [NOTE] Separate spawner for the lift (isolated from 'mecanum_drive_controller') so that if the lift controller fails to load, the base 'mecanum_drive_controller' can still drive (and vice versa).
    lift_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            'lift_controller','--param-file', config_controller
        ],
    )
    # ---------------------------------------------------------------------------------

    # [NOTE] 'gz_ros2_control' only outputs a position command proportionally (sharp jump, with no speed limit), so this node turns a goal on /lift_goal into a smooth 'accelerate-cruise-brake' setpoint.
    lift_ramp = Node(
        package="rmitbot_controller",
        executable="lift_ramp.py",
        name="lift_ramp",
        parameters=[config_controller],
    )

    controller_spawner_after_jsb = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            # on_exit=[controller_spawner],
            # [NOTE] Lift spawner and base controller start after 'joint_state_broadcaster'.
            on_exit=[controller_spawner, lift_controller_spawner, lift_ramp],
            )
        )

    return LaunchDescription(
        [
            DeclareLaunchArgument('payload_mass', default_value='0.001', description='Payload on the tray, in kg (must be greater than 0)'),
            DeclareLaunchArgument('payload_z', default_value='0.06', description='Payload centre of mass in the carriage frame, in m'),
            robot_state_publisher, 
            joint_state_broadcaster_spawner,
            controller_spawner_after_jsb,
        ]
    )