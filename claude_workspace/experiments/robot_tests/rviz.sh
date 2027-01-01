#!/bin/bash
# RViz on the laptop while the robot drives: bash rviz.sh [NAME OF THE PI]      It only looks: nothing in it can move the robot.
# The Pi lets only itself see its ROS. ROS_STATIC_PEERS asks it directly, no setting on the Pi is changed (tried 1 Jan 2027).
HERE=$(cd "$(dirname "$0")" && pwd); PI=${1:-pi}
source /opt/ros/jazzy/setup.bash
WS=$(cd "$HERE/../../../rmit_ros2_ws" && pwd); [[ -f $WS/install/setup.bash ]] && source "$WS/install/setup.bash"      # the shape of the robot
IP=$(getent ahostsv4 "$(ssh -G "$PI" | awk '/^hostname /{print $2}')" | awk 'NR==1{print $1}')
[[ -n $IP ]] || { echo "The Pi \"$PI\" is not found. Is it on, and is Tailscale running?"; exit 1; }
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_STATIC_PEERS=$IP
exec rviz2 -d "$HERE/demo.rviz" --ros-args --log-level error
