#!/bin/bash
# Drives the robot through a random hospital ward, without windows, about 2 to 5 min.   bash run.sh normal|hard|impossible|hospital_normal|hospital_hard|hospital_impossible SEED [OUT_DIR]
# NAV_PARAMS=FILE tests another Nav2 yaml, WINDOW=1 shows Gazebo, FILM=1 makes OUT_DIR/film.mp4 (fast, from above), ONLY=pharmacy drives only to the rack and back, ROUGH=1 makes it less perfect (racks not exactly on the map, robot not exactly at the dock). Runs lesson 5's packages as they are; run at most two at once (F28).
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
export LIFT_MAX=$(sed -n 's/^ *lift_max: *\([0-9.]*\).*/\1/p' "$WS/src/rmitbot_controller/config/rmitbot_controller.yaml")      # m, where the top switch is
export PYTHONDONTWRITEBYTECODE=1 ROS_DOMAIN_ID=${WARD_DOMAIN:-$((60 + RANDOM % 15))} GZ_PARTITION=ward_$$ GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
python3 "$HERE/make_ward.py" "$LEVEL" "$SEED" "$OUT" || exit 1
if [[ $LEVEL == hospital* && ${LOCALIZER:-slam} == slam ]]; then      # slam_toolbox on a saved map: 2 to 3 cm wrong where AMCL was 6 to 29 (F48). map_drive.py makes that map, as you would with the Xbox pad (40 s)
  MAP=${SLAM_MAP:-$OUT/slam_map}; [[ -f $MAP.align ]] || STEP=.12 timeout 170 python3 "$HERE/../amcl_replay/map_drive.py" "$OUT" "$MAP" "$HERE/../amcl_replay/u_slam_angle_blur.yaml" > "$OUT/map_drive.txt" 2>&1
  START=$(python3 -c "import json,math; x,y,a=json.load(open('$MAP.align')); print([round(v,4) for v in (-(math.cos(a)*x+math.sin(a)*y), math.sin(a)*x-math.cos(a)*y, math.pi-a)])"); cp "$MAP.align" "$OUT/align.json"      # the dock on that map
