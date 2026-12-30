#!/usr/bin/env python3
"""What do the wheels do when the motor power comes back after an emergency stop?   surge_check.py ESP32_PROGRAM
Drives the pretend ESP32 (Harry's firmware) like the Pi: 100 commands per second, ramps of 10 rad/s2. All cases run at the same time, about 20 s."""
import csv, glob, math, os, re, subprocess, sys, tempfile, threading, time

def case(name, plan, start=()):
    """plan: list of (seconds, wheel speed the Pi asks for or None = says nothing, command for the pretend hardware)"""
    d = tempfile.mkdtemp(); port, log = d + '/p', d + '/log.csv'
    p = subprocess.Popen([sys.argv[1], port, log], stdin=subprocess.PIPE, text=True)
    say = lambda s: (p.stdin.write(s + '\n'), p.stdin.flush())
    while not os.path.exists(port): time.sleep(.02)
    f = os.open(port, os.O_RDWR | os.O_NONBLOCK); lines, marks, now = '', [], 0.0
    for s in start: say(s)
    for seconds, want, hw in plan:
        if hw: say(hw)
        marks.append(time.time() - 1.7e9); end = time.time() + seconds
        while time.time() < end:
            if want is not None:
                now += max(-.1, min(.1, want - now)); os.write(f, ('<' + '\t'.join([f'{now:.2f}'] * 4) + '>\n').encode())
            try: lines += os.read(f, 4096).decode('utf8', 'replace')
            except BlockingIOError: pass
            time.sleep(.01)
        if want is None: now = 0.0
    p.kill(); rows = [[float(x) for x in r] for r in list(csv.reader(open(log)))[1:-1]]; marks.append(1e18)
    peak = [max((max(abs(v) for v in r[5:9]) for r in rows if a <= r[0] < b), default=0) for a, b in zip(marks, marks[1:])]
    end = [next((r[5:9] for r in reversed(rows) if a <= r[0] < b), [0]*4) for a, b in zip(marks, marks[1:])]
    out[name] = (peak, end, re.findall(r'!\w+', lines))

V = lambda ms: ms / .0485        # robot speed m/s to wheel rad/s
out, jobs = {}, []
def add(*a, **k): jobs.append(threading.Thread(target=case, name=a[0], args=a, kwargs=k))
for v in (.05, .1, .3, .5):
    add(f'e-stop at {v} m/s, 3 s, program drives on', [(2.5, V(v), None), (3, V(v), 'power 0'), (1.5, V(v), 'power 1'), (4, 0, None), (2, V(v), None)])
for t in (.2, .4, .6, .8, 1.0):
    add(f'e-stop at 0.3 m/s, released after {t} s', [(2, V(.3), None), (t, V(.3), 'power 0'), (1.5, V(.3), 'power 1')])
add('program ended, then released', [(2, V(.3), None), (3, None, 'power 0'), (2, None, 'power 1')])
add('Pi asks 0 for 1 s, then drives, power still off', [(2, V(.3), None), (2, V(.3), 'power 0'), (1, 0, None), (1, V(.3), None), (1.5, V(.3), 'power 1')])
add('wheel 2 blocked at 0.3 m/s', [(2, V(.3), None), (2.5, V(.3), 'block 2')])
for fr in (0, .1, .2, .3):
    for v in (.02, .05, .2, .5): add(f'normal: friction {fr}, {v} m/s, back, stop', [(3, V(v), None), (4, -V(v), None), (2, 0, None), (2, V(v), None)], start=[f'friction {fr}'])
for j in jobs: j.start()
for j in jobs: j.join()
print('Highest wheel speed in each part (rad/s), what the ESP32 said')
for j in jobs:
    n = j.name; peak, end, said = out[n]; print(f'{n:52s}', ' '.join(f'{x:5.1f}' for x in peak), ' ', ' '.join(said) or '-', ('  end ' + ' '.join(f'{x:.1f}' for x in end[-1])) if 'blocked' in n else '')
