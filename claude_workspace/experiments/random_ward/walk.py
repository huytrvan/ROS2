#!/usr/bin/env python3
"""How a person walks: two rules from Moussaid, Helbing, Theraulaz (2011), "How simple rules determine pedestrian behavior and crowd disasters", who compared
them with real people in a corridor. A person decides again 10 times a second, only from what is in sight:
1. Direction: of all directions within 75 deg, take the one that brings me nearest to my goal before I would hit something (others keep walking as they do now).
2. Speed: my usual speed, but slower when I would hit something within 1 s (paper: 0.5 s, but then they still bumped). Changes take about 0.5 s.
Our own additions: more space to a robot than to a wall when there is room for it, keep right (or left) when both sides are equally good, and some look at their phone."""
import math
import numpy as np

SIGHT = 10.0            # m (paper)
ANGLE = 75              # deg to each side (paper)
TAU = 0.5               # s (paper)
BODY = 0.25             # m, radius of a person
ROBOT = 0.27            # m, radius of the robot
COMFORT, TIGHT = 0.35, 0.08     # m of air to the robot: when there is room for it, and when there is not
PHONE = 1.5             # m, somebody who looks at their phone sees the robot only this late


def free_way(x, y, a, v, boxes, gap, discs):      # m to the first collision in each direction a (array). discs: (x, y, speed x, speed y, distance to keep)
    c, s = np.cos(a), np.sin(a)
    f = np.full(len(a), SIGHT)
    if len(boxes):
        lo, hi = boxes[:, [0, 2]] - gap - (x, y), boxes[:, [1, 3]] + gap - (x, y)
        inside = (lo < 0).all(1) & (hi > 0).all(1)
        with np.errstate(divide='ignore', invalid='ignore'):
            t = np.stack([lo[:, :1] / c, hi[:, :1] / c, lo[:, 1:] / s, hi[:, 1:] / s])
        near, far = np.maximum(np.minimum(t[0], t[1]), np.minimum(t[2], t[3])), np.minimum(np.maximum(t[0], t[1]), np.maximum(t[2], t[3]))
        hit = (far > np.maximum(near, 0)) & ~inside[:, None]
        f = np.minimum(f, np.where(hit, np.maximum(near, 0), SIGHT).min(0))
        for b in boxes[inside]:                   # already too close to this one: only away from it
            nx, ny = x - min(max(x, b[0]), b[1]), y - min(max(y, b[2]), b[3])
            f = np.where(nx * c + ny * s < 0, 0.0, f)
    for ox, oy, ux, uy, keep in discs:
        dx, dy, wx, wy = ox - x, oy - y, v * c - ux, v * s - uy
        near = dx * dx + dy * dy - keep * keep
        along, ww = dx * wx + dy * wy, np.maximum(wx * wx + wy * wy, 1e-9)
        root = along * along - ww * near
        t = np.where((root > 0) & (along > 0), (along - np.sqrt(np.maximum(root, 0))) / ww, np.inf)
        f = np.minimum(f, np.where(dx * c + dy * s > 0, 0.0, f) if near < 0 else v * t)      # already too close: only away from them
    return f


def step(x, y, now, goal, usual, boxes, gap, people, robot, keep=-1, dt=0.1, last=None):
    """New velocity (vx, vy). now: velocity at this moment; goal: (x, y); usual: my walking speed; people: (x, y, vx, vy) of the others;
    robot: (x, y, vx, vy) or None when I do not see it; keep: -1 = keep right, 1 = left; last: my last direction."""
    d = min(SIGHT, math.hypot(goal[0] - x, goal[1] - y))
    off = np.radians(np.arange(-ANGLE, ANGLE + 1, 5))
    a = math.atan2(goal[1] - y, goal[0] - x) + off
    others = [(*p, 2 * BODY + 0.1) for p in people]
    for air in (COMFORT, TIGHT):
        f = np.minimum(free_way(x, y, a, usual, boxes, gap, others + ([(*robot, BODY + ROBOT + air)] if robot else [])), d)      # rule 1
        price = np.sqrt(d * d + f * f - 2 * d * f * np.cos(off)) - 0.03 * keep * np.sign(off)
        if last is not None:
            price += 0.1 * np.abs(np.angle(np.exp(1j * (a - last))))      # do not hesitate between two equally good sides
        k = int(np.argmin(price))
        if f[k] > min(2.0, 0.8 * d) or not robot:     # a way with comfortable space
            break
    v = min(usual, f[k] / (2 * TAU))              # rule 2
    r = min(1.0, dt / (TAU if v >= math.hypot(*now) else TAU / 2))      # a walking person can stop within one step
    return now[0] + r * (v * math.cos(a[k]) - now[0]), now[1] + r * (v * math.sin(a[k]) - now[1]), a[k]
