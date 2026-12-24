#!/bin/bash
# Gazebo window + Nav2 in a random ward with a known map, and they stay open (no test, no goals sent). For driving it yourself.
#   bash stay_open.sh [SEED]          Stop: Ctrl-C here, or close the Gazebo window. NAV_PARAMS=FILE uses another Nav2 yaml.
# Same start-up as run.sh "normal", but on the normal ROS_DOMAIN_ID, so any terminal can talk to it. 24 Dec 2026.
# Send a goal (x y in metres, map frame, robot starts at 0 0):
#   ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose "{pose: {header: {frame_id: map}, pose: {position: {x: 0.0, y: 1.9}, orientation: {w: 1.0}}}}"
if [[ ${1:-} != --inner ]]; then           # the programs get their own group, so one stop ends them all
  lock=$(cd "$(dirname "$0")/../../.." && pwd)/logs/stay_open.lock; mkdir -p "$(dirname "$lock")"; exec 9> "$lock"      # two copies would fight over the same topics
  flock -n 9 || { echo "Already running in another terminal. Stop that one first (Ctrl-C there, or close its Gazebo window)."; exit 1; }
  setsid bash "$0" --inner "$@" & inner=$!
  trap 'kill -TERM $inner 2>/dev/null' INT TERM HUP
  wait $inner; wait $inner 2>/dev/null; exit 0
fi
shift
cleanup() {
  trap '' TERM; echo "Stopping ..."; local sim; sim=$(pgrep -P "${GZ:-0}")    # Gazebo's server and window sit in groups of their own
  kill $sim 2>/dev/null; kill -- -$$ 2>/dev/null
  for _ in {1..8}; do sleep .5; [[ -z $(pgrep -g $$ | grep -vx $$) && -z $(ps -o pid= -p "${sim//$'\n'/,}" 2>/dev/null) ]] && return; done
  kill -9 $sim $(pgrep -g $$ | grep -vx $$) 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); SEED=${1:-2}
OUT=$REPO/logs/random_ward/open_$SEED; mkdir -p "$OUT/bin"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=${LESSON5_WS:-$REPO/lesson5_ws}; source "$WS/install/setup.bash"
export PYTHONDONTWRITEBYTECODE=1 GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
python3 "$HERE/make_ward.py" normal "$SEED" "$OUT" || exit 1
gz sim -r -v 2 "$OUT/ward.sdf" > "$OUT/gz.log" 2>&1 & GZ=$!
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
ros2 launch rmitbot_localization localization.launch.py > "$OUT/ekf.log" 2>&1 &
printf "#!/bin/sh\nexec sleep 100000\n" > "$OUT/bin/xterm"; chmod +x "$OUT/bin/xterm"      # no keyboard window
PATH=$OUT/bin:$PATH ros2 launch rmitbot_navigation twistmux.launch.py > "$OUT/twistmux.log" 2>&1 &
ros2 run nav2_map_server map_server --ros-args -p use_sim_time:=true -p yaml_filename:="$OUT/ward_map.yaml" > "$OUT/map.log" 2>&1 &
ros2 run nav2_amcl amcl --ros-args --params-file "$HERE/amcl.yaml" -p set_initial_pose:=true > "$OUT/amcl.log" 2>&1 &      # start pose 0 0
ros2 run nav2_lifecycle_manager lifecycle_manager --ros-args -r __node:=lifecycle_manager_map -p use_sim_time:=true -p autostart:=true -p node_names:="[map_server, amcl]" > "$OUT/map_manager.log" 2>&1 &
sleep 5
sed "s#^    nav_config_file = .*#    nav_config_file = '$(realpath "${NAV_PARAMS:-$WS/src/rmitbot_navigation/config/nav2_params.yaml}")'#" "$WS/src/rmitbot_navigation/launch/nav.launch.py" > "$OUT/nav.launch.py"
ros2 launch "$OUT/nav.launch.py" > "$OUT/nav.log" 2>&1 &
echo "Gazebo and Nav2 are starting (logs: $OUT). Stop with Ctrl-C or by closing the Gazebo window."
wait $GZ
