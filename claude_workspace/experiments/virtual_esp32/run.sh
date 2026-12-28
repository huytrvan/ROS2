#!/usr/bin/env bash
# Lesson 7 without the robot: the lesson's own launch file against a pretend ESP32 that runs Harry's firmware. About 1 minute.
# bash run.sh [FIRMWARE_DIR] [OUT]    WS=... for another workspace than lesson7_ws, CASES="drive crash" for some cases only
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); REPO=$(realpath "$HERE/../../..")
FW=${1:-$HOME/[Study] Course Tutor/ED3/Sources/Team-KISS-ED3/DC Motor Control}; OUT=$(realpath -m "${2:-$REPO/logs/virtual_esp32}"); WS=${WS:-$REPO/lesson7_ws}
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
mkdir -p "$OUT"; bash "$HERE/build.sh" "$FW" "$OUT/esp32" || exit 1
rsync -rlpc --delete "$WS/src" "$OUT/ws/"          # a copy, only the port differs. Compared by content: with old file dates the build would skip changes
sed -i -E 's#(<param name="port">)[^<]*#\1$(optenv ESP32_PORT /dev/ttyUSB0)#' "$OUT/ws/src/rmitbot_description/urdf/rmitbot_ros2_control.xacro"
(cd "$OUT/ws" && colcon build --symlink-install --cmake-args -Wno-deprecated > "$OUT/build.log" 2>&1) || { echo "BUILD FAILED, see $OUT/build.log"; tail -20 "$OUT/build.log"; exit 1; }
source "$OUT/ws/install/setup.bash"; export PYTHONDONTWRITEBYTECODE=1 PATH="$HERE/bin:$PATH"; d=${DOMAIN:-50}
for c in ${CASES:-drive letters short half silent unplug crash key}; do mkdir -p "$OUT/$c/ros"; d=$((d + 1)); ROS_HOME=$OUT/$c/ros ROS_DOMAIN_ID=$d timeout 90 python3 "$HERE/link_check.py" $c "$OUT/$c" > "$OUT/$c/summary.txt" 2>&1 & done; wait
for c in ${CASES:-drive letters short half silent unplug crash key}; do echo "== $c"; cat "$OUT/$c/summary.txt"; done; ! grep -q BAD "$OUT"/{drive,letters,short,half,silent,unplug,crash,key}/summary.txt 2>/dev/null
