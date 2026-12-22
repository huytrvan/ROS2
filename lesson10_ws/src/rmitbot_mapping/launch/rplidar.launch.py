import os
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():

    return LaunchDescription([

        Node(
            package=    'rplidar_ros',
            executable= 'rplidar_composition',
            output=     'screen',
            parameters=[{
                'serial_port': '/dev/rplidar',
                'frame_id': 'laser_link',
                'angle_compensate': True,
                'scan_mode': 'Sensitivity', # [NOTE] Measured on our A1M8: 8% of the points missing in Sensitivity vs. 53% in Standard
                'use_sim_time': False, # This is important for simulation/hardware
            }]
        )
    ])