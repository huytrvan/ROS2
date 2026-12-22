#!/usr/bin/env python3
"""Used by run.sh: scan check at the start point (lift down and up), drive a loop, save the map, compare with the world."""
import math, os, subprocess, sys, time, xml.etree.ElementTree as ET
import rclpy, yaml
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import OccupancyGrid, Odometry
from sensor_msgs.msg import JointState, LaserScan
from std_msgs.msg import Float64
from tf2_ros import Buffer, TransformListener
SDF, OUT = sys.argv[1:3]
LASER_X = 0.12
boxes = []
for l in ET.parse(SDF).getroot().iter('link'):
    s = l.find('collision/geometry/box/size')
    if s is not None:
        x, y = map(float, l.findtext('pose').split()[:2]); sx, sy = map(float, s.text.split()[:2])
        boxes.append((l.get('name'), x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2))
def ray(px, py, a):
    best, c, s = math.inf, math.cos(a), math.sin(a)
    for _, x0, x1, y0, y1 in boxes:
        t0, t1 = 0.0, math.inf
        for p, d, lo, hi in ((px, c, x0, x1), (py, s, y0, y1)):
            if abs(d) < 1e-9:
                if not lo <= p <= hi: t0 = math.inf
            else:
                a_, b_ = sorted(((lo - p) / d, (hi - p) / d)); t0, t1 = max(t0, a_), min(t1, b_)
        if t0 <= t1: best = min(best, t0)
    return best
