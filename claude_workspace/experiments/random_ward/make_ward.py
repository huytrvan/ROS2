#!/usr/bin/env python3
"""Random hospital ward for Gazebo.   python3 make_ward.py normal|hard|impossible|hospital_normal|hospital_hard|hospital_impossible SEED OUT_DIR      The same level and seed always give the same ward.
normal      map known, nobody walks                          -> every goal must be reached
hard        no map, people walk, one corridor is blocked, door strips and cable covers on the floor (10 to 12.7 mm) -> the goal must be reached the other way round
impossible  as hard, but the only door is blocked    -> the robot must look for a way, then stop (by itself or when called off after 3 min), without touching anything
Writes ward.sdf (world), ward.json (goals, boxes, walkers), ward_map.pgm + .yaml (for normal) and ward.png (picture). The robot starts at (0, 0)."""
import heapq, json, math, os, random, sys
BLUE, WHITE, GREY, STEEL, SKIN, RED = '.35 .55 .75', '.93 .93 .93', '.35 .35 .38', '.7 .72 .75', '.85 .65 .5', '.85 .2 .15'
WOOD, GREEN = '.85 .55 .2', '.2 .6 .5'      # racks, counters: strong colours on a dark floor, for the film
# One list of objects, used again and again. Each part: shape, size, centre (x y z), colour. box = l w h, cyl = radius height, ball = radius.
# Furniture: its back is on the +y side (bed: head on the -x side). "turned" = how many quarter turns to the left.
# The lidar (0.15 m high) sees these parts; the robot bumps into the plain box "hit" (l w h). So every object has a part at lidar height.
def rack(l, n, d=.4):                                            # medicine rack, open on both sides: n places next to each other, 4 levels above each other
    return dict(hit=(l, d, 1.8), parts=[('box', (l, d, .05), (0, 0, z), WOOD) for z in (.15, .5, .85, 1.2, 1.55)] + [('box', (.04, d, 1.8), (min(max(l*(k/n - .5), .02 - l/2), l/2 - .02), 0, .9), STEEL) for k in range(n + 1)]
                + [('box', (.3, .3, .18), (l*((k + .5)/n - .5), 0, z + .115), (RED, BLUE, STEEL)[(k + m) % 3]) for k in range(n) for m, z in enumerate((.15, .5, .85, 1.2))])
