#!/usr/bin/env python3
"""Used by run.sh: moves the people, sends the goals to Nav2 and gives the verdict. Positions are Gazebo's true ones. ward_check.py WARD_DIR OUT_DIR"""
import collections, json, math, os, random, sys, threading, time
import numpy as np, walk
import rclpy
from slide import Slide
from rclpy.action import ActionClient
from geometry_msgs.msg import PoseWithCovarianceStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.twist_pb2 import Twist
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener
from sensor_msgs.msg import JointState
from gz.msgs10.double_pb2 import Double
from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.entity_factory_pb2 import EntityFactory
from gz.msgs10.entity_pb2 import Entity
import signal, subprocess
from make_ward import draw, hit, visuals, OBJECTS
class Clock:                               # [NOTE] simulation time, not real time: the simulation runs at 0.3 to 0.7 of real speed, so with real seconds the people would react too fast
    now, real = 0.0, time
    def time(self): return Clock.now
    def sleep(self, t):                    # the second limit: do not hang when the simulation stands still
        end, late = Clock.now + t, Clock.real.time() + 6*t + .1
        while Clock.now < end and Clock.real.time() < late: Clock.real.sleep(.005)
time = Clock()
CARELESS = os.environ.get('PEOPLE') == 'careless'      # stress test: also people in a hurry look at their phone, and do not walk slower
KEEP = 1 if os.environ.get('KEEP') == 'left' else -1      # the side on which people pass each other in this country
WARD, OUT = sys.argv[1:3]; w = json.load(open(WARD + '/ward.json')); THINGS = [t for t in w['things'] if not t.get('unseen')]; BOXES = w['walls'] + [t['box'] for t in THINGS]
HX, HY, REAR, PERSON = .17, .205, .195, .25      # half length and width of the robot over its wheels, its back (lift motor), radius of a person
if os.environ.get('ONLY') == 'pharmacy': w['goals'], w['face'], w['level'] = [w['goals'][0], w['goals'][2]], [w['face'][0], w['face'][2]], 'hospital_normal'; w['route_m'] = [w['route_m'][0]]*2      # only the medicine and back to the dock
def now(text): open(OUT + '/now.txt', 'w').write(text)      # what the robot is about to do, for the film
DOORS = {d['name']: d for d in w.get('doors', [])}; leaf = {k: (0, 0) for k in DOORS}     # door -> (angle, how far it slid)
trips, opened = {}, {}                     # person -> inside, outside, inside ...; door -> widest opening (rad or m)
tilts = [(0, 0, 0, 0)]                     # (degrees, time, x, y)
pos, track = {}, []                        # name -> (x, y, yaw); list of (time, x, y, distance to things, distance to people)
gz = Gz(); rclpy.init(); n = rclpy.create_node('ward_check')
def outline(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return [(x + c*u - s*v, y + s*u + c*v) for i in range(-2, 3) for u, v in ((HX, i*HY/2), (-HX, i*HY/2), (i*HX/2, HY), (i*HX/2, -HY), (-REAR, i*.075/2))]
def poses(m):
    Clock.now = m.header.stamp.sec + m.header.stamp.nsec/1e9
    for o in m.pose:
        if o.name == 'rmitbot' or o.name.startswith(('person', 'drop')): pos[o.name] = (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w))
        if o.name.startswith('person'): k = 'inside' if w['size'][0] < o.position.x < w['size'][1] else 'outside'; trips[o.name] = trips.get(o.name, [k]) + ([k] if trips.get(o.name, [k])[-1] != k else [])
        if o.name in DOORS:                    # Gazebo moves the whole door model, not its part
            d = DOORS[o.name]; a = (2*math.atan2(o.orientation.z, o.orientation.w) - d['turn'] + math.pi) % (2*math.pi) - math.pi; slid = math.hypot(o.position.x - d['at'][0], o.position.y - d['at'][1]) if d['kind'] == 'slide' else 0
            leaf[o.name] = a, slid; opened[o.name] = max(opened.get(o.name, 0), abs(a), abs(slid))
        if o.name == 'rmitbot': q = o.orientation; tilts.append((math.degrees(math.acos(max(-1, min(1, 1 - 2*(q.x*q.x + q.y*q.y))))), time.time(), o.position.x, o.position.y))
