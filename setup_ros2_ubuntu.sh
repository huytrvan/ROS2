#!/usr/bin/env bash
# setup_ros2_ubuntu.sh
# ROS 2 Jazzy, Gazebo Harmonic and the packages used in lessons 1 to 11, then clones and builds
# this repo (github.com/huytrvan/ROS2: lesson1_ws .. lesson10_ws, rmit_ros2_ws).
#
# Two ways to install, picked by whether you may use sudo:
#   apt     Ubuntu 24.04 with sudo: the Raspberry Pi 5 on the robot, your own Ubuntu PC or VM.
#           ROS from the official apt repository into /opt/ros/jazzy.
#   nosudo  A PC without sudo, e.g. the school Linux Mint PC. ROS from RoboStack (ROS packaged
#           for conda), installed with micromamba inside your home folder. Nothing system-wide.
#           apriltag_ros (lesson 6) has no RoboStack build that fits, so it is built from source
#           in $ROS2_HOME/apriltag_ws and sourced from ~/.bashrc.
#
#     bash setup_ros2_ubuntu.sh               # picks apt or nosudo, and pc or rpi, by itself
#
# Safe to run again. Nothing already installed is downloaded or installed again: apt and conda
# packages, the ROS apt source, micromamba, VS Code and PlatformIO are each checked first, and an
# existing repo is only fast-forwarded. Updates: apt upgrades what is installed on every run;
# the nosudo environment is upgraded only with UPGRADE=1.
# Options (write them before "bash"):
#     MODE=apt|nosudo    how to install                 (default: apt if you are in the sudo group)
#     ROLE=pc|rpi        what this machine is           (default: rpi on a Raspberry Pi, else pc)
#     REPO_DIR=...       where the repo goes            (default: $HOME/Downloads/ROS2)
#     BUILD="a b"        workspaces to build, "all" or "none"
#                        (default: all on a pc, the hardware ones on the Pi)
#     ROS2_HOME=...      nosudo only: where ROS goes    (default: $HOME/ros2_env)
#     SKIP_VSCODE=1      do not set up VS Code and PlatformIO (always skipped on the Pi)
#     UPGRADE=1          nosudo only: also update the packages already in the environment
#     SKIP_SELF_UPDATE=1 run this copy even if GitHub has a newer one (normally it pulls and restarts,
#                        or stops if your uncommitted edits block the pull)
# At the end it asks whether to set up "ssh pi" for the robot (setup_ssh.sh, apt only). No = nothing changes.
# Undo: apt:    sudo apt remove 'ros-jazzy-*'
#       nosudo: delete $ROS2_HOME
#       both:   delete the "ros2 lessons" block at the end of ~/.bashrc
# At the end it runs test_ros2_packages.sh --env (installation + builds). Run that script on its own
# any time; it also checks each lesson's checklist (see its header).

set -Eeuo pipefail

REPO_URL="${REPO_URL:-https://github.com/huytrvan/ROS2.git}"
REPO_DIR="${REPO_DIR:-$HOME/Downloads/ROS2}"
# Logs go in the repo's logs/ folder (git-ignored). On the very first run the repo is not cloned yet,
# so they go in your home folder instead.
if [[ -d $REPO_DIR/.git ]]; then LOG_DIR="$REPO_DIR/logs"; else LOG_DIR="$HOME"; fi
mkdir -p "$LOG_DIR"
LOG="${LOG:-$LOG_DIR/ros2_setup.log}"
XLOG="$LOG_DIR/ros2_setup_extras.log"       # package-solver and apriltag build output
ROS2_HOME="${ROS2_HOME:-$HOME/ros2_env}"     # nosudo only
MM="$ROS2_HOME/bin/micromamba"
ENV_DIR="$ROS2_HOME/envs/jazzy"
EXTRA="$ROS2_HOME/extra"                     # nosudo: xterm stand-in, VS Code link
AWS="$ROS2_HOME/apriltag_ws"                 # nosudo: apriltag_ros built from source
DISTRO=jazzy

BUILT=()
FAILED=()
MISSING=()

