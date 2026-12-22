#!/bin/bash
# Where does the base shake? Headless lesson 3 (IMU) in an empty world: drive forward, strafe, diagonal and an arc
# (the keyboard's i, J/L, U/O/M/>, u/o), each 5 s at the keyboard's default 0.5 m/s, then stop. The IMU's roll and
# pitch rate is compared while speeding up (first 1.5 s), at steady speed (last 2 s) and while braking.
# Shaking at steady speed = the simulated wheel contact; only while ramping = the acceleration limit. 22 Dec 2026.
# Usage: bash run_shake.sh [LESSON=3] [OUT_DIR]   own ROS_DOMAIN_ID and GZ_PARTITION; your open sim is untouched.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 2; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # by force after 2 s: some ROS programs ignore the stop signal
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); L=${1:-3}
OUT=$(realpath -m "${2:-$REPO/logs/strafe_shake/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
WS=${WS:-$REPO/lesson${L}_ws}; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=shake_$$
export GZ_SIM_RESOURCE_PATH=$WS/install/rmitbot_description/share
xacro "$WS/src/rmitbot_description/urdf/rmitbot.urdf.xacro" > "$OUT/robot.urdf"
python3 -c "import yaml,sys; yaml.safe_dump({'robot_state_publisher':{'ros__parameters':{'robot_description':open(sys.argv[1]).read(),'use_sim_time':True}}}, open(sys.argv[2],'w'))" "$OUT/robot.urdf" "$OUT/rsp.yaml"
gz sim -s -r -v 2 empty.sdf > "$OUT/gz.log" 2>&1 &
ros2 run robot_state_publisher robot_state_publisher --ros-args --params-file "$OUT/rsp.yaml" > "$OUT/rsp.log" 2>&1 &
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock /imu@sensor_msgs/msg/Imu[gz.msgs.IMU > "$OUT/bridge.log" 2>&1 &
sleep 6
ros2 run ros_gz_sim create -topic robot_description -name rmitbot > "$OUT/create.log" 2>&1
ros2 launch rmitbot_controller controller.launch.py > "$OUT/controller.log" 2>&1 &
for _ in $(seq 40); do ros2 control list_controllers 2>/dev/null | grep -q 'mecanum_drive_controller.*active' && break; sleep 1; done
sleep 3
python3 - "$OUT" <<'PY' | tee "$OUT/summary.txt"
import math, sys, time, csv, rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, JointState
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V
rclpy.init(); n = Node('shake_probe', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
pub = n.create_publisher(TwistStamped, '/cmd_vel', 10)
rows = []; cmd = [0.0, 0.0, 0.0]; phase = ['settle']
def on_imu(m):
    t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
    rows.append((t, phase[0], m.angular_velocity.x, m.angular_velocity.y, m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z))
n.create_subscription(Imu, '/imu', on_imu, qos_profile_sensor_data)
odom = {}; true = {}
def on_odom(m): odom[phase[0]] = (m.pose.pose.position.x, m.pose.pose.position.y, m.twist.twist.linear.x, m.twist.twist.linear.y)
n.create_subscription(Odometry, '/odom', on_odom, 10)
def on_pose(msg):
    for p in msg.pose:
        if p.name == 'rmitbot': true[phase[0]] = (p.position.x, p.position.y, p.position.z)
gz = GzNode(); gz.subscribe(Pose_V, '/world/empty/pose/info', on_pose)
def now(): return n.get_clock().now().nanoseconds * 1e-9
def run(name, vx, vy, wz, dur):
    phase[0] = name; t0 = now()
    while now() - t0 < dur:
        m = TwistStamped(); m.header.stamp = n.get_clock().now().to_msg()
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = vx, vy, wz
        pub.publish(m); rclpy.spin_once(n, timeout_sec=0.05)
    return t0
for _ in range(60): rclpy.spin_once(n, timeout_sec=0.05)
moves = [('forward  (i)', 0.5, 0.0, 0.0), ('strafe   (J)', 0.0, 0.5, 0.0), ('diagonal (U)', 0.5, 0.5, 0.0), ('arc      (u)', 0.5, 0.0, 1.0)]
starts = []
run('rest', 0, 0, 0, 3.0)
import os
RELEASE = os.environ.get('RELEASE') == '1'   # 1: like letting go of a key (no more messages), 0: send zero
def idle(name, dur):
    phase[0] = name; t0 = now()
    while now() - t0 < dur: rclpy.spin_once(n, timeout_sec=0.05)
for name, vx, vy, wz in moves:
    starts.append((name, run(name, vx, vy, wz, 5.0)))
    if RELEASE: idle(name + ' stop', 3.0)
    else: run(name + ' stop', 0, 0, 0, 3.0)
    run('gap', 0, 0, 0, 1.0)
with open(sys.argv[1] + '/imu.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['t', 'phase', 'roll_rate', 'pitch_rate', 'ax', 'ay', 'az']); w.writerows(rows)
def rms(sel): 
    v = [math.hypot(r[2], r[3]) for r in sel]
    return math.sqrt(sum(x * x for x in v) / len(v)) if v else float('nan')
def pk(sel): return max((math.hypot(r[2], r[3]) for r in sel), default=float('nan'))
rest = [r for r in rows if r[1] == 'rest']
print("end of each move: wheel odometry x y (m) and speed vx vy (m/s) | Gazebo true x y z (m)")
for name, _ in starts:
    o = odom.get(name, (0, 0, 0, 0)); t = true.get(name, (0, 0, 0))
    print(f"  {name:14} odom {o[0]:6.2f} {o[1]:6.2f}  v {o[2]:5.2f} {o[3]:5.2f} | true {t[0]:6.2f} {t[1]:6.2f} {t[2]:6.3f}")
print(f"stop phase = {'key released (no messages)' if RELEASE else 'zero command sent'}")
print(f"IMU roll/pitch rate (rad/s), {len(rows)} samples. At rest: rms {rms(rest):.4f}")
for name, t0 in starts:
    br = [r for r in rows if r[1] == name + ' stop']
    print(f"  {name} stop: peak |ax| {max((abs(r[4]) for r in br), default=0):.2f}  |ay| {max((abs(r[5]) for r in br), default=0):.2f} m/s^2")
print(f"{'move':14} {'speeding up':>22} {'steady speed':>22} {'braking':>22}")
print(f"{'':14} {'rms':>10} {'peak':>11} {'rms':>10} {'peak':>11} {'rms':>10} {'peak':>11}")
for name, t0 in starts:
    up = [r for r in rows if r[1] == name and r[0] < t0 + 1.5]
    st = [r for r in rows if r[1] == name and r[0] > t0 + 3.0]
    br = [r for r in rows if r[1] == name + ' stop' and r[0] < t0 + 5.0 + 2.5]
    print(f"{name:14} {rms(up):10.4f} {pk(up):11.4f} {rms(st):10.4f} {pk(st):11.4f} {rms(br):10.4f} {pk(br):11.4f}")
PY
