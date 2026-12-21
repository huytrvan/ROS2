import os
from ament_index_python.packages import get_package_share_directory
from launch_ros.parameter_descriptions import ParameterValue
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.actions import RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, FindExecutable, LaunchConfiguration, PathJoinSubstitution
from launch.conditions import IfCondition, UnlessCondition # ED3

from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# ros2 launch rmitbot_controller controller.launch.py

def generate_launch_description():
    
    # Path to the controller config file
    pkg_path_controller =   get_package_share_directory("rmitbot_controller")
    config_controller =    os.path.join(pkg_path_controller, 'config', 'rmitbot_controller.yaml')

    # Path to the package
    pkg_path_description = get_package_share_directory("rmitbot_description")
    urdf_path = os.path.join(pkg_path_description, 'urdf', 'rmitbot.urdf.xacro')
    # ED3: use_sim_time:=true runs the Gazebo version (lesson 6): the URDF uses
    # gz_ros2_control, Gazebo runs the controller manager, and the IMU comes
    # from the Gazebo bridge. Default false = the real robot, as in lesson 10.
    use_sim_time = LaunchConfiguration('use_sim_time')
    # [NOTE] payload_mass / payload_z go to the xacro, so a tipping run is: ros2 launch ... payload_mass:=2.5
    # [BUG] Command() glues its pieces together with no spaces, so each piece needs its leading or trailing space.
    robot_description = ParameterValue(Command(['xacro ', urdf_path, ' use_sim:=', use_sim_time, ' payload_mass:=', LaunchConfiguration('payload_mass'), ' payload_z:=', LaunchConfiguration('payload_z')]), value_type=str)
    # Publish the robot static TF from the urdf
    robot_state_publisher = Node(
        package=    "robot_state_publisher",
        executable= "robot_state_publisher",
        parameters=[{"use_sim_time": use_sim_time, 
                     "robot_description": robot_description}],
        )
    
    # controller manager node
    controller_manager = Node(
        package=        "controller_manager",
        executable=     "ros2_control_node",
        parameters=[{   "robot_description": robot_description,
                        "use_sim_time": False},
                        config_controller, 
        ],
        condition=UnlessCondition(use_sim_time), # ED3: in Gazebo, gz_ros2_control runs it
    )

    # joint_state_broadcaster (jsb): dynamic TF of the motor joints 
    joint_state_broadcaster_spawner = Node(
        package=    'controller_manager',
        executable= 'spawner',
        arguments=[ 'joint_state_broadcaster'],
        parameters=[{'use_sim_time': use_sim_time}], # ED3
    )
    
    # controller: IK from Cartesian speed to motor speed command
    controller_spawner = Node(
        package=    "controller_manager",
        executable= "spawner",
        arguments=[
            'mecanum_drive_controller','--param-file', config_controller,
            '--controller-ros-args', '-r mecanum_drive_controller/tf_odometry:=tf',
            '--controller-ros-args', '-r mecanum_drive_controller/reference:=cmd_vel',
            '--controller-ros-args', '-r mecanum_drive_controller/odometry:=odom',
            '--controller-ros-args', '-r mecanum_drive_controller/controller_state:=controller_state',
        ],
        parameters=[{'use_sim_time': use_sim_time}], # ED3
    )
    
    # [NOTE] Separate spawner for the lift (isolated from 'mecanum_drive_controller') so that if the lift controller fails to load, the base 'mecanum_drive_controller' can still drive (and vice versa). Simulation only.
    lift_controller_spawner = Node(
        package="controller_manager",
        executable="spawner",
        arguments=['lift_controller', '--param-file', config_controller],
        parameters=[{'use_sim_time': use_sim_time}],
        condition=IfCondition(use_sim_time),
    )

    # [NOTE] 'gz_ros2_control' only outputs a position command proportionally (sharp jump, with no speed limit), so this node turns a goal on /lift_goal into a smooth 'accelerate-cruise-brake' setpoint.
    lift_ramp = Node(
        package="rmitbot_controller",
        executable="lift_ramp.py",
        name="lift_ramp",
        parameters=[config_controller],
        condition=IfCondition(use_sim_time),
    )

    # controller must be spawned after the jsb
    controller_spawner_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            # on_exit=[controller_spawner],
            # [NOTE] Lift spawner and base controller start after 'joint_state_broadcaster'.
            on_exit=[controller_spawner, lift_controller_spawner, lift_ramp],
            )
        )
    
    imu_broadcaster = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            'imu_sensor_broadcaster', '--param-file', config_controller,
            '--controller-ros-args', '-r imu_sensor_broadcaster/imu:=imu',
        ],
        condition=UnlessCondition(use_sim_time), # ED3: in Gazebo, /imu comes from the bridge
    )
    
    imu_broadcaster_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=controller_spawner,
            on_exit=[imu_broadcaster],
            )
        )

    return LaunchDescription(
        [
            DeclareLaunchArgument('use_sim_time', default_value='false'), # ED3
            DeclareLaunchArgument('payload_mass', default_value='0.001', description='Payload on the tray, in kg (must be greater than 0)'),
            DeclareLaunchArgument('payload_z', default_value='0.06', description='Payload centre of mass in the carriage frame, in m'),
            robot_state_publisher, 
            controller_manager, 
            joint_state_broadcaster_spawner,
            controller_spawner_delayed,
            imu_broadcaster_delayed, 
        ]
    )