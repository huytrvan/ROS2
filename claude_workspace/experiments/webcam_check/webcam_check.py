#!/usr/bin/env python3
"""Measure a USB webcam: what it can do, how fast and noisy it is, its lens (calibration), and how well it reads an AprilTag. 24 Dec 2026.
No ROS needed, only OpenCV. Run the steps in this order (a normal terminal on the VM, the PC or the Pi):
  python3 webcam_check.py modes                      picture sizes, and the frame rate it really reaches in each
  python3 webcam_check.py still                      camera and scene still, 10 s: noise, light flicker, lost pictures, sharpness
  python3 webcam_check.py board                      makes chessboard_A4.pdf: print at 100% and tape it FLAT on something stiff
  python3 webcam_check.py calib --square 0.025       lens: show the board, pictures are taken by themselves (q = finish early)
  python3 webcam_check.py tag --size 0.130 --true 1.000    AprilTag 36h11 at a taped distance lens to tag: read rate and distance error
Options: --dev 0 (= /dev/video0), --dev ssh:pi (calib and tag: the webcam stays on the Pi, the window opens here)  --res 640x480  --fps 30  --fmt MJPG|YUYV  --out DIR  --images DIR (calib: use saved pictures)  --cal FILE (tag)
Results: logs/webcam/<date>/: summary.txt, webcam_calibration.yaml (the file usb_cam reads), pictures. Same --res for calib, tag and the robot:
a calibration only holds for its own picture size, and only while the focus does not move (switch autofocus off if the camera has it)."""
import argparse, datetime, glob, math, os, re, subprocess, sys, threading, time
import cv2, numpy as np
REPO = os.path.abspath(os.path.dirname(os.path.abspath(__file__)) + '/../../..')
P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = P.add_argument
A('step', choices=['modes', 'still', 'board', 'calib', 'tag']); A('--dev', default='0', help='number, /dev/videoN, or a video file (test)'); A('--res', default='640x480'); A('--fps', type=float, default=30)
A('--fmt', default='MJPG'); A('--out'); A('--images'); A('--square', type=float, default=0.025, help='side of one square in m'); A('--corners', default='8x6', help='inner corners')
A('--views', type=int, default=35); A('--cal'); A('--size', type=float, default=0.130, help='black square of the tag in m'); A('--true', type=float, help='taped distance in m'); A('--seconds', type=float, default=10)
a = P.parse_args(); W, H = map(int, a.res.split('x')); CW, CH = map(int, a.corners.split('x'))
OUT = a.out or f'{REPO}/logs/webcam/{datetime.date.today()}'; os.makedirs(OUT, exist_ok=True); DEV = '/dev/video' + a.dev if a.dev.isdigit() else a.dev
def say(s):
    print(s, flush=True); open(OUT + '/summary.txt', 'a').write(s + '\n')