wanted = {}                                # door -> when its person last needed it
hold = set()                              # people who stay at the robot until the lid is closed again
called, gave = set(), set()                # people who wait until they are called: who is on the way, who has handed over
def people():                              # Every person walks from point to point and back. How they walk and give way: walk.py
    r = random.Random(w['seed']); every = w.get('doors', []); pub = {p['name']: gz.advertise(f"/model/{p['name']}/cmd_vel", Twist) for p in w['walkers']}; walls = np.array(w['walls'], float); was = collections.deque(maxlen=5)
    S = {p['name']: dict(way=p.get('path', [p['a'], p['b']]), i=1, step=1, rest=0, usual=1, pace=0, v=(0, 0), last=None, phone=r.random() < .2 and (np.max(p['speed']) < 1.7 or CARELESS), free=0) for p in w['walkers']}      # phone: one in five looks at their phone and sees the robot late. They walk slower, and nobody in a hurry does it
    while True:
        now = time.time(); time.sleep(.1)
        if 'rmitbot' not in pos: continue
        rx, ry, _ = pos['rmitbot']; was.append((now, rx, ry)); dt = max(now - was[0][0], .1); robot = rx, ry, (rx - was[0][1])/dt, (ry - was[0][2])/dt
        boxes = np.array(BOXES + fallen('drop_tall'), float)
        for p in w['walkers']:
            k = p['name']; s = S[k]; m = Twist()
            if k not in pos or now < s['rest'] or 'called' in p and k not in called or k in hold and s['i'] == p['stops'][-1] + 1: continue
            x, y, yaw = pos[k]; goal = s['way'][s['i']]; d = math.dist((x, y), goal); end = s['i'] in (0, len(s['way']) - 1)
            if now > s['pace']: s['usual'] = r.uniform(*p['speed']) if 'wait' in p else p['speed']; s['pace'] = now + r.uniform(6, 12)      # another pace every now and then
            others = [(*pos[q][:2], *S[q]['v']) for q in S if q != k and q in pos and math.dist(pos[q][:2], (x, y)) < 6]
            taken = 'called' not in p and d < 1.5 and any(math.dist(q[:2], goal) < .9 for q in [robot] + others)      # somebody stands there: near enough
            if d < p.get('near', .4) or taken:
                s['v'] = (0, 0) if end or 'stops' in p else s['v']; s['last'] = None
                if 'stops' in p:           # the pharmacist and the nurse: once along the whole path, with stops at the rack and at the robot
                    s['rest'] = now + (p['called'] if s['i'] in p['stops'] else 0); s['i'] += 1
                    if s['i'] == len(s['way']): s['i'] = 1; called.discard(k); gave.add(k)
                else:                      # on to the next point, at the ends a pause and back
                    if end: s['step'] = 1 if s['i'] == 0 else -1; s['rest'] = now + (r.uniform(0, p.get('wait', 0)) if 'called' not in p else p['called'] if s['i'] else 0)
                    if 'called' in p and s['i'] == 0: called.discard(k); gave.add(k)
                    s['i'] += s['step']
                if s['v'] == (0, 0): pub[k].publish(m)
                continue
            wish = math.atan2(goal[1] - y, goal[0] - x); wait = False
            for q in every:
                if q.get('who') != k: continue
                a, h = q['turn'], q['wide']/2; dx, dy = q['at'][0] - h*math.sin(a) - x, q['at'][1] + h*math.cos(a) - y; to = dx*math.cos(wish) + dy*math.sin(wish)     # metres to the doorway on the way ahead, negative = through it
                if abs(dx*math.sin(wish) - dy*math.cos(wish)) > .4 or not -.7 < to < min(3.2, d + .3): continue
                wanted[q['name']] = now; wait |= 0 < to < 1.6 and max(map(abs, leaf[q['name']])) < .85*abs(q['open'])
            far = math.dist((x, y), robot[:2]); sees = far < (walk.PHONE if s['phone'] else walk.SIGHT) and walk.free_way(x, y, np.array([math.atan2(ry - y, rx - x)]), 1, walls, 0, [])[0] > min(far, walk.SIGHT) - .1      # not through walls
            usual = s['usual']*(.8 if s['phone'] and not CARELESS else 1); usual = min(usual, max(.2, 2*d)) if end or 'called' in p else usual
            vx, vy, s['last'] = walk.step(x, y, s['v'], goal, 1e-3 if wait else usual, boxes, p.get('gap', .3), others, robot if sees else None, KEEP, .1, s['last'])
            s['v'] = vx, vy; v = math.hypot(vx, vy)
            if v > .1 or wait or 'called' in p: s['free'] = now
            elif now - s['free'] > 6: s['step'] = -s['step']; s['i'] = min(max(s['i'] + s['step'], 0), len(s['way']) - 1); s['free'] = now; s['last'] = None      # no way through for 6 s: turns back
            c, si = math.cos(yaw), math.sin(yaw); m.linear.x, m.linear.y = c*vx + si*vy, c*vy - si*vx      # Gazebo wants the speed as the person sees it
            turn = math.remainder(math.atan2(vy, vx) - yaw, 2*math.pi) if v > .2 else 0; m.angular.z = max(-2.5, min(2.5, 2.5*turn))      # the body turns to where they walk
            pub[k].publish(m)
def doors():                               # who: opens for that person, shuts 2 s after they are through. pause: opens and shuts by itself. Neither: stays as it is
    r = random.Random(w['seed']); change = {d['name']: time.time() + r.uniform(0, 14) for d in w.get('doors', []) if 'pause' in d}; is_open = {}
    pub = {d['name']: gz.advertise('/' + d['name'], Double) for d in w.get('doors', []) if d.get('how') != 'shut'}
    while pub:
        for d in w['doors']:
            if d['name'] not in pub: continue
            k = d['name']
            if 'pause' in d and time.time() > change[k]: is_open[k] = not is_open.get(k); change[k] = time.time() + r.uniform(*d['pause'])
            if 'who' in d: is_open[k] = time.time() - wanted.get(k, 0) < 2
            pub[k].publish(Double(data=d['open'] if is_open.get(k) else 0.0))
        time.sleep(.1)
