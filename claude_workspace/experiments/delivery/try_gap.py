#!/usr/bin/env python3
"""Does the robot get through a gap beside a box? decide.py without Gazebo, about 20 s. The route cuts the corner, as Nav2 did.
python3 try_gap.py [module]      Box of person size (0.4 m) or long (1.2 m), gap 70 to 110 cm, route 0 to 12 cm off the middle, 8 starts each."""
import importlib, math, os, sys, multiprocessing as mp
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
from try_decide import scan
WIDTHS = 70, 75, 78, 85, 95, 110
def drive(n, clock, out, G, long_, seed):
    import numpy as np; from geometry_msgs.msg import Twist, TwistStamped; from nav_msgs.msg import Odometry; from sensor_msgs.msg import LaserScan
    g = np.random.default_rng(seed); L = 1.2 if long_ else .4; other = g.random() < .5      # both sides of the gap: a wall, and the box
    boxes = [(-3, 9, -.1, 0), (-3, 9, 2.4, 2.5), (2.0, 2.0 + L, G, 2.4 if other else G + .4)]; mid, off = G/2, g.uniform(-.12, .12)
    x, y, a, v, vs, w = 0., g.uniform(.5, 1.6), g.uniform(-.2, .2), 0., 0., 0.; clock[0] += 100; out[0] = (0., 0., 0.); wall = 9.
    n.tracks, n.cells, n.back, n.told, n.move, n.job, n.lidar = [], {}, 0., -1e9, 1, None, (.12, 0., 0.); n.points = np.zeros((0, 2)); n.route = lambda: 0.
    if hasattr(n, 'side'): n.side = 1
    for k in range(1200):
        clock[0] += .05; m = Odometry(); m.pose.pose.position.x, m.pose.pose.position.y = x, y; m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(a/2), math.cos(a/2); n.odom(m); q = Twist(); q.linear.x = .3; n.nav(q)
        if k % 3 == 0: s = LaserScan(); s.angle_min, s.angle_increment, s.ranges = -math.radians(150), math.radians(1), scan(np, g, x, y, a, boxes, []); n.scan(s)
        aim = math.atan2(mid + off - y, max(.5, 1.7 - x)) if x < 2 + L else 0.      # Nav2's stand-in: straight to its point in the gap, it does not look at the box
        c = TwistStamped(); c.twist.linear.x, c.twist.linear.y, c.twist.angular.z = .3*math.cos(aim - a), .3*math.sin(aim - a), max(-.6, min(.6, 1.5*(aim*.3 - a))); n.guard(c)
        tv, ts, tw = out[0]; dv, ds = tv - v, ts - vs; f = min(1, .025/max(math.hypot(dv, ds), 1e-9)); v += f*dv; vs += f*ds; w += max(-.05, min(.05, tw - w)); a += w*.05; x += (v*math.cos(a) - vs*math.sin(a))*.05; y += (v*math.sin(a) + vs*math.cos(a))*.05; co, si = math.cos(a), math.sin(a)
        for i in range(-1, 2):
            for j in range(-1, 2): px, py = x + .195*i*co - .205*j*si, y + .195*i*si + .205*j*co; wall = min(wall, *[math.hypot(max(b[0] - px, 0, px - b[1]), max(b[2] - py, 0, py - b[3])) for b in boxes])
        if x > 2 + L + .4: return G, long_, k*.05, wall
    return G, long_, None, wall
def work(job):
    name, G, long_ = job; os.environ['ROS_DOMAIN_ID'] = str(60 + WIDTHS.index(G)*2 + long_); import rclpy; M = importlib.import_module(name); rclpy.ok() or rclpy.init(); clock, out = [0.], [None]; n = M.Decide(); n.get_logger().set_level(50); n.now = lambda: clock[0]
    n.safe.publish = lambda m: out.__setitem__(0, (m.twist.linear.x, m.twist.linear.y, m.twist.angular.z)); n.cmd.publish = n.say.publish = n.things.publish = lambda m: None
    return [drive(n, clock, out, G/100, long_, s) for s in range(8)]
if __name__ == '__main__':
    name = (sys.argv[1:] or ['decide'])[0]
    with mp.get_context('spawn').Pool(2) as p: R = p.map(work, [(name, G, l) for G in WIDTHS for l in (0, 1)], 1)
    for q in R: t = sorted(r[2] or 99 for r in q); print(f"{name}: gap {q[0][0]*100:3.0f} cm, {'long' if q[0][1] else 'small'} box: through {sum(r[2] is not None for r in q)} of 8, middle {t[4]:3.0f} s, closest {min(r[3] for r in q)*100:4.1f} cm")
