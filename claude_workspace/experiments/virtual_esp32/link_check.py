#!/usr/bin/env python3
"""Used by run.sh: one test of the ROS side against the pretend ESP32. link_check.py CASE OUT_DIR"""
import csv, math, os, signal, subprocess, sys, threading, time
import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, JointState
CASE, OUT = sys.argv[1:3]; NAMES = ['front_left', 'front_right', 'rear_left', 'rear_right']
port = f'{OUT}/tty'; esp = subprocess.Popen([OUT + '/../esp32', port, OUT + '/true.csv'], stdin=subprocess.PIPE, text=True)
def tell(t): esp.stdin.write(t + '\n'); esp.stdin.flush()
def true(): L = open(OUT + '/true.csv').read().splitlines(); v = [float(x) for x in L[-2].split(',')]; return v[1:5], v[5:9], v[9:12]      # targets, wheel speeds, pose
def say(ok, t): print(('  ok   ' if ok else '  BAD  ') + t, flush=True)
time.sleep(1); env = dict(os.environ, ESP32_PORT=port)
ros = subprocess.Popen(['ros2', 'launch', 'rmitbot_controller', 'controller.launch.py'], env=env, stdout=open(OUT + '/launch.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)
rsp = subprocess.Popen(['ros2', 'launch', 'rmitbot_description', 'rsp.launch.py'], env=env, stdout=open(OUT + '/rsp.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True) if os.path.exists(get_package_share_directory('rmitbot_description') + '/launch/rsp.launch.py') else None   # rmit_ros2_ws: rpi.launch.py starts it next to the controller. Lesson 7 has it inside controller.launch.py
rclpy.init(); n = rclpy.create_node('link_check'); got = {}; count = {}; cmd = [0., 0., 0.]; stamp = [True]; talk = [True]
def keep(k, m): got[k] = m; count[k] = count.get(k, 0) + 1
n.create_subscription(JointState, '/joint_states', lambda m: keep('joints', m), 10); n.create_subscription(Odometry, '/odom', lambda m: keep('odom', m), 10); n.create_subscription(Odometry, '/mecanum_drive_controller/odometry', lambda m: keep('odom', m), 10)   # second name: rmit_ros2_ws
n.create_subscription(Imu, '/imu', lambda m: keep('imu', m), 10); n.create_subscription(Imu, '/imu_sensor_broadcaster/imu', lambda m: keep('imu', m), 10); pubs = [n.create_publisher(TwistStamped, t, 10) for t in ('/cmd_vel', '/rmitbot_controller/cmd_vel')]      # lesson 7, rmit_ros2_ws
def send():
    if talk[0]:
        m = TwistStamped(); m.header.frame_id = 'base_footprint'; m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = cmd
        if stamp[0]: m.header.stamp = n.get_clock().now().to_msg()
        for p in pubs: p.publish(m)
n.create_timer(.05, send); threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start()
def odom(): o = got['odom'].pose.pose; return o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w)
def speed(): t = got['odom'].twist.twist; return math.hypot(t.linear.x, t.linear.y)
def brake():                                                              # how hard the robot stopped at the end, from its true wheel speeds
    T = [[float(x) for x in l.split(',')] for l in open(OUT + '/true.csv').read().splitlines()[1:-1]]; v = [(t[0], .0485/4*sum(t[5:9])) for t in T]; top = max(x for _, x in v)
    e = max(i for i, x in enumerate(v) if x[1] > .9*top); b = [i for i in range(e, len(v)) if v[i][1] < .1*top]; return top, .8*top/(v[b[0]][0] - v[e][0]) if b else 0.
def go(v, t): cmd[:] = v; time.sleep(t); cmd[:] = [0., 0., 0.]; time.sleep(1.8)
t0 = time.time()
while time.time() - t0 < 25 and not ('odom' in got and 'joints' in got): time.sleep(.1)
if 'odom' not in got: say(False, 'the controllers did not start, see launch.log'); CASE = ''
else: say(True, f'controllers running {time.time() - t0:.1f} s after the launch'); time.sleep(2)
if CASE == 'drive':
    for i, name in enumerate(NAMES):
        tell(f'spin {i}'); time.sleep(1.2); j = dict(zip(got['joints'].name, got['joints'].velocity)); v = [j[k + '_wheel_joint'] for k in NAMES]; tell('spin -1'); time.sleep(.8)
        say(v[i] > 1 and all(abs(x) < 1 for k, x in enumerate(v) if k != i), f'wheel {name} turned forward by hand: ROS reads FL FR RL RR = ' + ' '.join(f'{x:.1f}' for x in v))
    for what, v, t in (('forward', [.5, 0., 0.], 3), ('left', [0., .5, 0.], 3), ('turn left', [0., 0., 1.], 3), ('backward', [-.5, 0., 0.], 3)):
        a, b = odom(), true()[2]; go(v, t); c, d = odom(), true()[2]; real, seen = math.dist(b[:2], d[:2]), math.dist(a[:2], c[:2])
        say(abs(real - seen) < .05 and abs((c[2] - a[2]) - (d[2] - b[2])) < .1, f'{what}: robot {real:.2f} m {math.degrees(d[2] - b[2]):.0f} deg, /odom says {seen:.2f} m {math.degrees(c[2] - a[2]):.0f} deg')
    c0, t0 = dict(count), time.time(); time.sleep(3); say(True, 'per second: ' + ', '.join(f'/{k} {(count[k] - c0.get(k, 0))/(time.time() - t0):.0f}' for k in count))
    stamp[0] = False; b = true()[2]; go([.3, 0., 0.], 1.5); say(math.dist(b[:2], true()[2][:2]) > .2, f'command without a time stamp: robot drove {math.dist(b[:2], true()[2][:2]):.2f} m'); stamp[0] = True
    cmd[:] = [.5, 0., 0.]; time.sleep(2); talk[0] = False; time.sleep(2.5); say(max(abs(x) for x in true()[1]) < .5, f'commands stop coming: after 2.5 s the wheels do {max(abs(x) for x in true()[1]):.1f} rad/s')
if CASE in ('letters', 'short'):
    cmd[:] = [.3, 0., 0.]; time.sleep(2); tell(CASE); time.sleep(3); v = true()[1]; k = count['odom']; time.sleep(.5)
    say(min(v) > 3 and count['odom'] > k, f'one damaged line ({CASE}) while driving: 3 s later the wheels do {min(v):.1f} to {max(v):.1f} rad/s, /odom ' + ('alive' if count['odom'] > k else 'dead') + f', control program {"alive" if subprocess.run(["pgrep", "-g", str(ros.pid), "-f", "ros2_control_node"], stdout=subprocess.DEVNULL).returncode == 0 else "crashed"}')
if CASE in ('silent', 'half', 'unplug'):                                  # ROS must see "standing still" or say that the link is dead, and the wheels must stop
    cmd[:] = [.3, 0., 0.]; time.sleep(2); tell('silent' if CASE == 'unplug' else CASE); time.sleep(1 if CASE != 'unplug' else 0); cmd[:] = [0., 0., 0.]   # told to stop, ROS cannot see the wheels any more
    if CASE == 'unplug': esp.kill()
    time.sleep(2); k, a = count['odom'], odom(); time.sleep(1); alive = count['odom'] > k; error = 'Deactivating following hardware' in open(OUT + '/launch.log').read(); w = max(abs(x) for x in true()[1])
    say((speed() < .02 if alive else error) and (CASE == 'unplug' or w < .5), {'silent': 'ESP32 sends nothing any more', 'half': 'ESP32 stops in the middle of a line', 'unplug': 'cable pulled'}[CASE] + ' while driving, robot told to stop: 3 s later /odom ' + (f'says {speed():.2f} m/s' if alive else 'is dead') + (', ROS reports an error' if error else ', no error shown') + ('' if CASE == 'unplug' else f', wheels do {w:.1f} rad/s'))
    if CASE != 'unplug': cmd[:] = [0., 0., 0.]; time.sleep(1); tell('back'); time.sleep(1); cmd[:] = [.3, 0., 0.]; time.sleep(2); say(abs(speed() - .3) < .05, f'ESP32 sends again: /odom says {speed():.2f} m/s, commanded 0.30')
if CASE == 'key':                                                         # the lesson's own keyboard launch file, bin/xterm holds the key i for 3 s
    talk[0] = False; k = subprocess.Popen(['ros2', 'launch', 'rmitbot_controller', 'teleopkeyboard.launch.py'], stdout=open(OUT + '/key.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True); time.sleep(11); os.killpg(k.pid, signal.SIGINT)
    top, g = brake()
    say(top > .3 and g < .8, f'key i held 3 s: {top:.2f} m/s, after letting go it brakes at {g:.1f} m/s2 (limit 0.5)')
if CASE == 'crash':
    cmd[:] = [.5, 0., 0.]; time.sleep(2.5); subprocess.run(['pkill', '-9', '-g', str(ros.pid), '-f', 'ros2_control_node']); time.sleep(3); v = true()[1]
    say(max(abs(x) for x in v) < .5, f'ROS crashes while driving: 3 s later the wheels do {max(abs(x) for x in v):.1f} rad/s')
    if max(abs(x) for x in v) < .5: say(brake()[1] < .75, f'it brakes at {brake()[1]:.1f} m/s2 (hard limit 0.75)')
for p in filter(None, (ros, rsp)):
    try: os.killpg(p.pid, signal.SIGINT); p.wait(5)
    except Exception: pass
    try: os.killpg(p.pid, signal.SIGKILL)
    except Exception: pass
esp.kill(); os._exit(0)
