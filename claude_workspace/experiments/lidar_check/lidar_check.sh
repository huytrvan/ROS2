#!/bin/bash
# Measure the real RPLIDAR A1M8 on /scan, to replace the datasheet guesses in rmitbot_laser.xacro (22 Dec 2026).
# Needs: the lidar on USB, rplidar_ros (installed in the RoboStack env and by setup_ros2_ubuntu.sh), read/write
# access to the serial port (group dialout: the school PC has no sudo, so use huy-vm or the Pi if it is refused).
#
#   bash lidar_check.sh                               every scan mode the driver offers, nothing placed in front
#   TARGET_DEG=0 TRUE_M=1.000 bash lidar_check.sh     a flat board 1.000 m (tape) at 0 deg: range error and noise
#   MODES="Standard" N=500 bash lidar_check.sh        one mode, more scans
#   PORT=/dev/ttyUSB1 bash lidar_check.sh
#
# 0 deg is the lidar's own x axis (look at the arrow on its base; in ROS x = forward). Repeat the board at 0.3, 1, 2,
# 3 m for the accuracy curve. Once it is on the robot, run it again with nothing near: "always closer than" / "always
# invalid" show the sector the mast blocks (Duy assumed the rear +/-30 deg). Output: logs/lidar/<date>_<mode>/.
set -u
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
PORT=${PORT:-$(ls /dev/ttyUSB* /dev/rplidar 2>/dev/null | head -1)}
N=${N:-200}; TARGET_DEG=${TARGET_DEG:-0}; TRUE_M=${TRUE_M:-}; WIN=${WIN:-3}; BLOCK_M=${BLOCK_M:-0.30}
OUT_BASE="$REPO/logs/lidar/$(date +%Y-%m-%d_%H%M)"

[[ -n $PORT && -e $PORT ]] || { echo "No lidar port (/dev/ttyUSB* or /dev/rplidar). Plugged in? Try: ls /dev/ttyUSB*; dmesg | tail"; exit 1; }
if [[ ! -r $PORT || ! -w $PORT ]]; then
  echo "No access to $PORT ($(stat -c '%U:%G %a' "$PORT")). You are not in its group ($(stat -c %G "$PORT"))."
  echo "Fix (needs sudo, so not on the school PC): sudo usermod -aG dialout \$USER, then log out and in. Or use huy-vm / the Pi."
  exit 1
fi
command -v ros2 >/dev/null || { echo "ros2 not found: open a terminal that sources ROS 2 (micromamba activate jazzy, or /opt/ros/jazzy/setup.bash)"; exit 1; }
ros2 pkg prefix rplidar_ros >/dev/null 2>&1 || { echo "rplidar_ros not installed"; exit 1; }
# The driver is called rplidar_composition in the apt package; RoboStack has rplidar_node as well (F27).
EXE=$(ros2 pkg executables rplidar_ros | awk '$2 ~ /^rplidar_(composition|node)$/ {print $2}' | sort | head -1)
[[ -n $EXE ]] || { echo "rplidar_ros has no driver program. It offers:"; ros2 pkg executables rplidar_ros; exit 1; }

export ROS_DOMAIN_ID=$(( 60 + RANDOM % 15 ))   # own domain: nothing else on the network sees this /scan
drv() {   # drv MODE LOG: start the driver in its own process group
  setsid ros2 run rplidar_ros "$EXE" --ros-args -p serial_port:="$PORT" -p serial_baudrate:=115200 \
    -p frame_id:=laser_link -p angle_compensate:=true -p scan_mode:="$1" >"$2" 2>&1 &
  echo $!
}
pid=
stop() { [[ -n $1 ]] || return 0; pid=; kill -INT -- -"$1" 2>/dev/null; sleep 2; kill -- -"$1" 2>/dev/null; sleep 1; }

trap 'stop "$pid"' EXIT; trap 'exit 130' INT TERM   # Ctrl+C also stops the driver, or it keeps the port

# Which modes does this unit support? The driver prints them when the requested mode is unknown.
if [[ -z ${MODES:-} ]]; then
  mkdir -p "$OUT_BASE"; pid=$(drv "__list__" "$OUT_BASE/modes.log"); sleep 8; stop "$pid"
  grep -iE 'model|firmware|hardware|serial|health|mode' "$OUT_BASE/modes.log" | head -20
  if ! grep -qiE 'S/N|firmware' "$OUT_BASE/modes.log"; then
    echo "The lidar does not answer on $PORT. The driver said:"; tail -n 8 "$OUT_BASE/modes.log"
    echo "Check: round part spinning? lidar connected to the VM? another driver running (pgrep -af rplidar_)? Then unplug, wait 5 s, plug in, reconnect it to the VM."
    exit 1
  fi
  MODES=$(grep -oE "(Standard|Express|Boost|Sensitivity|Stability|DenseBoost)" "$OUT_BASE/modes.log" | sort -u | tr '\n' ' ')
  [[ -n $MODES ]] || MODES="Standard Sensitivity"
fi
echo "Scan modes to test: $MODES"

for mode in $MODES; do
  out="${OUT_BASE}_$mode"; mkdir -p "$out"
  echo; echo "=== scan_mode $mode"
  pid=$(drv "$mode" "$out/driver.log"); sleep 6
  python3 "$HERE/lidar_check.py" "$out" "$N" "$TARGET_DEG" "$TRUE_M" "$WIN" "$BLOCK_M"
  stop "$pid"
  grep -iE 'error|fail|mode|sample' "$out/driver.log" | head -5
done
echo; echo "Saved under $(dirname "$OUT_BASE")/ (summary.txt, scans.csv, driver.log per mode). Send me the summaries."
