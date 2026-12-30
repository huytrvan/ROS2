# The final programs on the real Raspberry Pi 5, without the robot (30 Dec 2026)
**Real:** Pi 5 (4 GB, Ubuntu 24.04, kernel 6.8.0-1068-raspi), ROS 2 Jazzy, Nav2 1.3.14, slam_toolbox 2.8.5, `rpi.launch.py full:=true`, `decide.py`, `deliver.py`, `day.py`, all recordings. **Pretended:** motors, wheel ESP32 (Harry's firmware compiled for the Pi), lidar, room, people, tray. The pretend part itself costs about 11% of one core.
Final code of part A in its own folder, `~/ROS2` on the Pi was not touched.

## The Pi and the spare ESP32
| Question | Answer |
|---|---|
| Installed before | No Nav2, SLAM, lidar driver, tag detector, webcam driver. After `setup_pi.sh full`: all, 222 packages, 82 MB. It waited 8 min for a `y` (F89) |
| Build of the workspace | 28 s, 8 packages |
| Real ESP32 | first byte 0.11 s after opening the port, 81 lines in 8 s, all zeros (no wheels, no gyro). Opening the port did not restart it |
| Power on today's supply | `max_current` 5000 mA, USB limit already lifted, no low voltage alarm |
| Temperature under full load | 57 to 62 C |
| Free memory under full load | 2.7 of 4 GB |

## Whole room test: is the Pi 5 fast enough?
Age of `map -> odom` (samples of 15 s, negative = ahead, above 0 = Nav2 has to wait). Load = number of waiting programs, 4 cores.

| Run | Changed | Worst age, samples above 0 | Nav2 gave up | Result |
|---|---|---|---|---|
| p1 | nothing. Ubuntu was updating itself | 1.2 s, 6 of 9 | 10 | map LOOK (jumps of 26 and 18 cm), delivery with false "Blocked", stopped by Claude |
| p2 | recording with lower priority | 2.0 s, 26 of 44 | 6 | map PASS, delivery with false "Blocked", stopped by Claude |
| p3 | position dated 1.0 s ahead, map picture every 3 s | 1.5 s, 16 of 35 | 6 | map PASS, delivery PASS in 120 s |
| p4 | p3 with a smaller search for closed loops (3 m) | 2.0 s, 12 of 23 | 8 | map PASS, delivery with "Blocked", stopped by Claude |
| p5 | only `transform_tolerance: 1.0` in Nav2 | 1.0 s until the end of `people`, later 2.2 s | 0, then 2 in `box` | map PASS, delivery PASS in 112 s, `box` stopped by Claude to change the next setting |
| p6 | p5 and a new position every 15 cm instead of 5 cm | 1.5 s, 14 of 33 | 0 | map PASS (2 cm), person PASS in 100 s, box PASS in 114 s |
| p7 | the same again | 1.8 s, 13 of 19 | 0 | map PASS (4 cm), person PASS in 108 s, box PASS in 169 s with one false "Blocked" (`deliver.py`, corrected) |
| p8 | `deliver.py` waits for a fresh place, `decide.py` checks with every lidar picture | 1.3 s, 9 of 22 | 0 | map, person (103 s), box (128 s), blocked way: all PASS, no false "Blocked" |
| p9 | nose along the corridor, into the dock backwards (F93) | 1.5 s, 8 of 21 | 0 | map, person (103 and 104 s), box (103 s): all PASS, 1 to 2 cm at the dock |
| p10 | fixes after Gemini 33: remembers what is behind the mast, checks the dock (F94) | 1.2 s, 6 of 15 | 0 | map, person (98 s), box (100 s): all PASS, 0 to 1 cm at the dock |
| p11 | somebody steps into the dock for 40 s, then one more delivery | 1.6 s, 10 of 18 | 0 | box PASS (163 s), then person FAIL: never started, a wall in the map where the robot stood (F95) |
| p12 | the same with `footprint_clearing_enabled` | 0.8 s, 8 of 17 | 0 | map, box (153 s), person (101 s): all PASS |
| p13 | fixes after Gemini 34 (F96), somebody steps into the dock in both deliveries | 1.6 s, 10 of 19 | 0 | map, person (145 s), box (145 s): all PASS. Waits with the nose to the dock, 37 cm from the person (before: 7 cm) |
| p14 | p13 without a person in the dock, `transform_publish_period` 0.05 instead of 0.02 in `slam.yaml` (measurement only, set back) | 0.7 s | 0 | map, person (110 s), box (118 s): all PASS |
| p15 | `deliver.py` after Gemini 35 (F97), somebody steps into the dock in both deliveries | 1.1 s | 0 | map (2 cm), box (144 s), person (151 s): all PASS, 27 and 16 cm from the nearest thing |
| p16 | tray rises from 1.5 m before the ward (F98) | 1.663 s | 0 | map, person (95 s), box (121 s): PASS, but 0.48 m/s with the tray rising: changed |
| p17 | tray rises from 1.0 m, somebody steps in front of it meanwhile | 1.4 s | 1 | map, box (113 s), person (103 s): all PASS, at most 0.21 m/s with the tray up |
| p18 | **the version for tonight:** tray only when parked (`RAISE_AT = 0.0`) | 0.6 s | 0 | map (3 cm), person (102 s): PASS, tray never up while driving |

- Way to the ward 24 to 30 s (at most 180 allowed). Load 55 to 80% of all four cores on average, short peaks of 100%.
- **Answer:** yes, with these corrections. The place on the map is sometimes up to 1.8 s late, everything that uses it now waits for it.
- **Limits of this test:** simulated lidar and people, a room without disorder. The real lidar has more points per picture to compare, so the load tonight can be higher (`Pi load` stands in every line of `results.csv`).
- `raw/replay of p5, four map settings.txt`: the recorded drive played to slam_toolbox alone, four settings beside each other. Only processor use and "over 0" can be compared: the worst values come from the pause between the two recordings.
- `raw/silent Nav2, ...`: somebody steps in while Nav2 is silent, before and after the correction of `decide.py` (F85, fix 4).
- `raw/nose and docking, p7 to p10.txt`: how far the nose is off the driving direction, and how it turns on the last metre into the dock (F93).
- Programs of these measurements: `experiments/pi_check/`.

## Where the load comes from, and what could be saved
One drive of p12, `top` over 15 s, 100% = one of the four cores. File of p14: `raw/p14 load per program.txt` (the robot stood for most of that window, so do not compare the two line by line).

| Part | Programs | % of one core |
|---|---|---|
| Robot | `deliver.py` 49, `decide.py` 32, `controller_server` 25, `slam_toolbox` 25, `ros2_control` 22, `bt_navigator` 14, `ekf` 10, `accel_limit.py` 8, rest small | about 220 = 55% of the Pi |
| Recording for the report | `day.py` 43, `record.py` 24, `ros2 bag` 15 | about 82 = 21% |
| Only in this test | pretend robot, `lag.py` | about 28 = 7% |

**Tried on the Pi:** `transform_publish_period` 0.05 instead of 0.02. Average load of whole deliveries 70 and 71% (p14) against 71 to 73% (p9, p10, p13). **Saves 1 to 2 points, about as much as two equal runs differ.** Claude's estimate before the measurement (55 to about 40% with this and rewriting listeners) is not supported by this step. Not changed for tonight.
