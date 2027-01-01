#!/usr/bin/env python3
"""robot_tests/day.py without the robot: the real rpi.launch.py and ESP32 link, Harry's wheel firmware as a PC program (virtual_esp32), a pretend lidar, lift and camera, and an operator who types.
    python3 try_day.py OUT_DIR WORD [WORD ...]      WORD as for ~/t: air, floor, room, link ...      FAULT=wrong_wheel | lidar_back | lift_switch (then a person moves the tray) | stop_kill (Ctrl+C at the question of `kill`) | no_button (the red button does nothing) | not_yes | stop_link | no_webcam | no_tag, tag_moved (`demo`: the camera sees no tag, or tag 0 hangs 60 cm further away after the map) | new_lift (card and time limit as in the changes for Harry) | new_lift_broken (and its top switch is dead)      needs WS (built copy), ESP32_BIN"""
import json, math, os, pty, re, subprocess, sys, threading, time, tty
import numpy as np, pexpect, rclpy
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import TransformStamped
from sensor_msgs.msg import Image, LaserScan
from tf2_ros import TransformBroadcaster
HERE, OUT, WORDS, FAULT = os.path.dirname(os.path.abspath(__file__)), os.path.abspath(sys.argv[1]), sys.argv[2:], os.environ.get('FAULT', '')
WS = os.environ['WS']; os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(1)
# the room of full_run/pretend_world.py: x1, y1, x2, y2
BOX = [(-1.6, -3.1, 8.6, -3.0), (-1.6, 3.9, 8.6, 4.0), (-1.7, -3.1, -1.6, 4.0), (8.6, -3.1, 8.7, 4.0), (4.0, -3.0, 4.1, .3), (4.0, 1.5, 4.1, 3.9), (1.2, -1.9, 2.4, -1.2), (.8, 2.4, 2.2, 3.1), (6.0, -2.6, 7.2, -1.9), (7.9, 2.0, 8.6, 3.9), (2.9, 2.2, 3.1, 2.4)]
extra = {}                                              # boxes that somebody holds or puts down
# launch file: only the lidar driver is taken out
src = open(f'{WS}/src/rmitbot_bringup/launch/rpi.launch.py').read()
open(f'{OUT}/rpi.launch.py', 'w').write(re.sub(r'(?m)^    rplidar = .*$', f'    rplidar = IncludeLaunchDescription("{OUT}/filter.launch.py", condition=full)', src))
s = open(f'{WS}/src/rmitbot_mapping/launch/rplidar.launch.py').read(); i, j = s.index("        Node(\n            package='rplidar_ros'"), s.index("        Node(\n            package='laser_filters'"); open(f'{OUT}/filter.launch.py', 'w').write(s[:i] + s[j:])
os.makedirs(f'{OUT}/bin', exist_ok=True); open(f'{OUT}/bin/vcgencmd', 'w').write('#!/bin/bash\n[[ $1 == get_throttled ]] && echo throttled=0x0 || echo "     EXT5V_V volt(24)=5.08$((RANDOM % 90 + 10))000V"\n'); os.chmod(f'{OUT}/bin/vcgencmd', 0o755)
# ---- pretend ESP32 for the wheels
esp = subprocess.Popen([os.environ['ESP32_BIN'], f'{OUT}/esp32', f'{OUT}/true.csv'], stdin=subprocess.PIPE, text=True, stdout=open(f'{OUT}/esp32.log', 'w'), stderr=subprocess.STDOUT)
DISTURBED = bool(os.environ.get('ESTOP') or os.environ.get('CTRL_C'))
motor = [1]                                             # 0 = red button pressed: wheels and lift lose power, FAULT=no_button: it does nothing
def button(on):
    if FAULT == 'no_button' and not on: return
    motor[0] = on; hand(f'power {on}')
def hand(text): esp.stdin.write(text + '\n'); esp.stdin.flush()
wheel, height = [0.] * 4, [0.]                      # true speeds rad/s, true height of the tray 0 to 1
def still():                                            # what the eyes of a person say: nothing moves for 0.4 s
    a = [*true, height[0]]; time.sleep(.4); return max(map(abs, wheel)) < .05 and all(abs(p - q) < .002 for p, q in zip(a, [*true, height[0]]))
