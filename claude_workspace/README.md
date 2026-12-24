# claude_workspace: Claude's context, findings, methods and test scripts

Kept in git so a future Claude session (and the final report) can see where every change, number and fix came from.
The lecturer wants the exact steps to rebuild what we did; this folder holds the evidence.

| Folder | What is in it |
|---|---|
| `instructions/` | Steps for Huy to apply himself: `lesson2_steps_for_huy.md` (payload args, Xbox lift, payload_z), `lesson3_steps_for_huy.md` (comment clean-up, EKF tests, report items, RViz arrows, sim IMU drift, F keyboard stop fix), `lessons_2-11_checklist.md` (every lesson: purpose, done list, changes), `final_project_rmit_ros2_ws.md` (what to merge into the final workspace, then the Pi 5 optimization) |
| `findings/` | `bugs_and_fixes.md`: each problem with symptom, cause, fix and the evidence file |
| `menu.sh` | One command for the most used tools: lidar map, webcam, hospital ward (`bash claude_workspace/menu.sh`) |
| `experiments/` | Every throw-away script used to find a bug or a number (headless Gazebo): `odom_vs_gazebo/` (G9 wheel friction), `wrench_calibration/` and `tipping_debug/` (F8), `plots/` (CSV -> PNG), `tf_check/` (F14, lesson 3 headless), `lidar_check/` (real RPLIDAR: rate, points, range error, blocked sector; `analyse_scans.py` compares the scan modes), `imu_check/` (ESP32 sketch: genuine ICM-20948?, bias, noise), `cascade/clean_commented_code.py` (F18), `room_world/` (room YAML → Gazebo world + Nav2 map, headless lidar check, `map_with_lidar.sh` lidar-only SLAM, map → world), `lesson4_map/` (lesson 4 without windows: scan vs walls, drive a loop, save the map, compare with the room), `random_ward/` (random hospital wards for Nav2: normal, hard, impossible), `lesson5_nav/` (Nav2 tests, `tune.py`: one setting at a time), `lesson6_tag/`, `tag_limits/` (AprilTag size, distance, angle), `pi_budget/pi_load.py` (load of the real Pi against the 80% limit), `strafe_shake/` (F22: IMU during strafes and stops, `test_key_release.sh` drives a keyboard node through a pseudo-terminal) |
| `drafts/` | Tested versions of the lesson files the instructions describe (compare with `diff`) |
| `results/` | Outputs worth keeping (20 Dec 2026): tipping runs, lesson 2 measurements, WP1 path tests; 22 Dec: lesson 3 paths + spin with the EKF (CSV, PNG, test output) |
| `methods/` | `testing_methods.md` (how each test works), `parameter_sources.md` (every parameter and its source), `rebuild_from_scratch.md` (exact steps for the report), `sensor_checks_imu_lidar.md` (datasheet vs sim, how to measure, where the numbers go), `tag_limits.md`, `nav_tuning.md` (MPPI or DWB, what each setting does), `pi_budget.md`, `room_to_gazebo.md` (measure a real room with an iPhone or tape, make the world) |
| `log.md` | Dated work log, the cascade list, what is next |

Scripts in `experiments/` were run from the scratch folder of the session that wrote them. Paths in them may point to
that folder; each needs a built `lesson2_ws`, `source install/setup.bash`, and its own `ROS_DOMAIN_ID` / `GZ_PARTITION`
(see `../CLAUDE.md` section 6). Kill a test sim by its partition marker (`findings/bugs_and_fixes.md` F6).

The main test and install scripts are at the repo root: `test_ros2_packages.sh` (`--lesson N` = everything for one lesson; parts: offline, `--sim N`, `--path N`, `--tip`, `--env`)
and `setup_ros2_ubuntu.sh`. Their logs go to `../logs/` (git-ignored); copy a result here when it matters for the report.

Open work is in `log.md`, "Next".
