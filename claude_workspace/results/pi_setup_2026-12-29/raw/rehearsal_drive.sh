R=/home/huy/Downloads/ROS2; L=$R/logs/virtual_esp32_rmit; T=$R/claude_workspace/experiments/robot_tests; W=/tmp/claude_c3/dry
mkdir -p $W/home; export HOME=$W/home; cd $W; rm -f home/results/*.csv
python3 -c "import serial; print('pyserial', serial.__version__)" || exit 1
lost() { mkfifo $W/f$1 2>/dev/null; sleep 60 > $W/f$1 & S=$!; $L/esp32 $W/tty$1 $W/true$1.csv < $W/f$1 & E=$!; sleep 1; echo yes | ESP32_PORT=$W/tty$1 timeout 40 python3 $T/link_lost.py $1 > lost$1.txt 2>&1; kill $E $S; }
lost 0.1 & A=$!; lost 0.5 & B=$!; wait $A $B 2>/dev/null; cat lost0.1.txt lost0.5.txt
python3 $T/read_results.py home/results/*link_lost*.csv
source $L/ws/install/setup.bash; export ROS_DOMAIN_ID=78 ESP32_PORT=$W/ttyD
mkfifo $W/fD 2>/dev/null; sleep 90 > $W/fD & S=$!; $L/esp32 $W/ttyD $W/trueD.csv < $W/fD & E=$!; sleep 1
setsid ros2 launch rmitbot_bringup rpi.launch.py > rpi.log 2>&1 & P1=$!
setsid ros2 launch rmitbot_navigation twistmux.launch.py keyboard:=false > mux.log 2>&1 & P2=$!
sleep 14; ros2 node list
python3 $T/record.py dry_drive > rec.txt 2>&1 & P3=$!
python3 $W/drive_cmd.py | tr '\n' ' '; echo; kill -INT $P3; kill -TERM $P3; sleep 1
python3 $T/read_results.py home/results/*dry_drive.csv
kill -INT -- -$P1 -$P2; sleep 3; kill -KILL -- -$P1 -$P2 2>/dev/null; kill $S $E
echo "--- last true pose"; tail -2 trueD.csv | head -1; echo "--- warnings"; grep -hE "WARN|ERROR|FATAL|Error" rpi.log mux.log | sed -E 's/\[[0-9.]+\]//' | sort | uniq -c | sort -rn | cut -c1-260 | head -15
