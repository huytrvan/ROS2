#!/usr/bin/env python3
"""Compare the scan modes recorded by lidar_check.sh (22 Dec 2026).
Usage: python3 analyse_scans.py LOG_DIR_PREFIX OUT.png [PANEL_HALF_DEG=8]     e.g. logs/lidar/2026-12-22_2030
Per mode: valid beams, noise (std per beam over all scans) by range, and a straight line fitted through the flat target
at 0 deg: its shortest distance and its tilt, which a single beam cannot tell apart."""
import csv, glob, math, sys, statistics as st
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
half = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0
fig, ax = plt.subplots(figsize=(8, 8)); fig.set_layout_engine('tight')
for f, col in zip(sorted(glob.glob(sys.argv[1] + '_*/scans.csv')), ('tab:blue', 'tab:orange', 'tab:green', 'tab:red')):
    mode = f.split('_')[-1].split('/')[0]
    rows = list(csv.reader(open(f)))[1:]
    a = np.array([[float(v) if v else np.nan for v in r[1:]] for r in rows]); a[(a < 0.15) | (a > 12)] = np.nan
    n = a.shape[1]; deg = np.linspace(-179, 180, n); ok = np.isfinite(a).mean(0)
    with np.errstate(all='ignore'): med = np.nanmedian(a, 0); sd = np.nanstd(a, 0)
    good = ok > 0.8; x, y = med * np.cos(np.radians(deg)), med * np.sin(np.radians(deg))
    s = good & (abs(deg) <= half); p = np.polyfit(y[s], x[s], 1); res = x[s] - np.polyval(p, y[s])
    dist = p[1] / math.hypot(1, p[0])
    print(f'{mode:12s} valid {100*np.isfinite(a).mean():.0f}% | beams seen in >80% of scans {good.sum()} of {n} | target line: {dist:.4f} m, tilt {math.degrees(math.atan(p[0])):+.1f} deg, scatter {1000*res.std():.1f} mm ({s.sum()} beams)')
    for lo, hi in ((.15, .5), (.5, 1.5), (1.5, 3), (3, 6), (6, 12)):
        q = good & (med >= lo) & (med < hi)
        if q.sum() > 3: print(f'      {lo:4}-{hi:<4} m: {q.sum():3d} beams, noise median {1000*np.median(sd[q]):.1f} mm, 90% below {1000*np.percentile(sd[q], 90):.1f} mm')
    print('      range at -90 / +90 / 180 deg:', *[f'{np.nanmedian(med[abs((deg-d+180)%360-180) <= 3]):.2f}' for d in (-90, 90, 180)])
    ax.plot(-y[good], x[good], '.', ms=3, color=col, label=mode)
ax.plot(0, 0, 'k^', ms=9); ax.annotate('lidar, narrow end up', (0, 0), xytext=(8, -12), textcoords='offset points')
ax.set(aspect='equal', xlabel='right (+)  m', ylabel='0 deg direction (narrow end)  m', title='RPLIDAR A1M8 on the bench, median of 200 scans'); ax.grid(alpha=.3); ax.legend(); ax.set_xlim(-3, 3); ax.set_ylim(-3, 3)
fig.savefig(sys.argv[2], dpi=100)
