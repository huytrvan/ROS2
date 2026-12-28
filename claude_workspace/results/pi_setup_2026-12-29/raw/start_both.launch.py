import os
from ament_index_python.packages import get_package_share_directory as d
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource as S
def generate_launch_description():
    return LaunchDescription([IncludeLaunchDescription(S(os.path.join(d(p), "launch", f))) for p, f in (("rmitbot_description", "rsp.launch.py"), ("rmitbot_controller", "controller.launch.py"))])
