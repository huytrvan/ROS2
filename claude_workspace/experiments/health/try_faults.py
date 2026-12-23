# Plays recorded drives (amcl_replay/record.py) to health.py, first as they are (must stay "ok"), then with one fault built in.   try_faults.py REC.pkl ...
import copy, math, pickle, sys, numpy as np
from health import Health, WHEELS
AT = 0.5                                    # the fault starts half way through the driving
def fault(name, k, v, t, t0, mem):          # v: what the sensor says. Returns what the broken sensor says, or None = nothing
    if t < t0: mem[k] = v; return v
    r = np.random.default_rng(int(t*1000) % 2**31)
    if name == 'lidar dead' and k == 'scan' or name == 'gyro dead' and k == 'imu' or name == 'wheel cable out' and k == 'wheels': return None
    if name == 'lidar motor stuck (same picture)' and k == 'scan': return mem[k]
    if name == 'lidar covered by a cloth' and k == 'scan': return np.full(len(v), .16) + r.normal(0, .004, len(v))
    if name == 'lidar 60% of beams gone' and k == 'scan': w = v.copy(); w[r.random(len(w)) < .6] = np.inf; return w
    if name == 'gyro stuck at one value' and k == 'imu': return mem[k]
    if name == 'gyro says nan' and k == 'imu': return math.nan
    if name == 'gyro 0.6 rad/s off' and k == 'imu': return v + .6
    if name == 'gyro slow drift 0.02 rad/s' and k == 'imu': return v + .02
    if name == 'wheels stuck (told to drive, stand still)' and k == 'wheels': return (0., 0., 0.)
    if name == 'encoder jumps' and k == 'wheels': return (v[0] + 3., v[1], v[2])
    if name == 'one encoder dead' and k == 'joints': return (0., *v[1:])
    if name == 'one encoder dead' and k == 'wheels': return (v[0]*.75, v[1] - .25*v[0], v[2] - .25*v[0]/.2805)
    return v
NAMES = ['none', 'lidar dead', 'lidar motor stuck (same picture)', 'lidar covered by a cloth', 'lidar 60% of beams gone', 'gyro dead', 'gyro stuck at one value', 'gyro says nan', 'gyro 0.6 rad/s off', 'gyro slow drift 0.02 rad/s',
         'wheel cable out', 'wheels stuck (told to drive, stand still)', 'encoder jumps', 'one encoder dead', 'carried away while parked']
for f in sys.argv[1:]:
    ev = sorted([e for e in pickle.load(open(f, 'rb'))[0] if e[0] > 0 and e[1] != 'odom'], key=lambda e: e[0])
    val = {'scan': lambda m: np.array(m.ranges), 'imu': lambda m: m.angular_velocity.z, 'wheels': lambda m: (m.twist.twist.linear.x, m.twist.twist.linear.y, m.twist.twist.angular.z), 'cmd': lambda m: (m.twist.linear.x, m.twist.linear.y, m.twist.angular.z),
           'joints': lambda m: tuple(.0485 * dict(zip(m.name, m.velocity)).get(w, 0.) for w in WHEELS)}
    E = [(t, k, val[k](m)) for t, k, m in ev]; go = [t for t, k, v in E if k == 'cmd' and math.hypot(*v[:2]) > .3]; still = [t for t, k, v in E if k == 'wheels' and abs(v[0]) + abs(v[1]) + abs(v[2]) < 1e-3]
    if not any(e[1] == 'joints' for e in E): E = [q for e in E for q in ([e, (e[0], 'joints', (e[2][0]-e[2][1]-.2805*e[2][2], e[2][0]+e[2][1]+.2805*e[2][2], e[2][0]+e[2][1]-.2805*e[2][2], e[2][0]-e[2][1]+.2805*e[2][2]))] if e[1] == 'wheels' else [e])]
    print(f.split('/')[-1], f'{E[-1][0] - E[0][0]:.0f} s')
    for name in NAMES:
        h, mem, seen, tick = Health(), {}, {}, E[0][0]; t0 = 1e18 if name == 'none' else still[len(still)//3] if 'carried' in name or 'drift' in name else go[int(len(go)*AT)]
        for t, k, v in E:
            if t > t0 + 30: break
            v = v + .5 if 'carried' in name and k == 'imu' and t0 < t < t0 + 3 else fault(name, k, v, t, t0, mem) if t0 < 1e18 else v; bad = []
            if v is not None: bad = {'scan': lambda: h.lidar(t, v), 'imu': lambda: h.imu(t, v), 'wheels': lambda: h.wheels(t, *v), 'cmd': lambda: h.command(t, *v), 'joints': lambda: h.four_wheels(t, *v)}[k]()
            if t > tick + .1: tick = t; bad = bad + h.silent(t)
            for b in bad: seen.setdefault(b, t)
        early = [b for b, t in seen.items() if t < t0]; first = min((t, b) for b, t in seen.items() if t >= t0) if [1 for t in seen.values() if t >= t0] else None
        print(f'  {name:44s}', ('FALSE ALARM ' + str(early) if early else '') + (f'found after {first[0] - t0:.1f} s: {first[1]}' if first else ('ok, no alarm' if name == 'none' and not early else '' if early else 'NOT FOUND')))
