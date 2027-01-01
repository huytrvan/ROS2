#!/bin/bash
# The test screen with a pretend robot, for changing the page without the robot: bash page.sh OUT_DIR, then http://localhost:8091/#123456
# Needs WS, ESP32_BIN and EXTRA as run.sh (README). Words, pictures and tests are read again at every start of a test, so only the browser needs a reload.
# The hands: echo "spin 0" > OUT_DIR/do (wheel 0 to 3 forward), "hold FRONT", "hold LEFT" (the box), "free", "dock" (put back at its start), "where", "person" (walks across the way, until "free")
HERE=$(cd "$(dirname "$0")" && pwd); O=$1; mkdir -p "$O/results"; rm -f "$O/do" "$O/env.json"; mkfifo "$O/do"
source /opt/ros/jazzy/setup.bash
[[ -n $EXTRA ]] && export AMENT_PREFIX_PATH=$EXTRA:$AMENT_PREFIX_PATH LD_LIBRARY_PATH=$EXTRA/lib:$LD_LIBRARY_PATH
source "$WS/install/setup.bash"; export ROS_DOMAIN_ID=70 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST PYTHONDONTWRITEBYTECODE=1
(exec 3<>"$O/do"; exec python3 -u "$HERE/try_day.py" "$O" world <&3 > "$O/world.log" 2>&1) & trap "kill $!" EXIT
until [[ -s $O/env.json ]]; do sleep .5; done
echo 123456 > "$O/results/screen_key"
python3 -c "
import json, os, subprocess, sys
subprocess.run([sys.executable, '$HERE/../robot_tests/screen.py', 'serve'], env={**os.environ, **json.load(open('$O/env.json')), 'SCREEN_PORT': '8091'})"
