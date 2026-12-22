#!/usr/bin/env python3
"""python3 jerk_plot.py DIR: numbers and picture from jerk_check.py. Speeds are in the robot's own frame, time is simulated time."""
import csv, sys
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D = sys.argv[1]
rd = lambda f: np.unique(np.array([[float(v) for v in r] for r in list(csv.reader(open(f'{D}/{f}.csv')))[1:]]), axis=0)
C, O, G, L = rd('cmd'), rd('odom'), rd('true'), rd('plan'); parts = list(csv.DictReader(open(f'{D}/part.csv')))
G = G[np.r_[True, np.diff(G[:, 0]) > 1e-4]]; O = O[np.r_[True, np.diff(O[:, 0]) > 1e-4]]
H = 0.02; t = np.arange(G[0, 0], G[-1, 0], H); a = np.interp(t, G[:, 0], np.unwrap(G[:, 3])); x, y = (np.interp(t, G[:, 0], G[:, i]) for i in (1, 2))
K = np.ones(5)/5; sm = lambda v: np.convolve(v, K, 'same')                      # 0.1 s average: anything faster is numerical noise
gx, gy, w = sm(np.gradient(x, H)), sm(np.gradient(y, H)), sm(np.gradient(a, H)) # true speed, room frame
vx, vy = gx*np.cos(a) + gy*np.sin(a), -gx*np.sin(a) + gy*np.cos(a)
acc = np.hypot(sm(np.gradient(gx, H)), sm(np.gradient(gy, H))); alp = np.abs(sm(np.gradient(w, H)))
v = np.hypot(vx, vy); age = t - L[np.clip(np.searchsorted(L[:, 0], t) - 1, 0, None), 0]  # seconds since the last new path
def dips(s):                                                                    # slowed by over 0.1 m/s and sped up again
    k, hi, lo, down = 0, s[0], s[0], False
    for q in s:
        if not down: hi = max(hi, q); down, lo = hi - q > 0.1, q
        else:
            lo = min(lo, q)
            if q - lo > 0.1: k += 1; down = False; hi = q
    return k
def twitches(s, lim=0.02):                                                       # speed goes up, then down (or the reverse), each by over lim m/s
    k, d, ext = 0, 0, s[0]
    for q in s:
        if d == 0: d = np.sign(q - ext) if abs(q - ext) > lim else 0; ext = q if d else ext
        elif (q - ext)*d > 0: ext = q
        elif abs(q - ext) > lim: k += 1; d = -d; ext = q
    return k
def flips(s, lim):                                                              # turn direction changes, both sides above lim
    g = np.sign(s[np.abs(s) > lim]); return int(np.sum(g[1:] != g[:-1]))
print(f"{'part':28s} {'time':>5s} {'top':>5s} {'acc 95%':>8s} {'acc max':>8s} {'turn-acc 95%':>12s} {'twitch/s':>8s} {'slow-downs':>10s} {'stops':>6s} {'turn flips':>10s}")
for p in parts:
    m = (t > float(p['t0'])) & (t < float(p['t1'])); mv = np.where(m & (v > 0.03))[0]
    if len(mv) < 20: print(p['kind'], p['goal'], 'did not move'); continue
    s = slice(mv[0], mv[-1]); stop = np.diff(np.r_[0, (v[s] < 0.02) & (np.abs(w[s]) < 0.05), 0].astype(int)); st = int(np.sum(np.where(stop == -1)[0] - np.where(stop == 1)[0] > 10))
    p['s'] = s; print(f"{p['kind']+' to '+p['goal']+' '+p['result']:28s} {(s.stop-s.start)*H:4.0f}s {v[s].max():5.2f} {np.percentile(acc[s],95):8.2f} {acc[s].max():8.2f} {np.percentile(alp[s],95):12.2f} {(twitches(vx[s])+twitches(vy[s]))/((s.stop-s.start)*H):8.2f} {dips(v[s]):10d} {st:6d} {flips(w[s],.1):10d}")
nav = np.zeros(len(t), bool)
for p in parts:
    if p['kind'] == 'nav2' and 's' in p: nav[p['s']] = True
