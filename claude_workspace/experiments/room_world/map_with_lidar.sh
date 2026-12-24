#!/bin/bash
# Map a room with the lidar alone (no robot, no wheel odometry): RPLIDAR on a cart or chair, pushed slowly by hand.
# slam_toolbox tracks the motion by matching scans; it is told the odometry never moves (static odom -> base_link),
# so it must add a scan every 0.2 s instead of every 0.5 m / 0.5 rad as in slam.yaml. Then the map is saved, and
# make_world.py turns it into a Gazebo world. 22 Dec 2026. Tested in Gazebo only (see room_to_gazebo.md).
#
# Usage, on huy-vm or the Pi (needs the lidar's serial port: dialout group), lidar plugged in:
#     bash map_with_lidar.sh [OUT_DIR]          default OUT_DIR: logs/room_map/<date>
#   Wait for "Mapping", push the lidar slowly (walking pace or slower, turn gently), finish where you started, press Enter.
#   RViz opens by itself. All scans are recorded too (OUT_DIR/bag), so a bad map can be made again without the lidar:
#     SOURCE=topic SIM=1 RVIZ=1 bash map_with_lidar.sh     and, when it waits for /scan:  ROS_DOMAIN_ID=42 ros2 bag play OUT_DIR/bag --clock
# Options (environment):
#   PORT=/dev/ttyUSB0   lidar port (default: /dev/rplidar, else the first /dev/ttyUSB*)
#   SCAN_MODE=...       driver scan mode (default: Sensitivity, 8% of the points missing on our A1M8 against 53% in Standard)
#   SOURCE=topic        do not start the driver; use an existing /scan (Gazebo test)
#   BASE=base_link LASER=laser   frame names; LASER_TF=0: do not publish base -> laser (the robot model does)
#   SIM=1               use_sim_time (Gazebo)        DURATION=s   stop after s seconds instead of Enter
#   WORLD=0             do not make the Gazebo world at the end       RVIZ=0|1   BAG=0   no recording
#   ROS_DOMAIN_ID=42    default, so a Gazebo robot on the normal domain cannot mix its /scan into the map
set -u
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/logs/room_map/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
if ! command -v ros2 >/dev/null; then
  if [[ -x $HOME/ros2_env/bin/micromamba ]]; then export MAMBA_ROOT_PREFIX=$HOME/ros2_env
    eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
  else set +u; source /opt/ros/jazzy/setup.bash; set -u; fi      # [BUG] the ROS setup file stops under "set -u"
fi
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-42}
SOURCE=${SOURCE:-rplidar}; RVIZ=${RVIZ:-$([[ $SOURCE == rplidar && -n ${DISPLAY:-} ]] && echo 1 || echo 0)}; BASE=${BASE:-base_link}; LASER=${LASER:-laser}; SIM=${SIM:-0}
pids=()
cleanup() {   # "ros2 run" starts the real program as its child: stop both, or the driver keeps the port
  local all=("${pids[@]}") p; for p in "${pids[@]}"; do all+=($(pgrep -P "$p")); done; (( ${#all[@]} )) || return
  kill -INT "${all[@]}" 2>/dev/null; sleep 2; kill "${all[@]}" 2>/dev/null; sleep 1; kill -9 "${all[@]}" 2>/dev/null; }
trap cleanup EXIT; trap 'exit 130' INT TERM
st=$([[ $SIM == 1 ]] && echo true || echo false)

if [[ $SOURCE == rplidar ]]; then
  PORT=${PORT:-$( [[ -e /dev/rplidar ]] && echo /dev/rplidar || ls /dev/ttyUSB* 2>/dev/null | head -1 )}
  [[ -n $PORT ]] || { echo "No lidar port (/dev/rplidar or /dev/ttyUSB*): is it plugged in?"; exit 1; }
  if [[ ! -w $PORT && -z ${VIA_SG:-} ]] && getent group dialout | grep -qw "$USER"; then      # in the group, but not logged in again since
    export VIA_SG=1 PORT; exec sg dialout -c "bash $(printf '%q ' "$HERE/map_with_lidar.sh" "$OUT")"; fi
  [[ -r $PORT && -w $PORT ]] || { echo "No read/write on $PORT: join 'dialout' (sudo usermod -aG dialout \$USER, log in again), or use huy-vm / the Pi."; exit 1; }
  args=(-p serial_port:="$PORT" -p serial_baudrate:=115200 -p frame_id:="$LASER" -p angle_compensate:=true)
  args+=(-p scan_mode:="${SCAN_MODE:-Sensitivity}")
  ros2 run rplidar_ros rplidar_composition --ros-args "${args[@]}" > "$OUT/rplidar.log" 2>&1 & pids+=($!)
fi
# odometry that never moves, and the lidar at the base (its height does not matter for a 2D map)
ros2 run tf2_ros static_transform_publisher --frame-id odom --child-frame-id "$BASE" --ros-args -p use_sim_time:=$st > "$OUT/tf_odom.log" 2>&1 & pids+=($!)
if [[ ${LASER_TF:-1} == 1 ]]; then
  ros2 run tf2_ros static_transform_publisher --frame-id "$BASE" --child-frame-id "$LASER" --ros-args -p use_sim_time:=$st > "$OUT/tf_laser.log" 2>&1 & pids+=($!)
fi
# slam_toolbox: the team's slam.yaml (lesson 4) with the lidar-only changes
python3 - "$REPO/lesson4_ws/src/rmitbot_mapping/config/slam.yaml" "$OUT/slam_params.yaml" "$BASE" "$st" <<'PY'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1])); p = d['slam_toolbox']['ros__parameters']
p.update(base_frame=sys.argv[3], odom_frame='odom', map_frame='map', scan_topic='/scan', mode='mapping',
         use_sim_time=sys.argv[4] == 'true',
         minimum_travel_distance=0.0, minimum_travel_heading=0.0,   # odometry never moves: add scans by time instead
         minimum_time_interval=0.2, map_update_interval=2.0, enable_interactive_mode=False)
