#!/usr/bin/env python3
"""Used by run.sh accel: the largest acceleration the robot ever gets, with Nav2 and in the nastiest commands I could think of. Limit: 0.75 m/s2, no spikes.
Total acceleration at the robot's centre = change of speed + turning while driving (speed x turn rate). From the wheel speeds (/odom, over 0.1 s) and from Gazebo's own pose."""
import math, sys, time, threading
import rclpy
from rclpy.action import ActionClient
from rclpy.parameter import Parameter
from geometry_msgs.msg import TwistStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
LIMIT, OUT = 0.75, sys.argv[2]
rclpy.init(); n = rclpy.create_node('accel_check', parameter_overrides=[Parameter('use_sim_time', value=True)])
O, T, marks = [], [], []
def odom(m): v = m.twist.twist; O.append((m.header.stamp.sec + m.header.stamp.nanosec*1e-9, v.linear.x, v.linear.y, v.angular.z))
def pose(m):
    for o in m.pose:
        if o.name == 'rmitbot': T.append((m.header.stamp.sec + m.header.stamp.nsec*1e-9, o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w)))
gz = Gz(); gz.subscribe(Pose_V, '/world/ed3_room/pose/info', pose); n.create_subscription(Odometry, '/odom', odom, 50)
key = n.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10); ac = ActionClient(n, NavigateToPose, 'navigate_to_pose'); gs = n.create_client(GetState, '/bt_navigator/get_state')
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start(); now = lambda: n.get_clock().now().nanoseconds*1e-9
def until(f, t):
    e = time.time() + t
    while time.time() < e and not f(): time.sleep(.05)
    return f()
def active():
    if not gs.wait_for_service(1.0): return False
    f = gs.call_async(GetState.Request()); return until(f.done, 3) and f.result().current_state.id == 3
if not until(active, 90): print('FAIL: Nav2 not active after 90 s (F30), run again'); sys.stdout.flush(); import os; os._exit(1)
time.sleep(3)
def send(v, t):
    e = now() + t
    while now() < e:
        m = TwistStamped(); m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'; m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = map(float, v); key.publish(m); time.sleep(.03)
def part(name, f): t = now(); f(); marks.append((name, t, now()))
def goal(x, y, stop=None):
    g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; g.pose.pose.position.x, g.pose.pose.position.y, g.pose.pose.orientation.w = x, y, 1.0
    f = ac.send_goal_async(g); until(f.done, 10); r = f.result().get_result_async()
    if stop: time.sleep(6); stop(f.result())
    until(r.done, 60); time.sleep(2.5); print(f'  goal {x} {y}: status {r.result().status if r.done() else "too slow"} (4 = arrived)', flush=True)
part('Nav2 round the wall and back', lambda: (goal(3.0, .3), goal(0.0, 0.0), goal(3.0, .3)))
part('Nav2, goal cancelled while driving', lambda: goal(0.0, 0.0, lambda h: h.cancel_goal_async()))
part('Nav2, a key press takes over (full speed sideways)', lambda: goal(3.0, .3, lambda h: (send((0, .5, 0), 1), h.cancel_goal_async())))
goal(-1.2, -0.8)     # open floor for the rest
part('commands: forward, then at once backward', lambda: (send((.5, 0, 0), 1.5), send((-.5, 0, 0), 2), send((0, 0, 0), 2)))
part('commands: diagonal, then at once the other way', lambda: (send((.5, .5, 0), 1.5), send((-.5, -.5, 0), 2), send((0, 0, 0), 2)))
part('commands: full speed and full turn (1.5 rad/s)', lambda: (send((.5, 0, 1.5), 5), send((0, 0, 0), 2)))
part('commands stop coming at full speed', lambda: (send((-.5, 0, 0), 1.5), time.sleep(3)))
def peak(D, dt, f, t0, t1):
    best = (0, 0); j = 0
    for i, a in enumerate(D):
        if a[0] < t0 or a[0] > t1: continue
        while j < len(D) - 1 and D[j][0] < a[0] + dt: j += 1
        b = D[j]
        if b[0] - a[0] > .5*dt: best = max(best, (f(a, b), a[0]))
    return best[0]
def wheel(a, b): h = b[0]-a[0]; vx, vy, w = ((p + q)/2 for p, q in zip(a[1:], b[1:])); return math.hypot((b[1]-a[1])/h - w*vy, (b[2]-a[2])/h + w*vx)
Q = [(a[0], (c[1]-a[1])/(c[0]-a[0]), (c[2]-a[2])/(c[0]-a[0])) for a, c in zip(T, T[8:]) if c[0] - a[0] > .01]
true = lambda a, b: math.hypot(b[1]-a[1], b[2]-a[2])/(b[0]-a[0])
bad = 0; print(f'{"largest acceleration, m/s2 (limit 0.75)":52s} wheels  Gazebo  speed x turn')
for name, t0, t1 in marks:
    w, g, c = peak(O, .1, wheel, t0, t1), peak(Q, .1, true, t0, t1), max(math.hypot(o[1], o[2])*abs(o[3]) for o in O if t0 <= o[0] <= t1); bad += w > LIMIT
    print(f'{name:52s} {w:6.2f}  {g:6.2f}  {c:6.2f}   {"over" if w > LIMIT else "ok"}')
print('PASS' if not bad else f'FAIL: {bad} of {len(marks)} over {LIMIT}')
with open(OUT + '/odom.csv', 'w') as f: f.write('t,vx,vy,w\n' + ''.join('%.3f,%.4f,%.4f,%.4f\n' % o for o in O))
sys.stdout.flush(); import os; os._exit(0)
