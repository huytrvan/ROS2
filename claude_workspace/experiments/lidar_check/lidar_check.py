#!/usr/bin/env python3
"""Measure what the real RPLIDAR delivers on /scan (22 Dec 2026, for the sim lidar values in rmitbot_laser.xacro).

Run by lidar_check.sh (which starts the driver). Records N scans and prints:
  rate (Hz), points per scan, angle_increment (deg), driver range_min / range_max,
  share of invalid returns (inf / 0 / NaN),
  the target: the beam at TARGET_DEG (or the closest valid one within +/-WIN deg) -> median, std, min, max of its range over N scans,
  blocked sectors: angles that read closer than BLOCK_M in more than 80 % of scans (mast / lift base once mounted).
Writes scans.csv (one row per scan: t, then every range) and summary.txt into OUT.

Usage: python3 lidar_check.py OUT [N=200] [TARGET_DEG=0] [TRUE_M=] [WIN=3] [BLOCK_M=0.30]
"""
import sys, os, math, time, csv, statistics as st
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

out = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 200
TARGET = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
TRUE = float(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4] else None
WIN = float(sys.argv[5]) if len(sys.argv) > 5 else 3.0
BLOCK = float(sys.argv[6]) if len(sys.argv) > 6 else 0.30


class Rec(Node):
    def __init__(self):
        super().__init__('lidar_check')
        self.scans = []
        self.create_subscription(LaserScan, '/scan', self.cb, qos_profile_sensor_data)

    def cb(self, m):
        self.scans.append((time.monotonic(), m))


def ok(r, m):
    return math.isfinite(r) and m.range_min <= r <= m.range_max


def main():
    os.makedirs(out, exist_ok=True)
    rclpy.init(); n = Rec(); t0 = time.monotonic()
    while len(n.scans) < N and time.monotonic() - t0 < 60 + N:
        rclpy.spin_once(n, timeout_sec=0.1)
    S = n.scans
    if len(S) < 10:
        print('ERROR: only %d scans on /scan in %.0f s (driver running? port? scan_mode?)' % (len(S), time.monotonic() - t0)); return 1
    m0 = S[0][1]
    dt = (S[-1][0] - S[0][0]) / (len(S) - 1)
    pts = [len(m.ranges) for _, m in S]
    inv = sum(1 for _, m in S for r in m.ranges if not ok(r, m)) / sum(pts)
    L = ['scans recorded          %d' % len(S),
         'scan rate               %.2f Hz (arrival times; the message scan_time says %.3f s)' % (1 / dt, m0.scan_time),
         'points per scan         %d .. %d (median %d)' % (min(pts), max(pts), st.median(pts)),
         'angle increment         %.3f deg, angles %.1f .. %.1f deg' % (math.degrees(m0.angle_increment), math.degrees(m0.angle_min), math.degrees(m0.angle_max)),
         'driver range limits     %.3f .. %.3f m (what the driver reports, not a measurement)' % (m0.range_min, m0.range_max),
         'invalid returns         %.1f %% of all points (inf, 0 or outside the limits)' % (100 * inv)]

    # Target: per scan, the beam closest to TARGET (a flat board or wall placed there, facing the lidar). One beam,
    # not the nearest of several: the minimum of noisy points reads short and hides the noise. If that beam is
    # invalid, the closest valid beam within +/-WIN deg.
    tr = []
    for _, m in S:
        cand = []
        for i, r in enumerate(m.ranges):
            d = abs((math.degrees(m.angle_min + i * m.angle_increment) - TARGET + 180) % 360 - 180)
            if d <= WIN and ok(r, m): cand.append((d, r))
        if cand: tr.append(min(cand)[1])
    if len(tr) >= 5:
        med = st.median(tr); sd = st.pstdev(tr)
        L.append('target at %+.0f deg      median %.4f m, std %.4f m, min %.4f, max %.4f (%d of %d scans saw it)' % (TARGET, med, sd, min(tr), max(tr), len(tr), len(S)))
        if TRUE is not None:
            L.append('  vs tape %.3f m        error %+.1f mm (%+.2f %%); datasheet accuracy 1 %% up to 3 m' % (TRUE, 1000 * (med - TRUE), 100 * (med - TRUE) / TRUE))
        L.append('  -> sim noise stddev   %.4f m (rmitbot_laser.xacro <noise><stddev>, now 0.01)' % sd)
    else:
        L.append('target at %+.0f deg      nothing seen within +/-%g deg (move the board, or give another angle)' % (TARGET, WIN))

    # Blocked sectors: the robot itself. Closer than BLOCK, or no valid return at all (closer than range_min reads as inf / 0).
    nb = len(m0.ranges); close = [0] * nb; none = [0] * nb; ns = 0
    for _, m in S:
        if len(m.ranges) != nb: continue
        ns += 1
        for i, r in enumerate(m.ranges):
            if ok(r, m) and r < BLOCK: close[i] += 1
            elif not ok(r, m): none[i] += 1
    def sectors(cnt):
        idx = [i for i in range(nb) if cnt[i] > 0.8 * ns]
        if not idx: return 'none'
        segs, s0 = [], idx[0]
        for a, b in zip(idx, idx[1:] + [None]):
            if b != a + 1: segs.append((s0, a)); s0 = b
        deg = lambda k: math.degrees(m0.angle_min + k * m0.angle_increment)
        return ', '.join('%.0f..%.0f deg' % (deg(x), deg(y)) for x, y in segs)
    L.append('always closer than %.2f m  %s' % (BLOCK, sectors(close)))
    L.append('always invalid             %s (blocked closer than range_min, or open space / black or glass surfaces)' % sectors(none))

    txt = '\n'.join(L); print(txt)
    open(os.path.join(out, 'summary.txt'), 'w').write(txt + '\n')
    with open(os.path.join(out, 'scans.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['t_s'] + ['r%d' % i for i in range(nb)])
        for t, m in S: w.writerow([round(t - S[0][0], 4)] + [round(r, 4) if math.isfinite(r) else '' for r in m.ranges])
    return 0


sys.exit(main())