def counter(l): return dict(hit=(l, .5, 1.0), parts=[('box', (l, .5, 1.0), (0, 0, .5), GREEN)])
OBJECTS = {
 'bed':       dict(hit=(2.0, .9, .9), parts=[('box', (1.96, .86, .25), (0, 0, .2), GREY), ('box', (1.9, .84, .16), (0, 0, .52), WHITE), ('box', (.05, .9, .9), (-.97, 0, .5), BLUE), ('box', (.05, .9, .7), (.97, 0, .4), BLUE), ('box', (.35, .6, .1), (-.7, 0, .64), WHITE),
                                              *[('cyl', (.06, .12), (x, y, .06), GREY) for x in (-.8, .8) for y in (-.35, .35)]]),
 'cabinet':   dict(hit=(.6, .4, 1.2), parts=[('box', (.6, .4, 1.2), (0, 0, .6), WHITE), *[('box', (.5, .02, .3), (0, -.205, z), STEEL) for z in (.25, .6, .95)]]),
 'trolley':   dict(hit=(.6, .4, .9), parts=[('box', (.6, .4, .04), (0, 0, z), STEEL) for z in (.15, .5, .85)] + [('cyl', (.02, .9), (x, y, .45), STEEL) for x in (-.27, .27) for y in (-.17, .17)]),
 'wheelchair': dict(hit=(.8, .6, .9), parts=[('box', (.45, .45, .08), (0, 0, .48), BLUE), ('box', (.06, .45, .5), (-.22, 0, .7), BLUE), ('box', (.7, .5, .06), (0, 0, .15), GREY), *[('wheel', (.29, .04), (-.1, y, .29), GREY) for y in (-.27, .27)]]),
 'barrier':   dict(hit=(1.6, .3, 1.0), parts=[('box', (1.6, .06, .2), (0, 0, z), c) for z, c in ((.17, RED), (.5, WHITE), (.83, RED))] + [('box', (.06, .3, 1.0), (x, 0, .5), GREY) for x in (-.75, .75)]),
 'chair':     dict(hit=(.45, .45, .85), parts=[('box', (.45, .45, .05), (0, 0, .45), BLUE), ('box', (.45, .04, .4), (0, .2, .68), BLUE)] + [('cyl', (.015, .45), (x, y, .225), STEEL) for x in (-.2, .2) for y in (-.2, .2)]),
 'stretcher': dict(hit=(1.9, .7, .9), parts=[('box', (1.8, .6, .06), (0, 0, .75), WHITE), ('box', (1.6, .5, .05), (0, 0, .2), STEEL)] + [('cyl', (.03, .75), (x, y, .375), STEEL) for x in (-.8, .8) for y in (-.27, .27)]),
 'window':    dict(hit=(1.7, .6, 1.05), parts=[('box', (1.7, .6, 1.05), (0, 0, .525), WHITE)]),     # counter in an opening of the wall
 'toilet':    dict(hit=(.4, .65, .8), parts=[('box', (.38, .45, .42), (0, -.1, .21), WHITE), ('box', (.4, .18, .8), (0, .23, .4), WHITE)]),
 'basin':     dict(hit=(.5, .4, .9), parts=[('box', (.5, .4, .15), (0, 0, .82), WHITE), ('box', (.15, .15, .75), (0, .1, .37), WHITE)]),
 'sofa':      dict(hit=(1.6, .7, .8), parts=[('box', (1.6, .7, .42), (0, 0, .21), BLUE), ('box', (1.6, .15, .4), (0, .27, .6), BLUE)]),
 'table':     dict(hit=(1.2, .7, .75), parts=[('box', (1.2, .7, .04), (0, 0, .73), WHITE)] + [('cyl', (.03, .7), (x, y, .35), STEEL) for x in (-.5, .5) for y in (-.28, .28)]),
 'shelf':     dict(hit=(1.6, .4, 1.8), parts=[('box', (1.6, .4, .1), (0, 0, z), WHITE) for z in (.15, .6, 1.1, 1.6)] + [('box', (.04, .4, 1.8), (x, 0, .9), STEEL) for x in (-.78, .78)] + [('box', (.3, .25, .2), (x, 0, z + .15), c) for z in (.6, 1.1) for x, c in ((-.5, RED), (0, BLUE), (.45, STEEL))]),     # medicine
 'drop_tall': dict(hit=(.4, .3, .5), parts=[('box', (.4, .3, .5), (0, 0, .25), '.7 .55 .35')]),     # things that fall in front of the robot: the lidar (0.15 m) sees this one
 'drop_low':  dict(hit=(.4, .3, .08), parts=[('box', (.4, .3, .08), (0, 0, .04), '.7 .55 .35')]),    # and not this one
 'desk_side': dict(hit=(3.4, .6, 1.1), parts=[('box', (3.4, .6, 1.1), (0, 0, .55), WHITE)]),       # nurse station: two sides and a front. Gates between the sides and the staff room
 'desk_front': dict(hit=(2.0, .6, 1.1), parts=[('box', (2.0, .6, 1.1), (0, 0, .55), WHITE)]),
 'reception': dict(hit=(2.4, .6, 1.1), parts=[('box', (2.4, .6, 1.1), (0, 0, .55), BLUE)]),
 'desk_wing': dict(hit=(.85, .5, 1.1), parts=[('box', (.85, .5, 1.1), (0, 0, .55), BLUE)]),       # reception: a short counter on both sides, then a swing gate
 'maintenance': dict(hit=(1.6, .8, 1.0), parts=[('box', (1.6, .05, .2), (0, -.37, z), c) for z, c in ((.17, RED), (.5, WHITE), (.83, RED))] + [('box', (.05, .75, .2), (x, 0, z), RED) for x in (-.77, .77) for z in (.17, .83)]
                                                 + [('box', (.4, .1, 1.0), (-.3, .1, .5), STEEL), ('box', (.5, .25, .25), (.35, .1, .13), BLUE)]),     # repair work: red and white boards around a ladder and a toolbox
 'block':     dict(hit=(1.6, 2.2, 1.0), parts=[('box', (.05, 2.2, .2), (x, 0, z), c) for x in (-.77, .77) for z, c in ((.17, RED), (.5, WHITE), (.83, RED))] + [('box', (1.5, .05, .2), (0, y, .17), RED) for y in (-1.07, 1.07)]
                                                 + [('box', (.4, .1, 1.0), (-.3, .3, .5), STEEL), ('box', (.5, .25, .25), (.35, -.3, .13), BLUE)]),     # the same over the whole corridor
 'person':    dict(hit=(.5, .5, 1.7), parts=[('cyl', (.08, .8), (0, y, .4), BLUE) for y in (-.11, .11)] + [('cyl', (.17, .6), (0, 0, 1.1), WHITE), ('ball', (.12,), (0, 0, 1.55), SKIN)] + [('cyl', (.05, .55), (0, y, 1.1), WHITE) for y in (-.22, .22)]),
}
OBJECTS['bed_out'] = dict(hit=OBJECTS['bed']['hit'], parts=OBJECTS['bed']['parts'] + [('box', (1.2, .5, .16), (.2, 0, .67), BLUE), ('ball', (.12,), (-.65, 0, .78), SKIN)])      # a patient who waits in the corridor to change rooms
OBJECTS['person_slim'] = dict(hit=(.4, .4, 1.7), parts=OBJECTS['person']['parts'])      # the pharmacist, between the racks
ROOM, HALL, LENGTH, SIDE = 2.7, 1.8, 11.0, 1.8            # room depth, corridor width, building length, width of the two side corridors
FITS, TIGHT = .35, .25                                     # a way counts as open if a robot of radius 0.35 fits, as blocked if not even 0.25 does (Nav2 plans with 0.3)
def make(level, seed):
    if level.startswith('hospital_'): import hospital; return hospital.make(seed, OBJECTS, level)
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
    bumps = []                                            # (x, y, length, across the x direction?, height): a strip in every door, two cable covers across the corridors. The lidar cannot see them
    if level != 'normal':
        bumps = [(m['door'][0], m['door'][1], 1.0, False, round(r.uniform(.010, .0127), 4)) for m in rooms]
        bumps += [(r.uniform(2.6, 8.4), (a + b)/2, HALL - .1, True, round(r.uniform(.010, .0127), 4)) for a, b in ((y1, y2), (y3, y4))]
    # everything relative to the start of the robot
    sx, sy = start; mv = lambda b: (b[0] - sx, b[1] - sx, b[2] - sy, b[3] - sy); p = lambda q: (round(q[0] - sx, 3), round(q[1] - sy, 3))
    return dict(level=level, seed=seed, walls=[mv(b) for b in walls], things=[dict(kind=k, x=x - sx, y=y - sy, turned=t, box=mv(b)) for k, x, y, t, b in things],
                goals=[p(g) for g in goals], bumps=[(*p(b[:2]), *b[2:]) for b in bumps], walkers=[{**w, 'a': p(w['a']), 'b': p(w['b'])} for w in walkers], size=mv((0, LENGTH, 0, top)))