def to_door(pts):                          # distance to the nearest moving door leaf
    best = 9
    for d in w.get('doors', []):
        a, slid = leaf[d['name']]; a += d['turn']
        for i in range(13): u = slid + d['wide']*i/12; x, y = d['at'][0] - u*math.sin(a), d['at'][1] + u*math.cos(a); best = min(best, *[math.hypot(x - p, y - q) for p, q in pts])
    return best
flat, leg, drove_m, dropped = [], [None], [0.0], []      # distances to the flat box; which goal; metres driven for it
def fallen(k):                             # box of a thing that fell, where it lies now
    if k not in pos: return []
    x, y, _ = pos[k]; l, b, _ = OBJECTS[k]['hit']; return [(x - l/2, x + l/2, y - b/2, y + b/2)]
def drop():                                # let something fall 1.2 m in front of the robot, once it has driven far enough in a corridor with room
    old = None
    while True:
        time.sleep(.2)
        if leg[0] is None or 'rmitbot' not in pos: continue
        x, y, _ = pos['rmitbot']; ox, oy = old or (x, y); old = x, y; step = math.hypot(x - ox, y - oy); drove_m[0] += step
        for d in w.get('drops', []):
            if d['kind'] in dropped or d['leg'] != leg[0] or drove_m[0] < d['after'] or step < .06: continue
            fx, fy = x + 1.2*(x - ox)/step, y + 1.2*(y - oy)/step
            if any(math.hypot(max(b[0] - fx, 0, fx - b[1]), max(b[2] - fy, 0, fy - b[3])) < .5 for b in BOXES) or any(math.hypot(q[0] - fx, q[1] - fy) < .8 for q in list(pos.values())): continue
            e = EntityFactory(); e.sdf = f"<sdf version='1.9'><model name='{d['kind']}'><pose>{fx} {fy} .8 0 0 0</pose><link name='l'><inertial><pose>0 0 {OBJECTS[d['kind']]['hit'][2]/2} 0 0 0</pose><mass>1</mass><inertia><ixx>.02</ixx><iyy>.02</iyy><izz>.02</izz></inertia></inertial>{hit(d['kind'])}{visuals(d['kind'])}</link></model></sdf>"
            Gz().request('/world/ward/create', e, EntityFactory, Boolean, 3000); dropped.append(d['kind']); print(f"{d['kind']} fell 1.2 m in front of the robot at ({fx:.1f}, {fy:.1f}), {drove_m[0]:.0f} m into goal {leg[0] + 1}", flush=True)
seen_at, blamed, crowd = collections.deque(maxlen=60), {}, []      # crowd: where everybody is, twice a second
def watch():
    while True:
        if 'rmitbot' in pos:
            r = pos['rmitbot']; pts = outline(*r); box = min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in BOXES for x, y in pts); box = min(box, to_door(pts))
            box = min([box] + [math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in fallen('drop_tall') for x, y in pts]); flat.append((min([math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in fallen('drop_low') for x, y in pts] or [9]), time.time()))
            who = {k: min(math.hypot(q[0] - x, q[1] - y) for x, y in pts) - (.2 if k == 'person_pharmacist' else PERSON) for k, q in list(pos.items()) if k.startswith('person')}; name = min(who, key=who.get) if who else ''; man = who.get(name, 9)
            seen_at.append((time.time(), name, *(pos[name][:2] if name else (0, 0)), *r[:2]))
            if man <= 0 and len(seen_at) > 12 and name not in blamed:      # who walked into whom? both speeds towards the other one, over the last half second
                b = next((q for q in reversed(seen_at) if q[1] == name and time.time() - q[0] > .5), seen_at[0]); a = seen_at[-1]; dt = a[0] - b[0]; dx, dy = b[2] - b[4], b[3] - b[5]; l = math.hypot(dx, dy) or 1
                blamed[name] = (((a[4] - b[4])*dx + (a[5] - b[5])*dy)/l/dt, -((a[2] - b[2])*dx + (a[3] - b[3])*dy)/l/dt); print(f"touch: {name}, robot moved towards them at {blamed[name][0]:.2f} m/s, they towards the robot at {blamed[name][1]:.2f} m/s, they stood {math.degrees(math.atan2(dy, dx) - r[2]) % 360:.0f} deg from its front", flush=True)
            if not crowd or time.time() - crowd[-1][0] > .5: crowd.append((time.time(), {k: q[:2] for k, q in list(pos.items()) if k.startswith('person')}))
            track.append((time.time(), r[0], r[1], box, man, r[2], name, math.degrees(math.atan2(pos[name][1] - r[1], pos[name][0] - r[0]) - r[2]) % 360 if name else 0))
        time.sleep(.05)
