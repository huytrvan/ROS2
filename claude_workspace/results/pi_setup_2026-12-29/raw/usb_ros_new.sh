# ros_new.sh NAME : starts the Pi's launch file with the new driver, measures, stops
source /opt/ros/jazzy/setup.bash; source ~/ROS2/rmit_ros2_ws/install/setup.bash; source /tmp/claude/e4b_ws/install/local_setup.bash; export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST; cd /tmp/claude
echo "== $1   driver from: $(ros2 pkg prefix rmitbot_firmware)"
setsid ros2 launch rmitbot_bringup rpi.launch.py > new_$1.log 2>&1 & P=$!
for i in $(seq 80); do grep -q "activated imu_sensor_broadcaster\|No readable data\|process has died" new_$1.log && break; sleep .5; done; sleep 1
timeout 8 ros2 control list_controllers 2>&1 | grep -v available | sed 's/ .* / /' | tr '\n' ',' ; echo
timeout 7 ros2 topic hz /joint_states 2>&1 | grep average | tail -1
A=$(grep -m1 "Starting robot hardware" new_$1.log | grep -oE "[0-9]{10}\.[0-9]+"); B=$(grep -m1 -E "Hardware started|No readable" new_$1.log | grep -oE "[0-9]{10}\.[0-9]+"); echo "opening took $(echo "$B $A" | awk '{printf "%.2f", $1-$2}') s: $(grep -m1 -oE "Hardware started|No readable data" new_$1.log)"
echo "slow loops: $(grep -c 'Overrun might' new_$1.log), errors: $(grep -cE 'ERROR|FATAL' new_$1.log)"
kill -INT -- -$P; for i in $(seq 30); do pgrep -g $P >/dev/null || break; sleep .5; done; kill -KILL -- -$P 2>/dev/null; pgrep -a ros2_control