RES = .05
def grid(w, grow, skip=(), RES=RES):                             # True = the robot's centre cannot be here
    x0, x1, y0, y1 = w['size']; nx, ny = int((x1 - x0)/RES) + 1, int((y1 - y0)/RES) + 1; g = [[False]*nx for _ in range(ny)]
    for b in w['walls'] + w.get('shut', []) + [t['box'] for t in w['things'] if t['kind'] not in skip]:     # shut: way out, lift, staff gates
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
    fits = .2 if w['level'].startswith('hospital') else FITS     # the rack aisles are 0.52 m
    p = [(0, 0)] + w['goals']; now = [route(w, a, b, radius=fits) for a, b in zip(p, p[1:])]; free = [route(w, a, b, ('barrier', 'block'), fits) for a, b in zip(p, p[1:])]
    w['route_m'] = [n and round(n, 1) for n in now]; w['route_without_barrier_m'] = [n and round(n, 1) for n in free]
    if None in free: return False
    if w['level'] == 'hospital_impossible': return None not in now[:-2] and route(w, p[-3], p[-2], radius=fits) is None      # the medicine can be fetched, room 9 not reached
    if w['level'] == 'hospital_hard': return None not in now and now[-2] > free[-2] + 1.5                       # the shorter way is closed
    if w['level'] == 'hospital_normal': return None not in now
    tight = route(w, p[0], p[1], radius=TIGHT)            # no doubtful gaps next to the barrier
    return {'normal': None not in now, 'hard': None not in now and tight > free[0] + 4, 'impossible': tight is None}[w['level']]