true = [0., 0., 0.]; shift = [0., 0., 0.]
def follow():
    time.sleep(1); f = open(f'{OUT}/true.csv'); f.seek(0, 2); f.readline()
    while True:
        lines = f.readlines()
        if lines and lines[-1].endswith('\n') and lines[-1].count(',') == 11: q = [*map(float, lines[-1].split(','))]; true[:] = q[-3:]; wheel[:] = q[5:9]
        time.sleep(.01)
threading.Thread(target=follow, daemon=True).start()
def pose():                                             # shift = somebody has carried it back to the start
    c, n = math.cos(shift[2]), math.sin(shift[2]); return shift[0] + c * true[0] - n * true[1], shift[1] + n * true[0] + c * true[1], true[2] + shift[2]
near = [9.]                                             # smallest distance of the outline of the robot (0.39 x 0.41 m) to any wall or box
def clearance():
    x, y, a = pose(); c, n = math.cos(a), math.sin(a); u = np.linspace(-1, 1, 9); e = [(.195 * k, .205 * m) for k in (-1, 1) for m in u] + [(.195 * k, .205 * m) for m in (-1, 1) for k in u]
    return min(math.hypot(max(x1 - px, 0, px - x2), max(y1 - py, 0, py - y2)) for name, (x1, y1, x2, y2) in [(0, b) for b in BOX] + [q for q in extra.copy().items() if q[0] != 'held'] for px, py in [(x + c * i - n * j, y + n * i + c * j) for i, j in e])
def put_at_dock(x=0., y=0., a=0.): shift[2] = a - true[2]; c, n = math.cos(shift[2]), math.sin(shift[2]); shift[0], shift[1] = x - (c * true[0] - n * true[1]), y - (n * true[0] + c * true[1])
def way_ok(a, goal):                                     # did it really go that far in the right direction?
    dx, dy = pose()[0] - a[0], pose()[1] - a[1]; y = a[2] + shift[2]; front, left = math.cos(y) * dx + math.sin(y) * dy, math.cos(y) * dy - math.sin(y) * dx; f, l = (left, front) if test == 'side' or 'moves_way' in q else (front, left)
    ok = abs(f - goal) < .08 and abs(l) < .08; ok or print(f'   WRONG: {test} went {front:.2f} m to the front, {left:.2f} m to the left'); return ok
# ---- pretend lidar and camera
rclpy.init(); node = rclpy.create_node('pretend'); sc = node.create_publisher(LaserScan, '/scan_raw', qos_profile_sensor_data); im = node.create_publisher(Image, '/image_raw', qos_profile_sensor_data); br = TransformBroadcaster(node)
test, side = '', [1, time.monotonic()]                  # the test that runs now. The person of `people`: direction, waits until
def walk():                                             # walks across the way at 0.8 m/s and back. Would come close to the robot: waits 4 s, then walks back. Never stays there for good
    x, y = extra['person'][0] + .15, extra['person'][1] + .15
    if time.monotonic() < side[1]: return
    if math.dist((x, y), pose()[:2]) < .7 and side[0] * (pose()[1] - y) > 0: side[:] = [-side[0], time.monotonic() + 4]; return
    y += side[0] * .8 / 7.3
    if not -1.0 < y < 1.9: side[:] = [-side[0], time.monotonic() + 4]
    extra['person'] = (2.75, y - .15, 3.05, y + .15)
taken = [None]                                          # FAULT=dock_taken: on the way home somebody steps into the dock when the robot is 1.6 m away, and stays 40 s
def in_dock():
    d = math.hypot(*pose()[:2])
    if d > 4 and taken[0] is None: taken[0] = 0
    if taken[0] == 0 and d < 1.6: taken[0] = time.monotonic(); extra['dock'] = (-.15, -.15, .15, .15); print('   [somebody steps into the dock]', flush=True)
    if taken[0] and 'dock' in extra and time.monotonic() - taken[0] > 40: del extra['dock']; print(f'   [the dock is free again, robot {d:.2f} m from it, closest to anything {near[0]:.2f} m]', flush=True)
