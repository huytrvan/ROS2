#!/usr/bin/env python3
"""Tests webcam_check.py with a virtual webcam whose lens, noise and distances are known (no camera needed, about 1 min).  python3 test_webcam_check.py OUT_DIR"""
import math, os, re, subprocess, sys
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(1); W, H = 640, 480
K = np.array([[610., 0, 331], [0, 611, 229], [0, 0, 1]]); D = np.array([-.12, .06, .001, -.0015, 0]); NOISE, TRUE, TAG = 4.0, 1.200, .130; S = 3
u, v = np.meshgrid((np.arange(W*S) + .5)/S - .5, (np.arange(H*S) + .5)/S - .5); RAY = np.c_[cv2.undistortPoints(np.stack([u.ravel(), v.ravel()], 1).reshape(-1, 1, 2), K, D).reshape(-1, 2), np.ones(u.size)]
def look(tex, m_per_px, r, t):             # picture of a flat sheet (centre at t) through the lens; drawn 3x finer, then averaged
    R = cv2.Rodrigues(np.float64(r))[0]; n = R[:, 2]; P = RAY*((n @ t)/(RAY @ n))[:, None] - t; x, y = P @ R[:, 0], P @ R[:, 1]; h, w = tex.shape
    im = cv2.remap(tex, np.float32(x/m_per_px + w/2 - .5).reshape(H*S, W*S), np.float32(y/m_per_px + h/2 - .5).reshape(H*S, W*S), cv2.INTER_LINEAR, borderValue=110)
    return cv2.GaussianBlur(cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA), (0, 0), .6)
def noisy(f): return cv2.cvtColor(np.clip(f + rng.normal(0, NOISE, f.shape), 0, 255).round().astype(np.uint8), cv2.COLOR_GRAY2BGR)
def video(name, frames): o = cv2.VideoWriter(f'{OUT}/{name}.avi', cv2.VideoWriter_fourcc(*'FFV1'), 30, (W, H)); [o.write(f) for f in frames]; o.release()
q = 50; b = np.full((9*q, 11*q), 215., np.float32); [b.__setitem__((slice((j + 1)*q, (j + 2)*q), slice((i + 1)*q, (i + 2)*q)), 35.) for j in range(7) for i in range(9) if (i + j) % 2 == 0]
F = []
while len(F) < 40*3:                       # 40 places, 3 pictures each: the live picture taking needs a still board
    z = rng.uniform(.32, .75); t = np.array([rng.uniform(-.42, .42)*z, rng.uniform(-.3, .3)*z, z]); r = rng.uniform(-.6, .6, 3)*(1, 1, .4); f = look(b, .025/q, r, t); F += [noisy(f) for _ in range(3)]
video('board', F)
D36 = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11); g = getattr(cv2.aruco, 'generateImageMarker', None) or cv2.aruco.drawMarker; tx = np.full((500, 500), 215., np.float32); tx[50:450, 50:450] = np.where(g(D36, 3, 400) > 0, 215, 35)
d = np.array([.1, -.05, 1]); f = look(tx, TAG/400, (0, math.radians(25), 0), d/np.linalg.norm(d)*TRUE); video('tag', [noisy(f) for _ in range(40)])
def run(*o): return subprocess.run([sys.executable, HERE + '/webcam_check.py', *o, '--out', OUT], capture_output=True, text=True)
c, s = run('calib', '--dev', OUT + '/board.avi', '--views', '30'), run('still', '--dev', OUT + '/tag.avi'); t = run('tag', '--dev', OUT + '/tag.avi', '--size', str(TAG), '--true', str(TRUE)); text = c.stdout + s.stdout + t.stdout; print(text, c.stderr[-600:], s.stderr[-600:], t.stderr[-600:])
def num(p): m = re.search(p, text); return float(m[1]) if m else math.nan
bad = 0
for name, got, want, tol in (('fx', num(r'fx ([\d.]+)'), K[0, 0], 4), ('fy', num(r'fy ([\d.]+)'), K[1, 1], 4), ('cx', num(r'cx ([\d.]+)'), K[0, 2], 4), ('cy', num(r'cy ([\d.]+)'), K[1, 2], 4), ('noise', num(r'noise ([\d.]+)'), NOISE, .3), ('tag distance', num(r'distance ([\d.]+)'), TRUE, .012), ('tag read %', num(r'read in (\d+)%'), 100, 5), ('tag number', num(r'number (\d+)'), 3, 0), ('tag angle', num(r'seen (\d+) deg'), 25, 6)):
    ok = abs(got - want) <= tol; bad += not ok; print(f'{"ok  " if ok else "BAD "} {name}: {got} (true {want}, allowed +-{tol})')
print('PASS' if not bad else 'FAIL'); sys.exit(bad > 0)
