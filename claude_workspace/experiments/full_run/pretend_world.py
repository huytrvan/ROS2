# Pretend robot, room and people for the whole Thursday run, without Gazebo. 10 x 7 m room, a wall with a 1.2 m door, tables, a second room.
# Gives: /scan_raw (360 deg, 7.3 Hz, noise, 8% missing, sees the robot's own mast), wheel odometry (3% long, 4% wrong turns), IMU (gyro error 0.002 rad/s), and Harry's second ESP32 on a pretend cable.
# Plays the operator too: drives the mapping tour with /cmd_vel_keyboard, then starts deliver.py and types into panel.py.   Prints what really happened.
import math, os, pty, subprocess, sys, threading, time, tty
import numpy as np, rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry, OccupancyGrid
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import String
OUT, HERE = sys.argv[1], os.path.dirname(os.path.abspath(__file__)); PEOPLE = int(os.environ.get('PEOPLE', 3)); MAP_PEOPLE = os.environ.get('MAP_PEOPLE') == '1'; SEED = int(os.environ.get('SEED', 1)); ESP = os.environ.get('ESP', '1') == '1'
rng = np.random.default_rng(SEED)
# x1, y1, x2, y2: boxes. The dock is at 0, 0, looking along x
BOX = [(-1.6, -3.1, 8.6, -3.0), (-1.6, 3.9, 8.6, 4.0), (-1.7, -3.1, -1.6, 4.0), (8.6, -3.1, 8.7, 4.0), (4.0, -3.0, 4.1, .3), (4.0, 1.5, 4.1, 3.9), (1.2, -1.9, 2.4, -1.2), (.8, 2.4, 2.2, 3.1), (6.0, -2.6, 7.2, -1.9), (7.9, 2.0, 8.6, 3.9), (2.9, 2.2, 3.1, 2.4)]
GOAL = (6.6, 1.6, 90)          # outside the "room", facing the door
TOUR = [(1.5, .5), (3.0, .9), (5.0, .9), (6.8, .6), (7.2, -.8), (5.2, -1.4), (5.2, .9), (3.2, .9), (2.9, -2.0), (3.0, .3), (1.0, 1.4), (-.6, 1.4), (-.5, .2), (0., 0.)]
WALK = [[(1.0, 1.2), (3.4, .9), (5.2, .9), (7.4, .4)], [(7.6, 1.2), (5.0, .8), (3.2, .8), (.2, -1.0)], [(3.2, -2.2), (3.0, 1.2), (.3, 1.6)]]
E_ = np.array([s for a, b, c, d in BOX for s in ((a, b, c, b), (a, d, c, d), (a, b, a, d), (c, b, c, d))])
class World(Node):
    def __init__(s):
        super().__init__('pretend_world'); s.p = np.zeros(3); s.o = np.zeros(3); s.v = np.zeros(3); s.log = []; s.gyro_yaw = 0.; s.t = time.monotonic(); s.hits = 0; s.near = 9.; s.near_moving = 9.; s.wall = 9.; s.steps = []; s.map = None; s.walk = MAP_PEOPLE; s.track = []
        s.men = [dict(way=w, k=0, at=np.array(w[0], float), v=float(rng.uniform(.5, .9)), wait=0.) for w in WALK[:PEOPLE]]
        s.sc = s.create_publisher(LaserScan, '/scan_raw', qos_profile_sensor_data); s.od = s.create_publisher(Odometry, '/mecanum_drive_controller/odometry', 10); s.im = s.create_publisher(Imu, '/imu_sensor_broadcaster/imu', 10); s.key = s.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10)
        s.create_subscription(TwistStamped, '/rmitbot_controller/cmd_vel', s.cmd, 10); s.create_subscription(String, '/delivery_step', lambda m: s.steps.append((time.monotonic(), m.data)), QoSProfile(depth=20, durability=DurabilityPolicy.TRANSIENT_LOCAL)); s.create_subscription(OccupancyGrid, '/map', lambda m: setattr(s, 'map', m), QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        s.create_timer(.02, s.step); s.create_timer(1 / 7.3, s.scan)
    def cmd(s, m): s.v = np.array([m.twist.linear.x, m.twist.linear.y, m.twist.angular.z]); s.log.append((time.monotonic(), *s.v))
    def step(s):
        now = time.monotonic(); d = min(now - s.t, .1); s.t = now; v = s.v if s.log and now - s.log[-1][0] < 1 else np.zeros(3)
        for q, e in ((s.p, (1, 1, 1)), (s.o, (1.03, 1.03, 1.04))): c, n = math.cos(q[2]), math.sin(q[2]); q += np.array([(v[0] * c - v[1] * n) * e[0], (v[0] * n + v[1] * c) * e[1], v[2] * e[2]]) * d
        s.gyro_yaw += (v[2] + .002) * d; st = s.get_clock().now().to_msg()
        o = Odometry(); o.header.stamp = st; o.header.frame_id = 'odom'; o.child_frame_id = 'base_footprint'; o.pose.pose.position.x, o.pose.pose.position.y = map(float, s.o[:2]); o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(s.o[2] / 2), math.cos(s.o[2] / 2)
        o.twist.twist.linear.x, o.twist.twist.linear.y, o.twist.twist.angular.z = float(v[0] * 1.03), float(v[1] * 1.03), float(v[2] * 1.04)
        for k in (0, 7, 14, 21, 28, 35): o.twist.covariance[k] = o.pose.covariance[k] = .01
        s.od.publish(o); i = Imu(); i.header.stamp = st; i.header.frame_id = 'imu_link'; i.orientation.z, i.orientation.w = math.sin(s.gyro_yaw / 2), math.cos(s.gyro_yaw / 2); i.angular_velocity.z = float(v[2] + .002); s.im.publish(i)
        moving = np.hypot(*v[:2]) > .02
        for m in s.men if s.walk else []:      # they never step aside. They stand still while the robot is close in front of them
            to = np.array(m['way'][m['k']]) - m['at']; r = np.hypot(*to); g = s.gap(m['at'])
            if r < .1: m['k'] = (m['k'] + 1) % len(m['way']); m['wait'] = now + rng.uniform(0, 3); continue
            if g < .5 and to @ (s.p[:2] - m['at']) > 0:      # waited 4 s for the robot: turns round and walks back
                m.setdefault('since', now)
                if now - m['since'] > 4: m['way'] = m['way'][::-1]; m['k'] = (len(m['way']) - m['k']) % len(m['way']); del m['since']
            elif now > m['wait']: m.pop('since', None); m['at'] += to / r * min(r, m['v'] * d)
            s.near = min(s.near, g)
            if moving: s.near_moving = min(s.near_moving, g)
            if g <= 0 and not m.get('hit'): s.hits += 1
            m['hit'] = g <= 0
        c = [s.p[:2] + np.array([math.cos(s.p[2]) * x - math.sin(s.p[2]) * y, math.sin(s.p[2]) * x + math.cos(s.p[2]) * y]) for x in (-.195, 0, .195) for y in (-.205, 0, .205)]
        s.wall = min(s.wall, *(math.hypot(max(a - q[0], 0, q[0] - e), max(b - q[1], 0, q[1] - f)) for a, b, e, f in BOX for q in c))
    def gap(s, q):       # outside of the robot to a person (radius 0.2 m)
        d = q - s.p[:2]; c, n = math.cos(s.p[2]), math.sin(s.p[2]); u, w = c * d[0] + n * d[1], -n * d[0] + c * d[1]; return math.hypot(max(abs(u) - .195, 0), max(abs(w) - .205, 0)) - .2
    def scan(s):
        c, n = math.cos(s.p[2]), math.sin(s.p[2]); o = s.p[:2] + np.array([c * .12, n * .12]); N = 720; a = -math.pi + np.arange(N) * 2 * math.pi / N; ux, uy = np.cos(a + s.p[2]), np.sin(a + s.p[2]); r = np.full(N, np.inf)
        for x1, y1, x2, y2 in E_:
            if x1 == x2: t = (x1 - o[0]) / np.where(abs(ux) < 1e-9, 1e-9, ux); z = o[1] + t * uy; ok = (t > 0) & (z >= y1) & (z <= y2)
            else: t = (y1 - o[1]) / np.where(abs(uy) < 1e-9, 1e-9, uy); z = o[0] + t * ux; ok = (t > 0) & (z >= x1) & (z <= x2)
            r = np.where(ok & (t < r), t, r)
        feet = []            # the lidar is 15 cm high: two legs, 12 cm thick, 50 cm stride
        for m in s.men if s.walk else []:
            to = np.array(m['way'][m['k']]) - m['at']; e = to / max(np.hypot(*to), 1e-6); moved = math.dist(m['at'], m.get('seen', (9, 9))) > .02; m['seen'] = m['at'].copy(); k = .25 * math.sin(2 * math.pi * (m['at'] @ e) / 1.3) * moved
            feet += [(m['at'] + j * (k * e + .1 * np.array([-e[1], e[0]])), .06) for j in (1, -1)]
        round_ = feet + [(s.p[:2] + np.array([c * x - n * y, n * x + c * y]), .012) for x, y in ((-.12, 0), (-.17, .19), (-.17, -.19))]       # people, our mast, two rear posts
        for q, R in round_:
            d = q - o; b = d[0] * ux + d[1] * uy; h = R * R - (d @ d - b * b); t = b - np.sqrt(np.maximum(h, 0)); r = np.where((h > 0) & (t > 0) & (t < r), t, r)
        r = r + rng.normal(0, .004, N); r[(rng.random(N) < .08) | (r > 12)] = np.inf
        m = LaserScan(); m.header.stamp = s.get_clock().now().to_msg(); m.header.frame_id = 'laser_link'; m.angle_min = -math.pi; m.angle_increment = 2 * math.pi / N; m.angle_max = math.pi - m.angle_increment; m.range_min = .15; m.range_max = 12.; m.scan_time = 1 / 7.3; m.ranges = r.astype(np.float32).tolist(); s.sc.publish(m)
def esp32(fd, w):       # Harry's second ESP32: f / r / s / u / l, says raised and lowered. The lift needs 6 s here instead of 22
    h, d = .0, 0; t = time.monotonic(); was = None
    os.set_blocking(fd, False)
    while rclpy.ok():
        time.sleep(.02); now = time.monotonic(); h = min(1., max(0., h + d * (now - t) / 6)); t = now
        at = 'raised' if h >= 1 else 'lowered' if h <= 0 else None
        try: got = os.read(fd, 99)
        except OSError: got = b''
        for c in got.decode(errors='ignore'):
            w.said.append(c)
            if c == 'f': d = 0 if at == 'raised' else 1; at == 'raised' and os.write(fd, b'raised\r\n')
            if c == 'r': d = 0 if at == 'lowered' else -1; at == 'lowered' and os.write(fd, b'lowered\r\n')
            if c == 's': d = 0
        if at and at != was: os.write(fd, at.encode() + b'\r\n'); d = 0
        was = at; w.h = h
        if h > .02 and np.hypot(*w.v[:2]) > .25: w.fast_up = max(getattr(w, 'fast_up', 0), float(np.hypot(*w.v[:2])))
rclpy.init(); w = World(); w.said = []; w.h = 0.; threading.Thread(target=lambda: rclpy.spin(w), daemon=True).start(); t0 = time.monotonic()
say = lambda *a: print('%5.0f s ' % (time.monotonic() - t0), *a, flush=True)
def until(f, sec):
    e = time.monotonic() + sec
    while time.monotonic() < e:
        if f(): return True
        time.sleep(.1)
    return False
say('SLAM map there' if until(lambda: w.map, 40) else 'NO MAP')
def go(q, sec=30):      # the operator with the keyboard, 0.3 m/s
    e = time.monotonic() + sec
    while time.monotonic() < e:
        d = np.array(q) - w.p[:2]; r = np.hypot(*d); m = TwistStamped(); m.header.stamp = w.get_clock().now().to_msg()
        if r < .12: return True
        a = math.atan2(d[1], d[0]) - w.p[2]; f = math.remainder(a, 2 * math.pi); m.twist.angular.z = max(-.5, min(.5, 1.5 * f)); k = .4 * min(1, r / .5) * (abs(f) < .5); m.twist.linear.x, m.twist.linear.y = k * math.cos(f), k * math.sin(f); w.key.publish(m); time.sleep(.1)
    return False
stuck = [q for q in TOUR if not go(q)]
while abs(math.remainder(w.p[2], 2 * math.pi)) > .03: m = TwistStamped(); m.header.stamp = w.get_clock().now().to_msg(); m.twist.angular.z = max(-.4, min(.4, -1.5 * math.remainder(w.p[2], 2 * math.pi))); w.key.publish(m); time.sleep(.1)
known = sum(1 for c in w.map.data if c >= 0) * w.map.info.resolution ** 2 if w.map else 0
say('mapping tour done, stuck at', stuck, '. Map: %.0f m2 known. Robot really at %.2f %.2f %.0f deg' % (known, *w.p[:2], math.degrees(w.p[2])))
subprocess.run(['timeout', '20', 'ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', f'{OUT}/room'], stdout=open(f'{OUT}/save.log', 'w'), stderr=subprocess.STDOUT); say('map saved:', os.path.exists(f'{OUT}/room.pgm'))
h = subprocess.run(['timeout', '5', 'python3', f'{HERE}/../robot_tests/here.py'], capture_output=True, text=True).stdout.strip().split('\n')[-1]; say('here.py:', h)
w.walk = True; w.near = w.near_moving = w.wall = 9.; w.log = w.log[-1:]
cmd = ['python3', '-u', f'{HERE}/../robot_tests/panel.py']
if ESP: a, b = pty.openpty(); tty.setraw(b); threading.Thread(target=esp32, args=(a, w), daemon=True).start(); cmd.append(os.ttyname(b))
panel = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=open(f'{OUT}/panel.log', 'w'), stderr=subprocess.STDOUT, text=True)
key = lambda c: (panel.stdin.write(c + '\n'), panel.stdin.flush())
time.sleep(4); t1 = time.monotonic()
run = subprocess.Popen(['ros2', 'run', 'rmitbot_navigation', 'deliver.py', *map(str, GOAL), '--ros-args', '-r', 'cmd_vel_navigation_unstamped:=/cmd_vel'], start_new_session=True, stdout=open(f'{OUT}/deliver.log', 'w'), stderr=subprocess.STDOUT)
done, at_goal, end = 0, None, time.monotonic() + 420
while run.poll() is None and time.monotonic() < end:
    time.sleep(.1)
    if len(w.steps) > done:
        x = w.steps[done][1]; done += 1; say('step:', x, '(robot really at %.2f %.2f %.0f)' % (*w.p[:2], math.degrees(math.remainder(w.p[2], 2 * math.pi))))
        if x == 'Raise tray': at_goal = w.p.copy()
        def later(x=x):
            if x in ('Load', 'Pick up'):
                until(lambda: x != 'Load' or w.h >= 1 or not ESP, 20); time.sleep(6 if x == 'Load' else 2); key('o'); time.sleep(3); key('c')
            if x == 'Badge': time.sleep(3); key('b')
        threading.Thread(target=later, daemon=True).start()
    if not ESP and open(f'{OUT}/panel.log').read().count('then type') > getattr(w, 'typed', 0): w.typed = getattr(w, 'typed', 0) + 1; time.sleep(2); key(open(f'{OUT}/panel.log').read().rsplit('then type ', 1)[1][0])
