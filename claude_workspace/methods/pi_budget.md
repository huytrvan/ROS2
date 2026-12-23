# Raspberry Pi 5 budget: at most 80% (ASM1 U24), 23 Dec 2026
**Nothing here was measured on a Pi.** Measured on the school PC (i9-13900), then multiplied. The real number comes from `experiments/pi_budget/pi_load.py`.

## How the estimate is made
1. Processor use of each program while driving minus while standing still, five hard-ward runs (`random_ward/`). Standing still is almost only the simulated clock (1000
   messages per second): `lift_ramp.py` needs 32% of a core with it, 1% without; `twist_stamper` 30% and 0%. The real robot has no simulated clock.
2. One Pi 5 core is about 1/4 (single-core benchmark, about 800 against 2900) to 1/6 (long number crunching) of a core here: **x 5**. The Pi has 4 cores.

| Program | One core here | One Pi core | Of the whole Pi |
|---|---|---|---|
| Path follower **MPPI**, 1000 paths, 20 per second | 9% | 45% | **11%** |
| (instead: DWB, 30 per second) | 14% | 70% | 18% |
| Planner + behaviour tree | 6% | 30% | 7% |
| SLAM | 2% | 10% | 2% |
| AprilTag, 640 x 480, `decimate: 2`, 10 pictures per second | 14% | 70% | **17%** |
| Webcam, EKF, lidar, wheel controller, ESP32 link, Linux: not measured, guess | | | 15 to 25% |
| **Sum while driving** | | | **about 52 to 62%** |

Cross-check: other people with a Pi 5, SLAM and Nav2 report 60 to 75% while driving. So 80% is reachable, with little room. Memory is no problem: the robot's programs
need about 0.7 GB, plus Linux.

## If the real Pi is above 80%, in this order
1. AprilTag at 5 pictures per second while driving (-8%), or only near a door.
2. MPPI at 10 commands per second or 500 paths, only as far as the tuning table allows (`methods/nav_tuning.md`).
3. RViz never on the Pi. Build with `-DCMAKE_BUILD_TYPE=Release`.
4. SLAM only finds its place once the map is saved (`mode: localization`, F48). Measure its load on the Pi, AMCL is lighter but got lost (F47).

## Tray height for each person: dropped (Huy, 23 Dec 2026)
At the hand-off the lift goes all the way up to the top limit switch (ASM1: tray at 1.0 m). Hardware is frozen this week: no height sensor, only the limit switches.
So no face detection runs on the Pi, and the 80% budget above does not need room for it.

Sources: Pi 5 benchmark https://www.raspberrypi.com/news/benchmarking-raspberry-pi-5/ ; Pi 5 with Nav2:
https://groups.google.com/g/hbrobotics/c/Rrh5IJ3zsAU , https://discourse.openrobotics.org/t/feel-like-turtlebot4-navigation-is-a-house-of-cards-for-my-robot/54323

**New, not measured on the Pi yet (23 Dec 2026):** `health.py` and `gyro_zero.py` each took 24% of one core on the school PC. Part of that is Gazebo's clock (about 650 messages a second), which the robot does not have. slam_toolbox on a saved map instead of AMCL. Measure all three with `pi_load.py`. If they are too heavy: gyro correction into the ESP32 firmware (better anyway), `health.py` in C++.
