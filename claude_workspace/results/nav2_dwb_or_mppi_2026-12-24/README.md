# Lecturer's path follower (DWB) or ours (MPPI), 24 Dec 2026
Same hospital ward (normal 1), whole delivery, simulation only, **one run each**, so differences of 10 to 20 s can be luck.

| | People | Result | Whole delivery | Corridors | Nose off the way |
|---|---|---|---|---|---|
| DWB exactly as given | no | did not leave the dock, stopped by hand | - | - | - |
| DWB + our 8 corrections | no | pass | 307 s | 0.27 m/s | 114 deg (drives sideways and backwards) |
| DWB + 8 + 5 tuned numbers | no | pass | 204 s | 0.42 m/s | 2 deg |
| MPPI, same day | no | pass | 194 s | 0.46 m/s | 10 deg |
| DWB + 8 + 5 tuned numbers | yes | pass | 256 s | 0.37 m/s | 5 deg |
| MPPI | yes | pass | 226 s | 0.42 m/s | 11 deg |

The first two rows were made with the old, slow lift; rows 3 to 6 with the measured one. The MPPI row without people also has the later fix for the last metre before the dock.

**The 5 tuned numbers:** `min_vel_x` -0.5 -> -0.1 (the lidar is blind behind), `PathAlign` scale 0 -> 2 with `forward_point_distance` 0.5 -> 0.2 (nose along the route),
`PreferForward` scale 0 -> 0.5, `Twirling` scale 1 -> 0 (it stopped the robot from turning into the corridor). File: `dwb_lecturer_tuned.yaml`. Numbers of the runs: `runs.txt`.
In `runs.txt`: a_lect8, d_b, g_0, e1, m1 = rows 2 to 6; g_a = MPPI allowed to slide more.
