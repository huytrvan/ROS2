#!/usr/bin/env python3
"""Compare a SLAM map with the true map of the same world (both ROS map .yaml/.pgm, same frame).
Usage: python3 compare_maps.py TRUE_map.yaml SLAM_map.yaml
Prints: how far each SLAM wall cell is from the nearest true wall (median, 95 %, max), and how much of the true wall
the SLAM map found within 0.10 m. 22 Dec 2026."""
import math, os, sys
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_world import read_pgm

def cells(path):
    m = yaml.safe_load(open(path)); res = m['resolution']; ox, oy = m['origin'][:2]
    W, H, rows = read_pgm(os.path.join(os.path.dirname(os.path.abspath(path)), m['image']))
    th = m.get('occupied_thresh', 0.65)
    return res, [(ox + (i + 0.5) * res, oy + (H - j - 0.5) * res) for j, r in enumerate(rows) for i, v in enumerate(r) if (255 - v) / 255 > th]

def nearest(pts, ref, res, reach=1.0):
    grid = {}
    for x, y in ref: grid.setdefault((round(x / res), round(y / res)), []).append((x, y))
    n = int(reach / res) + 1; out = []
    for x, y in pts:
        gx, gy = round(x / res), round(y / res); best = reach
        for dx in range(-n, n + 1):
            for dy in range(-n, n + 1):
                for qx, qy in grid.get((gx + dx, gy + dy), ()):
                    best = min(best, math.hypot(qx - x, qy - y))
        out.append(best)
    return sorted(out)

res_t, true = cells(sys.argv[1]); res_s, slam = cells(sys.argv[2])
if not slam: sys.exit("SLAM map has no occupied cells")
d = nearest(slam, true, res_t); c = nearest(true, slam, res_s)
q = lambda a, f: a[min(len(a) - 1, int(f * len(a)))]
print(f"SLAM wall cells {len(slam)}, true wall cells {len(true)}")
print(f"SLAM wall -> nearest true wall: median {q(d, .5) * 100:.1f} cm, 95% {q(d, .95) * 100:.1f} cm, max {d[-1] * 100:.1f} cm (1 m = nothing near)")
print(f"true wall found by SLAM within 10 cm: {sum(v <= 0.10 for v in c) / len(c) * 100:.0f}% (walls the lidar never saw count as missed)")
