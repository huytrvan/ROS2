#!/usr/bin/env python3
"""How small, how far and how slanted may an AprilTag be? Draws tag 36h11 id 0 as a webcam would see it (lens blur, movement, noise, weak light) and
reads it with the library apriltag_ros uses. A tag's size in PIXELS decides, so one table covers every tag size and distance: distance = f * B / pixels.
Usage: python3 tag_limits.py OUT_DIR      (about 1 minute, 8 processes)"""
import ctypes, math, os, subprocess, sys, time
from multiprocessing import Pool
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(HERE + '/../../..'); LIB = os.path.expanduser('~/ros2_env/apriltag_ws/install/apriltag')
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
F = 528.0; W, H = 640, 480                 # focal length of the simulated camera at 640 x 480
TAG = cv2.imread(REPO + '/lesson6_ws/src/rmitbot_description/models/apriltag_36h11_0/materials/textures/tag36h11_0_lowres.png', cv2.IMREAD_GRAYSCALE)
#           lens blur, movement (px), noise (of 255), black, white
SCENE = {'good': (0.6, 0, 3, 25, 230), 'poor': (1.1, 3, 8, 50, 150)}
S = 4                                      # drawn 4x finer, then averaged like camera pixels
def lib():
    global L
    so = OUT + '/detect.so'
    L = ctypes.CDLL(so); L.setup.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_int]
