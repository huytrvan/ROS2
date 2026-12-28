#!/bin/bash
# The whole Thursday run without the robot, about 5 min: the real rpi.launch.py full:=true (only the ESP32 and the lidar driver taken out), pretend world.
# bash run.sh OUT_DIR DOMAIN      WS=built copy of rmit_ros2_ws. PEOPLE=0..3, MAP_PEOPLE=1 (they walk while mapping too), SEED=1, ESP=0 (no second ESP32: typed by hand)
HERE=$(cd "$(dirname "$0")" && pwd); OUT=$(realpath -m "$1"); mkdir -p "$OUT/ros"; WS=${WS:-$HERE/../../../rmit_ros2_ws}
source /opt/ros/jazzy/setup.bash; [[ -z $EXTRA ]] || export AMENT_PREFIX_PATH=$EXTRA:$AMENT_PREFIX_PATH LD_LIBRARY_PATH=$EXTRA/lib:$LD_LIBRARY_PATH      # EXTRA = a package unpacked without installing it
source "$WS/install/setup.bash"; export ROS_DOMAIN_ID=$2 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_HOME=$OUT/ros PYTHONDONTWRITEBYTECODE=1
B=$WS/src/rmitbot_bringup/launch/rpi.launch.py; sed -E '/^        controller, *$/d; s/^    rplidar = .*/    rplidar = IncludeLaunchDescription("OUTDIR\/filter.launch.py", condition=full)/; s#OUTDIR#'"$OUT"'#' "$B" > "$OUT/rpi.launch.py"
python3 - "$WS/src/rmitbot_mapping/launch/rplidar.launch.py" "$OUT/filter.launch.py" <<'P'
import re, sys
s = open(sys.argv[1]).read(); i = s.index("        Node(\n            package='rplidar_ros'"); j = s.index("        Node(\n            package='laser_filters'"); open(sys.argv[2], 'w').write(s[:i] + s[j:])
P
setsid ros2 launch "$OUT/rpi.launch.py" full:=true > "$OUT/launch.log" 2>&1 & L=$!
timeout 560 python3 -u "$HERE/pretend_world.py" "$OUT" 2>&1 | grep --line-buffered -v RTPS_TRANSPORT | tee "$OUT/summary.txt"; rc=${PIPESTATUS[0]}
kill -INT -- -$L 2>/dev/null; sleep 3; kill -KILL -- -$L 2>/dev/null
grep -E "ERROR|FATAL|died|Traceback" "$OUT/launch.log" | cut -c1-200 | sort | uniq -c | sort -rn | head -8; exit $rc
