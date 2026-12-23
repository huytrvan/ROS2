#!/usr/bin/env python3
"""Fast video from the camera above the ward (FILM=1); the camera follows the robot, a caption says what it does.   python3 film.py OUT.mp4 [WARD_DIR [times faster, default 4]]      Ends on Ctrl+C or kill -INT."""
import json, math, signal, sys, time, threading, cv2, numpy as np
from gz.transport13 import Node
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.boolean_pb2 import Boolean
WARD = sys.argv[2] if len(sys.argv) > 2 else ''; FAST = int(sys.argv[3]) if len(sys.argv) > 3 else 4; out, on, robot, lock = [None, 0], [True], [None], threading.Lock()
BLOCKS = [t['box'] for t in json.load(open(WARD + '/ward.json'))['things'] if t['kind'] == 'block'] if WARD else []; people, trail, text, seen, past = {}, [], ['', 0], set(), []
def doing(t):                              # what is the robot doing? From the last 1.5 s of its true movement, and the errand that ward_check.py writes to now.txt
    try: errand = open(WARD + '/now.txt').read().strip()
    except OSError: return ''
    errand = {'Badge': 'Badge tap (acted)', 'Pick up': 'Nurse picks up, closes lid (acted)', 'Load': 'Load: pharmacist', 'Lower tray': 'Lower tray'}.get(errand, errand)
    if not robot[0] or not errand.startswith(('Drive', 'Approach', 'Return', 'Try', 'To ', 'Back')): return errand
    trail.append((t, *robot[0])); trail[:] = [q for q in trail if t - q[0] < 1.5]; (t0, x0, y0, a0), (_, x, y, a) = trail[0], trail[-1]; dt = max(.2, t - t0); vx, vy = (x - x0)/dt, (y - y0)/dt; m = (a + a0)/2 if abs(a - a0) < 3 else a
    ahead, side, turn = vx*math.cos(m) + vy*math.sin(m), -vx*math.sin(m) + vy*math.cos(m), abs((a - a0 + math.pi) % (2*math.pi) - math.pi)/dt
    for i, b in enumerate(BLOCKS):
        if i not in seen and math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) < 1.5: seen.add(i); return 'Corridor closed: looking for another way'
    if math.hypot(vx, vy) < .04 and turn < .15: how = 'waiting for a person' if any(math.hypot(q[0] - x, q[1] - y) < 1.3 for q in people.values()) else 'standing'
    else: how = 'turning' if math.hypot(vx, vy) < .08 else 'sliding sideways' if abs(side) > 1.5*abs(ahead) else 'driving'
    return f'{errand}: {how}'
def mark(f, t):                            # the robot in bright pink, true size, with an arrow to its front: where it was when this picture was taken
    q = min(past, key=lambda q: abs(q[0] - t))[1] if past else {}
    if len(q) < 2: return
    (cx, cy, _), (x, y, a) = q['film'], q['rmitbot']; h, w = f.shape[:2]; k = w/12
    def px(u, v): return int(w/2 + k*(x + u*math.cos(a) - v*math.sin(a) - cx)), int(h/2 - k*(y + u*math.sin(a) + v*math.cos(a) - cy))
    cv2.fillPoly(f, [np.array([px(*c) for c in ((.17, .205), (.17, -.205), (-.17, -.205), (-.195, -.08), (-.195, .08), (-.17, .205))])], (180, 60, 255), cv2.LINE_AA); cv2.arrowedLine(f, px(0, 0), px(.5, 0), (0, 255, 255), 4, cv2.LINE_AA, tipLength=.35)
def caption(f, t):                         # large white text on a half transparent dark bar at the bottom. A text stays for at least one second of video
    new = doing(t)
    if new != text[0] and (t - text[1] > FAST or not text[0]): text[:] = [new, t]
    h, w = f.shape[:2]; f[h - 70:] = (f[h - 70:]*.45).astype(np.uint8); cv2.putText(f, text[0], (20, h - 24), cv2.FONT_HERSHEY_DUPLEX, 1.15, (255, 255, 255), 2, cv2.LINE_AA)
    s = f'{int(t)//60}:{int(t)%60:02d}   {FAST}x speed'; cv2.putText(f, s, (w - 20 - cv2.getTextSize(s, cv2.FONT_HERSHEY_DUPLEX, 1.0, 2)[0][0], h - 24), cv2.FONT_HERSHEY_DUPLEX, 1.0, (120, 230, 255), 2, cv2.LINE_AA)
def picture(m):
    t = m.header.stamp.sec + m.header.stamp.nsec/1e9; f = cv2.cvtColor(np.frombuffer(m.data, np.uint8).reshape(m.height, m.width, 3), cv2.COLOR_RGB2BGR)
    mark(f, t); caption(f, t)
    with lock:
        if not on[0]: return
        if out[0] is None: out[0] = cv2.VideoWriter(sys.argv[1], cv2.VideoWriter_fourcc(*'mp4v'), 5*FAST, (m.width, m.height))
        out[0].write(f); out[1] += 1
def where(m):
    past.append((m.header.stamp.sec + m.header.stamp.nsec/1e9, {o.name: (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w)) for o in m.pose if o.name in ('film', 'rmitbot')})); del past[:-200]
    for o in m.pose:
        if o.name == 'rmitbot': robot[0] = (o.position.x, o.position.y, 2*math.atan2(o.orientation.z, o.orientation.w))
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
print(out[1], 'pictures', flush=True); import os; os._exit(0)