yaml.safe_dump(d, open(sys.argv[2], 'w'))
PY
ros2 run slam_toolbox async_slam_toolbox_node --ros-args --params-file "$OUT/slam_params.yaml" > "$OUT/slam.log" 2>&1 & pids+=($!)
# [BUG] In Jazzy slam_toolbox is a lifecycle node: started with ros2 run it waits, unconfigured, and never makes a map.
# online_async_launch.py (lesson 4) configures and activates it; here we do it by hand.
for _ in $(seq 20); do timeout 5 ros2 lifecycle get /slam_toolbox >/dev/null 2>&1 && break; sleep 1; done
if timeout 5 ros2 lifecycle get /slam_toolbox 2>/dev/null | grep -q unconfigured; then
  timeout 20 ros2 lifecycle set /slam_toolbox configure >/dev/null && timeout 20 ros2 lifecycle set /slam_toolbox activate >/dev/null ||
    { echo "Could not configure/activate slam_toolbox (see $OUT/slam.log)"; exit 1; }
fi

for _ in $(seq 30); do timeout 3 ros2 topic echo --once /scan --field header.frame_id >/dev/null 2>&1 && break; sleep 1; done
timeout 3 ros2 topic echo --once /scan --field header.frame_id >/dev/null 2>&1 || { echo "No /scan after 30 s (see $OUT/rplidar.log)"; exit 1; }
[[ ${BAG:-1} == 1 ]] && { ros2 bag record -o "$OUT/bag" /scan > "$OUT/bag.log" 2>&1 & pids+=($!); }
[[ $RVIZ == 1 ]] && { rviz2 -d "$HERE/room_map.rviz" --ros-args -p use_sim_time:=$st > "$OUT/rviz.log" 2>&1 & pids+=($!); }
echo "Mapping. Push the lidar slowly round the room, finish where you started."
if [[ -n ${DURATION:-} ]]; then sleep "$DURATION"; else read -r -p "Press Enter to save the map... " _; fi

ros2 run nav2_map_server map_saver_cli -f "$OUT/room_map" --ros-args -p use_sim_time:=$st -p save_map_timeout:=10.0 > "$OUT/map_saver.log" 2>&1
[[ -f $OUT/room_map.yaml ]] || { echo "Map not saved (see $OUT/map_saver.log, $OUT/slam.log)"; exit 1; }
echo "Map: $OUT/room_map.yaml (.pgm)"
if [[ ${WORLD:-1} == 1 ]]; then python3 "$HERE/make_world.py" "$OUT/room_map.yaml" "$OUT"; fi
