#!/bin/bash
# Lesson 5 without windows: full robot with twist_mux and Nav2. tour: round trips past the wall end. events: a key press during driving,
# a box dropped on the path, and a goal nobody can reach (boxed in). Prints clearance, speed and the result. About 3 to 5 min each. 22 Dec 2026.
# Run at most two at once: four gave position errors of up to 1.3 m (F28).
# jerk: records speed and acceleration by hand and with Nav2 (jerk_check.py, jerk_plot.py). LESSON5_WS=DIR tests a copy, NAV_PARAMS=FILE another Nav2 yaml.
# accel: the largest acceleration in any situation against our hard limit 0.75 m/s2 (accel_check.py).
# Usage: bash run.sh tour|events|jerk|accel [OUT_DIR]     Own ROS_DOMAIN_ID and GZ_PARTITION; kills only what it started.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() {   # stop everything this test started; after 4 s by force, some ROS programs ignore the stop signal and then use a full core for ever
  trap '' TERM; kill -- -$$ 2>/dev/null
  for _ in {1..8}; do sleep .5; [[ -z $(pgrep -g $$ | grep -vx $$) ]] && return; done
  kill -9 $(pgrep -g $$ | grep -vx $$) 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
TEST=${1:-tour}; OUT=$(realpath -m "${2:-$REPO/logs/lesson5_nav/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then
  eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=${LESSON5_WS:-$REPO/lesson5_ws}; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=${LESSON5_DOMAIN:-$((60 + RANDOM % 15))} GZ_PARTITION=l5nav_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
SDF=$WS/src/rmitbot_description/world/ed3_room.sdf
gz sim -s -r -v 2 "$SDF" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
ros2 launch rmitbot_localization localization.launch.py > "$OUT/ekf.log" 2>&1 &
ros2 launch rmitbot_mapping mapping.launch.py > "$OUT/slam.log" 2>&1 &
mkdir -p "$OUT/bin"; printf "#!/bin/sh\nexec sleep 100000\n" > "$OUT/bin/xterm"; chmod +x "$OUT/bin/xterm"   # no keyboard window
PATH=$OUT/bin:$PATH ros2 launch rmitbot_navigation twistmux.launch.py > "$OUT/twistmux.log" 2>&1 &
sleep 5
NAV="rmitbot_navigation nav.launch.py"
if [[ -n ${NAV_PARAMS:-} ]]; then   # the same launch file with another yaml: tests settings without touching the lesson
  sed "s#^    nav_config_file = .*#    nav_config_file = '$(realpath "$NAV_PARAMS")'#" "$WS/src/rmitbot_navigation/launch/nav.launch.py" > "$OUT/nav.launch.py"; NAV=$OUT/nav.launch.py
fi
ros2 launch $NAV > "$OUT/nav.log" 2>&1 &
python3 "$HERE/load_sample.py" $$ "$OUT" &   # processor time and memory of every program
PY=nav_check.py; [[ $TEST == jerk ]] && PY=jerk_check.py; [[ $TEST == accel ]] && PY=accel_check.py
python3 "$HERE/$PY" "$SDF" "$OUT" "$TEST" | tee "$OUT/summary.txt"
python3 "$HERE/load_sample.py" show "$OUT" | tee "$OUT/load.txt"