def shape(k, s): return {'box': lambda: f'<box><size>{s[0]} {s[1]} {s[2]}</size></box>', 'ball': lambda: f'<sphere><radius>{s[0]}</radius></sphere>'}.get(k, lambda: f'<cylinder><radius>{s[0]}</radius><length>{s[1]}</length></cylinder>')()
def tag(name, n, size, x, y, z, facing):                   # an AprilTag 36h11: a thin sheet with number n that looks in the direction "facing" (radians). size: the whole sheet, the black square is 0.8 of it
    return (f'<visual name="{name}"><pose>{x:.3f} {y:.3f} {z:.3f} 1.5708 0 {facing + math.pi/2:.4f}</pose><geometry><plane><normal>0 0 1</normal><size>{size} {size}</size></plane></geometry><cast_shadows>false</cast_shadows>'
            f'<material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse><specular>0 0 0 1</specular><pbr><metal><albedo_map>tags/{n}.png</albedo_map><roughness>1</roughness><metalness>0</metalness></metal></pbr></material></visual>')
def visuals(kind): return ''.join(f'<visual name="v{i}"><pose>{c[0]} {c[1]} {c[2]} {1.5708 if k == "wheel" else 0} 0 0</pose><geometry>{shape(k, s)}</geometry><material><ambient>{col} 1</ambient><diffuse>{col} 1</diffuse></material></visual>' for i, (k, s, c, col) in enumerate(OBJECTS[kind]['parts']))
def hit(kind): s = OBJECTS[kind]['hit']; return f'<collision name="c"><pose>0 0 {s[2]/2} 0 0 0</pose><geometry>{shape("cyl", (s[0]/2, s[2])) if kind.startswith("person") else shape("box", s)}</geometry></collision>'      # people are round, so they can turn
def bump(i, x, y, length, across_x, h, R=.06):            # a round bar, almost completely under the floor: h high, about 7 cm wide, smooth like a real strip
    g = f'<geometry>{shape("cyl", (R, length))}</geometry>'; turn = '1.5708 0 0' if across_x else '0 1.5708 0'
    return f'<model name="bump_{i}"><static>true</static><pose>{x:.3f} {y:.3f} {h - R:.4f} {turn}</pose><link name="l"><collision name="c">{g}</collision><visual name="v">{g}<material><ambient>.6 .5 .1 1</ambient><diffuse>.6 .5 .1 1</diffuse></material></visual></link></model>'
def wet():                                                 # WET=0.1: a wet place of 2 x 2 m over the whole corridor in front of the pharmacy, 1 mm high, with that friction (dry floor: 1)
    m = os.environ.get('WET'); g = '<geometry><box><size>2 2.2 .001</size></box></geometry>'
    return f'<model name="wet"><static>true</static><pose>2.5 4.2 .0005 0 0 0</pose><link name="l"><collision name="c">{g}<surface><friction><ode><mu>{m}</mu><mu2>{m}</mu2></ode></friction></surface></collision><visual name="v">{g}<material><ambient>.3 .6 .9 1</ambient><diffuse>.3 .6 .9 1</diffuse></material></visual></link></model>' if m else ''
def chat(w):                                               # CHAT=1: two people stand talking in the narrow place beside the repair work in corridor B and do not move. The robot should soon take the other way
    b = next((t['box'] for t in w['things'] if t['kind'] == 'maintenance'), None) if os.environ.get('CHAT') else None
    return '' if not b else ''.join(f'<model name="person_chat{i}"><static>true</static><pose>{x} {y} .03 0 0 0</pose><link name="l">{hit("person")}{visuals("person")}</link></model>' for i, (x, y) in enumerate((((b[0] + b[1])/2 - .5, b[2] - .4), ((b[0] + b[1])/2 + .2, b[2] - .75))))