rclpy.init(); n = rclpy.create_node('lesson4_map_check'); S = {}
n.create_subscription(LaserScan, '/scan', lambda m: S.__setitem__('scan', m), qos_profile_sensor_data)
n.create_subscription(Odometry, '/odom_ekf', lambda m: S.__setitem__('odom', m), 10)
n.create_subscription(JointState, '/joint_states', lambda m: S.__setitem__('js', m), 10)
n.create_subscription(OccupancyGrid, '/map', lambda m: S.setdefault('maps', []).append(m), QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
cmd = n.create_publisher(TwistStamped, '/cmd_vel', 10); lift = n.create_publisher(Float64, '/lift_goal', 10)
buf = Buffer(); TransformListener(buf, n)
def spin(t):
    e = time.time() + t
    while time.time() < e: rclpy.spin_once(n, timeout_sec=0.05)
def wait(k, t=60):
    e = time.time() + t
    while k not in S and time.time() < e: rclpy.spin_once(n, timeout_sec=0.1)
    if k not in S: print(f'FAIL: no {k} after {t} s (see the logs in {OUT})'); sys.exit(1)
for k in ('scan', 'js', 'odom', 'maps'): wait(k)
e = time.time() + 40                                             # controller active = it listens to /cmd_vel
while cmd.get_subscription_count() < 1 and time.time() < e: spin(0.2)
spin(3)
def pose():
    p = S['odom'].pose.pose; q = p.orientation
    return p.position.x, p.position.y, 2 * math.atan2(q.z, q.w)
def height(): return S['js'].position[S['js'].name.index('lift_carriage_joint')]
def scan_check(label):
    m, (x, y, a) = S['scan'], pose(); lx, ly = x + LASER_X * math.cos(a), y + LASER_X * math.sin(a); err, odd = [], []
    for i, r in enumerate(m.ranges):
        b = m.angle_min + i * m.angle_increment; t = ray(lx, ly, a + b)
        if t > m.range_max: t = math.inf
        if math.isfinite(r) and math.isfinite(t) and abs(r - t) < 0.10: err.append(abs(r - t))
        elif math.isfinite(r) or math.isfinite(t): odd.append((round(math.degrees(b)), round(r, 2), round(t, 2)))
    err.sort()
    print(f'scan, {label}: {len(err)} beams on the walls/furniture, median error {err[len(err)//2]*1000:.0f} mm; '
          f'{len(odd)} beams differ (box edges): {odd[:6]}; nearest hit {min(r for r in m.ranges if math.isfinite(r)):.2f} m')
scan_check(f'lift at {height():.2f} m')
lift.publish(Float64(data=0.15)); spin(9); scan_check(f'lift at {height():.2f} m')
lift.publish(Float64(data=0.0))
cells = lambda m: sum(v >= 0 for v in m.data)
first = cells(S['maps'][-1]); t0 = time.time()
wrap = lambda a: math.atan2(math.sin(a), math.cos(a))
for gx, gy in [(0, 2.9), (4.6, 2.9), (4.6, -3.7), (0, -3.7), (0, 0)]:
    e = time.time() + 40
    while time.time() < e:
        rclpy.spin_once(n, timeout_sec=0.02); x, y, a = pose(); dx, dy = gx - x, gy - y; d = math.hypot(dx, dy)
        if d < 0.08: break
        dy_ = wrap(math.atan2(dy, dx) - a) if d > 0.3 else 0.0
        v = min(0.5, 0.9 * d) * max(0.0, math.cos(dy_)) ; c = TwistStamped(); c.header.stamp = n.get_clock().now().to_msg()
        c.header.frame_id = 'base_link'; w = math.atan2(dy, dx) - a
        c.twist.linear.x, c.twist.linear.y, c.twist.angular.z = v * math.cos(w), v * math.sin(w), max(-0.8, min(0.8, 1.5 * dy_)); cmd.publish(c)
    else: print(f'did not reach ({gx}, {gy}): at ({x:.2f}, {y:.2f})')
cmd.publish(TwistStamped()); spin(7)
scan_check('after the loop')
try:
    t = buf.lookup_transform('map', 'odom', rclpy.time.Time()).transform; yaw = 2 * math.atan2(t.rotation.z, t.rotation.w)
    print(f'map -> odom after the loop: {math.hypot(t.translation.x, t.translation.y)*100:.1f} cm, {math.degrees(yaw):.2f} deg')
except Exception as ex: print('FAIL: no map -> odom', ex)
print(f'loop {time.time()-t0:.0f} s, map known cells {first} -> {cells(S["maps"][-1])}, {len(S["maps"])} updates')
p = os.path.join(OUT, 'ed3_room_map')
r = subprocess.run(['ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', p], capture_output=True, text=True, timeout=60)
open(os.path.join(OUT, 'map_saver.log'), 'w').write(r.stdout + r.stderr)
if not os.path.exists(p + '.yaml'): print('FAIL: map not saved'); sys.exit(1)
m = yaml.safe_load(open(p + '.yaml')); res, (ox, oy) = m['resolution'], m['origin'][:2]
from PIL import Image
im = Image.open(p + '.pgm'); W, H = im.size; px = im.load()
occ = [(ox + (i + .5) * res, oy + (H - j - .5) * res) for i in range(W) for j in range(H) if px[i, j] < 90]
def dist(x, y, b): # to the outline of a box
    _, x0, x1, y0, y1 = b; ex, ey = max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)
    return math.hypot(ex, ey) if ex or ey else min(x - x0, x1 - x, y - y0, y1 - y)
d = sorted(min(dist(x, y, b) for b in boxes) for x, y in occ)
print(f'saved map {W} x {H} cells of {res} m; {len(d)} wall cells: median {d[len(d)//2]*100:.1f} cm, 95% {d[int(.95*len(d))]*100:.1f} cm, max {d[-1]*100:.1f} cm from the real outline')
for b in boxes:
    _, x0, x1, y0, y1 = b; per = []; k = 0.05
    for i in range(int((x1 - x0) / k) + 1): per += [(x0 + i * k, y0), (x0 + i * k, y1)]
    for i in range(int((y1 - y0) / k) + 1): per += [(x0, y0 + i * k), (x1, y0 + i * k)]
    print(f'  {b[0]:15s} {100*sum(any(math.hypot(x-u, y-v) <= .1 for u, v in occ) for x, y in per)/len(per):3.0f}% of its outline is in the map')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(8, 7)); ax.imshow(im, cmap='gray', extent=[ox, ox + W * res, oy, oy + H * res])
for name, x0, x1, y0, y1 in boxes: ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], 'r-', lw=.8)
ax.set(xlabel='x (m)', ylabel='y (m)', title='Lesson 4: saved SLAM map, real outlines in red'); fig.savefig(os.path.join(OUT, 'map.png'), dpi=110)
