#!/bin/bash
# Drives the robot through a random hospital ward, without windows, about 2 to 5 min.   bash run.sh normal|hard|impossible SEED [OUT_DIR]
# NAV_PARAMS=FILE tests another Nav2 yaml, WINDOW=1 shows Gazebo. Runs lesson 5's packages as they are; run at most two at once (F28).
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() {   # stop everything this test started; after 4 s by force, some ROS programs ignore the stop signal and then use a full core for ever
  trap '' TERM; kill -- -$$ 2>/dev/null
  for _ in {1..8}; do sleep .5; [[ -z $(pgrep -g $$ | grep -vx $$) ]] && return; done
  kill -9 $(pgrep -g $$ | grep -vx $$) 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); LEVEL=${1:?level}; SEED=${2:?seed}
OUT=$(realpath -m "${3:-$REPO/logs/random_ward/${LEVEL}_$SEED}"); mkdir -p "$OUT/bin"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=${LESSON5_WS:-$REPO/lesson5_ws}; source "$WS/install/setup.bash"
export PYTHONDONTWRITEBYTECODE=1 ROS_DOMAIN_ID=${WARD_DOMAIN:-$((60 + RANDOM % 15))} GZ_PARTITION=ward_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
python3 "$HERE/make_ward.py" "$LEVEL" "$SEED" "$OUT" || exit 1
gz sim $([[ ${WINDOW:-0} == 1 ]] || echo -s) -r -v 2 "$OUT/ward.sdf" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
ros2 launch rmitbot_localization localization.launch.py > "$OUT/ekf.log" 2>&1 &
printf "#!/bin/sh\nexec sleep 100000\n" > "$OUT/bin/xterm"; chmod +x "$OUT/bin/xterm"      # no keyboard window
PATH=$OUT/bin:$PATH ros2 launch rmitbot_navigation twistmux.launch.py > "$OUT/twistmux.log" 2>&1 &
if [[ $LEVEL == normal ]]; then            # known map: the saved map and AMCL instead of SLAM
  ros2 run nav2_map_server map_server --ros-args -p use_sim_time:=true -p yaml_filename:="$OUT/ward_map.yaml" > "$OUT/map.log" 2>&1 &
  ros2 run nav2_amcl amcl --ros-args --params-file "$HERE/amcl.yaml" > "$OUT/amcl.log" 2>&1 &
  ros2 run nav2_lifecycle_manager lifecycle_manager --ros-args -r __node:=lifecycle_manager_map -p use_sim_time:=true -p autostart:=true -p node_names:="[map_server, amcl]" > "$OUT/map_manager.log" 2>&1 &
else ros2 launch rmitbot_mapping mapping.launch.py > "$OUT/slam.log" 2>&1 & fi
sleep 5
sed "s#^    nav_config_file = .*#    nav_config_file = '$(realpath "${NAV_PARAMS:-$WS/src/rmitbot_navigation/config/nav2_params.yaml}")'#" "$WS/src/rmitbot_navigation/launch/nav.launch.py" > "$OUT/nav.launch.py"
ros2 launch "$OUT/nav.launch.py" > "$OUT/nav.log" 2>&1 &
python3 "$HERE/../lesson5_nav/load_sample.py" $$ "$OUT" &
python3 "$HERE/ward_check.py" "$OUT" "$OUT" | tee "$OUT/summary.txt"; rc=${PIPESTATUS[0]}
python3 "$HERE/../lesson5_nav/load_sample.py" show "$OUT" > "$OUT/load.txt"
exit $rc
