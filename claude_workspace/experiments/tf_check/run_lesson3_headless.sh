#!/bin/bash
# Lesson 3 headless (no windows), own ROS domain and Gazebo partition: Gazebo server, /clock + /imu bridge,
# controllers, EKF, robot. Used on 22 Dec 2026 to find why the --sim test saw no odom -> base_footprint (F14).
# Usage: bash run_lesson3_headless.sh  (prints the domain; stop with: kill -- -<pgid printed>)
WS=${WS:-$HOME/Downloads/ROS2/lesson3_ws}
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-91} GZ_PARTITION=${GZ_PARTITION:-tfcheck_$$}
source "$WS/install/setup.bash"
export GZ_SIM_RESOURCE_PATH="$WS/install/rmitbot_description/share"
for w in "${CONDA_PREFIX:-/x}/share/gz/gz-sim8/worlds/empty.sdf" /opt/ros/jazzy/opt/gz_sim_vendor/share/gz/gz-sim8/worlds/empty.sdf; do [[ -f $w ]] && break; done
echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID GZ_PARTITION=$GZ_PARTITION pgid=$$"
gz sim -s -r -v 2 "$w" &
ros2 run ros_gz_bridge parameter_bridge "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock" "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU" &
ros2 launch rmitbot_controller controller.launch.py &
ros2 launch rmitbot_localization localization.launch.py &
sleep 6; ros2 run ros_gz_sim create -topic robot_description -name rmitbot
wait
