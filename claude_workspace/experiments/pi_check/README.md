# Is the Pi 5 fast enough? (30 Dec 2026)
Run on the Pi, in their own folder, with the pretend robot (`../day_test/par.sh`). Results: `results/pi_check_2026-12-30/`.
| File | What it does |
|---|---|
| `go.sh NAME WORDS` | one run of `day.py` with the pretend robot, `watch.sh` beside it |
| `watch.sh` | every 20 s: load of each program, temperature, memory |
| `lag.py` | how old `map -> odom` and `odom -> base_footprint` are. Negative = dated ahead, above 0 = late |
| `replay.py YAML SECONDS BAG...` | plays recorded lidar and wheel data to slam_toolbox alone, to compare settings |
| `nose.py DRIVE.CSV...` | how far the nose is off the driving direction, and how the robot turns on the last metre into the dock (F93) |