def walks_behind():                                    # it drives backwards into the dock: somebody walks behind it from the side, 0.8 m/s, stands in the dock for 15 s and walks on
    x, y, a0 = pose(); now = time.monotonic()
    if x > 4: taken[0] = 0
    if taken[0] == 0 and math.hypot(x, y) < .75 and abs(math.remainder(a0, 2 * math.pi)) < 1.2: taken[0] = now; print(f'   [somebody walks behind it, robot {math.hypot(x, y):.2f} m from the dock]', flush=True)
    if taken[0]:
        t = now - taken[0]; q = -1.3 + .8 * t if t < 1.6 else 0. if t < 17 else .8 * (t - 17)
        if t < 19: extra['behind'] = (-.25, q - .08, -.09, q + .08)
        elif 'behind' in extra: del extra['behind']; print(f'   [and is gone, robot {math.hypot(x, y):.2f} m from the dock, closest to anything {near[0]:.2f} m]', flush=True)
def follows():                                         # the person with the red button: always 0.9 m behind it, stops when it stops, stays there while it turns into the dock
    p = pose(); x, y = high.get('red', (-1.2, 0.)); d = math.dist((x, y), p[:2])
    if d > .9 and not (any('Return' in q for q in steps) and math.hypot(*p[:2]) < 1.3): x, y = x + (p[0] - x) * (d - .9) / d, y + (p[1] - y) * (d - .9) / d
    high['red'] = x, y; extra['red'] = (x - .1, y - .1, x + .1, y + .1)
high = {'at': None, 'top': 0., 'old': []}              # the tray on the way to the ward: where it left the bottom, fastest speed of the robot while it is not down
def tray_up():
    now, p = time.monotonic(), pose(); high['old'] = [q for q in high['old'] if now - q[0] < .5] + [(now, p[0], p[1])]
    if height[0] < .02: high['at'] = None
    else:
        t, x, y = high['old'][0]; v = math.hypot(p[0] - x, p[1] - y) / max(now - t, .3)
        if not high['at']: high['at'] = p[:2]; print(f'   [the tray leaves the bottom at {v:.2f} m/s]', flush=True)
        high['top'] = max(high['top'], v)
        if FAULT == 'at_door' and test == 'early' and height[0] > .1 and steps and steps[-1].startswith('Approach') and 'mark' in typed and 'came' not in high:      # somebody steps between the robot and the door while the tray goes up, for 10 s
            g = typed['mark']; d = math.dist(p[:2], g[:2]); high['came'] = now
            x, y = p[0] + (g[0] - p[0]) / d * .65, p[1] + (g[1] - p[1]) / d * .65; extra['at door'] = (x - .15, y - .15, x + .15, y + .15); print(f'   [somebody steps in front of it, {d:.2f} m before the goal, tray at {height[0]:.2f}]', flush=True)
    if 'at door' in extra and now - high['came'] > 10: del extra['at door']; print('   [and walks on]', flush=True)
