#!/usr/bin/env bash
# test_ros2_packages.sh
# Tests the ROS 2 install and the lesson checklists. Changes no files, so run it as often as you like.
#
#     bash test_ros2_packages.sh               installation, builds, every lesson's checklist (offline, ~1 min)
#     bash test_ros2_packages.sh --lesson 3    everything there is for lesson 3: checklist, then --sim (lessons 2 to 7),
#                                              then --path (lessons 2 and 3). Same option as run_colcon.bash; rmit = lesson 11
#     bash test_ros2_packages.sh 2 5           only the offline checklists of lessons 2 and 5
#     bash test_ros2_packages.sh --env         only the installation and the builds (setup_ros2_ubuntu.sh runs this)
#     bash test_ros2_packages.sh --sim 2       lesson 2 offline + starts it in Gazebo and tests it live (~4 min):
#                                              stands still, /cmd_vel wiring, drives, RViz = Gazebo, simulated Xbox pad,
#                                              lift, and measures speed / stop distance / lift time into CSV files
#                                              (logs/lesson2_measurements/<date>/ in the repo, open them in PlotJuggler)
#     bash test_ros2_packages.sh --sim 2 3 4   several live tests, one after another (lessons 2 to 6 only)
#     bash test_ros2_packages.sh --sim 7       lesson 7 without the robot (~1 min, no windows): the launch file against a pretend ESP32
#                                              that runs Harry's firmware: wheel order, /odom, bad serial data, pulled cable, ROS crash
#     bash test_ros2_packages.sh --tip         lesson 2 tipping runs, no windows (~10 min): payload 0.001, 1, 2.5 kg
#                                              (TIP_PAYLOADS="1.0" for one), lift low/top, brake, strafe reversal,
#                                              15 N push at the tray, push until it tips; vs the hand calculation
#                                              (logs/tipping/<date>/: timeseries.csv, tipping.png per payload)
#     bash test_ros2_packages.sh --path        lesson 2 path tests, no windows (~3 min): the four MATLAB WP1 paths (1 m square,
#                                              1 m circle, circle facing the centre, ward route) + 10 turns in place,
#                                              plan vs /odom vs Gazebo (logs/paths/<date>_lesson2/: paths.png, one CSV per path)
#     bash test_ros2_packages.sh --path 3      the same in lesson 3 with the IMU and EKF: /odom (wheels) vs /odom_ekf vs Gazebo
#     add -v to see every passed check (otherwise passed groups are one line; naming 1 to 3 lessons lists them)
#
# --sim asks "does everything work?" (the whole bringup with windows, short moves, keyboard, lift, sensors).
# --path asks "how accurate is it?" (no windows, long exact paths, numbers and plots for the report).
#
# Each line starts with one mark:
#     ✔ passed     ✘ problem: fix it     ○ to do: a checklist change you have not made yet
#     ◇ optional, not done     – skipped, with the reason and when it matters
# The end lists the problems, what is still to do, and what only you can check (•, "Left for you").
# Exit code 0 = no ✘.
#
# The live test (--sim) opens Gazebo and RViz for a minute or two and closes them again. It runs on its own
# ROS_DOMAIN_ID and Gazebo partition, so a simulation you already have open is not disturbed.
# The keyboard window is replaced by a stand-in during the test (the test presses the keys itself).
#
# Options (write them before "bash"):
#     REPO_DIR=...       the repo (default: the folder this script is in)
#     ROS2_HOME=...      no-sudo install (default: ~/ros2_env)
#     FIRMWARE_DIR=...   Harry's "DC Motor Control" folder, for the lesson 7 firmware checks

set -uo pipefail
# awk and printf read "6.438" as 6 under a decimal-comma locale (this PC: LC_NUMERIC=vi_VN),
# which made the mass check report 8,00 kg instead of 9.90. Numbers in this script use a dot.
export LC_NUMERIC=C

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${REPO_DIR:-$HERE}"
ROS2_HOME="${ROS2_HOME:-$HOME/ros2_env}"
# Everything this script writes (its output, launch logs, measurements, plots) goes in the repo's
# logs/ folder, which git ignores.
LOGS="$REPO/logs"; mkdir -p "$LOGS"
LOG="${TEST_LOG:-$LOGS/ros2_test.log}"
TMP="$(mktemp -d)"
SIM_PID=""; JOY_PID=""

# ---------------------------------------------------------------- arguments
ENV_ONLY=0; VERBOSE=0; SIM_MODE=0; TIP_MODE=0; PATH_MODE=0; LESSONS=(); SIM=(); PATHS=(); LESSON_MODE=0
for a in "$@"; do
  case $a in
    -l|--lesson) LESSON_MODE=1 ;;
    rmit) LESSONS+=(11) ;;
    --env) ENV_ONLY=1 ;;
    --sim) SIM_MODE=1 ;;
    --tip) TIP_MODE=1 ;;
    --path) PATH_MODE=1 ;;
    -v|--verbose) VERBOSE=1 ;;
    -h|--help) sed -n '2,/^$/p' "$0"; exit 0 ;;
    [1-9]|10|11) LESSONS+=("$a"); (( SIM_MODE )) && SIM+=("$a") ;;
    *) echo "Unknown option '$a'. Try: bash $0 --help"; exit 2 ;;
  esac