L = np.array([q for q in w.log]); k = 5; sp = np.hypot(L[:, 1], L[:, 2]); dt = L[k:, 0] - L[:-k, 0]; ac = np.hypot(L[k:, 1] - L[:-k, 1], L[k:, 2] - L[:-k, 2]) / np.maximum(dt, .08)
last = w.steps[-1][1] if w.steps else 'nothing'; say('END:', last, ', deliver.py ended with', run.poll(), 'after %.0f s' % (time.monotonic() - t1))
if at_goal is not None: print('at the door: %.0f cm and %.0f deg off' % (100 * math.dist(at_goal[:2], GOAL[:2]), abs(math.degrees(math.remainder(at_goal[2] - math.radians(GOAL[2]), 2 * math.pi)))))
print('back at the dock: %.0f cm and %.0f deg off' % (100 * math.hypot(*w.p[:2]), abs(math.degrees(math.remainder(w.p[2], 2 * math.pi)))))
print('people touched: %d. Closest: %.2f m, while the robot moved %.2f m. Closest to a wall or table %.2f m' % (w.hits, w.near, w.near_moving, w.wall))
print('top speed %.2f m/s, hardest push %.2f m/s2, fastest with the tray not down %.2f m/s, lift commands %s' % (sp.max(), ac.max(), getattr(w, 'fast_up', 0), ''.join(dict.fromkeys(w.said))))
ok = last == 'Delivered' and w.hits == 0 and w.wall > 0; print('PASS' if ok else 'FAIL')
for q in (run, panel): q.poll() is None and q.terminate()
if run.poll() is None: os.killpg(run.pid, 9)      # else it goes on driving in the next run
os._exit(0 if ok else 1)
