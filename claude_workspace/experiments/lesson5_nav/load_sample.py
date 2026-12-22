#!/usr/bin/env python3
"""Used by run.sh: processor time and memory of every program of the test, twice a second, from /proc. 100% = one processor core.
python3 load_sample.py PGID OUT_DIR   records until stopped;   python3 load_sample.py show OUT_DIR   prints the table.
path follower = controller_server, which holds DWB or MPPI and the local costmap; "driving" = only while it is following a path."""
import csv, os, sys, time
import statistics as st
HZ = os.sysconf('SC_CLK_TCK')
def procs(pg):
    for p in filter(str.isdigit, os.listdir('/proc')):
        try:
            s = open(f'/proc/{p}/stat').read(); r = s[s.rindex(')') + 2:].split()
            if int(r[2]) != pg: continue
            c = open(f'/proc/{p}/cmdline').read().split('\0'); n = os.path.basename(c[0])
            if n.startswith('python') and len(c) > 1: n = os.path.basename(c[1]) + (' ' + c[2] if os.path.basename(c[1]) == 'ros2' else '')
            m = [l for l in open(f'/proc/{p}/smaps_rollup') if l.startswith('Pss:')]
            yield p, n, (int(r[11]) + int(r[12]))/HZ, int(m[0].split()[1])/1024 if m else 0
        except (OSError, ValueError, IndexError): pass
if sys.argv[1] != 'show':
    f = open(sys.argv[2] + '/load.csv', 'w'); f.write('t,pid,name,cpu,mb\n'); old = {}; t0 = time.time(); last = t0
    while True:
        time.sleep(max(0, 0.5 - (time.time() - last))); now = time.time(); dt = now - last; last = now
        for p, n, c, m in procs(int(sys.argv[1])):
            if p in old: f.write(f'{now-t0:.1f},{p},{n},{100*(c-old[p])/dt:.1f},{m:.1f}\n')
            old[p] = c
        f.flush()
R = {}
for r in csv.DictReader(open(sys.argv[2] + '/load.csv')): R.setdefault(r['name'], []).append((float(r['t']), float(r['cpu']), float(r['mb'])))
q = R.get('controller_server', []); hi = sorted(c for _, c, _ in q)[int(.9*len(q))] if q else 0; T = {t for t, c, _ in q if c > hi/2}      # moments of path following
print(f"{'program':32s} {'driving':>8s} {'peak':>7s} {'memory':>8s}")
for n, v in sorted(R.items(), key=lambda k: -st.mean([c for t, c, _ in k[1] if t in T] or [0])):
    d = [c for t, c, _ in v if t in T]
    if d and st.mean(d) > .5: print(f'{n:32s} {st.mean(d):7.1f}% {sorted(d)[int(.98*(len(d)-1))]:6.1f}% {max(m for *_, m in v):5.0f} MB')
