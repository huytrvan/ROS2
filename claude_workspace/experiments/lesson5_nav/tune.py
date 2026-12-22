#!/usr/bin/env python3
"""Change ONE Nav2 setting at a time and see what it does: drives the lesson 5 room for each value (run.sh jerk, about 3 min, two at once) and prints a table.
  python3 tune.py OUT_DIR mppi batch_size=500,1000,2000 vx_std=0.1,0.2,0.4      MPPI, everything else as in mppi_block.yaml
  python3 tune.py OUT_DIR dwb sim_time=0.4,0.7,1.0,1.5                          DWB, everything else as in the lesson's nav2_params.yaml
A setting inside a critic: CostCritic.cost_weight=2,4,8. In the local costmap: local.inflation_radius=0.4,0.7. The word "base" runs the unchanged settings. Results: OUT_DIR/tune.csv, one folder per run."""
import csv, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(HERE + '/../../..'); LESSON = REPO + '/lesson5_ws/src/rmitbot_navigation/config/nav2_params.yaml'
def settings(kind):
    s = open(LESSON).read()
    if 'rolling_window: true\n      width: 30' not in s:     # plan through space that is not mapped yet (F35), else Nav2 refuses goals and starts outside the map
        s = s.replace('      track_unknown_space: true\n', '      track_unknown_space: true\n      rolling_window: true\n      width: 30\n      height: 30\n')
    if kind == 'mppi':                          # swap the DWB block, and the 4 lines above it that MPPI needs different
        i = s.index('    FollowPath:'); j = s.index('# =====', i); s = s[:i] + open(HERE + '/mppi_block.yaml').read().rstrip('\n') + '\n\n' + s[j:]
        s = re.sub(r'(controller_frequency:).*', r'\1 20.0', s); s = re.sub(r'(min_(?:x|y|theta)_velocity_threshold:).*', r'\1 0.001', s)
    return s
def change(s, name, value):
    if name.startswith('local.'):               # local costmap, e.g. local.inflation_radius
        i, j = s.index('\nlocal_costmap:'), s.index('\nglobal_costmap:'); part, n = re.subn(rf'(\n +{name[6:]}:)[^\n]*', rf'\g<1> {value}', s[i:j], count=1)
        assert n == 1, f'{name} not found'; return s[:i] + part + s[j:]
    i = s.index('    FollowPath:'); a, b = s[:i], s[i:]
    if '.' in name:
        c, k = name.split('.'); b, n = re.subn(rf'({c}:\s*{{[^}}]*?\b{k}:\s*)[^,}}\s]+', rf'\g<1>{value}', b, count=1)
        if not n: b, n = re.subn(rf'(\n      {c}:\s*\n(?:        .*\n)*?        {k}:)[^\n]*', rf'\g<1> {value}', b, count=1)
    elif re.search(rf'\n      {name}:', b): b, n = re.subn(rf'(\n      {name}:)[^\n]*', rf'\g<1> {value}', b, count=1)
    else: a, n = re.subn(rf'(\n    {name}:)[^\n]*', rf'\g<1> {value}', a, count=1)
    assert n == 1, f'{name} not found'; s = a + b
    if name == 'controller_frequency' and 'MPPI' in s: s = re.sub(r'(model_dt:)[^\n]*', rf'\g<1> {1/float(value):.4f}', s)   # MPPI wants one time step per command
    return s
def run(a):
    k, (label, text) = a; d = f'{OUT}/{label.replace("=", "_").replace(".", "_")}'; os.makedirs(d, exist_ok=True); y = d + '/nav2_params.yaml'; open(y, 'w').write(text); time.sleep(4*(k % 2))
    for i in range(3):                          # Nav2 sometimes hangs at start (F30): try again
        subprocess.run(['bash', HERE + '/run.sh', 'jerk', d], env={**os.environ, 'NAV_PARAMS': y, 'LESSON5_DOMAIN': str((40 if kind == 'mppi' else 50) + (2*k + i) % 10)}, stdout=open(d + '/out.txt', 'w'), stderr=subprocess.STDOUT)
        if os.path.exists(d + '/part.csv') and os.path.exists(d + '/load.txt'): break
    return row(label, d)