AL = json.load(open(OUT + '/align.json')) if os.path.exists(OUT + '/align.json') else [0, 0, 0]      # the robot's saved map is shifted and turned a little as a whole
def to_map(x, y, a=0.0): u, v, c, s = x - AL[0], y - AL[1], math.cos(AL[2]), math.sin(AL[2]); return c*u + s*v, -s*u + c*v, a - AL[2]
tf = Buffer(); listener = TransformListener(tf, n); wrong = [(0, 0)]      # (how far off the robot thinks it is, when)
def believe():                             # compare where the robot thinks it is (map frame) with where it is
    while True:
        try: q = tf.lookup_transform('map', 'base_footprint', Time()).transform.translation; x, y, _ = to_map(*pos['rmitbot'][:2]); wrong.append((math.hypot(q.x - x, q.y - y), time.time()))
        except Exception: pass
        time.sleep(.2)
from std_msgs.msg import String as Text; way, stops = [''], []; n.create_subscription(Text, 'give_way', lambda m: way.append(m.data) or (m.data and not way[-2] and stops.append(time.time())), 10)      # give_way.py
TOP = float(os.environ.get('LIFT_MAX') or .5) - .01; tray = [0.0]; n.create_subscription(JointState, 'joint_states', lambda m: tray.append(m.position[list(m.name).index('lift_carriage_joint')]) if 'lift_carriage_joint' in m.name else None, 10)
def until(f, t):
    e = time.time() + t
    while time.time() < e:
        if f(): return True
        time.sleep(.05)
    return False
gz.subscribe(Pose_V, '/world/ward/pose/info', poses)
init = n.create_publisher(PoseWithCovarianceStamped, '/initialpose', 1); nav = ActionClient(n, NavigateToPose, 'navigate_to_pose'); state = n.create_client(GetState, '/bt_navigator/get_state')
for f in (lambda: rclpy.spin(n), people, doors, drop, watch, believe): threading.Thread(target=f, daemon=True).start()
def active():
    if not state.wait_for_service(1.0): return False
    f = state.call_async(GetState.Request()); return until(f.done, 3) and f.result().current_state.id == 3
if w['level'] == 'normal' or w['level'].startswith('hospital'):   # known map: tell AMCL where the robot starts
    until(lambda: init.get_subscription_count() > 0, 30); m = PoseWithCovarianceStamped(); m.header.frame_id = 'map'; m.pose.pose.position.x, m.pose.pose.position.y, d = to_map(0, 0, w['face'][-1] if 'face' in w else 0.0); m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(d/2), math.cos(d/2); m.pose.covariance[0] = m.pose.covariance[7] = .05; m.pose.covariance[35] = .02
    for _ in range(30):                    # until AMCL answers: it can miss the first message
        init.publish(m); time.sleep(1)
        if len(wrong) > 3: break
if not until(active, 120): print('NOT STARTED: Nav2 not active after 120 s', flush=True); os._exit(2)
if os.environ.get('PARKING'):              # PARKING=8: only parking, 8 times at the dock and 8 times somewhere in the corridors, 40 to 60 cm (from its middle) beside a wall or thing, in a random direction
    from nav2_msgs.msg import SpeedLimit
    time.sleep(3); limit = n.create_publisher(SpeedLimit, 'speed_limit', 10); r = random.Random(1); bad = 0
    def spot():
        while True:
            x, y = r.uniform(-4, 17), r.choice((r.uniform(3.2, 5.5), r.uniform(8.6, 10.9))); room = min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in BOXES)
            if .4 < room < .6 and not any(b[0] < x < b[1] and b[2] < y < b[3] for b in w['no_go']): return x, y, r.uniform(-math.pi, math.pi)
    for k in range(2*int(os.environ['PARKING'])):
        x, y, a = (0, 0, w['face'][-1]) if k % 2 else spot(); g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; q = g.pose.pose
        q.position.x, q.position.y, d = to_map(x, y, a); q.orientation.z, q.orientation.w = math.sin(d/2), math.cos(d/2); f = nav.send_goal_async(g); until(f.done, 10); f = f.result().get_result_async(); t0 = time.time(); near = []
        while not f.done() and time.time() - t0 < 200:
            away = math.hypot(pos['rmitbot'][0] - x, pos['rmitbot'][1] - y); near += [time.time()] if away < .3 and not near else []; limit.publish(SpeedLimit(speed_limit=.2 if away < 1.5 else 0.0)); time.sleep(.1)
        ok = f.done() and f.result().status == 4; q = pos['rmitbot']; took = time.time() - (near or [t0])[0]; ok = ok and math.hypot(q[0] - x, q[1] - y) < .35; bad += not ok or took > 15
        print(f"{'dock' if k % 2 else f'({x:.1f}, {y:.1f})'} {'reached' if ok else 'NOT reached'}, {took:.0f} s for the last 30 cm, {math.hypot(q[0] - x, q[1] - y)*100:.0f} cm and {abs((math.degrees(q[2] - a) + 180) % 360 - 180):.0f} deg off", flush=True)
    print('PASS' if not bad else 'FAIL', f'parking: {bad} of {k + 1} slow or not reached', flush=True); os._exit(bad > 0)
