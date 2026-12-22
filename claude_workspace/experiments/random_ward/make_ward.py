#!/usr/bin/env python3
"""Random hospital ward for Gazebo.   python3 make_ward.py normal|hard|impossible SEED OUT_DIR      The same level and seed always give the same ward.
normal      map known, nobody walks                          -> every goal must be reached
hard        no map, people walk, one corridor is blocked     -> the goal must be reached the other way round
impossible  no map, people walk, the only door is blocked    -> the robot must look for a way, then stop (by itself or when called off after 3 min), without touching anything
Writes ward.sdf (world), ward.json (goals, boxes, walkers), ward_map.pgm + .yaml (for normal) and ward.png (picture). The robot starts at (0, 0)."""
import heapq, json, math, os, random, sys
BLUE, WHITE, GREY, STEEL, SKIN, RED = '.35 .55 .75', '.93 .93 .93', '.35 .35 .38', '.7 .72 .75', '.85 .65 .5', '.85 .2 .15'
# One list of objects, used again and again. Each part: shape, size, centre (x y z), colour. box = l w h, cyl = radius height, ball = radius.
# The lidar (0.15 m high) sees these parts; the robot bumps into the plain box "hit" (l w h). So every object has a part at lidar height.
OBJECTS = {
 'bed':       dict(hit=(2.0, .9, .9), parts=[('box', (1.96, .86, .25), (0, 0, .2), GREY), ('box', (1.9, .84, .16), (0, 0, .52), WHITE), ('box', (.05, .9, .9), (-.97, 0, .5), BLUE), ('box', (.05, .9, .7), (.97, 0, .4), BLUE), ('box', (.35, .6, .1), (-.7, 0, .64), WHITE),
                                              *[('cyl', (.06, .12), (x, y, .06), GREY) for x in (-.8, .8) for y in (-.35, .35)]]),
 'cabinet':   dict(hit=(.6, .4, 1.2), parts=[('box', (.6, .4, 1.2), (0, 0, .6), WHITE), *[('box', (.5, .02, .3), (0, .205, z), STEEL) for z in (.25, .6, .95)]]),
 'trolley':   dict(hit=(.6, .4, .9), parts=[('box', (.6, .4, .04), (0, 0, z), STEEL) for z in (.15, .5, .85)] + [('cyl', (.02, .9), (x, y, .45), STEEL) for x in (-.27, .27) for y in (-.17, .17)]),
 'wheelchair': dict(hit=(.8, .6, .9), parts=[('box', (.45, .45, .08), (0, 0, .48), BLUE), ('box', (.06, .45, .5), (-.22, 0, .7), BLUE), ('box', (.7, .5, .06), (0, 0, .15), GREY), *[('wheel', (.29, .04), (-.1, y, .29), GREY) for y in (-.27, .27)]]),
 'barrier':   dict(hit=(1.6, .3, 1.0), parts=[('box', (1.6, .06, .2), (0, 0, z), c) for z, c in ((.17, RED), (.5, WHITE), (.83, RED))] + [('box', (.06, .3, 1.0), (x, 0, .5), GREY) for x in (-.75, .75)]),
 'person':    dict(hit=(.5, .5, 1.7), parts=[('cyl', (.08, .8), (0, y, .4), BLUE) for y in (-.11, .11)] + [('cyl', (.17, .6), (0, 0, 1.1), WHITE), ('ball', (.12,), (0, 0, 1.55), SKIN)] + [('cyl', (.05, .55), (0, y, 1.1), WHITE) for y in (-.22, .22)]),
}
ROOM, HALL, LENGTH, SIDE = 2.7, 1.8, 11.0, 1.8            # room depth, corridor width, building length, width of the two side corridors
FITS, TIGHT = .35, .25                                     # a way counts as open if a robot of radius 0.35 fits, as blocked if not even 0.25 does (Nav2 plans with 0.3)
def make(level, seed):
    r = random.Random(f'{level}{seed}'); walls, things, rooms = [], [], []
    def wall(x0, y0, x1, y1): walls.append((min(x0, x1) - .05, max(x0, x1) + .05, min(y0, y1) - .05, max(y0, y1) + .05))
    def put(kind, x, y, turned=False): l, w, h = OBJECTS[kind]['hit']; l, w = (w, l) if turned else (l, w); things.append((kind, x, y, turned, (x - l/2, x + l/2, y - w/2, y + w/2)))
    y1, y2, y3, y4, top = ROOM, ROOM + HALL, 2*ROOM + HALL, 2*ROOM + 2*HALL, 3*ROOM + 2*HALL      # bottom rooms | hall B | middle rooms | hall A | top rooms
    wall(0, 0, LENGTH, 0); wall(0, top, LENGTH, top); wall(0, 0, 0, top); wall(LENGTH, 0, LENGTH, top)
    def row(x0, x1, n, ylo, yhi, door_side):              # n rooms side by side; door_side: which long wall has the doors
        w = (x1 - x0)/n; cut = [x0] + [x0 + w*i + r.uniform(-.3, .3) for i in range(1, n)] + [x1]
        for x in cut: wall(x, ylo, x, yhi)
        for a, b in zip(cut, cut[1:]):
            side = door_side or r.choice(('lo', 'hi')); yd, yo = (ylo, yhi) if side == 'lo' else (yhi, ylo); gap = r.uniform(1.0, 1.2); d = r.choice((a + .3 + gap/2, b - .3 - gap/2))
            wall(a, yd, d - gap/2, yd); wall(d + gap/2, yd, b, yd)
            if not door_side: wall(a, yo, b, yo)
            rooms.append(dict(box=(a, b, ylo, yhi), door=(d, yd), hall='A' if yd in (y3, y4) else 'B', goal=(d, yd + (1.0 if yo > yd else -1.0))))
    row(0, LENGTH, 3, 0, y1, 'hi'); row(SIDE, LENGTH - SIDE, 2, y2, y3, None); row(0, LENGTH, 3, y4, top, 'lo')
    for m in rooms:                                       # furniture: bed along the far side, one or two small things in the other corners
        a, b, lo, hi = m['box']; far = hi if m['door'][1] == lo else lo; s = 1 if far == hi else -1; left = m['door'][0] > (a + b)/2
        bx = a + .15 + 1.0 if left else b - .15 - 1.0; put('bed', bx, far - s*.6)
        cx = b - .4 if left else a + .4; put(r.choice(('cabinet', 'trolley')), cx, far - s*.35)
        if r.random() < .6: put(r.choice(('wheelchair', 'trolley')), a + .55 if left else b - .55, (lo if far == hi else hi) + s*.45)
    start = (.9, (y3 + y4)/2); walkers = []; hallA = [m for m in rooms if m['hall'] == 'A' and m['door'][0] > 5.5]
    if level == 'normal': goals = [m['goal'] for m in r.sample(rooms, 3)] + [start]
    else:
        m = r.choice(hallA); goals = [m['goal']]; dx, dy = m['door']
        if level == 'hard': put('barrier', r.uniform(3.2, min(dx - 1.3, 7.0)), (y3 + y4)/2, True)
        else: put('barrier', dx, dy)
        walkers = [dict(name='person_1', a=(2.5, y1 + .5), b=(LENGTH - 2.5, y1 + .5), speed=round(r.uniform(.7, 1.1), 2)),     # up and down hall B, on one side
                   dict(name='person_2', a=(LENGTH - .45, y1 + .6), b=(LENGTH - .45, y4 - .5), speed=round(r.uniform(.5, .9), 2))]   # up and down the right side corridor
        if level == 'hard': goals.append(start)
    # everything relative to the start of the robot
    sx, sy = start; mv = lambda b: (b[0] - sx, b[1] - sx, b[2] - sy, b[3] - sy); p = lambda q: (round(q[0] - sx, 3), round(q[1] - sy, 3))
    return dict(level=level, seed=seed, walls=[mv(b) for b in walls], things=[dict(kind=k, x=x - sx, y=y - sy, turned=t, box=mv(b)) for k, x, y, t, b in things],
                goals=[p(g) for g in goals], walkers=[{**w, 'a': p(w['a']), 'b': p(w['b'])} for w in walkers], size=mv((0, LENGTH, 0, top)))