def sdf(w):
    L = .35 if os.environ.get('FILM') else .65      # light; less for the film, else everything is white
    o = [f'<?xml version="1.0"?><sdf version="1.9"><world name="ward"><physics name="p" type="ignored"><max_step_size>0.001</max_step_size><real_time_factor>1</real_time_factor></physics><scene><ambient>{L} {L} {L} 1</ambient></scene>',
         f'<light name="sun" type="directional"><pose>0 0 10 0 0 0</pose><diffuse>{L} {L} {L} 1</diffuse><direction>-.3 .2 -1</direction></light>',
         '<model name="floor"><static>true</static><link name="l"><collision name="c"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry></collision><visual name="v"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry><material><ambient>.16 .2 .27 1</ambient><diffuse>.16 .2 .27 1</diffuse></material></visual></link></model>',
         '<model name="walls"><static>true</static>']
    for i, (a, b, c, d) in enumerate(w['walls']):
        g = f'<geometry>{shape("box", (round(b - a, 3), round(d - c, 3), 1.2))}</geometry>'; o.append(f'<link name="w{i}"><pose>{(a + b)/2:.3f} {(c + d)/2:.3f} .6 0 0 0</pose><collision name="c">{g}</collision><visual name="v">{g}<material><ambient>.9 .9 .85 1</ambient><diffuse>.9 .9 .85 1</diffuse></material></visual></link>')
    o.append('</model>')
    for i, t in enumerate(w['things']):
        if not t.get('unseen'): o.append(f'<model name="{t["kind"]}_{i}"><static>true</static><pose>{t["x"]:.3f} {t["y"]:.3f} 0 0 0 {1.5708*t["turned"]:.4f}</pose><link name="l">{hit(t["kind"])}{visuals(t["kind"])}</link></model>')
    for i, b in enumerate(w['bumps']): o.append(bump(i, *b))
    for p in w['walkers']: o.append(f'<model name="{p["name"]}"><pose>{p["a"][0]} {p["a"][1]} .03 0 0 0</pose><link name="l"><gravity>false</gravity><inertial><mass>60</mass><inertia><ixx>10</ixx><iyy>10</iyy><izz>2</izz></inertia></inertial>{hit("person_slim" if p.get("slim") else "person")}{visuals("person")}</link><plugin filename="gz-sim-velocity-control-system" name="gz::sim::systems::VelocityControl"/></model>')
    if w.get('tags'): o.append('<model name="tags"><static>true</static><link name="l">' + ''.join(tag(f't{i}', *t) for i, t in enumerate(w['tags'])) + '</link></model>')
    if w.get('doors'): import hospital; o += [hospital.door_sdf(d) for d in w['doors']]
    if os.environ.get('FILM'): o.append(film())
    return '\n'.join(o + [wet(), chat(w), '</world></sdf>'])
def save_tags(w, out):                                    # the pictures: 8 x 8 squares black and white, and one white square around it. Turned, because OpenCV draws them upside down compared with lesson 6
    import cv2; os.makedirs(out + '/tags', exist_ok=True); all_tags = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    for n in {t[0] for t in w['tags']} | {d['tag'][0] for d in w['doors'] if 'tag' in d}:
        p = cv2.copyMakeBorder(cv2.rotate((getattr(cv2.aruco, 'generateImageMarker', None) or cv2.aruco.drawMarker)(all_tags, n, 8), cv2.ROTATE_180), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255); cv2.imwrite(f'{out}/tags/{n}.png', cv2.resize(p, (400, 400), interpolation=cv2.INTER_NEAREST))
def film():                                                # FILM=1: a camera 60 m above the robot with a narrow angle, almost like a drawing; film.py moves it along. FILM=norobot: the whole ward
    all_ = os.environ['FILM'] == 'norobot'; x, y, wide, a, b = (4.5, 7.3, 31, 1600, 1000) if all_ else (0, 0, 10, 1000, 900)
    usual = ''.join(f'<plugin filename="gz-sim-{f}-system" name="gz::sim::systems::{n}"/>' for f, n in (('physics', 'Physics'), ('user-commands', 'UserCommands'), ('scene-broadcaster', 'SceneBroadcaster')))      # Gazebo leaves these out as soon as the world names a plugin itself
    return ((usual + '<plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>' if all_ else '') + f'<model name="film"><static>{str(all_).lower()}</static><pose>{x} {y} 60 0 1.5708 1.5708</pose><link name="l"><gravity>false</gravity>'
            f'<sensor name="film" type="camera"><update_rate>5</update_rate><topic>/film</topic><always_on>1</always_on><camera><horizontal_fov>{2*math.atan(wide/120):.4f}</horizontal_fov><image><width>{a}</width><height>{b}</height></image><clip><near>1</near><far>80</far></clip></camera></sensor></link></model>')