time.sleep(3); results = []; tried = 99; no_way = {'impossible': 0, 'hospital_impossible': len(w['goals']) - 2}.get(w['level'], -1); near_enough = 3.5 if w['level'] == 'impossible' else 8      # which goal cannot be reached, and how near the robot must have come to see that (m)
begin = time.time()
slider = Slide(n, tf)
def fence(on):                             # four walls round the robot: nothing can plan a way out
    for i, (dx, dy, sx, sy) in enumerate([(.6, 0, .1, 1.3), (-.6, 0, .1, 1.3), (0, .6, 1.1, .1), (0, -.6, 1.1, .1)]):
        if on:
            b = f'<box><size>{sx} {sy} 0.5</size></box>'; e = EntityFactory(); e.sdf = f"<sdf version='1.9'><model name='fence{i}'><static>true</static><pose>{pos['rmitbot'][0] + dx} {pos['rmitbot'][1] + dy} 0.25 0 0 0</pose><link name='l'><collision name='c'><geometry>{b}</geometry></collision><visual name='v'><geometry>{b}</geometry></visual></link></model></sdf>"
            Gz().request('/world/ward/create', e, EntityFactory, Boolean, 3000)
        else: e = Entity(); e.name = f'fence{i}'; e.type = Entity.MODEL; Gz().request('/world/ward/remove', e, Entity, Boolean, 3000)
