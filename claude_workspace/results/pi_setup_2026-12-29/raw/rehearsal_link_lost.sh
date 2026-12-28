R=/home/huy/Downloads/ROS2; L=$R/logs/virtual_esp32_rmit; T=$R/claude_workspace/experiments/robot_tests; W=/tmp/claude_c3/dry
mkdir -p $W/home; export HOME=$W/home; cd $W; rm -f home/results/*.csv
python3 -c "import serial; print('pyserial', serial.__version__)" || exit 1
lost() { mkfifo $W/f$1 2>/dev/null; sleep 60 > $W/f$1 & S=$!; $L/esp32 $W/tty$1 $W/true$1.csv < $W/f$1 & E=$!; sleep 1; echo yes | ESP32_PORT=$W/tty$1 timeout 40 python3 $T/link_lost.py $1 > lost$1.txt 2>&1; kill $E $S; }
lost 0.1 & A=$!; sleep 4; lost 0.5 & B=$!; wait $A $B 2>/dev/null; cat lost0.1.txt lost0.5.txt
python3 $T/read_results.py home/results/*link_lost*.csv
