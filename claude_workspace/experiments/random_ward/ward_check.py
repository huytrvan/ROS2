#!/usr/bin/env python3
"""Used by run.sh: moves the people, sends the goals to Nav2 and gives the verdict. Positions are Gazebo's true ones. ward_check.py WARD_DIR OUT_DIR"""
import json, math, os, sys, threading, time
import rclpy
from rclpy.action import ActionClient
from geometry_msgs.msg import PoseWithCovarianceStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from gz.transport13 import Node as Gz
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.twist_pb2 import Twist
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener
from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.entity_factory_pb2 import EntityFactory
from gz.msgs10.entity_pb2 import Entity
import signal, subprocess
from make_ward import draw
WARD, OUT = sys.argv[1:3]; w = json.load(open(WARD + '/ward.json')); BOXES = w['walls'] + [t['box'] for t in w['things']]
HX, HY, PERSON = .17, .18, .25             # half length and width of the robot over its wheels, radius of a person
pos, track = {}, []                        # name -> (x, y, yaw); list of (time, x, y, distance to things, distance to people)
gz = Gz(); rclpy.init(); n = rclpy.create_node('ward_check')
def outline(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return [(x + c*u - s*v, y + s*u + c*v) for i in range(-2, 3) for u, v in ((HX, i*HY/2), (-HX, i*HY/2), (i*HX/2, HY), (i*HX/2, -HY))]
def poses(m):
    for o in m.pose:
        if o.name == 'rmitbot' or o.name.startswith('person'): pos[o.name] = (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w))
def people():                              # walk between a and b; stop when the robot is right in front, like a polite nurse
    pub = {p['name']: gz.advertise(f"/model/{p['name']}/cmd_vel", Twist) for p in w['walkers']}; target = {p['name']: 'b' for p in w['walkers']}
    while True:
        for p in w['walkers']:
            if p['name'] not in pos or 'rmitbot' not in pos: continue
            x, y, _ = pos[p['name']]; tx, ty = p[target[p['name']]]; d = math.hypot(tx - x, ty - y)
            if d < .15: target[p['name']] = 'a' if target[p['name']] == 'b' else 'b'; continue
            ux, uy = (tx - x)/d, (ty - y)/d; rx, ry = pos['rmitbot'][0] - x, pos['rmitbot'][1] - y; ahead, aside = rx*ux + ry*uy, abs(rx*uy - ry*ux)
            v = 0 if 0 < ahead < 1.0 and aside < .5 else p['speed']; m = Twist(); m.linear.x, m.linear.y = v*ux, v*uy; pub[p['name']].publish(m)
        time.sleep(.1)
def watch():
    while True:
        if 'rmitbot' in pos:
            r = pos['rmitbot']; pts = outline(*r); box = min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in BOXES for x, y in pts)
            man = min([math.hypot(q[0] - x, q[1] - y) - PERSON for k, q in pos.items() if k != 'rmitbot' for x, y in pts] or [9]); track.append((time.time(), r[0], r[1], box, man, r[2]))
        time.sleep(.05)
tf = Buffer(); listener = TransformListener(tf, n); wrong = [(0, 0)]      # (how far off the robot thinks it is, when)
def believe():                             # compare where the robot thinks it is (map frame) with where it is
    while True:
        try: q = tf.lookup_transform('map', 'base_footprint', Time()).transform.translation; wrong.append((math.hypot(q.x - pos['rmitbot'][0], q.y - pos['rmitbot'][1]), time.time()))
        except Exception: pass
        time.sleep(.2)
def until(f, t):
    e = time.time() + t
    while time.time() < e:
        if f(): return True
        time.sleep(.05)
    return False
gz.subscribe(Pose_V, '/world/ward/pose/info', poses)
init = n.create_publisher(PoseWithCovarianceStamped, '/initialpose', 1); nav = ActionClient(n, NavigateToPose, 'navigate_to_pose'); state = n.create_client(GetState, '/bt_navigator/get_state')
for f in (lambda: rclpy.spin(n), people, watch, believe): threading.Thread(target=f, daemon=True).start()
def active():
    if not state.wait_for_service(1.0): return False
    f = state.call_async(GetState.Request()); return until(f.done, 3) and f.result().current_state.id == 3