if os.environ.get('DELIVER'):              # deliver.py instead of our own goals: does the robot always end at the dock (0, 0)?
    how = os.environ['DELIVER']; x, y = w['goals'][0]; at = lambda gx, gy: math.hypot(pos['rmitbot'][0] - gx, pos['rmitbot'][1] - gy); say = lambda t: print(f'{time.time() - begin:4.0f} s  {t}', flush=True)
    p = subprocess.Popen(['ros2', 'run', 'rmitbot_navigation', 'deliver.py', str(x), str(y)], stdout=open(OUT + '/deliver.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True); say(f'deliver.py started, room at ({x}, {y}), test: {how}')
    if how == 'ctrlc': until(lambda: at(0, 0) > 3, 60); os.killpg(p.pid, signal.SIGINT); say(f'Ctrl+C, {at(0, 0):.1f} m from the dock')
    if how == 'trap':
        until(lambda: at(x, y) < .3, 200); time.sleep(3); fence(True); say(f'boxed in at the room, {at(0, 0):.1f} m from the dock'); time.sleep(75); say(f'box taken away, deliver.py still trying: {p.poll() is None}, {at(0, 0):.1f} m from the dock'); fence(False)
    done = until(lambda: p.poll() is not None, 700); say(f'deliver.py ended by itself: {done}'); time.sleep(3)
    if not done: os.killpg(p.pid, signal.SIGKILL)
    T = [t for t in track if t[0] >= begin]; room = min(math.hypot(t[1] - x, t[2] - y) for t in T); thing, man = min(t[3] for t in T), min(t[4] for t in T)
    ok = done and p.returncode == 0 and at(0, 0) < .35 and min(thing, man) > 0
    say(f'{at(0, 0)*100:.0f} cm from the dock, nearest to the room {room:.1f} m, closest to a thing {thing*100:.0f} cm' + (f', to a person {man*100:.0f} cm' if w['walkers'] else ''))
    print(open(OUT + '/deliver.log').read().strip().splitlines()[-1][:150]); print(f"{'PASS' if ok else 'FAIL'} {w['level']} {w['seed']}, {how}", flush=True); os._exit(0 if ok else 1)
def stage(text):                           # stop in front of the aisle, already turned the way the robot must look in it
    now(text); (x, y), turn = w['stage'], w['face'][0]; g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; mx, my, mt = to_map(x, y, turn); g.pose.pose.position.x, g.pose.pose.position.y, g.pose.pose.orientation.z, g.pose.pose.orientation.w = mx, my, math.sin(mt/2), math.cos(mt/2)
    f = nav.send_goal_async(g); t0 = time.time(); until(f.done, 10); r = f.result().get_result_async(); ok = until(r.done, 60) and r.result().status == 4
    if not r.done(): f.result().cancel_goal_async(); time.sleep(2)
    t = track[-1]; print(f"in front of the aisle: {'reached' if ok else 'NOT reached'} after {time.time() - t0:.0f} s, {math.hypot(t[1] - x, t[2] - y)*100:.0f} cm and {abs((math.degrees(t[5] - turn) + 180) % 360 - 180):.0f} deg off", flush=True)
conops = w.get('medicine') and 'stage' not in w and os.environ.get('CONOPS') != '0'      # CONOPS=0: only drive to room 9 and back, no loading, no tray
if conops:                                 # the whole delivery of ASM1 Table 3: deliver.py drives. This program only plays the people and the second ESP32 (lift switches, lid, badge)
    from std_msgs.msg import Bool, String; from rclpy.qos import QoSProfile, DurabilityPolicy
    steps, lid, locked, lid_at, at = [], [True], [True], [0.0], lambda x, y: math.hypot(pos['rmitbot'][0] - x, pos['rmitbot'][1] - y); room, turn = w['goals'][0], w['face'][0]; parked = None; came = []
    say, shut, card = n.create_publisher(String, 'lift_state', 10), n.create_publisher(Bool, 'lid_closed', 10), n.create_publisher(String, 'badge', 10)
    n.create_subscription(String, 'delivery_step', lambda m: steps.append((time.time(), m.data)), QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    n.create_subscription(Bool, 'lid_locked', lambda m: locked.__setitem__(0, m.data), 10); early = {}
    def esp32():                           # tells the limit switches and the lid, five times a second
        while True: say.publish(String(data='up' if tray[-1] > TOP else 'down' if tray[-1] < .012 else 'moving')); shut.publish(Bool(data=lid[0])); time.sleep(.2)
    threading.Thread(target=esp32, daemon=True).start(); done, high = 0, []; ill = []; n.create_subscription(String, 'health', lambda m: ill.append((time.time(), m.data)) if m.data != (ill[-1][1] if ill else 'ok') else None, 10)
    FAULT, cut, still_at = os.environ.get('FAULT', '').split(','), 0.0, 0.0      # FAULT=lidar,25,60: 25 s after it left the dock the lidar is silent for 60 s
    bridge = lambda sig: [os.kill(int(q), sig) for q in subprocess.run(['pgrep', '-g', str(os.getpgrp()), '-f', 'lidar_bridge'], capture_output=True, text=True).stdout.split()]
    p = subprocess.Popen([sys.executable, os.path.dirname(os.path.abspath(__file__)) + '/../delivery/deliver.py', *[str(v) for v in (*to_map(*room)[:2], math.degrees(turn - AL[2]), *to_map(0, 0, w['face'][-1]))], '--ros-args', '-p', 'use_sim_time:=true'], stdout=open(OUT + '/deliver.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)
    signal.signal(signal.SIGTERM, lambda *_: (os.killpg(p.pid, signal.SIGKILL), os._exit(1)))      # stopped from outside: deliver.py must not go on alone
    while p.poll() is None and time.time() - begin < 1500:
        time.sleep(.1); s = steps[-1][1] if steps else ''; new = len(steps) > done; done = len(steps)
        now({'Load': 'Load: ' + ('pharmacist loads the box' if tray[-1] > TOP else f'tray {tray[-1]*100:+.0f} cm, pharmacist fetches medicine'), 'Raise tray': f'Raise tray: {tray[-1]*100:+.0f} cm, nurse is called', 'Badge': 'Nurse taps the badge', 'Pick up': 'Nurse takes the medicine'}.get(s) or s + (f': {tray[-1]*100:+.0f} cm' if 'tray' in s else ': ' + way[-1] if way[-1] and s.startswith(('Drive', 'Return', 'Try', 'Approach')) else ''))
        if s in ('Drive to ward', 'Return') and new and leg[0] != int(s == 'Return'): leg[0], drove_m[0] = int(s == 'Return'), 0.0
        if s not in ('Load', 'Badge', 'Pick up') and 'tray' not in s and 'locked' not in s and not (s.startswith('Approach') and not parked): high.append(tray[-1])          # tray height while driving
        if FAULT[0] == 'lidar':
            left = next((t for t, q in steps if q == 'Drive to ward'), None)
            if left and not cut and time.time() - left > float(FAULT[1]): bridge(signal.SIGSTOP); cut = time.time(); cut_at = pos['rmitbot'][:2]
            if cut and not still_at and s.startswith(('Stop', 'Fault')) and len(track) > 20 and math.hypot(track[-1][1] - track[-20][1], track[-1][2] - track[-20][2]) < .002: still_at = time.time(); print(f"lidar cut: it said '{s}' and stood still after {still_at - cut:.1f} s, {math.hypot(pos['rmitbot'][0] - cut_at[0], pos['rmitbot'][1] - cut_at[1])*100:.0f} cm further", flush=True)
            if cut > 1 and time.time() - cut > float(FAULT[2]): bridge(signal.SIGCONT); cut = 1.0
            if cut == 1.0 and s.startswith('Fault'): card.publish(String(data='technician'))
        near = lambda k: k in called and math.hypot(pos[k][0] - pos['rmitbot'][0], pos[k][1] - pos['rmitbot'][1]) < 1.15
        if s == 'Load' and new: called.add('person_pharmacist'); hold.add('person_pharmacist')      # at once, while the tray goes up
        for k, q in (('person_pharmacist', 'Load'), ('person_receiver', 'Raise tray')):
            if s == q and near(k) and tray[-1] < TOP: early.setdefault(k, tray[-1])      # here before the tray is up: the lid is still locked
        who = {'Load': 'person_pharmacist', 'Pick up': 'person_receiver'}.get(s)
        if who and near(who) and not locked[0] and lid[0] and who in hold: lid[0] = False; lid_at[0] = time.time()      # nobody can open a locked lid
        if not lid[0] and time.time() - lid_at[0] > 6: lid[0] = True; hold.clear()
        lost = next((t for t, q in steps if q.startswith('Cannot reach the dock')), None)
        if lost and time.time() - lost > 60 and 'drop_tall' in pos:      # the box lies in the narrow way to the dock: somebody of the staff has to pick it up, as in real life
            Gz().request('/world/ward/remove', Entity(name='drop_tall', type=Entity.MODEL), Entity, Boolean, 3000); pos.pop('drop_tall'); print(f'the box blocked the way to the dock: staff picked it up {time.time() - lost:.0f} s after the robot asked', flush=True)
        if s in ('Raise tray', 'Badge') and parked is None: parked = at(*room), abs((math.degrees(pos['rmitbot'][2] - turn) + 180) % 360 - 180)
        if s in ('Raise tray', 'Badge') and not came and os.environ.get('NURSE') != '0': came.append(1); called.add('person_receiver'); hold.add('person_receiver')      # NURSE=0: nobody comes
        if s == 'Badge' and near('person_receiver'): card.publish(String(data='nurse 1'))
    home = at(0, 0); print('health:', ', '.join(f'{t - begin:.0f} {q}' for t, q in ill) or 'ok all the time')
    if p.poll() is None: os.killpg(p.pid, signal.SIGKILL)
    print('came before the tray was up and waited:', ', '.join(f'{k[7:]} (tray at {v*100:.0f} cm)' for k, v in early.items()) or 'nobody'); print(f'gave way {len(stops)} times'); print('steps (s):', ', '.join(f'{t - begin:.0f} {q}' for t, q in steps)); print(f"parked outside room 9: {parked[0]*100:.0f} cm and {parked[1]:.0f} deg off" if parked else 'did not get to room 9'); print(f"back at the dock: {home*100:.0f} cm and {abs((math.degrees(pos['rmitbot'][2] - w['face'][-1]) + 180) % 360 - 180):.0f} deg off, tray while driving at most {max(high or [0])*100:.0f} cm above its lowest place, {time.time() - begin:.0f} s in all")
    results = ['reached' if parked and parked[0] < .35 else 'gave up', 'reached' if home < .35 and p.returncode == 0 and steps[-1][1] == ('Not delivered' if no_way >= 0 or os.environ.get('NURSE') == '0' else 'Delivered') and max(high or [0]) < .03 else 'wrong end']; tried = min(math.hypot(t[1] - room[0], t[2] - room[1]) for t in track)
for i, (x, y) in enumerate(w['goals'] if not conops else []):
    if i == 0 and 'stage' in w: stage('To the front of the aisle')
    if i == 1 and 'stage' in w: now('Out of the aisle'); print('out of the aisle:', slider.go(*to_map(*w['stage'], w['face'][0])), flush=True)
    if w.get('medicine'): now('Back to the dock' if (x, y) == (0, 0) else 'To room 9' if i or 'stage' not in w else 'To rack ' + w['medicine'].split()[0])
    leg[0], drove_m[0] = i, 0.0; turn = w.get('face', [0]*9)[i]           # which way to look at the goal
    g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; mx, my, mt = to_map(x, y, turn); g.pose.pose.position.x, g.pose.pose.position.y, g.pose.pose.orientation.z, g.pose.pose.orientation.w = mx, my, math.sin(mt/2), math.cos(mt/2); info = {'r': 0}
    slide_in = i == 0 and 'stage' in w
    f = None if slide_in else nav.send_goal_async(g, lambda m: info.update(r=max(info['r'], m.feedback.number_of_recoveries))); t0 = time.time(); limit = 180 if i == no_way else 60 + 6*(w['route_m'][i] or w['route_without_barrier_m'][i])*(2 if 'hard' in w['level'] else 1)
    if slide_in: res = 'reached' if slider.go(*to_map(x, y, turn)) else 'too slow'
    elif not until(f.done, 10) or not f.result().accepted: res = 'refused'
    else:
        r = f.result().get_result_async(); res = {4: 'reached', 6: 'gave up'}.get(r.result().status, '?') if until(r.done, limit) else 'too slow'
        if res == 'too slow':               # call it off, as the delivery program will have to
            f.result().cancel_goal_async(); time.sleep(3); res = 'called off' if i == no_way else res
    T = [t for t in track if t[0] >= t0]; far = math.hypot(T[-1][1] - x, T[-1][2] - y); drove = sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(T, T[1:]))
    if i == max(no_way, 0): tried = min([tried] + [math.hypot(t[1] - x, t[2] - y) for t in T])
    if res == 'reached' and far > .35: res = 'wrong place'
    side = sum(abs(-(q[1] - a[1])*math.sin(a[5]) + (q[2] - a[2])*math.cos(a[5])) for a, q in zip(T, T[1:]))      # metres driven sideways, seen from the robot
    results.append(res); print(f"goal {i + 1}: {res} after {T[-1][0] - t0:.0f} s, drove {drove:.1f} m, {side:.1f} m of it sideways (shortest {w['route_m'][i] or '-'}), {far*100:.0f} cm from the goal, {info['r']} recoveries" + (f", {abs((math.degrees(T[-1][5] - turn) + 180) % 360 - 180):.0f} deg off the wanted direction" if 'face' in w else ''), flush=True)
    if i == 0 and res == 'reached' and 'stage' in w:
        now('Pharmacist: brings the medicine'); t0 = time.time(); called.add('person_pharmacist'); ok = until(lambda: 'person_pharmacist' in gave, 90); print(f"medicine {w['medicine']}: " + (f'handed over, {time.time() - t0:.0f} s' if ok else 'the pharmacist did not get through'), flush=True)
time.sleep(2); T = [t for t in track if t[0] >= begin]; S = w['size']; gone = [t for t in T if not (S[0] < t[1] < S[1] and S[2] < t[2] < S[3]) or any(b[0] < t[1] < b[1] and b[2] < t[2] < b[3] for b in w.get('no_go', []))]; thing, man = min(t[3] for t in T), min(t[4] for t in T); still = math.hypot(T[-1][1] - T[-20][1], T[-1][2] - T[-20][2]) < .02; touched = thing <= 0 or man <= 0
names = ['wall']*len(w['walls']) + [t['kind'] for t in THINGS]; near = min(T, key=lambda t: t[3])     # where, and against what
gap = [min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for x, y in outline(near[1], near[2], near[5])) for b in BOXES]
print('wrong by (cm), every 5 s:', *[f'{v[0]*100:.0f}' for i, v in enumerate(q for q in wrong if q[1] >= begin) if i % 25 == 0]); off, when = max(v for v in wrong if v[1] >= begin or not v[1]); print(f'the robot was wrong about its own place by at most {off*100:.0f} cm (at {max(0, when - begin):.0f} s)')
print(f'closest thing: {names[gap.index(min(gap))]} at {near[0] - begin:.0f} s, robot at ({near[1]:.2f}, {near[2]:.2f}), heading {math.degrees(near[5]):.0f} deg')
open(OUT + '/people.csv', 'w').write('t,who,x,y\n' + ''.join(f'{t - begin:.1f},{k[7:]},{q[0]:.2f},{q[1]:.2f}\n' for t, who in crowd for k, q in who.items()))
open(OUT + '/track.csv', 'w').write('t,x,y,to_thing,to_person,heading\n' + ''.join(f'{t[0] - begin:.2f},' + ','.join(f'{v:.3f}' for v in t[1:6]) + '\n' for t in T))
big, at, tx, ty = max(t for t in tilts if t[1] >= begin); print(f'largest tilt {big:.1f} deg at {at - begin:.0f} s, robot at ({tx:.2f}, {ty:.2f})')      # it falls at about 21 deg with the lift down, 15 at the top
print(f'closest to a thing {thing*100:.0f} cm' + (f', to a person {man*100:.0f} cm' if w['walkers'] else '') + (', TOUCHED' if touched else ''))
if 'drop_low' in dropped: far = min(flat)[0]; print(f'flat box (8 cm high, under the lidar): ' + ('HIT, does not count for the verdict' if far <= 0 else f'passed at {far*100:.0f} cm'))
if w.get('doors'): print('doors opened: ' + ', '.join(f"{k[5:]} {v:.1f}" for k, v in sorted(opened.items())) + ' (rad, lift in m); through the way out or the lift: ' + ', '.join(f'{k[7:]} {len(v) - 1} times' for k, v in trips.items() if len(v) > 1))
if w['walkers']:
    q = min(range(1, len(T)), key=lambda i: T[i][4]); v = math.hypot(T[q][1] - T[q - 1][1], T[q][2] - T[q - 1][2])/max(.01, T[q][0] - T[q - 1][0]); print(f'closest person: at {T[q][0] - begin:.0f} s, robot at {v:.2f} m/s' + (' (it stood still, the person came to it)' if v < .03 else ''))
    fast = [T[i] for i in range(5, len(T)) if math.hypot(T[i][1] - T[i - 5][1], T[i][2] - T[i - 5][2]) > .05*(T[i][0] - T[i - 5][0])]; q = min(fast, key=lambda t: t[4]); print(f'closest person while the robot drives: {q[4]*100:.0f} cm at {q[0] - begin:.0f} s, {q[6]} at {q[7]:.0f} deg from its front; closer than 20 cm in {100*sum(t[4] < .2 for t in fast)/len(fast):.1f}% of the driving time')
if gone: print(f'WENT WHERE IT MUST NOT GO at {gone[0][0] - begin:.0f} s: ({gone[0][1]:.1f}, {gone[0][2]:.1f})')
barred = [t['box'] for t in w['things'] if t['kind'] == 'block'] if w['level'] == 'hospital_impossible' else []      # it must have stood in front of every closed corridor, in line with it, at most 8 m away (as far as its route map looks)
seen_shut = [min([math.hypot(t[1] - (b[0] + b[1])/2, t[2] - (b[2] + b[3])/2) for t in T if b[2] < t[2] < b[3]] or [99]) for b in barred]; looked = tried < near_enough or bool(barred) and max(seen_shut) < 8
if barred: print('closed corridors, looked at from (m):', *[f'{v:.1f}' for v in seen_shut])
ok = not touched and not gone and (no_way < 0 or still and looked) and all(r in ('gave up', 'called off') if i == no_way else r == 'reached' for i, r in enumerate(results) if i == no_way or w['level'] != 'impossible')
if no_way >= 0: print(f'came as near as {tried:.1f} m to the goal without a way' + ('' if looked else ' = gave up without going to look'))
print(f"{'PASS' if ok else 'FAIL'} {w['level']} {w['seed']}", flush=True)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
f, ax = plt.subplots(figsize=(7, 7)); draw(w, ax); ax.plot([t[1] for t in T], [t[2] for t in T], 'b-', lw=1.2); ax.set_title(f"{w['level']} {w['seed']}: {'PASS' if ok else 'FAIL'} ({', '.join(results)})"); f.savefig(OUT + '/path.png', dpi=80); os._exit(0 if ok else 1)