def scan():
    if test in ('people', 'box', 'empty', 'more', 'nobadge', 'blocked', 'early'): tray_up()
    if FAULT == 'dock_taken' and test in ('people', 'box'): in_dock()
    if 'follows' in FAULT and test in ('people', 'box'): follows()
    if 'walks_behind' in FAULT and test in ('people', 'box'): walks_behind()
    try: walk()
    except KeyError: pass                               # nobody walks in this test
    near[0] = min(near[0], clearance()); x, y, a0 = pose(); c, n = math.cos(a0), math.sin(a0); o = np.array([x + c * .12, y + n * .12]); N = 720; back = math.pi if FAULT == 'lidar_back' else 0
    a = -math.pi + np.arange(N) * 2 * math.pi / N; ux, uy = np.cos(a + a0 + back), np.sin(a + a0 + back); r = np.full(N, np.inf)
    for x1, y1, x2, y2 in BOX + list(extra.copy().values()):
        for p1, q1, p2, q2 in ((x1, y1, x2, y1), (x1, y2, x2, y2), (x1, y1, x1, y2), (x2, y1, x2, y2)):
            if p1 == p2: t = (p1 - o[0]) / np.where(abs(ux) < 1e-9, 1e-9, ux); z = o[1] + t * uy; ok = (t > 0) & (z >= q1) & (z <= q2)
            else: t = (q1 - o[1]) / np.where(abs(uy) < 1e-9, 1e-9, uy); z = o[0] + t * ux; ok = (t > 0) & (z >= p1) & (z <= p2)
            r = np.where(ok & (t < r), t, r)
    r[abs(np.arctan2(np.sin(a + back), -np.cos(a + back))) < math.radians(25)] = .18      # our own mast hides 50 deg behind the lidar
    r = r + rng.normal(0, .004, N); r[(rng.random(N) < .08) | (r > 12)] = np.inf
    m = LaserScan(); m.header.stamp = node.get_clock().now().to_msg(); m.header.frame_id = 'laser_link'; m.angle_min = -math.pi; m.angle_increment = 2 * math.pi / N; m.angle_max = math.pi - m.angle_increment; m.range_min = .15; m.range_max = 12.; m.scan_time = 1 / 7.3; m.ranges = r.astype(np.float32).tolist(); sc.publish(m)
test = ''
def picture():
    m = Image(); m.header.stamp = node.get_clock().now().to_msg(); m.header.frame_id = 'camera'; im.publish(m); t = TransformStamped(); t.header = m.header; t.child_frame_id = 'ward_tag'; t.transform.translation.z = 1.02; t.transform.rotation.w = 1.; x, y, a = pose(); FAULT != 'no_tag' and (test != 'demo' or math.dist((x, y), GOAL[:2]) < .5) and br.sendTransform(t)
    dx, dy = 2.1 - x + (FAULT == 'tag_moved' and test == 'demo') * .6, .3 - y; z, l = math.cos(a) * dx + math.sin(a) * dy - .17, math.cos(a) * dy - math.sin(a) * dx + .02      # tag 0, seen from a camera 17 cm ahead and 2 cm right of the middle
    if FAULT != 'no_tag' and .3 < z < 3 and abs(l) < .5 * z: t = TransformStamped(); t.header = m.header; t.child_frame_id = 'dock_tag'; t.transform.translation.z, t.transform.translation.x = z + rng.normal(0, .01), -l + rng.normal(0, .005); t.transform.rotation.w = 1.; br.sendTransform(t)
node.create_timer(1 / 7.3, scan); {'camera', 'room', 'demo'} & set(WORDS) and node.create_timer(1 / 15, picture); threading.Thread(target=lambda: rclpy.spin(node), daemon=True).start()
# ---- pretend lift, Harry's program: f r s, says raised and lowered once when a switch is reached. 6.5 s for the whole way
a_, b_ = pty.openpty(); tty.setraw(b_); os.set_blocking(a_, False); finger = {}
def lift():
    h, d, was = .5, 0, None; t = began = time.monotonic(); NEW = FAULT.startswith('new_lift')
    while True:
        time.sleep(.01); now = time.monotonic(); h = min(1.02, max(-.02, h + d * motor[0] * (now - t) / 6.5)); t = now; height[0] = h
        top, low = (h >= 1 and FAULT not in ('lift_switch', 'new_lift_broken')) or finger.get('TOP', 0) > now, h <= 0 or finger.get('BOTTOM', 0) > now; at = 'raised' if top else 'lowered' if low else None
        try: got = os.read(a_, 99).decode(errors='ignore')
        except OSError: got = ''
        if NEW and finger.pop('card', 0): os.write(a_, b'badge\r\n')
        if NEW and d and now - began > 10: d = 0; os.write(a_, b'timeout\r\n'); print('   [lift: timeout]', flush=True)
        for c in got:
            if c in 'ul': print(f'   [lock: {"OPEN" if c == "u" else "shut"}, tray at {h:.2f}]', flush=True)
            if c in 'fr' and d != (1 if c == 'f' else -1): began = now
            if c == 'f': d = 0 if top else 1; top and os.write(a_, b'raised\r\n')
            if c == 'r': d = 0 if low else -1; low and os.write(a_, b'lowered\r\n')
            if c == 's': d = 0
        if at and at != was: os.write(a_, at.encode() + b'\r\n'); d = 0
        was = at
