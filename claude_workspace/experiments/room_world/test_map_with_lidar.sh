#!/bin/bash
# Gazebo test of map_with_lidar.sh: the lesson 4 robot (no controllers) is teleported along a loop through a
# make_world.py room, like a lidar pushed on a cart; map_with_lidar.sh sees only /scan. Then the SLAM map is compared
# with the true map, turned into a world, and that world is checked with check_world.sh. 22 Dec 2026.
# Usage: bash test_map_with_lidar.sh [OUT_DIR]   (uses tutorial_room.sdf / tutorial_room_map.yaml next to it)
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 2; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # by force after 2 s: some ROS programs ignore the stop signal
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
OUT=$(realpath -m "${1:-$REPO/logs/room_map_test/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
if [[ -x $MAMBA_ROOT_PREFIX/bin/micromamba ]]; then eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
else source /opt/ros/jazzy/setup.bash; fi
WS=${TEST_WS:-$REPO/lesson4_ws}; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=maptest_$$
export GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
W=$HERE/tutorial_room.sdf
xacro "$WS/src/rmitbot_description/urdf/rmitbot.urdf.xacro" > "$OUT/robot.urdf"
python3 -c "import yaml,sys; yaml.safe_dump({'robot_state_publisher':{'ros__parameters':{'robot_description':open(sys.argv[1]).read(),'use_sim_time':True}}}, open(sys.argv[2],'w'))" "$OUT/robot.urdf" "$OUT/rsp.yaml"
gz sim -s -r -v 2 "$W" > "$OUT/gz.log" 2>&1 &
ros2 run robot_state_publisher robot_state_publisher --ros-args --params-file "$OUT/rsp.yaml" > "$OUT/rsp.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan > "$OUT/bridge.log" 2>&1 &
sleep 8
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
sleep 5
SOURCE=topic BASE=base_footprint LASER_TF=0 SIM=1 DURATION=105 WORLD=1 bash "$HERE/map_with_lidar.sh" "$OUT/map" > "$OUT/map_with_lidar.out" 2>&1 &
mapper=$!
for _ in {1..90}; do grep -q "^Mapping" "$OUT/map_with_lidar.out" && break; sleep 1; done; sleep 2      # the cart may only leave once SLAM runs, or the map starts elsewhere
# the "cart": room loop A(7.8,6.2) B(7.8,1.2) C(1.8,1.2) D(1.8,6.0) A, in world coordinates (spawn = origin)
python3 - <<'PY' > "$OUT/mover.log" 2>&1
import math, time
from gz.transport13 import Node
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.boolean_pb2 import Boolean
n = Node(); V, WZ, DT = 0.3, 0.5, 0.05
def put(x, y, yaw):
    p = Pose(); p.name = 'rmitbot'; p.position.x, p.position.y, p.position.z = x, y, 0.005
    p.orientation.z, p.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    n.request('/world/tutorial_room/set_pose', p, Pose, Boolean, 1000); time.sleep(DT)
x, y, yaw = 0.0, 0.0, 0.0
for wx, wy in [(0, -5), (-6, -5), (-6, -0.2), (0, 0)]:
    goal = math.atan2(wy - y, wx - x); err = math.atan2(math.sin(goal - yaw), math.cos(goal - yaw))
    for k in range(1, int(abs(err) / (WZ * DT)) + 1): put(x, y, yaw + math.copysign(k * WZ * DT, err))
    yaw = goal; L = math.hypot(wx - x, wy - y)
    for k in range(1, int(L / (V * DT)) + 1): put(x + (wx - x) * k * V * DT / L, y + (wy - y) * k * V * DT / L, yaw)
    x, y = wx, wy; put(x, y, yaw)
err = -yaw
for k in range(1, int(abs(err) / (WZ * DT)) + 1): put(x, y, yaw + math.copysign(k * WZ * DT, err))
put(0, 0, 0); print("loop done")
PY
wait $mapper; cat "$OUT/map_with_lidar.out"
[[ -f $OUT/map/room_map.yaml ]] || exit 1
python3 "$HERE/compare_maps.py" "$HERE/tutorial_room_map.yaml" "$OUT/map/room_map.yaml" | tee "$OUT/compare.txt"
python3 -c "from PIL import Image; im=Image.open('$OUT/map/room_map.pgm'); im.resize((im.width*3,im.height*3)).save('$OUT/room_map_x3.png')" 2>/dev/null
