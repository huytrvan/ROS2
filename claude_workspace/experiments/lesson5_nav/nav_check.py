#!/usr/bin/env python3
"""Used by run.sh: Nav2 goals in ed3_room. Positions are Gazebo's true pose; speeds come from /odom_ekf.
TEST tour = two round trips past the wall end (how close does it pass?); events = key press, new box, boxed in."""
import math, sys, time, threading, xml.etree.ElementTree as ET
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import Twist, TwistStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
SDF, OUT, TEST = sys.argv[1:4]
HX, HY = 0.17, 0.18                       # half length / width of the robot over its wheels
boxes = []
for l in ET.parse(SDF).getroot().iter('link'):
    s = l.find('collision/geometry/box/size')
    if s is not None:
        x, y = map(float, l.findtext('pose').split()[:2]); sx, sy = map(float, s.text.split()[:2]); boxes.append((l.get('name'), x - sx/2, x + sx/2, y - sy/2, y + sy/2))
def clear(x, y, a, bs):                   # robot outline to the nearest box
    c, s = math.cos(a), math.sin(a); best = (9, '')
    for i in range(-4, 5):
        for u, v in ((HX, i*HY/4), (-HX, i*HY/4), (i*HX/4, HY), (i*HX/4, -HY)):
            px, py = x + c*u - s*v, y + s*u + c*v
            for n, x0, x1, y0, y1 in bs: best = min(best, (math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1)), n))
    return best
rclpy.init(); n = rclpy.create_node('lesson5_nav_check'); T = []; nav = []; out = []
def odom(m):
    p, q, v = m.pose.pose.position, m.pose.pose.orientation, m.twist.twist
    E[0] = (p.x, p.y, 2*math.atan2(q.z, q.w))
    if P: T.append((time.time(), *P[-1], v.linear.x, v.linear.y, v.angular.z)); drift.append(math.hypot(p.x - P[-1][0], p.y - P[-1][1]))
P = []; drift = []
def true_pose(m):
    for o in m.pose:
        if o.name == 'rmitbot': P.append((o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w))); del P[:-1]
gz = Gz(); gz.subscribe(Pose_V, '/world/ed3_room/pose/info', true_pose)
n.create_subscription(Odometry, '/odom_ekf', odom, 10)
n.create_subscription(Twist, '/cmd_vel_navigation_unstamped', lambda m: nav.append((time.time(), m.linear.x, m.linear.y, m.angular.z)), 10)
W = [(0, 0, 0)]; C = [(0, 0, 0)]; sim = [0]                # wheel odometry, command sent to the wheels, simulated time
def wheels(m): q = m.pose.pose; W[0] = (q.position.x, q.position.y, 2*math.atan2(q.orientation.z, q.orientation.w)); sim[0] = m.header.stamp.sec + m.header.stamp.nanosec*1e-9
n.create_subscription(Odometry, '/odom', wheels, 10)
n.create_subscription(TwistStamped, '/cmd_vel', lambda m: C.__setitem__(0, (m.twist.linear.x, m.twist.linear.y, m.twist.angular.z)), 10)
from tf2_ros import Buffer, TransformListener
from rclpy.time import Time
buf = Buffer(); tfl = TransformListener(buf, n); log = open(OUT + '/track.csv', 'w'); log.write('t,sim,true_x,true_y,true_a,ekf_x,ekf_y,ekf_a,wheel_x,wheel_y,wheel_a,map_x,map_y,map_a,cmd_x,cmd_y,cmd_w\n'); E = [(0, 0, 0)]
def track():
    if not P: return
    try: t = buf.lookup_transform('map', 'base_footprint', Time()).transform; mp = (t.translation.x, t.translation.y, 2*math.atan2(t.rotation.z, t.rotation.w))
    except Exception: mp = (0, 0, 0)
    log.write(f'{time.time():.2f},{sim[0]:.2f},' + ','.join(f'{v:.4f}' for v in (*P[-1], *E[0], *W[0], *mp, *C[0])) + '\n'); log.flush()
