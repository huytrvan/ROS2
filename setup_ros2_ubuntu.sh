#!/usr/bin/env bash
# setup_ros2_ubuntu.sh
# ROS 2 Jazzy, Gazebo Harmonic and every package used in lessons 1 to 11, then clones and builds
# this repo (github.com/huytrvan/ROS2: lesson1_ws .. lesson10_ws, rmit_ros2_ws, ed3_lab_ws).
# Runs on Ubuntu 24.04 (the Raspberry Pi 5 on the robot) and on anything built on it, such as
# Linux Mint 22 (the development PC). Uses apt, so it needs sudo.
#
#     bash setup_ros2_ubuntu.sh               # the Pi is detected by itself; anything else = PC
#     ROLE=pc bash setup_ros2_ubuntu.sh       # force: simulation, RViz, PlotJuggler, VS Code
#     ROLE=rpi bash setup_ros2_ubuntu.sh      # force: robot only, no Gazebo, no GUI tools
#
# Safe to run again: installed packages are skipped, an existing repo is only fast-forwarded.
# Options (write them before "bash"):
#     ROLE=pc|rpi        what this machine is                       (default: rpi on a Pi, else pc)
#     REPO_DIR=...       where the repo goes                        (default: $HOME/Downloads/ROS2)
#     BUILD="a b"        workspaces to build, "all" or "none"       (default: all for pc, hardware ones for rpi)
#     SKIP_VSCODE=1      do not install VS Code and PlatformIO      (always skipped on the Pi)
# Undo: sudo apt remove 'ros-jazzy-*', then delete the "ros2 lessons" block at the end of ~/.bashrc.

set -Eeuo pipefail

if [[ -z ${ROLE:-} ]]; then
  # A Raspberry Pi names itself in the device tree; a PC or VM has no such file.
  if grep -qi "raspberry pi" /proc/device-tree/model 2>/dev/null; then ROLE=rpi; else ROLE=pc; fi
fi
REPO_URL="${REPO_URL:-https://github.com/huytrvan/ROS2.git}"
REPO_DIR="${REPO_DIR:-$HOME/Downloads/ROS2}"
LOG="${LOG:-$HOME/ros2_setup.log}"
ROS_DISTRO_NAME=jazzy

BUILT=()
FAILED=()
MISSING=()

say()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[warn] %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m[stop] %s\033[0m\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- checks
[[ $EUID -ne 0 ]] || die "Run as your normal user (the script calls sudo itself)."
[[ $ROLE == pc || $ROLE == rpi ]] || die "ROLE must be pc or rpi."
. /etc/os-release
# Mint reports VERSION_CODENAME=xia, wilma, ... but UBUNTU_CODENAME=noble. ROS packages follow the Ubuntu base.
CODENAME="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
[[ $CODENAME == noble ]] ||
  die "ROS 2 Jazzy needs Ubuntu 24.04 (noble) or a distro built on it (Mint 22.x); this is ${PRETTY_NAME:-unknown}."
case "$(dpkg --print-architecture)" in
  amd64|arm64) ;;
  *) die "ROS 2 Jazzy binaries exist for amd64 and arm64 only." ;;
esac
free_gb=$(df -BG --output=avail "$HOME" | tail -n 1 | tr -dc '0-9')
(( free_gb >= 15 )) || warn "Only ${free_gb} GB free. Aim for at least 15 GB (Gazebo + Nav2 are large)."

exec > >(tee -a "$LOG") 2>&1
trap 'die "Failed at line $LINENO: $BASH_COMMAND (full log: $LOG). Fix it and run the script again."' ERR

sudo -v    # ask for the password once, up front

# ---------------------------------------------------------------- 1. ROS 2 apt source
say "1/5  ROS 2 apt repository and locale"
sudo apt-get update
sudo apt-get install -y curl ca-certificates locales
sudo locale-gen en_US en_US.UTF-8 >/dev/null
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
if [[ ${ID:-} == ubuntu ]]; then
  # Ubuntu needs "universe" switched on; Mint already has it in its own source list.
  sudo apt-get install -y software-properties-common
  sudo add-apt-repository -y universe
fi
if ! ls /etc/apt/sources.list.d/ros2* >/dev/null 2>&1; then
  # Official method (docs.ros.org, Jazzy): the ros2-apt-source package installs the key and the source.
  ver=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest |
        grep -F '"tag_name"' | awk -F'"' '{print $4}')
  [[ -n $ver ]] || die "Could not read the ros-apt-source version from GitHub (no internet?)."
  curl -fL -o /tmp/ros2-apt-source.deb \
    "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ver}/ros2-apt-source_${ver}.${CODENAME}_all.deb"
  sudo dpkg -i /tmp/ros2-apt-source.deb
  rm -f /tmp/ros2-apt-source.deb