e = age[nav]; print('\nNav2 drives, by time since the last new path (a jerk caused by replanning would stand out in the first rows):')
for lo in np.arange(0, 1.0, 0.2):
    q = nav & (age >= lo) & (age < lo + 0.2)
    if q.sum() > 20: print(f'  {lo:.1f} to {lo+.2:.1f} s: mean acceleration {acc[q].mean():.3f} m/s^2, mean turning acceleration {alp[q].mean():.3f} rad/s^2')
cm = np.zeros(len(C), bool)
for p in parts:
    if p['kind'] == 'nav2' and 's' in p: cm |= (C[:, 0] > t[p['s'].start]) & (C[:, 0] < t[p['s'].stop])
j = np.where(cm[1:] & cm[:-1])[0]; dl = np.hypot(C[j+1, 1]-C[j, 1], C[j+1, 2]-C[j, 2]); dw = np.abs(C[j+1, 3]-C[j, 3])
ca = C[j+1, 0] - L[np.clip(np.searchsorted(L[:, 0], C[j+1, 0]) - 1, 0, None), 0]
print(f'\nNav2 commands: {len(j)}, median gap {np.median(np.diff(C[:, 0])[j])*1000:.0f} ms. Step between two commands: speed 95% {np.percentile(dl,95):.3f}, max {dl.max():.2f} m/s; turn 95% {np.percentile(dw,95):.3f}, max {dw.max():.2f} rad/s')
print(f'  steps over 0.1 m/s: {int((dl>.1).sum())}, of which {int(((dl>.1)&(ca<.2)).sum())} within 0.2 s of a new path ({100*np.mean(ca<.2):.0f}% of all commands are)')
pl = [np.diff(L[(L[:, 0] > float(p['t0'])) & (L[:, 0] < float(p['t1']))][:, [0, 3]], axis=0) for p in parts if p['kind'] == 'nav2']; pl = np.vstack(pl)
dd = np.degrees(np.abs(np.arctan2(np.sin(pl[:, 1]), np.cos(pl[:, 1])))); print(f'New paths: every {np.median(pl[:, 0]):.2f} s; the first 0.5 m changes direction by {np.median(dd):.0f} deg (median), {np.percentile(dd,90):.0f} deg (90%)')
P = [p for p in parts if 's' in p]; P = [p for p in P if p['kind'] == 'hand'][-1:] + [p for p in P if p['kind'] == 'nav2'][:2]
fig, ax = plt.subplots(3, len(P), figsize=(6*len(P), 8), sharey='row', squeeze=False)
for i, p in enumerate(P):
    s = p['s']; t0 = t[s.start]; r = (C[:, 0] > t0) & (C[:, 0] < t[s.stop]); n2 = p['kind'] == 'nav2'
    if n2: ax[0, i].plot(C[r, 0]-t0, np.hypot(C[r, 1], C[r, 2]), '-', color='tab:orange', lw=.8, label='Nav2 asks'); ax[1, i].plot(C[r, 0]-t0, C[r, 3], '-', color='tab:orange', lw=.8)
    ax[0, i].plot(t[s]-t0, v[s], 'b', label='robot does'); ax[1, i].plot(t[s]-t0, w[s], 'b'); ax[2, i].plot(t[s]-t0, acc[s], 'k', lw=.8); ax[2, i].axhline(.5, color='r', ls='--', lw=.8)
    if n2: [q.axvline(z-t0, color='g', lw=.4, alpha=.6) for z in L[(L[:, 0] > t0) & (L[:, 0] < t[s.stop]), 0] for q in ax[:, i]]
    ax[0, i].set_title(('Nav2 to ' if n2 else 'By hand to ') + p['goal'] + (' (green: new path)' if n2 else '')); ax[2, i].set_xlabel('s'); [q.grid(alpha=.3) for q in ax[:, i]]
ax[0, 0].set_ylabel('speed, m/s'); ax[1, 0].set_ylabel('turning, rad/s'); ax[2, 0].set_ylabel('acceleration, m/s^2 (red: limit)'); ax[2, 0].set_ylim(0, 2); ax[0, -1].legend(); fig.tight_layout(); fig.savefig(f'{D}/jerk.png', dpi=100)
