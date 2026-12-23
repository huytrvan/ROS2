#!/usr/bin/env python3
"""Used by run.sh: drives over one strip at several speeds, lift low and at the top. How hard is the shock, does the robot tip, get stuck, or see the floor as a wall?"""
import math, sys, time, threading
import rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, JointState
from std_msgs.msg import Float64
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
H, OUT = float(sys.argv[1]), sys.argv[2]; SIDE = len(sys.argv) > 3 and sys.argv[3] == 'side'     # side: crosses the strip sideways (strafing)
rclpy.init(); n = rclpy.create_node('bump_check', parameter_overrides=[rclpy.parameter.Parameter('use_sim_time', value=True)])
P, I, J, W = [], [], {}, [0.0]          # W: distance the wheels count
def pose(m):
    for o in m.pose:
        if o.name == 'rmitbot': q = o.orientation; P.append((m.header.stamp.sec + m.header.stamp.nsec*1e-9, o.position.x, o.position.y, o.position.z, 2*math.atan2(q.z, q.w), math.asin(max(-1, min(1, 2*(q.w*q.y - q.z*q.x)))), math.atan2(2*(q.w*q.x + q.y*q.z), 1 - 2*(q.x*q.x + q.y*q.y))))
tw = [None]
def count(m):                                        # adds up what the wheels say, so sliding wheels show
    t = m.header.stamp.sec + m.header.stamp.nanosec*1e-9; v = m.twist.twist.linear
    if tw[0]: W.append(W[-1] + abs(v.y if SIDE else v.x)*(t - tw[0]))
    tw[0] = t
def imu(m): a = m.linear_acceleration; I.append((m.header.stamp.sec + m.header.stamp.nanosec*1e-9, a.x, a.y, a.z - 9.81))
gz = Gz(); gz.subscribe(Pose_V, '/world/bump/pose/info', pose); n.create_subscription(Imu, '/imu', imu, 100); n.create_subscription(Odometry, '/odom', count, 50); n.create_subscription(JointState, '/joint_states', lambda m: J.update(zip(m.name, m.position)), 10)
pub = n.create_publisher(TwistStamped, '/cmd_vel', 10); lift = n.create_publisher(Float64, '/lift_goal', 10)
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start(); now = lambda: n.get_clock().now().nanoseconds*1e-9
def send(v, w=0.0): m = TwistStamped(); m.header.stamp = n.get_clock().now().to_msg(); m.header.frame_id = 'base_footprint'; m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = (0.0, -float(v), float(w)) if SIDE else (float(v), 0.0, float(w)); pub.publish(m)
e = time.time() + 40
while time.time() < e and not (P and I and 'lift_carriage_joint' in J and pub.get_subscription_count()): time.sleep(.2)
time.sleep(4); say = lambda t: print(t, flush=True)
def drive(v, to):                                   # straight along x, holds its heading; gives up when it does not get there
    t0 = now(); limit = 4 + 2*abs(to - P[-1][1])/abs(v)
    while (to - P[-1][1])*v > 0 and now() - t0 < limit: send(v, max(-.5, min(.5, -2*(P[-1][4] - 1.5708) if SIDE else -2*P[-1][4] - 1.5*P[-1][2]*(1 if v > 0 else -1)))); time.sleep(.02)
    end = now(); reached = (to - P[-1][1])*v <= 0
    while now() - end < 1.6: send(0); time.sleep(.02)
    return t0, end, reached
def shock(T, k, dt=.1):                              # largest change of speed over dt, from Gazebo's true path (the IMU only catches single moments of a hard contact)
    V = []; j = 0
    for i, a in enumerate(T):                       # speed over 0.03 s
        while j < len(T) - 1 and T[j][0] < a[0] + .03: j += 1
        if T[j][0] > a[0] + .02: V.append(((a[0] + T[j][0])/2, *[(T[j][c] - a[c])/(T[j][0] - a[0]) for c in k]))
    best = 0; j = 0
    for a in V:
        while j < len(V) - 1 and V[j][0] < a[0] + dt: j += 1
        if V[j][0] > a[0] + .8*dt: best = max(best, math.hypot(*[(q - p)/(V[j][0] - a[0]) for p, q in zip(a[1:], V[j][1:])]))
    return best
say(f'strip {H*1000:.1f} mm. Shock = change of speed over 0.1 s, m/s2\nlift   speed   along the floor   up/down   largest tilt   body lifted by   wheels count   really drove   over it')
for name, height in (('low', 0.0), ('top', 0.5)):
    if height:
        lift.publish(Float64(data=height)); e = time.time() + 60
        while J['lift_carriage_joint'] < height - .01 and time.time() < e: time.sleep(.2)
        time.sleep(1)
    for v in (.1, .15, .2, .3, .5):
        side = 1 if P[-1][1] < 0 else -1; w0, x0 = W[-1], P[-1][1]; t0, t1, ok = drive(v*side, .65*side); T = [p for p in P if t0 < p[0] < t1 and abs(p[1]) < .3]; z = P[0][3]
        say(f'{name:5s} {v:5.2f} {shock(T, (1, 2)):12.2f} {shock(T, (3,)):13.2f} {math.degrees(max(math.hypot(p[5], p[6]) for p in T)):11.1f} deg {(max(p[3] for p in T) - z)*1000:15.0f} mm {abs(W[-1] - w0):6.2f} m {abs(P[-1][1] - x0):10.2f} m        {"yes" if ok else "STUCK"}')
        if not ok: drive(.5*side, .65*side)          # with a push of full speed, so that the next test can start
import os; open(OUT + '/imu.csv', 'w').write('t,x,y,z\n' + ''.join('%.4f,%.3f,%.3f,%.3f\n' % i for i in I)); os._exit(0)