done
if (( LESSON_MODE )); then
  (( ${#LESSONS[@]} )) || { echo "--lesson needs a number, e.g. --lesson 3"; exit 2; }
  SIM=()
  for n in "${LESSONS[@]}"; do
    [[ $n =~ ^[2-7]$ ]] && { SIM+=("$n"); SIM_MODE=1; }
    [[ $n =~ ^[23]$ ]] && { PATHS+=("$n"); PATH_MODE=1; }
  done
fi
(( SIM_MODE && ${#SIM[@]} == 0 )) && { echo "--sim needs lesson numbers, e.g. --sim 2"; exit 2; }
(( ENV_ONLY )) && LESSONS=()
(( (TIP_MODE || PATH_MODE) && ${#LESSONS[@]} == 0 )) && LESSONS=(2)
(( ! ENV_ONLY && ${#LESSONS[@]} == 0 )) && LESSONS=(1 2 3 4 5 6 7 8 9 10 11)
(( PATH_MODE && ! LESSON_MODE )) && PATHS=("${LESSONS[@]}")

# ---------------------------------------------------------------- output helpers
if [[ -t 1 ]]; then G=$'\e[32m'; R=$'\e[31m'; Y=$'\e[33m'; D=$'\e[2m'; B=$'\e[1m'; N=$'\e[0m'
else G=""; R=""; Y=""; D=""; B=""; N=""; fi
exec > >(tee "$LOG") 2>&1

declare -A CP CF CT CO CS CH TITLE BUILD_OK
ORDER=(); SEC=""; PROBLEMS=(); TODOS=(); HANDS=(); QUIET=0
LIVE=$(( SIM_MODE || TIP_MODE || PATH_MODE ))
end_quiet() {   # closes a quiet section: its passed checks as one line
  (( QUIET )) && (( CP[$SEC] )) && printf '  %s✔%s %s\n' "$G" "$N" "${QUIET_TEXT:-${CP[$SEC]} checks passed}"
  QUIET=0; QUIET_TEXT=""
}
section() {   # section KEY "Title" [quiet]   quiet: count the passed checks, print only the rest (-v prints all)
  end_quiet
  [[ ${3:-} == quiet ]] && (( ! VERBOSE )) && QUIET=1
  SEC=$1; ORDER+=("$1"); TITLE[$1]=$2
  CP[$1]=0; CF[$1]=0; CT[$1]=0; CO[$1]=0; CS[$1]=0; CH[$1]=0
  printf '\n%s%s%s\n' "$B" "$2" "$N"
}
ok()   { (( QUIET )) || printf '  %s✔%s %s\n' "$G" "$N" "$1"; CP[$SEC]=$(( CP[$SEC] + 1 )); }
bad()  { printf '  %s✘ %s%s\n' "$R" "$1" "$N"; [[ -n ${2:-} ]] && printf '      fix: %s\n' "$2"
         CF[$SEC]=$(( CF[$SEC] + 1 )); PROBLEMS+=("${TITLE[$SEC]%%:*}: $1${2:+
        fix: $2}"); }
todo() { printf '  %s○%s %s\n' "$Y" "$N" "$1"; [[ -n ${2:-} ]] && printf '      how: %s\n' "$2"
         CT[$SEC]=$(( CT[$SEC] + 1 )); TODOS+=("${TITLE[$SEC]%%:*}: $1"); }
opt()  { printf '  %s◇ %s%s\n' "$D" "$1" "$N"; CO[$SEC]=$(( CO[$SEC] + 1 )); }
skip() { printf '  %s– %s%s\n' "$D" "$1" "$N"; CS[$SEC]=$(( CS[$SEC] + 1 )); }
# Listed once, at the end ("Left for you").
hand() { local i; for i in "$@"; do HANDS+=("${TITLE[$SEC]%%:*}: $i"); CH[$SEC]=$(( CH[$SEC] + 1 )); done; }
info() { (( QUIET )) || printf '    %s%s%s\n' "$D" "$1" "$N"; }

# Only the code of the return list of a launch file, comment lines dropped.
launch_list() { sed -n '/return LaunchDescription/,/\])/p' "$1" 2>/dev/null | grep -vE '^\s*#'; }
# Uncommented YAML value of KEY (first match): yaml_val FILE KEY
yaml_val() { grep -E "^\s*$2\s*:" "$1" 2>/dev/null | head -1 | sed -E "s/^\s*$2\s*:\s*//; s/\s*#.*//; s/[\"']//g"; }

# ---------------------------------------------------------------- live-test cleanup
stop_joy() {
  [[ -n $JOY_PID ]] || return 0
  kill -INT -- "-$JOY_PID" 2>/dev/null; sleep 2; kill -KILL -- "-$JOY_PID" 2>/dev/null; JOY_PID=""
}
stop_sim() {
  stop_joy
  [[ -n $SIM_PID ]] || return 0
  kill -INT -- "-$SIM_PID" 2>/dev/null
  local i
  for i in $(seq 1 15); do kill -0 -- "-$SIM_PID" 2>/dev/null || break; sleep 1; done
  kill -KILL -- "-$SIM_PID" 2>/dev/null
  ros2 daemon stop >/dev/null 2>&1
  SIM_PID=""
  if [[ -n ${OLD_DOMAIN+x} ]]; then export ROS_DOMAIN_ID="$OLD_DOMAIN"; else unset ROS_DOMAIN_ID; fi
  unset GZ_PARTITION
}
trap 'stop_sim; rm -rf "$TMP"' EXIT
trap 'echo; echo "Stopped."; exit 130' INT TERM

printf '%sROS 2 test%s  %s   repo: %s\n' "$B" "$N" "$(date '+%d %b %Y %H:%M')" "$REPO"
printf '%s✔ passed  ✘ problem  ○ to do  ◇ optional  – skipped, with the reason%s\n' "$D" "$N"

# ================================================================ installation
section env "Installation" "$( (( ENV_ONLY )) || echo quiet)"
HAVE_ROS=0
load_apriltag() {   # nosudo: apriltag_ros built from source by the installer, in its own workspace
  if [[ -f $ROS2_HOME/apriltag_ws/install/setup.bash && ${AMENT_PREFIX_PATH:-} != *apriltag_ros* ]]; then
    set +u; source "$ROS2_HOME/apriltag_ws/install/setup.bash"; set -u
  fi
}
activate_ros() {
  # ros2 on PATH is not enough: a half-set-up shell (seen 21 Dec 2026 in an agent shell) has ros2 but no
  # GZ_CONFIG_PATH, and then every `gz` command fails ("I cannot find any available 'gz' command").
  if command -v ros2 >/dev/null 2>&1 && { [[ -n ${GZ_CONFIG_PATH:-} ]] || [[ ! -f /opt/ros/jazzy/setup.bash ]]; }; then
    load_apriltag; return 0
  fi
  set +u
  if [[ -f /opt/ros/jazzy/setup.bash ]]; then
    source /opt/ros/jazzy/setup.bash
  elif [[ -x $ROS2_HOME/bin/micromamba && -d $ROS2_HOME/envs/jazzy ]]; then
    export MAMBA_ROOT_PREFIX="$ROS2_HOME"
    eval "$("$ROS2_HOME/bin/micromamba" shell hook -s bash)"
    micromamba activate "$ROS2_HOME/envs/jazzy"
  fi
  [[ -d $ROS2_HOME/extra ]] && export PATH="$ROS2_HOME/extra:$PATH"
  set -u
  command -v ros2 >/dev/null 2>&1 || return 1
  load_apriltag
  command -v ros2 >/dev/null 2>&1
}
FIX_INSTALL="run the installer again: bash $REPO/setup_ros2_ubuntu.sh"
if activate_ros; then
  HAVE_ROS=1
  where=$(command -v ros2)
  if [[ $where == /opt/ros/* ]]; then kind="apt, /opt/ros/jazzy"; else kind="RoboStack, ${CONDA_PREFIX:-$where}"; fi
  ok "ROS 2 ${ROS_DISTRO:-?} found ($kind)"
else
  bad "ROS 2 not found" "$FIX_INSTALL"
fi

HAVE_APRILTAG=1
if (( HAVE_ROS )); then
  PKGS=$(ros2 pkg list 2>/dev/null)
  grep -qxF apriltag_ros <<<"$PKGS" || HAVE_APRILTAG=0
  # package | what it is | lessons that need it | optional?
  REQ=(
    "robot_state_publisher|robot model publisher|1-11|"
    "xacro|xacro (builds the URDF)|1-11|"
    "rviz2|RViz|1-11|"
    "ros_gz_sim|Gazebo for ROS|1-6|"
    "ros_gz_bridge|Gazebo topic bridge|1-6|"
    "gz_ros2_control|Gazebo ros2_control plugin|2-6|"
    "controller_manager|ros2_control|2-10|"
    "hardware_interface|ros2_control hardware API (rmitbot_firmware needs it)|7-10|"
    "mecanum_drive_controller|mecanum drive controller|2-10|"
    "joint_state_broadcaster|joint state broadcaster|2-10|"
    "position_controllers|lift position controller|2-6|"
    "imu_sensor_broadcaster|IMU broadcaster|8-10|"
    "teleop_twist_keyboard|keyboard teleop|2-10|"
    "joy|Xbox pad driver|2, 5, 6, 10|"
    "teleop_twist_joy|Xbox pad teleop|2, 5, 6, 10|"
    "twist_stamper|twist stamper|2, 5, 6, 10|"
    "robot_localization|EKF (robot_localization)|3, 5-10|"
    "tf2_tools|view_frames|3|"
    "slam_toolbox|SLAM Toolbox|4-6, 9, 10|"
    "nav2_map_server|map saver|4|"
    "nav2_bringup|Nav2|5, 6, 10|"
    "nav2_mppi_controller|Nav2 MPPI controller|5 (L5-1)|optional"
    "twist_mux|twist_mux|5, 6, 10|"
    "image_proc|image pipeline|6|"
    "apriltag_ros|AprilTag detector|6, 11|"
    "rplidar_ros|RPLIDAR driver|9, 10|"
    "usb_cam|USB webcam driver|11|"
    "camera_calibration|camera calibration|11|optional"
    "plotjuggler|PlotJuggler (report plots)|2, 3|optional"
    "demo_nodes_cpp|talker/listener demo|this test|optional"
  )
  found=0; total=0
  for row in "${REQ[@]}"; do
    IFS='|' read -r p what lessons optional <<<"$row"
    if grep -qxF "$p" <<<"$PKGS"; then found=$(( found + 1 ))
    elif [[ $p == apriltag_ros && $kind == RoboStack* ]]; then
      # RoboStack has no apriltag_ros for this environment (release set 0.19), so the installer builds it
      # from source in $ROS2_HOME/apriltag_ws. Missing here = that build did not run or failed.
      bad "AprilTag detector (apriltag_ros) missing: lessons $lessons cannot run" \
          "rerun the installer, it builds apriltag_ros from source (2 to 5 min); if that fails, see the end of logs/ros2_setup_extras.log"
    elif [[ $optional == optional ]]; then opt "$what not installed ($p): only for lesson $lessons"
    else bad "$what is missing ($p): lessons $lessons cannot run" "$FIX_INSTALL"; fi
    [[ $optional == optional ]] || total=$(( total + 1 ))
  done
  core_found=$(( total - CF[env] ))
  (( CF[env] == 0 )) && ok "All $total ROS packages the lessons need are installed" ||
    info "$core_found of $total needed ROS packages installed"

  tools_missing=()
  command -v gz >/dev/null 2>&1 && gz sim --versions >/dev/null 2>&1 || tools_missing+=("gz (Gazebo, lessons 1-6)")
  command -v colcon >/dev/null 2>&1 || tools_missing+=("colcon (builds every lesson)")
  command -v check_urdf >/dev/null 2>&1 || tools_missing+=("check_urdf (model check)")
  command -v xterm >/dev/null 2>&1 || tools_missing+=("xterm (keyboard window)")
  if (( ${#tools_missing[@]} )); then
    for t in "${tools_missing[@]}"; do bad "Tool missing: $t" "$FIX_INSTALL"; done
  else
    ok "Tools found: gz, colcon, check_urdf, xterm"
  fi
  command -v xacro >/dev/null 2>&1 && XACRO=(xacro) || XACRO=(ros2 run xacro xacro)

  # Two nodes talking: shows that ROS messages get through on this machine.
  if grep -qxF demo_nodes_cpp <<<"$PKGS"; then
    timeout 12 ros2 run demo_nodes_cpp talker >/dev/null 2>&1 &
    talker=$!
    heard=$(timeout 10 ros2 run demo_nodes_cpp listener 2>&1)
    if grep -q "I heard" <<<"$heard"; then ok "Two ROS nodes can talk to each other (talker -> listener)"
    else bad "A listener node did not hear a talker node" "firewall, or a different ROS_DOMAIN_ID in this terminal"; fi
    wait "$talker" 2>/dev/null   # only the talker: a plain "wait" would also wait for the log writer
  fi
fi

if [[ -n ${ROS_DOMAIN_ID:-} ]]; then info "ROS_DOMAIN_ID=$ROS_DOMAIN_ID (PC and Pi must use the same number)"
else info "ROS_DOMAIN_ID not set (= 0). Fine alone; on shared Wi-Fi give the PC and the Pi the same number."; fi
if id -nG | grep -qw dialout; then ok "You may use serial ports (dialout group): ESP32 and lidar"
else skip "USB access to the ESP32 / lidar ('dialout' group): not on this PC. Nothing to do for simulation; needed on the robot's Pi"; fi
# PlatformIO Core: the VS Code extension uses ~/.platformio/penv; a half-built one (no bin/python) is F19.
pio_bin="$HOME/.platformio/penv/bin/pio"
if [[ -x $pio_bin ]] && "$pio_bin" --version >/dev/null 2>&1; then ok "PlatformIO Core works ($("$pio_bin" --version 2>/dev/null | head -1)): VS Code can build and flash the ESP32"
elif [[ -d $HOME/.platformio/penv ]]; then bad "PlatformIO Core is half installed (~/.platformio/penv has no working pio)" "bash setup_ros2_ubuntu.sh (it rebuilds it with the system Python, F19)"
else skip "PlatformIO Core not installed (only needed to flash the ESP32): bash setup_ros2_ubuntu.sh"; fi
if [[ $(timedatectl show -p NTPSynchronized --value 2>/dev/null) == yes ]]; then ok "Clock synchronised (needed when PC and Pi share topics)"
else skip "Clock not synchronised. Nothing to do until lessons 7 to 10, when the PC and the Pi share data"; fi
devs=$(ls /dev/ttyUSB* /dev/ttyACM* /dev/esp32 /dev/rplidar /dev/video* 2>/dev/null | tr '\n' ' ')
info "Devices plugged in: ${devs:-none (no ESP32, lidar or camera)}"

# ================================================================ builds
section build "Builds (colcon)" quiet
build_reason() {   # build_reason WSDIR PKG
  local f="$1/log/latest_build/$2/stderr.log" m
  [[ -f $f ]] || { echo "see $1/log/latest_build/$2"; return; }
  m=$(grep -oE 'By not providing "Find[A-Za-z0-9_]+\.cmake"' "$f" | head -1 | sed -E 's/.*"Find(.*)\.cmake"/\1/')
  if [[ -n $m ]]; then echo "needs the ROS package '$m', which is not installed"; return; fi
  m=$(grep -iE 'error' "$f" | grep -viE 'warning|Werror' | head -1 | cut -c1-150)
  echo "${m:-see $f}"
}
ws_arg() { case $1 in rmit_ros2_ws) echo rmit ;; *) sed -E 's/lesson([0-9]+)_ws/\1/' <<<"$1" ;; esac; }
mapfile -t ALL_WS < <(cd "$REPO" 2>/dev/null && ls -d *_ws 2>/dev/null)
(( ${#ALL_WS[@]} )) || bad "No *_ws folders in $REPO" "REPO_DIR=/path/to/ROS2 bash $0"
for ws in "${ALL_WS[@]}"; do
  dir="$REPO/$ws"; BUILD_OK[$ws]=0
  mapfile -t names < <(find "$dir/src" -name package.xml -not -path '*/_v1/*' -exec sed -n 's:.*<name>\(.*\)</name>.*:\1:p' {} \; 2>/dev/null)
  if [[ ! -f $dir/install/setup.bash ]]; then
    todo "$ws is not built yet" "bash $REPO/run_colcon.bash $(ws_arg "$ws")"
    continue
  fi
  events="$dir/log/latest_build/events.log"
  failed=(); notbuilt=()
  for p in "${names[@]}"; do
    rc=""
    [[ -f $events ]] && rc=$(grep -oE "\($p\) JobEnded: \{'identifier': '$p', 'rc': [^}]+" "$events" | tail -1 | sed -E "s/.*'rc': //")
    if [[ -n $rc && $rc != 0 ]]; then failed+=("$p")
    elif [[ -z $rc && ! -d $dir/install/$p ]]; then
      if grep -qiE 'CMake Error|error:' "$dir/log/latest_build/$p/stderr.log" 2>/dev/null; then failed+=("$p")
      else notbuilt+=("$p"); fi
    fi
  done
  # With symlink-install, xacro / yaml / launch / Python edits need no rebuild. These files do: a script added to
  # CMakeLists.txt after the last build is not installed, and its launch file fails (22 Dec 2026: Xbox lift node).
  stale=$(find "$dir/src" \( -name CMakeLists.txt -o -name package.xml -o -name '*.cpp' -o -name '*.hpp' \) \
          -newer "$dir/install/setup.bash" -not -path '*/_v1/*' -print -quit)
  if (( ${#failed[@]} == 0 && ${#notbuilt[@]} == 0 )); then
    BUILD_OK[$ws]=1
    if [[ -z $stale ]]; then ok "$ws built (${#names[@]} packages)"
    else todo "$ws: build is older than ${stale#"$dir/src/"}, rebuild it" "bash $REPO/run_colcon.bash $(ws_arg "$ws")"; fi
  else
    for p in "${failed[@]}"; do
      bad "$ws: $p does not build: $(build_reason "$dir" "$p")" \
          "install what is missing ($FIX_INSTALL), then: bash $REPO/run_colcon.bash $(ws_arg "$ws")"
    done
    for p in "${notbuilt[@]}"; do
      todo "$ws: $p was never built" "bash $REPO/run_colcon.bash $(ws_arg "$ws")"
    done
  fi
done
(( CP[build] == ${#ALL_WS[@]} )) && QUIET_TEXT="All ${#ALL_WS[@]} workspaces built"

# ================================================================ lesson checks (offline)
ws_of() { case $1 in 11) echo rmit_ros2_ws ;; *) echo "lesson${1}_ws" ;; esac; }
LESSON_NAME=([1]="Robot description" [2]="Robot controller (sim)" [3]="Localization, IMU + EKF (sim)"
  [4]="Mapping, lidar + SLAM (sim)" [5]="Navigation, Nav2 (sim)" [6]="Vision, camera + AprilTag (sim)"
  [7]="Controller with the ESP32 (real)" [8]="Localization with the real IMU (real)" [9]="Mapping with the RPLIDAR (real)"
  [10]="Navigation, PC + Pi (real)" [11]="Camera, rmit_ros2_ws (real)")

check_model() {   # check_model N WSDIR
  local n=$1 dir=$2 urdf="$TMP/l$1.urdf" err mass lift
  if (( ! HAVE_ROS )); then skip "Robot model: ROS not found"; return; fi
  [[ ${BUILD_OK[$(basename "$dir")]:-0} == 1 ]] || { skip "Robot model: not tested, the workspace does not build (see Builds)"; return; }
  err=$( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1 &&
         "${XACRO[@]}" "$(ros2 pkg prefix rmitbot_description)/share/rmitbot_description/urdf/rmitbot.urdf.xacro" 2>&1 >"$urdf" ) ||
    { bad "Robot model: xacro fails: $(head -c 200 <<<"$err")" "fix the xacro error above"; return; }
  if command -v check_urdf >/dev/null 2>&1; then
    if check_urdf "$urdf" 2>&1 | grep -q "Successfully Parsed"; then :
    else bad "Robot model: check_urdf fails: $(check_urdf "$urdf" 2>&1 | grep -iE 'error' | head -1)" "xacro <urdf.xacro> > /tmp/x.urdf && check_urdf /tmp/x.urdf"; return; fi
  fi
  mass=$(grep -oE '<mass[^>]*value="[^"]+"' "$urdf" | sed -E 's/.*value="([^"]+)"/\1/' | awk '{s+=$1} END {printf "%.2f", s}')
  if awk -v m="$mass" 'BEGIN {exit !(m >= 9.5 && m <= 13)}'; then
    ok "Robot model loads (check_urdf), real masses: $mass kg"
  else
    ok "Robot model loads (check_urdf)"
    todo "Starter masses: $mass kg (lesson 2 has the Fusion masses, 9.89 kg)" "the mass cascade: tell Claude once lesson 2 is done"
  fi
  # Mecanum wheels in Gazebo: rmitbot_gazebo.xacro gives each wheel mu2 = 0 and fdir1 (grip in one
  # direction only). That block only merges into a wheel collision with the default name, so a named
  # <collision name="wheel"> drops it without a warning and the robot cannot strafe in Gazebo
  # (20 Dec 2026: odometry said 0.79 m sideways, Gazebo 0.00 m). Lessons 1 to 6 run Gazebo.
  if (( n <= 6 )) && command -v gz >/dev/null 2>&1; then
    local nf; nf=$(gz sdf -p "$urdf" 2>/dev/null | grep -c '<fdir1')
    if (( nf >= 4 )); then ok "Mecanum wheel friction reaches Gazebo (fdir1 on all 4 wheels)"
    else bad "Mecanum wheel friction missing in Gazebo (fdir1 on $nf of 4 wheels): the robot cannot strafe" \
             "rmitbot_platform.xacro: wheel collisions must be unnamed, <collision> not <collision name=\"wheel\"> (gz sdf -p merges rmitbot_gazebo.xacro only into the default name)"; fi
  fi
  # The other use_sim mode (real robot <-> Gazebo) must also give a valid model: one platform file
  # holds both lift joints, and losing one leaves the carriage unattached (2 root links).
  local other="false" ourdf="$TMP/l$1_other.urdf"
  (( n < 2 || n > 6 )) && other="true"
  if grep -q 'name="use_sim"' "$dir/src/rmitbot_description/urdf/rmitbot.urdf.xacro" 2>/dev/null; then
    if ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1 &&
         "${XACRO[@]}" "$(ros2 pkg prefix rmitbot_description)/share/rmitbot_description/urdf/rmitbot.urdf.xacro" \
           "use_sim:=$other" >"$ourdf" 2>/dev/null ) &&
       { ! command -v check_urdf >/dev/null 2>&1 || check_urdf "$ourdf" 2>&1 | grep -q "Successfully Parsed"; } &&
       grep -q 'name="lift_carriage_joint"' "$ourdf"; then
      ok "Model also loads with use_sim:=$other (both lift joints present)"
    else
      bad "Model breaks with use_sim:=$other: lift_carriage_joint missing, the carriage is not attached" \
          "rmitbot_platform.xacro: keep both joints (fixed in xacro:unless, prismatic in xacro:if); do not comment either out"
    fi
  fi
  lift=$(awk '/<joint[^>]*name="lift_carriage_joint"/,/<\/joint>/' "$urdf")
  if (( n >= 2 && n <= 6 )); then
    if ! grep -q 'type="prismatic"' <<<"$lift"; then
      bad "The lift joint is not prismatic, so the lift cannot move in Gazebo" "rmitbot.urdf.xacro: use_sim default true"
    elif grep -qE 'lower="0(\.0*)?"' <<<"$lift"; then
      bad "Lift lower limit is 0: Gazebo locks a joint that rests on its limit (gotcha G1)" 'limit lower="-0.01"'
    else ok "Lift joint can move (prismatic, lower limit below 0 so Gazebo does not lock it)"; fi
  elif [[ -n $lift ]]; then
    grep -q 'type="fixed"' <<<"$lift" && ok "Lift joint fixed (real robot: the second ESP32 drives it)" ||
      bad "Lift joint is not fixed on a real-robot lesson: RmitbotInterface cannot drive it" "use_sim default false"
  fi
}

write_files_py() { cat >"$TMP/files.py" <<'PYEOF'
# Typing slips that only show when the robot starts. Prints one line per problem: file|what is wrong.
import ast, glob, os, re, sys, yaml
ws, urdf = sys.argv[1] + '/src/', sys.argv[2]
def out(f, t): print(f"{os.path.relpath(f, ws)}|{t}")
def find(pat): return [f for f in glob.glob(ws + pat, recursive=True) if '/_v1/' not in f]
for f in find('**/*.py'):                                   # Python that does not parse
    try: ast.parse(open(f).read())
    except SyntaxError as e: out(f, f'line {e.lineno}: {e.msg}: {(e.text or "").strip()[:60]}')
def leaves(x, path=()):
    if isinstance(x, dict) and x:
        for k, v in x.items(): yield from leaves(v, path + (str(k),))
    else: yield path
for f in find('*/config/*.yaml'):                           # a setting outside ros__parameters stops the node
    try: d = yaml.safe_load(open(f))
    except yaml.YAMLError as e: out(f, 'not valid YAML: ' + str(e).replace('\n', ' ')[:120]); continue
    if 'ros__parameters' not in open(f).read(): continue
    wrong = sorted({'/'.join(p[:2]) for p in leaves(d) if 'ros__parameters' not in p})
    for w in wrong: out(f, f'{w} is not under ros__parameters (indent it further)')
for f in find('*/launch/*.py'):                             # a launch file starts a script that does not exist
    for pkg, exe in re.findall(r"^[^#\n]*package\s*=\s*['\"](rmitbot_\w+)['\"][,.]?\s*\n[^#\n]*executable\s*=\s*['\"]([\w.]+\.py)['\"]", open(f).read(), re.M):
        if not glob.glob(f'{ws}{pkg}/**/{exe}', recursive=True): out(f, f'starts {exe}, but {pkg} has no such file')
for f in find('*/CMakeLists.txt'):                          # installed scripts must be marked executable
    for x in re.findall(r'scripts/[\w.]+', ' '.join(re.findall(r'PROGRAMS(.*?)DESTINATION', re.sub(r'#.*', '', open(f).read()), re.S))):
        g = os.path.join(os.path.dirname(f), x)
        if not os.path.exists(g): out(f, f'installs {x}, which does not exist')
        elif not os.access(g, os.X_OK): out(g, f'not marked as executable, ros2 launch cannot start it: chmod +x {os.path.relpath(g, os.path.dirname(sys.argv[1]))}')
cy, cl = ws + 'rmitbot_controller/config/rmitbot_controller.yaml', ws + 'rmitbot_controller/launch/controller.launch.py'
if os.path.exists(cy) and os.path.exists(cl):               # controller names: list, own block and spawner must be the same word
    d = yaml.safe_load(open(cy)); src = re.sub(r'#.*', '', open(cl).read())
    listed = {k for k, v in d['controller_manager']['ros__parameters'].items() if isinstance(v, dict) and 'type' in v}
    spawned = set(re.findall(r"['\"](\w+_(?:controller|broadcaster))['\"]", src)) - {'rmitbot_controller'}
    for c in sorted(spawned - listed): out(cy, f'controller.launch.py starts {c}, which is not in the controller_manager list {sorted(listed)}')
    for c in sorted(listed - spawned): out(cy, f'{c} is in the controller_manager list, but controller.launch.py does not start it')
    for c in sorted(listed - set(d) - {'joint_state_broadcaster'}): out(cy, f'{c} has no settings block of its own with that name')
if os.path.exists(urdf):                                    # every ros2_control joint must be a joint of the robot
    t = open(urdf).read(); ctl = ''.join(re.findall(r'<ros2_control.*?</ros2_control>', t, re.S)); body = re.sub(r'<ros2_control.*?</ros2_control>', '', t, flags=re.S)
    have = set(re.findall(r'<joint[^>]*name="([^"]+)"', body))
    for j in re.findall(r'<joint[^>]*name="([^"]+)"', ctl):
        if j not in have: out(ws + 'rmitbot_description/urdf/rmitbot_ros2_control.xacro', f'{j} is no joint of the robot (another name in the other xacro files?)')
PYEOF
}

check_files() {   # check_files N WSDIR: typing slips in launch files, scripts, yaml and names
  local f t res rc
  (( HAVE_ROS )) || { skip "Typing check of the files: needs ROS's Python"; return; }
  [[ -f $TMP/files.py ]] || write_files_py
  res=$(python3 "$TMP/files.py" "$2" "$TMP/l$1.urdf" 2>"$TMP/files.err"); rc=$?
  (( rc == 0 )) || bad "The typing check itself failed" "$(tail -n 1 "$TMP/files.err" | cut -c1-160)"
  if [[ -n $res ]]; then while IFS='|' read -r f t; do bad "$t" "$f"; done <<<"$res"
  elif (( rc == 0 )); then ok "Launch files, scripts, yaml and controller / joint names fit together"; fi
}

check_controller_yaml() {   # check_controller_yaml WSDIR
  local dir=$1 cy="$1/src/rmitbot_controller/config/rmitbot_controller.yaml" decs d badd=0 tf
  [[ -f $cy ]] || return 0
  decs=$(grep -E '^\s*max_deceleration\s*:' "$cy" | sed -E 's/.*:\s*//; s/\s*#.*//')
  if [[ -n $decs ]]; then
    for d in $decs; do awk -v v="$d" 'BEGIN {exit !(v < 0)}' || badd=1; done
    if (( badd )); then bad "A max_deceleration is not negative: the controller will not load and the robot will not move" "make it negative, e.g. -0.5"
    else ok "Speed limiters set (acceleration $(yaml_val "$cy" max_acceleration) m/s², deceleration negative)"; fi
  fi
  tf=$(yaml_val "$cy" enable_odom_tf)
  if [[ -f $dir/src/rmitbot_localization/config/ekf.yaml ]]; then
    [[ $tf == false ]] && ok "Only the EKF publishes odom -> base_footprint (enable_odom_tf: false)" ||
      bad "Controller and EKF both publish odom -> base_footprint (the robot jumps in RViz)" "rmitbot_controller.yaml: enable_odom_tf: false"
  else
    [[ $tf == true ]] && ok "The controller publishes odom -> base_footprint (no EKF yet: enable_odom_tf: true)" ||
      bad "Nobody publishes odom -> base_footprint (no EKF here)" "rmitbot_controller.yaml: enable_odom_tf: true"
  fi
}

check_ekf() {   # check_ekf N WSDIR
  local n=$1 dir=$2 e="$2/src/rmitbot_localization/config/ekf.yaml"
  local cl="$2/src/rmitbot_controller/launch/controller.launch.py" gzl="$2/src/rmitbot_description/launch/gazebo.launch.py"
  [[ -f $e ]] || return 0
  local imu odom want_imu=/imu_sensor_broadcaster/imu want_odom=/mecanum_drive_controller/odometry
  imu=$(yaml_val "$e" imu0); odom=$(yaml_val "$e" odom0)
  grep -qE "^[^#]*imu_sensor_broadcaster/imu:=imu" "$cl" 2>/dev/null && want_imu=/imu
  grep -qE '^[^#]*"/imu@' "$gzl" 2>/dev/null && want_imu=/imu
  grep -qE "^[^#]*mecanum_drive_controller/odometry:=odom" "$cl" 2>/dev/null && want_odom=/odom
  if [[ $imu == "$want_imu" && $odom == "$want_odom" ]]; then
    ok "EKF reads $imu and $odom (the topics that really exist)"
  else
    local label=""; (( n == 8 )) && label="L8-1: "
    bad "${label}EKF reads ${imu} and ${odom}, but the topics are ${want_imu} and ${want_odom}: /odom_ekf stays empty" \
        "ekf.yaml: imu0: ${want_imu}  and  odom0: ${want_odom}"
  fi
}

KEYFIX="claude_workspace/instructions/lesson3_steps_for_huy.md, step F (then Claude copies it to lessons 2, 4, 5, 6)"
check_rviz_odom() {   # check_rviz_odom N WSDIR: every Odometry display in RViz reads a topic somebody publishes
  # RViz gives no error for a topic nobody publishes, it just draws nothing (F23). The right names come from the
  # lesson's own launch files, because most lessons rename both topics.
  local n=$1 dir=$2 f="$2/src/rmitbot_description/rviz/display.rviz" t good=1 shown want line
  local wheels=/mecanum_drive_controller/odometry ekf=/odometry/filtered
  grep -qE '^[^#]*mecanum_drive_controller/odometry:=/?odom\b' "$dir/src/rmitbot_controller/launch/controller.launch.py" 2>/dev/null && wheels=/odom
  grep -qE "^[^#]*'odometry/filtered', *'/?odom_ekf'" "$dir"/src/rmitbot_localization/launch/*.py 2>/dev/null && ekf=/odom_ekf
  shown=$(python3 - "$f" 2>/dev/null <<'PYEOF'
import sys, yaml
for d in yaml.safe_load(open(sys.argv[1]))['Visualization Manager']['Displays']:
    if d['Class'].endswith('/Odometry'): print(d['Topic']['Value'])
PYEOF
  )
  [[ -n $shown ]] || return 0      # this lesson's RViz draws no odometry
  while read -r t; do
    [[ $t == "$wheels" || $t == "$ekf" ]] && continue
    good=0; want=$wheels; [[ $t == *filtered* || $t == *e[fk][fk]* ]] && want=$ekf
    line=$(grep -nE "^\s*Value: $t\s*$" "$f" | head -1 | cut -d: -f1)
    todo "RViz listens to $t, which nobody publishes: those arrows never show" \
         "${f#"$REPO"/}, line ${line:-?}: change $t to $want (with RViz closed)"
  done <<<"$shown"
  if (( good && n == 3 )) && ! { grep -qx "$wheels" <<<"$shown" && grep -qx "$ekf" <<<"$shown"; }; then
    good=0; todo "RViz draws only one of $wheels and $ekf" "add an Odometry display for the other: lesson 3 compares them"
  fi
  (( good )) && ok "RViz odometry displays read real topics ($(tr '\n' ' ' <<<"$shown" | sed 's/ $//'))"
}

check_port() {   # check_port WSDIR
  local x="$1/src/rmitbot_description/urdf/rmitbot_ros2_control.xacro" port
  port=$(grep -E '^\s*<param name="port">' "$x" 2>/dev/null | head -1 | sed -E 's/.*">([^<]+)<.*/\1/')
  [[ -n $port ]] || return 0
  if [[ -e $port ]]; then ok "ESP32 port $port exists on this machine"
  elif ls /dev/ttyUSB* /dev/ttyACM* >/dev/null 2>&1; then
    bad "The xacro uses $port, which does not exist here (plugged in: $(ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null | tr '\n' ' '))" \
        "L8-2: swap to /dev/ttyUSB0 in rmitbot_ros2_control.xacro, or make /dev/esp32 with the L9-1 udev rule"
  else skip "ESP32 port in the xacro: $port (nothing plugged in here, test it on the robot machine)"; fi
}

find_firmware() {
  local d
  for d in "${FIRMWARE_DIR:-}" "$REPO/../Team-KISS-ED3/DC Motor Control" "$HOME/Downloads/Team-KISS-ED3/DC Motor Control" \
           "$HOME/Team-KISS-ED3/DC Motor Control" "$HOME/[Study] Course Tutor/ED3/Sources/Team-KISS-ED3/DC Motor Control"; do
    [[ -n $d && -f $d/src/MyEncoder.cpp ]] && { echo "$d"; return 0; }
  done
  return 1
}

# Live tests leave a stamp in logs/passed/ when they pass, so the offline checklist can say so instead of
# asking for a test you already ran. The stamp's time is the START of the test; newer code makes it stale.
passed_save() {   # passed_save KIND N START_STAMP "result text"
  mkdir -p "$LOGS/passed"; printf '%s\n' "$4" >"$LOGS/passed/$1$2"; touch -r "$3" "$LOGS/passed/$1$2"
}
passed_note() {   # passed_note KIND N WSDIR "what it covers"
  local f="$LOGS/passed/$1$2" cmd="bash $0 --$1 $2" newer when
  [[ $1 == sim && " ${SIM[*]} " == *" $2 "* ]] && return      # running now
  [[ $1 == path && " ${PATHS[*]} " == *" $2 "* ]] && return
  [[ -f $f ]] || { skip "Not run yet: --$1 test ($4). Run: $cmd"; return; }
  when=$(date -r "$f" '+%d %b %H:%M')
  newer=$(find "$3/src" -type f -newer "$f" -not -path '*/_v1/*' -not -path '*/__pycache__/*' -not -name '*.rviz' -print -quit)
  if [[ -z $newer ]]; then ok "--$1 test passed on $when, code unchanged since. $(cat "$f")"
  else skip "--$1 test passed on $when, but ${newer##*/} changed since. Run again: $cmd"; fi
}

lesson_checks() {   # lesson_checks N
  local n=$1 ws dir l
  ws=$(ws_of "$n"); dir="$REPO/$ws"
  section "L$n" "Lesson $n: ${LESSON_NAME[$n]}" "$( (( LIVE || ${#LESSONS[@]} > 3 )) && echo quiet)"
  [[ -d $dir/src ]] || { skip "$ws is not in the repo"; return; }
  info "$dir"
  check_model "$n" "$dir"
  check_files "$n" "$dir"
  check_controller_yaml "$dir"
  check_ekf "$n" "$dir"
  check_rviz_odom "$n" "$dir"
  case $n in
  1)
    hand "RViz shows the robot; joint_state_publisher_gui moves the wheels"
    ;;
  2)
    local s="$dir/src/rmitbot_controller/scripts/rmitbot_teleop_joy_lift.py" have=0
    [[ -f $s ]] && have=$(( have + 1 ))
    grep -qE '^[^#]*rmitbot_teleop_joy_lift\.py' "$dir/src/rmitbot_controller/CMakeLists.txt" && have=$(( have + 1 ))
    grep -qE '^[^#]*rmitbot_teleop_joy_lift' "$dir/src/rmitbot_controller/launch/teleopjoy.launch.py" && have=$(( have + 1 ))
    case $have in
      3) ok "L2-1 Xbox lift buttons added (script, CMakeLists, teleopjoy.launch.py)" ;;
      0) opt "L2-1 Xbox lift buttons (optional): not added" ;;
      *) bad "L2-1 is half done ($have of 3 parts: script, CMakeLists install, teleopjoy.launch.py)" "see claude_workspace/instructions/lesson2_steps_for_huy.md, step B" ;;
    esac
    local cl="$dir/src/rmitbot_controller/launch/controller.launch.py" xy="$dir/src/rmitbot_controller/config/xbox_teleop.yaml"
    if grep -qE "^[^#]*reference:=/?cmd_vel" "$cl" && grep -qE "^[^#]*odometry:=/?odom" "$cl"; then
      ok "Controller topics renamed to /cmd_vel and /odom (the PDF's /rmitbot_controller/cmd_vel, on purpose)"
    else bad "controller.launch.py does not remap the controller to /cmd_vel and /odom" "--controller-ros-args '-r mecanum_drive_controller/reference:=cmd_vel' (and odometry:=odom)"; fi
    if [[ -f $xy ]]; then
      local en tb
      en=$(yaml_val "$xy" require_enable_button)
      tb=$(sed -n '/scale_linear_turbo:/,/^\s*[a-z_]*:\s*$/p' "$xy" | awk '$1=="x:" {print $2; exit}')
      [[ $en == true ]] && ok "Xbox pad: LB must be held to drive (require_enable_button: true)" ||
        todo "Xbox pad drives without holding LB" "xbox_teleop.yaml: require_enable_button: true (a bumped stick cannot move it)"
      awk -v t="${tb:-9}" 'BEGIN {exit !(t <= 0.5)}' && ok "Xbox turbo ${tb} m/s (within the ASM1 0.5 m/s cap)" ||
        bad "Xbox turbo is ${tb:-?} m/s, above the ASM1 0.5 m/s cap" "xbox_teleop.yaml scale_linear_turbo x/y: 0.5"
    fi
    passed_note sim 2 "$dir" "drives, RViz = Gazebo, keyboard, simulated Xbox pad, lift, speed / stop / lift measurements"
    passed_note path 2 "$dir" "MATLAB WP1 paths"
    hand "rqt_graph screenshot saved for the report (ros2 run rqt_graph rqt_graph, with the simulation running)" \
         "Real Xbox pad: ros2 launch rmitbot_controller teleopjoy.launch.py, hold LB and the robot drives (the test checks the chain with a simulated pad)" \
         "For the report: open the CSVs from --sim 2 in PlotJuggler (Data > Load CSV) and take the screenshots"
    ;;
  3)
    if [[ " ${SIM[*]} " != *" 3 "* ]] && ! grep -q key_timeout "$dir/src/rmitbot_controller/scripts/rmitbot_teleop_keyboard.py"; then
      todo "Keyboard: releasing a key stops the robot dead instead of on the 0.5 m/s² ramp (F22)" "$KEYFIX"
    fi
    passed_note sim 3 "$dir" "/imu, EKF, TF tree, keyboard, lift"
    passed_note path 3 "$dir" "yaw drift of the wheels vs the EKF"
    ;;
  4)
    local sy="$dir/src/rmitbot_mapping/config/slam.yaml"
    if grep -nE '^[^#]*//' "$sy" >/dev/null 2>&1; then bad "slam.yaml has // comments: YAML reads them as text (gotcha G5)" "change // to #"
    else ok "slam.yaml has no // comments"; fi
    grep -qE "^[^#]*'slam_params_file'" "$dir"/src/rmitbot_mapping/launch/*.py 2>/dev/null &&
      ok "The mapping launch hands slam.yaml to slam_toolbox (slam_params_file)" ||
      bad "The mapping launch does not pass slam_params_file: slam_toolbox ignores slam.yaml" "use 'slam_params_file': config_mapping"
    if ls "$HOME"/ed3_room_map*.yaml >/dev/null 2>&1; then ok "Map saved: $(ls "$HOME"/ed3_room_map*.yaml | head -1)"
    else todo "Save the map (report, later lessons)" "with the sim running: ros2 run nav2_map_server map_saver_cli -f ~/ed3_room_map"; fi
    passed_note sim 4 "$dir" "/scan, /map, map -> odom"
    hand "Drive round the wall in RViz once and take a screenshot of the map (scan and map accuracy: claude_workspace/results/lesson4_map_2026-12-22)"
    ;;
  5|6|10)
    local np="$dir/src/rmitbot_navigation/config/nav2_params.yaml" vx
    if launch_list "$dir/src/rmitbot_navigation/launch/twistmux.launch.py" | grep -q accel_limit; then ok "Hard acceleration limit is the last step before the wheels"
    else todo "No hard acceleration limit: 0.75 m/s² is exceeded in fast curves and when commands stop" "claude_workspace/instructions/accel_limit_steps_for_huy.md"; fi
    if [[ -f $np ]]; then
      if grep -qE '^[^#]*nav2_mppi_controller::MPPIController' "$np"; then
        ok "L5-1 MPPI controller in use"
        [[ $(yaml_val "$np" motion_model) == Omni ]] && ok "MPPI motion_model: Omni (can strafe)" ||
          bad "MPPI motion_model is not Omni: the robot will not strafe" 'motion_model: "Omni"'
      else
        opt "L5-1 MPPI Omni (optional, ASM1 DI10): Nav2 still uses DWB"
      fi
      vx=$(yaml_val "$np" max_vel_x)
      if [[ -n $vx ]]; then
        awk -v v="$vx" 'BEGIN {exit !(v <= 0.5)}' && ok "Nav2 top speed $vx m/s (ASM1 cap 0.5)" ||
          bad "Nav2 max_vel_x $vx m/s is above the 0.5 m/s ASM1 cap" "nav2_params.yaml: max_vel_x: 0.5"
      fi
    fi
    if (( n == 6 )); then
      (( HAVE_ROS && ! HAVE_APRILTAG )) &&
        skip "Lesson 6 cannot launch yet: rmitbot.launch.py starts apriltag_ros, which is not installed here (rerun the installer)"
      grep -qE '^\s*size:\s*0\.1296' "$dir"/src/rmitbot_vision/config/*.yaml 2>/dev/null &&
        ok "AprilTag size 0.1296 m (black square = 8 of the picture's 10 squares)" ||
        bad "AprilTag size is not 0.1296 m: distances come out wrong (0.1215 from the PDF: 5% too short)" "apriltag_params.yaml: size: 0.1296, see lesson6_steps_for_huy.md"
    fi
    if (( n == 10 )); then
      local lp="$dir/src/rmitbot_bringup/launch"
      if [[ -f $lp/pc.launch.py && -f $lp/rpi.launch.py ]]; then
        launch_list "$lp/pc.launch.py" | grep -qE '^\s*mapping\s*,' && ok "L10-1 pc.launch.py starts SLAM (mapping)" ||
          bad "L10-1 pc.launch.py does not start mapping: Nav2 gets no map" "uncomment mapping, in its return list"
        l=$(launch_list "$lp/rpi.launch.py")
        grep -qE '^\s*controller\s*,' <<<"$l" && grep -qE '^\s*rplidar\s*,' <<<"$l" &&
          ok "L10-1 rpi.launch.py starts the controller and the lidar" ||
          bad "L10-1 rpi.launch.py does not start controller and rplidar" "see L10-1 in claude_workspace/instructions/lessons_2-11_checklist.md"
      else
        todo "L10-1 pc.launch.py and rpi.launch.py do not exist yet" "copy rmitbot.launch.py to both, see L10-1"
      fi
      check_port "$dir"
      hand "Pi and PC on the same Wi-Fi and ROS_DOMAIN_ID; ros2 node list on the PC shows the Pi's nodes" \
           "2D Goal Pose: the real robot drives there and avoids a box" "htop on the Pi while navigating (ASM1 U24)"
    else
      passed_note sim "$n" "$dir" "Nav2 drives to a goal by itself$( (( n == 6 )) && echo ', camera, AprilTag')"
      (( n == 5 )) && hand "New box on the path, key press during Nav2, boxed in: bash claude_workspace/experiments/lesson5_nav/run.sh events (4 min), or try it in RViz + Gazebo"
    fi
    ;;
  7)
    check_port "$dir"
    local fw
    if fw=$(find_firmware); then
      if grep -qE '^\s*[^/[:space:]].*getCount\(\)\s*/\s*4\.0' "$fw/src/MyEncoder.cpp"; then ok "L7-1 encoder uses / 4.0 (no counts lost)"
      else todo "L7-1 encoder still divides by 4 (whole numbers): counts are lost" "MyEncoder.cpp line 25: / 4.0"; fi
      if grep -qE '^\s*SerialWatchdog\s*\(' "$fw/src/main.cpp"; then ok "L7-2 watchdog is called in loop()"
      else todo "L7-2 no watchdog: the wheels keep going if ROS or the cable dies" "see L7-2 in claude_workspace/instructions/lessons_2-11_checklist.md"; fi
      if grep -qE '^platform\s*=\s*espressif32\s*$' "$fw/platformio.ini"; then todo "L7-5 platformio.ini has no version: PlatformIO installs 9.0.0, which does not compile" "platform = espressif32@8.0.0"
      else ok "L7-5 platformio.ini names a platform version"; fi
    else
      skip "L7-1 / L7-2 / L7-5 firmware: Harry's 'DC Motor Control' folder not found (set FIRMWARE_DIR=...)"
    fi
    if grep -q 'states_data.size()' "$dir/src/rmitbot_firmware/src/rmitbot_interface.cpp"; then ok "L7-3 damaged serial lines are skipped"
    else todo "L7-3 one damaged serial line stops the whole robot link" "claude_workspace/instructions/lesson7_steps_for_huy.md, step A"; fi
    if grep -q 'rmitbot_teleop_keyboard.py' "$dir/src/rmitbot_controller/launch/teleopkeyboard.launch.py"; then ok "L7-4 our keyboard program (brakes softly when a key is let go)"
    else todo "L7-4 letting go of a key stops the wheels dead (no ramp)" "claude_workspace/instructions/lesson7_steps_for_huy.md, step B"; fi
    passed_note sim 7 "$dir" "the launch file against a pretend ESP32"
    hand "Firmware builds and flashes (PlatformIO)" "Lifted-wheel test: each wheel forward = positive speed, right name" \
         "Keyboard drives the real robot; RViz follows" "Unplug the USB while driving: the wheels stop (needs L7-2)"
    ;;
  8)
    check_port "$dir"
    l=$(launch_list "$dir/src/rmitbot_bringup/launch/rmitbot.launch.py")
    grep -qE '^\s*controller\s*,' <<<"$l" && grep -qE '^\s*localization\s*,' <<<"$l" &&
      ok "L8-3 the bringup starts controller and localization (ESP32 on the PC)" ||
      todo "L8-3 controller / localization are not in the rmitbot.launch.py list (they run on the Pi)" "for the ESP32-on-the-PC test add them to the LaunchDescription list (see the [NOTE] there)"
    hand "/imu about 10 Hz and steady when still" "Carry-and-yaw test: the fused odometry turns, the wheel odometry does not" \
         "IMU axes: nose down / roll left give the right signs" \
         "Measure the real drift: 10 turns in place with tape on the floor, and the IMU standing still for 10 min (checklist L8-6)"
    ;;
  9)
    check_port "$dir"
    if [[ -f /etc/udev/rules.d/99-serial-aliases.rules ]]; then
      ok "L9-1 udev rule exists on this machine"
      [[ -e /dev/esp32 && -e /dev/rplidar ]] && ok "/dev/esp32 and /dev/rplidar exist" ||
        skip "/dev/esp32 or /dev/rplidar missing (plug both in to test the rule)"
    elif sudo -n true 2>/dev/null || id -nG | grep -qwE 'sudo|admin'; then
      todo "L9-1 udev rule not on this machine (needed where the ESP32 and the lidar plug in)" "see L9-1; check the CP2102 trap"
    else
      skip "L9-1 udev rule: needs sudo, do it on the Pi"
    fi
    grep -qE "^[^#]*'frame_id'\s*:\s*'laser_link'" "$dir"/src/rmitbot_mapping/launch/rplidar.launch.py 2>/dev/null &&
      ok "rplidar frame_id is laser_link (matches the URDF)" ||
      bad "rplidar frame_id is not laser_link: the scan will not attach to the robot" "'frame_id': 'laser_link'"
    l=$(launch_list "$dir/src/rmitbot_bringup/launch/rmitbot.launch.py")
    local miss=() i
    for i in controller localization rplidar slamtoolbox; do grep -qE "^\s*$i\s*," <<<"$l" || miss+=("$i"); done
    (( ${#miss[@]} == 0 )) && ok "L9-2 the bringup starts controller, localization, rplidar and SLAM" ||
      todo "L9-2 not in the rmitbot.launch.py list: ${miss[*]}" "for the all-on-the-PC test add them to the LaunchDescription list (see the [NOTE] there)"
    hand "RViz shows the room from the real lidar" "A box in front of the robot shows in front in RViz" "Map of the lab saved"
    ;;
  11)
    local cp="$dir/src/rmitbot_vision/config/camera_param.yaml" w dev
    w=$(yaml_val "$cp" image_width); dev=$(yaml_val "$cp" video_device)
    [[ $w == 640 ]] && ok "L11 camera at 640 x $(yaml_val "$cp" image_height) (320 x 240 cannot read our door tag from 2 m)" ||
      todo "L11 camera at ${w:-?} x $(yaml_val "$cp" image_height): too small to read our door tag from 2 m" "camera_param.yaml: image_width 640, image_height 480 (methods/tag_limits.md)"
    if [[ -e $dev ]]; then ok "Camera device $dev exists here"
    else skip "Camera device $dev not on this machine (find it on the Pi: v4l2-ctl --list-devices)"; fi
    hand "ros2 topic hz /image_raw on the PC: 10 frames/s or more (ASM1 U9)" "Calibration redone for your webcam" \
         "ASM1 D4.2 / Table 33: Camera Module 3 -> USB webcam"
    ;;
  esac
}

for n in "${LESSONS[@]}"; do lesson_checks "$n"; done

# ================================================================ live tests in Gazebo
read_odom() {   # prints: x y yaw
  timeout 10 ros2 topic echo /odom --once 2>/dev/null | awk '
    /position:/ {s="p"} /orientation:/ {s="o"}
    s=="p" && $1=="x:" {x=$2}  s=="p" && $1=="y:" {y=$2}
    s=="o" && $1=="z:" {z=$2}  s=="o" && $1=="w:" {w=$2; printf "%.3f %.3f %.3f\n", x, y, 2*atan2(z, w); exit}'
}
lift_pos() {
  timeout 10 ros2 topic echo /joint_states --once 2>/dev/null | awk '
    /^name:/ {s="n"; next} /^position:/ {s="p"; next} /^[a-z_]+:/ {s=""}
    s=="n" && /^- / {n[++i]=$2}
    s=="p" && /^- / {if (n[++j]=="lift_carriage_joint") {print $2; exit}}'
}
gz_pose() {   # gz_pose /world/NAME/pose/info -> x y z roll pitch yaw of the model "rmitbot" (Gazebo's true pose)
  [[ -n $1 ]] || return 0
  timeout 10 gz topic -e -n 1 -t "$1" 2>/dev/null | awk '
    /^pose \{/ {inp=1; nm=""; px=0; py=0; pz=0; ox=0; oy=0; oz=0; ow=1; part=""; next}
    inp && /^\}/ { if (nm == "rmitbot") {
        r = atan2(2*(ow*ox + oy*oz), 1 - 2*(ox*ox + oy*oy)); sp = 2*(ow*oy - oz*ox)
        if (sp > 1) sp = 1; if (sp < -1) sp = -1; pt = atan2(sp, sqrt(1 - sp*sp))
        yw = atan2(2*(ow*oz + ox*oy), 1 - 2*(oy*oy + oz*oz))
        printf "%.4f %.4f %.4f %.4f %.4f %.4f\n", px, py, pz, r, pt, yw; exit }
      inp=0; next }
    inp && $1 == "name:" {nm=$2; gsub(/"/, "", nm)}
    inp && /position \{/ {part="p"; next}
    inp && /orientation \{/ {part="o"; next}
    inp && part=="p" && $1=="x:" {px=$2}  inp && part=="p" && $1=="y:" {py=$2}  inp && part=="p" && $1=="z:" {pz=$2}
    inp && part=="o" && $1=="x:" {ox=$2}  inp && part=="o" && $1=="y:" {oy=$2}
    inp && part=="o" && $1=="z:" {oz=$2}  inp && part=="o" && $1=="w:" {ow=$2}'
}
dist() { awk -v a="$1" -v b="$2" 'BEGIN {split(a,p," "); split(b,q," "); printf "%.3f\n", sqrt((q[1]-p[1])^2 + (q[2]-p[2])^2)}'; }
# tf2_echo never exits by itself, so it always ends by timeout (or SIGPIPE): piped straight into grep, pipefail
# made the check fail even when the transform was there (F14). Read the output first, then grep it.
tf_seen() { local o; o=$(timeout -s INT 8 stdbuf -oL ros2 run tf2_ros tf2_echo "$1" "$2" 2>/dev/null); grep -q Translation <<<"$o"; }
topic_hz() { PYTHONUNBUFFERED=1 timeout -s INT "${2:-8}" ros2 topic hz "$1" 2>/dev/null | awk '/average rate/ {r=$3} END {print r}'; }
drive() {   # drive "TWIST" — 2 s at 20 Hz, then 1.5 s to brake
  timeout 15 ros2 topic pub -r 20 -t 40 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: $1}" >/dev/null 2>&1
  sleep 1.5
}

# Lesson 2 measurements (the PDF's "Future works" PlotJuggler items), recorded by a small ROS node:
# a 0.5 m/s step for 5 s then stop, and the lift from 0 to 0.5 m. Writes drive.csv and lift.csv.
write_measure_py() { cat >"$TMP/measure.py" <<'PYEOF'
import sys, time, csv, math, os
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64

WHEELS = ['front_left_wheel_joint', 'front_right_wheel_joint', 'rear_left_wheel_joint', 'rear_right_wheel_joint']
V = 0.5          # m/s step, the ASM1 speed cap
LIFT = float(os.environ.get('LIFT_MAX') or 0.5)       # m, top of the lift range

def stamp(h): return h.stamp.sec + h.stamp.nanosec * 1e-9

class Measure(Node):
    def __init__(self):
        super().__init__('lesson2_measure', parameter_overrides=[Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.cmd_pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.lift_pub = self.create_publisher(Float64, '/lift_goal', 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 50)
        self.create_subscription(JointState, '/joint_states', self.on_js, 50)
        self.odom = None; self.wheel = {}; self.lift = None; self.liftv = float('nan')
        self.cmd = 0.0; self.goal = 0.0; self.phase = ''; self.drive = []; self.lrows = []

    def now(self): return self.get_clock().now().nanoseconds * 1e-9

    def on_odom(self, m):
        self.odom = m
        if self.phase == 'drive':
            p, tw = m.pose.pose.position, m.twist.twist
            self.drive.append([stamp(m.header), self.cmd, tw.linear.x, tw.linear.y, tw.angular.z, p.x, p.y]
                              + [self.wheel.get(w, float('nan')) for w in WHEELS])

    def on_js(self, m):
        for i, n in enumerate(m.name):
            if i < len(m.velocity): self.wheel[n] = m.velocity[i]
        if 'lift_carriage_joint' in m.name:
            i = m.name.index('lift_carriage_joint')
            self.lift = m.position[i]
            self.liftv = m.velocity[i] if i < len(m.velocity) else float('nan')
            if self.phase == 'lift':
                self.lrows.append([stamp(m.header), self.goal, self.lift, self.liftv])

    def send_cmd(self):
        msg = TwistStamped(); msg.header.stamp = self.get_clock().now().to_msg(); msg.header.frame_id = 'base_footprint'
        msg.twist.linear.x = self.cmd; self.cmd_pub.publish(msg)

def main():
    out = sys.argv[1]; rclpy.init(); n = Measure()
    def spin_until(cond, wall):
        t = time.time()
        while not cond() and time.time() - t < wall: rclpy.spin_once(n, timeout_sec=0.02)
        return cond()
    if not spin_until(lambda: n.odom is not None and n.lift is not None and n.now() > 0, 25):
        print('ERROR=no /odom, /joint_states or /clock'); return
    # lift down first (the earlier test moved it)
    last = -1.0
    def hold(seconds, every, action, stop=lambda: False, wall_factor=8):
        nonlocal last
        t0, w0 = n.now(), time.time()
        while n.now() - t0 < seconds and time.time() - w0 < seconds * wall_factor + 15 and not stop():
            if n.now() - last >= every: action(); last = n.now()
            rclpy.spin_once(n, timeout_sec=0.01)
        return n.now() - t0
    n.goal = 0.0
    hold(20, 0.5, lambda: n.lift_pub.publish(Float64(data=0.0)), stop=lambda: abs(n.lift) < 0.003)

    # drive: 1 s still, 5 s at V, 4 s stop
    n.phase = 'drive'; marks = []
    for dur, v in ((1.0, 0.0), (5.0, V), (4.0, 0.0)):
        n.cmd = v; marks.append(n.now()); hold(dur, 0.02, n.send_cmd)
    n.phase = ''
    rows = sorted(n.drive); t_on, t_off = marks[1], marks[2]
    res = {}
    if len(rows) < 20:
        print('ERROR=too few /odom messages while driving'); return
    run = [r for r in rows if t_off - 1.0 <= r[0] <= t_off]
    res['steady'] = sum(r[2] for r in run) / max(len(run), 1)
    up = [r for r in rows if r[0] >= t_on and r[2] >= 0.95 * V]
    res['t95'] = (up[0][0] - t_on) if up else float('nan')
    before = [r for r in rows if r[0] <= t_off]; after = [r for r in rows if r[0] > t_off]
    x0, y0 = before[-1][5], before[-1][6]
    still = [r for r in after if abs(r[2]) < 0.01]
    if still:
        res['stop'] = math.hypot(still[0][5] - x0, still[0][6] - y0); res['stop_t'] = still[0][0] - t_off
    else:
        res['stop'] = float('nan'); res['stop_t'] = float('nan')
    tz = rows[0][0]
    with open(os.path.join(out, 'drive.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s', 'cmd_vx', 'odom_vx', 'odom_vy', 'odom_wz', 'odom_x', 'odom_y',
                    'wheel_fl_rad_s', 'wheel_fr_rad_s', 'wheel_rl_rad_s', 'wheel_rr_rad_s'])
        for r in rows: w.writerow([round(r[0] - tz, 4)] + [round(v, 5) for v in r[1:]])

    # lift 0 -> LIFT
    n.phase = 'lift'; n.goal = LIFT; t0 = n.now()
    took = hold(60, 0.5, lambda: n.lift_pub.publish(Float64(data=LIFT)), stop=lambda: abs(n.lift - LIFT) < 0.005, wall_factor=4)
    n.phase = ''
    res['lift_t'] = took if abs(n.lift - LIFT) < 0.005 else float('nan')
    res['lift_end'] = n.lift
    mid = [r for r in n.lrows if 0.2*LIFT <= r[2] <= 0.8*LIFT]
    res['lift_v'] = ((mid[-1][2] - mid[0][2]) / (mid[-1][0] - mid[0][0])) if len(mid) > 2 and mid[-1][0] > mid[0][0] else float('nan')
    if n.lrows:
        tz = n.lrows[0][0]
        with open(os.path.join(out, 'lift.csv'), 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['t_s', 'goal_m', 'lift_pos_m', 'lift_vel_m_s'])
            for r in n.lrows: w.writerow([round(r[0] - tz, 4)] + [round(v, 5) for v in r[1:]])
    for _ in range(4):
        n.lift_pub.publish(Float64(data=0.0)); rclpy.spin_once(n, timeout_sec=0.2)   # lower it again
    try:   # the same plots as PlotJuggler would show, as PNG files for the report
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        tz = rows[0][0]; T = [r[0] - tz for r in rows]
        fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
        ax[0].plot(T, [r[1] for r in rows], '--', label='command vx'); ax[0].plot(T, [r[2] for r in rows], label='odom vx')
        ax[0].axhline(V, color='grey', lw=.6); ax[0].set_ylabel('m/s'); ax[0].legend(); ax[0].grid(alpha=.3)
        ax[0].set_title('0.5 m/s step and stop: steady %.3f m/s, 95%% in %.2f s, stop %.3f m' % (res['steady'], res['t95'], res['stop']))
        for k, lab in zip(range(7, 11), ('FL', 'FR', 'RL', 'RR')): ax[1].plot(T, [r[k] for r in rows], label=lab)
        ax[1].set_ylabel('wheel rad/s'); ax[1].set_xlabel('sim time (s)'); ax[1].legend(); ax[1].grid(alpha=.3)
        fig.tight_layout(); fig.savefig(os.path.join(out, 'drive.png'), dpi=110); plt.close(fig)
        if n.lrows:
            tz = n.lrows[0][0]; T = [r[0] - tz for r in n.lrows]
            fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
            ax[0].plot(T, [r[1] for r in n.lrows], '--', label='goal (/lift_goal)'); ax[0].plot(T, [r[2] for r in n.lrows], label='measured')
            ax[0].set_ylabel('lift m'); ax[0].legend(); ax[0].grid(alpha=.3)
            ax[0].set_title('Lift 0 to %.2f m: %.1f s, cruise %.4f m/s' % (LIFT, res['lift_t'], res['lift_v']))
            ax[1].plot(T, [r[3] for r in n.lrows]); ax[1].axhline(float(os.environ.get('LIFT_SPEED') or 0.0225), color='grey', lw=.6)
            ax[1].set_ylabel('lift m/s'); ax[1].set_xlabel('sim time (s)'); ax[1].grid(alpha=.3)
            fig.tight_layout(); fig.savefig(os.path.join(out, 'lift.png'), dpi=110); plt.close(fig)
    except Exception as e:
        print('NOPLOT=%s' % e)
    for k, v in res.items(): print(f'{k}={v:.3f}')

main()
PYEOF
}

measure_l2() {   # measure_l2 -> speed / stop / lift numbers, CSV for PlotJuggler
  local mdir="$LOGS/lesson2_measurements/$(date +%Y-%m-%d_%H%M)" res
  mkdir -p "$mdir"; write_measure_py
  # the expected lift time comes from the lift_ramp block: travel / speed + speed / acceleration
  local y="$REPO/lesson2_ws/src/rmitbot_controller/config/rmitbot_controller.yaml" la want
  LIFT_MAX=$(sed -n 's/^ *lift_max: *\([0-9.]*\).*/\1/p' "$y"); LIFT_SPEED=$(sed -n 's/^ *lift_speed: *\([0-9.]*\).*/\1/p' "$y"); la=$(sed -n 's/^ *lift_accel: *\([0-9.]*\).*/\1/p' "$y"); export LIFT_MAX LIFT_SPEED
  want=$(awk -v m="$LIFT_MAX" -v v="$LIFT_SPEED" -v a="$la" 'BEGIN {printf "%.1f", m/v + v/a}')
  info "Measuring: 0.5 m/s for 5 s, stop, then the lift 0 to $LIFT_MAX m (about 40 s; the robot drives ~2.5 m)"
  res=$(timeout 300 python3 "$TMP/measure.py" "$mdir" 2>"$TMP/measure.err")
  getv() { sed -n "s/^$1=//p" <<<"$res"; }
  if [[ -n $(getv ERROR) || -z $(getv steady) ]]; then
    bad "Measurement run failed: $(getv ERROR)$(tail -n1 "$TMP/measure.err" | cut -c1-120)" "see $LOG.sim2"
    return
  fi
  local v t95 sd st lt lv
  v=$(getv steady); t95=$(getv t95); sd=$(getv stop); st=$(getv stop_t); lt=$(getv lift_t); lv=$(getv lift_v)
  awk -v v="$v" 'BEGIN {exit !(v > 0.47 && v < 0.53)}' && ok "Steady speed $v m/s at a 0.5 m/s command" ||
    bad "Steady speed $v m/s at a 0.5 m/s command (expect 0.5)" "wheels_radius 0.0485, wheel clamp +/-30, k"
  awk -v t="$t95" 'BEGIN {exit !(t > 0.7 && t < 1.5)}' && ok "Reaches 95% of 0.5 m/s in $t95 s (0.5 m/s^2 limiter: ~0.95 s)" ||
    bad "Time to 95% of 0.5 m/s: $t95 s (expect ~0.95 s from the 0.5 m/s^2 limiter)" "linear max_acceleration in rmitbot_controller.yaml"
  local tot; tot=$(awk -v d="$sd" 'BEGIN {printf "%.3f", d + 0.5*0.1}')
  if awk -v d="$tot" 'BEGIN {exit !(d <= 0.30)}'; then ok "Stops in $sd m ($st s); + 0.05 m for 0.1 s reaction = $tot m, within the ASM1 0.3 m (DI6)"
  elif awk -v d="$sd" 'BEGIN {exit !(d <= 0.30)}'; then
    todo "Stops in $sd m ($st s); + 0.05 m reaction = $tot m, over the ASM1 0.3 m (DI6): no margin left" "decide: brake harder (max_deceleration more negative, check tipping) or accept and note it in the report"
  else bad "Stop distance $sd m from 0.5 m/s, over the ASM1 0.3 m even without reaction time" "max_deceleration in rmitbot_controller.yaml"; fi
  if [[ $lt == nan || -z $lt ]]; then bad "Lift did not reach $LIFT_MAX m (stopped at $(getv lift_end) m)" "lift_max, the command max in rmitbot_ros2_control.xacro and the joint upper limit must be the same; effort 100"
  elif awk -v t="$lt" -v w="$want" 'BEGIN {exit !(t > 0.88*w - 0.3 && t < 1.15*w + 0.5)}'; then ok "Lift 0 to $LIFT_MAX m in $lt s (expected $want s), cruise $lv m/s"
  else bad "Lift 0 to $LIFT_MAX m took $lt s (expected $want s)" "lift_speed / lift_accel in the lift_ramp block; velocity limit of the joint in rmitbot_platform.xacro above lift_speed"; fi
  { echo "# ros2 node list"; timeout 10 ros2 node list 2>/dev/null; echo; echo "# ros2 topic list -t"; timeout 10 ros2 topic list -t 2>/dev/null; } >"$mdir/graph.txt"
  write_graph_py; timeout 60 python3 "$TMP/graph.py" "$mdir/graph.dot" >/dev/null 2>&1 &&
    command -v dot >/dev/null 2>&1 && dot -Tpng "$mdir/graph.dot" -o "$mdir/graph.png" 2>/dev/null
  ok "Saved for the report: $mdir (drive.csv/.png, lift.csv/.png, graph.png = nodes and topics like rqt_graph)"
  info "PlotJuggler: Data > Load CSV > drive.csv, use t_s as the time column"
}

# Node/topic graph like rqt_graph ("Nodes/Topics (all)"), as a Graphviz file: ellipse = node, box = topic,
# arrow = publishes / subscribes. Leaves out ROS's own housekeeping (rosout, parameter events) and this test.
write_graph_py() { cat >"$TMP/graph.py" <<'PYEOF'
import sys, time, rclpy
from rclpy.node import Node
SKIP_T = ('/rosout', '/parameter_events')
rclpy.init(); n = Node('_graph_probe'); t = time.time()
while time.time() - t < 3: rclpy.spin_once(n, timeout_sec=0.1)
edges, nodes, topics = [], set(), {}
for name, ns in n.get_node_names_and_namespaces():
    full = (ns.rstrip('/') + '/' + name)
    if name.startswith('_') or 'ros2cli' in name or name in ('lesson2_measure', 'tip_test', 'launch_ros'): continue
    try:
        pubs = n.get_publisher_names_and_types_by_node(name, ns); subs = n.get_subscriber_names_and_types_by_node(name, ns)
    except Exception: continue
    nodes.add(full)
    for tp, ty in pubs:
        if tp in SKIP_T or tp.endswith('/transition_event'): continue
        topics[tp] = ty[0]; edges.append((full, tp))
    for tp, ty in subs:
        if tp in SKIP_T or tp.endswith('/transition_event'): continue
        topics[tp] = ty[0]; edges.append((tp, full))
used = {a for a, b in edges} | {b for a, b in edges}
with open(sys.argv[1], 'w') as f:
    f.write('digraph ros { rankdir=LR; node [fontname="Helvetica", fontsize=11];\n')
    for x in sorted(nodes & used): f.write('  "%s" [shape=ellipse, style=filled, fillcolor="#dbe9f6"];\n' % x)
    for x in sorted(topics):
        if x in used: f.write('  "%s" [shape=box, label="%s\\n(%s)"];\n' % (x, x, topics[x].split('/')[-1]))
    for a, b in edges: f.write('  "%s" -> "%s";\n' % (a, b))
    f.write('}\n')
PYEOF
}

# Stand-in for xterm in the live test: runs the lesson's own keyboard node (same launch file, same remaps) in a
# pseudo-terminal and types whatever the test writes into the pipe $ROSTEST_KEYS.
write_xterm_py() { mkdir -p "$TMP/bin"; cat >"$TMP/bin/xterm" <<'PYEOF'
#!/usr/bin/env python3
import os, pty, select, signal, subprocess, sys
a = sys.argv[1:]; a = a[1:] if a[:1] == ['-e'] else a
m, s = pty.openpty(); p = subprocess.Popen(a, stdin=s, stdout=s, stderr=s); os.close(s)
signal.signal(signal.SIGINT, signal.SIG_IGN)      # the keyboard node gets the same Ctrl-C; wait for it to finish
k = os.open(os.environ['ROSTEST_KEYS'], os.O_RDWR)
while p.poll() is None:
    r, _, _ = select.select([m, k], [], [], 0.5)
    if m in r:
        try: os.read(m, 4096)
        except OSError: break
    if k in r: os.write(m, os.read(k, 64))
PYEOF
  chmod +x "$TMP/bin/xterm"; }

# Presses keys like a person: r r (raise), f f (lower), then holds ',' (backward) and lets go,
# then the same with 'j' (turn left): a release must stop the turning too (22 Dec 2026: a missing th = 0.0).
# Prints LIFT|rise|left over  and  STOP|speed at release|peak deceleration (over 0.1 s, from /odom).
write_keys_py() { cat >"$TMP/keys.py" <<'PYEOF'
import os, sys, time, rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
rclpy.init(); n = Node('keyboard_test'); S = {'lift': None}; V = []
def js(m):
    if 'lift_carriage_joint' in m.name: S['lift'] = m.position[m.name.index('lift_carriage_joint')]
n.create_subscription(JointState, '/joint_states', js, 20)
n.create_subscription(Odometry, '/odom', lambda m: V.append((m.header.stamp.sec + m.header.stamp.nanosec * 1e-9, m.twist.twist.linear.x, m.twist.twist.angular.z)), 100)
keys = os.open(sys.argv[1], os.O_RDWR)
def spin(sec, until=lambda: False):
    t = time.time()
    while time.time() - t < sec and not until(): rclpy.spin_once(n, timeout_sec=0.01)
def press(k): os.write(keys, k.encode())
spin(10, lambda: S['lift'] is not None and V)
if S['lift'] is None or not V: print('ERROR|no /joint_states or /odom'); sys.exit()
p0 = S['lift']
for _ in range(2): press('r'); spin(0.3)
spin(6, lambda: S['lift'] > p0 + 0.038); up = S['lift'] - p0
for _ in range(2): press('f'); spin(0.3)
spin(6, lambda: S['lift'] < p0 + 0.002); print('LIFT|%.3f|%.3f' % (up, S['lift'] - p0), flush=True)
def hold(k):
    press(k); spin(0.5); t = time.time()                # key down, then the 0.5 s auto-repeat delay
    while time.time() - t < 0.8: press(k); spin(0.03)   # auto-repeat, ~33 per second
    i = len(V) - 1; spin(3.5); return V[i:]             # let go
W = hold(',')
peak = 0.0; j = 0
for k in range(len(W)):
    while W[k][0] - W[j][0] > 0.1: j += 1
    if W[k][0] - W[j][0] > 0.05: peak = max(peak, abs(W[k][1] - W[j][1]) / (W[k][0] - W[j][0]))
print('STOP|%.2f|%.2f|%.2f' % (abs(W[0][1]), peak, abs(W[-1][1])), flush=True)
W = hold('j'); print('TURN|%.2f|%.2f' % (abs(W[0][2]), abs(W[-1][2]))); press('k'); spin(1.0)
PYEOF
}

keyboard_test() {   # the lesson's keyboard node: lift keys, and what happens when a driving key is released
  local res up left v peak end turn tend
  res=$(timeout 60 python3 "$TMP/keys.py" "$ROSTEST_KEYS" 2>/dev/null)
  IFS='|' read -r _ up left <<<"$(grep '^LIFT|' <<<"$res")"
  if awk -v u="${up:-0}" -v l="${left:-9}" 'BEGIN {exit !(u > 0.03 && u < 0.05 && l < 0.005 && l > -0.005)}'; then
    ok "Keyboard: r r raises the lift $up m, f f brings it back"
  else bad "Keyboard lift keys: r r moved the lift ${up:-nothing} m (expect 0.04), ${left:-?} m left after f f" "rmitbot_teleop_keyboard.py running? lift_ramp running?"; fi
  IFS='|' read -r _ v peak end <<<"$(grep '^STOP|' <<<"$res")"
  if ! awk -v v="${v:-0}" -v e="${end:-9}" 'BEGIN {exit !(v > 0.2 && e < 0.05)}'; then
    bad "Keyboard: holding ',' gave ${v:-no} m/s, ${end:-?} m/s left 3.5 s after release" "keyboard node, twist_mux (lessons 5, 6), /cmd_vel"
  elif awk -v p="$peak" 'BEGIN {exit !(p < 1.0)}'; then ok "Keyboard: releasing a key slows down on the ramp (peak $peak m/s², limit 0.5)"
  else todo "Keyboard: releasing a key stops the robot dead (peak $peak m/s², the ramp is 0.5) (F22)" "$KEYFIX"; fi
  IFS='|' read -r _ turn tend <<<"$(grep '^TURN|' <<<"$res")"
  if awk -v v="${turn:-0}" -v e="${tend:-9}" 'BEGIN {exit !(v > 0.3 && e < 0.05)}'; then ok "Keyboard: releasing a turning key stops the turn"
  else bad "Keyboard: turning at ${turn:-no} rad/s, still ${tend:-?} rad/s 3.5 s after the key was released" "rmitbot_teleop_keyboard.py, the key == '' branch: set th = 0.0 as well as x, y, z"; fi
}

tf_test() {   # tf_test N WSDIR: who publishes odom -> base_footprint, and the view_frames PDF for the report
  local out="$LOGS/tf_tree" name="lesson$1_frames" want rate flag
  mkdir -p "$out"; rm -f "$out/$name.gv" "$out/$name.pdf"
  ( cd "$out" && timeout 25 ros2 run tf2_tools view_frames -o "$name" ) >/dev/null 2>&1
  want=$(yaml_val "$2/src/rmitbot_localization/config/ekf.yaml" frequency)
  rate=$(grep '"odom" -> "base_footprint"' "$out/$name.gv" 2>/dev/null | sed -E 's/.*Average rate: ([0-9.]+).*/\1/')
  flag=$(timeout 10 ros2 param get /mecanum_drive_controller enable_odom_tf 2>/dev/null | grep -oE 'True|False')
  if [[ -z $rate ]]; then
    bad "No odom -> base_footprint transform" "EKF running? publish_tf: true in ekf.yaml"
  # view_frames cannot name the sender (Jazzy), so: the controller is told not to send it, and the rate is the EKF's.
  elif [[ $flag == False ]] && awk -v r="$rate" -v w="${want:-30}" 'BEGIN {exit !(r > 0.8*w && r < 1.2*w)}'; then
    ok "odom -> base_footprint comes from the EKF ($rate Hz, ekf.yaml says $want; controller enable_odom_tf: $flag)"
  else bad "odom -> base_footprint: $rate Hz (ekf.yaml says $want), controller enable_odom_tf: ${flag:-?}" "only the EKF may send it: enable_odom_tf: false; a rate far above $want Hz means two senders"; fi
  [[ -s $out/$name.pdf ]] && info "TF tree for the report: ${out#"$REPO"/}/$name.pdf"
}

write_tag_py() { cat >"$TMP/tag.py" <<'PYEOF'
# Lesson 6: drive around the wall on the keyboard topic (if the tag is behind it), then let Nav2 look at the AprilTag from about 2 m and 1 m.
# "camera" = Gazebo's true robot position + what the camera measured, so it shows the camera and tag size only.
# "map" = the tag in the map frame, so it also holds the EKF and SLAM error: this is what the robot would use.
import math, os, re, sys, threading, time
import rclpy
from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from rclpy.time import Time
from apriltag_msgs.msg import AprilTagDetectionArray
from geometry_msgs.msg import TwistStamped
from nav2_msgs.action import NavigateToPose
from std_msgs.msg import Float64MultiArray
from tf2_ros import Buffer, TransformListener
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
world, sdf = sys.argv[1:3]
TAG = [float(v) for v in re.search(r'<pose>\s*([^<]+)</pose>', open(sdf).read()).group(1).split()[:3]]
CAM = [0.0, 0.0, 0.0]                          # where the camera sits on the robot, read from TF below
rclpy.init(); n = rclpy.create_node('tag_check', parameter_overrides=[Parameter('use_sim_time', value=True)])
P = [None]; seen = []; R = {}
def pose(m):
    for o in m.pose:
        if o.name == 'rmitbot': P[0] = (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w))
gz = Gz(); gz.subscribe(Pose_V, world, pose)
def far():                                     # true distance from camera to tag
    x, y, a = P[0]; c, s = math.cos(a), math.sin(a)
    return math.dist(TAG, (x + CAM[0]*c - CAM[1]*s, y + CAM[0]*s + CAM[1]*c, CAM[2]))
def det(m):
    if P[0] and any(d.id == 0 for d in m.detections):
        seen.append((time.time(), far()))
n.create_subscription(AprilTagDetectionArray, '/detections', det, 10)
buf = Buffer(); tfl = TransformListener(buf, n)
key = n.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10); ac = ActionClient(n, NavigateToPose, 'navigate_to_pose')
ex = SingleThreadedExecutor(); ex.add_node(n); threading.Thread(target=ex.spin, daemon=True).start()
def until(f, t):
    e = time.time() + t
    while time.time() < e:
        if f(): return True
        time.sleep(0.05)
    return False
def end(msg=None):
    if msg: print('fail', msg)
    sys.stdout.flush(); os._exit(0)
if not until(lambda: P[0], 10): end('no robot pose from Gazebo')
if not until(lambda: buf.can_transform('base_footprint', 'camera_link', Time()), 10): end('no base_footprint -> camera_link transform')
v = buf.lookup_transform('base_footprint', 'camera_link', Time()).transform.translation; CAM[:] = v.x, v.y, v.z
print(f'camera {CAM[0]:.2f} {CAM[2]:.2f} {TAG[2]:.2f}')
tilt = n.create_publisher(Float64MultiArray, '/camera_tilt_controller/commands', 10); TILT = until(lambda: tilt.get_subscription_count() > 0, 6); time.sleep(1); OWN = 'tag_tilt' in n.get_node_names()   # OWN: the robot searches by itself
wrap = lambda a: math.atan2(math.sin(a), math.cos(a))
for gx, gy in ((0, 2.8), (3.0, 2.8), (3.0, 0.6)) if TAG[0] > 1 else ():   # only if the tag is behind the wall
    e = time.time() + 40; d = 9
    while time.time() < e:
        x, y, a = P[0]; d = math.hypot(gx - x, gy - y)
        if d < 0.1: break
        w = math.atan2(gy - y, gx - x) - a; h = wrap(w) if d > 0.3 else 0.0; v = min(0.5, 0.9*d)*max(0.0, math.cos(h)); m = TwistStamped()
        m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = v*math.cos(w), v*math.sin(w), max(-0.8, min(0.8, 1.5*h)); key.publish(m); time.sleep(0.03)
    if d > 0.3: end(f'the drive around the wall stopped at {P[0][0]:.1f}, {P[0][1]:.1f}')
key.publish(TwistStamped()); time.sleep(6)      # let the map catch up, and twist_mux hand over to Nav2
if not ac.wait_for_server(5.0): end('no navigate_to_pose server')
av = lambda L: [sum(c)/len(L) for c in zip(*L)]; er = lambda q: 100*math.dist(q, TAG)
def look(word):
    time.sleep(2); t0 = time.time(); C = []; M = []; last = None
    while time.time() - t0 < 3:
        try:
            q = buf.lookup_transform('base_footprint', 'tag36h11:0', Time())
            if q.header.stamp != last and (n.get_clock().now() - Time.from_msg(q.header.stamp)) < Duration(seconds=1.0):
                last = q.header.stamp; v = q.transform.translation; x, y, a = P[0]
                C.append((x + v.x*math.cos(a) - v.y*math.sin(a), y + v.x*math.sin(a) + v.y*math.cos(a), v.z))
                v = buf.lookup_transform('map', 'tag36h11:0', Time()).transform.translation; M.append((v.x, v.y, v.z))
        except Exception: pass
        time.sleep(0.03)
    if len(C) < 3: print(f'un{word} {far():.2f}'); return
    c, mp = av(C), av(M)
    print(f'{word} {far():.2f} {er(c):.1f} {er(mp):.1f} {100*max(math.dist(q, c) for q in C):.1f} {len(C)} ({c[0]:.2f},{c[1]:.2f},{c[2]:.2f}) ({mp[0]:.2f},{mp[1]:.2f},{mp[2]:.2f})')
def point(a): a = max(-0.5, min(0.8, a)); tilt.publish(Float64MultiArray(data=[a])); return a
def pitch(): q = buf.lookup_transform('base_footprint', 'camera_link', Time()).transform.rotation; return 2*math.atan2(q.y, q.w)
def search():                                  # the tag may hang at any height: tilt until it is seen, then centre it. + = down
    if OWN:                                    # tag_tilt.py does it: wait until it sees the tag and holds still for 1.5 s
        t0 = time.time(); H = []
        while time.time() - t0 < 20:
            H = [h for h in H if time.time() - h[0] < 1.5] + [(time.time(), pitch())]
            if seen and seen[-1][0] > time.time() - 0.3 and time.time() - t0 > 1.6 and max(h[1] for h in H) - min(h[1] for h in H) < 0.005:
                print(f'own {math.degrees(pitch()):.0f} {time.time() - t0 - 1.5:.0f}'); return pitch()
            time.sleep(0.05)
        print('lost'); return 0.0
    for a in (0.0, 0.3, 0.6, 0.8, -0.3, -0.5):
        point(a); time.sleep(1.2); t = time.time()
        if until(lambda: seen and seen[-1][0] > t, 0.6):
            q = buf.lookup_transform('base_footprint', 'tag36h11:0', Time()).transform.translation
            a = point(math.atan2(CAM[2] - q.z, math.hypot(q.x - CAM[0], q.y - CAM[1]))); print(f'aim {math.degrees(a):.0f}'); return a
    return point(0.0)
aim = 0.0
for d in (2.0, 1.0):
    gx = TAG[0] - d - CAM[0]
    g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; g.pose.pose.position.x = gx; g.pose.pose.orientation.w = 1.0
    f = ac.send_goal_async(g); until(f.done, 10); h = f.result() if f.done() else None
    if h is None or not h.accepted: end(f'Nav2 refused the goal x {gx:.1f}')
    r = h.get_result_async()
    if not until(r.done, 80) or r.result().status != 4: end(f'Nav2 did not reach x {gx:.1f}, y 0')
    if TILT: aim = search()
    look('tag')
if TILT and not OWN: print('noown')
if TILT and not OWN:                           # 11 deg away from the tag: the picture moves, the measured place of the tag must not
    point(aim - 0.2 if aim > 0.5 else aim + 0.2); look('tilted'); point(0.0)
if seen: print(f'far {max(s[1] for s in seen):.2f}')
end()
PYEOF
}

tag_test() {   # tag_test WSDIR WORLD_TOPIC: the camera finds the AprilTag at the right place
  local res k a b c d e f g n_ok=0
  write_tag_py
  res=$(timeout 300 python3 "$TMP/tag.py" "$2" "$1/src/rmitbot_description/models/apriltag_36h11_0/model.sdf" 2>"$TMP/tag.err")
  while read -r k a b c d e f g; do
    case $k in
      fail) bad "AprilTag check stopped: $a $b $c $d $e $f $g" "Nav2 and twist_mux log in $LOG.sim6" ;;
      untag) info "AprilTag not detected from $a m" ;;
      own) ok "The robot tilts the camera to the tag by itself: $a deg (+ = down), $b s" ;;
      lost) bad "The robot did not find the tag by tilting in 20 s" "tag_tilt.py: sweep, /detections, limits" ;;
      noown) todo "The robot cannot search for the tag by itself yet (the test did it)" "tag_tilt.py in apriltag.launch.py, see lesson6_steps_for_huy.md" ;;
      aim) info "Found the tag by tilting, centred at $a deg (+ = down)" ;;
      camera) info "Camera $a m in front of the robot's centre, $b m high; tag $c m high" ;;
      untilted) bad "AprilTag lost when the camera tilts by 11 deg" "camera_tilt_joint axis 0 1 0; camera_tilt_controller active?" ;;
      tilted) if awk -v d="$a" -v x="$b" 'BEGIN {m = 3*d; if (m < 3) m = 3; exit !(x < m)}'; then
          ok "Camera tilted 11 deg off the tag: its measured place stays right ($b cm off)"
        else bad "Camera tilted 11 deg off the tag: its measured place moves ($b cm off, camera says $f)" "TF must follow the servo: joint_state_broadcaster publishes camera_tilt_joint?"; fi ;;
      far) info "AprilTag first detected from $a m on this drive" ;;
      tag) n_ok=$(( n_ok + 1 ))
        if awk -v d="$a" -v x="$b" -v y="$c" 'BEGIN {m = 3*d; if (m < 3) m = 3; exit !(x < m && y < 15)}'; then
          ok "AprilTag id 0 from $a m: position $b cm off by camera alone, $c cm off on the map (scatter $d cm, $e samples)"
        else bad "AprilTag from $a m is at the wrong place: camera says $f, map says $g ($b / $c cm off)" "tag size 0.1296 in apriltag_params.yaml; camera_joint in rmitbot_camera.xacro; map error if only the second is large"; fi ;;
    esac
  done <<<"$res"
  [[ -n $res ]] || { bad "The AprilTag check did not run" "$(tail -n 1 "$TMP/tag.err" | cut -c1-160)"; return; }
  (( n_ok )) || grep -q '^fail' <<<"$res" || bad "AprilTag never detected, from about 2 m and 1 m" "apriltag_node running? /camera/image remap in apriltag.launch.py; tag family 36h11"
}