RES = .05
def grid(w, grow, skip=()):                               # True = the robot's centre cannot be here
    x0, x1, y0, y1 = w['size']; nx, ny = int((x1 - x0)/RES) + 1, int((y1 - y0)/RES) + 1; g = [[False]*nx for _ in range(ny)]
    for b in w['walls'] + [t['box'] for t in w['things'] if t['kind'] not in skip]:
        for j in range(max(0, int((b[2] - grow - y0)/RES)), min(ny, int((b[3] + grow - y0)/RES) + 2)):
            for i in range(max(0, int((b[0] - grow - x0)/RES)), min(nx, int((b[1] + grow - x0)/RES) + 2)):
                px, py = x0 + i*RES, y0 + j*RES
                if math.hypot(max(b[0] - px, 0, px - b[1]), max(b[2] - py, 0, py - b[3])) <= grow: g[j][i] = True
    return g
def route(w, a, b, skip=(), radius=FITS):                 # shortest way in metres, None = no way
    g = grid(w, radius, skip); x0, y0 = w['size'][0], w['size'][2]; c = lambda p: (round((p[0] - x0)/RES), round((p[1] - y0)/RES)); s, e = c(a), c(b); best = {s: 0}; q = [(0, s)]
    while q:
        d, (i, j) = heapq.heappop(q)
        if (i, j) == e: return d*RES
        if d > best[(i, j)]: continue
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = (i + di, j + dj)
            if 0 <= k[1] < len(g) and 0 <= k[0] < len(g[0]) and not g[k[1]][k[0]] and d + math.hypot(di, dj) < best.get(k, 1e9): best[k] = d + math.hypot(di, dj); heapq.heappush(q, (best[k], k))
