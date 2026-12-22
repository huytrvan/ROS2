#!/bin/bash
# Drive a keyboard teleop script like a real keyboard and measure the stop after the key is released (F22).
# Headless lesson 3, empty world. The script gets keys through a pseudo-terminal, like a real key press: one press,
# 0.5 s auto-repeat delay, then 33 repeats/s for HOLD s, then nothing. Records IMU acceleration and roll/pitch rate.
# Usage: bash test_key_release.sh TELEOP_SCRIPT.py [KEY=U] [OUT_DIR]   22 Dec 2026.
if [[ $$ != $(ps -o pgid= -p $$ | tr -d ' ') ]]; then exec setsid -w bash "$0" "$@"; fi
cleanup() { trap '' TERM; kill -- -$$ 2>/dev/null; sleep 2; pgrep -g $$ | grep -vx $$ | xargs -r kill -9 2>/dev/null; }   # by force after 2 s: some ROS programs ignore the stop signal
trap cleanup EXIT; trap 'exit 130' INT TERM
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd)
TELEOP=$(realpath "$1"); KEY=${2:-U}; OUT=$(realpath -m "${3:-$REPO/logs/key_release/$(date +%F_%H%M%S)}"); mkdir -p "$OUT"
export MAMBA_ROOT_PREFIX=$HOME/ros2_env
eval "$("$MAMBA_ROOT_PREFIX/bin/micromamba" shell hook -s bash)"; micromamba activate "$MAMBA_ROOT_PREFIX/envs/jazzy"
WS=$REPO/lesson3_ws; source "$WS/install/setup.bash"
export ROS_DOMAIN_ID=$((60 + RANDOM % 15)) GZ_PARTITION=keyrel_$$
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
HOLD=${HOLD:-3} python3 - "$TELEOP" "$KEY" "$OUT" <<'PY' | tee "$OUT/summary.txt"
import math, os, pty, subprocess, sys, time, threading, rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
from geometry_msgs.msg import TwistStamped
teleop, key, out = sys.argv[1], sys.argv[2].encode(), sys.argv[3]; HOLD = float(os.environ['HOLD'])
rclpy.init(); n = Node('key_release_probe', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
imu, cmds, phase = [], [], ['before']
n.create_subscription(Imu, '/imu', lambda m: imu.append((time.time(), phase[0], m.linear_acceleration.x, m.linear_acceleration.y,
    math.hypot(m.angular_velocity.x, m.angular_velocity.y))), qos_profile_sensor_data)
n.create_subscription(TwistStamped, '/cmd_vel', lambda m: cmds.append((time.time(), m.twist.linear.x, m.twist.linear.y, m.twist.angular.z)), 10)
threading.Thread(target=rclpy.spin, args=(n,), daemon=True).start()
master, slave = pty.openpty()
p = subprocess.Popen(['python3', teleop, '--ros-args', '-p', 'use_sim_time:=true', '-p', 'stamped:=true'],
                     stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
time.sleep(4)
phase[0] = 'held'; t0 = time.time(); os.write(master, key); time.sleep(0.5)       # press, auto-repeat delay
while time.time() - t0 < HOLD: os.write(master, key); time.sleep(1 / 33)           # auto-repeat while held
phase[0] = 'released'; t_rel = time.time(); time.sleep(4)                           # let go
os.write(master, b'\x03'); time.sleep(1); p.kill()
rel = [r for r in imu if r[1] == 'released']; held = [r for r in imu if r[1] == 'held' and r[0] > t0 + 1.5]
sent = [c for c in cmds if c[0] > t_rel]
print(f"teleop: {os.path.basename(teleop)}, key {key.decode()}, held {HOLD:.0f} s")
print(f"  commands sent after release: {len(sent)}" + (f", first at +{sent[0][0] - t_rel:.2f} s: vx {sent[0][1]:.2f} vy {sent[0][2]:.2f}" if sent else ""))
print(f"  held, steady: roll/pitch rate peak {max(r[4] for r in held):.4f} rad/s")
print(f"  after release: peak |ax| {max(abs(r[2]) for r in rel):.2f}  |ay| {max(abs(r[3]) for r in rel):.2f} m/s^2, "
      f"roll/pitch rate peak {max(r[4] for r in rel):.4f} rad/s")
PY
