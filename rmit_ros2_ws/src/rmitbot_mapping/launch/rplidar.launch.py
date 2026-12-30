import os
from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():

    return LaunchDescription([

        Node(
            package='rplidar_ros',
            executable='rplidar_composition',
            output='screen',
            parameters=[{
                'serial_port': '/dev/rplidar',
                'frame_id': 'laser_link',
                'angle_compensate': True,
                'scan_mode': 'Sensitivity', # [NOTE] Measured on our A1M8: 8% of the points missing in Sensitivity vs. 53% in Standard
                'use_sim_time': False, # This is important for simulation/hardware
            }],
            remappings=[('scan', '/scan_raw')],
        ),
        # [NOTE] The lidar sees our own mast. This filter takes out everything inside the outline of the robot: /scan_raw -> /scan.
        Node(
            package='laser_filters',
            executable='scan_to_scan_filter_chain',
            output='screen',
            parameters=[os.path.join(get_package_share_directory('rmitbot_mapping'), 'config', 'lidar_filter.yaml')],
            remappings=[('scan', '/scan_raw'), ('scan_filtered', '/scan')],
        )
    ])