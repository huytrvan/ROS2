# g1.sh NAME DOMAIN
cd /tmp/claude_c3/g1; source /opt/ros/jazzy/setup.bash; source ws/install/setup.bash; export ROS_DOMAIN_ID=$2 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
setsid ros2 launch rmitbot_navigation twistmux.launch.py keyboard:=false > $1_mux.log 2>&1 & A=$!; setsid ros2 launch rmitbot_navigation nav.launch.py > $1_nav.log 2>&1 & B=$!
timeout 85 python3 fake_robot.py; grep -E "ERROR|FATAL|died" $1_nav.log $1_mux.log | cut -c1-230 | head -8; grep -E "Managed nodes are active|critics|Loaded critic|loop rate|missed" $1_nav.log | cut -c1-170 | tail -4
kill -INT -- -$A -$B 2>/dev/null; sleep 3; kill -KILL -- -$A -$B 2>/dev/null; true
