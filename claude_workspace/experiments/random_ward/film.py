#!/usr/bin/env python3
"""Fast video from the camera above the ward (FILM=1); the camera follows the robot, a caption says what it does. Beside it: RViz from behind the robot (run.sh starts it on the hidden screen $RVIZ).   python3 film.py OUT.mp4 [WARD_DIR [times faster, default 4]]      Ends on Ctrl+C or kill -INT."""
import json, math, os, signal, sys, time, threading, cv2, numpy as np
from PIL import ImageGrab
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.boolean_pb2 import Boolean
WARD = sys.argv[2] if len(sys.argv) > 2 else ''; FAST = int(sys.argv[3]) if len(sys.argv) > 3 else 4; out, on, robot, lock = [None, 0], [True], [None], threading.Lock()
BLOCKS = [t['box'] for t in json.load(open(WARD + '/ward.json'))['things'] if t['kind'] == 'block'] if WARD else []; people, trail, text, seen, past = {}, [], ['', 0], set(), []
last = ['Starting']
def doing(t):                              # what is the robot doing? From the last 1.5 s of its true movement, and the errand that ward_check.py writes to now.txt
    try: errand = open(WARD + '/now.txt').read().strip() or last[0]      # empty = just being written
    except OSError: errand = last[0]
    last[0] = errand
    errand = {'Badge': 'Badge tap (acted)', 'Pick up': 'Nurse picks up, closes lid (acted)', 'Load': 'Load: pharmacist', 'Lower tray': 'Lower tray'}.get(errand, errand)
    if not robot[0] or ': ' in errand or not errand.startswith(('Drive', 'Approach', 'Return', 'Try', 'To ', 'Back')): return errand
    trail.append((t, *robot[0])); trail[:] = [q for q in trail if t - q[0] < 1.5]; (t0, x0, y0, a0), (_, x, y, a) = trail[0], trail[-1]; dt = max(.2, t - t0); vx, vy = (x - x0)/dt, (y - y0)/dt; m = (a + a0)/2 if abs(a - a0) < 3 else a
    ahead, side, turn = vx*math.cos(m) + vy*math.sin(m), -vx*math.sin(m) + vy*math.cos(m), abs((a - a0 + math.pi) % (2*math.pi) - math.pi)/dt
    for i, b in enumerate(BLOCKS):
        if i not in seen and math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) < 1.5: seen.add(i); return 'Corridor closed: looking for another way'
    if math.hypot(vx, vy) < .04 and turn < .15: how = 'waiting for a person' if any(math.hypot(q[0] - x, q[1] - y) < 1.3 for q in people.values()) else 'standing'
    else: how = 'turning' if math.hypot(vx, vy) < .08 else 'sliding sideways' if abs(side) > 1.5*abs(ahead) else ''
    return f'{errand}: {how}' if how else errand
def mark(f, t):                            # the robot in bright pink, true size, with an arrow to its front: where it was when this picture was taken
    q = min(past, key=lambda q: abs(q[0] - t))[1] if past else {}
    if len(q) < 2: return
    (cx, cy, _), (x, y, a) = q['film'], q['rmitbot']; h, w = f.shape[:2]; k = w/10
    def px(u, v): return int(w/2 + k*(x + u*math.cos(a) - v*math.sin(a) - cx)), int(h/2 - k*(y + u*math.sin(a) + v*math.cos(a) - cy))
    cv2.fillPoly(f, [np.array([px(*c) for c in ((.17, .205), (.17, -.205), (-.17, -.205), (-.195, -.08), (-.195, .08), (-.17, .205))])], (180, 60, 255), cv2.LINE_AA); cv2.arrowedLine(f, px(0, 0), px(.5, 0), (0, 255, 255), 4, cv2.LINE_AA, tipLength=.35)
fine, driven, top = [], [0.0], [0.0]        # (time, x, y) of the last second; metres driven; largest acceleration so far
def measure(t, x, y):                      # true speed and acceleration (speeding up, braking and curves together) from Gazebo's positions
    if fine and t - fine[-1][0] < .019: return
    if fine: d = math.hypot(x - fine[-1][1], y - fine[-1][2]); driven[0] += d if d > .0005 else 0
    fine.append((t, x, y)); fine[:] = [q for q in fine if t - q[0] < 1.0]
def numbers():                             # speed over 0.2 s, acceleration over 0.4 s: the largest of the last second, so that it can be read
    q = list(fine)
    if len(q) < 8: return 0, 0
    T, X, Y = map(np.array, zip(*q)); at = lambda u: np.array([np.interp(u, T, X), np.interp(u, T, Y)]); end = T[-1]; v = lambda u: (at(u) - at(u - .2))/.2
    acc = [np.hypot(*(v(u) - v(u - .2)))/.2 for u in np.arange(T[0] + .4, end, .05)]; a = float(max(acc, default=0)); top[0] = max(top[0], a if driven[0] > .05 else 0); return float(np.hypot(*v(end))), a