class Far:
    """A webcam on another computer, through ssh. Always the newest picture: old ones are thrown away, else the window lags behind the hand"""
    def __init__(self, host):
        self.new, self.end = threading.Condition(), False; self.jpg = None
        self.p = subprocess.Popen(['ssh', '-o', 'BatchMode=yes', host, f'exec v4l2-ctl -d /dev/video0 --set-fmt-video=width={W},height={H},pixelformat=MJPG --set-parm=15 --stream-mmap=3 --stream-to=- 2>/dev/null'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=self.listen, daemon=True).start()
    def listen(self):
        b = b''
        while d := self.p.stdout.read1(65536):
            b += d
            while (i := b.find(b'\xff\xd8\xff')) >= 0 and (j := b.find(b'\xff\xd9', i)) >= 0:
                with self.new: self.jpg = b[i:j + 2]; self.new.notify_all()
                b = b[j + 2:]
        with self.new: self.end = True; self.new.notify_all()
    def read(self):
        with self.new:
            if not self.new.wait_for(lambda: self.jpg or self.end, 15) or not self.jpg: return False, None
            d, self.jpg = self.jpg, None
        f = cv2.imdecode(np.frombuffer(d, np.uint8), 1); return f is not None, f
    def release(self): self.p.kill()
def camera(w=W, h=H, fps=None, fmt=None):
    if DEV.startswith('ssh:'):
        c = Far(DEV[4:]); ok, f = c.read()
        if not ok: sys.exit('No picture from there. Is the webcam plugged in, and does another program use it (live window, page)?')
        return c
    if not DEV.startswith('/dev/'): return cv2.VideoCapture(DEV)                   # a video file, for testing this script
    if not os.path.exists(DEV): sys.exit(f'No {DEV}. Found: {sorted(glob.glob("/dev/video*")) or "no camera"}. In a VM: connect the webcam to the VM first (VM > Removable Devices).')
    c = cv2.VideoCapture(DEV, cv2.CAP_V4L2)
    c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*(fmt or a.fmt))); c.set(cv2.CAP_PROP_FRAME_WIDTH, w); c.set(cv2.CAP_PROP_FRAME_HEIGHT, h); c.set(cv2.CAP_PROP_FPS, fps or a.fps)
    if not c.isOpened() or not c.read()[0]: sys.exit(f'{DEV} gives no picture. Another program using it? A webcam often has two devices: try --dev 1 or 2.  In VMware: VM > Settings > USB Controller > USB 3.1.')
    return c
def grab(c, seconds):
    """pictures (grey) and arrival times; the first second is thrown away while brightness settles"""
    live = DEV.startswith(('/dev/', 'ssh:')); t0 = time.monotonic(); F, T = [], []
    while live and time.monotonic() - t0 < 1: c.read()
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        ok, f = c.read()
        if not ok: break
        T.append(time.monotonic()); F.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    if len(F) < 10: sys.exit(f'Only {len(F)} pictures in {seconds:.0f} s.')
    return F, np.array(T)
def v4l(*o): return subprocess.run(['v4l2-ctl', '-d', DEV, *o], capture_output=True, text=True).stdout
def finish(): print(f'\nSaved in {OUT}')

def modes():
    if not os.path.exists(DEV): camera()
    info = v4l('--list-formats-ext'); open(OUT + '/formats.txt', 'w').write(v4l('--info') + info + v4l('--list-ctrls-menus')); say(f'== modes of {DEV}: ' + (re.findall(r'Card type\s*:\s*(.*)', v4l('--info')) or ['?'])[0])
    fmt, size, best = None, None, {}
    for l in info.splitlines():
        if m := re.search(r"'(\w{4})'", l): fmt = m[1]
        elif m := re.search(r'Size: Discrete (\d+)x(\d+)', l): size = (int(m[1]), int(m[2]))
        elif (m := re.search(r'\(([\d.]+) fps', l)) and fmt in ('MJPG', 'YUYV'): best[(fmt, *size)] = max(best.get((fmt, *size), 0), float(m[1]))
    want = [k for k in best if k[1:] in ((320, 240), (640, 480), (1280, 720), (1280, 960), (1920, 1080))] or list(best)[:8]
    for f, w, h in want:
        c = camera(w, h, best[(f, w, h)], f); got = (int(c.get(3)), int(c.get(4))); _, T = grab(c, 2.5); c.release(); r = (len(T) - 1)/(T[-1] - T[0])
        say(f'{f} {w}x{h}: promised {best[(f, w, h)]:.0f}, measured {r:.1f} pictures/s' + ('' if got == (w, h) else f'  (camera gave {got[0]}x{got[1]} instead)'))
    say('All settings (exposure, focus, white balance): formats.txt')

