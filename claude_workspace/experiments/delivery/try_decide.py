#!/usr/bin/env python3
"""Quick test of decide.py without Gazebo: the robot drives along a corridor and meets people, 200 random meetings in about a minute.
python3 try_decide.py [how many] [first number of the random series] [module]        Kinds: towards, across, overtaking, two people, narrow place."""
import importlib, math, os, random, sys, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../random_ward')
KINDS = 'towards', 'across', 'overtaking', 'two', 'narrow'
LEGS = os.environ.get('LEGS') == '1'             # the real lidar is 15 cm high: two legs (6 cm radius, stride 50 cm) instead of a round body, and 8 % of the beams lost
def legs(p):
    vx, vy = (p[5], p[6]) if len(p) > 6 else (0., 0.); v = math.hypot(vx, vy); ux, uy = (vx/v, vy/v) if v > .05 else (1., 0.); s = .25*math.sin(2*math.pi*(p[0]*ux + p[1]*uy)/1.3)*(v > .05)
    return [(p[0] + k*(s*ux - .1*uy), p[1] + k*(s*uy + .1*ux)) for k in (1, -1)]
def scan(np, r, x, y, a, boxes, people):          # 300 deg, 301 beams, 1 cm noise. With LEGS 601 beams, as the real one
    if LEGS: people, R = [q for p in people for q in legs(p)], .0036; n = 601
    else: R = .0625; n = 301
    lx, ly = x + .12*math.cos(a), y + .12*math.sin(a); b = np.radians(np.linspace(-150, 150, n)) + a; c, s = np.cos(b), np.sin(b); best = np.full(n, np.inf)
    with np.errstate(all='ignore'):
        for x0, x1, y0, y1 in boxes:
            t1, t2, t3, t4 = (x0 - lx)/c, (x1 - lx)/c, (y0 - ly)/s, (y1 - ly)/s; lo, hi = np.maximum(np.minimum(t1, t2), np.minimum(t3, t4)), np.minimum(np.maximum(t1, t2), np.maximum(t3, t4)); best = np.where((hi >= lo) & (lo > 0), np.minimum(best, lo), best)
        for q in people: dx, dy = q[0] - lx, q[1] - ly; p = dx*c + dy*s; k = dx*dx + dy*dy - p*p; best = np.where((k < R) & (p > 0), np.minimum(best, p - np.sqrt(np.maximum(0, R - k))), best)
    if LEGS: best[r.random(n) < .08] = np.inf
    return [float(v) if v < 12 else math.inf for v in best + r.normal(0, .01, n)]