threading.Thread(target=lift, daemon=True).start()
# ---- the operator
env = {**os.environ, 'PATH': f'{OUT}/bin:' + os.environ['PATH'], 'RESULTS': f'{OUT}/results', 'ROBOT_LAUNCH': f'{OUT}/rpi.launch.py', 'CAMERA_LAUNCH': 'none' if FAULT == 'no_webcam' else '', 'ESP32_PORT': f'{OUT}/esp32', 'LIFT_PORT': os.ttyname(b_), 'STILL_SECONDS': os.environ.get('STILL_SECONDS', '20'), 'HOME': OUT, 'ROS_HOME': f'{OUT}/ros', 'TERM': 'xterm', 'SCREEN': '1'}
GOAL = (6.6, 1.6, math.pi / 2); GO = [(1.5, .5), (3.0, .9), (5.0, .9), (6.4, .9), GOAL[:2]]; HOME = [(6.4, .9), (5.0, .9), (3.0, .9), (1.5, .5), (0., 0.)]
def keys(child, way, face):                             # drives as the page does: the letter of the held button ten times a second, then 'end'
    end = time.monotonic() + 300; todo = list(way)
    while time.monotonic() < end:
        x, y, a = pose(); time.sleep(.1)
        try:                                            # reads on, as the page does: a full pipe stops the program (and with it the robot)
            while child.read_nonblocking(100000, 0): pass
        except pexpect.TIMEOUT: pass
        if todo:
            d = math.dist((x, y), todo[0]); off = math.remainder(math.atan2(todo[0][1] - y, todo[0][0] - x) - a, 2 * math.pi)
            if d < (.15 if len(todo) > 1 else .07): todo.pop(0); continue
        else:
            off = math.remainder(face - a, 2 * math.pi)
            if abs(off) < .04: break
            if abs(off) < .3: child.sendline('j' if off > 0 else 'l'); time.sleep(.1); child.sendline('k'); time.sleep(.6); continue
        child.sendline('i' if todo and abs(off) < .12 else 'j' if off > 0 else 'l')
    child.sendline('k'); time.sleep(1.5); child.sendline('end'); print(f'   [operator parks, really at {pose()[0]:.2f} {pose()[1]:.2f} {math.degrees(pose()[2]):.0f}]', flush=True)
def seen_from(o):                                       # where the robot is, seen from an earlier place
    x, y, a = pose(); c, n = math.cos(o[2]), math.sin(o[2]); return c * (x - o[0]) + n * (y - o[1]), c * (y - o[1]) - n * (x - o[0])
def held(name):
    x, y, a = pose(); a += {'FRONT': 0, 'LEFT': math.pi / 2}[name]; x, y = x + .75 * math.cos(a), y + .75 * math.sin(a); extra.clear(); extra['held'] = (x - .1, y - .1, x + .1, y + .1)
if 'HAS' in os.environ:                                # HAS='{"mast": false, "lift": false}' = what is on the robot today
    f = f'{OUT}/results/robot.json'; old = json.load(open(f)) if os.path.exists(f) else {}; json.dump({**old, 'has': json.loads(os.environ['HAS'])}, open(f, 'w'))
