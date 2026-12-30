# every 20 s: load of each program over 5 s, and age of map -> odom
source /opt/ros/jazzy/setup.bash; export ROS_DOMAIN_ID=41 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
while pgrep -f par.sh > /dev/null; do echo "== $(date +%T) $(cut -d' ' -f1 /proc/loadavg) $(($(cat /sys/class/thermal/thermal_zone0/temp)/1000)) C, free $(free -m | awk '/Mem/{print $7}') MB"
top -b -d 5 -n 2 -w 200 | awk '/^top/{n++} n==2 && $9+0>2 {c=$12; print $9, c, $13, $14}' | sort -rn | head -12 | tr '\n' ';'; echo; timeout 20 python3 lag.py 2>/dev/null | grep "map\|odom"; done
