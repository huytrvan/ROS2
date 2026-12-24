"""Levels hospital_normal, hospital_hard, hospital_impossible: one ward of a realistic size (26 x 17 m, 9 patient rooms, pharmacy, toilets, reception), with a way out, a lift, doors that move and five people. Used by make_ward.py.
top rooms | corridor A | middle | corridor B | bottom rooms. Left end: way out and lift, with the reception between them. Middle: store, passage, nurse station
(counters on three sides, wall behind, looks into both corridors), staff room, store.  Start: the dock in the pharmacy (bottom left). 1: a tight aisle between the medicine racks, round an L-corner, where the pharmacist hands
the medicine over. 2: the corridor in front of the top right room, facing its door. 3: back to the dock. How the robot moves in the aisle is up to Nav2.
ASM1 puts entering patient rooms out of scope (the robot has a camera).
The same seed gives the same ward in all three levels, a harder level only adds to it:
normal      5 people walk
hard        10 people, strips on the floor, things that fall in front of the robot, repair work closes corridor A, the shorter way (by 2 to 5 m): the robot must turn back and go round through corridor B
impossible  as hard, and corridor B is closed too: room 9 cannot be reached. The robot must look, give up and go back to the dock.
The robot moves first: it turns its nose to the side it will pass on. Most people see that from 2.5 m and step to the other side; one in four is distracted and walks on, then the robot must stop (delivery/give_way.py). People never walk into the robot: less than 0.9 m in front of it they pause.
The robot gets a map with walls, beds and cabinets. Not on its map: chairs, trolleys, wheelchairs, the bed in the corridor, repair work, people, open doors.
Random but the same for the same seed: things in the corridors, where the room doors are, walking speeds and pauses, and when something falls
in front of the robot: a tall box on the way there, a flat one (8 cm, under the lidar) on the way back. DROPS=0 leaves these out.
AprilTags: a big one on every door, a small one at every place of the medicine racks.
BUMPS=0 leaves out the door strips. SHUT=0 leaves the way out and the lift open on the robot's map (normally they are drawn shut, so that it never plans to leave)."""
import math, os, random
from make_ward import counter, rack, tag
L, D, H, C = 26.0, 4.5, 2.4, 3.2                          # length, room depth, corridor width, depth of the middle part (our own choice, no standard)
B0, B1, A0, A1, TOP = D, D + H, D + H + C, D + 2*H + C, 2*D + 2*H + C
def make(seed, OBJECTS, level='hospital_normal'):
    hard, impossible = level != 'hospital_normal', level == 'hospital_impossible'
    AISLE = float(os.environ.get('AISLE', .52))           # between the medicine racks (m). The robot is 0.41 wide and 0.36 long and needs 0.53 to turn: it must turn before the aisle and slide in sideways. Nav2 needs its real shape for this (footprint), not a circle of 0.6 m
    DEEP = (4.8 - 3*AISLE)/7; PITCH = 2*DEEP + AISLE       # upright racks so deep (0.46) that they reach the doorway (x 4.9) while the aisles stay equal and too narrow to turn in
    r = random.Random(f'hospital{seed}'); walls, things, rooms = [], [], []
    def wall(x0, y0, x1, y1): walls.append((min(x0, x1) - .05, max(x0, x1) + .05, min(y0, y1) - .05, max(y0, y1) + .05))
    def put(kind, x, y, turned=0): l, w, h = OBJECTS[kind]['hit']; l, w = (w, l) if turned % 2 else (l, w); things.append((kind, x, y, turned, (x - l/2, x + l/2, y - w/2, y + w/2)))
    def against(kind, x, wall_y, s, spread=(0,)):         # back to a wall with 10 cm of air, as people leave it: s = +1 for a wall below it, -1 for a wall above it. spread: several in one straight row
        for q in spread: put(kind, x + q, wall_y + s*(.15 + OBJECTS[kind]['hit'][1]/2), 2 if s > 0 else 0)
    out, lift = A0 + H/2, B0 + H/2                        # middle of the way out (left wall, corridor A) and of the lift (left wall, corridor B)
    wall(0, 0, L, 0); wall(0, TOP, L, TOP); wall(0, 0, 0, lift - .55); wall(0, lift + .55, 0, out - .6); wall(0, out + .6, 0, TOP); wall(L, 0, L, TOP)
    for x0, y0, x1, y1 in ((-1.9, lift - .95, 0, lift - .95), (-1.9, lift + 1.75, 0, lift + 1.75), (-1.9, lift - .95, -1.9, lift + 1.75)): wall(x0, y0, x1, y1)     # lift cabin, wide enough for a bed and for the door that slides behind the wall
    for x0, x1, c in ((5.0, 9.0, 5.9), (17.0, 20.3, None), (20.3, L - H, 22.8)):      # c: door on corridor B. The staff room has its door to the nurse station instead: only for staff
        if c: wall(x0, B1, c - .6, B1); wall(c + .6, B1, x1, B1); wall(x0, B1, x0, A0)
        else: wall(x0, B1, x1, B1); wall(x0, B1, x0, 7.9); wall(x0, 9.1, x0, A0)
        wall(x0, A0, x1, A0); wall(x1, B1, x1, A0)
    for lo, hi, yd in ((0, B0, B0), (A1, TOP, A1)):       # 6 rooms below, 6 above
        if yd == B0:                                      # the pharmacy, as wide as two rooms. Right: window to the corridor (away from the lift, so that a queue is not in its way), behind it the pharmacist's place with counters all round and a swing door to the racks. Below it the dock. Left: medicine racks with aisles of AISLE
            wall(0, B0, 4.9, B0); wall(6.1, B0, 6.5, B0); wall(8.3, B0, L/3, B0); put('window', 7.4, B0); [(OBJECTS.update({f'counter{l}': counter(l)}), put(f'counter{l}', x, y, t)) for l, x, y, t in ((1.4, 6.45, 2.6, 1), (1.9, 7.65, 2.15, 0), (1.8, 8.35, 3.3, 1))]; put('person', 7.4, B0 + .6); rooms.append(dict(name='pharmacy', left=False, door=(5.5, B0), inside=(6.4, 1.4)))
            a = AISLE; low = .5 + a                       # upright racks back to back, so that two share an aisle. Above and below them a cross aisle, H along the top wall, J along the whole bottom wall, K behind the pharmacist's place with the dock in the corner beside it
            racks = dict(**{q: (.1 + DEEP/2 + (j + 1)//2*PITCH - j % 2*DEEP, (low + 3.3)/2, 1, 4, 3.3 - low) for j, q in enumerate('ABCDEFG')},
                         H=(1.95, B0 - .3, 0, 5, 3.7), J=(L/6, .3, 0, 12, L/3 - .2), K=(7.72, 1.7, 0, 2, 1.6))      # x, y, quarter turns, places, length
            for x, y, t, n, l in racks.values(): OBJECTS[f'rack{l:.2f}'] = rack(l, n, DEEP if t else .4); put(f'rack{l:.2f}', x, y, t)
            def place(q, k): x, y, t, n, l = racks[q]; u = l*((k - .5)/n - .5); return (x, y + u) if t else (x + u, y)     # middle of place k of rack q
            looks = dict(A=0, B=2, C=0, D=2, E=0, F=2, G=0, H=-1, J=1, K=-1); tags = []     # to which side the small tags look: 1 up, -1 down, 0 right, 2 left
            for i, q in enumerate(racks):                 # one small tag (5 cm black) for every place, on the edge of the third level, as high as the camera: A1 = 21, A2 = 22, B1 = 31 ... J12 = 112, K1 = 121
                for k in range(1, racks[q][3] + 1): (x, y), t = place(q, k), looks[q]*math.pi/2; tags.append((10*i + 20 + 10*(q == 'K') + k, .0625, x + (DEEP/2 + .003)*round(math.cos(t)), y + .203*round(math.sin(t)), 1.2, t))
        else:                                             # toilets next to the way out: a wall between women and men, a door and two cabins each
            wall(L/12, A1, L/12, TOP); wall(0, A1, .35, A1); wall(1.55, A1, L/6 - 1.55, A1); wall(L/6 - .35, A1, L/6, A1)
            for k, m in ((0, 1), (L/6, -1)): wall(k + m*1.1, TOP - 1.4, k + m*1.1, TOP); [against('toilet', k + m*q, TOP, -1) for q in (.55, 1.62)]; against('basin', k + m*1.8, A1, 1); rooms.append(dict(name='men' if k else 'women', left=not k, door=(k + m*.95, A1)))
        for i in range(2 if yd == B0 else 1, 6):
            a, b = L/6*i, L/6*(i + 1); left = r.random() < .5; d = a + .95 if left else b - .95; far, s = (hi, 1) if yd == lo else (lo, -1)
            if i: wall(a, lo, a, hi)
            wall(a, yd, d - .6, yd); wall(d + .6, yd, b, yd); rooms.append(dict(name=str(i - 1 if yd == B0 else i + 4), left=left, door=(d, yd), inside=(d, yd + s*1.4), front=(d, yd - s*.65)))
            bx = b - 1.3 if left else a + 1.3; put('bed', bx, far - s*.6); against('cabinet', a + .5 if left else b - .5, far, -s)
            against(r.choice(('wheelchair', 'trolley', 'chair')), b - .7 if left else a + .7, yd, s)
    mid_y = (B1 + A0)/2                                   # nurse station: counters on three sides, the staff room behind it, a gate to each corridor
    put('desk_side', 14.3, A0 - .3); put('desk_side', 14.3, B1 + .3); put('desk_front', 12.9, mid_y, 1); put('person', 14.0, mid_y - .65); put('person', 15.1, mid_y + .65)
    for c in (6.1, 7.9, 21.3): against('shelf', c, A0, -1)     # the two stores: linen and equipment. Their doors are on corridor B
    put('shelf', L - H - .35, 8.9, 1); against('sofa', 18.1, A0, -1); against('cabinet', 19.7, A0, -1); put('table', 19.4, 8.15); put('chair', 19.1, 7.5, 2); put('chair', 19.7, 7.5, 2); put('person', 19.6, 8.95)     # the staff room is between the nurse station and the right store
    put('reception', 2.9, mid_y, 3); put('desk_wing', 3.625, mid_y + .95); put('desk_wing', 3.625, mid_y - .95); put('person', 3.6, mid_y); [put('chair', .375, mid_y + k*.55, 1) for k in range(-2, 3)]     # reception: counter on three sides with a swing gate at both ends, looks at the way out and the lift, waiting chairs opposite
    start, goal = rooms[0]['inside'], rooms[-1]['front']; cross = next(m['door'][0] for m in rooms if m['name'] == '6')     # the nurse walks into room 6
    [put('chair', 9.375, mid_y + k*.55, 1) for k in range(-2, 3)]     # waiting chairs in the passage, looking at the nurse station
    mid_a, mid_b = A0 + H/2, B0 + H/2
    for outer, core in ((B0, B1), (A1, A0)):              # both corridors. s: away from the wall with the room doors
        s, near = 1 if outer < core else -1, [m['door'][0] for m in rooms if m['door'][1] == outer]
        def free(lo_x, hi_x, l): return r.choice([x for x in [lo_x + .1*q for q in range(int((hi_x - lo_x)/.1) + 1)] if all(x + l/2 < a or b < x - l/2 for a, b in hide)])      # a random spot of length l
        # Rule: never things on both sides of a corridor at the same place. So whatever stands here goes into "hide", and no chairs come opposite.
        hide = [(d - .7, d + .7) for d in near]
        clear_of_doors = [x for x in [18.2 + .1*q for q in range(31)] if all(abs(x - d) >= 1.5 for d in near)]     # for the repair work
        if core == A0: hide += [(cross - .8, cross + .8), (goal[0] - .9, goal[0] + .9)]; x = free(10.5, 16.4, 2.1); put('bed_out', x, outer + s*.6, 0 if r.random() < .5 else 2); hide.append((x - 1.2, x + 1.2)); shut_a = r.choice([x for x in clear_of_doors if 18.6 <= x <= goal[0] - 1.7]); put('block', shut_a, mid_a) if hard else None; hide += [(shut_a - .9, shut_a + .9)]*hard     # corridor A: a bed with a patient, and a stretcher at the left store
        else: hide.append((6.4, 8.4)); shut_b = x = r.choice(clear_of_doors); put('block', x, mid_b) if impossible else against('maintenance', x, core, -s); hide.append((x - .9, x + .9))      # corridor B: free wall at the pharmacy window, repair work at the staff room, in the impossible level over the whole width
        def row(lo_x, hi_x, wall_y, side, taken):          # one unbroken row of 3 to 8 chairs, only along the walls with the room doors in the middle of every free piece of wall
            for a, b in zip([lo_x] + sorted(t[1] for t in taken), sorted(t[0] for t in taken) + [hi_x]):
                if any(t[0] < (a + b)/2 < t[1] for t in taken) or b - a < 1.75: continue
                c = min(8, int((b - a - .1)/.55)); against('chair', (a + b)/2, wall_y, side, [.55*(q - (c - 1)/2) for q in range(c)])
        row(1.2, L - .1, outer, s, hide)
    [put('chair', L - .375, mid_y + k*.55, 3) for k in range(-2, 3)]                                           # right side corridor, along the outer wall
    # speed: a new one between these two for every walk; wait: longest pause at each end (s)
    # path: they walk along these points and back. In between they sway, go round others and change their pace (ward_check.py)
    to_rack = os.environ.get('RACK') or os.environ.get('ONLY') == 'pharmacy'      # RACK=1, backup test: the robot itself goes to the rack. Else (as in ASM1): the pharmacist fetches the medicine and loads the robot at its dock
    to = {m['name']: m['door'][0] for m in rooms}; visits = {'5': 'person_visitor', '2': 'person_patient', '6': 'person_nurse', **({'7': 'person_doctor', '1': 'person_porter'} if hard else {}), **({} if to_rack else {'9': 'person_receiver'})}      # room -> who goes in and out there
    walkers = [dict(name='person_visitor', path=[(-2.6, out), (1.0, out - .2), (2.2, mid_y + 1.7), (3.6, mid_a), (to['5'], mid_a), (to['5'], A1 + 2)], speed=(.8, 1.4), wait=12),          # comes in, looks in at the reception, goes on
               dict(name='person_lift', path=[(-1.0, lift), (1.6, lift), (4.2, mid_b), (10.8, mid_b + .1), (10.9, mid_a - .25)], speed=(.6, 1.2), wait=15),                 # out of the lift, through the passage
               dict(name='person_nurse', path=[(16.5, mid_b - .1), (16.5, mid_y), (18.4, mid_y), (16.5, mid_y), (16.5, A0 + .9), (cross, A0 + .9), (cross, A1 + 2.3)], speed=(1.0, 1.6), wait=8, near=.15),                     # corridor B, gate, nurse station, staff room and back, other gate, room 6
               dict(name='person_patient', path=[(to['2'], B0 - 2), (to['2'], mid_b - .1), (shut_b - 1.4 if impossible else 22.5, mid_b - .1)], speed=(.3, .7), wait=5),
               dict(name='person_hurry', path=[(24.1, B1 - .8), (24.1, mid_a - .25)] + ([(shut_a + 1.4, mid_a - .25)] if hard else [(10.9, mid_a - .25), (10.8, mid_b + .1)]), speed=(1.4, 1.85), wait=10)]      # not to a rest beside the bed in the corridor: there it is only 1.3 m wide
    if hard: walkers += [dict(name='person_family', path=[(1.5, mid_y), (1.5, mid_b), (11.0, mid_b)], speed=(.5, 1.0), wait=8),                                             # from the reception chairs along corridor B
               dict(name='person_doctor', path=[(2.2, mid_a - .1), (8.6, mid_a), (9.6, mid_a - .25), (to['7'], mid_a - .25), (to['7'], A1 + 2)], speed=(1.2, 1.8), wait=6),                                          # corridor A
               dict(name='person_cleaner', path=[(11.7, mid_a - .25), (11.7, mid_b)], speed=(.3, .6), wait=6),                                                               # passage
               dict(name='person_porter', path=[(to['1'], B0 - 2), (to['1'], mid_b), (15.6, mid_b - .1)], speed=(.8, 1.3), wait=6),                                                                 # corridor B
               dict(name='person_emergency', path=[(24.1, mid_b), (24.1, mid_y), (24.1, mid_a), (shut_a + 1.4, mid_a - .1)], speed=(2.5, 3.0), wait=40),      # a nurse runs to an emergency, now and then
               dict(name='person_patient_2', path=[(24.8, mid_a - .25), (24.8, mid_b)], speed=(.3, .7), wait=8)]                                                             # right side
    # The medicine: at rack J the robot comes from the dock or down an aisle, round an L-corner, where it looks the way it already looked, so it can slide sideways. In the others it stands sideways in the aisle.
    q, where = r.choice([('J', 3), ('J', 5), ('C', 1), ('C', 2), ('D', 1), ('D', 2), ('E', 1), ('E', 2), ('F', 1), ('F', 2)]); x, y = place(q, where); medicine = f'{q}{where} level {r.choice((2, 3, 4))}'
    aisle = .1 + DEEP + AISLE/2 + PITCH*(2 if q in 'EF' else 1); park, look = ((x, .5 + AISLE/2), -math.pi/2) if q == 'J' else ((aisle, y), math.pi if q in 'CE' else 0.0)
    if os.environ.get('START') == 'aisle': start = (5.35, park[1]) if q == 'J' else (aisle, 3.65)      # short test: only into the aisle and out again
    beside = [(5.35, 3.65), (5.35, park[1]), park] if q == 'J' else [(aisle, 3.65), (aisle, y)]                # to the medicine
    if not to_rack: walkers.append(dict(name='person_pharmacist', path=[(7.65, 3.0), (7.65, 3.75)] + beside + beside[-2::-1] + [(5.62, 3.6), (5.62, 1.4), (5.62, 3.6), (7.65, 3.75), (7.65, 3.0)], stops=[1 + len(beside), 2*len(beside) + 2],
                                        speed=(.6, 1.0), wait=0, called=6, near=.07, gap=.205, slim=True))     # stops: 6 s at the rack, 6 s at the robot
    if not to_rack: walkers.append(dict(name='person_receiver', path=[(goal[0], A1 + 2), (goal[0], goal[1] + .95), (goal[0], A1 + 2)], stops=[1], speed=(.8, 1.2), wait=0, called=8, near=.15))      # the nurse of room 9: comes when the tray is up, takes the medicine (8 s), goes back in
    else: walkers.append(dict(name='person_pharmacist', path=[(7.65, 3.0), (7.65, 3.75)] + ([(5.35, 3.65), (5.35, park[1]), (x + .75, park[1])] if q == 'J' else [(aisle, 3.65), (aisle, y + .8)]), speed=(.6, 1.0), wait=0, called=6, near=.07, gap=.205, slim=True))     # called: walks when the robot is parked, stands next to it, takes 6 s to pick the medicine and hand it over, goes back
    if os.environ.get('PEOPLE') == '0': walkers = [w for w in walkers if 'stops' in w]      # PEOPLE=0: only the pharmacist and the nurse who takes the medicine
    walkers = [{**w, 'a': w['path'][0], 'b': w['path'][-1]} for w in walkers]
    doors = [dict(name='door_out', kind='swing', at=(0, out - .52), turn=0, wide=1.04, open=1.5, who='person_visitor'), dict(name='door_lift', kind='slide', at=(-.09, lift - .55), turn=0, wide=1.1, open=1.05, who='person_lift')]     # who: opens for this person; the way out swings outwards, the lift door slides behind the wall
    for m in rooms[1:]:                                   # the pharmacy has an open entrance (stands for a door that opens by itself over Wi-Fi). Every other room has a door into the room, hinge next to the side wall. A door opens only when its person walks through; doors nobody uses stay shut.
        (x, y), side = m['door'], 1 if m['left'] else -1; d = dict(name=f'door_{m["name"]}', kind='swing', at=(x - side*.52, y), turn=-side*1.5708, wide=1.04, open=side*(1.5 if y == A1 else -1.5)); how = 'shut'
        if m['name'] in visits: d['who'] = visits[m['name']]; how = 'for people'
        doors.append({**d, 'how': how})
    for k, y, o in (('top', A0 - .3, -1.5), ('bottom', B1 + .3, 1.5)): doors.append(dict(name=f'door_station_{k}', kind='swing', at=(16.05, y), turn=-1.5708, wide=.9, open=o, who='person_nurse'))      # nurse station: a gate to each corridor, they swing inwards when the nurse comes
    for k, c in (('store_1', 5.9), ('store_2', 22.8)): doors.append(dict(name=f'door_{k}', kind='swing', at=(c - .52, B1), turn=-1.5708, wide=1.04, open=1.5, how='shut'))
    for k, y, o in (('top', mid_y + .95, -1.5), ('bottom', mid_y - .95, 1.5)): doors.append(dict(name=f'door_reception_{k}', kind='swing', at=(4.1, y), turn=-1.5708, wide=.85, open=o, how='shut'))      # gates of the reception: stay shut
    doors.append(dict(name='door_staff', kind='swing', at=(17.0, mid_y - .52), turn=0, wide=1.04, open=-1.5, who='person_nurse'))
    tags.append((10, .162, 6.3, B0 + .053, round(r.uniform(.6, 1.05), 2), math.pi/2))      # the pharmacy: on the wall next to the entrance
    doors.append(dict(name='door_counter', kind='swing', at=(6.45, 3.32), turn=0, wide=.86, open=-1.5, who='person_pharmacist'))      # swing door of the pharmacist, in and out
    number = dict(staff=11, store_1=12, store_2=13, out=14, lift=15, **{str(k): k for k in range(1, 10)})     # big tags (13 cm black) on both sides of every door except the toilets and the gates. Room 1 = 1 ... The height differs per door: the camera has to look for it
    for d in doors:
        if d['name'][5:] in number: d['tag'] = (number[d['name'][5:]], round(r.uniform(.6, 1.05), 2))
    drops = [] if os.environ.get('DROPS') == '0' or not hard else [dict(kind='drop_tall', leg=1, after=round(r.uniform(6, 20), 1)), dict(kind='drop_low', leg=2, after=round(r.uniform(6, 20), 1))]     # after so many metres
    bumps = [] if os.environ.get('BUMPS') == '0' or not hard else [(m['door'][0], m['door'][1], 1.2, False, round(r.uniform(.010, .0127), 4)) for m in rooms[:1]] + [(12.9, y, 2.3, True, round(r.uniform(.010, .0127), 4)) for y in (mid_a, mid_b)]     # a strip in the pharmacy entrance and a cable cover across both corridors
    tags.append((16, .162, racks['G'][0] + DEEP/2 + .004, start[1], 1.15, 0))      # the dock: on rack G, straight in front of the docked robot, as high as its camera (deliver.py, line_up)
    sx, sy = start; mv = lambda b: (b[0] - sx, b[1] - sx, b[2] - sy, b[3] - sy); p = lambda q: (round(q[0] - sx, 3), round(q[1] - sy, 3))
    shut = [] if os.environ.get('SHUT') == '0' else [mv((-.05, .05, out - .6, out + .6)), mv((-.05, .05, lift - .55, lift + .55)), *[mv((16.0, 17.0, y - .05, y + .05)) for y in (A0 - .3, B1 + .3)], *[mv((4.05, 5.0, y - .05, y + .05)) for y in (mid_y - .95, mid_y + .95)],
              mv((6.4, 6.5, 3.3, B0)), *[mv((x - .6, x + .6, y - .05, y + .05)) for x, y in [m['door'] for m in rooms[1:]] + [(5.9, B1), (22.8, B1)]]]     # every door is drawn shut on the robot's map: it only plans through corridors and the pharmacy
    no_go = [(-9, 0, -9, 99), (L, 99, -9, 99), (-9, 99, -9, 0), (L/3, L, 0, B0), (0, L, A1, 99), (5.0, 9.0, B1, A0), (12.6, L - H, B1, A0), (2.6, 5.0, mid_y - 1.2, mid_y + 1.2), (6.2, L/3, 1.9, B0)]      # outside, all rooms and toilets, stores, nurse station, staff room, reception, the pharmacist's place: driving in = FAIL
    # What nobody can see from the corridors is only drawn, not simulated: everything in shut rooms, toilets, stores and the staff room, and the staff behind the counters
    unseen = [(5.0, 9.0, B1, A0), (17.0, L - H, B1, A0), (13.2, 16.0, B1 + .6, A0 - .6), (3.2, 4.1, mid_y - .7, mid_y + .7), (0, L/6, A1, TOP)] + [(L/6*int(m['door'][0]/L*6), L/6*(int(m['door'][0]/L*6) + 1), *((0, B0) if m['door'][1] == B0 else (A1, TOP))) for m in rooms[1:] if m['name'] not in visits]
    seen = lambda x, y: not any(a < x < b and c < y < d for a, b, c, d in unseen)
    return dict(level=level, seed=seed, walls=[mv(b) for b in walls], things=[dict(kind=k, x=x - sx, y=y - sy, turned=t, box=mv(b), **({} if seen(x, y) else {'unseen': True})) for k, x, y, t, b in things],
                goals=([p(park)] if to_rack else []) + [p(goal), (0.0, 0.0)], **(dict(stage=p((5.5, .9) if q == 'J' else (aisle, 3.65))) if to_rack else {}), no_go=[mv(b) for b in no_go], face=([look] if to_rack else []) + [1.5708, math.pi], medicine=medicine, tags=[(n, size, *p((x, y)), z, a) for n, size, x, y, z, a in tags], bumps=[(*p(b[:2]), *b[2:]) for b in bumps], walkers=[{**w, 'a': p(w['a']), 'b': p(w['b']), 'path': [p(q) for q in w['path']]} for w in walkers],
                doors=[{**d, 'at': p(d['at'])} for d in doors], shut=shut, drops=drops, labels=[(t, *p((x, y))) for t, x, y in [('way out', -1.2, out + .8), ('lift', -1.0, lift + 1.2), ('RECEPTION', 1.6, mid_y), ('store', 7.0, mid_y), ('NURSE\nSTATION', 15.0, mid_y), ('STAFF\nROOM', 18.0, 7.35), ('store', 21.8, mid_y), ('WC\nwomen', 1.1, 14.4), ('WC\nmen', 3.25, 14.4),
                ('PHARMACY', 7.95, 1.05), ('dock', 6.5, 1.05)] + [(f'room {i}', ((i + 1 if i < 5 else i - 4) + .5)*L/6, 2.3 if i < 5 else TOP - 2.3) for i in range(1, 10)]]
                + [(q + str(k), *p(place(q, k)), 6.5) for q in racks for k in range(1, racks[q][3] + 1)], not_on_map=['chair', 'trolley', 'wheelchair', 'bed_out', 'maintenance', 'block', 'person'], size=mv((0, L, 0, TOP)))
def door_sdf(d):                                          # a leaf on a hinge, or one that slides sideways; both start shut. One that stays shut is just a fixed board, that costs no computing
    axis, lim = ('0 0 1', '-1.6 1.6') if d['kind'] == 'swing' else ('0 1 0', '0 1.1'); lo, hi = lim.split(); sheet = ''.join(tag(f't{s}', d['tag'][0], .162, s*.023, d['wide']/2, d['tag'][1], 0 if s > 0 else math.pi) for s in (1, -1)) if 'tag' in d else ''; g = f'<geometry><box><size>.04 {d["wide"] - .06} 1.2</size></box></geometry><pose>0 {d["wide"]/2} .62 0 0 0</pose>'
    if d.get('how') == 'shut': return f'<model name="{d["name"]}"><static>true</static><pose>{d["at"][0]} {d["at"][1]} 0 0 0 {d["turn"]}</pose><link name="l"><collision name="c">{g}</collision><visual name="v">{g}<material><ambient>.5 .35 .2 1</ambient><diffuse>.5 .35 .2 1</diffuse></material></visual>{sheet}</link></model>'
    return (f'<model name="{d["name"]}"><pose>{d["at"][0]} {d["at"][1]} 0 0 0 {d["turn"]}</pose><link name="{d["name"]}_leaf"><gravity>false</gravity><inertial><mass>20</mass><inertia><ixx>5</ixx><iyy>5</iyy><izz>5</izz></inertia></inertial>'
            f'<collision name="c">{g}</collision><visual name="v">{g}<material><ambient>.5 .35 .2 1</ambient><diffuse>.5 .35 .2 1</diffuse></material></visual>{sheet}</link>'
            f'<joint name="j" type="{"revolute" if d["kind"] == "swing" else "prismatic"}"><parent>world</parent><child>{d["name"]}_leaf</child><axis><xyz>{axis}</xyz><limit><lower>{lo}</lower><upper>{hi}</upper><effort>60</effort></limit></axis></joint>'
            f'<plugin filename="gz-sim-joint-position-controller-system" name="gz::sim::systems::JointPositionController"><joint_name>j</joint_name><topic>{d["name"]}</topic><p_gain>{40 if d["kind"] == "swing" else 80}</p_gain><d_gain>{25 if d["kind"] == "swing" else 60}</d_gain><cmd_max>30</cmd_max><cmd_min>-30</cmd_min></plugin></model>')
