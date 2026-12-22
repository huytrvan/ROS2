#!/bin/bash
# Lesson 4 without windows: full robot (controllers, EKF, SLAM) drives a loop through ed3_room, saves the map, and
# compares scan and map with the real box positions in ed3_room.sdf. About 2.5 min. 22 Dec 2026.
# Usage: bash run.sh [OUT_DIR]     Own ROS_DOMAIN_ID and GZ_PARTITION; kills only what it started.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 2; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # by force after 2 s: some ROS programs ignore the stop signal
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/logs/lesson4_map/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then
  eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=$REPO/lesson4_ws; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=l4map_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
SDF=$WS/src/rmitbot_description/world/ed3_room.sdf
gz sim -s -r -v 2 "$SDF" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
ros2 launch rmitbot_localization localization.launch.py > "$OUT/ekf.log" 2>&1 &
ros2 launch rmitbot_mapping mapping.launch.py > "$OUT/slam.log" 2>&1 &
python3 "$HERE/drive_and_check.py" "$SDF" "$OUT" | tee "$OUT/summary.txt"