fi
gz sim $([[ ${WINDOW:-0} == 1 ]] || echo -s) -r -v 2 "$OUT/ward.sdf" > "$OUT/gz.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU --ros-args -r /imu:=/imu_raw > "$OUT/bridge.log" 2>&1 &
python3 "$HERE/../health/gyro_zero.py" --ros-args -p use_sim_time:=true > "$OUT/gyro_zero.log" 2>&1 &      # /imu_raw -> /imu without the gyro's own drift (F51)
ros2 run ros_gz_bridge parameter_bridge /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan --ros-args -r __node:=lidar_bridge > "$OUT/bridge_scan.log" 2>&1 &      # by itself, so that FAULT=lidar can stop it
python3 "$HERE/../health/health.py" --ros-args -p use_sim_time:=true -r imu:=imu_raw > "$OUT/health.log" 2>&1 &
[[ $LEVEL == hospital* && $GIVE_WAY != 0 ]] && python3 "$HERE/../delivery/${BRAIN:-decide}.py" --ros-args -p use_sim_time:=true -p keep:=${KEEP:-right} -r cmd_vel_mux:=$(grep -q cmd_vel_mux "$WS/src/rmitbot_navigation/launch/twistmux.launch.py" && echo cmd_vel_mux || echo cmd_vel) > "$OUT/give_way.log" 2>&1 &
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
[[ -d $WS/install/rmitbot_vision ]] && { source "$HOME/ros2_env/apriltag_ws/install/setup.bash"; source "$WS/install/setup.bash"      # a robot with a camera (lesson 6 and later): it docks with the AprilTag on rack G
  ros2 run ros_gz_bridge parameter_bridge /camera/image@sensor_msgs/msg/Image[gz.msgs.Image /camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo --ros-args -r __node:=camera_bridge > "$OUT/bridge_camera.log" 2>&1 &
  ros2 launch rmitbot_vision apriltag.launch.py > "$OUT/vision.log" 2>&1 & }
DOCK=$([[ $LEVEL == hospital* ]] && echo 3.1416 || echo 0)      # hospital: nose out of the dock, parallel to rack J
CROOKED=${CROOKED:-$([[ $LEVEL == hospital* ]] && echo $((RANDOM % 5 - 2)) || echo 0)}      # nobody parks it exactly: -2, -1, 0, 1 or 2 degrees off, and it does not know
echo "starts $CROOKED deg crooked" > "$OUT/crooked.txt"
ros2 run ros_gz_sim create -topic robot_description -name rmitbot -Y ${ROUGH:+3.2216 -x .05 -y -.04}$([[ $ROUGH ]] || python3 -c "import math; print($DOCK + math.radians($CROOKED))") > "$OUT/create.log" 2>&1
ros2 launch rmitbot_localization localization.launch.py > "$OUT/ekf.log" 2>&1 &
printf "#!/bin/sh\nexec sleep 100000\n" > "$OUT/bin/xterm"; chmod +x "$OUT/bin/xterm"      # no keyboard window
NAVI=$WS/src/rmitbot_navigation; sed "/^    topics:/a\\      give_way:\n        topic: cmd_vel_give_way\n        priority: 8\n        timeout: 0.3" "$NAVI/config/twistmux.yaml" > "$OUT/twistmux.yaml"      # more than Nav2 (5), less than the pad and the keyboard
sed "s#^    twistmux_params = .*#    twistmux_params = '$OUT/twistmux.yaml'#" "$NAVI/launch/twistmux.launch.py" > "$OUT/twistmux.launch.py"; WHEELS=$(grep -q cmd_vel_mux "$OUT/twistmux.launch.py" && echo cmd_vel_mux || echo cmd_vel); [[ $LEVEL == hospital* && $GIVE_WAY != 0 ]] && sed -i "s/('cmd_vel_out', '$WHEELS')/('cmd_vel_out', 'cmd_vel_unguarded')/" "$OUT/twistmux.launch.py"      # give_way.py checks every command for the wheels
PATH=$OUT/bin:$PATH ros2 launch "$OUT/twistmux.launch.py" > "$OUT/twistmux.log" 2>&1 &
if [[ $START ]]; then
  ros2 run nav2_map_server map_server --ros-args -p use_sim_time:=true -p yaml_filename:="$MAP.yaml" > "$OUT/map.log" 2>&1 &
  ros2 run slam_toolbox localization_slam_toolbox_node --ros-args --params-file "$HERE/../amcl_replay/u_slam_angle_blur.yaml" -p mode:=localization -p map_file_name:="$MAP" -p map_start_pose:="$START" -r map:=slam_map > "$OUT/slam.log" 2>&1 &
  (for step in "configure inactive" "activate active"; do for node in map_server slam_toolbox; do set -- $step; for _ in {1..20}; do timeout 5 ros2 lifecycle get /$node 2>&1 | grep -q "^$2" && break; timeout 10 ros2 lifecycle set /$node $1; sleep .5; done; done; done) > "$OUT/slam_start.log" 2>&1 &      # not Nav2's lifecycle manager: it asks once, and waits for ever when the answer gets lost or loading the map takes longer (both seen)
elif [[ $LEVEL == normal || $LEVEL == hospital* ]]; then     # known map: the saved map and AMCL instead of SLAM
  ros2 run nav2_map_server map_server --ros-args -p use_sim_time:=true -p yaml_filename:="$OUT/ward_map.yaml" > "$OUT/map.log" 2>&1 &
  ros2 run nav2_amcl amcl --ros-args --params-file "${AMCL:-$HERE/amcl.yaml}" > "$OUT/amcl.log" 2>&1 &
  ros2 run nav2_lifecycle_manager lifecycle_manager --ros-args -r __node:=lifecycle_manager_map -p use_sim_time:=true -p autostart:=true -p node_names:="[map_server, amcl]" > "$OUT/map_manager.log" 2>&1 &
else ros2 launch rmitbot_mapping mapping.launch.py > "$OUT/slam.log" 2>&1 & fi
sleep 5
sed "s#^    nav_config_file = .*#    nav_config_file = '$(realpath "${NAV_PARAMS:-$([[ $LEVEL == hospital* ]] && echo "$HERE/nav2_hospital.yaml" || echo "$WS/src/rmitbot_navigation/config/nav2_params.yaml")}")'#" "$WS/src/rmitbot_navigation/launch/nav.launch.py" > "$OUT/nav.launch.py"
sed "s#BT_FOLDER#$HERE#" "${NAV_PARAMS:-$HERE/nav2_hospital.yaml}" > "$OUT/nav2.yaml"; grep -q BT_FOLDER "${NAV_PARAMS:-$HERE/nav2_hospital.yaml}" && [[ $LEVEL == hospital* ]] && sed -i "s#^    nav_config_file = .*#    nav_config_file = '$OUT/nav2.yaml'#" "$OUT/nav.launch.py"
# [NOTE] Nav2's lifecycle manager asks every node once. On a busy computer an answer can get lost, then it waits for ever: start it again
(for try in 1 2 3; do ros2 launch "$OUT/nav.launch.py" > "$OUT/nav.log" 2>&1 & NAV=$!
  for _ in {1..12}; do sleep 2; timeout 5 ros2 lifecycle get /bt_navigator 2>/dev/null | grep -q "^active" && exit; done
  echo "Nav2 hangs at the start: again" >> "$OUT/nav_again.log"; pkill -TERM -P $NAV; kill -KILL $NAV; sleep 3; done) &      # its nodes and then itself. Not -INT: a program started with & ignores that, then two Nav2 run at once
python3 "$HERE/../lesson5_nav/load_sample.py" $$ "$OUT" &
[[ -n $REC ]] && { python3 "$HERE/../amcl_replay/record.py" "$OUT/rec.pkl" "$REC" > "$OUT/rec.log" 2>&1 & RECORDER=$!; }      # REC=300: keep 300 s of lidar and odometry, to try other AMCL settings on afterwards
[[ -n $FILM ]] && { Xephyr :$((ROS_DOMAIN_ID + 20)) -screen 960x1010 -no-host-grab -title "ward film" > "$OUT/xephyr.log" 2>&1 & sleep 2; xset dpms force off      # RViz on its own hidden screen, film.py puts it beside the picture from Gazebo
  DISPLAY=:$((ROS_DOMAIN_ID + 20)) rviz2 -d "$HERE/film.rviz" --ros-args -p use_sim_time:=true > "$OUT/rviz.log" 2>&1 &
  RVIZ=:$((ROS_DOMAIN_ID + 20)) python3 "$HERE/film.py" "$OUT/film.mp4" "$OUT" "${FAST:-4}" > "$OUT/film.log" 2>&1 & CAMERA=$!; }
python3 "$HERE/ward_check.py" "$OUT" "$OUT" | tee "$OUT/summary.txt"; rc=${PIPESTATUS[0]}
[[ -n $RECORDER ]] && { kill -TERM $RECORDER; wait $RECORDER; }      # it needs about 10 s to save
[[ -n $CAMERA ]] && { kill -INT $CAMERA; wait $CAMERA; }
python3 "$HERE/../lesson5_nav/load_sample.py" show "$OUT" > "$OUT/load.txt"
exit $rc