def meet(kind, seed, n, clock, out, walk, empty=False):
    import numpy as np; from geometry_msgs.msg import Twist, TwistStamped; from nav_msgs.msg import Odometry; from sensor_msgs.msg import LaserScan
    r = random.Random(f'{kind}{seed}'); g = np.random.default_rng(seed); W = 1.4 if kind == 'narrow' else r.choice((2.4, 2.4, 1.8)); boxes = [(-9, 30, -.1, 0), (-9, 30, W, W + .1)]
    if kind == 'narrow': w = r.uniform(1.8, 2.6); a = r.uniform(1, 3); l = r.uniform(1, 3); boxes = [(-9, a, -.1, 0), (-9, a, w, w + .1), (a + l, 30, -.1, 0), (a + l, 30, w, w + .1), (a, a + l, -.1, 0), (a, a + l, r.uniform(1.0, 1.4), w + .1)]; W = w
    elif kind == 'across': X = r.uniform(3, 6); boxes = [(-9, X - .6, -.1, 0), (X + .6, 30, -.1, 0), (-9, X - .6, W, W + .1), (X + .6, 30, W, W + .1)]
    else: boxes += [(4 + .55*i, 4.4 + .55*i, 0, .5) for i in range(r.randint(0, 6))] if W > 2 else []
    pace = lambda: r.choice((r.uniform(.2, .5), r.uniform(.5, 1.0), r.uniform(1.0, 1.85), r.uniform(1.0, 1.85), r.uniform(2.5, 3.0)))
    P = []                                        # [x, y, goal, usual speed, phone, vx, vy, last]
    for i in range(0 if empty else 2 if kind == 'two' else 1):
        v = r.uniform(.8, 2.0) if kind == 'overtaking' else pace(); phone = r.random() < .2 and v < 1.7
        p, q = ((r.uniform(5, 9) + 1.5*i, r.uniform(.6, W - .4)), (-6, r.uniform(.6, W - .4))) if kind in ('towards', 'two', 'narrow') else ((-3, r.uniform(.5, W - .5)), (20, r.uniform(.6, W - .4))) if kind == 'overtaking' else ((X, -r.uniform(.5, 3)), (X, W + 3))
        if kind == 'narrow': p, q = (p[0], .6), (-6, W/2)
        d = math.dist(p, q); P.append([*p, q, v*(.8 if phone else 1), phone, v*(q[0] - p[0])/d, v*(q[1] - p[1])/d, None])
    way = .7 if kind == 'narrow' else W/2; x, y, a, v, w, vs = 0., way, 0., .45, 0., 0.; clock[0] += 100; t0 = clock[0]; out[:] = [None, None]
    n.tracks, n.people, n.cells, n.back, n.told = [], [], {}, 0.0, -1e9; n.points = np.zeros((0, 2)) if hasattr(n, 'move') else []; n.job = None; n.move = 1; n.x = n.y = n.a = 0.0
    n.lidar = (.12, 0., 0.)
    n.route = lambda: math.atan2(way - y, 1.5); gap = drove = wall = 9; late = [0.]*len(P); done = None; start = [q[0] if kind != 'across' else q[1] for q in P]
    for k in range(600):
        clock[0] += .05; m = Odometry(); m.pose.pose.position.x, m.pose.pose.position.y = x, y; m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(a/2), math.cos(a/2); m.twist.twist.linear.x, m.twist.twist.linear.y = v, vs; n.odom(m); q = Twist(); q.linear.x = .5; n.nav(q)
        if k % 3 == 0: s = LaserScan(); s.angle_min, s.angle_increment, s.ranges = -math.radians(150), math.radians(.5 if LEGS else 1), scan(np, g, x, y, a, boxes, P); n.scan(s)
        if k % 2 == 0: n.step()
        c = TwistStamped()
        if out[0] and clock[0] - out[0][0] < .15: c.twist.linear.x, c.twist.angular.z, c.twist.linear.y = out[0][1:]
        else:                                     # stands for Nav2: along the route if there is room, else the nearest direction with room, slowly
            d = min((math.radians(q) for q in range(-90, 91, 15)), key=lambda q: abs(q) + 9*(n.allowed(math.cos(n.route() + q - a), math.sin(n.route() + q - a)) < .05)); u = .48 if abs(d) < .1 else .2
            c.twist.linear.x, c.twist.linear.y, c.twist.angular.z = u*math.cos(n.route() + d - a), u*math.sin(n.route() + d - a), max(-1., min(1., 1.5*math.remainder(n.route() - a, 2*math.pi)))
        n.guard(c); tv, tw, ts = out[1]; dv, ds = tv - v, ts - vs; f = min(1, .025/max(math.hypot(dv, ds), 1e-9)); v += f*dv; vs += f*ds; lim = .7/max(math.hypot(v, vs), .01); w += max(-.05, min(.05, max(-lim, min(lim, tw)) - w)); a += w*.05; x += (v*math.cos(a) - vs*math.sin(a))*.05; y += (v*math.sin(a) + vs*math.cos(a))*.05; c, s = math.cos(a), math.sin(a)
        if k % 2 == 0:
            for i, p in enumerate(P):
                sees = math.dist(p[:2], (x, y)) < (walk.PHONE if p[4] else walk.SIGHT)
                p[5], p[6], p[7] = walk.step(p[0], p[1], (p[5], p[6]), p[2], p[3], np.array(boxes, float), .28, [(*o[:2], *o[5:7]) for o in P if o is not p], (x, y, v*c - vs*s, v*s + vs*c) if sees else None, last=p[7])
                if math.dist(p[:2], (x, y)) < 5 and math.dist(p[:2], p[2]) > 1: late[i] += .1*(1 - min(1, math.hypot(p[5], p[6])/p[3]))
        for p in P:
            p[0] += p[5]*.05; p[1] += p[6]*.05; u, z = c*(p[0] - x) + s*(p[1] - y), -s*(p[0] - x) + c*(p[1] - y); near = math.hypot(max(abs(u) - .18, 0), max(abs(z) - .205, 0)) - .25; gap = min(gap, near); drove = min(drove, near) if math.hypot(v, vs) > .05 else drove
        for i in range(-1, 2):
            for j in range(-1, 2): px, py = x + .17*i*c - .2*j*s, y + .17*i*s + .2*j*c; wall = min(wall, *[math.hypot(max(b[0] - px, 0, px - b[1]), max(b[2] - py, 0, py - b[3])) for b in boxes])
        if x > 9: done = k*.05; break
    return kind, seed, gap, drove, wall, done, max(late, default=0)
def work(job):
    name, kind, seeds, i, w = job; os.environ['ROS_DOMAIN_ID'] = str(40 + i % 15)
    import rclpy, walk; M = importlib.import_module(name); rclpy.ok() or rclpy.init(); clock, out = [0.], [None, None]; n = getattr(M, 'Decide', None) or M.GiveWay; n = n(); n.get_logger().set_level(50); [setattr(M, k, v) for k, v in w.items()]
    n.now = lambda: clock[0]; n.cmd.publish = lambda m: out.__setitem__(0, (clock[0], m.twist.linear.x, m.twist.angular.z, m.twist.linear.y)); n.safe.publish = lambda m: out.__setitem__(1, (m.twist.linear.x, m.twist.angular.z, m.twist.linear.y)); n.say.publish = n.things.publish = lambda m: None
    return [meet(kind, s, n, clock, out, walk) for s in seeds]
def show(R, title=''):
    for k in KINDS:
        q = [r for r in R if r[0] == k]; md = lambda i, f=.5: sorted(r[i] for r in q)[int(f*(len(q) - 1))]
        if q: print(f"{title}{k:11s} {len(q):3d}: touched {sum(r[2] <= 0 for r in q)} (while driving {sum(r[3] <= 0 for r in q)}), thing touched {sum(r[4] <= 0 for r in q)}, nearest person {md(2, 0)*100:3.0f} cm, middle {md(2)*100:3.0f} | robot not through in 30 s {sum(r[5] is None for r in q)}, middle {sorted(r[5] or 30 for r in q)[len(q)//2]:.0f} s | person lost {sum(r[6] for r in q)/len(q):.1f} s, over 5 s: {sum(r[6] > 5 for r in q)}")
def run(name, N, first, w={}, jobs=10, pool=None):
    J = [(name, k, range(first + i, first + N//len(KINDS), 2), 2*j + i, w) for j, k in enumerate(KINDS) for i in range(2)]
    with mp.get_context('spawn').Pool(jobs) as p: return sum(p.map(work, J, 1), [])
if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); N, first, name = (sys.argv[1:] + ['200', '0', 'decide'][len(sys.argv) - 1:]); show(run(name, int(N), int(first)))