n.create_timer(0.1, track)
key = n.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10)
ac = ActionClient(n, NavigateToPose, 'navigate_to_pose'); gs = n.create_client(GetState, '/bt_navigator/get_state')
ex = SingleThreadedExecutor(); ex.add_node(n); threading.Thread(target=ex.spin, daemon=True).start()
def until(f, t):
    e = time.time() + t
    while time.time() < e:
        if f(): return True
        time.sleep(0.05)
    return False
def active():
    if not gs.wait_for_service(1.0): return False
    f = gs.call_async(GetState.Request()); return until(f.done, 3) and f.result().current_state.id == 3
if not until(active, 90): print('FAIL: Nav2 not active after 90 s'); sys.exit(1)
time.sleep(3)
NAMES = {4: 'SUCCEEDED', 5: 'CANCELED', 6: 'ABORTED'}
class Goal:
    def __init__(s, x, y, a=0.0):
        g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; p = g.pose.pose
        p.position.x, p.position.y, p.orientation.z, p.orientation.w = float(x), float(y), math.sin(a/2), math.cos(a/2)
        s.rec = 0; s.x, s.y, s.t0 = x, y, time.time()
        f = ac.send_goal_async(g, lambda m: setattr(s, 'rec', max(s.rec, m.feedback.number_of_recoveries))); until(f.done, 10); s.h = f.result(); s.r = s.h.get_result_async()
    def wait(s, t):
        if not until(s.r.done, t): s.h.cancel_goal_async(); until(s.r.done, 5); return 'stopped after %d s' % t
        return NAMES.get(s.r.result().status, '?')
def report(label, g, res, bs):
    w = [t for t in T if t[0] >= g.t0]; c = min((clear(*t[1:4], bs) for t in w), key=lambda v: v[0])
    print(f'{label}: {res} in {w[-1][0]-g.t0:.0f} s, ended {100*math.hypot(w[-1][1]-g.x, w[-1][2]-g.y):.0f} cm from the goal, {g.rec} recoveries, '
          f'closest to an obstacle {100*c[0]:.0f} cm ({c[1]}), top speed {max(math.hypot(t[4], t[5]) for t in w):.2f} m/s, turn {max(abs(t[6]) for t in w):.2f} rad/s', flush=True)
# 0. explore first, driving on the keyboard topic: Nav2 refuses a goal outside the map ("outside bounds")
wrap = lambda a: math.atan2(math.sin(a), math.cos(a))
for gx, gy in ([(0, 2.8), (3.0, 2.8), (3.0, 0.3)] if TEST == 'tour' else [(0, 2.9), (4.4, 2.9), (4.4, -3.5), (0, -3.5), (0, 0)]):
    e = time.time() + 40
    while time.time() < e:
        _, x, y, a = T[-1][:4]; d = math.hypot(gx - x, gy - y)
        if d < 0.1: break
        w = math.atan2(gy - y, gx - x) - a; h = wrap(w) if d > 0.3 else 0.0; v = min(0.5, 0.9*d) * max(0.0, math.cos(h)); m = TwistStamped()
        m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = v*math.cos(w), v*math.sin(w), max(-0.8, min(0.8, 1.5*h)); key.publish(m); time.sleep(0.03)
key.publish(TwistStamped()); time.sleep(7); print('explored by hand (keyboard topic)', flush=True)
if TEST == 'tour':
    for k in range(2):
        for lab, gx, gy in (('to the start', 0.0, 0.0), ('behind the wall', 3.0, 0.3)): g = Goal(gx, gy); report(lab, g, g.wait(80), boxes)
