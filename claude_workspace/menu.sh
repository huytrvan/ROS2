#!/bin/bash
# One command for the tools we use most: pick a number.   bash menu.sh        or straight away:   bash menu.sh 2
# It only starts the scripts in experiments/; each of them explains itself at the top. 24 Dec 2026.
X=$(cd "$(dirname "$0")" && pwd)/experiments; CAM="python3 $X/webcam_check/webcam_check.py"
command -v ros2 >/dev/null || { [[ -f /opt/ros/jazzy/setup.bash ]] && source /opt/ros/jazzy/setup.bash; }
ask() { local v; read -r -p "$1 [$2]: " v; echo "${v:-$2}"; }
num() { [[ $1 =~ ^-?[0-9]*\.?[0-9]+$ ]] || { echo "'$1' is not a number."; exit 1; }; }
there() { compgen -G "$1" >/dev/null && echo "connected" || echo "NOT connected"; }
n=${1:-}
if [[ -z $n ]]; then
  echo "
  Lidar: $(there '/dev/ttyUSB*')     Webcam: $(there '/dev/video*')     (connect: VMware menu > VM > Removable Devices)

  LIDAR      1  Map the room           (wait for \"Mapping\", push slowly, finish where you started, Enter)
  WEBCAM     2  Calibrate the lens     (needs the printed chessboard)
             3  AprilTag at a taped distance
             4  Noise and frame rate   (keep everything still)
             5  Picture sizes and speeds
             6  Set 50 Hz lights and normal brightness   (again after every reconnect)
             7  Make the chessboard to print
  SIMULATION 8  Start Gazebo and Nav2 in the hospital ward   (stays open, Ctrl-C stops it)
             9  Send the robot to a place in the ward        (from a second terminal)
"
  read -r -p "  Number (Enter = quit): " n
fi
case $n in
  1) bash "$X/room_world/map_with_lidar.sh" ;;
  2) mm=$(ask "Length of 5 squares in mm, measured with a ruler" 125); num "$mm"; $CAM calib --square "$(python3 -c "print(round($mm/5000, 5))")" ;;
  3) s=$(ask "Black square of the tag in mm (not the white paper)" 130); num "$s"; d=$(ask "Taped distance lens to tag in m" 1.0); num "$d"; $CAM tag --size "$(python3 -c "print($s/1000)")" --true "$d" ;;
  4) $CAM still ;;
  5) $CAM modes ;;
  6) v4l2-ctl -d /dev/video0 -c power_line_frequency=1,brightness=0 && echo "Done: $(v4l2-ctl -d /dev/video0 -C power_line_frequency,brightness | tr '\n' ' ')" ;;
  7) $CAM board ;;
  8) bash "$X/random_ward/stay_open.sh" 2 ;;
  9) x=$(ask "x in m" 7.5); num "$x"; y=$(ask "y in m (start is 0 0)" -6.4); num "$y"; echo "The robot is on its way when \"Goal accepted\" appears. Then nothing is printed until it arrives; Ctrl-C cancels the trip."
     ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose "{pose: {header: {frame_id: map}, pose: {position: {x: $x, y: $y}, orientation: {w: 1.0}}}}" ;;
  '') ;;
  *) echo "Choose 1 to 9."; exit 1 ;;
esac
