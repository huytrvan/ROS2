# Bumps, people and a real ward: do we need computer vision? (23 Dec 2026)
Question from Huy: use very efficient computer vision for obstacles, moving people and bumps? Hardware is frozen: one USB webcam, no depth camera, no AI chip.
**Simulation and published numbers only.** Nothing here ran on the Pi or on the robot.

## Answer
| What | Use | Why |
|---|---|---|
| Obstacles, people walking | **Lidar and Nav2, as now** | sees 300 degrees with exact distance, in the dark too, at almost no cost. The camera sees 62 degrees and guesses the distance |
| Bumps in doors | **No camera. Cross them straight, not sideways** | a 12.7 mm strip is about 3 pixels high in our picture from 0.8 to 2 m away. The lidar (15 cm high) cannot see it at all |
| Person lying on the floor | **Lidar to drive round. Camera optional, only to tell the nurses** | see below |
| Door tag | Camera, as now | the only job that needs it |

## Bumps: what we measured (`experiments/bumps/`, one strip, Gazebo)
- **Our 0.75 m/s2 limit cannot be kept on a strip.** Change of speed over 0.1 s, along the floor, 12.7 mm: 0.9 to 1.3 m/s2 at 0.1 m/s with the lift down, 2.8 to 4.1 at 0.5 m/s.
  Runs differ a lot. `accel_limit.py` limits what we command, not what the floor does.
- **Forward it got over in 49 of 50 crossings** (10 and 12.7 mm, 0.1 to 0.5 m/s, lift down and up). **Sideways it got stuck in 6 of 20.** Stuck always at 0.2 m/s or slower, and in 6 of the 7
  cases with the lift at the top: the wheels turned, the robot stood still, and `/odom` counted metres it never drove.
- **Lift at the top is risky:** up to 11.5 degrees of tilt at 0.3 m/s, it falls at about 15. Lift down: at most 5.9 degrees, falls at about 21. ASM1 already drives with the tray low.
- **ASM1 puts crossing door thresholds and entering patient rooms out of scope.** So the only strip on the way is the pharmacy's own door. Put the dock outside it and there is none.
- Gazebo's wheels are smooth balls. Real rollers are smaller, so the real robot will do worse: ASM1 test U17 (10 and 12.7 mm strips) must decide.

## Strips make the robot lose its place without a saved map
Hard wards (SLAM while driving) with strips in the doors and corridors; same wards, `results/hospital_2026-12-23/`:
| `slam.yaml` | Passed | Wrong about its place by at most | SLAM's processor use here |
|---|---|---|---|
| as now: a correction every 0.5 m, 0.5 rad, 0.5 s | **2 of 6** | 23 to 97 cm | 6% of a core |
| every 0.15 m, 0.2 rad, 0.2 s | **5 of 6** | 20 to 47 cm | 8% (about 3% more of the whole Pi) |

Less sideways driving in Nav2 (`vy_max` 0.15) was tried too: 0 of 2, left out. Steps for Huy: `../instructions/slam_more_often_steps_for_huy.md`.
**With a saved map (AMCL then) the first, smaller large ward passed every time, strips included. In the hospital ward AMCL got lost, slam_toolbox on a saved map did not (F47, F48).** That is the better way for the final robot.

## Privacy: the camera
- ASM1: "parks outside the room facing the door", entering patient rooms is out of scope, a camera cover was cut. The hospital test now parks 65 cm in front of the door, in the corridor.
- **But facing an open door, the camera looks into the room.** Without new hardware: once the tag is read, tilt the camera down to the floor (the servo is there), and never save pictures.

## What vision would cost on the Pi 5
| Model | Published time | At 5 pictures per second (our calculation) |
|---|---|---|
| NanoDet-Plus-m, 320 x 320 | 12 ms on 4 Cortex-A76 cores (the Pi 5 has the same type) | about 6% of the Pi |
| YOLO26n, 640 x 640, NCNN | 67 ms on a Pi 5 | about 33% |

Our estimate while driving is 52 to 62%, the limit 80% (`pi_budget.md`). So only the small one could fit, and only after the Pi has been measured.
YOLO from Ultralytics is AGPL-3.0 (the whole project must be open). Read NanoDet's licence before using it.