def row(label, d):
    t = open(d + '/out.txt').read(); g = re.findall(r'^goal .*: (.+?)(?: in (\d+) s)?$', t, re.M); n = re.findall(r'^nav2 to \S+ \S+ +(?:SUCCEEDED|ABORTED|CANCELED|stopped after 80 s) +(.*)$', t, re.M); v = [x.split() for x in n]
    ok = [int(x[1]) for x in g if x[0] == 'SUCCEEDED']; m = lambda c, f: f([float(x[c]) for x in v]) if v else float('nan'); mean = lambda z: sum(z)/len(z) if z else float('nan')
    l = re.search(r'controller_server +([\d.]+)% +([\d.]+)% +(\d+) MB', t); j = re.search(r'steps over 0.1 m/s: (\d+)', t); late = len(re.findall('missed its desired rate', open(d + '/nav.log').read()))
    r = dict(setting=label, goals=f'{len(ok)}/4', time_s=mean(ok), twitches=m(5, mean), jumps=int(j[1]) if j else -1, top_speed=m(1, max), acc_max=m(3, max), cpu=float(l[1]) if l else -1, cpu_peak=float(l[2]) if l else -1, mb=int(l[3]) if l else -1, late=late, clearance_cm=clearance(d))
    print(show(r), flush=True); return r
def clearance(d):
    import math, xml.etree.ElementTree as ET
    B = []
    for l in ET.parse(REPO + '/lesson5_ws/src/rmitbot_description/world/ed3_room.sdf').getroot().iter('link'):
        s = l.find('collision/geometry/box/size')
        if s is not None: x, y = map(float, l.findtext('pose').split()[:2]); a, b = map(float, s.text.split()[:2]); B.append((x-a/2, x+a/2, y-b/2, y+b/2))
    try: P = [(float(p['t0']), float(p['t1'])) for p in csv.DictReader(open(d + '/part.csv')) if p['kind'] == 'nav2']; T = [tuple(map(float, r)) for r in list(csv.reader(open(d + '/true.csv')))[1::10]]
    except (OSError, ValueError): return float('nan')
    best = 9
    for t, x, y, a in T:
        if not any(p < t < q for p, q in P): continue
        c, s = math.cos(a), math.sin(a)
        for i in range(-2, 3):
            for u, v in ((.17, i*.09), (-.17, i*.09), (i*.085, .18), (i*.085, -.18)):
                px, py = x + c*u - s*v, y + s*u + c*v; best = min(best, min(math.hypot(max(p-px, 0, px-q), max(r-py, 0, py-w)) for p, q, r, w in B))
    return 100*best
HEAD = f"{'setting':30s} {'goals':>5s} {'time':>5s} {'twitch/s':>8s} {'jumps':>5s} {'top m/s':>7s} {'closest':>8s} {'1 core':>7s} {'peak':>6s} {'memory':>7s} {'late':>5s}"
show = lambda r: f"{r['setting']:30s} {r['goals']:>5s} {r['time_s']:4.0f}s {r['twitches']:8.1f} {r['jumps']:5d} {r['top_speed']:7.2f} {r['clearance_cm']:5.0f} cm {r['cpu']:6.0f}% {r['cpu_peak']:5.0f}% {r['mb']:4d} MB {r['late']:5d}"
if __name__ == '__main__':
    OUT, kind = os.path.abspath(sys.argv[1]), sys.argv[2]; os.makedirs(OUT, exist_ok=True); base = settings(kind); jobs = []
    for a in sys.argv[3:]:
        if a == 'base': jobs.append((f'{kind}_base', base)); continue
        n, vs = a.split('='); jobs += [(f'{kind}_{n}={v}', change(base, n, v)) for v in vs.split(',')]
    print(HEAD, flush=True)
    with ThreadPoolExecutor(2) as ex: R = list(ex.map(run, enumerate(jobs)))
    with open(OUT + '/tune.csv', 'a') as f: w = csv.DictWriter(f, R[0]); f.tell() or w.writeheader(); w.writerows(R)
