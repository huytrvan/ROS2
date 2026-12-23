#!/usr/bin/env bash
# What does a door strip do to the robot?   bash run.sh [HEIGHT_M=0.0127] [OUT_DIR] [side]     side: crosses it sideways. About 2 min, no windows. LESSON5_WS=DIR tests a copy.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; for _ in {1..8}; do sleep .5; [[ -z $(pgrep -g $$ | grep -vx $$) ]] && return; done; kill -9 $(pgrep -g $$ | grep -vx $$) 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); H=${1:-0.0127}; OUT=$(realpath -m "${2:-$REPO/logs/bumps/$H}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"; else source /opt/ros/jazzy/setup.bash; fi
WS=${LESSON5_WS:-$REPO/lesson5_ws}; source "$WS/install/setup.bash"
export PYTHONDONTWRITEBYTECODE=1 ROS_DOMAIN_ID=${BUMP_DOMAIN:-$((60 + RANDOM % 15))} GZ_PARTITION=bump_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
PYTHONPATH=$HERE/../random_ward:$PYTHONPATH python3 - "$H" > "$OUT/bump.sdf" <<'P'
import sys, make_ward as m
print(m.sdf(dict(walls=[], things=[], walkers=[], bumps=[(0, 0, 3.0, True, float(sys.argv[1]))])).replace('world name="ward"', 'world name="bump"'))
P
gz sim -s -r -v 2 "$OUT/bump.sdf" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot -x -0.65 $([[ ${3:-} == side ]] && echo "-Y 1.5708") > "$OUT/create.log" 2>&1
python3 "$HERE/bump_check.py" "$H" "$OUT" ${3:-} | tee "$OUT/summary.txt"
