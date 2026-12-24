#!/usr/bin/env python3
"""Quick test of give_way.py without Gazebo: a robot drives along a corridor, a person walks towards it. Many random meetings.   python3 try_give_way.py [how many]"""
import math, random, sys, numpy as np, rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
import give_way
sys.path.insert(0, __file__.rsplit('/', 1)[0] + '/../random_ward'); import walk      # how people walk
rclpy.init(); n = give_way.GiveWay(); n.timers.__next__().cancel(); clock = [0.0]; n.now = lambda: clock[0]; out, words = [None], []
n.cmd.publish = lambda m: out.__setitem__(0, (clock[0], m.twist.linear.x, m.twist.angular.z)); n.say.publish = lambda m: words.append(m.data); logs = []; n.get_logger().set_level(50)
class Log:
    def info(self, t): logs.append((clock[0], t))
n.get_logger = lambda: Log()
def scan(x, y, a, boxes, person):         # 300 deg, 301 beams, 1 cm noise
    lx, ly = x + .12*math.cos(a), y + .12*math.sin(a); b = np.radians(np.arange(-150, 151)) + a; c, s = np.cos(b), np.sin(b); best = np.full(301, np.inf)
    with np.errstate(all='ignore'):
        for x0, x1, y0, y1 in boxes:
            t1, t2, t3, t4 = (x0 - lx)/c, (x1 - lx)/c, (y0 - ly)/s, (y1 - ly)/s; lo, hi = np.maximum(np.minimum(t1, t2), np.minimum(t3, t4)), np.minimum(np.maximum(t1, t2), np.maximum(t3, t4)); best = np.where((hi >= lo) & (lo > 0), np.minimum(best, lo), best)
        if person: dx, dy = person[0] - lx, person[1] - ly; p = dx*c + dy*s; q = dx*dx + dy*dy - p*p; best = np.where((q < .0625) & (p > 0), np.minimum(best, p - np.sqrt(np.maximum(0, .0625 - q))), best)
    m = LaserScan(); m.angle_min, m.angle_increment = -math.radians(150), math.radians(1); best = best + np.random.normal(0, .01, 301); m.ranges = [float(v) if v < 12 else math.inf for v in best]; return m
def meet(r, person=True, turn=False):
    W = r.choice((2.4, 2.4, 1.8)); boxes = [(-9, 30, -.1, 0), (-9, 30, W, W + .1)] + [(4 + .55*i, 4.4 + .55*i, .1, .6) for i in range(r.randint(0, 6))]; x, y, a, v, w = 0, W/2 + r.uniform(-.2, .3), 0., .45, 0.
    px, py, pv, phone = r.uniform(6, 9), W/2 + r.uniform(-.4, .4), r.choice((r.uniform(.4, 1.85), r.uniform(.4, 1.85), r.uniform(.4, 1.85), r.uniform(2.5, 3.0))), r.random() < .2; ux, uy, last, goal = -pv, 0., None, W/2 + r.uniform(-.4, .4); n.tracks.clear(); n.points = []; n.job = None; out[0] = None; logs.clear(); clock[0] += 100; t0 = clock[0]; worst = drove = 9; hit = 0; paused = 0
    n.told = -1e9; moved = 0
    while clock[0] - t0 < 30 and x < 14 and px > x - 2:
        clock[0] += .05; k = round((clock[0] - t0)/.05); m = Odometry(); m.pose.pose.position.x, m.pose.pose.position.y = x, y; m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(a/2), math.cos(a/2); m.twist.twist.linear.x = v; n.odom(m); q = Twist(); q.linear.x = .5; n.nav(q)
        if k % 3 == 0: n.scan(scan(x, y, a, boxes, (px, py) if person else None))
        n.step()
        if out[0] and clock[0] - out[0][0] < .1: tv, tw = out[0][1:]
        else: tv, tw = .45, max(-1, min(1, 1.5*(-a + max(-.6, min(.6, 1.2*(W/2 - y)))))) + (.5*math.sin(k*.05) if turn else 0)      # stands for Nav2: back to the middle
        lim = n.allowed(1.0, 0.0) if n.points else 9; tv = min(tv, lim)      # guard()
        v += max(-.025, min(.025, tv - v)); w += max(-.05, min(.05, max(-.2/max(abs(v), .01), min(.2/max(abs(v), .01), tw)) - w)); a += w*.05; x += v*math.cos(a)*.05; y += v*math.sin(a)*.05
        if person:
            seen = math.hypot(px - x, py - y) < (walk.PHONE if phone and pv < 1.4 else walk.SIGHT)
            if k % 2 == 0: ux, uy, last = walk.step(px, py, (ux, uy), (-4, goal), pv, np.array(boxes, float), .3, [], (x, y, v*math.cos(a), v*math.sin(a)) if seen else None, last=last)
            px += ux*.05; py += uy*.05
            c, s = math.cos(a), math.sin(a); u, z = c*(px - x) + s*(py - y), -s*(px - x) + c*(py - y); gap = math.hypot(max(abs(u) - .18, 0), max(abs(z) - .205, 0)) - .25; worst = min(worst, gap); drove = min(drove, gap) if v > .05 else drove
        c, s = abs(math.cos(a)), abs(math.sin(a)); wall = min(y, W - y) - (.18*s + .205*c); moved = max(moved, clock[0] - t0); hit = min(hit, wall)
    return worst, hit, moved, list(logs), W, pv, drove
N = int(sys.argv[1]) if len(sys.argv) > 1 else 200; r = random.Random(1); R = [meet(r) for _ in range(N)]
gave = [q for q in R if q[3]]; print(f'{N} meetings: made way in {len(gave)}, touched {sum(q[0] <= 0 for q in R)}, wall touched {sum(q[1] < 0 for q in R)}, smallest gap {min(q[0] for q in R)*100:.0f} cm, middle {sorted(q[0] for q in R)[N//2]*100:.0f} cm; while the robot drives (over 0.05 m/s): smallest {min(q[6] for q in R)*100:.0f} cm, closer than 20 cm in {sum(q[6] < .2 for q in R)}')
for q in R[:4] + [q for q in R if q[0] < .03 or q[1] < 0][:9]: print(f'  corridor {q[4]} m, person {q[5]:.1f} m/s, gap {q[0]*100:.0f} cm:', '; '.join(t for _, t in q[3]))
A = [meet(r, person=False, turn=k % 2) for k in range(N//2)]; print(f'{N//2} drives without anybody: false alarms {sum(len(q[3])//2 for q in A)}'); [print('  ', t) for q in A for _, t in q[3][:2]][:0]
