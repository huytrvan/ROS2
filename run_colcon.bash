#! /usr/bin/env bash

# Kill every rviz and gazebo processes to prevent old/ new cross-talking
# which would create issuess during debug.
pkill -f "gz sim"; sleep 2; pgrep -af "gz sim|spawner|rviz2|robot_state_publisher" | cut -c1-100


# Stop if not inside a "lessonN_ws" folder containing a src/ directory
current_dir="$(basename "$PWD")"
if [[ ! "$current_dir" =~ ^lesson[0-9]+_ws$ ]] || [ ! -d "$PWD/src" ]; then
  echo "ERROR: Run this script from insidea a lessonN_ws folder (current: $PWD)"
  return 1 2>/dev/null || exit 1
fi

rm -rf build install log
if [ -f /opt/ros/jazzy/setup.bash ]; then
    source /opt/ros/jazzy/setup.bash
fi
colcon build --symlink-install