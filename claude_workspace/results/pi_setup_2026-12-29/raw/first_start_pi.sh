source /opt/ros/jazzy/setup.bash; source ~/ROS2/rmit_ros2_ws/install/setup.bash; export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST; cd /tmp/claude; mkdir -p home; T=~/ROS2/claude_workspace/experiments
setsid bash -c 'chronyc waitsync 60 0.1 0 1 && exec ros2 launch rmitbot_bringup rpi.launch.py' > launch.log 2>&1 & P=$!
sleep 14; echo "--- nodes"; ros2 node list; echo "--- controllers"; timeout 10 ros2 control list_controllers
HOME=/tmp/claude/home python3 $T/robot_tests/record.py first_start_bare > rec.txt 2>&1 & R=$!
python3 $T/pi_budget/pi_load.py 24 > load.txt 2>&1 & L=$!
python3 drive_cmd.py | tr '\n' ' '; echo; kill -INT $R; kill -TERM $R; wait $L; cat load.txt
echo "--- verdict on the commands (the wheels cannot turn here)"; python3 $T/robot_tests/read_results.py home/results/*first_start_bare.csv
t0=$(date +%s); kill -INT -- -$P; while pgrep -g $P >/dev/null && [ $(($(date +%s)-t0)) -lt 20 ]; do sleep .5; done; echo "shutdown took $(($(date +%s)-t0)) s"; pgrep -a -g $P
echo "--- log"; grep -vE "material|urdf_parser|process started" launch.log | cut -c1-230 | head -70
