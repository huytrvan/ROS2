#!/usr/bin/env bash
# Sets up the robot's Raspberry Pi 5, and nothing else. For the PC and the VM use setup_ros2_ubuntu.sh.
#     bash setup_pi.sh          what the first drive needs: ESP32 link, wheel controller, EKF, limiter
#     bash setup_pi.sh full     also lidar, SLAM, camera, tag detector, Nav2, Xbox pad
# Run it again after every "git pull": it installs only what is missing and builds the new code.
# On purpose NOT here: RViz and Gazebo programs, the lessons, tests, VS Code, PlatformIO. They stay on the PC.
# It changes no desktop, udev or launch setting. At the end it says what is left for you.
set -Eeo pipefail       # no -u: ROS's own setup.bash reads unset variables

ROS=${ROS:-/opt/ros/jazzy}; REPO=${REPO:-$HOME/ROS2}; WS=$REPO/rmit_ros2_ws; MODEL=${MODEL:-/proc/device-tree/model}
say()  { printf '\n==> %s\n' "$*"; }
stop() { printf '\n[STOP] %s\n' "$*" >&2; exit 1; }
trap 'echo "[STOP] line $LINENO failed: $BASH_COMMAND" >&2' ERR

say "1. Is this the robot's Pi?"
grep -qa "Raspberry Pi" "$MODEL" 2>/dev/null || stop "This is not a Raspberry Pi. On a PC or VM: bash setup_ros2_ubuntu.sh"
[[ $EUID != 0 ]] || stop "Run it without sudo. It asks for the password when it needs it."
[[ -f $ROS/setup.bash ]] || stop "ROS 2 Jazzy is not in $ROS. Install ros-jazzy-ros-base first (not desktop)."
[[ -d $WS/src ]] || stop "No robot workspace in $WS. Clone the repo first."
case ${1:-drive} in drive|full) MODE=${1:-drive} ;; *) stop "Unknown word '$1'. Use nothing, or: full" ;; esac
echo "yes, setting up: $MODE"

say "2. Programs"
# Single controllers instead of the ros2-controllers bundle: the robot uses 3 of its 28.
WANT=(git chrony build-essential pkg-config libserial-dev python3-serial python3-colcon-common-extensions libraspberrypi-bin
      ros-jazzy-controller-manager ros-jazzy-ros2controlcli ros-jazzy-mecanum-drive-controller
      ros-jazzy-joint-state-broadcaster ros-jazzy-imu-sensor-broadcaster ros-jazzy-xacro
      ros-jazzy-robot-state-publisher ros-jazzy-robot-localization ros-jazzy-twist-mux ros-jazzy-twist-stamper
      ros-jazzy-teleop-twist-keyboard
      xterm xauth)      # the keyboard window: ssh -X, then rpi.launch.py keyboard:=true
# navigation2, not nav2-bringup: nav2-bringup installs Gazebo parts.
[[ $MODE != full ]] || WANT+=(tmux v4l-utils ros-jazzy-rplidar-ros ros-jazzy-slam-toolbox ros-jazzy-usb-cam ros-jazzy-image-proc
      ros-jazzy-apriltag-ros ros-jazzy-navigation2 ros-jazzy-laser-filters python3-numpy ros-jazzy-joy ros-jazzy-teleop-twist-joy)
have() { [[ $(dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null) == installed ]]; }
# Was an earlier install cut off (Wi-Fi, power)? Finish it first.
if [[ -n $(dpkg --audit 2>/dev/null) ]]; then
  sudo apt-get -o DPkg::Lock::Timeout=300 check > /dev/null 2>&1 || true       # only waits: perhaps Ubuntu updates itself at this moment
  sudo DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a dpkg --force-confdef --force-confold --configure -a
