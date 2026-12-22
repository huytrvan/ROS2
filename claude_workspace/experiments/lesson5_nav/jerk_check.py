#!/usr/bin/env python3
"""Used by run.sh jerk: does the robot jerk while Nav2 drives and replans? Records everything against simulated time:
cmd.csv (what Nav2 asks), odom.csv (wheel speeds), true.csv (Gazebo's own pose), plan.csv (each new path), part.csv (what was going on).
jerk_plot.py turns these into numbers and a picture. The drives by hand on the same route are the comparison."""
import math, sys, time, threading
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from geometry_msgs.msg import Twist, TwistStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry, Path
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
OUT = sys.argv[2]
rclpy.init(); n = rclpy.create_node('lesson5_jerk_check', parameter_overrides=[Parameter('use_sim_time', value=True)])
F = {}
def rec(name, head, row):
    if name not in F: F[name] = open(f'{OUT}/{name}.csv', 'w'); F[name].write(head + '\n')
    F[name].write(','.join(f'{v:.5f}' if isinstance(v, float) else str(v) for v in row) + '\n')
now = lambda: n.get_clock().now().nanoseconds*1e-9
yaw = lambda q: 2*math.atan2(q.z, q.w)
wrap = lambda a: math.atan2(math.sin(a), math.cos(a))
P = [None]; V = [0.0]
def true_pose(m):
    for o in m.pose:
        if o.name == 'rmitbot': P[0] = (o.position.x, o.position.y, yaw(o.orientation)); rec('true', 't,x,y,a', (m.header.stamp.sec + m.header.stamp.nsec*1e-9, *P[0]))
def odom(m):
    v = m.twist.twist; V[0] = math.hypot(v.linear.x, v.linear.y); rec('odom', 't,vx,vy,w', (m.header.stamp.sec + m.header.stamp.nanosec*1e-9, v.linear.x, v.linear.y, v.angular.z))
def plan(m):
    if not m.poses: return
    pts = [(p.pose.position.x, p.pose.position.y) for p in m.poses]; s = 0; q = pts[-1]
    for a, b in zip(pts, pts[1:]):
        s += math.hypot(b[0]-a[0], b[1]-a[1])
        if s > 0.5: q = b; break
    rec('plan', 't,x0,y0,dir05,length', (now(), *pts[0], math.atan2(q[1]-pts[0][1], q[0]-pts[0][0]), sum(math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(pts, pts[1:]))))
gz = Gz(); gz.subscribe(Pose_V, '/world/ed3_room/pose/info', true_pose)
n.create_subscription(Odometry, '/odom', odom, 50)
n.create_subscription(Path, '/plan', plan, 10)
n.create_subscription(Twist, '/cmd_vel_navigation_unstamped', lambda m: rec('cmd', 't,vx,vy,w', (now(), m.linear.x, m.linear.y, m.angular.z)), 50)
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
def hand(gx, gy):
    t0 = now(); e = time.time() + 40
    while time.time() < e:
        x, y, a = P[0]; d = math.hypot(gx - x, gy - y)
        if d < 0.1: break
        w = math.atan2(gy - y, gx - x) - a; h = wrap(w) if d > 0.3 else 0.0; v = min(0.5, 0.9*d) * max(0.0, math.cos(h)); m = TwistStamped()
        m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = v*math.cos(w), v*math.sin(w), max(-0.8, min(0.8, 1.5*h)); key.publish(m); time.sleep(0.03)
    key.publish(TwistStamped()); time.sleep(3); rec('part', 'kind,t0,t1,goal,result', ('hand', t0, now(), f'{gx} {gy}', 'ok'))
for g in ((0, 2.8), (3.0, 2.8), (3.0, 0.3)): hand(*g)
time.sleep(5); print('driven by hand (keyboard topic)', flush=True)
for gx, gy in ((0.0, 0.0), (3.0, 0.3)) * 2:
    g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; g.pose.pose.position.x, g.pose.pose.position.y, g.pose.pose.orientation.w = gx, gy, 1.0
    t0 = now(); f = ac.send_goal_async(g); until(f.done, 10); r = f.result().get_result_async(); ok = until(r.done, 80)
    if not ok: f.result().cancel_goal_async()
    res = {4: 'SUCCEEDED', 5: 'CANCELED', 6: 'ABORTED'}.get(r.result().status, '?') if ok else 'stopped after 80 s'
    time.sleep(2); rec('part', 'kind,t0,t1,goal,result', ('nav2', t0, now(), f'{gx} {gy}', res)); print(f'goal {gx} {gy}: {res} in {now()-t0-2:.0f} s', flush=True)
for f in F.values(): f.flush()
import os, subprocess; sys.stdout.flush(); subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'jerk_plot.py'), OUT]); os._exit(0)