def save(w, out):
    if w.get('tags'): save_tags(w, out)
    os.makedirs(out, exist_ok=True); res = float(os.environ.get('MAP_RES', RES)); g = grid(w, 0, w.get('not_on_map', ()), res); x0, _, y0, _ = w['size']     # the robot's map
    if os.environ.get('ROUGH'):                           # the real racks never stand exactly where the map says: up to 1.5 cm beside it, after the map was made
        r = random.Random(w['seed'])
        for t in w['things']:
            if t['kind'].startswith('rack'): u, v = r.uniform(-.015, .015), r.uniform(-.015, .015); t['x'] += u; t['y'] += v; b = t['box']; t['box'] = (b[0] + u, b[1] + u, b[2] + v, b[3] + v)
    open(out + '/ward.sdf', 'w').write(sdf(w)); json.dump(w, open(out + '/ward.json', 'w'), indent=1)
    open(out + '/ward_map.pgm', 'wb').write(f'P5\n{len(g[0])} {len(g)}\n255\n'.encode() + bytes(0 if c else 254 for r in reversed(g) for c in r))
    open(out + '/ward_map.yaml', 'w').write(f'image: ward_map.pgm\nresolution: {res}\norigin: [{x0 - res/2:.3f}, {y0 - res/2:.3f}, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n')
def draw(w, ax):
    for b in w['walls']: ax.fill([b[0], b[1], b[1], b[0]], [b[2], b[2], b[3], b[3]], '0.25')
    for t in w['things']: b = t['box']; ax.fill([b[0], b[1], b[1], b[0]], [b[2], b[2], b[3], b[3]], {'barrier': 'tab:red', 'bed_out': '#e07a7a', 'maintenance': '#e07a7a', 'block': 'tab:red', 'bed': '#9ec3e6', 'chair': '#7fb99a', 'person': '#f0b070', 'rack': '#c8b08a', **dict.fromkeys(('counter', 'window', 'desk_wing', 'sofa', 'table', 'toilet', 'basin', 'reception', 'desk_side', 'desk_front', 'shelf', 'cabinet'), '#c8b08a')}.get(t['kind'].rstrip('0123456789.'), '0.7'), alpha=.3 if t.get('unseen') else 1)
    for d in w.get('doors', []): x, y = d['at']; how = d.get('how', 'for people'); a = d['turn'] + (d['open'] if d['kind'] == 'swing' and how != 'shut' else 0); ax.plot([x, x - d['wide']*math.sin(a)], [y, y + d['wide']*math.cos(a)], color='#8a5a2b', lw=4, zorder=3)     # drawn open if it ever opens
    for n, size, x, y, z, a in w.get('tags', []): ax.plot(x, y, 's', color='#a020f0', ms=2.5, zorder=5) if size < .1 else ax.text(x, y, str(n), color='w', weight='bold', fontsize=6, ha='center', va='center', zorder=6, bbox=dict(boxstyle='square,pad=.25', fc='#a020f0', ec='none'))
    for d in w.get('doors', []):
        if 'tag' in d: ax.text(d['at'][0] - d['wide']/2*math.sin(d['turn']), d['at'][1] + d['wide']/2*math.cos(d['turn']), str(d['tag'][0]), color='w', weight='bold', fontsize=6, ha='center', va='center', zorder=6, bbox=dict(boxstyle='square,pad=.25', fc='#a020f0', ec='none'))
    for t, x, y, *size in w.get('labels', []): ax.text(x, y, t, ha='center', va='center', fontsize=(size or [8])[0], zorder=4)
    for x, y, l, across, _ in w['bumps']: ax.plot([x, x] if across else [x - l/2, x + l/2], [y - l/2, y + l/2] if across else [y, y], color='#c9a000', lw=8, alpha=.5)
    for p in w['walkers']: ax.plot(*zip(*p.get('path', [p['a'], p['b']])), ':', color='tab:orange'); ax.plot(*p['a'], 'o', color='tab:orange')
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