fi
sudo apt-get update
sudo apt-get upgrade -y    # the ROS docs ask for an up-to-date system before installing

# ---------------------------------------------------------------- 2. packages
say "2/5  Installing ROS 2 Jazzy and the lesson packages ($ROLE, several GB, be patient)"
R="ros-$ROS_DISTRO_NAME"
COMMON=(
  ros-dev-tools git python3-pip python3-venv python3-serial
  # lesson 1: robot description
  $R-xacro $R-robot-state-publisher liburdfdom-tools          # liburdfdom-tools = check_urdf
  # lesson 2: ros2_control, mecanum controller, keyboard and Xbox teleop
  $R-ros2-control $R-ros2-controllers $R-teleop-twist-keyboard
  $R-joy $R-teleop-twist-joy $R-twist-stamper
  # lesson 3: EKF and TF tools
  $R-robot-localization $R-tf2-tools
  # lesson 4: SLAM, map saving
  $R-slam-toolbox $R-nav2-map-server
  # lesson 5: Nav2 (includes the MPPI controller), twist_mux
  $R-navigation2 $R-nav2-bringup $R-twist-mux
  # lesson 6 and 11: AprilTag, camera, image pipeline, calibration
  $R-apriltag-ros $R-image-proc $R-image-transport-plugins $R-cv-bridge
  $R-usb-cam $R-camera-calibration v4l-utils imagemagick
  # lessons 7 to 10: ESP32 serial link, RPLIDAR, clock sync between PC and Pi
  libserial-dev $R-rplidar-ros chrony
)
PC_ONLY=(
  $R-desktop                                    # RViz, rqt, rqt_graph, demo nodes
  $R-ros-gz $R-gz-ros2-control                  # Gazebo Harmonic + ros2_control plugin (lessons 1 to 6)
  $R-joint-state-publisher-gui
  $R-plotjuggler-ros                            # speed and drift plots (lessons 2 and 3 "future works")
  xterm evince                                  # keyboard teleop window; view_frames PDF
)
RPI_ONLY=(
  $R-ros-base $R-demo-nodes-cpp
)
WANT=("${COMMON[@]}")
if [[ $ROLE == pc ]]; then WANT+=("${PC_ONLY[@]}"); else WANT+=("${RPI_ONLY[@]}"); fi

# Install what exists; list what apt does not know instead of stopping (names change between releases).
AVAILABLE=()
for p in "${WANT[@]}"; do
  if apt-cache show "$p" >/dev/null 2>&1; then AVAILABLE+=("$p"); else MISSING+=("$p"); fi
