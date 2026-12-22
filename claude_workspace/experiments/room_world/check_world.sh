#!/bin/bash
# Headless check of a make_world.py world with a lesson's robot (lesson 4+, it has the lidar).
# Starts Gazebo (server only), robot_state_publisher, the /scan bridge, spawns the robot at the origin, prints the lidar
# range in a few directions next to what the YAML says should be there. Own ROS_DOMAIN_ID and GZ_PARTITION, so a
# sim you have open is not touched; everything this script started is killed at the end (its own process group).
# Usage: bash check_world.sh WORLD.sdf [LESSON=4] [OUT_DIR=logs/room_world/<date>]
# Expectations: EXPECT="0:1.03 90:inf -90:6.15" (degrees:metres from the lidar, inf = nothing within 12 m).
[[ ${1:-} ]] || { sed -n 2,7p "$0"; exit 1; }
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi   # own process group
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 2; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # by force after 2 s: some ROS programs ignore the stop signal
trap cleanup EXIT; trap 'exit 130' INT TERM
W=$(realpath "$1"); L=${2:-4}; REPO=$(cd "$(dirname "$0")/../../.." && pwd)
OUT=${3:-$REPO/logs/room_world/$(date +%F_%H%M%S)}; mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX="$HOME/ros2_env"
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then
  eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=$REPO/lesson${L}_ws; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=roomcheck_$$
export GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share:$(dirname "$W")
xacro "$WS/src/rmitbot_description/urdf/rmitbot.urdf.xacro" > "$OUT/robot.urdf" || exit 1
python3 -c "import yaml,sys; yaml.safe_dump({'robot_state_publisher':{'ros__parameters':{'robot_description':open(sys.argv[1]).read(),'use_sim_time':True}}}, open(sys.argv[2],'w'))" "$OUT/robot.urdf" "$OUT/rsp.yaml"
gz sim -s -r -v 2 "$W" > "$OUT/gz.log" 2>&1 &
ros2 run robot_state_publisher robot_state_publisher --ros-args --params-file "$OUT/rsp.yaml" > "$OUT/rsp.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
sleep 8
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
sleep 10
EXPECT=${EXPECT:-"0:? 90:? -90:? 180:?"} python3 - "$OUT" <<'PY' | tee "$OUT/summary.txt"
import math, os, sys, rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
rclpy.init(); n = Node('room_world_check'); got = []
n.create_subscription(LaserScan, '/scan', lambda m: got.append(m), qos_profile_sensor_data)
for _ in range(150):
    rclpy.spin_once(n, timeout_sec=0.2)
    if len(got) >= 5: break
if not got: print("FAIL: no /scan (see gz.log, create.log)"); sys.exit(1)
m = got[-1]
def at(deg):
    a = math.radians(deg)
    if not m.angle_min - 1e-6 <= a <= m.angle_max + 1e-6: return None
    return m.ranges[round((a - m.angle_min) / m.angle_increment)]
print(f"world {os.environ.get('GZ_PARTITION')}: {len(got)} scans, {len(m.ranges)} points per scan")
print("  dir   lidar m   expected m")
bad = 0
for e in os.environ['EXPECT'].split():
    d, x = e.split(':'); r = at(float(d))
    if r is None: print(f"{d:>5}   (outside the lidar's field of view)"); continue
    ok = '' if x == '?' else ('ok' if (x == 'inf' and not math.isfinite(r)) or (x != 'inf' and math.isfinite(r) and abs(r - float(x)) < 0.05) else 'DIFFERENT')
    bad += ok == 'DIFFERENT'
    print(f"{d:>5}   {r:8.3f}   {x:>8}  {ok}")
v = [r for r in m.ranges if math.isfinite(r)]
print(f"valid {len(v)}/{len(m.ranges)}, nearest {min(v):.2f} m" if v else "no valid ranges")
sys.exit(1 if bad else 0)
PY
rc=${PIPESTATUS[0]}; echo "logs: $OUT"; exit $rc