fi
MISSING=(); for p in "${WANT[@]}"; do have "$p" || MISSING+=("$p"); done
if ((${#MISSING[@]})); then
  echo "missing: ${MISSING[*]}"
  sudo apt-get -o DPkg::Lock::Timeout=300 update       # waits while Ubuntu updates itself
  # New ROS packages need the matching version of the old ones, so bring those up to date in the same go.
  # Only when a ROS package is missing: a finished Pi is never changed, also not just before the demo.
  OLD=(); [[ ${MISSING[*]} != *ros-jazzy-* ]] || mapfile -t OLD < <(dpkg-query -W -f='${db:Status-Status} ${Package}\n' 'ros-jazzy-*' 2>/dev/null | awk '$1=="installed"{print $2}')
  # No questions: a settings file that was changed on this Pi stays as it is.
  sudo DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a apt-get -o DPkg::Lock::Timeout=300 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold \
    install -y --no-install-recommends "${MISSING[@]}" "${OLD[@]}"
else echo "all there, nothing installed or upgraded"; fi

say "3. Serial port and clock"
TODO=()
id -nG "$USER" | grep -qw dialout || sudo usermod -aG dialout "$USER"
id -nG "$USER" | grep -qw video || sudo usermod -aG video "$USER"       # vcgencmd reads the voltage of the Pi only with this right, the webcam needs it too
if id -nG | grep -qw dialout; then echo "serial port: allowed"      # without a name: the rights of this login
else TODO+=("Log out and in again, else the serial port says 'permission denied'."); fi
id -nG | grep -qw video || TODO+=("Restart the Pi, else it cannot read its own voltage and the webcam is refused.")
sudo systemctl enable --now chrony > /dev/null 2>&1 || TODO+=("chrony did not start: sudo systemctl status chrony")

# Tailscale: the Pi keeps one name (pi) in every Wi-Fi. Signing in needs a person: once, with the link it prints.
command -v tailscale > /dev/null || curl -fsSL https://tailscale.com/install.sh | sh || TODO+=("Tailscale did not install (no internet?). Run this script again later. The robot works without it.")
if tailscale status > /dev/null 2>&1; then echo "Tailscale: signed in, $(tailscale ip -4)"
elif command -v tailscale > /dev/null; then TODO+=("Sign in to Tailscale: sudo tailscale up     (open the link it prints)"); fi

say "4. Build (Release = the compiler makes the C++ code fast)"
git -C "$REPO" config core.fileMode false       # else 'git pull' trips over executable bits
source "$ROS/setup.bash"; cd "$WS"
# A build made with --symlink-install points into src/ and cannot be mixed with a normal one, so start clean.
# These three folders hold only what colcon made. The code is in src/.
if [[ -n $(find install -type l -lname '*/src/*' -print -quit 2>/dev/null) ]]; then echo "old development build found: building from zero"; rm -rf "$WS/build" "$WS/install" "$WS/log"; fi
colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release
LINE="source $WS/install/setup.bash"
grep -qxF "$LINE" ~/.bashrc 2>/dev/null || printf '\n%s\n' "$LINE" >> ~/.bashrc
[[ ${AMENT_PREFIX_PATH:-} == *"$WS/install"* ]] || TODO+=("Open a new terminal, or run: source ~/.bashrc")

printf '#!/bin/bash\nexec python3 "%s/claude_workspace/experiments/robot_tests/day.py" "$@"\n' "$REPO" > ~/t && chmod +x ~/t       # all robot tests: ~/t

# Short name. In the demo we type the long command: ros2 launch rmitbot_bringup rpi.launch.py
grep -q '^alias robot=' ~/.bashrc || printf '%s\n' "alias robot='chronyc waitsync 60 0.1 0 1 && ros2 launch rmitbot_bringup rpi.launch.py'" >> ~/.bashrc

say "5. Check"
source "$WS/install/setup.bash"; BAD=0
ok() { if "${@:2}" > /dev/null 2>&1; then echo "  ok   $1"; else echo "  BAD  $1"; BAD=1; fi; }
ok "ESP32 link built"            test -f "$WS/install/rmitbot_firmware/lib/librmitbot_firmware.so"
ok "limiter can start"           test -x "$WS/install/rmitbot_controller/lib/rmitbot_controller/accel_limit.py"
ok "robot model can be read"     xacro "$WS/install/rmitbot_description/share/rmitbot_description/urdf/rmitbot.urdf.xacro"
ok "Pi launch file can be read"  ros2 launch rmitbot_bringup rpi.launch.py --show-args
ok "Pi launch file starts the limiter (part E0)"  awk '/^ *twistmux, *(#.*)?$/{t=1} END{exit !t}' "$WS/install/rmitbot_bringup/share/rmitbot_bringup/launch/rpi.launch.py"

[[ -e /dev/esp32 ]] || TODO+=("No /dev/esp32: plug the ESP32 in, or make its name (part E4).")
[[ $(timedatectl show -p NTPSynchronized --value 2>/dev/null) == yes ]] || TODO+=("The clock is not synchronized yet: wait a minute, then run timedatectl.")
[[ $(systemctl get-default 2>/dev/null) != graphical.target ]] || TODO+=("The desktop still starts with the Pi and uses memory (part E6).")
say "Left for you"; ((${#TODO[@]})) && printf '  - %s\n' "${TODO[@]}" || echo "  nothing"
((BAD == 0)) || stop "Something above says BAD."
say "Ready. Start the robot: ros2 launch rmitbot_bringup rpi.launch.py     (after ssh -X also with the keyboard window: keyboard:=true)"