def caption(f, t):                         # a bar under the picture: what it does, and speed, acceleration, distance. A text stays for at least half a second of video
    new = doing(t)
    if new != text[0] and (t - text[1] > FAST/2 or not text[0]): text[:] = [new, t]
    h, w = f.shape[:2]; f = cv2.copyMakeBorder(f, 0, 110, 0, 0, cv2.BORDER_CONSTANT, value=(35, 30, 25)); F = cv2.FONT_HERSHEY_DUPLEX; v, a = numbers()
    cv2.putText(f, text[0], (20, h + 42), F, 1.15, (255, 255, 255), 2, cv2.LINE_AA)
    s = f'{int(t)//60}:{int(t)%60:02d}   video {FAST}x'; cv2.putText(f, s, (w - 20 - cv2.getTextSize(s, F, 1.0, 2)[0][0], h + 42), F, 1.0, (120, 230, 255), 2, cv2.LINE_AA)
    for x, s, c in ((20, f'Speed {v:.2f} m/s', (255, 255, 255)), (420, f'Acceleration {a:.2f} m/s2', (255, 255, 255) if a <= .5 else (80, 220, 255) if a <= .75 else (80, 80, 255)), (980, f'highest {top[0]:.2f} (limit 0.75)', (190, 190, 190)), (1500, f'Driven {driven[0]:.1f} m', (255, 255, 255))): cv2.putText(f, s, (x, h + 92), F, 1.0, c, 2 if c != (190, 190, 190) else 1, cv2.LINE_AA)
    return f
def label(f, x, text): cv2.rectangle(f, (x, 0), (x + 20 + cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, .8, 1)[0][0], 40), (40, 40, 40), -1); cv2.putText(f, text, (x + 10, 28), cv2.FONT_HERSHEY_DUPLEX, .8, (255, 255, 255), 1, cv2.LINE_AA)
def rviz(h):                               # the same moment in RViz, without its menu and tool bar
    try: q = cv2.cvtColor(np.array(ImageGrab.grab(xdisplay=os.environ['RVIZ'])), cv2.COLOR_RGB2BGR)
    except Exception: return np.zeros((h, 900, 3), np.uint8)
    q = q[TOP:TOP + h, :900]; return cv2.copyMakeBorder(q, 0, h - q.shape[0], 0, 900 - q.shape[1], cv2.BORDER_CONSTANT)
TOP = int(os.environ.get('RVIZ_TOP', 70))
def picture(m):
    t = m.header.stamp.sec + m.header.stamp.nsec/1e9; f = cv2.cvtColor(np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3), cv2.COLOR_RGB2BGR)
    mark(f, t)
    if os.environ.get('RVIZ'): f = np.hstack([f, np.zeros((f.shape[0], 6, 3), np.uint8), rviz(f.shape[0])]); label(f, 0, 'Gazebo: from above'); label(f, m.width + 6, 'RViz: what the robot sees (red = lidar, green = route)')
    f = caption(f, t)
    with lock:
        if not on[0]: return
        if out[0] is None: out[0] = cv2.VideoWriter(sys.argv[1], cv2.VideoWriter_fourcc(*'mp4v'), 5*FAST, (f.shape[1], f.shape[0]))
        out[0].write(f); out[1] += 1
def where(m):
    past.append((m.header.stamp.sec + m.header.stamp.nsec/1e9, {o.name: (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w)) for o in m.pose if o.name in ('film', 'rmitbot')})); del past[:-200]
    for o in m.pose:
        if o.name == 'rmitbot': robot[0] = (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w)); measure(m.header.stamp.sec + m.header.stamp.nsec/1e9, *robot[0][:2])
        elif o.name.startswith('person'): people[o.name] = (o.position.x, o.position.y)
n = Node(); n.subscribe(Image, '/film', picture); n.subscribe(Pose_V, '/world/ward/pose/info', where)
def stop(*_): on[0] = False
signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop); cam = None
while on[0]:
    time.sleep(.1)
    if robot[0]:
        cam = robot[0][:2] if cam is None else tuple(c + .3*(r - c) for c, r in zip(cam, robot[0])); p = Pose(); p.name = 'film'; p.position.x, p.position.y, p.position.z = *cam, 60; p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w = -.5, .5, .5, .5
        n.request('/world/ward/set_pose', p, Pose, Boolean, 200)
with lock: out[0] and out[0].release()
print(out[1], 'pictures', flush=True); os._exit(0)
