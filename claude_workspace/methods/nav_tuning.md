# Path follower: MPPI or DWB, and what each setting does (23 Dec 2026)

## The choice: MPPI
Random wards `hard` 1 to 3 (no map, people walking, a corridor blocked), one run each, on the school PC:

| | DWB (lesson 5 settings) | MPPI |
|---|---|---|
| Goals reached | 6 of 6 | 6 of 6 |
| Average time to the room / back | 128 s / 78 s | 121 s / 69 s |
| Closest to a thing | 23, 6, 11 cm | 17, 9, 15 cm |
| Closest to a person | 8, 11, 13 cm | 13, 15, 10 cm |
| Twitches per second (`ed3_room`) | 4.5 | 2.1 |
| Own processor use, one core of this PC | 14% | 9% |
| Memory | 31 MB | 34 MB |

- Ward 4 (old version) stopped both: a gap of 60 to 66 cm, just the 0.6 m Nav2 plans with. The generator no longer makes such gaps; a real ward can.
- MPPI is not better everywhere: the distances are the same within luck, and a wrong acceleration setting broke it completely (below).
- Trade: MPPI is lighter and smoother and promised in ASM1 (DI10). DWB is easier to explain. Going back = the old block from git.

## One setting at a time (`experiments/lesson5_nav/tune.py`, `ed3_room`, 4 goals each, 21 min)
Everything else as in the first row. That row was driven twice; the difference between those two is luck, so smaller differences mean nothing.

| Setting | Goals | Time | Twitches/s | Jumps | Closest | Own load | What it shows |
|---|---|---|---|---|---|---|---|
| **chosen values**, two runs | 4/4, 4/4 | 24, 24 s | 2.1, 2.0 | 10, 15 | 37, 33 cm | 8% | |
| `batch_size` 500 | 3/4 | 29 s | 1.9 | 23 | **0 cm** | 4% | too few tries: the average is luck, it touched a wall |
| `batch_size` 2000 | 4/4 | 23 s | 1.4 | 1 | 27 cm | 16% | smoother, twice the work |
| `controller_frequency` 10 | 3/4 | 50 s | 2.6 | 78 | 39 cm | 6% | corrects too rarely, starts again and again |
| `vx_std` 0.1 | 4/4 | 35 s | 1.7 | 2 | 23 cm | 10% | too timid: tries only speeds near the last one, slow to change |
| `vx_std` 0.4 | 4/4 | 29 s | 2.8 | 70 | 17 cm | 10% | too wild: jumps |
| `CostCritic.cost_weight` 2 / 8 (3.81) | 4/4 | 25 / 26 s | 1.8 / 2.5 | 14 / 36 | 39 / 29 cm | 8% | stronger fear of obstacles = more twitching, not more distance |
| `PathAlignCritic.cost_weight` 5 / 28 (10 to 14) | 4/4 | 23 / 24 s | 2.1 | 16 / 15 | 21 / 30 cm | 8% | hardly matters here |
| `vy_max` 0.2 (0.5) | 4/4 | 26 s | 1.9 | 16 | 18 cm | 8% | hardly matters here |

Twitch, jump: see F29. Own load = busy minus standing still, part of one core of this PC; one Pi core needs about 5 times as much.

- **Work grows in step with `batch_size`:** 4, 8, 16%. So 1000 is the smallest safe value, 2000 is the first upgrade if the real Pi has room (+10% of the Pi).
- **Only three settings matter:** `batch_size`, `controller_frequency`, `vx_std`. All others keep Nav2's defaults, which is why the block in the yaml is 7 lines.
- **`ax_max` etc. stay at 3.0, not our 0.5 m/s^2.** With 0.5 it got stuck in a doorway in both wards tried. The wheel controller limits the real acceleration anyway.
- **Local `inflation_radius` stays 0.4.** With 0.7 (fade 4.0) DWB stood still in front of 1 m doors and MPPI got stuck.

## No driving backwards (`vx_min: 0.0`)
The tables above were made with reversing allowed. Later wards then showed MPPI touching a wall in 3 of 7 first runs (0 of 3 when repeated, closest 1 cm).
The lidar is blind behind the robot (300 deg), so both planners were driven again without reversing, one run per ward (normal 2, hard 2, 5, 6, 7, impossible 5):

| No reversing | MPPI | DWB |
|---|---|---|
| Wards passed | 6 of 6 | 1 of 6 (stuck, out of time) |
| Closest to a thing | 10 to 27 cm | 17 to 47 cm |
| Closest to a person | 7 to 24 cm | 8 to 15 cm where it met one |

That reversing caused the touches is likely, not proven: in one of the runs that touched, the nearest moment was not while reversing.

**Final version, all runs:** 11 of 11 passed (normal 2, 4; hard 2, 3, 5, 6 twice, 7, 8; impossible 5, 7). Closest to a thing 10 cm, to a person 6 cm.
`ed3_room`: goals after a key press and past a box dropped 1.2 m ahead reached, 43 cm or more from obstacles; boxed in, it gave up after 28 s.
Simulation only, mostly one run per ward. **Passing people at 6 to 24 cm is not solved.**

## Collision Monitor (Nav2's separate speed guard): tried, left out
Setting: one circle of 0.25 m, `approach`, 1 s before a touch. Same six wards, MPPI without reversing, one run each.
- **It works as designed** with a made-up obstacle: asked for 0.5 m/s, it allows 0.45 at 0.7 m, 0.25 at 0.5 m, 0.10 at 0.35 m, and full speed past a wall at the side.
- **It did not keep people further away:** closest 8, 18, 14, 6 cm with it, 8, 12, 7, 24 cm without (hard 2, 5, 7, impossible 5).
- 5 of 6 wards passed. In hard 6 the goal was given up after 4 s; cause not found, so not blamed on the monitor.
- Costs about 8% of a core of this PC, 20 MB.
- It only looks at the robot's own speed, not at where a person is walking. The simulated people also never stop or step aside.

## Do it again
`python3 tune.py OUT_DIR mppi base batch_size=500,1000,2000` (about 3 min per value, two at once). It needs Gazebo and Nav2, not a robot.