def still():
    c = camera(); F, T = grab(c, a.seconds); c.release(); X = np.stack(F[:300]).astype(np.float32); D = np.diff(X, axis=0); mean = X.mean((1, 2)); gap = np.diff(T)
    # noise: difference of neighbours, minus the change of the whole picture (light flicker); / sqrt 2 because two pictures are noisy
    D -= np.median(D, axis=(1, 2), keepdims=True); mid = (X.mean(0) > 20) & (X.mean(0) < 235); M = D[:, mid] if mid.any() else D.reshape(len(D), -1)
    lim = 4*max(1.4826*np.median(np.abs(M)), 1); calm = np.abs(M) < lim; noise = M[calm].std()/math.sqrt(2); moved = (~calm).mean(1).max()      # big jumps = something moved: not counted as noise
    lap = cv2.Laplacian(F[-1], cv2.CV_64F).var()
    say(f'== still {F[0].shape[1]}x{F[0].shape[0]} {a.fmt}, {len(F)} pictures')
    say(f'rate {(len(T) - 1)/(T[-1] - T[0]):.1f} pictures/s; time between pictures: median {np.median(gap)*1e3:.0f} ms, longest {gap.max()*1e3:.0f} ms, pauses over 1.5x the median: {(gap > 1.5*np.median(gap)).sum()}')
    say(f'brightness {mean.mean():.0f} of 255 (good: 80 to 170), too dark or too bright pixels {((X[-1] < 3) | (X[-1] > 252)).mean()*100:.1f}%, flicker {mean.std():.2f}')
    say(f'noise {noise:.1f} of 255; tag_limits.py assumed 3 for a good and 8 for a poor picture')
    if moved > .02 or mean.std() > 2: say(f'NOT STILL: up to {moved*100:.0f}% of the picture moved, or the light changed. Point the camera at a plain wall or poster without people or lamps in view and run it again.')
    say(f'sharpness {lap:.0f} (only to compare the same scene, e.g. while turning the focus ring)'); cv2.imwrite(OUT + '/still.png', F[-1])

def board():
    mm, dpi = 25, 300; s = round(mm/25.4*dpi); w, h = round(297/25.4*dpi), round(210/25.4*dpi); im = np.full((h, w), 255, np.uint8); x0, y0 = (w - (CW + 1)*s)//2, (h - (CH + 1)*s)//2
    if min(x0, y0) < 20: sys.exit('This board does not fit on A4.')
    for j in range(CH + 1):
        for i in range(CW + 1):
            if (i + j) % 2 == 0: im[y0 + j*s:y0 + (j + 1)*s, x0 + i*s:x0 + (i + 1)*s] = 0
    from PIL import Image; Image.fromarray(im).save(OUT + '/chessboard_A4.pdf', resolution=dpi)
    print(f'{CW}x{CH} inner corners, squares of {mm} mm. Print at 100% (not "fit to page"), then MEASURE 5 squares with a ruler and divide by 5: that is --square, in metres.')

def corners(g, fast=False):
    # [BUG] The older findChessboardCorners froze for up to 9 s when the board was partly outside the picture; this one needs under 0.1 s.
    ok, c = cv2.findChessboardCornersSB(g, (CW, CH), flags=cv2.CALIB_CB_NORMALIZE_IMAGE | (0 if fast else cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY))
    return c.reshape(-1, 2) if ok else None
def place(c, w, h):
    """where the board is in the picture, how big, how tilted: to take only pictures that add something"""
    q = c.reshape(CH, CW, 2); l, r = np.linalg.norm(q[-1, 0] - q[0, 0]), np.linalg.norm(q[-1, -1] - q[0, -1]); t, b = np.linalg.norm(q[0, -1] - q[0, 0]), np.linalg.norm(q[-1, -1] - q[-1, 0])
    return np.array([c[:, 0].mean()/w, c[:, 1].mean()/h, math.sqrt(max(cv2.contourArea(cv2.convexHull(c)), 1)/(w*h)), 1.5*math.log(l/r), 1.5*math.log(t/b)])
