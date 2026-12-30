#!/bin/bash
# bash run.sh OUT_DIR DOMAIN WORD...     needs WS = built copy of rmit_ros2_ws whose port is $(optenv ESP32_PORT ...), ESP32_BIN from virtual_esp32/build.sh. See README.md
source /opt/ros/jazzy/setup.bash; [[ -z $EXTRA ]] || export AMENT_PREFIX_PATH=$EXTRA:$AMENT_PREFIX_PATH LD_LIBRARY_PATH=$EXTRA/lib:$LD_LIBRARY_PATH      # EXTRA = laser_filters, unpacked without installing
source "$WS/install/setup.bash"; HERE=$(cd "$(dirname "$0")" && pwd)
export ROS_DOMAIN_ID=$2 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST PYTHONDONTWRITEBYTECODE=1       # LOCALHOST: as on the Pi
python3 -u "$HERE/try_day.py" "$1" "${@:3}" 2>&1 | grep --line-buffered -v RTPS
