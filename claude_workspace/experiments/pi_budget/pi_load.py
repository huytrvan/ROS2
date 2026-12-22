#!/usr/bin/env python3
"""How busy is the Raspberry Pi? Start the robot's programs, let it drive, then run on the Pi:   python3 pi_load.py [SECONDS] [LIMIT_PERCENT]
Needs only Python. Prints processor (100% = the whole Pi, all cores), memory, temperature, throttling, and the busiest programs. Limit: 80% (ASM1 U24)."""
import os, subprocess, sys, time
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else 80
CORES, HZ = os.cpu_count(), os.sysconf('SC_CLK_TCK')


def cpu_times():
    v = [int(x) for x in open('/proc/stat').readline().split()[1:9]]
    return sum(v), v[3] + v[4]                       # all, idle


def programs():
    found = {}
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            stat = open(f'/proc/{pid}/stat').read()
            used = stat[stat.rindex(')') + 2:].split()
            words = open(f'/proc/{pid}/cmdline').read().split('\0')
            name = os.path.basename(words[1] if 'python' in words[0] and len(words) > 1 else words[0])
            mb = int(open(f'/proc/{pid}/statm').read().split()[1]) * 4096 / 1e6
            found[pid] = (name, (int(used[11]) + int(used[12])) / HZ, mb)
        except (OSError, ValueError, IndexError):
            pass
    return found


def temperature():
    try:
        return int(open('/sys/class/thermal/thermal_zone0/temp').read()) / 1000
    except (OSError, ValueError):
        return 0


first, start, load, hot = programs(), time.time(), [], 0
before = cpu_times()
while time.time() - start < SECONDS:
    time.sleep(1)
    now = cpu_times()
    load.append(100 * (1 - (now[1] - before[1]) / max(1, now[0] - before[0])))
    before = now
    hot = max(hot, temperature())
last, seconds = programs(), time.time() - start
mem = {l.split(':')[0]: int(l.split()[1]) / 1e6 for l in open('/proc/meminfo')}
memory = 100 * (1 - mem['MemAvailable'] / mem['MemTotal'])
mean, peak = sum(load) / len(load), sorted(load)[int(0.95 * (len(load) - 1))]
for name, value in (('processor, average', mean), ('processor, busiest 5% of the time', peak), ('memory', memory)):
    print(f"{'OK      ' if value < LIMIT else 'TOO MUCH'} {name}: {value:.0f}% (limit {LIMIT:.0f}%)")
print(f'hottest {hot:.0f} C (the Pi 5 slows down from 80 C)')
try:
    flags = int(subprocess.run(['vcgencmd', 'get_throttled'], capture_output=True, text=True).stdout.split('=')[1], 16)
    print('slowed down or low voltage since the last start: ' + ('YES, check cooling and power supply' if flags else 'no'))
except (OSError, IndexError):
    pass
print(f'\n{"program":32s} {"of the Pi":>9s} {"1 core":>7s} {"memory":>8s}')
use = sorted(((100 * (c - first[p][1]) / seconds, n, mb) for p, (n, c, mb) in last.items() if p in first), reverse=True)
for one_core, name, mb in use[:15]:
    print(f'{name[:32]:32s} {one_core / CORES:8.1f}% {one_core:6.0f}% {mb:5.0f} MB')