joy_test() {   # joy_test WSDIR: teleopjoy.launch.py with a simulated pad on /joy
  local dir=$1 jlog="$TMP/joy.log" a b d t=0 en
  ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1
    exec setsid ros2 launch rmitbot_controller teleopjoy.launch.py ) >"$jlog" 2>&1 &
  JOY_PID=$!
  until timeout 6 ros2 node list 2>/dev/null | grep -q teleop_twist_joy_node; do
    (( t >= 40 )) && break; sleep 2; t=$(( t + 8 ))
  done
  if ! timeout 6 ros2 node list 2>/dev/null | grep -q teleop_twist_joy_node; then
    bad "teleopjoy.launch.py did not start teleop_twist_joy_node" "see $LOG.joy (joy, teleop_twist_joy, twist_stamper installed?)"
    cp "$jlog" "$LOG.joy"; stop_joy; return
  fi
  sleep 2
  if grep -qi "opened joystick" "$jlog"; then
    skip "A real pad is connected, so the simulated-pad test is skipped: test the pad by hand"; stop_joy; return
  fi
  local axes='[0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]'
  local lb='[0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]' none='[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]'
  en=$(yaml_val "$dir/src/rmitbot_controller/config/xbox_teleop.yaml" require_enable_button)
  if [[ $en == true ]]; then
    a=$(read_odom); timeout 15 ros2 topic pub -r 20 -t 40 /joy sensor_msgs/msg/Joy "{axes: $axes, buttons: $none}" >/dev/null 2>&1
    sleep 1.5; b=$(read_odom); d=$(dist "$a" "$b")
    awk -v d="$d" 'BEGIN {exit !(d < 0.05)}' && ok "Simulated pad, stick forward without LB: the robot stays put ($d m)" ||
      bad "Simulated pad drove $d m without LB held" "xbox_teleop.yaml: require_enable_button: true, enable_button: 6"
  fi
  a=$(read_odom); timeout 15 ros2 topic pub -r 20 -t 40 /joy sensor_msgs/msg/Joy "{axes: $axes, buttons: $lb}" >/dev/null 2>&1
  sleep 1.5; b=$(read_odom); d=$(dist "$a" "$b")
  awk -v d="$d" 'BEGIN {exit !(d > 0.25)}' && ok "Simulated pad, LB + stick forward: drove $d m (joy -> teleop_twist_joy -> twist_stamper -> /cmd_vel)" ||
    bad "Simulated pad with LB held did not drive (moved $d m)" "teleopjoy.launch.py remaps: cmd_vel_joystick_unstamped -> twist_stamper -> cmd_vel"
  # L2-1 lift buttons (hold LB + Y raise, LB + A lower, release = stop), if the lift node is in the launch file
  if grep -qE '^[^#]*rmitbot_teleop_joy_lift' "$dir/src/rmitbot_controller/launch/teleopjoy.launch.py" 2>/dev/null; then
    local zero='[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]' p0 p1 p2 up down
    local yonly='[0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]' lby='[0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]'
    local lba='[1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]'
    pad() { timeout 15 ros2 topic pub -r 20 -t "$2" /joy sensor_msgs/msg/Joy "{axes: $zero, buttons: $1}" >/dev/null 2>&1; }
    sleep 2   # let the base stop after the drive above (the lift refuses to move while it rolls)
    p0=$(lift_pos); pad "$yonly" 40; sleep 1; p1=$(lift_pos)
    awk -v a="$p0" -v b="$p1" 'BEGIN {d=b-a; if (d<0) d=-d; exit !(d < 0.005)}' &&
      ok "Simulated pad, Y without LB: the lift stays put" ||
      bad "Simulated pad moved the lift with Y alone ($p0 -> $p1 m)" "xbox_teleop.yaml rmitbot_teleop_joy_lift: enable_button 6"
    # Read p1 only after the release has been published: ros2 topic pub needs ~1 s to start, and until the
    # release arrives the last message (LB + Y held) still counts, so the lift is still rising (20 Dec 2026, F11).
    pad "$lby" 80; pad "$none" 10; p1=$(lift_pos); sleep 3; p2=$(lift_pos)
    up=$(awk -v a="$p0" -v b="$p1" 'BEGIN {printf "%.3f", b-a}')
    awk -v u="$up" 'BEGIN {exit !(u > 0.04)}' && ok "Simulated pad, hold LB + Y for 4 s: lift rose $up m (~0.08 at 22.5 mm/s, ~0.45 at 0.12 m/s)" ||
      bad "Simulated pad, LB + Y held 4 s: lift moved only $up m" "rmitbot_teleop_joy_lift running? raise_button 4, lift_ramp running?"
    awk -v a="$p1" -v b="$p2" 'BEGIN {d=b-a; if (d<0) d=-d; exit !(d < 0.006)}' &&
      ok "Simulated pad, release: the lift stops ($(awk -v a="$p1" -v b="$p2" 'BEGIN {printf "%.4f", b-a}') m after release)" ||
      bad "Lift kept moving after the buttons were released ($p1 -> $p2 m)" "stop() in rmitbot_teleop_joy_lift.py"
    pad "$lba" 80; pad "$none" 10; sleep 3; p0=$(lift_pos)
    down=$(awk -v a="$p2" -v b="$p0" 'BEGIN {printf "%.3f", a-b}')
    awk -v u="$down" 'BEGIN {exit !(u > 0.04)}' && ok "Simulated pad, hold LB + A for 4 s: lift lowered $down m" ||
      bad "Simulated pad, LB + A held 4 s: lift lowered only $down m" "lower_button 0 in xbox_teleop.yaml"
    timeout 5 ros2 topic pub --once /lift_goal std_msgs/msg/Float64 "{data: 0.0}" >/dev/null 2>&1
  fi
  stop_joy
}