if WORDS == ['world']:
    open(f'{OUT}/env.json', 'w').write(json.dumps({k: v for k, v in env.items() if os.environ.get(k) != v} | {'PATH': env['PATH']})); print('WORLD READY', flush=True)
    for line in sys.stdin:
        w = line.split()
        if w[:1] == ['spin']: [threading.Timer(t, hand, [f'spin {m}']).start() for t, m in ((0, w[1]), (3, -1))]
        elif w[:1] == ['hold']: held(w[1])
        elif w[:1] == ['free']: extra.clear()
        elif w[:1] == ['dock']: put_at_dock()
        elif w[:1] == ['place']: put_at_dock(float(w[1]), float(w[2]), math.radians(float(w[3])))      # x y degrees
        elif w[:1] == ['person']: extra.update(person=(2.75, -.95, 3.05, -.65))      # walks across the way, until `free`
        elif w[:1] == ['box']: extra['box'] = (2.0, .5, 2.4, .9)
        elif w[:1] == ['where']: print('at', *(f'{v:.2f}' for v in pose()), 'nearest', f'{near[0]:.2f}', flush=True)
    os._exit(0)
press = estop_ = None; bad = 0; start_at = [0, 0, 0]; typed = {}
for word in WORDS:
    print(f'\n########## ~/t {word}', flush=True); t0 = time.monotonic()
    c = pexpect.spawn(sys.executable, ['-u', f'{HERE}/../robot_tests/day.py', word], env=env, encoding='utf8', timeout=int(os.environ.get('WAIT', 330)), codec_errors='replace'); c.logfile_read = open(f'{OUT}/screen_{word}.txt', 'w'); steps = []
    while True:
        try: k = c.expect([r'@(\{[^\r\n]*\})\r?\n', r'>> Press it now', pexpect.EOF, r'=== Test (\w+)'])
        except pexpect.TIMEOUT: print('   HANGS'); bad = 1; c.close(force=True); break
        k, q, card = {1: 3, 2: 6, 3: 7}.get(k, 9), '', {}
        if k == 9:                                      # what the page would show
            card = json.loads(c.match.group(1)).get('card') or {}
            if not card: continue
            q = f'{card["id"]}| {card["text"]}'; k = 2 if card['id'] == 'order' else 8 if card['text'] == 'keys' else 10 if card['kind'] == 'drive' else {'yes': 0, 'choice': 0, 'number': 1, 'text': 1, 'ok': 4, 'step': 5}.get(card['kind'], 9)
            if k == 5: q = card['text']
        time.sleep(.2)
        if k == 6: c.close(); break
        if k == 8:                                      # ~/t keys: wheels, lift, both at once, end
            def hold(key, sec):
                p = pose(); end = time.monotonic() + sec
                while time.monotonic() < end: c.sendline(key); time.sleep(.1)
                time.sleep(1.5); n = pose(); print(f'   [{key} {sec} s: {math.dist(p[:2], n[:2]):.2f} m, {math.degrees(n[2] - p[2]):.0f} deg, tray {height[0]:.2f}]', flush=True)
            hold('i', 2); hold('J', 2); hold('j', 2); hold('i', .05); c.sendline('f'); time.sleep(8); print(f'   [f: tray {height[0]:.2f}]', flush=True); hold('i', 1)
            c.sendline('r'); time.sleep(2); hold('i', .05); c.sendline('r'); time.sleep(8); print(f'   [r: tray {height[0]:.2f}]', flush=True); hold('i', 1)
            if FAULT == 'dead_motor': button(0); hold('i', 2)
            c.sendline('end'); continue
        if k == 10: keys(c, *((GO, GOAL[2]) if card['id'] == 'map_drive' else (HOME, 0) if card['id'] == 'map_home' else ([], pose()[2]))); continue
        if k == 7: test = c.match.group(1); extra.clear(); steps.clear(); taken[0] = None; high.update(at=None, top=0.); high.pop('came', None); high.pop('red', None); test in ('people', 'more') and extra.update(person=(2.75, -.95, 3.05, -.65)); near[0] = 9.; continue
        if k == 0 and FAULT == 'stop_kill' and 'kill_saw' in q and 'stopped' not in typed: typed['stopped'] = 1; c.sendintr(); continue
        if k == 0:
            if 'press the' in q: typed['switch'] = 'TOP' if 'TOP' in q else 'BOTTOM'
            if 'touched|' in q: print(f'   {test}: closest to a wall, box or person {near[0]:.2f} m; fastest while the tray was not down {high["top"]:.2f} m/s', flush=True); high['top'] = 0.
            if q.startswith('power|'): start_at = [*pose()[:2], true[2]]; typed.update(outline=pose()) if test == 'moves' else 0; press and press.cancel(); button(1); 'map' == test and 'goal' in q and typed.update(mark=pose()); near[0] = 9.
            c.sendline(('y' if near[0] <= 0 else 'n') if 'touched|' in q else ('y' if still() else 'n') if any(w in q for w in ('kill_saw', 'stands still', 'stop at once')) else 'x' if 'moves_way|' in q and FAULT == 'diamond' else ('y' if way_ok(start_at, .3) else 'n') if 'straight|' in q or 'moves_way|' in q else 'n' if 'map_tight|' in q or 'goal_near|' in q else 'n' if ('One more' in q and typed.setdefault('more', 0) or ('before that' in q and FAULT != 'no_button') or 'helped|' in q or (FAULT == 'not_yes' and 'power|' in q)) else 'y')
            typed['more'] = typed.get('more', 0) + ('One more' in q)
            if FAULT == 'stop_link' and word == 'link': threading.Timer(11, c.sendintr).start()
        if k == 1:
            if 'utton PRESSED?' in q or 'dock_front' in q: button(0)
            d = math.dist(pose()[:2], start_at[:2])
            if 'traight line' in q: bad |= not way_ok(start_at, 1.)
            if 'Angle to' in q and abs(math.degrees(true[2] - start_at[2]) - 360) > 15: print('   WRONG: not one turn to the left'); bad = 1
            c.sendline(f'{d:.3f}' if 'traight line' in q else f'{math.degrees(true[2] - start_at[2]) - 360:.0f}' if 'Angle to' in q else '1' if 'kg' in q or 'people' in q else '1.0' if 'lens' in q else '74' if 'travel' in q else f'{typed.get("goal", 0):.0f}' if 'goal_off|' in q else f'{100 * seen_from(typed["outline"])[0]:.0f}' if ('dock_front|' in q or 'in FRONT of' in q) else f'{100 * seen_from(typed["outline"])[1]:.0f}' if ('dock_left|' in q or 'to the LEFT of' in q) else f'{100 * math.hypot(*pose()[:2]):.0f}' if 'home_off|' in q else '0' if 'sank' in q else f'{100 * seen_from(typed["outline"])[typed["front"]]:.0f}' if 'off to the side' in q else '')
        if k == 2:
            n = card['fill']['n']; w = n ^ 1 if FAULT == 'wrong_wheel' else n
            for i, m in enumerate((w, -1, w, -1)): threading.Timer((0, 1.6, 3.1, 4.7)[i], hand, [f'spin {m}']).start()      # grips the wheel twice, the wheel stands for about half a second in between, as on 30 Dec
        if k == 3: finger[typed['switch']] = time.monotonic() + .5
        if k == 4:
            if 'otor power OFF' in q or 'ress the red button' in q: button(0)
            if 'DOCK' in q or 'map_dock|' in q: put_at_dock(); typed['outline'] = (0., 0., 0.)
            if 'mark on the floor at the robot' in q: typed['outline'] = pose(); typed['front'] = int('FRONT' in q)
            if 'a square of' in q: typed['outline'] = pose()
            if 'PRESS THE RED' in q: button(0)
            elif 'Press the red button' in q or 'Press the red button' in q.replace('UP. ', ''): press = threading.Timer(.8 if 'goes DOWN' in q else 1.5 if 'goes UP' in q else 3, button, [0]); press.start()
            if 'lidar_box|' in q: held('FRONT' if 'FRONT' in q else 'LEFT'); time.sleep(.5)
            elif not q.startswith('ros|'): extra.pop('held', None)
            if 'box_put|' in q: extra['box'] = (2.0, .5, 2.4, .9)
            start_at = [*pose()[:2], true[2]]; c.sendline('')
            if 'LIFT it' in q: pass
            if 'Mark which way' in q: hand('carry 1.5708'); time.sleep(2.5)
        if k == 5:
            if q == 'Raise tray' and high['at']: print(f'   [the tray left the bottom {math.dist(high["at"], pose()[:2]):.2f} m before, is at {height[0]:.2f} now]', flush=True)
            if q == 'Badge': typed['goal'] = 100 * math.dist(pose()[:2], typed['mark'][:2])
            steps.append(q); print(f'   {time.monotonic() - t0:4.0f} s {q}', flush=True)
            if os.environ.get('CTRL_C') == q: c.sendintr()
            if q == 'Drive to ward' and 'ESTOP' in os.environ:      # ESTOP="8 20", "8 20 stop" or "8 20 quick" (both Ctrl+C at once), "8 0 dead" (deliver.py is killed): emergency stop 8 s after the start, released 20 s later, with "stop" the program is ended in between
                def estop(after, held_, stop=''):
                    say = lambda text: print(f'   [{text}, really at {pose()[0]:.2f} {pose()[1]:.2f}, t={time.time() - 1.7e9:.2f}]', flush=True)
                    time.sleep(float(after))
                    if stop == 'dead': [os.kill(int(p), 9) for p in subprocess.run(['pgrep', '-f', '/deliver.py'], capture_output=True, text=True).stdout.split() if f'{OUT}/results' in open(f'/proc/{p}/environ', errors='replace').read()]; say('deliver.py KILLED while driving'); [(time.sleep(1), say(f'{i + 1} s later')) for i in range(4)]; return
                    say('EMERGENCY STOP: only the motors lose power'); hand('power 0')
                    if stop: time.sleep(3); c.sendintr(); time.sleep(.15 if stop == 'quick' else 2); c.sendintr()
                    time.sleep(float(held_) - (5 if stop else 0)); say('button released, switch still ON'); hand('power 1'); time.sleep(3); say('3 s later')
                estop_ = threading.Thread(target=estop, args=os.environ.pop('ESTOP').split(), daemon=True); estop_.start()
            if q == 'Drive to ward' and test == 'blocked': extra['door'] = (4.0, .3, 4.1, 1.5)
            def person(q=q, word=test):
                if FAULT == 'lift_switch' and q in ('Load', 'Raise tray', 'Lower tray'): time.sleep(2); c.sendline('d' if q == 'Lower tray' else 'u')      # the Pi must not move the tray now: a person does
                if card.get('tap'): time.sleep(5); c.sendline('go')           # without the mast: one button
                elif not (q == 'Badge' and (word == 'nobadge' or FAULT.startswith('new_lift'))):
                    for letter, _ in card.get('keys') or []: time.sleep(4 if letter in 'ou' else 2); c.sendline(letter)
                if q == 'Badge' and word != 'nobadge' and FAULT.startswith('new_lift'): time.sleep(2); finger.update(card=1)
            threading.Thread(target=person, daemon=True).start()
    typed.pop('more', 0); print(f'   {word}: ended with {c.exitstatus} after {time.monotonic() - t0:.0f} s', flush=True); extra.clear()
    bad |= c.exitstatus != 0
estop_ and estop_.join(60)                              # else nobody sees whether the robot jumps when the button is released
try: rows = open(f'{OUT}/results/results.csv').read()
except OSError: rows = ''
import csv, io
last = {}
for q in csv.DictReader(io.StringIO(rows)): print(f'{q["test"]:12s}{q["run"]:3s}{q["verdict"]:8s}{q["numbers"][:330]}'); last[q['test'], q['run']] = q['verdict']
if not FAULT and not DISTURBED: bad |= any(v not in ('PASS', 'LOOK') for v in last.values())       # with a fault a FAIL is wanted: read the lines
subprocess.run([sys.executable, f'{HERE}/../robot_tests/day.py', 'off'], env=env, input='y\n', text=True, stdout=subprocess.DEVNULL); esp.kill(); print('END', 'PASS' if not bad else 'FAIL'); sys.stdout.flush(); os._exit(bad)
