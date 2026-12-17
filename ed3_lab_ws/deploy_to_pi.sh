#!/usr/bin/env bash
# ED3: copy this workspace's src to the Pi and build it there. Run ON THE LAPTOP:
#
#   ~/ed3_lab_ws/deploy_to_pi.sh LOGIN            e.g. alpha-pi@alpha-pi.local
#   ~/ed3_lab_ws/deploy_to_pi.sh LOGIN --setup    first time: also installs packages
#
# The laptop is the master copy: files in src on the Pi are overwritten with the
# laptop's versions (no source files are deleted). The Pi's build, install and log
# folders are cleared and rebuilt each time. Edit here, then re-run.
set -e

PI="$1"
if [ -z "$PI" ] || [[ "$PI" == -* ]]; then
  echo "Usage: $0 user@pi-hostname [--setup]"
  exit 1
fi
SETUP="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"

# One SSH connection for every step, so the password is asked only once
SSH_OPTS=(-o ControlMaster=auto -o ControlPath="$HOME/.ssh/ed3-%r@%h:%p" -o ControlPersist=120)
mkdir -p "$HOME/.ssh"

echo "== Connecting to $PI"
ssh "${SSH_OPTS[@]}" "$PI" "mkdir -p ~/ed3_lab_ws"

echo "== Copying src and pi_setup.sh"
rsync -az --info=stats1 -e "ssh ${SSH_OPTS[*]}" \
  --exclude '__pycache__' --exclude '*.pyc' \
  "$HERE/src" "$HERE/pi_setup.sh" "$PI:ed3_lab_ws/"

if [ "$SETUP" == "--setup" ]; then
  echo "== Running pi_setup.sh on the Pi"
  ssh -t "${SSH_OPTS[@]}" "$PI" "bash ~/ed3_lab_ws/pi_setup.sh"
fi

echo "== Building on the Pi (a few minutes the first time)"
ssh -t "${SSH_OPTS[@]}" "$PI" "bash -lc 'source /opt/ros/jazzy/setup.bash && cd ~/ed3_lab_ws && rm -rf build install log && colcon build'"

echo "== Checking ROS_DOMAIN_ID (must match, or the laptop and Pi can't see each other)"
# Unset means 0, so compare with that default (an explicit 0 and unset match).
LAPTOP_ID="${ROS_DOMAIN_ID:-0}"
PI_ID="$(ssh "${SSH_OPTS[@]}" "$PI" "bash -ic 'echo \${ROS_DOMAIN_ID:-0}'" 2>/dev/null | tail -n 1)"
echo "laptop: $LAPTOP_ID    Pi: $PI_ID    (0 = also when not set)"
if [ "$LAPTOP_ID" == "$PI_ID" ]; then echo "OK, they match."; else echo "WARNING: they differ. Set the same ROS_DOMAIN_ID in both ~/.bashrc files."; fi

echo
echo "== Done. On the Pi, use the new workspace with:"
echo "     source ~/ed3_lab_ws/install/setup.bash"
echo "   (add that line to the Pi's ~/.bashrc to make it permanent)"
ssh -O exit "${SSH_OPTS[@]}" "$PI" 2>/dev/null || true