def check(w):                                             # is the ward what its level promises?
    p = [(0, 0)] + w['goals']; now = [route(w, a, b) for a, b in zip(p, p[1:])]; free = [route(w, a, b, ('barrier',)) for a, b in zip(p, p[1:])]
    w['route_m'] = [n and round(n, 1) for n in now]; w['route_without_barrier_m'] = [n and round(n, 1) for n in free]
    if None in free: return False
    tight = route(w, p[0], p[1], radius=TIGHT)            # no doubtful gaps next to the barrier
    return {'normal': None not in now, 'hard': None not in now and tight > free[0] + 4, 'impossible': tight is None}[w['level']]
def shape(k, s): return {'box': lambda: f'<box><size>{s[0]} {s[1]} {s[2]}</size></box>', 'ball': lambda: f'<sphere><radius>{s[0]}</radius></sphere>'}.get(k, lambda: f'<cylinder><radius>{s[0]}</radius><length>{s[1]}</length></cylinder>')()
def visuals(kind): return ''.join(f'<visual name="v{i}"><pose>{c[0]} {c[1]} {c[2]} {1.5708 if k == "wheel" else 0} 0 0</pose><geometry>{shape(k, s)}</geometry><material><ambient>{col} 1</ambient><diffuse>{col} 1</diffuse></material></visual>' for i, (k, s, c, col) in enumerate(OBJECTS[kind]['parts']))
def hit(kind): s = OBJECTS[kind]['hit']; return f'<collision name="c"><pose>0 0 {s[2]/2} 0 0 0</pose><geometry>{shape("box", s)}</geometry></collision>'
def sdf(w):
    o = ['<?xml version="1.0"?><sdf version="1.9"><world name="ward"><physics name="p" type="ignored"><max_step_size>0.001</max_step_size><real_time_factor>1</real_time_factor></physics><scene><ambient>.6 .6 .6 1</ambient></scene>',
         '<light name="sun" type="directional"><pose>0 0 10 0 0 0</pose><diffuse>.7 .7 .7 1</diffuse><direction>-.3 .2 -1</direction></light>',
         '<model name="floor"><static>true</static><link name="l"><collision name="c"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry></collision><visual name="v"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry><material><ambient>.75 .8 .8 1</ambient><diffuse>.75 .8 .8 1</diffuse></material></visual></link></model>',
         '<model name="walls"><static>true</static>']
    for i, (a, b, c, d) in enumerate(w['walls']):
        g = f'<geometry>{shape("box", (round(b - a, 3), round(d - c, 3), 1.2))}</geometry>'; o.append(f'<link name="w{i}"><pose>{(a + b)/2:.3f} {(c + d)/2:.3f} .6 0 0 0</pose><collision name="c">{g}</collision><visual name="v">{g}<material><ambient>.9 .9 .85 1</ambient><diffuse>.9 .9 .85 1</diffuse></material></visual></link>')
    o.append('</model>')
    for i, t in enumerate(w['things']): o.append(f'<model name="{t["kind"]}_{i}"><static>true</static><pose>{t["x"]:.3f} {t["y"]:.3f} 0 0 0 {1.5708 if t["turned"] else 0}</pose><link name="l">{hit(t["kind"])}{visuals(t["kind"])}</link></model>')
    for p in w['walkers']: o.append(f'<model name="{p["name"]}"><pose>{p["a"][0]} {p["a"][1]} .01 0 0 0</pose><link name="l"><gravity>false</gravity><inertial><mass>60</mass><inertia><ixx>10</ixx><iyy>10</iyy><izz>2</izz></inertia></inertial>{hit("person")}{visuals("person")}</link><plugin filename="gz-sim-velocity-control-system" name="gz::sim::systems::VelocityControl"/></model>')
    return '\n'.join(o + ['</world></sdf>'])