def blur_of(g, c):
    """how many pixels wide the edge between a black and a white square is (sharp: 2 to 3)"""
    q = c.reshape(CH, CW, 2); out = []; f = cv2.GaussianBlur(g, (0, 0), 0.5).astype(np.float32)
    for j in range(CH - 1):
        for i in range(1, CW - 1):
            m = (q[j, i] + q[j + 1, i])/2; u = (q[j, i + 1] - q[j, i - 1])/4; n = np.linalg.norm(u)*2; k = np.linspace(-.8, .8, 33)      # line across the edge, half a square to each side
            v = cv2.remap(f, np.float32([m[0] + k*u[0]]), np.float32([m[1] + k*u[1]]), cv2.INTER_LINEAR)[0]; hi, lo = v.max(), v.min()
            if hi - lo > 20: out.append((hi - lo)/max(np.abs(np.gradient(v)).max(), 1e-3)*(n*.8/32))
    return float(np.median(out)) if out else 99.
def collect():
    c = camera(); keep, got, last, note = [], [], None, ''; os.makedirs(OUT + '/calib', exist_ok=True); [os.remove(f) for f in glob.glob(OUT + '/calib/view_*.png')]
    print('Hold the board still in many places: every corner of the picture, near and far, tilted left, right, up, down (about 30 deg). A green frame = taken. q = finish.')
    while len(keep) < a.views:
        ok, f = c.read()
        if not ok: break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY); h, w = g.shape; q = corners(g, True); new = False
        if q is not None:
            p = place(q, w, h); calm = last is not None and np.abs(q - last).max() < 1.0; far = all(np.abs(p - k).max() > 0.12 for k in keep); b = blur_of(g, q)
            note = 'hold still' if not calm else 'blurred: more light or farther away' if b > 6 else 'move it somewhere else or tilt it' if not far else ''
            if not note: new = True; keep.append(p); got.append(q); cv2.imwrite(f'{OUT}/calib/view_{len(keep):02d}.png', g)
            cv2.drawChessboardCorners(f, (CW, CH), q.reshape(-1, 1, 2).astype(np.float32), True)
        else: note = 'whole board must be in the picture'
        last = q
        for k in got: cv2.polylines(f, [cv2.convexHull(k.astype(np.int32))], True, (90, 90, 90), 1)       # where pictures were taken already
        if new: cv2.rectangle(f, (2, 2), (w - 3, h - 3), (0, 220, 0), 8)
        cv2.putText(f, f'{len(keep)}/{a.views}  {note}', (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .7, (0, 0, 0), 4); cv2.putText(f, f'{len(keep)}/{a.views}  {note}', (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 1)
        cv2.imshow('webcam calibration (q = finish)', f)
        if cv2.waitKey(250 if new else 1) & 255 == ord('q'): break
    c.release(); cv2.destroyAllWindows(); return OUT + '/calib'
FIX = cv2.CALIB_FIX_K3                     # same lens model as ROS camera_calibration (plumb_bob, k3 = 0)
def fit(Q, size): O = np.zeros((CW*CH, 3), np.float32); O[:, :2] = np.mgrid[0:CW, 0:CH].T.reshape(-1, 2)*a.square; e, K, d, *_ = cv2.calibrateCamera([O]*len(Q), [q.reshape(-1, 1, 2) for q in Q], size, None, None, flags=FIX); return e, K, d, O
def miss(q, O, K, d):
    _, r, t = cv2.solvePnP(O, q.reshape(-1, 1, 2), K, d); return math.sqrt(((cv2.projectPoints(O, r, t, K, d)[0].reshape(-1, 2) - q)**2).sum(1).mean())
def calib():
    folder = a.images or collect(); files = sorted(sum((glob.glob(f'{folder}/*.{e}') for e in ('png', 'jpg')), [])); Q, N, B, size = [], [], [], None
    for f in files:
        g = cv2.imread(f, 0); q = corners(g)
        if size and g.shape[::-1] != size: sys.exit('Pictures of different sizes in one folder.')
        size = g.shape[::-1]
        if q is not None: Q.append(q.astype(np.float32)); N.append(os.path.basename(f)); B.append(blur_of(g, q))
    say(f'== calib {len(files)} pictures {size[0]}x{size[1]}, board found in {len(Q)}, square {a.square*1000:.1f} mm' if files else 'No pictures.')
    if len(Q) < 10: sys.exit('Too few: at least 10, better 30.')
    sharp = [i for i in range(len(Q)) if B[i] <= max(6, 1.0*np.median(B))]
    if len(sharp) >= 10 and len(sharp) < len(Q): say(f'left out as blurred: {len(Q) - len(sharp)}'); Q, N = [Q[i] for i in sharp], [N[i] for i in sharp]
    e, K, d, O = fit(Q, size); m = np.array([miss(q, O, K, d) for q in Q]); ok = m <= max(2.5*np.median(m), .3)
    if not ok.all() and ok.sum() >= 10: say(f'left out, fit badly (bent paper?): {", ".join(n for n, o in zip(N, ok) if not o)}'); Q = [q for q, o in zip(Q, ok) if o]; e, K, d, O = fit(Q, size)
    w, h = size; fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]; rng = np.random.default_rng(0); idx = rng.permutation(len(Q)); part, held = [], []
    for k in range(5):                     # five times: calibrate without a fifth of the pictures, then test on that fifth
        out = set(idx[k::5]); _, Kk, dk, _ = fit([q for i, q in enumerate(Q) if i not in out], size); part.append((Kk[0, 0], Kk[1, 1], Kk[0, 2], Kk[1, 2])); held += [miss(Q[i], O, Kk, dk) for i in out]
    s = np.std(part, 0)*2                  # leaving a fifth out five times: jackknife, spread x sqrt(k - 1) = 2
    cells = {(int(min(x*3//w, 2)), int(min(y*3//h, 2))) for q in Q for x, y in q}
    say(f'used {len(Q)} pictures; error {e:.2f} px, on pictures it had not seen {math.sqrt(np.mean(np.square(held))):.2f} px (good: below 0.5)')
    say(f'focal length fx {fx:.1f} +- {s[0]:.1f}, fy {fy:.1f} +- {s[1]:.1f} px; lens centre cx {cx:.1f} +- {s[2]:.1f}, cy {cy:.1f} +- {s[3]:.1f} px (picture centre {w/2:.0f}, {h/2:.0f})')
    say(f'sees {2*math.degrees(math.atan(w/2/fx)):.0f} deg wide, {2*math.degrees(math.atan(h/2/fy)):.0f} deg high; distortion k1 {d[0, 0]:.3f}, k2 {d[0, 1]:.3f}, p1 {d[0, 2]:.4f}, p2 {d[0, 3]:.4f}')
    bad = [x for x, c in ((f'fx and fy differ by {abs(fx/fy - 1)*100:.1f}% (webcam pixels are square: below 1%)', abs(fx/fy - 1) > .01), (f'lens centre {math.hypot(cx - w/2, cy - h/2):.0f} px from the picture centre (normal: below {w*.08:.0f})', math.hypot(cx - w/2, cy - h/2) > w*.08),
           ('error on unseen pictures above 0.5 px', np.sqrt(np.mean(np.square(held))) > .5), (f'focal length uncertain by {s[0]/fx*100:.1f}% (tag distances get the same error)', s[0]/fx > .01), (f'board seen in only {len(cells)} of 9 parts of the picture', len(cells) < 9)) if c]
    say('CHECK: ' + '; '.join(bad) + '. Do it again: board flat on something stiff, more light, more tilt, also at the edges.' if bad else 'GOOD: all five checks passed.')
    say('Farthest a 130 mm tag is read straight on, poor picture (28 px, methods/tag_limits.md): %.1f m' % (fx*.13/28))
    R, _ = cv2.getOptimalNewCameraMatrix(K, d, size, 0); row = lambda v: '[' + ', '.join(f'{x:.6f}' for x in np.ravel(v)) + ']'
    open(OUT + '/webcam_calibration.yaml', 'w').write(f'image_width: {w}\nimage_height: {h}\ncamera_name: webcam\ncamera_matrix:\n  rows: 3\n  cols: 3\n  data: {row(K)}\ndistortion_model: plumb_bob\ndistortion_coefficients:\n  rows: 1\n  cols: 5\n  data: {row(d[0, :5])}\n'
        f'rectification_matrix:\n  rows: 3\n  cols: 3\n  data: {row(np.eye(3))}\nprojection_matrix:\n  rows: 3\n  cols: 4\n  data: {row(np.c_[R, np.zeros(3)])}\n')

def tag():
    import yaml
    f = a.cal or OUT + '/webcam_calibration.yaml'
    if not os.path.exists(f): sys.exit(f'No calibration {f}: run calib first, or give --cal FILE.')
    y = yaml.safe_load(open(f)); K = np.array(y['camera_matrix']['data']).reshape(3, 3); d = np.array(y['distortion_coefficients']['data'])
    c = camera(); F, T = grab(c, a.seconds); c.release(); ar = cv2.aruco; D = ar.getPredefinedDictionary(ar.DICT_APRILTAG_36h11)
    if F[0].shape != (y['image_height'], y['image_width']): sys.exit(f'Calibration is for {y["image_width"]}x{y["image_height"]}, the camera gives {F[0].shape[1]}x{F[0].shape[0]}.')
    p = ar.DetectorParameters() if hasattr(ar, 'ArucoDetector') else ar.DetectorParameters_create(); p.cornerRefinementMethod = ar.CORNER_REFINE_APRILTAG      # OpenCV's normal way read only 9 of 40 good test pictures, this one 40
    find = ar.ArucoDetector(D, p).detectMarkers if hasattr(ar, 'ArucoDetector') else lambda g: ar.detectMarkers(g, D, parameters=p)
    b = a.size/2; O = np.float32([(-b, b, 0), (b, b, 0), (b, -b, 0), (-b, -b, 0)]); R, px, ang, ids = [], [], [], []
    for g in F:
        q, i, _ = find(g)
        if i is None: continue
        k = max(range(len(q)), key=lambda n: cv2.contourArea(q[n][0])); s, r, t = cv2.solvePnP(O, q[k][0], K, d, flags=cv2.SOLVEPNP_IPPE_SQUARE)      # the biggest tag in the picture
        if s: R.append(np.linalg.norm(t)); px.append(math.sqrt(cv2.contourArea(q[k][0]))); ids.append(int(i.ravel()[k])); n = cv2.Rodrigues(r)[0][:, 2]; ang.append(math.degrees(math.acos(min(1, abs(n @ t.ravel())/np.linalg.norm(t)))))
    cv2.imwrite(OUT + '/tag.png', F[-1]); say(f'== tag, black square {a.size*1000:.0f} mm, {len(F)} pictures')
    if not R: say('NOT READ in any picture. Look at tag.png: too dark, blurred, too far, or no white edge around the black square?'); return
    v, n = np.unique(ids, return_counts=True); say(f'read in {len(R)/len(F)*100:.0f}% of the pictures, number {v[n.argmax()]}' + (f' (also others: {sorted(set(ids))})' if len(v) > 1 else '') + f', {np.median(px):.0f} px wide, seen {np.median(ang):.0f} deg from the side')
    say(f'distance {np.median(R):.3f} m, scatter {np.std(R)*1000:.1f} mm' + (f'; tape {a.true:.3f} m, error {(np.median(R) - a.true)*1000:+.0f} mm ({(np.median(R)/a.true - 1)*100:+.1f}%)' if a.true else ' (add --true to compare with the tape)'))
{'modes': modes, 'still': still, 'board': board, 'calib': calib, 'tag': tag}[a.step](); finish()