say()  { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m[warn] %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m[stop] %s\033[0m\n' "$*" >&2; exit 1; }
fetch() {   # fetch URL FILE
  if command -v curl >/dev/null 2>&1; then curl -fL -o "$2" "$1"; else wget -O "$2" "$1"; fi
}
apt_has() { dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "ok installed"; }
apt_install_missing() {   # apt-get install only the packages that are not installed yet
  local p need=()
  for p in "$@"; do apt_has "$p" || need+=("$p"); done
  if (( ${#need[@]} )); then sudo apt-get install -y "${need[@]}"
  else echo "Already installed: $*"; fi
}

# ---------------------------------------------------------------- checks
[[ $EUID -ne 0 ]] || die "Run as your normal user, without sudo (the apt route calls sudo itself)."
command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1 || die "Need curl or wget."

if [[ -z ${ROLE:-} ]]; then
  # A Raspberry Pi names itself in the device tree; a PC or VM has no such file.
  if grep -qi "raspberry pi" /proc/device-tree/model 2>/dev/null; then ROLE=rpi; else ROLE=pc; fi
fi
[[ $ROLE == pc || $ROLE == rpi ]] || die "ROLE must be pc or rpi."

if [[ -z ${MODE:-} ]]; then
  # In the sudo (Ubuntu) or admin (older Ubuntu/Mint) group = allowed to use sudo.
  if id -nG | grep -qwE 'sudo|admin'; then MODE=apt; else MODE=nosudo; fi
fi
[[ $MODE == apt || $MODE == nosudo ]] || die "MODE must be apt or nosudo."
[[ $MODE == apt || $ROLE == pc ]] || die "On the Pi use the apt route (MODE=apt); RoboStack is set up here for PCs only."

# ---------------------------------------------------------------- self-update
# Run the newest copy of this script. The repo is pulled only in step 3, after the installs, so an
# out-of-date copy would install with old fixes (20 Dec 2026: the apriltag_ros OpenCV 5 fix was on
# GitHub, but the old local copy ran and failed). If this script sits in a git checkout that is
# behind GitHub: pull, then restart with the new copy. If the pull is not possible, stop instead of
# running old code. Offline: carry on with a warning. SKIP_SELF_UPDATE=1 turns the check off.
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
SELF_REPO="$(git -C "$(dirname "$SELF")" rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -n $SELF_REPO && ${SKIP_SELF_UPDATE:-0} != 1 && ${SETUP_SELF_UPDATED:-0} != 1 ]]; then
  upstream="$(git -C "$SELF_REPO" rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null || echo origin/main)"
  if ! timeout 30 git -C "$SELF_REPO" fetch --quiet "${upstream%%/*}" 2>/dev/null; then
    warn "Could not reach GitHub to check for a newer setup script; running this copy."
  elif behind=$(git -C "$SELF_REPO" rev-list --count "HEAD..$upstream" 2>/dev/null) && (( behind > 0 )); then
    echo "This setup script's repo is $behind commit(s) behind $upstream: updating it first."
    changed=$(git -C "$SELF_REPO" -c core.fileMode=false status --porcelain --untracked-files=no)
    if [[ -n $changed ]] || ! git -C "$SELF_REPO" -c core.fileMode=false merge --ff-only --quiet "$upstream"; then
      die "Could not update $SELF_REPO to $upstream (uncommitted edits, or local commits that differ from GitHub).
       Commit or stash your edits, then: git -C \"$SELF_REPO\" -c core.fileMode=false pull --ff-only
       To run this older copy anyway: SKIP_SELF_UPDATE=1 bash $SELF"
    fi
    echo "Updated. Restarting with the new copy of the script."
    SETUP_SELF_UPDATED=1 exec bash "$SELF" "$@"
  fi
fi

free_gb=$(df -BG --output=avail "$HOME" | tail -n 1 | tr -dc '0-9')
(( free_gb >= 15 )) || warn "Only ${free_gb} GB free in your home folder. Aim for at least 15 GB."

exec > >(tee -a "$LOG") 2>&1
trap 'die "Failed at line $LINENO: $BASH_COMMAND (full log: $LOG). Fix it and run the script again."' ERR
say "Installing with MODE=$MODE on ROLE=$ROLE (log: $LOG)"

# ================================================================ install: apt (sudo)
install_apt() {
  . /etc/os-release
  # Mint reports VERSION_CODENAME=xia, wilma, ... but UBUNTU_CODENAME=noble. ROS packages follow the Ubuntu base.
  local codename="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"
  [[ $codename == noble ]] ||
    die "The apt route needs Ubuntu 24.04 (noble) or a distro built on it; this is ${PRETTY_NAME:-unknown}. Try MODE=nosudo."
  case "$(dpkg --print-architecture)" in
    amd64|arm64) ;;
    *) die "ROS 2 Jazzy binaries exist for amd64 and arm64 only." ;;
  esac
  sudo -v    # ask for the password once, up front

  say "1/5  ROS 2 apt repository and locale"
  sudo apt-get update
  apt_install_missing curl ca-certificates locales
  if ! locale -a 2>/dev/null | grep -qi '^en_US\.utf8$'; then
    sudo locale-gen en_US en_US.UTF-8 >/dev/null
    sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
  fi
  # Ubuntu needs "universe" switched on; Mint already has it in its own source list.
  if [[ ${ID:-} == ubuntu ]] &&
     ! grep -rqsw universe /etc/apt/sources.list /etc/apt/sources.list.d/; then
    apt_install_missing software-properties-common
    sudo add-apt-repository -y universe
  fi
  if ! ls /etc/apt/sources.list.d/ros2* >/dev/null 2>&1; then
    # Official method (docs.ros.org, Jazzy): the ros2-apt-source package installs the key and the source.
    local ver
    ver=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest |
          grep -F '"tag_name"' | awk -F'"' '{print $4}')
    [[ -n $ver ]] || die "Could not read the ros-apt-source version from GitHub (no internet?)."
    curl -fL -o /tmp/ros2-apt-source.deb \
      "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ver}/ros2-apt-source_${ver}.${codename}_all.deb"
    sudo dpkg -i /tmp/ros2-apt-source.deb
    rm -f /tmp/ros2-apt-source.deb
  fi
  sudo apt-get update
  sudo apt-get upgrade -y    # updates what is installed (ROS docs: up-to-date system first); no reinstalls

  say "2/5  Installing ROS 2 Jazzy and the lesson packages ($ROLE, several GB, be patient)"
  local R="ros-$DISTRO"
  local COMMON=(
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
    # lessons 6 and 11: AprilTag, camera, image pipeline, calibration
    $R-apriltag-ros $R-image-proc $R-image-transport-plugins $R-cv-bridge
    $R-usb-cam $R-camera-calibration v4l-utils imagemagick
    # lessons 7 to 10: ESP32 serial link, RPLIDAR, clock sync between PC and Pi
    libserial-dev $R-rplidar-ros chrony
  )
  local PC_ONLY=(
    $R-desktop                                  # RViz, rqt, rqt_graph, demo nodes
    $R-ros-gz $R-gz-ros2-control                # Gazebo Harmonic + ros2_control plugin (lessons 1 to 6)
    $R-joint-state-publisher-gui
    $R-plotjuggler-ros                          # speed and drift plots (lessons 2 and 3 "future works")
    xterm evince                                # keyboard teleop window; view_frames PDF
  )
  local RPI_ONLY=( $R-ros-base $R-demo-nodes-cpp )
  local want=("${COMMON[@]}")
  if [[ $ROLE == pc ]]; then want+=("${PC_ONLY[@]}"); else want+=("${RPI_ONLY[@]}"); fi

  # Install only what is missing and exists; list what apt does not know instead of stopping
  # (names change between releases). Installed packages were already upgraded above.
  local need=() p
  for p in "${want[@]}"; do
    apt_has "$p" && continue
    if apt-cache show "$p" >/dev/null 2>&1; then need+=("$p"); else MISSING+=("$p"); fi
  done
  if (( ${#need[@]} )); then sudo apt-get install -y "${need[@]}"
  else echo "All lesson packages already installed: nothing to download."; fi

  # rosdep finds anything a package.xml needs that the list above missed (used again in the build step).
  [[ -f /etc/ros/rosdep/sources.list.d/20-default.list ]] || sudo rosdep init
  rosdep update

  # Serial ports (ESP32, lidar) belong to the dialout group.
  if ! id -nG "$USER" | grep -qw dialout; then
    sudo usermod -aG dialout "$USER"
    warn "Added you to 'dialout' (serial ports). Log out and back in before using the ESP32 or the lidar."
  fi
  sudo systemctl enable --now chrony >/dev/null 2>&1 || true
}

# ================================================================ install: nosudo (RoboStack)
install_nosudo() {
  [[ "$(uname -m)" == x86_64 ]] || die "The nosudo route is set up for 64-bit Intel/AMD PCs."
  local tool
  for tool in tar bzip2 gzip git; do
    command -v "$tool" >/dev/null 2>&1 || die "'$tool' is missing. Ask IT to install it."
  done
  # A system ROS in this terminal would clash with the one installed here.
  unset PYTHONPATH AMENT_PREFIX_PATH CMAKE_PREFIX_PATH COLCON_PREFIX_PATH ROS_DISTRO
  mkdir -p "$ROS2_HOME" "$EXTRA"
  export MAMBA_ROOT_PREFIX="$ROS2_HOME"

  say "1/5  Getting micromamba (a package manager that lives in your home folder)"
  if [[ ! -x $MM ]]; then
    fetch https://micro.mamba.pm/api/micromamba/linux-64/latest "$ROS2_HOME/micromamba.tar.bz2"
    tar -xjf "$ROS2_HOME/micromamba.tar.bz2" -C "$ROS2_HOME" bin/micromamba
    rm -f "$ROS2_HOME/micromamba.tar.bz2"
  fi

  say "2/5  Installing ROS 2 Jazzy and the lesson packages (several GB, be patient)"
  # Pinned to one release set that installs together (Python 3.12, like Ubuntu's Jazzy).
  local PINS=(python=3.12 ros2-distro-mutex=0.19)
  local PACKAGES=(
    "${PINS[@]}"
    ros-jazzy-desktop
    # simulation and control (lessons 1, 2)
    ros-jazzy-ros-gz ros-jazzy-gz-ros2-control
    ros-jazzy-ros2-control ros-jazzy-ros2-controllers
    ros-jazzy-joint-state-publisher-gui ros-jazzy-xacro ros-jazzy-teleop-twist-keyboard
    # localisation, mapping, navigation (lessons 3 to 5)
    ros-jazzy-robot-localization ros-jazzy-tf2-tools ros-jazzy-slam-toolbox
    ros-jazzy-navigation2 ros-jazzy-nav2-bringup
    ros-jazzy-twist-mux ros-jazzy-twist-stamper
    # vision (lesson 6). apriltag_ros is tried below on its own: it can clash with the rest.
    ros-jazzy-image-pipeline ros-jazzy-cv-bridge ros-jazzy-usb-cam
    # real hardware: ESP32 serial link and lidar (lessons 7 on)
    libserial pyserial ros-jazzy-rplidar-ros
    # build tools
    colcon-common-extensions compilers cmake make pkg-config git
  )
  local CH=(--override-channels -c conda-forge -c robostack-jazzy)
  # Names already in the environment (first column of "micromamba list"), so nothing is fetched twice.
  local installed=""
  if [[ -d $ENV_DIR/conda-meta ]]; then
    installed=$("$MM" list -p "$ENV_DIR" 2>/dev/null | awk 'NF>=3 {print $1}')
  fi
  local need=() spec
  for spec in "${PACKAGES[@]}"; do
    grep -qxF "${spec%%=*}" <<<"$installed" || need+=("$spec")
  done
  if [[ ! -d $ENV_DIR/conda-meta ]]; then
    "$MM" create -y -p "$ENV_DIR" "${CH[@]}" "${PACKAGES[@]}"
  elif (( ${#need[@]} )); then
    echo "Missing from the environment: ${need[*]}"
    # Name the whole list, not only the missing ones: anything named must stay installed, so the solver
    # cannot drop a core package to make room (installed ones are not downloaded again).
    "$MM" install -y -p "$ENV_DIR" "${CH[@]}" "${PACKAGES[@]}"
  else
    echo "All lesson packages already installed: nothing to download."
  fi
  if [[ ${UPGRADE:-0} == 1 ]]; then
    # The pins (python 3.12, ros2-distro-mutex) are installed, so the update stays on one Jazzy release set.
    "$MM" update -y -p "$ENV_DIR" "${CH[@]}" --all || warn "Upgrade failed; the environment is unchanged."
  fi

  installed=$("$MM" list -p "$ENV_DIR" 2>/dev/null | awk 'NF>=3 {print $1}')   # refresh after the install above

  # Extras one at a time, so one that does not resolve cannot break the main install.
  # joy + teleop_twist_joy: Xbox pad (lesson 2); urdfdom: check_urdf; plotjuggler: speed/drift plots.
  # gz-rendering8-ogre: the Ogre 1 render plugin. The course's gazebo.launch.py (lessons 1-3, 7-10) starts Gazebo with
  # "--render-engine ogre"; conda-forge packages Ogre 1 separately, so without it the Gazebo window stays empty (22 Dec 2026).
  # The whole core list is named again with each extra. Without it (20 Dec 2026 run) installing
  # apriltag_ros made the solver REMOVE 77 core packages (ros2_control, Gazebo, Nav2, desktop) to make room.
  # With it, an extra that clashes simply fails and is listed at the end.
  # The solver's output goes to its own log: a clash prints hundreds of lines of dependency tree.
  # apriltag_ros clashes for certain (20 Dec 2026): its RoboStack builds exist only for release sets
  # 0.16, 0.20 and 0.21, and this environment is pinned to 0.19. It is still tried, in case a build appears.
  # --freeze-installed: an extra may add packages but never change installed ones. Naming the core list
  # stops removals but not upgrades: on 20 Dec 2026 the apriltag_ros attempt moved libabseil from
  # 20260526 to 20260817, and ros_gz_bridge and gz_ros2_control (built against the old one) stopped
  # loading ("libabsl_hash.so.2605.0.0: cannot open shared object file"). Now such an extra is skipped.
  local p xlog="$XLOG"
  for p in ros-jazzy-joy ros-jazzy-teleop-twist-joy urdfdom ros-jazzy-plotjuggler-ros gz-rendering8-ogre \
           ros-jazzy-camera-calibration ros-jazzy-image-transport-plugins ros-jazzy-apriltag-ros; do
    grep -qxF "$p" <<<"$installed" && continue
    # Already built from source (see "apriltag_ros from source" below): no need to ask the solver again.
    [[ $p == ros-jazzy-apriltag-ros && -f $AWS/install/apriltag_ros/share/apriltag_ros/package.xml ]] && continue
    printf -- '--- extra: %s ... ' "$p"
    if "$MM" install -y --freeze-installed -p "$ENV_DIR" "${CH[@]}" "${PACKAGES[@]}" "$p" >>"$xlog" 2>&1; then
      echo "installed"
    else
      echo "skipped: clashes with the core packages (details: $xlog)"
      MISSING+=("$p")
    fi
  done
  "$MM" clean --all --yes >/dev/null 2>&1 || true    # drop the download cache (a few GB)

  # The lessons open the keyboard control with "xterm -e". Stand in for it if missing.
  if ! command -v xterm >/dev/null 2>&1; then
    cat >"$EXTRA/xterm" <<'EOF'
#!/bin/sh
# Stand-in for xterm. The lesson launch files run: xterm -e <command>
[ "$1" = -e ] && shift
# [BUG] A terminal started from another GNOME Terminal (e.g. VS Code opened from one) inherits
# GNOME_TERMINAL_SCREEN; once that window is closed, gnome-terminal fails with "Failed to get screen".
unset GNOME_TERMINAL_SCREEN GNOME_TERMINAL_SERVICE
env_file=$(mktemp)
export -p >"$env_file"      # hand the ROS environment to the new window
exec gnome-terminal --wait -- bash -c 'source "$0"; rm -f "$0"; exec "$@"' "$env_file" "$@"
EOF
    chmod +x "$EXTRA/xterm"
    command -v gnome-terminal >/dev/null 2>&1 ||
      warn "No gnome-terminal: run the keyboard teleop by hand in a second terminal."
  fi
  export PATH="$EXTRA:$PATH"
}

# ================================================================ run
if [[ $MODE == apt ]]; then install_apt; else install_nosudo; fi

# ---------------------------------------------------------------- activate ROS for the build
trap - ERR
set +eu                      # ROS and micromamba activation scripts are not written for strict mode
if [[ $MODE == apt ]]; then
  source "/opt/ros/$DISTRO/setup.bash"
else
  eval "$("$MM" shell hook -s bash)"
  micromamba activate "$ENV_DIR"
fi
set -eu
command -v ros2 >/dev/null 2>&1 || die "ROS did not activate. See $LOG."

# ---------------------------------------------------------------- nosudo: apriltag_ros from source
# RoboStack's apriltag_ros cannot go into this environment (its builds need release set 0.16/0.20/0.21,
# this one is 0.19, and its camera_ros dependency drags in a clashing libcamera). So build the same
# versions RoboStack ships for Jazzy from source, into their own workspace next to the environment:
#   AprilRobotics/apriltag v3.4.5 (C library), apriltag_msgs 2.0.2, apriltag_ros 3.4.0.
# camera_ros (Pi Camera Module 3) is left out on purpose: the team uses a USB webcam (usb_cam).
# No package solver involved, so nothing in the environment can change. Output: $XLOG
build_apriltag_source() {
  local xlog="$XLOG" r repo tag name
  mkdir -p "$AWS/src"
  for r in "AprilRobotics/apriltag v3.4.5" "christianrauch/apriltag_msgs 2.0.2" "christianrauch/apriltag_ros 3.4.0"; do
    read -r repo tag <<<"$r"; name=${repo#*/}
    [[ -f $AWS/src/$name/package.xml ]] && continue
    rm -rf "$AWS/src/$name.part"
    git -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" "https://github.com/$repo.git" "$AWS/src/$name.part" \
      >>"$xlog" 2>&1 || return 1
    mv "$AWS/src/$name.part" "$AWS/src/$name"
  done
  # conda-forge has OpenCV 5 here. OpenCV 5 split calib3d into calib / geometry / stereo, and the
  # one call apriltag_ros needs from it, cv::solvePnP, is now in "geometry". apriltag_ros 3.4.0 still
  # asks CMake for calib3d ("Could NOT find OpenCV (missing: calib3d)", 20 Dec 2026), so point it at
  # geometry. Only with OpenCV 5, and safe to run again.
  if [[ -d ${CONDA_PREFIX:-$ENV_DIR}/lib/cmake/opencv5 ]]; then
    sed -i 's/COMPONENTS core calib3d)/COMPONENTS core geometry)/; s/\<opencv_calib3d\>/opencv_geometry/' \
      "$AWS/src/apriltag_ros/CMakeLists.txt"
    sed -i 's|<opencv2/calib3d.hpp>|<opencv2/geometry.hpp>|' "$AWS/src/apriltag_ros/src/pose_estimation.cpp"
  fi
  # apriltag_ros builds with -Werror (any warning stops the build). Newer conda headers than the
  # authors used can warn (deprecations), so keep the warnings but not the stop.
  sed -i 's/add_compile_options(-Werror /add_compile_options(/' "$AWS/src/apriltag_ros/CMakeLists.txt"
  # Release build, no tests, no examples, no Python wrapper (the lessons use the ROS node only).
  ( cd "$AWS" && colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
      -DBUILD_EXAMPLES=OFF -DBUILD_PYTHON_WRAPPER=OFF -Wno-deprecated ) >>"$xlog" 2>&1
}
if [[ $MODE == nosudo ]]; then
  if [[ -f $AWS/install/setup.bash ]]; then set +u; source "$AWS/install/setup.bash"; set -u; fi
  if ! ros2 pkg prefix apriltag_ros >/dev/null 2>&1; then
    say "Building apriltag_ros from source in $AWS (AprilTag detector, lesson 6; 2 to 5 min)"
    if build_apriltag_source; then
      set +u; source "$AWS/install/setup.bash"; set -u
      echo "apriltag_ros built from source."
    else
      warn "apriltag_ros source build failed. Lesson 6 needs an apt machine until it builds. First errors:"
      grep -E "CMake Error|Could NOT|error:|undefined reference" "$XLOG" | tail -n 5 | sed 's/^/         /'
      echo "         Full log: $XLOG (send the end of it to fix the build)"
    fi
  fi
  # The extras step listed the RoboStack package as not installed; drop it if the source build covers it.
  if ros2 pkg prefix apriltag_ros >/dev/null 2>&1; then
    kept=(); for m in "${MISSING[@]}"; do [[ $m == ros-jazzy-apriltag-ros ]] || kept+=("$m"); done
    MISSING=("${kept[@]}")
  fi
fi

# ---------------------------------------------------------------- 3. repo
say "3/5  Getting the repo in $REPO_DIR"
if [[ -d $REPO_DIR/.git ]]; then
  # core.fileMode=false: the chmod +x below makes some scripts look changed on Linux (they are stored
  # without the executable bit). Only real edits should stop the pull, never that.
  changed=$(git -C "$REPO_DIR" -c core.fileMode=false status --porcelain --untracked-files=no)
  if [[ -z $changed ]]; then
    git -C "$REPO_DIR" -c core.fileMode=false pull --ff-only ||
      warn "Could not fast-forward; your local commits differ from GitHub. Left as is."
  else
    warn "Not pulling: you have edits that are not committed yet (the build uses them as they are):"
    sed 's/^/         /' <<<"$changed"
    echo "         When ready: git add <files> && git commit, then git -c core.fileMode=false pull"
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
mapfile -t ALL_WS < <(cd "$REPO_DIR" && ls -d *_ws 2>/dev/null)
if [[ -z ${BUILD:-} ]]; then
  if [[ $ROLE == pc ]]; then BUILD=all
  else BUILD="lesson7_ws lesson8_ws lesson9_ws lesson10_ws rmit_ros2_ws"; fi   # Gazebo lessons need ros_gz
fi
if   [[ $BUILD == all  ]]; then TO_BUILD=("${ALL_WS[@]}")
elif [[ $BUILD == none ]]; then TO_BUILD=()
else read -r -a TO_BUILD <<<"$BUILD"; fi

for ws in "${TO_BUILD[@]}"; do
  dir="$REPO_DIR/$ws"
  printf '\n--- %s\n' "$ws"
  [[ -d $dir/src ]] || { FAILED+=("$ws (no src)"); continue; }
  if [[ $MODE == apt ]]; then
    rosdep install --from-paths "$dir/src" --ignore-src -r -y --rosdistro "$DISTRO" ||
      warn "rosdep could not install everything for $ws"
  fi
  # A build folder made somewhere else (another PC, another path) breaks colcon: start that one clean.
  stale=0
  for cache in "$dir"/build/*/CMakeCache.txt; do
    [[ -f $cache ]] || continue
    grep -qF "CMAKE_CACHEFILE_DIR:INTERNAL=$dir/" "$cache" || stale=1
  done
  (( stale )) && rm -rf "${dir:?}/build" "${dir:?}/install" "${dir:?}/log"
  # Same build as run_colcon.bash: symlink-install, so xacro, yaml and launch edits apply on relaunch.
  # -Wno-deprecated: hides "Compatibility with CMake < 3.10" (newer CMake vs the lessons' CMakeLists), not errors.
  # -Wno-deprecated-declarations: hides "on_init(HardwareInfo) is deprecated" in rmitbot_firmware (the course
  # plugin uses the older ros2_control call, which still works). Appended to CXXFLAGS, so conda's own flags stay.
  if (cd "$dir" && CXXFLAGS="${CXXFLAGS:-} -Wno-deprecated-declarations" \
        colcon build --symlink-install --cmake-args -Wno-deprecated); then
    BUILT+=("$ws")
  else
    FAILED+=("$ws (build)")
  fi
done

# ---------------------------------------------------------------- 5. extras
say "5/5  VS Code, PlatformIO and your terminal setup"
if [[ $ROLE == pc && ${SKIP_VSCODE:-0} != 1 ]]; then
  code_bin=$(command -v code || true)
  if [[ -z $code_bin && $MODE == apt ]]; then
    # Microsoft's .deb (it adds its own apt source for updates). Not snap: Mint blocks snap by default.
    arch=$(dpkg --print-architecture); [[ $arch == amd64 ]] && arch=x64
    if fetch "https://code.visualstudio.com/sha/download?build=stable&os=linux-deb-${arch}" /tmp/vscode.deb; then
      sudo apt-get install -y /tmp/vscode.deb || warn "Could not install VS Code."
      rm -f /tmp/vscode.deb
    else
      warn "Could not download VS Code."
    fi
    code_bin=$(command -v code || true)
  elif [[ -z $code_bin && -x $ROS2_HOME/VSCode-linux-x64/bin/code ]]; then
    # Unpacked by an earlier run: only the link was missing, no download.
    ln -sf "$ROS2_HOME/VSCode-linux-x64/bin/code" "$EXTRA/code"
    code_bin="$EXTRA/code"
  elif [[ -z $code_bin ]]; then
    # No sudo: the portable tar.gz, unpacked in your home folder.
    if fetch "https://code.visualstudio.com/sha/download?build=stable&os=linux-x64" "$ROS2_HOME/vscode.tar.gz" &&
       tar -xzf "$ROS2_HOME/vscode.tar.gz" -C "$ROS2_HOME"; then
      ln -sf "$ROS2_HOME/VSCode-linux-x64/bin/code" "$EXTRA/code"
      code_bin="$EXTRA/code"
      rm -f "$ROS2_HOME/vscode.tar.gz"
    else
      warn "Could not download VS Code."
    fi
  fi
  # PlatformIO Core (the `pio` tool the VS Code extension runs) in ~/.platformio/penv, where the extension looks.
  # [BUG] Left to itself the extension builds Core with whatever python3 comes first in PATH. On the school PC that was
  # a school Python (/opt/python-envs/ml) and the ROS conda env: the venv had no pip, then the conda env's pip ran and
  # failed (F19, 22 Dec 2026). So install it here, before VS Code first opens a PlatformIO project, with PlatformIO's
  # own installer (get-platformio.py, the one the extension uses inside) run by the system Python in a clean
  # environment (no conda, no school Python). The extension then finds a working Core and installs nothing.
  pio_env="$HOME/.platformio/penv"
  if [[ -x $pio_env/bin/pio ]] && "$pio_env/bin/pio" --version >/dev/null 2>&1; then
    echo "PlatformIO Core already installed: $("$pio_env/bin/pio" --version)."
  else
    sys_py=""
    for py in /usr/bin/python3 /bin/python3; do
      [[ -x $py ]] && "$py" -c 'import venv, ensurepip' 2>/dev/null && { sys_py=$py; break; }
    done
    if [[ -z $sys_py && $MODE == apt ]]; then
      apt_install_missing python3-venv
      /usr/bin/python3 -c 'import venv, ensurepip' 2>/dev/null && sys_py=/usr/bin/python3
    fi
    if [[ -z $sys_py ]]; then
      warn "PlatformIO Core: the system Python has no venv/ensurepip (needs: sudo apt install python3-venv). Skipped."
    else
      if [[ -d $pio_env ]]; then   # half-built by the extension: keep it aside, never delete
        mv "$pio_env" "$pio_env.broken-$(date +%Y%m%d-%H%M%S)"
        warn "Moved the broken $pio_env aside (.broken-<date>); delete it once PlatformIO works."
      fi
      mkdir -p "$HOME/.platformio"
      clean_env=(env -u PYTHONPATH -u PYTHONHOME -u CONDA_PREFIX -u CONDA_DEFAULT_ENV -u VIRTUAL_ENV PATH=/usr/bin:/bin)
      pio_tmp=$(mktemp -d)
      if fetch https://raw.githubusercontent.com/platformio/platformio-core-installer/master/get-platformio.py "$pio_tmp/get-platformio.py" &&
         (cd "$pio_tmp" && "${clean_env[@]}" "$sys_py" -I get-platformio.py) >"$HOME/ros2_setup_platformio.log" 2>&1 &&
         "$pio_env/bin/pio" --version >/dev/null 2>&1; then
        echo "PlatformIO Core installed by get-platformio.py: $("$pio_env/bin/pio" --version)."
      else
        # Fallback: the same result by hand (a venv from the system Python, platformio from PyPI).
        warn "get-platformio.py failed (log: ~/ros2_setup_platformio.log); trying a plain venv + pip."
        rm -rf "$pio_env"   # only the env this step just tried to make
        if "${clean_env[@]}" "$sys_py" -m venv "$pio_env" &&
           env -u PYTHONPATH -u PYTHONHOME -u CONDA_PREFIX PATH="$pio_env/bin:/usr/bin:/bin" \
             "$pio_env/bin/python" -m pip install -q -U pip platformio &&
           "$pio_env/bin/pio" --version >/dev/null 2>&1; then
          echo "PlatformIO Core installed with pip: $("$pio_env/bin/pio" --version)."
        else
          warn "PlatformIO Core install failed (network or pip). Rerun the setup; see claude_workspace/findings F19."
        fi
      fi
      rm -rf "$pio_tmp"
    fi
  fi
  # Uploading to the ESP32 needs the serial port: dialout (section 2) plus PlatformIO's udev rule (apt route only).
  if [[ $MODE == apt && ! -f /etc/udev/rules.d/99-platformio-udev.rules ]]; then
    if fetch https://raw.githubusercontent.com/platformio/platformio-core/develop/platformio/assets/system/99-platformio-udev.rules /tmp/99-platformio-udev.rules; then
      sudo cp /tmp/99-platformio-udev.rules /etc/udev/rules.d/ && sudo udevadm control --reload-rules && sudo udevadm trigger
      rm -f /tmp/99-platformio-udev.rules
    else
      warn "Could not download PlatformIO's udev rule (only needed to flash the ESP32)."
    fi
  elif [[ $MODE == nosudo ]]; then
    warn "No sudo: VS Code can build the ESP32 firmware here, but flashing needs the serial port (dialout). Flash from the VM or the Pi."
  fi
  if [[ -n $code_bin ]]; then
    if "$code_bin" --list-extensions 2>/dev/null | grep -qix 'platformio.platformio-ide'; then
      echo "PlatformIO already installed in VS Code."
    else
      "$code_bin" --install-extension platformio.platformio-ide ||
        warn "Install the 'PlatformIO IDE' extension from inside VS Code (needed to flash the ESP32)."
    fi
  fi
fi

BEGIN="# >>> ros2 lessons >>>"
END="# <<< ros2 lessons <<<"
touch "$HOME/.bashrc"
sed -i "/^$BEGIN\$/,/^$END\$/d" "$HOME/.bashrc"    # replace an older block
if [[ $MODE == apt ]]; then
  ros_lines="source /opt/ros/$DISTRO/setup.bash"
else
  grep -q '^[^#]*/opt/ros/' "$HOME/.bashrc" &&
    warn "Delete the 'source /opt/ros/...' line in ~/.bashrc, it clashes with this install."
  ros_lines="export MAMBA_ROOT_PREFIX=\"$ROS2_HOME\"
eval \"\$(\"$MM\" shell hook -s bash)\"
micromamba activate \"$ENV_DIR\"
export PATH=\"$EXTRA:\$PATH\"
# apriltag_ros built from source (lesson 6)
[ -f \"$AWS/install/setup.bash\" ] && source \"$AWS/install/setup.bash\""
fi
cat >>"$HOME/.bashrc" <<EOF
$BEGIN
$ros_lines
# PlatformIO's pio on PATH, last, so it never shadows the ROS Python.
[ -d "\$HOME/.platformio/penv/bin" ] && export PATH="\$PATH:\$HOME/.platformio/penv/bin"
# PC and Pi on shared Wi-Fi: uncomment, and use the same number on both.
# export ROS_DOMAIN_ID=7
# Usage: lesson 5   or   lesson rmit   (one NEW terminal per lesson)
lesson() {
  local ws="lesson\${1}_ws"
  [ "\$1" = rmit ] && ws=rmit_ros2_ws
  cd "$REPO_DIR/\$ws" && source install/setup.bash
}
$END
EOF

# ---------------------------------------------------------------- summary
say "Finished installing (MODE=$MODE, ROLE=$ROLE)"
(( ${#MISSING[@]} == 0 )) || warn "Not installed: ${MISSING[*]}"

# The checks live in their own script so you can rerun them any time without reinstalling:
#   bash test_ros2_packages.sh --env      (what this runs: installation + builds)
#   bash test_ros2_packages.sh            (also every lesson's checklist, offline)
#   bash test_ros2_packages.sh --sim 2    (also starts lesson 2 in Gazebo and tests it live)
CHECK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_ros2_packages.sh"
[[ -f $CHECK ]] || CHECK="$REPO_DIR/test_ros2_packages.sh"
check_ok=1
if [[ -f $CHECK ]]; then
  ROS2_HOME="$ROS2_HOME" REPO_DIR="$REPO_DIR" bash "$CHECK" --env || check_ok=0
else
  warn "test_ros2_packages.sh not found next to this script or in $REPO_DIR: checks skipped."
  (( ${#FAILED[@]} == 0 )) || { warn "Failed builds: ${FAILED[*]}"; check_ok=0; }
fi
cat <<EOF

Next (open a NEW terminal so ~/.bashrc is read):
  Simulation (PC):  lesson 2
                    ros2 launch rmitbot_bringup rmitbot.launch.py
  Rebuild a lesson: cd $REPO_DIR/lesson2_ws && source ../run_colcon.bash
  Check a lesson:   bash $REPO_DIR/test_ros2_packages.sh 2          (offline checklist)
                    bash $REPO_DIR/test_ros2_packages.sh --sim 2    (starts Gazebo, tests it live)
  Real robot:       udev names for the ESP32 and lidar (lesson 9) need the real devices and sudo:
                    lsusb, then /etc/udev/rules.d/99-serial-aliases.rules
EOF

# ---------------------------------------------------------------- ssh to the robot (optional)
# Asked last: everything above can run without you. Needs sudo (Tailscale), so not on the school PC.
# Straight to the terminal, past tee: the login name and the sign-in link do not belong in the log.
SSH_SETUP="$(dirname "$CHECK")/setup_ssh.sh"
if [[ $ROLE == pc && $MODE == apt && -f $SSH_SETUP ]] && ! grep -qsxE 'Host +pi' "$HOME/.ssh/config" && { : < /dev/tty; } 2>/dev/null; then
  answer=
  read -rp $'\nSet up "ssh pi" too, to log in to the robot from this computer? [y/N] ' answer < /dev/tty 2> /dev/tty || true
  if [[ $answer == [yY]* ]]; then
    bash "$SSH_SETUP" < /dev/tty > /dev/tty 2>&1 || warn "The ssh setup did not finish. Run it again: bash $SSH_SETUP"
  else echo "Later: bash $SSH_SETUP"; fi
fi
(( check_ok ))