if w['level'] == 'normal':                 # known map: tell AMCL where the robot starts
    until(lambda: init.get_subscription_count() > 0, 30); m = PoseWithCovarianceStamped(); m.header.frame_id = 'map'; m.pose.pose.orientation.w = 1.0; m.pose.covariance[0] = m.pose.covariance[7] = .05; m.pose.covariance[35] = .02
    for _ in range(3): init.publish(m); time.sleep(1)
if not until(active, 60): print('NOT STARTED: Nav2 not active after 60 s', flush=True); os._exit(2)
time.sleep(3); results = []; tried = 99; begin = time.time()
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
for i, (x, y) in enumerate(w['goals']):
    g = NavigateToPose.Goal(); g.pose.header.frame_id = 'map'; g.pose.pose.position.x, g.pose.pose.position.y, g.pose.pose.orientation.w = x, y, 1.0; info = {'r': 0}
    f = nav.send_goal_async(g, lambda m: info.update(r=max(info['r'], m.feedback.number_of_recoveries))); t0 = time.time(); limit = 180 if w['level'] == 'impossible' else 60 + 6*w['route_m'][i]
    if not until(f.done, 10) or not f.result().accepted: res = 'refused'
    else:
        r = f.result().get_result_async(); res = {4: 'reached', 6: 'gave up'}.get(r.result().status, '?') if until(r.done, limit) else 'too slow'
        if res == 'too slow':               # call it off, as the delivery program will have to
            f.result().cancel_goal_async(); time.sleep(3); res = 'called off' if w['level'] == 'impossible' else res
    T = [t for t in track if t[0] >= t0]; far = math.hypot(T[-1][1] - x, T[-1][2] - y); drove = sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(T, T[1:]))
    tried = min([tried] + [math.hypot(t[1] - x, t[2] - y) for t in T])
    if res == 'reached' and far > .35: res = 'wrong place'
    results.append(res); print(f"goal {i + 1}: {res} after {T[-1][0] - t0:.0f} s, drove {drove:.1f} m (shortest {w['route_m'][i] or '-'}), {far*100:.0f} cm from the goal, {info['r']} recoveries", flush=True)
time.sleep(2); T = [t for t in track if t[0] >= begin]; thing, man = min(t[3] for t in T), min(t[4] for t in T); still = math.hypot(T[-1][1] - T[-20][1], T[-1][2] - T[-20][2]) < .02; touched = thing <= 0 or man <= 0
names = ['wall']*len(w['walls']) + [t['kind'] for t in w['things']]; near = min(T, key=lambda t: t[3])     # where, and against what
gap = [min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for x, y in outline(near[1], near[2], near[5])) for b in BOXES]
off, when = max(v for v in wrong if v[1] >= begin or not v[1]); print(f'the robot was wrong about its own place by at most {off*100:.0f} cm (at {max(0, when - begin):.0f} s)')
print(f'closest thing: {names[gap.index(min(gap))]} at {near[0] - begin:.0f} s, robot at ({near[1]:.2f}, {near[2]:.2f}), heading {math.degrees(near[5]):.0f} deg')
open(OUT + '/track.csv', 'w').write('t,x,y,to_thing,to_person,heading\n' + ''.join(f'{t[0] - begin:.2f},' + ','.join(f'{v:.3f}' for v in t[1:]) + '\n' for t in T))
print(f'closest to a thing {thing*100:.0f} cm' + (f', to a person {man*100:.0f} cm' if w['walkers'] else '') + (', TOUCHED' if touched else ''))
ok = not touched and (results[0] in ('gave up', 'called off') and still and tried < 3.5 if w['level'] == 'impossible' else all(r == 'reached' for r in results))
if w['level'] == 'impossible': print(f'came as near as {tried:.1f} m to the goal' + ('' if tried < 3.5 else ' = gave up without going to look'))
print(f"{'PASS' if ok else 'FAIL'} {w['level']} {w['seed']}", flush=True)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
f, ax = plt.subplots(figsize=(7, 7)); draw(w, ax); ax.plot([t[1] for t in T], [t[2] for t in T], 'b-', lw=1.2); ax.set_title(f"{w['level']} {w['seed']}: {'PASS' if ok else 'FAIL'} ({', '.join(results)})"); f.savefig(OUT + '/path.png', dpi=80); os._exit(0 if ok else 1)