else:
  # 1. key press while driving
  g = Goal(3.0, 0.3); until(lambda: math.hypot(T[-1][4], T[-1][5]) > 0.3, 25)
  t0 = time.time(); m = TwistStamped(); m.header.frame_id = 'base_footprint'; m.twist.angular.z = 0.6
  while time.time() - t0 < 2.5: m.header.stamp = n.get_clock().now().to_msg(); key.publish(m); time.sleep(0.05)
  last = T[-1]; asked = [v for v in nav if t0 + 1 < v[0] < t0 + 2.5]
  print(f'key press during Nav2: after 2.5 s of "turn 0.6" the robot does {math.hypot(last[4], last[5]):.2f} m/s, {last[6]:.2f} rad/s; Nav2 was still sending {len(asked)} commands')
  report('goal after the key press', g, g.wait(60), boxes)
  # 2. a box dropped on the path
  g = Goal(0.0, 0.0, -math.pi/2); report('back to the start', g, g.wait(90), boxes)
  from gz.msgs10.entity_factory_pb2 import EntityFactory
  from gz.msgs10.boolean_pb2 import Boolean
  def drop(name, x, y, sx, sy):
      e = EntityFactory(); geo = f'<geometry><box><size>{sx} {sy} 0.35</size></box></geometry>'
      e.sdf = f'<sdf version="1.9"><model name="{name}"><static>true</static><pose>{x} {y} 0.175 0 0 0</pose><link name="l"><collision name="c">{geo}</collision><visual name="v">{geo}</visual></link></model></sdf>'
      ok = Gz().request('/world/ed3_room/create', e, EntityFactory, Boolean, 3000); boxes.append((name, x - sx/2, x + sx/2, y - sy/2, y + sy/2)); return ok
  g = Goal(0.0, -3.4, -math.pi/2); until(lambda: T[-1][2] < -0.6, 30); at = T[-1]
  ok = drop('box', at[1], at[2] - 1.2, 0.4, 0.4)
  print(f'box dropped 1.2 m ahead of the robot (at {at[1]:.2f}, {at[2]:.2f}, {math.hypot(at[4], at[5]):.2f} m/s): {ok[0]}')
  report('goal past the new box', g, g.wait(90), boxes)
  # 3. boxed in: no path exists, so the recoveries (clear, spin, wait, back up) must run and move the wheels
  g = Goal(0.0, 0.0); report('back to the start', g, g.wait(60), boxes); _, x, y = T[-1][:3]
  for i, (dx, dy, sx, sy) in enumerate([(0.85, 0, .1, 1.8), (-0.85, 0, .1, 1.8), (0, 0.85, 1.6, .1), (0, -0.85, 1.6, .1)]): drop(f'fence{i}', x + dx, y + dy, sx, sy)
  t0 = time.time(); m = TwistStamped(); m.header.frame_id = 'base_footprint'; m.twist.angular.z = 0.8   # look around first: the lidar does not see the 60 deg behind the robot
  while time.time() - t0 < 9: m.header.stamp = n.get_clock().now().to_msg(); key.publish(m); time.sleep(0.05)
  key.publish(TwistStamped()); time.sleep(3); k = len(nav); g = Goal(0.0, 2.8); res = g.wait(45); w = [t for t in T if t[0] > g.t0]
  turned = sum(abs(wrap(b[3]-a[3])) for a, b in zip(w, w[1:]))
  report('boxed in, goal outside', g, res, boxes); print(f'  recoveries turned the robot {math.degrees(turned):.0f} deg and moved it {sum(math.hypot(b[1]-a[1], b[2]-a[2]) for a, b in zip(w, w[1:])):.2f} m; {len(nav)-k} commands', flush=True)
print(f'/odom_ekf was at most {100*max(drift):.0f} cm from the true position')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(8, 7))
for nme, x0, x1, y0, y1 in boxes: ax.fill([x0, x1, x1, x0], [y0, y0, y1, y1], color={'box': 'tab:red'}.get(nme, '0.8' if nme.startswith('fence') else '0.5'))
ax.plot([t[1] for t in T], [t[2] for t in T], 'b-', lw=1); ax.set(aspect='equal', xlabel='x (m)', ylabel='y (m)', title='Lesson 5: Nav2 drives (red: box dropped on the path)'); ax.grid(alpha=.3); fig.savefig(OUT + '/path.png', dpi=100)
import os; sys.stdout.flush(); os._exit(0)