def save(w, out):
    os.makedirs(out, exist_ok=True); open(out + '/ward.sdf', 'w').write(sdf(w)); json.dump(w, open(out + '/ward.json', 'w'), indent=1); g = grid(w, 0); x0, _, y0, _ = w['size']
    open(out + '/ward_map.pgm', 'wb').write(f'P5\n{len(g[0])} {len(g)}\n255\n'.encode() + bytes(0 if c else 254 for r in reversed(g) for c in r))
    open(out + '/ward_map.yaml', 'w').write(f'image: ward_map.pgm\nresolution: {RES}\norigin: [{x0 - RES/2:.3f}, {y0 - RES/2:.3f}, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n')
def draw(w, ax):
    for b in w['walls']: ax.fill([b[0], b[1], b[1], b[0]], [b[2], b[2], b[3], b[3]], '0.25')
    for t in w['things']: b = t['box']; ax.fill([b[0], b[1], b[1], b[0]], [b[2], b[2], b[3], b[3]], {'barrier': 'tab:red', 'bed': '#9ec3e6'}.get(t['kind'], '0.7'))
    for p in w['walkers']: ax.plot(*zip(p['a'], p['b']), ':', color='tab:orange'); ax.plot(*p['a'], 'o', color='tab:orange')
    ax.plot(0, 0, 'g^', ms=9); [ax.annotate(str(i + 1), g, color='tab:green', weight='bold', ha='center', va='center', bbox=dict(boxstyle='circle', fc='w', ec='tab:green')) for i, g in enumerate(w['goals'])]; ax.set(aspect='equal', title=f"{w['level']} {w['seed']}")
def ward(level, seed):                                    # tries again (still the same for the same seed) until the ward keeps its promise
    for k in range(200):
        w = make(level, f'{seed}.{k}' if k else seed)
        if check(w): w['seed'] = seed; return w
    sys.exit(f'no valid {level} ward for seed {seed}')
if __name__ == '__main__':
    w = ward(sys.argv[1], sys.argv[2]); save(w, sys.argv[3]); print(f"{w['level']} ward {w['seed']}: goals {w['goals']}, shortest way {w['route_m']} m (without the barrier {w['route_without_barrier_m']} m), {len(w['walkers'])} walkers")
    try:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; f, ax = plt.subplots(figsize=(6, 6)); draw(w, ax); f.savefig(sys.argv[3] + '/ward.png', dpi=80)
    except ImportError: pass
