# Map matching (AMCL) compared on recorded drives (23 Dec 2026)
Why: the robot missed the 52 cm rack aisles. `live_error.py 60` (same ROS domain and Gazebo partition as the drive) showed: odometry under 1 cm wrong, AMCL up to 14 cm.
`record.py REC.pkl SECONDS` records lidar, odometry and Gazebo's true place during a drive; `replay.py REC.pkl MAP_DIR SETTINGS.yaml 2` plays it to AMCL at twice the speed. All settings can run at once, each in its own ROS_DOMAIN_ID.

| Setting | mean / worst, ward 1 (cm) | mean / worst, ward 28 (cm) |
|---|---|---|
| a_now (default model) | 9.7 / 18.0 | 11.1 / 24.3 |
| b_amcl2 (sigma 0.05, 150 beams, small alphas) | 7.5 / 17.7 | 7.1 / 14.6 |
| c b + z_hit 0.95 | 7.7 / 14.9 | 8.8 / 29.0 |
| d b + more particles | 8.2 / 17.6 | 8.7 / 23.3 |
| e z_hit 0.95, sigma 0.1 | 14.8 / 25.6 | 15.2 / 29.3 |
| **f likelihood_field_prob, sigma 0.1** | **4.2 / 8.9** | **4.5 / 8.0** |
| g only small alphas | 6.2 / 13.1 | 5.8 / 13.7 |
| h b on a 2.5 cm map | 6.3 / 17.8 | 7.9 / 29.5 |

**f was the wrong choice:** best on these two short drives, lost on the first full one (F47).

## Second round: whole hospital drives, also with a worse robot
`WORSE=1` spoils the recorded wheels and gyro (3% too long, 5% sideways slip, 4% wrong turns, 0.002 rad/s drift). `SLAM_MAP=prefix` uses slam_toolbox on a saved map instead of AMCL. `SHOW=300` prints every 300th place.
`map_drive.py MAP_DIR OUT SETTINGS.yaml` makes that map without Gazebo, loads it once and measures how far its walls are off (`STEP=.12`: turn slowly, like you should on the real robot).

| Settings | robot | mean (cm) | worst (cm) |
|---|---|---|---|
| AMCL, best of 15 | worse | 6 to 32 | 82 and more |
| **u_slam_angle_blur.yaml, good map** | normal / worse | 4.2 / 3.5 to 4.1 | 26 / 24 |
| **the same, map made by the worse robot** | normal / worse | 6.2 / 5.8 to 9.0 | 10 / 23 |
| s_slam.yaml (lesson 5 values), picture against map | normal | 68 | 116 (picture turned by 2 deg, F49) |

Four recordings from two ward layouts (normal and hard, seed 1). Only `rec_h1_face` was used to choose the settings. Simulation only.