done
sudo apt-get install -y "${AVAILABLE[@]}"
(( ${#MISSING[@]} == 0 )) || warn "Not found in apt, skipped: ${MISSING[*]}"

# rosdep finds anything a package.xml needs that the list above missed.
[[ -f /etc/ros/rosdep/sources.list.d/20-default.list ]] || sudo rosdep init
rosdep update

# Serial ports (ESP32, lidar) belong to the dialout group.
if ! id -nG "$USER" | grep -qw dialout; then
  sudo usermod -aG dialout "$USER"
  warn "Added you to 'dialout' (serial ports). Log out and back in before using the ESP32 or the lidar."
fi
sudo systemctl enable --now chrony >/dev/null 2>&1 || true

# ---------------------------------------------------------------- 3. repo
say "3/5  Getting the repo in $REPO_DIR"
if [[ -d $REPO_DIR/.git ]]; then
  if [[ -z $(git -C "$REPO_DIR" status --porcelain --untracked-files=no) ]]; then
    git -C "$REPO_DIR" pull --ff-only || warn "Could not fast-forward; your local commits differ from GitHub. Left as is."
  else
    warn "The repo has uncommitted changes; not pulling. Commit or stash, then run git pull yourself."
  fi
elif [[ -e $REPO_DIR ]]; then
  die "$REPO_DIR exists but is not a git repo. Move it away or set REPO_DIR=... ."
else
  mkdir -p "$(dirname "$REPO_DIR")"
  git clone "$REPO_URL" "$REPO_DIR"
fi
find "$REPO_DIR" -name '*.py' -path '*/scripts/*' -exec chmod +x {} +   # ros2 run needs them executable

# ---------------------------------------------------------------- 4. build
say "4/5  Building the workspaces"
trap - ERR
set +u                      # ROS setup scripts are not written for "set -u"
source "/opt/ros/$ROS_DISTRO_NAME/setup.bash"
set -u

mapfile -t ALL_WS < <(cd "$REPO_DIR" && ls -d *_ws 2>/dev/null)
if [[ -z ${BUILD:-} ]]; then
  if [[ $ROLE == pc ]]; then BUILD=all
  else BUILD="lesson7_ws lesson8_ws lesson9_ws lesson10_ws rmit_ros2_ws ed3_lab_ws"; fi   # Gazebo lessons need ros_gz
fi
if   [[ $BUILD == all  ]]; then TO_BUILD=("${ALL_WS[@]}")
elif [[ $BUILD == none ]]; then TO_BUILD=()
else read -r -a TO_BUILD <<<"$BUILD"; fi

for ws in "${TO_BUILD[@]}"; do
  dir="$REPO_DIR/$ws"
  printf '\n--- %s\n' "$ws"
  [[ -d $dir/src ]] || { FAILED+=("$ws (no src)"); continue; }
  rosdep install --from-paths "$dir/src" --ignore-src -r -y --rosdistro "$ROS_DISTRO_NAME" ||
    warn "rosdep could not install everything for $ws"
  # Same build as run_colcon.bash (which also cleans and kills gz sim): symlink-install, so xacro,
  # yaml and launch edits apply on relaunch without a rebuild.
  if (cd "$dir" && colcon build --symlink-install); then
    BUILT+=("$ws")
  else
    FAILED+=("$ws (build)")
  fi
done

# ---------------------------------------------------------------- 5. extras
say "5/5  VS Code, PlatformIO and your terminal setup"
if [[ $ROLE == pc && ${SKIP_VSCODE:-0} != 1 ]]; then
  if ! command -v code >/dev/null 2>&1; then
    # Microsoft's .deb (it adds its own apt source for updates). Not snap: Mint blocks snap by default.
    arch=$(dpkg --print-architecture); [[ $arch == amd64 ]] && arch=x64
    if curl -fL -o /tmp/vscode.deb "https://code.visualstudio.com/sha/download?build=stable&os=linux-deb-${arch}"; then
      sudo apt-get install -y /tmp/vscode.deb || warn "Could not install VS Code."
      rm -f /tmp/vscode.deb
    else
      warn "Could not download VS Code."
    fi
  fi
  if command -v code >/dev/null 2>&1; then
    code --install-extension platformio.platformio-ide ||
      warn "Install the 'PlatformIO IDE' extension from inside VS Code (needed to flash the ESP32)."
  fi
fi

BEGIN="# >>> ros2 lessons >>>"
END="# <<< ros2 lessons <<<"
touch "$HOME/.bashrc"
sed -i "/^$BEGIN\$/,/^$END\$/d" "$HOME/.bashrc"    # replace an older block
cat >>"$HOME/.bashrc" <<EOF
$BEGIN
source /opt/ros/$ROS_DISTRO_NAME/setup.bash
# PC and Pi on shared Wi-Fi: uncomment, and use the same number on both.
# export ROS_DOMAIN_ID=7
# Usage: lesson 5   or   lesson rmit   or   lesson lab   (one NEW terminal per lesson)
lesson() {
  local ws="lesson\${1}_ws"
  [ "\$1" = rmit ] && ws=rmit_ros2_ws
  [ "\$1" = lab ] && ws=ed3_lab_ws
  cd "$REPO_DIR/\$ws" && source install/setup.bash
}
$END
EOF

# ---------------------------------------------------------------- self test
say "Testing: one ROS node talking to another"
demo="/opt/ros/$ROS_DISTRO_NAME/lib/demo_nodes_cpp"
if [[ -x $demo/talker ]]; then
  timeout 20 "$demo/talker" >/dev/null 2>&1 &
  heard=$(timeout 15 "$demo/listener" 2>&1 || true)
  if grep -q "I heard" <<<"$heard"; then echo "OK: the listener heard the talker."
  else warn "The talker/listener test failed (firewall or ROS_DOMAIN_ID?)."; fi
else
  warn "demo_nodes_cpp not installed, test skipped."
fi

# ---------------------------------------------------------------- summary
say "Finished ($ROLE)"
echo "Built:  ${BUILT[*]:-none}"
if (( ${#FAILED[@]} )); then
  warn "Failed: ${FAILED[*]}"
  echo "Search $LOG for the first 'error' under that workspace's name."
fi
(( ${#MISSING[@]} == 0 )) || warn "Skipped (not in apt): ${MISSING[*]}"
cat <<EOF

Next (open a NEW terminal so ~/.bashrc is read):
  Simulation (PC):  lesson 2
                    ros2 launch rmitbot_bringup rmitbot.launch.py
  Rebuild a lesson: cd $REPO_DIR/lesson2_ws && source ../run_colcon.bash
  Real robot:       udev names for the ESP32 and lidar (lesson 9) need the real devices:
                    lsusb, then /etc/udev/rules.d/99-serial-aliases.rules
EOF
(( ${#FAILED[@]} == 0 ))
