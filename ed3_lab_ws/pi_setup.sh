#!/usr/bin/env bash
# ED3: one-time setup ON THE PI (deploy_to_pi.sh copies it over and runs it).
# Installs what the Pi side needs (as in lesson 10: controller + lidar, and the
# EKF), without Gazebo, RViz or Nav2. Safe to run again.
set -e

echo "== Checking the Pi's system"
. /etc/os-release
echo "OS: $PRETTY_NAME"
if [ "$VERSION_ID" != "24.04" ]; then
  echo "WARNING: this is not Ubuntu 24.04; ROS 2 Jazzy packages may not install."
fi
if [ ! -f /opt/ros/jazzy/setup.bash ]; then
  echo "ERROR: ROS 2 Jazzy is not installed in /opt/ros/jazzy. Install it first."
  exit 1
fi

echo "== Installing packages (asks for the Pi's password)"
# The lab package.xml files don't list ros2_control, the controllers or xacro,
# so they're named here explicitly.
sudo apt update
sudo apt install -y \
  ros-jazzy-ros2-control ros-jazzy-ros2-controllers \
  ros-jazzy-xacro ros-jazzy-robot-state-publisher \
  ros-jazzy-robot-localization ros-jazzy-rplidar-ros ros-jazzy-slam-toolbox \
  libserial-dev python3-serial python3-colcon-common-extensions \
  chrony

echo "== Serial port access (dialout group)"
if id -nG "$USER" | grep -qw dialout; then
  echo "$USER is already in dialout."
else
  sudo usermod -aG dialout "$USER"
  echo "Added $USER to dialout: log out and back in (or reboot) before using the ESP32."
fi

echo "== Clock sync (chrony, as in lab 7)"
sudo systemctl enable --now chrony >/dev/null 2>&1 || true
timedatectl | grep -E "synchronized|NTP service" || true

echo "== Done"