sim_test() {   # sim_test N
  local n=$1 ws="lesson${1}_ws" dir="$REPO/lesson${1}_ws" slog="$TMP/sim$1.log"
  section "S$n" "Lesson $n live test in Gazebo: does everything work?"
  [[ $n =~ ^[2-6]$ ]] || { skip "Only lessons 2 to 6 run in Gazebo"; return; }
  (( HAVE_ROS )) || { skip "ROS not found"; return; }
  [[ ${BUILD_OK[$ws]:-0} == 1 ]] || { skip "$ws does not build, see Builds"; return; }
  [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]] || { skip "No screen: run it on the desktop, not over SSH"; return; }
  (( n == 6 && ! HAVE_APRILTAG )) && { skip "apriltag_ros is not installed here, so lesson 6 cannot launch (rerun the installer)"; return; }

  # Own ROS domain and Gazebo partition: a simulation you already have open is not touched.
  [[ -n ${ROS_DOMAIN_ID+x} ]] && OLD_DOMAIN=$ROS_DOMAIN_ID
  export ROS_DOMAIN_ID=$(( 80 + RANDOM % 20 )) GZ_PARTITION="rostest_$$"
  # The keyboard node gets its keys from the test instead of a window.
  export ROSTEST_KEYS="$TMP/keys"; rm -f "$ROSTEST_KEYS"; mkfifo "$ROSTEST_KEYS"; write_xterm_py; write_keys_py
  touch "$TMP/start_sim$n"
  info "Starting lesson $n (Gazebo and RViz open for 1 to 3 minutes and close by themselves; don't touch them)"
  ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1
    PATH="$TMP/bin:$PATH" exec setsid ros2 launch rmitbot_bringup rmitbot.launch.py ) >"$slog" 2>&1 &
  SIM_PID=$!

  # 1. Controllers active
  local want=(joint_state_broadcaster mecanum_drive_controller lift_controller) t=0 ctl c missing=()
  while (( t < 120 )); do
    ctl=$(timeout 8 ros2 control list_controllers 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g')
    missing=(); for c in "${want[@]}"; do grep -qE "^\s*$c\b.*\bactive\b" <<<"$ctl" || missing+=("$c"); done
    (( ${#missing[@]} == 0 )) && break
    kill -0 "$SIM_PID" 2>/dev/null || break
    sleep 4; t=$(( t + 12 ))
  done
  if (( ${#missing[@]} )); then
    bad "Not active after 2 minutes: ${missing[*]}" "see the launch log: $LOG.sim$n (first error below)"
    grep -m3 -iE '\[error\]|error:' "$slog" | cut -c1-160 | while read -r line; do info "$line"; done
    cp "$slog" "$LOG.sim$n"; stop_sim; return
  fi
  ok "Controllers active: ${want[*]}"
  sleep 3   # let the robot settle after spawning

  # 1b. Stands still with the real masses: no odom drift, no sinking or tipping in Gazebo, lift holds
  local world o0 o1 g0 g1 l0 l1
  world=$(timeout 10 gz topic -l 2>/dev/null | grep -m1 -oE '^/world/[^/]+/pose/info$')
  o0=$(read_odom); g0=$(gz_pose "$world"); l0=$(lift_pos)
  sleep 8
  o1=$(read_odom); g1=$(gz_pose "$world"); l1=$(lift_pos)
  if [[ -n $o0 && -n $o1 ]]; then
    awk -v a="$o0" -v b="$o1" 'BEGIN {split(a,p," "); split(b,q," "); d=sqrt((q[1]-p[1])^2+(q[2]-p[2])^2); y=q[3]-p[3]; if (y<0) y=-y
         printf "%.3f m, %.3f rad", d, y; exit !(d < 0.01 && y < 0.01)}' >"$TMP/d" &&
      ok "Stands still for 8 s: odom drift $(cat "$TMP/d")" ||
      bad "Odometry drifts with no command: $(cat "$TMP/d") in 8 s" "spawn kick (lift lower limit, G1) or wheels slipping: check masses and wheel friction"
  fi
  if [[ -n $g0 && -n $g1 ]]; then
    awk -v a="$g0" -v b="$g1" 'BEGIN {split(a,p," "); split(b,q," "); dz=q[3]-p[3]; r=q[4]; pt=q[5]; if (r<0) r=-r; if (pt<0) pt=-pt
         printf "height change %.4f m, roll %.3f, pitch %.3f rad", dz, r, pt; exit !(dz > -0.005 && r < 0.035 && pt < 0.035)}' >"$TMP/d" &&
      ok "Gazebo: no sinking or tipping ($(cat "$TMP/d"))" ||
      bad "Gazebo: the robot sinks or leans ($(cat "$TMP/d"))" "inertias in rmitbot_platform.xacro, collision boxes, wheel contacts"
  else info "Gazebo pose not readable (gz topic), sinking check skipped"; fi
  if [[ -n $l0 && -n $l1 ]]; then
    awk -v a="$l0" -v b="$l1" 'BEGIN {d=b-a; if (d<0) d=-d; printf "%.4f", d; exit !(d < 0.003)}' >"$TMP/d" &&
      ok "Lift holds its height with the carriage mass (moved $(cat "$TMP/d") m in 8 s)" ||
      bad "Lift sags or creeps: $(cat "$TMP/d") m in 8 s" "lift_controller active? damping, effort 100 in the lift joint"
  fi

  # 2. /cmd_vel wiring: a publisher, the TwistStamped type, mecanum_drive_controller listening
  local tinfo subs
  timeout 6 ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped "{}" >/dev/null 2>&1 &
  sleep 3; tinfo=$(timeout 8 ros2 topic info -v /cmd_vel 2>/dev/null); wait $! 2>/dev/null
  subs=$(awk '/^Subscription count/ {s=1} s && /^Node name:/ {print $3}' <<<"$tinfo" | tr '\n' ' ')
  if grep -q 'mecanum_drive_controller' <<<"$subs" && grep -q 'TwistStamped' <<<"$tinfo"; then
    ok "/cmd_vel: TwistStamped, publisher count $(awk '/^Publisher count/ {print $3}' <<<"$tinfo"), subscriber ${subs% }"
  else bad "/cmd_vel is not wired to mecanum_drive_controller (subscribers: ${subs:-none})" "reference remap in controller.launch.py"; fi
  timeout 8 ros2 topic list 2>/dev/null | grep -qx /odom && ok "/odom published (renamed from mecanum_drive_controller/odometry)" ||
    bad "No /odom topic" "odometry remap in controller.launch.py"

  # 3. Drives forward (backward in ed3_room), sideways, turns (read from /odom). Each command lasts 2 s, and the
  # controller keeps the last one for another 1 s (reference_timeout), so 0.3 m/s gives ~0.8 m, 0.5 rad/s ~1.35 rad
  local a b gs ge os sx=1 dirw=forward
  # ed3_room (lessons 4-6): the inner wall's face is 0.95 m in front of the spawn point and the bumper is ~0.17 m
  # ahead of the centre, so 0.8 m forward hits it (odom then disagrees with Gazebo). Drive backward there.
  [[ $world == */ed3_room/* ]] && { sx=-1; dirw=backward; }
  gs=$(gz_pose "$world")
  a=$(read_odom); os=$a
  if [[ -z $a ]]; then bad "No /odom messages" "is mecanum_drive_controller/odometry remapped to odom?"
  else
    drive "{linear: {x: $( (( sx > 0 )) && echo 0.3 || echo -0.3)}}"; b=$(read_odom)
    awk -v a="$a" -v b="$b" -v s="$sx" 'BEGIN {split(a,p," "); split(b,q," "); d=s*(q[1]-p[1]); printf "%.2f\n", d; exit !(d > 0.25)}' >"$TMP/d" &&
      ok "Drives $dirw: $(cat "$TMP/d") m (expect ~0.8)" ||
      bad "Did not drive $dirw (odom x changed $(cat "$TMP/d") m)" "controller log, wheel joints, max_deceleration negative"
    a=$b; drive "{linear: {y: 0.3}}"; b=$(read_odom)
    awk -v a="$a" -v b="$b" 'BEGIN {split(a,p," "); split(b,q," "); d=q[2]-p[2]; printf "%.2f\n", d; exit !(d > 0.25)}' >"$TMP/d" &&
      ok "Strafes left: $(cat "$TMP/d") m (mecanum sideways)" ||
      bad "Did not strafe (odom y changed $(cat "$TMP/d") m)" "wheel order / roller directions in the URDF"
    a=$b; drive "{angular: {z: 0.5}}"; b=$(read_odom)
    awk -v a="$a" -v b="$b" 'BEGIN {split(a,p," "); split(b,q," "); d=q[3]-p[3]; printf "%.2f\n", d; exit !(d > 0.4)}' >"$TMP/d" &&
      ok "Turns left: $(cat "$TMP/d") rad (expect ~1.35)" ||
      bad "Did not turn (yaw changed $(cat "$TMP/d") rad)" "check k (sum_of_robot_center_projection_on_X_Y_axis)"
    # RViz draws the robot from /odom (wheel odometry); Gazebo shows where it really is. They must agree.
    ge=$(gz_pose "$world")
    if [[ -n $gs && -n $ge ]]; then
      awk -v o0="$os" -v o1="$b" -v g0="$gs" -v g1="$ge" 'BEGIN {
          split(o0,a," "); split(o1,b," "); split(g0,c," "); split(g1,d," ")
          r = a[3] - c[6]; gx = d[1]-c[1]; gy = d[2]-c[2]          # Gazebo motion turned into the odom frame
          ex = (b[1]-a[1]) - (gx*cos(r) - gy*sin(r)); ey = (b[2]-a[2]) - (gx*sin(r) + gy*cos(r))
          e = sqrt(ex*ex + ey*ey); y = (b[3]-a[3]) - (d[6]-c[6]); if (y<0) y=-y
          printf "%.3f m, %.3f rad", e, y; exit !(e < 0.15 && y < 0.15) }' >"$TMP/d" &&
        ok "RViz and Gazebo agree after driving (odometry vs true pose: $(cat "$TMP/d"))" ||
        bad "Odometry and Gazebo disagree after driving ($(cat "$TMP/d"))" "if strafing moved odom but not Gazebo: the wheel friction (mu2, fdir1) is not in the model; check gz sdf -p for fdir1 (a named <collision> in the platform blocks rmitbot_gazebo.xacro). Else wheels_radius, k, wheel order"
    fi
  fi
  keyboard_test
  (( n == 2 )) && joy_test "$dir"

  # 4. Lift follows /lift_goal through lift_ramp
  local p0 p1
  p0=$(lift_pos)
  if [[ -z $p0 ]]; then bad "lift_carriage_joint is not in /joint_states" "lift joint in rmitbot_ros2_control.xacro"
  else
    timeout 10 ros2 topic pub -t 3 -r 2 /lift_goal std_msgs/msg/Float64 "{data: 0.1}" >/dev/null 2>&1
    sleep 8; p1=$(lift_pos)
    if awk -v p="$p1" 'BEGIN {exit !(p > 0.085 && p < 0.115)}'; then ok "Lift follows /lift_goal: 0.10 m asked, $(printf '%.3f' "$p1") m reached"
    else bad "Lift did not reach 0.10 m (from $p0 to $p1)" "lift_controller and lift_ramp running? lower limit -0.01 (G1)"; fi
    timeout 10 ros2 topic pub -t 2 -r 2 /lift_goal std_msgs/msg/Float64 "{data: 0.0}" >/dev/null 2>&1
  fi
  (( n == 2 )) && measure_l2

  # 5. Lesson 3 on: IMU and EKF
  if (( n >= 3 )); then
    local hz
    hz=$(topic_hz /imu); [[ -n $hz ]] && ok "/imu publishes (${hz} Hz)" || bad "No /imu data" "IMU bridge in gazebo.launch.py"
    timeout 10 ros2 topic echo /odom_ekf --once >/dev/null 2>&1 && ok "/odom_ekf publishes (EKF output)" ||
      bad "No /odom_ekf data" "ekf.yaml topics, localization.launch.py remap"
    tf_test "$n" "$dir"
  fi

  # 6. Lesson 4 on: lidar, map
  if (( n >= 4 )); then
    local hz len
    hz=$(topic_hz /scan)
    if [[ -n $hz ]] && awk -v h="$hz" 'BEGIN {exit !(h > 5 && h < 15)}'; then ok "/scan at $hz Hz (rmitbot_laser.xacro update_rate; our real A1M8: 7.3)"
    else bad "/scan rate is '${hz:-none}' (expect ~10 Hz)" "laser bridge in gazebo.launch.py; in a VM gpu_lidar can fail"; fi
    len=$(timeout 10 ros2 topic echo /scan --once --no-arr 2>/dev/null | awk '/^ranges:/ {match($0, /length: [0-9]+/); print substr($0, RSTART + 8, RLENGTH - 8)}')
    [[ $len == 301 ]] && ok "/scan has 301 ranges" || bad "/scan has '${len:-?}' ranges (expect 301)" "rmitbot_laser.xacro samples"
    timeout 25 ros2 topic echo /map --once --no-arr 2>/dev/null | grep -q 'info:' && ok "/map is published (SLAM is building a map)" ||
      bad "No /map after 25 s" "slam_toolbox log, slam.yaml"
    tf_seen map odom &&
      ok "map -> odom transform exists (SLAM corrects drift)" || bad "No map -> odom transform" "slam_toolbox running?"
  fi

  # 7. Lesson 5 on: Nav2 drives back to the start
  if (( n >= 5 )); then
    t=0
    until timeout 8 ros2 lifecycle get /bt_navigator 2>/dev/null | grep -q '^active'; do
      (( t >= 90 )) && break; sleep 5; t=$(( t + 13 ))
    done
    if timeout 8 ros2 lifecycle get /bt_navigator 2>/dev/null | grep -q '^active'; then
      ok "Nav2 is active"
      local goal
      goal=$(timeout 120 ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
           "{pose: {header: {frame_id: map}, pose: {position: {x: 0.0, y: 0.0}, orientation: {w: 1.0}}}}" 2>&1)
      if grep -q 'SUCCEEDED' <<<"$goal"; then
        ok "Nav2 drove the robot back to the start by itself (goal SUCCEEDED)"
      else
        bad "Nav2 did not reach a goal at the start point ($(grep -m1 -oE 'status: [A-Z]+|rejected|Timed out' <<<"$goal" || echo 'no result in 120 s'))" "Nav2 log; costmap; twist_mux -> twist_stamper -> /cmd_vel chain"
      fi
    else
      bad "Nav2 (bt_navigator) not active after ~1.5 min" "navigation log; is /map there?"
    fi
  fi

  # 8. Lesson 6: camera, AprilTag
  if (( n >= 6 )); then
    local hz
    hz=$(topic_hz /camera/image); [[ -n $hz ]] && ok "/camera/image publishes ($hz Hz)" || bad "No /camera/image" "camera bridge in gazebo.launch.py"
    timeout 10 ros2 topic echo /camera/camera_info --once >/dev/null 2>&1 && ok "/camera/camera_info publishes" || bad "No /camera/camera_info" "camera bridge"
    tag_test "$dir" "$world"
  fi

  cp "$slog" "$LOG.sim$n"
  (( CF[S$n] == 0 )) && passed_save sim "$n" "$TMP/start_sim$n" ""
  stop_sim
}

for n in "${SIM[@]}"; do [[ $n == 7 ]] || sim_test "$n"; done   # lesson 7 has no Gazebo: link_test below

# ================================================================ tipping runs (--tip), headless
# The dynamic tipping checks of the lesson 2 plan, for each payload (empty 0.001, rated 1, proof 2.5 kg):
#   lift low and lift top: 0.5 m/s step and brake, forward and backward, and a strafe reversal +0.5 -> -0.5 m/s,
#   all through the controller's 0.5 m/s^2 limiters, as the robot will really drive;
#   lift top, parked: the ASM1 15 N push at the tray in 4 directions (see ASM1 Proposal, DI5), then the push
#   is raised step by step in the weakest direction until the robot starts to tip.
# Each result is compared with the hand calculation a = g d / h and F = m g d / H (CoM from the URDF).
# Gazebo runs without windows (server only), in its own ROS domain and partition.
write_tip_py() { cat >"$TMP/tip.py" <<'PYEOF'
import sys, time, math, csv, os, threading
import xml.etree.ElementTree as ET
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.entity_wrench_pb2 import EntityWrench
from gz.msgs10.entity_pb2 import Entity

G, V, PUSH, TOP = 9.81, 0.5, 15.0, 0.5
CARRIAGE = 'lift_carriage_1'
TRAY = (0.102, -0.0121, 0.01)     # push point: middle of the tray floor top, in the carriage frame
TILT_LIMIT = 2.0                  # deg: a wheel has clearly left the floor

def xyz(e):
    return [float(v) for v in (e.get('xyz') if e is not None and e.get('xyz') else '0 0 0').split()]

class Model:   # centre of mass and tipping edges from the URDF (all joints have rpy 0 in this robot)
    def __init__(self, urdf):
        r = ET.parse(urdf).getroot()
        self.parent, self.origin, self.links = {}, {}, []
        for j in r.findall('joint'):
            c = j.find('child').get('link'); self.parent[c] = j.find('parent').get('link')
            self.origin[c] = xyz(j.find('origin'))
            if j.get('name') == 'lift_carriage_joint': self.lift_child = c
        for l in r.findall('link'):
            i = l.find('inertial')
            if i is not None:
                self.links.append((l.get('name'), float(i.find('mass').get('value')), xyz(i.find('origin'))))
        self.mass = sum(m for _, m, _ in self.links)
        w = [self.frame(n, 0) for n in ('front_left_wheel', 'front_right_wheel', 'rear_left_wheel', 'rear_right_wheel')]
        self.front, self.back = max(p[0] for p in w), min(p[0] for p in w)
        self.left, self.right = max(p[1] for p in w), min(p[1] for p in w)
    def frame(self, link, q):
        p = [0.0, 0.0, 0.0]
        while link in self.parent:
            o = list(self.origin[link])
            if link == self.lift_child: o[2] += q
            p = [a + b for a, b in zip(p, o)]; link = self.parent[link]
        return p
    def com(self, q):
        s = [0.0, 0.0, 0.0]
        for n, m, off in self.links:
            f = self.frame(n, q); s = [a + m * (b + c) for a, b, c in zip(s, f, off)]
        return [a / self.mass for a in s]
    def limits(self, q):   # d to each edge, a_max = g d / h, push height H and F_tip = m g d / H
        c = self.com(q); h = c[2]; H = self.frame(CARRIAGE, q)[2] + TRAY[2]
        d = {'+x': self.front - c[0], '-x': c[0] - self.back, '+y': self.left - c[1], '-y': c[1] - self.right}
        return c, H, {k: G * v / h for k, v in d.items()}, {k: self.mass * G * v / H for k, v in d.items()}

def euler(o):
    r = math.atan2(2 * (o.w * o.x + o.y * o.z), 1 - 2 * (o.x * o.x + o.y * o.y))
    p = math.asin(max(-1.0, min(1.0, 2 * (o.w * o.y - o.z * o.x))))
    y = math.atan2(2 * (o.w * o.z + o.x * o.y), 1 - 2 * (o.y * o.y + o.z * o.z))
    return r, p, y

class Tip(Node):
    def __init__(self, world):
        super().__init__('tip_test', parameter_overrides=[Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.cmd_pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.lift_pub = self.create_publisher(Float64, '/lift_goal', 10)
        self.create_subscription(JointState, '/joint_states', self.on_js, 20)
        self.create_subscription(Odometry, '/odom', self.on_odom, 20)
        self.lift = None; self.vx = self.vy = 0.0; self.pose = None; self.lock = threading.Lock()
        self.gz = GzNode()
        self.gz.subscribe(Pose_V, '/world/%s/pose/info' % world, self.on_pose)
        self.wpub = self.gz.advertise('/world/%s/wrench/persistent' % world, EntityWrench)
        self.cpub = self.gz.advertise('/world/%s/wrench/clear' % world, Entity)
        self.rows = []; self.phase = ''; self.cmd = (0.0, 0.0); self.force = (0.0, 0.0)
    def on_js(self, m):
        if 'lift_carriage_joint' in m.name: self.lift = m.position[m.name.index('lift_carriage_joint')]
    def on_odom(self, m): self.vx, self.vy = m.twist.twist.linear.x, m.twist.twist.linear.y
    def on_pose(self, msg):
        for p in msg.pose:
            if p.name == 'rmitbot':
                r, pt, y = euler(p.orientation)
                with self.lock: self.pose = (p.position.x, p.position.y, p.position.z, r, pt, y)
                return
    def now(self): return self.get_clock().now().nanoseconds * 1e-9
    def get_pose(self):
        with self.lock: return self.pose
    def send_cmd(self):
        m = TwistStamped(); m.header.stamp = self.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.linear.y = self.cmd; self.cmd_pub.publish(m)
    def entity(self):
        e = Entity(); e.name = 'rmitbot::' + CARRIAGE; e.type = Entity.LINK; return e
    def clear(self):
        self.cpub.publish(self.entity()); self.force = (0.0, 0.0)
    def add(self, fx, fy):
        # Adds a push (robot frame, N) at the tray; pushes add up until clear(). Never clear and add at the same
        # moment: if both reach Gazebo in one step it can apply the clear last and drop the push (20 Dec 2026).
        # The plugin applies the force at the carriage origin, so the torque r x F moves it to the tray.
        self.force = (self.force[0] + fx, self.force[1] + fy)
        yaw = self.get_pose()[5]; c, s = math.cos(yaw), math.sin(yaw)
        F = (c * fx - s * fy, s * fx + c * fy, 0.0)
        r = (c * TRAY[0] - s * TRAY[1], s * TRAY[0] + c * TRAY[1], TRAY[2])
        T = (r[1] * F[2] - r[2] * F[1], r[2] * F[0] - r[0] * F[2], r[0] * F[1] - r[1] * F[0])
        w = EntityWrench(); w.entity.CopyFrom(self.entity())
        w.wrench.force.x, w.wrench.force.y, w.wrench.force.z = F
        w.wrench.torque.x, w.wrench.torque.y, w.wrench.torque.z = T
        self.wpub.publish(w)
    def record(self):
        p = self.get_pose()
        if p is None or self.lift is None: return
        self.rows.append([self.now(), self.phase, self.lift, self.cmd[0], self.cmd[1], self.force[0], self.force[1],
                          self.vx, self.vy, p[0], p[1], p[2], math.degrees(p[3]), math.degrees(p[4])])
    def run(self, seconds, every=0.02):
        t0, w0, last = self.now(), time.time(), -1.0
        while self.now() - t0 < seconds and time.time() - w0 < seconds * 6 + 20:
            if self.now() - last >= every: self.send_cmd(); self.record(); last = self.now()
            rclpy.spin_once(self, timeout_sec=0.005)

def main():
    out, urdf, payload, world = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
    model = Model(urdf); rclpy.init(); n = Tip(world)
    t = time.time()
    while (n.lift is None or n.get_pose() is None or n.now() <= 0) and time.time() - t < 30:
        rclpy.spin_once(n, timeout_sec=0.05)
    if n.lift is None or n.get_pose() is None:
        print('ERROR=no /joint_states, /clock or Gazebo pose'); return
    print('mass=%.3f' % model.mass)
    res = []
    def window(t0, t1):
        return [r for r in n.rows if t0 <= r[0] <= t1]
    def tilt(rows, base):
        return max((math.hypot(r[12] - base[0], r[13] - base[1]) for r in rows), default=float('nan'))
    def baseline(rows):
        k = max(len(rows), 1)
        return (sum(r[12] for r in rows) / k, sum(r[13] for r in rows) / k, sum(r[11] for r in rows) / k)
    for q in (0.0, TOP):
        n.phase = 'lift'; n.cmd = (0.0, 0.0); t0 = n.now()
        while abs(n.lift - q) > 0.003 and n.now() - t0 < 45:
            n.lift_pub.publish(Float64(data=q)); n.run(0.5)
        c, H, amax, ftip = model.limits(q)
        print('com_%s=%.3f %.3f %.3f' % ('low' if q == 0 else 'top', *c))
        n.phase = 'settle'; t0 = n.now(); n.run(1.5); base = baseline(window(t0 + 0.5, n.now()))
        for name, steps, edge in (('brake_fwd', [((V, 0), 3.0), ((0, 0), 3.0)], ('+x', '-x')),
                                  ('brake_back', [((-V, 0), 3.0), ((0, 0), 3.0)], ('-x', '+x')),
                                  ('strafe_rev', [((0, V), 2.5), ((0, -V), 3.0), ((0, 0), 3.0)], ('+y', '-y'))):
            n.phase = name; t0 = n.now()
            for cmd, dur in steps: n.cmd = cmd; n.run(dur)
            rows = window(t0, n.now())
            zr = max((r[11] - base[2] for r in rows), default=float('nan')) * 1000
            res.append((q, name, tilt(rows, base), zr, min(amax[e] for e in edge)))
            print('R|%s|%.2f|%.3f|%.1f|%.2f' % (name, q, res[-1][2], zr, res[-1][4]))
    # parked at the top: 15 N push at the tray, 4 directions
    q = TOP; c, H, amax, ftip = model.limits(q); n.cmd = (0.0, 0.0)
    print('push_height=%.3f' % H)
    fallen = False
    for d, (fx, fy) in (('+x', (PUSH, 0)), ('-x', (-PUSH, 0)), ('+y', (0, PUSH)), ('-y', (0, -PUSH))):
        n.phase = 'settle'; t0 = n.now(); n.run(1.0); base = baseline(window(t0 + 0.3, n.now()))
        p0 = n.get_pose(); n.phase = 'push' + d; t0 = n.now(); n.add(fx, fy)
        while n.now() - t0 < 3.0:                 # let go at once if it starts to tip, like a person would
            t2 = n.now(); n.run(0.1)
            if tilt(window(t2, n.now()), base) > TILT_LIMIT: break
        n.clear(); n.phase = 'release'; t1 = n.now(); n.run(2.0)
        p1 = n.get_pose(); after = window(n.now() - 0.5, n.now())
        slide = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 1000
        print('P|%s|%.3f|%.3f|%.1f|%.1f' % (d, tilt(window(t0, t1), base), tilt(after, base), slide, ftip[d]))
        if tilt(after, base) > 10.0: fallen = True; break
    if fallen:
        print('T|%s|fell|%.1f' % (d, ftip[d]))
    # push raised step by step in the weakest direction until the robot starts to tip
    if fallen: d = None
    if d is not None: d = min(ftip, key=ftip.get); ux, uy = {'+x': (1, 0), '-x': (-1, 0), '+y': (0, 1), '-y': (0, -1)}[d]
    if d is not None:
        n.phase = 'settle'; t0 = n.now(); n.run(1.0); base = baseline(window(t0 + 0.3, n.now()))
        f, found, fmax = 5.0, float('nan'), 3.0 * ftip[d]
        n.phase = 'ramp'; n.add(ux * f, uy * f)
        while f <= fmax:
            t0 = n.now(); n.run(0.5)
            if tilt(window(t0, n.now()), base) > TILT_LIMIT: found = f; break
            n.add(ux * 1.0, uy * 1.0); f += 1.0       # +1 N every 0.5 s
        n.clear(); n.phase = 'release'; n.run(3.0)
        print('T|%s|%.1f|%.1f' % (d, found, ftip[d]))
    n.lift_pub.publish(Float64(data=0.0))
    with open(os.path.join(out, 'timeseries.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); tz = n.rows[0][0]
        w.writerow(['t_s', 'phase', 'lift_m', 'cmd_vx', 'cmd_vy', 'push_fx_N', 'push_fy_N', 'odom_vx', 'odom_vy',
                    'x_m', 'y_m', 'z_m', 'roll_deg', 'pitch_deg'])
        for r in n.rows: w.writerow([round(r[0] - tz, 4), r[1]] + [round(v, 5) for v in r[2:]])
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        tz = n.rows[0][0]; T = [r[0] - tz for r in n.rows]
        fig, ax = plt.subplots(3, 1, figsize=(11, 7.5), sharex=True)
        ax[0].plot(T, [r[12] for r in n.rows], label='roll'); ax[0].plot(T, [r[13] for r in n.rows], label='pitch')
        ax[0].set_ylabel('tilt (deg)'); ax[0].legend(loc='upper right'); ax[0].grid(alpha=.3)
        ax[0].set_title('Tipping runs, payload %.3g kg (Gazebo true pose)' % payload)
        ax[1].plot(T, [r[3] for r in n.rows], label='cmd vx'); ax[1].plot(T, [r[4] for r in n.rows], label='cmd vy')
        ax[1].plot(T, [r[2] for r in n.rows], label='lift (m)'); ax[1].set_ylabel('m/s, m'); ax[1].legend(loc='upper right'); ax[1].grid(alpha=.3)
        ax[2].plot(T, [math.hypot(r[5], r[6]) for r in n.rows], label='push at tray'); ax[2].set_ylabel('N')
        ax[2].set_xlabel('sim time (s)'); ax[2].legend(loc='upper right'); ax[2].grid(alpha=.3)
        fig.tight_layout(); fig.savefig(os.path.join(out, 'tipping.png'), dpi=110)
    except Exception as e:
        print('NOPLOT=%s' % e)

main()
PYEOF
}

tip_one() {   # tip_one PAYLOAD_KG WORLD_SDF OUTDIR
  local p=$1 world=$2 out=$3 dir="$REPO/lesson2_ws" tlog="$TMP/tip_$1.log" urdf="$TMP/tip_$1.urdf"
  local res t=0 ctl
  mkdir -p "$out"
  [[ -n ${ROS_DOMAIN_ID+x} ]] && OLD_DOMAIN=$ROS_DOMAIN_ID
  export ROS_DOMAIN_ID=$(( 80 + RANDOM % 20 )) GZ_PARTITION="rostip_$$_${p//./_}"
  ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1
    export GZ_SIM_RESOURCE_PATH="$dir/install/rmitbot_description/share"
    exec setsid bash -c 'gz sim -s -r -v 2 "$0" &
      ros2 run ros_gz_bridge parameter_bridge "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock" &
      ros2 launch rmitbot_controller controller.launch.py payload_mass:="$1" &
      sleep 6; ros2 run ros_gz_sim create -topic robot_description -name rmitbot; wait' "$world" "$p" ) >"$tlog" 2>&1 &
  SIM_PID=$!
  while (( t < 90 )); do
    ctl=$(timeout 8 ros2 control list_controllers 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g')
    [[ $(grep -cE '\bactive\b' <<<"$ctl") -ge 3 ]] && break
    sleep 3; t=$(( t + 10 ))
  done
  if [[ $(grep -cE '\bactive\b' <<<"$ctl") -lt 3 ]]; then
    bad "Payload $p kg: controllers not active after 90 s" "see $LOGS/tipping_$p.log"; cp "$tlog" "$LOGS/tipping_$p.log"; stop_sim; return
  fi
  sleep 3
  ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1
    xacro src/rmitbot_description/urdf/rmitbot.urdf.xacro payload_mass:="$p" >"$urdf" )
  res=$(timeout 600 python3 "$TMP/tip.py" "$out" "$urdf" "$p" "$(basename "$world" .sdf)" 2>"$TMP/tip.err")
  cp "$tlog" "$out/launch.log"
  stop_sim
  if grep -q '^ERROR=' <<<"$res" || ! grep -q '^T|' <<<"$res"; then
    bad "Payload $p kg: tipping run failed: $(sed -n 's/^ERROR=//p' <<<"$res")$(tail -n1 "$TMP/tip.err" | cut -c1-120)" "see $out/launch.log"
    return
  fi
  local m clo ctop H
  m=$(sed -n 's/^mass=//p' <<<"$res"); clo=$(sed -n 's/^com_low=//p' <<<"$res" | awk '{print $3}')
  ctop=$(sed -n 's/^com_top=//p' <<<"$res" | awk '{print $3}'); H=$(sed -n 's/^push_height=//p' <<<"$res")
  info "Payload $p kg: robot $m kg, centre of mass ${clo} m high (lift low) / ${ctop} m (lift top)"
  local q line worst
  for q in 0.00 0.50; do
    line=$(awk -F'|' -v q="$q" '$1=="R" && $3==q {printf "%s%s %.2f deg (tips above %.1f m/s^2)", (n++?", ":""), $2, $4, $6}' <<<"$res" | sed 's/brake_fwd/brake fwd/; s/brake_back/brake back/; s/strafe_rev/strafe reversal/')
    worst=$(awk -F'|' -v q="$q" '$1=="R" && $3==q && $4>m {m=$4} END {print m+0}' <<<"$res")
    if awk -v w="$worst" 'BEGIN {exit !(w < 2.0)}'; then ok "$p kg, lift $q m, 0.5 m/s with the 0.5 m/s^2 limiter: max tilt: $line"
    else bad "$p kg, lift $q m: tilts $worst deg while driving (a wheel lifts): $line" "lower acceleration limits, or less payload / lower tray"; fi
  done
  line=$(awk -F'|' '$1=="P" {printf "%s%s %.2f deg (tips at %.0f N)", (n++?", ":""), $2, $3, $6}' <<<"$res")
  worst=$(awk -F'|' '$1=="P" && $3>m {m=$3} END {print m+0}' <<<"$res")
  local back; back=$(awk -F'|' '$1=="P" && $4>m {m=$4} END {print m+0}' <<<"$res")
  if awk -v w="$worst" -v b="$back" 'BEGIN {exit !(w < 2.0 && b < 0.5)}'; then
    ok "$p kg, lift top, parked: 15 N push at the tray (${H} m) in 4 directions, upright after each: $line"
  else bad "$p kg, lift top: the 15 N push tilts it $worst deg (still $back deg after release): $line" "see ASM1 DI5: lower the tray or add ballast"; fi
  local d f th
  IFS='|' read -r _ d f th <<<"$(grep '^T|' <<<"$res")"
  if [[ $f == fell ]]; then
    bad "$p kg: falls over when pushed $d with 15 N at the tray (hand calculation: tips at $th N; ASM1 DI5 needs 15 N in every direction)" "see ASM1 DI5: ballast low on the base, wheels further apart, or a lower tray"
  elif [[ $f == nan ]]; then
    todo "$p kg: no tipping found up to $(awk -v t="$th" 'BEGIN {printf "%.0f", 3*t}') N pushing $d (hand calculation $th N): the wheels may slide first" "look at tipping.png"
  elif awk -v f="$f" 'BEGIN {exit !(f >= 15)}'; then
    ok "$p kg: starts to tip at $f N pushing $d at the tray (hand calculation m g d / H = $th N; ASM1 needs at least 15 N)"
  else bad "$p kg: tips at only $f N pushing $d (ASM1 needs 15 N; hand calculation $th N)" "see ASM1 DI5: ballast or a lower tray"; fi
}

tip_test() {   # tip_test: all payloads, headless
  local dir="$REPO/lesson2_ws" out="$LOGS/tipping/$(date +%Y-%m-%d_%H%M)" world p sdf=""
  section "TIP" "Lesson 2 tipping runs in Gazebo (headless)"
  (( HAVE_ROS )) || { skip "ROS not found"; return; }
  [[ ${BUILD_OK[lesson2_ws]:-0} == 1 ]] || { skip "lesson2_ws does not build, see Builds"; return; }
  python3 -c 'import gz.transport13, gz.msgs10' 2>/dev/null || { skip "Gazebo Python bindings (gz.transport13) not found"; return; }
  grep -q 'payload_mass' "$dir/src/rmitbot_controller/launch/controller.launch.py" ||
    { bad "payload_mass is not a launch argument of controller.launch.py, so the payload cannot be set per run" "see claude_workspace/instructions/lesson2_steps_for_huy.md, step A"; return; }
  for world in "${CONDA_PREFIX:-/nonexistent}/share/gz/gz-sim8/worlds/empty.sdf" /opt/ros/jazzy/opt/gz_sim_vendor/share/gz/gz-sim8/worlds/empty.sdf /usr/share/gz/gz-sim8/worlds/empty.sdf; do
    [[ -f $world ]] && { sdf=$world; break; }
  done
  [[ -n $sdf ]] || { skip "empty.sdf not found"; return; }
  # The lessons' empty world, plus Gazebo's ApplyLinkWrench system (pushes a link from outside).
  sed 's|</world>|<plugin filename="gz-sim-apply-link-wrench-system" name="gz::sim::systems::ApplyLinkWrench"/></world>|' "$sdf" >"$TMP/empty.sdf"
  write_tip_py; mkdir -p "$out"
  info "Each payload: ~3 min with no windows (drive, brake and strafe at lift low and top, then push the parked tray)"
  for p in ${TIP_PAYLOADS:-0.001 1.0 2.5}; do tip_one "$p" "$TMP/empty.sdf" "$out/payload_${p}kg"; done
  ok "Saved: $out (per payload: timeseries.csv, tipping.png, launch.log)"
}

# ================================================================ path tests (--path), headless
# The four WP1 paths of the MATLAB model (ED3 "WP1 MATLAB v3 (Final)", wp1Paths.m, see ASM1 Proposal D1.1):
#   1 m square at constant heading (0.5 m/s), 1 m circle at constant heading (0.3 m/s), 1 m circle facing the centre
#   (0.3 m/s, strafes right while turning left), ward route (3 m at 0.5 m/s, then 0.6 m sideways at 0.2 m/s).
# Every leg is a rest-to-rest trapezoid at 0.5 m/s^2, as in MATLAB. The planned body velocity is sent open loop on
# /cmd_vel (no position feedback: that is Nav2, lesson 5), then the plan, /odom (what RViz shows) and the Gazebo true
# pose are compared in the robot's start frame. MATLAB's ideal model ends within 0.2 mm; here the controller limiters,
# the 50 Hz command stream and the wheel contact add real-world-like error.
write_path_py() { cat >"$TMP/path.py" <<'PYEOF'
import sys, time, math, csv, os, threading
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V

A, V_CORR, V_BED, V_CIRC, R = 0.5, 0.5, 0.2, 0.3, 0.5     # wp1Params.m: aMax, vCorr, vBed, vCirc; circle radius
W_SPIN, A_SPIN, TURNS = 1.0, 1.0, 10                      # spin in place: 1 rad/s, 1 rad/s^2 (controller angular limiter), 10 turns

def trap(L, v, a):
    """Rest-to-rest move of length L (wp1Paths.m trapMove). Returns (T, speed(t))."""
    v = min(v, math.sqrt(L * a)); ta = v / a; T = 2 * ta + (L - v * ta) / v
    def sd(t):
        if t < 0 or t > T: return 0.0
        if t < ta: return a * t
        if t < T - ta: return v
        return a * (T - t)
    def s(t):
        t = min(max(t, 0.0), T)
        if t < ta: return a * t * t / 2
        if t < T - ta: return v * ta / 2 + v * (t - ta)
        tr = T - t; return L - a * tr * tr / 2
    return T, sd, s

def legs(pts, speeds):
    """Straight legs at constant heading: body velocity = world velocity."""
    segs, t0 = [], 0.0
    for (p, q), v in zip(zip(pts, pts[1:]), speeds):
        dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy); T, sd, _ = trap(L, v, A)
        segs.append((t0, T, sd, dx / L, dy / L)); t0 += T
    def body(t):
        for s0, T, sd, ex, ey in segs:
            if s0 <= t < s0 + T: u = sd(t - s0); return (u * ex, u * ey, 0.0)
        return (0.0, 0.0, 0.0)
    return t0, body

def circle(facing):
    T, sd, s = trap(2 * math.pi * R, V_CIRC, A)
    def body(t):
        u = sd(t); phi = s(t) / R
        if facing: return (0.0, -u, u / R)                      # front at the centre: strafe right, turn left
        return (u * math.cos(phi), u * math.sin(phi), 0.0)      # heading fixed: forward and sideways together
    return T, body

def spin():
    T, sd, _ = trap(TURNS * 2 * math.pi, W_SPIN, A_SPIN)
    return T, lambda t: (0.0, 0.0, sd(t))

PATHS = [('square', '1 m square, constant heading, 0.5 m/s') + legs([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)], [V_CORR] * 4),
         ('circle', '1 m circle, constant heading, 0.3 m/s') + circle(False),
         ('circle_facing', '1 m circle, facing the centre, 0.3 m/s') + circle(True),
         ('ward', 'Ward route: 3 m at 0.5 m/s, then 0.6 m sideways at 0.2 m/s') + legs([(0, 0), (3, 0), (3, 0.6)], [V_CORR, V_BED]),
         ('spin', '10 turns in place at 1 rad/s (yaw drift, lesson 3 future work)') + spin()]

def plan_pose(body, T, dt=0.001):
    """Integrate the planned body velocity from (0, 0, 0): the plan in the robot's start frame."""
    x = y = th = 0.0; out = [(0.0, 0.0, 0.0, 0.0)]; t = 0.0
    while t < T + 1.0:
        vx, vy, wz = body(t)
        x += (vx * math.cos(th) - vy * math.sin(th)) * dt; y += (vx * math.sin(th) + vy * math.cos(th)) * dt; th += wz * dt
        t += dt; out.append((t, x, y, th))
    return out

def rel(p, p0):   # pose p in the frame of p0
    dx, dy = p[0] - p0[0], p[1] - p0[1]; c, s = math.cos(p0[2]), math.sin(p0[2])
    return (c * dx + s * dy, -s * dx + c * dy, math.atan2(math.sin(p[2] - p0[2]), math.cos(p[2] - p0[2])))

def yaw(o): return math.atan2(2 * (o.w * o.z + o.x * o.y), 1 - 2 * (o.y * o.y + o.z * o.z))

class P(Node):
    def __init__(self, world, ekf):
        super().__init__('path_test', parameter_overrides=[Parameter('use_sim_time', Parameter.Type.BOOL, True)])
        self.pub = self.create_publisher(TwistStamped, '/cmd_vel', 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 20)
        self.odom = None; self.ekf = None; self.gz = None; self.lock = threading.Lock()
        if ekf: self.create_subscription(Odometry, '/odom_ekf', self.on_ekf, 20)   # lesson 3: EKF output (wheels + IMU)
        self.g = GzNode(); self.g.subscribe(Pose_V, '/world/%s/pose/info' % world, self.on_pose)
    def on_odom(self, m):
        p = m.pose.pose; self.odom = (p.position.x, p.position.y, yaw(p.orientation))
    def on_ekf(self, m):
        p = m.pose.pose; self.ekf = (p.position.x, p.position.y, yaw(p.orientation))
    def on_pose(self, msg):
        for p in msg.pose:
            if p.name == 'rmitbot':
                with self.lock: self.gz = (p.position.x, p.position.y, yaw(p.orientation))
                return
    def gzp(self):
        with self.lock: return self.gz
    def now(self): return self.get_clock().now().nanoseconds * 1e-9
    def send(self, v):
        m = TwistStamped(); m.header.stamp = self.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = v; self.pub.publish(m)

def run(n, body, T, rows):
    """Stream the plan at 50 Hz (sim time), then 3 s of zero so the robot comes to rest."""
    t0, w0, last = n.now(), time.time(), -1.0
    while time.time() - w0 < (T + 3.0) * 6 + 30:
        t = n.now() - t0
        if t > T + 3.0: break
        if t - last >= 0.02:
            v = body(t) if t <= T else (0.0, 0.0, 0.0); n.send(v); last = t
            rows.append((t, v, n.odom, n.gzp(), n.ekf))
        rclpy.spin_once(n, timeout_sec=0.002)

def nearest(path, x, y):   # distance from (x, y) to the planned path (dense samples)
    return min(math.hypot(px - x, py - y) for _, px, py, _ in path[::5])

def main():
    out, world = sys.argv[1], sys.argv[2]; use_ekf = len(sys.argv) > 3 and sys.argv[3] == 'ekf'
    rclpy.init(); n = P(world, use_ekf); t = time.time()
    while (n.odom is None or n.gzp() is None or (use_ekf and n.ekf is None) or n.now() <= 0) and time.time() - t < 30: rclpy.spin_once(n, timeout_sec=0.05)
    if n.odom is None or n.gzp() is None: print('ERROR=no /odom or Gazebo pose'); return
    if use_ekf and n.ekf is None: print('ERROR=no /odom_ekf (EKF not running?)'); return
    figs = []
    for key, name, T, body in PATHS:
        plan = plan_pose(body, T)
        t1 = n.now()
        while n.now() - t1 < 1.0: n.send((0.0, 0.0, 0.0)); rclpy.spin_once(n, timeout_sec=0.02)   # settle
        o0, g0, k0, rows = n.odom, n.gzp(), n.ekf, []
        run(n, body, T, rows)
        rows = [r for r in rows if r[2] is not None and r[3] is not None and (not use_ekf or r[4] is not None)]
        if not rows: print('ERROR=no samples on %s' % key); continue
        O = [rel(r[2], o0) for r in rows]; Gz = [rel(r[3], g0) for r in rows]
        K = [rel(r[4], k0) for r in rows] if use_ekf else None
        pe = plan[-1]
        def err(a, b): return math.hypot(a[0] - b[0], a[1] - b[1]), abs(math.degrees(math.atan2(math.sin(a[2] - b[2]), math.cos(a[2] - b[2]))))
        e_go, h_go = err(Gz[-1], (pe[1], pe[2], pe[3]))       # Gazebo end vs plan end
        e_oo, h_oo = err(O[-1], (pe[1], pe[2], pe[3]))        # odom end vs plan end
        e_og, h_og = err(O[-1], Gz[-1])                       # odom vs Gazebo (RViz vs reality)
        xt = max(nearest(plan, g[0], g[1]) for g in Gz[::5])  # largest distance of the true path from the plan
        e_kg, h_kg = err(K[-1], Gz[-1]) if use_ekf else (float('nan'), float('nan'))   # EKF vs Gazebo
        print('R|%s|%s|%.1f|%.4f|%.2f|%.4f|%.2f|%.4f|%.2f|%.4f|%.4f|%.2f' % (key, name, T, e_go, h_go, e_oo, h_oo, e_og, h_og, xt, e_kg, h_kg))
        with open(os.path.join(out, key + '.csv'), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['t_s', 'cmd_vx', 'cmd_vy', 'cmd_wz', 'odom_x', 'odom_y', 'odom_yaw', 'gz_x', 'gz_y', 'gz_yaw'] + (['ekf_x', 'ekf_y', 'ekf_yaw'] if use_ekf else []))
            for i, (r, o, g) in enumerate(zip(rows, O, Gz)):
                w.writerow([round(r[0], 3)] + [round(v, 4) for v in r[1]] + [round(v, 5) for v in o + g + (K[i] if use_ekf else ())])
        figs.append((key, name, plan, O, Gz, K, [r[0] for r in rows]))
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 3, figsize=(16, 10))
        def wrapd(a, b): return math.degrees(math.atan2(math.sin(a - b), math.cos(a - b)))
        for a, (key, name, plan, O, Gz, K, ts) in zip(ax.flat, figs):
            if key == 'spin':   # the xy plot of a spin is a dot: plot the yaw error against time instead
                a.plot(ts, [wrapd(o[2], g[2]) for o, g in zip(O, Gz)], label='/odom yaw - Gazebo yaw')
                if K: a.plot(ts, [wrapd(k[2], g[2]) for k, g in zip(K, Gz)], label='/odom_ekf yaw - Gazebo yaw')
                a.set_xlabel('t (s)'); a.set_ylabel('yaw error (deg)'); a.legend(fontsize=8)
            else:
                a.plot([p[1] for p in plan], [p[2] for p in plan], 'k--', lw=1, label='plan (MATLAB WP1)')
                a.plot([o[0] for o in O], [o[1] for o in O], label='/odom (wheels)')
                if K: a.plot([k[0] for k in K], [k[1] for k in K], label='/odom_ekf (wheels + IMU)')
                a.plot([g[0] for g in Gz], [g[1] for g in Gz], label='Gazebo true pose')
                a.set_aspect('equal'); a.set_xlabel('x (m)'); a.set_ylabel('y (m)')
            a.set_title(name, fontsize=10); a.grid(alpha=.3)
        ax.flat[0].legend(fontsize=8)
        for a in ax.flat[len(figs):]: a.axis('off')
        fig.suptitle('WP1 paths in Gazebo, open loop (start frame: x forward, y left)'); fig.tight_layout()
        fig.savefig(os.path.join(out, 'paths.png'), dpi=110)
    except Exception as e:
        print('NOPLOT=%s' % e)

main()
PYEOF
}

path_test() {   # path_test N: the four WP1 paths + a 10-turn spin, headless; lesson 3 also records the EKF
  local n=$1 dir="$REPO/lesson${1}_ws" out="$LOGS/paths/$(date +%Y-%m-%d_%H%M)_lesson$1" plog="$TMP/path.log" world res t=0 ctl sdf="" ekf=""
  local bridge='"/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"' loc=""
  if (( n == 3 )); then
    ekf=ekf; bridge+=' "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU"'
    loc='ros2 launch rmitbot_localization localization.launch.py &'
  fi
  section "PATH$n" "Lesson $n path test in Gazebo: how accurate is it? (MATLAB WP1 paths$([[ -n $ekf ]] && echo ', wheels vs EKF'))"
  (( HAVE_ROS )) || { skip "ROS not found"; return; }
  [[ ${BUILD_OK[lesson${n}_ws]:-0} == 1 ]] || { skip "lesson${n}_ws does not build, see Builds"; return; }
  python3 -c 'import gz.transport13, gz.msgs10' 2>/dev/null || { skip "Gazebo Python bindings (gz.transport13) not found"; return; }
  for world in "${CONDA_PREFIX:-/nonexistent}/share/gz/gz-sim8/worlds/empty.sdf" /opt/ros/jazzy/opt/gz_sim_vendor/share/gz/gz-sim8/worlds/empty.sdf /usr/share/gz/gz-sim8/worlds/empty.sdf; do
    [[ -f $world ]] && { sdf=$world; break; }
  done
  [[ -n $sdf ]] || { skip "empty.sdf not found"; return; }
  mkdir -p "$out"; write_path_py
  info "About 3 min, no windows. Distances are at the end of each path; Gazebo = where the robot really is"
  touch "$TMP/start_path$n"
  export ROS_DOMAIN_ID=$(( 80 + RANDOM % 20 )) GZ_PARTITION="rospath_$$"
  ( set +u; cd "$dir" && source install/setup.bash >/dev/null 2>&1
    export GZ_SIM_RESOURCE_PATH="$dir/install/rmitbot_description/share"
    exec setsid bash -c 'gz sim -s -r -v 2 "$0" &
      ros2 run ros_gz_bridge parameter_bridge '"$bridge"' &
      ros2 launch rmitbot_controller controller.launch.py &
      '"$loc"'
      sleep 6; ros2 run ros_gz_sim create -topic robot_description -name rmitbot; wait' "$sdf" ) >"$plog" 2>&1 &
  SIM_PID=$!
  while (( t < 90 )); do
    ctl=$(timeout 8 ros2 control list_controllers 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g')
    [[ $(grep -cE '\bactive\b' <<<"$ctl") -ge 3 ]] && break
    sleep 3; t=$(( t + 10 ))
  done
  if [[ $(grep -cE '\bactive\b' <<<"$ctl") -lt 3 ]]; then
    bad "Controllers not active after 90 s" "see $LOGS/paths.log"; cp "$plog" "$LOGS/paths.log"; stop_sim; return
  fi
  sleep 3
  res=$(timeout 900 python3 "$TMP/path.py" "$out" empty $ekf 2>"$TMP/path.err")
  cp "$plog" "$out/launch.log"; stop_sim
  grep -q '^R|' <<<"$res" || { bad "Path run failed: $(sed -n 's/^ERROR=//p' <<<"$res")$(tail -n1 "$TMP/path.err" | cut -c1-120)" "see $out/launch.log"; return; }
  local key name T ego hgo eoo hoo eog hog xt ekg hkg drift="" good
  mm() { awk -v e="$1" 'BEGIN {printf "%.0f mm", e*1000}'; }
  while IFS='|' read -r _ key name T ego hgo eoo hoo eog hog xt ekg hkg; do
    if [[ $key == spin ]]; then   # a spin has no path: it measures how far wheel odometry drifts in yaw
      local per; per=$(awk -v h="$hog" 'BEGIN {printf "%.2f", h / 10}')
      drift="10 turns: wheels $hog deg off$([[ -n $ekf ]] && echo ", EKF $hkg deg off")."
      good=1
      awk -v p="$per" 'BEGIN {exit !(p < 1)}' ||
        { good=0; todo "$name: wheel odometry yaw $hog deg off Gazebo ($per deg per turn)" "check k (sum_of_robot_center_projection_on_X_Y_axis) and wheel friction (G9); see $out/paths.png"; }
      # The EKF follows the gyro, so a gyro bias set in rmitbot_imu.xacro (step E) must show up as bias x time.
      local bias exp; bias=$(sed -n '/<angular_velocity>/,/<\/angular_velocity>/p' "$dir/src/rmitbot_description/urdf/rmitbot_imu.xacro" 2>/dev/null | grep -oE '<bias_mean>[^<]+' | tail -1 | cut -d'>' -f2)
      exp=$(awk -v b="${bias:-0}" -v t="$T" 'BEGIN {e = b*t*57.2958; if (e < 0) e = -e; printf "%.2f", e}')
      [[ -z $ekf ]] || awk -v h="$hkg" -v e="$exp" 'BEGIN {d = h-e; if (d < 0) d = -d; exit !(d < 1)}' ||
        { good=0; bad "$name: EKF yaw $hkg deg off Gazebo, expected about $exp from the gyro bias (wheels alone $hog deg)" "ekf.yaml imu0_config (yaw, vyaw); /imu frame imu_link in TF?"; }
      (( good )) && ok "$name: wheels $hog deg off Gazebo ($per per turn, they slip)$([[ -n $ekf ]] && echo ", EKF $hkg deg ($([[ $exp == 0.00 ]] && echo "best case: no gyro bias set yet, a real IMU drifts" || echo "the gyro bias of $bias rad/s predicts $exp"))")"
      continue
    fi
    good=1
    # RViz must show where the robot really is: odometry vs Gazebo after the whole path.
    awk -v e="$eog" -v h="$hog" 'BEGIN {exit !(e < 0.05 && h < 3)}' ||
      { good=0; bad "$name: odometry and Gazebo disagree by $(mm "$eog"), $hog deg" "wheel friction (G9), wheels_radius, k; see $out/paths.png"; }
    # Lesson 3: the EKF output (it owns odom -> base_footprint) against the truth.
    [[ -z $ekf ]] || awk -v e="$ekg" -v h="$hkg" 'BEGIN {exit !(e < 0.05 && h < 3)}' ||
      { good=0; bad "$name: EKF and Gazebo disagree by $(mm "$ekg"), $hkg deg (wheels alone $(mm "$eog"), $hog deg)" "ekf.yaml imu0/odom0 configs and covariances; see $out/paths.png"; }
    # The true path against the plan: open loop, so some error is expected (MATLAB ideal model: 0.2 mm).
    awk -v e="$ego" -v x="$xt" 'BEGIN {exit !(e < 0.05 && x < 0.05)}' ||
      { good=0; todo "$name: Gazebo ends $(mm "$ego") / $hgo deg from the WP1 plan, at most $(mm "$xt") from the path (open loop, MATLAB ideal 0.2 mm)" "look at $out/paths.png; closing the loop is Nav2 (lesson 5)"; }
    (( good )) && ok "$name: Gazebo vs plan $(mm "$ego"), wheels vs Gazebo $(mm "$eog") / $hog deg$([[ -n $ekf ]] && echo ", EKF vs Gazebo $(mm "$ekg") / $hkg deg")"
  done < <(grep '^R|' <<<"$res")
  info "For the report: ${out#"$REPO"/}/paths.png (and one CSV per path for PlotJuggler)"
  (( CF[PATH$n] == 0 )) && passed_save path "$n" "$TMP/start_path$n" "$drift Figure: ${out#"$REPO"/}/paths.png"
}

(( TIP_MODE )) && tip_test
if (( PATH_MODE )); then
  for n in "${PATHS[@]}"; do
    case $n in 2|3) path_test "$n" ;; *) echo "--path runs lessons 2 and 3 only (not $n)" ;; esac
  done
fi

# ================================================================ lesson 7 without the robot
link_test() {   # each line of the experiment's summary becomes one check
  local fw line name
  section LINK7 "Lesson 7: robot link with a pretend ESP32"
  fw=$(find_firmware) || { skip "Harry's 'DC Motor Control' folder not found (set FIRMWARE_DIR=...)"; return; }
  touch "$TMP/start_sim7"
  while IFS= read -r line; do
    case $line in
      "== "*) name=${line#== } ;;
      "  ok   controllers running"*) ;;
      "  ok   "*) ok "$name: ${line#  ok   }" ;;
      *) bad "$name: ${line#  BAD  }" "claude_workspace/instructions/lesson7_steps_for_huy.md; logs in logs/virtual_esp32/$name/" ;;
    esac
  done < <(WS="$REPO/lesson7_ws" bash "$REPO/claude_workspace/experiments/virtual_esp32/run.sh" "$fw" "$LOGS/virtual_esp32" 2>&1)
  (( CP[LINK7] + CF[LINK7] )) || bad "the test gave no result" "run claude_workspace/experiments/virtual_esp32/run.sh and read its output"
  (( CF[LINK7] == 0 )) && passed_save sim 7 "$TMP/start_sim7" "Wheel order, /odom, bad serial data, pulled cable, ROS crash, key release."
}
[[ " ${SIM[*]} " == *" 7 "* ]] && link_test

# ================================================================ summary
end_quiet
tf=0; tp=0; tt=0; ts=0
for k in "${ORDER[@]}"; do tf=$(( tf + CF[$k] )); tp=$(( tp + CP[$k] )); tt=$(( tt + CT[$k] )); ts=$(( ts + CS[$k] )); done
if (( VERBOSE || ${#ORDER[@]} > 5 )); then
  printf '\n%sSummary%s\n' "$B" "$N"
  printf '  %-46s %5s %5s %6s %5s %5s %8s\n' "" "pass" "fail" "to do" "opt." "skip" "yourself"
  for k in "${ORDER[@]}"; do
    printf '  %-46.46s %5d %s%5d%s %6d %5d %5d %8d\n' "${TITLE[$k]}" "${CP[$k]}" \
      "$( (( CF[$k] )) && echo "$R")" "${CF[$k]}" "$N" "${CT[$k]}" "${CO[$k]}" "${CS[$k]}" "${CH[$k]}"
  done
fi
if (( ${#PROBLEMS[@]} )); then
  printf '\n%s%d problem(s), fix these first:%s\n' "$R" "${#PROBLEMS[@]}" "$N"
  i=1; for p in "${PROBLEMS[@]}"; do printf '  %d. %s\n' "$i" "$p"; i=$(( i + 1 )); done
else
  printf '\n%s✔ No problems%s: %d passed, %d to do, %d skipped\n' "$G" "$N" "$tp" "$tt" "$ts"
fi
if (( ${#TODOS[@]} + ${#HANDS[@]} )); then
  printf '\n%sLeft for you:%s\n' "$Y" "$N"
  for p in "${TODOS[@]}"; do printf '  ○ %s\n' "$p"; done
  for p in "${HANDS[@]}"; do printf '  • %s\n' "$p"; done
fi
(( LIVE || ENV_ONLY )) || printf '\nEverything for one lesson, Gazebo tests included: bash %s --lesson 3\n' "$0"
printf 'Full output: %s\n' "$LOG"
(( tf == 0 ))