def picture(px, yaw, scene, rng, w=W, h=H, f=F):
    """black square px pixels wide when seen straight on, turned by yaw degrees; returns the picture and the true distance for B = 1 m"""
    blur, move, noise, black, white = SCENE[scene]; z = f/px; q = 0.625       # half of the whole print: 10 squares, black = 8
    a, r = math.radians(yaw), math.radians(rng.uniform(-4, 4)); cx, cy = w/2 + rng.uniform(-40, 40), h/2 + rng.uniform(-40, 40)
    P = np.array([(-q, -q, 0), (q, -q, 0), (q, q, 0), (-q, q, 0)]); R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]) @ np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    t = np.array([(cx - w/2)*z/f, (cy - h/2)*z/f, z]); C = (R @ P.T).T + t
    uv = np.float32([(f*c[0]/c[2] + w/2, f*c[1]/c[2] + h/2) for c in C])
    m = int(max(np.ptp(uv[:, 0]), np.ptp(uv[:, 1]))/2 + 12); x0, y0 = int(cx) - m, int(cy) - m; n = 2*m       # only draw around the tag
    src = np.float32([(0, 0), (10, 0), (10, 10), (0, 10)])*40; big = cv2.resize(TAG, (400, 400), interpolation=cv2.INTER_NEAREST).astype(np.float32)/255*(white - black) + black
    M = cv2.getPerspectiveTransform(np.float32(src - 0.5), np.float32((uv - (x0, y0))*S - 0.5)); wall = (white + black)/2
    d = cv2.warpPerspective(big, M, (n*S, n*S), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=float(wall)); d = cv2.resize(d, (n, n), interpolation=cv2.INTER_AREA)
    if blur: d = cv2.GaussianBlur(d, (0, 0), blur)
    if move: d = cv2.blur(d, (move, 1))
    im = np.full((h, w), wall, np.float32); ys, xs = slice(max(y0, 0), min(y0 + n, h)), slice(max(x0, 0), min(x0 + n, w)); im[ys, xs] = d[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    return np.clip(im + rng.normal(0, noise, im.shape), 0, 255).astype(np.uint8), t
O = np.float32([(-.5, .5, 0), (.5, .5, 0), (.5, -.5, 0), (-.5, -.5, 0)])
def job(a):
    px, yaw, scene, dec, n = a; rng = np.random.default_rng(abs(hash((px, yaw, scene == 'good', dec))) % 2**32); L.setup(dec, 0.25, 1); ok = wrong = 0; err = []
    for _ in range(n):
        im, t = picture(px, yaw, scene, rng); c = (ctypes.c_double*8)(); r = L.detect(im.ctypes.data_as(ctypes.c_void_p), W, H, c); wrong += r < 0
        if r == 1:
            ok += 1; k = np.array(c, np.float32).reshape(4, 2)
            s, rv, tv = cv2.solvePnP(O, k, np.float32([[F, 0, W/2], [0, F, H/2], [0, 0, 1]]), None, flags=cv2.SOLVEPNP_IPPE_SQUARE)
            if s: err.append(np.linalg.norm(tv.ravel() - t)/np.linalg.norm(t))
    return (*a[:4], ok/n, wrong, 100*float(np.percentile(err, 95)) if len(err) > 4 else float('nan'))
if __name__ == '__main__':
    subprocess.run(['gcc', '-O2', '-shared', '-fPIC', HERE + '/detect.c', '-o', OUT + '/detect.so', f'-I{LIB}/include', f'-L{LIB}/lib', '-lapriltag', f'-Wl,-rpath,{LIB}/lib'], check=True)
    PX = (10, 12, 14, 16, 18, 20, 24, 28, 32, 40, 56); YAW = (0, 30, 45, 60, 70); N = 40
    with Pool(8, lib) as pool: R = pool.map(job, [(p, y, s, d, N) for s in SCENE for d in (1.0, 2.0) for y in YAW for p in PX], chunksize=2)
    T = {r[:4]: r[4:] for r in R}
    with open(OUT + '/tag_limits.csv', 'w') as fo: fo.write('pixels,angle_deg,scene,decimate,read_rate,wrong_id,distance_error_95_percent\n'); fo.writelines(','.join(str(round(v, 3) if isinstance(v, float) else v) for v in r) + '\n' for r in R)
    print(f'{len(R)*N} pictures, wrong tag numbers: {sum(r[5] for r in R)}\n\nSmallest black square (pixels) that is read in at least 95% of the pictures, and from there on up:')
    print('picture  decimate ' + ''.join(f'{y:>7d} deg' for y in YAW)); need = {}
    for s in SCENE:
        for d in (1.0, 2.0):
            o = f'{s:8s} {d:.0f}       '
            for y in YAW:
                good = [p for i, p in enumerate(PX) if all(T[(q, y, s, d)][0] >= 0.95 for q in PX[i:])]; need[(s, d, y)] = good[0] if good else None; o += f'{good[0] if good else "none":>11}'
            print(o)
    print('\nDistance error (95% of pictures stay below), straight on / 45 deg:')
    for s in SCENE: print(f'  {s}: ' + ', '.join(f'{p} px {T[(p, 0, s, 1.0)][2]:.1f} / {T[(p, 45, s, 1.0)][2]:.1f}%' for p in (16, 20, 28, 40, 56)))
    print('\nFarthest reliable distance (m) up to 45 deg from the side, poor picture:'); B = (0.05, 0.08, 0.10, 0.1296, 0.16)
    print('camera picture        ' + ''.join(f'{1000*b:>7.0f} mm' for b in B))
    for name, k in (('320 x 240', .5), ('640 x 480', 1), ('1280 x 960', 2)):
        for d in (1.0, 2.0): n = need[('poor', d, 45)]; print(f'{name:11s} decimate {d:.0f} ' + ''.join(f'{(F*k*b/n if n else 0):>10.2f}' for b in B))
    print('\nTime for one picture on this PC, one processor core:'); lib(); rng = np.random.default_rng(1)
    for w, h in ((320, 240), (640, 480), (1280, 960)):
        im, _ = picture(40*w/640, 20, 'poor', rng, w, h, F*w/640); im = im.copy()
        for d in (1.0, 2.0):
            L.setup(d, 0.25, 1); c = (ctypes.c_double*8)(); t0 = time.process_time(); [L.detect(im.ctypes.data_as(ctypes.c_void_p), w, h, c) for _ in range(40)]; print(f'  {w} x {h}, decimate {d:.0f}: {(time.process_time() - t0)/40*1000:.1f} ms')
