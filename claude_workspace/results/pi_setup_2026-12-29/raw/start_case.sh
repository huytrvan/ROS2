# case.sh NAME VARIANT DELAY SECONDS DOMAIN [stop]
cd /tmp/claude_c3/e4b; source /opt/ros/jazzy/setup.bash; source ws_$2/install/setup.bash; export ROS_DOMAIN_ID=$5 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ESP32_PORT=/tmp/claude_c3/e4b/tty_$1
python3 standin.py $ESP32_PORT $3 & E=$!; sleep .5
timeout $4 ros2 topic echo --csv /joint_states sensor_msgs/msg/JointState > $1.js 2>/dev/null & 
setsid ros2 launch /tmp/claude_c3/e4b/both.launch.py > $1.log 2>&1 & P=$!; sleep $4
{ echo "== $1 (variant $2, silent for $3 s)"; pgrep -g $P -f lib/controller_manager/ros2_control_node >/dev/null && echo "ros2_control_node: still running" || echo "ros2_control_node: ENDED"; pgrep -g $P >/dev/null && echo "launch: still running" || echo "launch: ended"
timeout 6 ros2 control list_controllers 2>&1 | sed 's/ .* / /' | tail -3; timeout 6 ros2 control list_hardware_components 2>&1 | grep -E "state" | head -1; grep -cv '^$' $1.js | sed 's/^/joint_states lines: /'; head -1 $1.js | cut -c1-220
if [ "$6" = stop ]; then C=$(timeout 6 ros2 control list_hardware_components | grep -oE "name: .*" | head -1 | cut -c7-); echo "-- stop hardware $C"; timeout 8 ros2 control set_hardware_component_state "$C" inactive 2>&1 | tail -1; sleep 1; pgrep -g $P -f lib/controller_manager/ros2_control_node >/dev/null && echo "after stopping: still running" || echo "after stopping: ENDED"; fi
grep -E "FATAL|ERROR|what\(|died|Hardware started|Starting robot|Configured and act" $1.log | sed -E "s#\[ros2_control_node-2\] ##; s#\[17984[0-9]{2}([0-9.]{6})[0-9]+\]#\1#" | cut -c1-170 | awk "!s[\$0]++" | head -12; } > $1.out 2>&1
kill -INT -- -$P 2>/dev/null; sleep 3; kill -KILL -- -$P 2>/dev/null; kill $E
