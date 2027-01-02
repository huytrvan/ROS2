# Work log (newest at the bottom)

Dated record of what each Claude session did, with the commits. Details live in `findings/`, `methods/`, `results/`.

## 16-17 Dec 2026 (Windows / study project)
Lesson 2 lift, ramp, limiters; cascade to all lessons; Duy's `ed3_lab_ws` merged. See `../CLAUDE.md` sections 3-7.

## 19 Dec 2026
Real masses from Fusion (Huy edited lesson 2 by hand, `f34de0c`). `../CLAUDE.md` section 8.

## 20 Dec 2026, Windows PC
Setup and test scripts written; mass cascade `7d86ac4`..`da3e957`. `../CLAUDE.md` section 9.

## 20 Dec 2026, school Mint PC (first real runs)
- Setup: apriltag_ros OpenCV 5 fix, self-update, libabseil repair, `--freeze-installed` (F1, F2, F4).
- `--sim 2`: found the wheel friction bug (F5 / G9); Huy fixed lesson 2 (unnamed collisions); all 17 live checks pass.
  Measured: 0.500 m/s steady, t95 0.97 s, stop 0.253 m (+0.05 reaction = 0.303 m vs ASM1 0.3 m), lift 22.7 s.
- Old-code comments removed from lesson 2 (Huy's request). Logs moved to `logs/` (git-ignored).
- Tipping runs (`--tip`) written and debugged (F8: wrench clear race). Result: driving is safe; the 15 N push at the
  top fails for empty / 1 kg payload (14 / 15 N), passes for 2.5 kg (18 N). `results/tipping_2026-12-20/`.
- Xbox lift node drafted (hold-to-run, LB+Y / LB+A) and payload launch arguments drafted, tested on a scratch copy;
  instructions for Huy in `instructions/lesson2_steps_for_huy.md`. F11 (lift "kept moving" after release) was the test
  reading too early, fixed in the test.
- This folder created; `archive/` untracked. Commits `6bae08f`, `12394f2`, `5670714` and later.

## 20 Dec 2026, later (Huy away, machine left running)
- F11 resolved (test bug); all lesson 2 live checks pass with the draft Xbox lift node.
- `methods/` written (testing methods, parameter sources, rebuild steps); this log.
- New `--path` mode: the four MATLAB WP1 paths in Gazebo, plan vs `/odom` vs Gazebo: all within 7 mm
  (`results/paths_2026-12-20/`).

## 21 Dec 2026, VM `huy-vm`
- Checked Huy's lesson 2 step A edits: two loading bugs (`xacro:arg value=`, `'xacro'` with no space), fixed (F12).
- Did steps B (Xbox lift node, launch entry, yaml block) and C (stale xbox_teleop.yaml header) for Huy, as asked.
  Step D (measure payload_z) is still Huy's: it needs the real tote and payload.
- Test fix F13 (GZ_CONFIG_PATH). Offline `bash test_ros2_packages.sh 2`: lesson 2 all pass.
- Setup script run on this VM (first full install here, apt mode): install and all 12 builds pass.
- `--sim 2` on the VM with Huy's real lesson 2 files (not a scratch copy): every live check passes, including the six
  simulated-pad checks (LB+Y up 0.106 m in 4 s, release stops at 0.0000 m, LB+A down). 0.500 m/s, t95 0.96 s, stop
  0.252 m (+0.05 = 0.302 m vs ASM1 0.3 m: still Huy's decision), lift 22.7 s. CSVs in `logs/lesson2_measurements/2026-12-21_1802`.

## 21 Dec 2026, later: lesson 2 cascade (Huy: "cascade and push", before measuring payload_z)
- From lesson 2 `fb8f31e..be6d25c`, one commit per workspace. Tool: `experiments/cascade/apply_hunks.py` (applies a hunk
  only where its old text occurs once; the rest by hand).
- All 11 workspaces: lesson 2's platform file (unnamed wheel collisions = G9 fix; payload_mass / payload_z from xacro
  args; lessons 7-10, rmit, ed3_lab keep the inline `electronics_green` colour, they have no common_properties.xacro),
  payload args in `rmitbot.urdf.xacro`, old-code comments removed (gazebo, ros2_control, controller yaml, lift_ramp, CMake).
- Payload launch args in `controller.launch.py`: lessons 3-6, ed3_lab (Gazebo). Not 7-10 / rmit: the xacro defaults do.
- Xbox lift node: lessons 3-6 (teleopjoy.launch.py; lessons 5-6 also twistmux.launch.py with joy:=true) and ed3_lab
  (twistmux.launch.py, only with joy:=true and use_sim_time:=true; params in Duy's joystick.yaml, his drive set-up kept).
  Not 7-10 / rmit (fixed lift, lift on the second ESP32).
- Checked: all 12 build; offline test: no cascade problem (fdir1 on 4 wheels and both use_sim modes everywhere);
  the only failure is the old L8-1. **`--sim 3 4 5 6` was still running at push time** (output: `logs/sim3-6_2026-12-21.out`, git-ignored); check it or rerun.

## 22 Dec 2026, school PC: cascade check, `--sim 3`..`6`, lesson 3
- Cascade verified in all 12 workspaces: no named wheel collisions, payload args in every `rmitbot.urdf.xacro`,
  payload launch args + Xbox lift node in lessons 3-6 and ed3_lab only. Shared files identical to lesson 2, apart from
  lesson names and leftovers in lessons 3-6 `controller.launch.py` (`# on_exit=[controller_spawner],`, the old jsb
  comment): finished by copying lesson 2's file (lesson 6 keeps its `use_sim_time` on the mecanum spawner).
  Offline test, all lessons: the only problem is the old L8-1.
- `--sim 3 4 5 6`: "No odom -> base_footprint" / "No map -> odom" everywhere = test bug F14 (fixed, `tf_seen`).
  Lessons 4-5 "odometry and Gazebo disagree" = the robot drove into the ed3_room wall, F15 (test drives backward there).
  Lessons 5-6 "Nav2 did not reach a goal": also the wall. Rerun of `--sim 4 5` after both fixes: every check passes,
  Nav2 goal SUCCEEDED, odom = Gazebo 0.016 m. `--sim 6` too (camera ok; AprilTag needs driving, as before).
  `--path 2` with the spin: all pass, wheels 7.43 deg off after 10 turns (`results/paths_2026-12-22_lesson2/`).
- New `--path 3`: WP1 paths + 10-turn spin with `/odom_ekf`. Wheels 7.41 deg off after 10 turns, EKF 0.00 deg (F16).
  The spin is in `--path` (lesson 2) too. Results: `results/paths_2026-12-22_lesson3_ekf/`.
- Lesson 3 instructions: `instructions/lesson3_steps_for_huy.md` (A comment clean-up, B tests, C report items).

## 22 Dec 2026, later: commented code, lidar values, sensor checks
- Commented-out code removed from all lesson workspaces (F18); switches kept as [NOTE]s; test and checklist wording updated.
- Lidar values checked against the A1M8 vendor pages: range right; Duy's 10 Hz is the maximum, the default is 5.5 Hz.
  The real count and rate depend on the scan mode: measure with `experiments/lidar_check/` (needs dialout: VM or Pi).
- IMU: Harry's firmware uses the 6-axis game rotation vector (no compass). `experiments/imu_check/` sketch: WHO_AM_I,
  magnetometer ID, bias and noise. New L8-4: `imu_sensor_broadcaster` covariances are all 0 (EKF trusts the IMU fully).
- F17: lesson 6 AprilTag sits behind the ed3_room wall.
- Room worlds: `experiments/room_world/make_world.py` (YAML of measured sizes -> world + lidar-height map),
  `check_world.sh` (lesson 4 robot, lidar vs expected; placeholder tutorial room passed within 6 mm). How-to with the
  iPhone 13 (no LiDAR: tape route) in `methods/room_to_gazebo.md`. Finding: 2D lidar sees only table legs.
- F22: keyboard 'shaking' = mecanum controller's 1 s timeout stops the wheels without the ramp (up to 23 m/s^2 in sim); fix in the keyboard node (repeat + key_timeout), Huy's choice who writes it.
- Lidar-only mapping (`map_with_lidar.sh`, real RPLIDAR on a cart, static odometry, slam_toolbox lifecycle activated by
  hand) and map -> world (`make_world.py MAP.yaml`). Gazebo test: median 5 cm, far wall 10 cm short over 6 m.
- Rule saved (CLAUDE.md 10): ROS 2 code is Huy's; Claude writes peripheral code only, with "what you need to understand".
- Lesson 3 steps D (RViz arrow colours) and E (sim IMU drifting like the real one, after the IMU check) added.
- F19: PlatformIO Core is now installed by the setup script with the system Python (the extension's own install broke on this PC).

## 22 Dec 2026, evening: lesson 3 live on the school PC, keyboard fixes (handover point)
- Huy built and launched lesson 3 (`rmitbot_bringup rmitbot.launch.py`): view_frames tree right, `/odom_ekf` 29.6 Hz,
  `/cmd_vel` TwistStamped keyboard -> mecanum controller. Jazzy view_frames shows "default_authority", not node names;
  step C2 corrected to prove the EKF owns `odom->base_footprint` (30 Hz = `ekf.yaml` frequency, controller
  `enable_odom_tf` False). Static joints show buffer 0.0 / rate 10000 (sent once on `/tf_static`): normal.
- F20: keyboard window did not open. The nosudo `~/ros2_env/extra/xterm` stand-in (gnome-terminal) inherited a dead
  `GNOME_TERMINAL_SCREEN` from VS Code (opened via `code .`). Stand-in now unsets it (setup script + installed copy).
  Relaunching alone did not fix it (checked: later launches still carried the dead screen). The window can also open
  BEHIND others: look for a window titled "Terminal".
- F21: empty Gazebo 3D view = Ogre 1 plugin missing on conda (`gz-rendering8-ogre`, now in the setup extras, installed
  with `--freeze-installed`). **Huy has since switched lessons 1-3, 7-10, rmit to `--render-engine ogre2`** (uncommitted, his
  edit, with a [NOTE]); he also added [NOTE]s to lesson 3 `ekf.yaml` (uncommitted). Do not commit or revert them for him.
- F22 (strafe/diagonal "shaking"): measured with `experiments/strafe_shake/run_shake.sh`; continuous commands are smooth,
  the jolt is the controller's `reference_timeout` stop after a key release (8-23 m/s^2). A gentler ramp would not help
  (ASM1 DI6 needs the full 0.5 m/s^2 for braking). Fix = keyboard `key_timeout` 0.7 s -> one zero command. **Huy writes it
  himself: `instructions/lesson3_steps_for_huy.md` step F** (tested on a scratch copy with
  `experiments/strafe_shake/test_key_release.sh`: 11.9 -> 0.07 m/s^2). After Huy says lesson 3 is done, Claude cascades the
  keyboard file to lessons 2, 4, 5, 6 (identical copies today). Real robot: the firmware watchdog (U6) should ramp too (report point, Harry).
- Answered for the team: velocity ramp on the ESP32 vs Pi (both: ROS limiter for planned motion, firmware ramp/watchdog as
  the safety layer); obstacle scenarios per ASM1 (blocked corridor, one obstacle on 10 m; no ceiling detection).
- Unpushed: c949dda, c3cf173, bddcd0e, 82a0380, d9acfa9, b7c54bd and this log commit. Push only when Huy asks.
- `--sim 3` passes on the school PC (22 Dec, 16:17, Huy's run: 14 of 14 live checks).
- `run_colcon.bash --lesson N` (or `N`, `rmit`, `lab`) builds a workspace from any folder; the old way still works. A wrong
  lesson name stops before anything is killed or deleted. Tested on scratch workspaces with a stand-in `pkill`.
- `test_ros2_packages.sh` reworked after Huy's questions (why skipped, why by hand, shorter): `--lesson N` runs checklist +
  `--sim` + `--path`; passed groups are one line (`-v` = all); skips say when they matter; "Left for you" at the end; passed
  live tests are remembered in `logs/passed/`. New live checks: lift keys and key release in the real keyboard node, who sends
  `odom -> base_footprint` + the view_frames PDF. New offline checks: RViz odometry topics (F23), outdated builds (F24).
- Huy, lesson 3: steps F (keyboard stop, 5.56 m/s^2 measured now) and G (RViz `/odom_efk` typo), then `--lesson 3`.
- Rebuilt lessons 1, 2, 4, 5, 6 and `ed3_lab_ws` (F24). Live tests pass in lessons 2 to 6, `--path` in 2 and 3. Steps F and G
  tried on a scratch copy: key release 0.51 m/s^2, RViz check passes.
- RViz topic check extended to every lesson with Odometry displays; it also flags lessons 8, 9, 10. Edits for Huy (also
  `ed3_lab_ws`, which has no offline checklist): `lesson3_steps_for_huy.md` step G.
- Huy finished lesson 3 (keyboard stop, RViz topic, EKF yaw rate, comments). Review: restored a missing `th = 0.0` (F25), put
  placeholders in the blank IMU noise values, corrected three comments, moved the RViz comment from `ed3_lab_ws` to lesson 3.
  Cascaded: keyboard -> 2, 4, 5, 6, ed3_lab; IMU / EKF -> 4, 5, 6 (yaw stays on for the real robot, 8-10, and ed3_lab); RViz
  topics -> 8, 9, 10, ed3_lab. `--sim` 2 to 6 and `--path` 2, 3 pass. Lesson 4's first drive failed once while lesson 3 ran
  beside it and passed alone. Huy's `ogre2` edits (`gazebo.launch.py`) are committed too.
- **Huy: the final project is `rmit_ros2_ws` only.** `ed3_lab_ws` archived (moved to the git-ignored `archive/`, removed from git;
  last commit with it `0bb7e49`) and taken out of `run_colcon.bash`, the setup script and the test. Later: all lesson code into
  `rmit_ros2_ws`, then optimize it for the Pi 5 (`instructions/final_project_rmit_ros2_ws.md`).
- Checklist L8-6 added: how to keep the heading error small on the real robot (wheel spacing, 10-turn test, k, gyro bias, noise values),
  after Huy asked what to do about the 7.42 deg. F26: IMU rounding and bias in the firmware.
- Lesson 4: `experiments/lesson4_map/run.sh` replaces two checks by eye. Scan on the walls within 8 mm (median), nothing blocks the
  lidar, 63 s loop, saved map within 1.2 cm (median) of the real outlines, `map -> odom` 0.3 cm / 0.23 deg
  (`results/lesson4_map_2026-12-22/`). No code change needed. Huy then drove his own loop by
  keyboard: 164 x 132 cells, median 3.8 cm from the real outlines, 95% within 8.8 cm (`huy_loop_map`). **Lesson 4 done.** Next: lesson 5;
  the real lidar can be measured on the bench any time (`experiments/lidar_check/`, huy-vm or the Pi).
- **Real lidar measured on the bench** (Huy, `huy-vm`): works, 0.996 m at 1.000 m by tape, noise 1 to 4 mm, 7.3 Hz, 0 deg = narrow end.
  Sensitivity is the best mode, Standard (used in lessons 9, 10, rmit) loses half its points: edit L9-3 for Huy. Script bugs on the way: F27.
- L9-3 scan mode: Huy edited lesson 9, cascaded to lesson 10 and `rmit_ros2_ws`. Bench numbers: measure again on the robot.
  L4-1 (sim scan rate 7.3 Hz): Huy, cascaded to lessons 5 and 6.
- Lessons 1 to 5 compared with the lecturer's PDFs (table in the checklist). L3-1 `ros_gz_bridge` declared (Huy), cascaded to all workspaces.
- Lesson 5: Nav2 stalled at the wall corner (F28); new settings tested in a scratch copy, 12 of 12 goals. **Next: Huy's 8 lines
  (`instructions/lesson5_steps_for_huy.md`), then cascade to lessons 6 and 10.** MPPI works after a correction, needs repeats.
- **Lesson 5 code done:** Huy's 8 lines (`d3503ed`) checked and tested live (8 of 8 reachable goals, key press, box, boxed in), cascaded to lessons 6 and 10.
  Lesson 10 keeps its own speeds (0.4 m/s); its linear limits went from 2.0 to 0.5 m/s^2 like the limiter (Huy agreed, 23 Dec). `rmit_ros2_ws` waits for the final step.
- `--sim 6` passes with the cascaded settings (39 passed), Nav2 goal included.
- Jerk measured (F29): small twitches with DWB, not mainly from replanning; MPPI halves them. Nav2 start-up hang: F30. **Next: MPPI decision with Harry, lesson 6.**
- Lesson 6 started (23 Dec): PDF read; `--sim 6` now drives round the wall and measures the AprilTag. Found: PDF tag size wrong (F31). **Next: Huy's 1 line
  (`instructions/lesson6_steps_for_huy.md`), then `--sim 6`.** Tag stays at x 3.8 m as in the PDF.
- **Camera on the mast with a tilt servo** (Huy: the lecturer may hang tags at any height). Tested in a copy: the robot finds tags at 0.2, 1.15 and 1.7 m by itself,
  44 of 44 checks. Steps: `instructions/lesson6_steps_for_huy.md`. Tag limits: `methods/tag_limits.md`. `--sim 6` now measures the tilt too. F33, F34 found on the way.
- **Random hospital wards** (`experiments/random_ward/`, Huy's idea): normal, hard, impossible, repeatable by seed. Found F35 (goals outside the map) at once.
- **DWB against MPPI measured, MPPI picked** (`methods/nav_tuning.md`): same goals reached, half the twitches, less load. One-setting-at-a-time table with `tune.py`.
  Pi 5 budget estimate 52 to 62% while driving, limit 80% (`methods/pi_budget.md`); measure with `experiments/pi_budget/pi_load.py` on the Pi.
- **MPPI touched walls in 3 of 7 ward runs (F36);** without driving backwards 11 of 11 passed, DWB without it 1 of 6. MPPI is final.
  Collision Monitor tried and left out: no clear gain with people. Open: distance to people, F37 (wrong position at the start).
- **23 Dec, afternoon: lessons 5 and 6 done in the code.** Huy made the edits, Claude fixed the typing slips with Huy's OK (F38), Nav2 file copied to lessons 6 and 10.
  Real files: `--sim 5` 41 passed, `--sim 6` 48 passed, obstacle events, normal ward 1 passed. Hard 2 too slow twice (F39). Results: `results/lesson5_6_done_2026-12-23/`.
- **Decisions (Huy):** hardware frozen, except the camera tilt servo; no tray height per person, lift goes up to the top switch; the robot always returns to its dock.
- **Next: Huy adds `deliver.py`** (`instructions/lesson5_return_to_dock_for_huy.md`), then Claude copies it to lessons 6 and 10. Tell Harry: MPPI, and the servo angle must reach ROS.
- **23 Dec, lesson 7 started:** PDF and both firmwares read, pretend ESP32 written (`experiments/virtual_esp32/`, `--sim 7`). Driving, wheel order and `/odom` are right.
  Cable faults and a ROS crash leave the wheels turning (F40). Steps: `instructions/lesson7_steps_for_huy.md`. When Huy is done: copy A and B to lessons 8, 9, 10.
- **23 Dec, hard limit 0.75 m/s2 (Huy):** measured, exceeded today (F41); `accel_limit.py` keeps it in all 7 cases. Huy adds it to lesson 5, then copy to 6 and 10, later `rmit_ros2_ws`.
- **Firmware compiled here** with `espressif32@8.0.0` (F42), 6 GB in `~/.platformio`. Not flashed.
- **23 Dec, evening: bumps, vision, a realistic ward (Huy's ideas).** Strips added to the hard and impossible wards (`experiments/bumps/` measures one strip), new level `hospital`.
  Strips make the robot lose its place without a saved map (F43); goals over 15 m away are refused (F44). Vision not needed for obstacles, people or bumps.
  Parking outside the patient room (ASM1). Battery: about 18 to 20 deliveries, but nothing measures the battery. Results: `results/hospital_2026-12-23/`.
- **Next: Huy changes three numbers** (`instructions/slam_more_often_steps_for_huy.md`), then Claude copies them to lessons 4 and 6.
- **24 Dec, new Ubuntu VM (`ubuntu24`, VMware):** ROS 2 installed with the setup script (apt), only lesson 5 built. `random_ward/stay_open.sh`: Gazebo and Nav2 in a
  ward that stay open for driving by hand; it refuses a second copy (two copies on one domain broke the controllers and Nav2). Gazebo's window flashes on this VM: open.
- **`map_with_lidar.sh` made ready for the real lidar:** Sensitivity mode, own ROS_DOMAIN_ID 42, RViz, scans recorded, dialout without a new login, a crash without ROS
  loaded fixed, driver no longer left running. Gazebo test on this VM: walls 2.9 cm off (median), 10.9 cm (95%), after lining the maps up; the same from the recording
  (2.8 / 8.4 cm). The test's own comparison failed because the cart left before SLAM ran; it now waits (that change not run yet). **Next: map the tutorial room.**
- **`webcam_check/` (Huy asked for webcam characterization):** modes, noise, calibration, tag distance; passes its test with a virtual webcam. F54: the past team's webcam
  calibration is wrong. **Our webcam measured:** 30 pictures/s, noise 1.1 to 1.2 of 255 (`results/webcam_2026-12-24/`). **Next: calibrate the lens**, then the tag distances.
- Ward normal 2 with lesson 5's current DWB, window on: goals 1 to 3 reached without recoveries (13, 66, 33 s), stopped by hand during goal 4, so no PASS or FAIL.
- `menu.sh`: one command for the lidar map, the webcam and the ward. F55 (two copies of a simulation), F56 (flashing window, open).

## Cascade list (done 21 Dec 2026, see above) (when Huy says "lesson 2 is done")
Copy to lessons 1, 3-10, `rmit_ros2_ws`, `ed3_lab_ws`, one commit per workspace:
1. Unnamed wheel `<collision>` x4 in `rmitbot_platform.xacro` (G9). All 11 other workspaces still have `name="wheel"`.
2. The old-code comment clean-up in the files that came from lesson 2.
3. Payload launch arguments (step A) where the lesson has `controller.launch.py` with a Gazebo robot (lessons 3-6, ed3_lab).
4. Xbox lift node (step B) where the lift is prismatic (lessons 3-6, ed3_lab sim).
5. The fixed `lift_carriage_joint` stays active everywhere (CLAUDE.md 9.2).
Then: offline test for all, `--sim 3` .. `--sim 6`.

### 24 Dec 2026, evening: deciding, docking, real lift, lecturer's Nav2 against ours
- **People:** `random_ward/walk.py`, the published two-rule model of Moussaid, Helbing and Theraulaz (2011). They decide 10 times a second from what they can see. Their destinations are fixed.
  They react to where the robot moves, **not** to where its nose points.
- **Robot:** `delivery/decide.py` compares 17 moves for the next 3 s and takes the cheapest. Now it **slides** aside; before, it turned first and then had no room to move. In gaps where both fit (1.2 to 1.4 m): 144 of 150 meetings through, nobody touched. That quick test has only a stand-in for Nav2, Gazebo with the real one is less good (below).
  Reaction time in the braking rule 0.2 -> 0.35 s, after it stopped 1 cm from a chair (ward 2).
- **Limits:** two people squeezing past the standing robot: 2 of 900 test meetings brushed its corner. Gaps under 1.17 m are too narrow for a person and the robot side by side: somebody has to go back, and the robot can only go back 15 cm (blind behind).
- **Acceleration:** `accel_limit.py` keeps everything together (speed, braking, curve) at 0.5 m/s2. Before: up to 0.66, above 0.5 for 3 to 6 % of the time.
- **Docking:** Nav2 stops near the dock, `deliver.py` (`line_up`) slides and turns to the exact place. 1 deg off instead of 5 to 10.
  Nav2's pull to the goal began 1.4 m before it, straight across the corner of the counter: 20 s of standing still. Now 0.5 m.
- **Tray:** goes up on the last 1.5 m before the door (0.2 m/s), everywhere else only with the tray down.
- **Wide curves (Huy's question):** let it slide 0.3 m/s sideways instead of 0.1: corridors 91 s instead of 94 s, but the nose 28 deg off instead of 10. Kept 0.1.
- **30 s standing beside a chair:** decide.py let it stop 27 cm (middle) from a chair, but for Nav2 everything within 30 cm is a crash. `GAP` 0.08 -> 0.12 m, so both agree.
- **Why people and the robot stood nose to nose:** somebody who stood still for 3 s counted as furniture for the route, the way round was suddenly much longer, and `deliver.py` stopped for its "way blocked: wait 10 s" in the middle of the gap.
  Now somebody who has walked counts as a person for 8 s (`WAITS` in `decide.py`).
- **Blocked beside the bed (F58):** a simulated person had their resting place in the 1.3 m gap. Moved it, and the robot now waits outside a way under 1.5 m when somebody comes. Runs: `results/hospital_2026-12-24_evening/`.
- **Nose turn is out again (Huy):** turned, the robot is wider. It slides diagonally out, straight past and diagonally back. The words on `/give_way` can drive a speaker later: `methods/speaker_later.md` (not built).
- **Docking with AprilTag 16 on rack G:** 0 to 1 cm instead of 5 to 7, 0 deg, from a start up to 2 deg crooked (`CROOKED=` in `random_ward/run.sh`). Needs the lesson 6 robot (camera). Steps: `instructions/delivery_and_health_steps_for_huy.md` D.
- **`decide.py` now asks TF how the lidar is mounted (F57):** the real one is turned 180 deg, before it would have seen people on the wrong side.
- **Lift from the 3D model:** 204 to 943 mm above the floor, 0.74 m, about 6.4 s (`instructions/lift_measured_steps_for_huy.md`).
- **Lecturer's DWB or our MPPI:** `results/nav2_dwb_or_mppi_2026-12-24/`. As given it does not leave the dock. With 8 corrections and 5 tuned numbers it passes with people too (256 s, MPPI 226 s, one run each).
- **Test script:** the start could hang for ever when slam_toolbox's answer got lost, now it asks again.

## Next
- Huy, lesson 2: step D (measure payload_z, then Claude changes the 0.06 default in every workspace); decide the stop
  distance (0.302 m vs ASM1 DI6 0.3 m) and the tipping finding (15 N push at the lift top fails empty / 1 kg); screenshots
  (rqt_graph, PlotJuggler); real Xbox pad.
- Huy: lesson 3 step E1 (real gyro numbers) after the IMU check on the robot; everything else in lesson 3 is done.
- F9: why a pushed, parked robot slides in Gazebo.
- Measure: payload_z, lift bottom height, wheel track; real lidar (`experiments/lidar_check/`) and IMU (`experiments/imu_check/`),
  then put the numbers into the sim and L8-4 (`methods/sensor_checks_imu_lidar.md`).
- Measure the tutorial room (tape, `methods/room_to_gazebo.md`), fill `tutorial_room.yaml`, then SLAM/Nav2 there (lessons 4, 5).
- F17: move the lesson 6 AprilTag in front of the ed3_room wall (Huy's choice).
- **Hospital layout, round 2 (23 Dec 2026, Huy's notes):** store doors, gate at the nurse station, even chair rows, people who sway, step aside and change pace, pharmacy merged with room 2
  (window, racks A to E, L-corner, hand-over by the pharmacist, door that opens for the robot). Checked: 120 wards without overlaps or places too tight for people; two wards watched for 60 s with a dummy
  in the robot's place: nobody touched anything, medicine handed over in both. **No robot has driven in this layout: waits for Huy's OK** (`results/hospital_2026-12-23/layout_normal.png`).
- **Hospital layout, round 3 (Huy's notes):** pharmacy mirrored (window away from the lift), counter, racks A to G with 0.75 m aisles, toilets, staff room, chair rows up to 8. 120 wards checked, hand-over
  watched in 4 wards with a dummy. Huy wants more changes first: **do not drive the robot until Huy approves the drawing.**
- **Hospital layout, round 4 (Huy's notes):** more chairs (59 to 74), reception with counter and two gates, rack B longer (5 places), racks with 4 levels, staff room only through the nurse station,
  AprilTags on all doors except toilets, a small one at every rack place. Checked offline only (Huy: do not simulate yet): 120 wards, world file valid, all 44 tags read back with the AprilTag library.
  OpenCV draws the tags upside down compared with lesson 6: turned. Next after Huy's OK: people and doors without the robot, then drives, then the tag test with lesson 6's robot.
- **Hospital layout, round 5 (Huy's notes):** three levels (normal, hard, impossible), 5 / 10 / 10 people who pause but never step aside, station gates, bed and repair work in the corridors, circled chairs removed.
  Checked offline only, 60 wards per level. The top corridor is always 2 to 5 m shorter, so "hard" closes that one: closing the bottom one would not have forced a detour. **Waits for Huy's OK, nothing simulated.**
- **Hospital layout, round 6 (Huy's notes):** racks as in his sketch (35 places instead of 29), pharmacy entrance without a door, no-go areas on the robot's map and in the verdict, things the robot never
  sees are only drawn. 60 wards per level checked offline. **Waits for Huy's OK, nothing simulated.** Rack aisles 0.7 m in all levels (Huy: tight, so that the robot strafes).
- **Round 7 (Huy's notes):** A1, F1, G1 removed (dead corners), J along the whole bottom wall (38 places), counters all round the pharmacist with a swing door. Checked offline. **Waits for Huy's OK.**
- **Rounds 8 to 10 (Huy, approved: simulate):** racks up to the doorway, 4 units each, 46 cm deep so that the aisles stay 52 cm (no room to turn); rack K; dock in the corner; stretcher gone; seats on the right outer wall.
  Doors open only when their person walks through. Film from above with captions (`FILM=1`). Rack slide solved after a first solution that did not hold (F46, F47).
- **Decision (Huy, 23 Dec 2026):** main test = the pharmacist loads the robot at its dock (ASM1), then room 9 and back. The rack slide with the pharmacist beside it stays as backup (`RACK=1`), a step towards automatic pick-up.
- **Whole deliveries (Huy: tray, ConOps step by step, faults, "no surprises at integration"), 23 Dec 2026, late evening:** `deliver.py` runs all ASM1 steps. Full drives failed first: AMCL got lost (F47), now slam_toolbox on a saved map (F48, F49).
  Passed with video: normal 1, hard 1, impossible 1. The deliberately worse robot found the gyro drift at the dock (F51). Traps in the delivery program: F50. Back and forth at a blocked place: F52.
  `health.py` finds all 14 built-in faults (`methods/faults.md`), slippery floor: `experiments/slip/`. Steps for Huy: `instructions/delivery_and_health_steps_for_huy.md`. For Harry: `methods/integration_risks.md`, section 1.
- **24 Dec, school PC:** the Rapoo webcam is detected (`/dev/video0`); `set50`, `modes`, `still` run, same as on the VM (`results/webcam_2026-12-24/school_pc.txt`). `webcam_check.py` now works without `v4l2-ctl`. Lens calibrated (third try: sheet flat on the desk, camera moved; fx 464 +- 2 px, 0.49 px). Open: `tag` distance test.
- **24 Dec, school PC:** taped tag test done (`results/webcam_2026-12-24/tag_distance_school_pc.csv`): 130 mm read 100% at 2 m, facing and at 42 deg; all distances 2 to 7% long (print size checked: 100%). Screenshots in `logs/` only.

### 28 Dec 2026: robot workspace, steps for the first drive
- `instructions/today_28dec_robot_code_for_huy.md`: `rmit_ros2_ws`, the ESP32 stop after 0.2 s, VM test, both repos, Pi, robot tests. Huy applies it. Nothing compiled yet.
- `virtual_esp32/link_check.py` also uses the topic names of `rmit_ros2_ws` (not run yet).
- Same file, later on 28 Dec: a reason for every edit, a low-poly model (A4, boxes and cylinders as in Dr Vu's lesson 1), and everything about the Pi only in part E (production only: small download, no desktop, no `--symlink-install`). Meshes cost nothing on the Pi, only RViz draws them. All 25 edits fit a scratch copy, nothing built.
- `setup_pi.sh` (repo root): installer for the robot's Pi only. `setup_ros2_ubuntu.sh` stays for the PC and the VM. Tested with stand-in commands, not on a Pi.
- Review with Gemini (blind, it never saw Claude's notes), 28 Dec. Found by Gemini, checked by Claude: stored motor command (new step B9), turn rate without a limit (`MAX_TURN` in `accel_limit.py`), wheel order swap belongs in `rmitbot_interface.cpp`, faults in robot tests F1, F3 to F6. Found by Claude: 0.5 s check must come before the early returns in `read()`. Refuted: 4096 PWM is a fault, SLAM waits for simulation time. Gemini also corrected Claude on B10 (a damaged number stays stored in the speed controller). Both agree on the final version. 28 edits fit a scratch copy, nothing built.
- `virtual_esp32/mock/PID_v1.h`: `MANUAL` added, B9 needs it. Not compiled yet.
- `experiments/robot_tests/` (28 Dec): `link_lost.py` (U6, ROS off), `record.py` (V1, turn test), `read_results.py` (verdicts, Python only). Tested with a pretend ESP32 (20 cases) and a pretend robot (16 cases), not on the Pi. Gemini found in the first version: `Ctrl+C` could start stopped wheels again, and several false `PASS`. Corrected by Claude, checked again by Gemini. SSH, download and meaning of the results: today's file, E0c and F8.
- 28 Dec: Gemini reviewed Huy's own code comments at Huy's request (prompt 8, reply 8). 20 comments: 7 keep, 3 shorten, 9 rewrite, 1 delete. Huy decides which wording he takes.

**C1 to C4 run in the VM over SSH (Claude, night of 28 to 29 Dec), `d38a921` and firmware `a869d6c`:**
- C2: all 8 packages build. The firmware also compiles with PlatformIO (`espressif32` 8.0.0). It was not flashed.
- C3: first run failed in all 7 cases. Cause: the test, not the robot code. `link_check.py` did not start `rsp.launch.py`, which `rpi.launch.py` does. Fixed, then all checks `ok`.
- C4: the limiter sends 50 messages a second.
- Rehearsal of the robot tests against the pretend ESP32: `link_lost.py` at 0.1 and 0.5 m/s, and one drive through `rpi.launch.py`, `twist_mux` and `accel_limit`, recorded with `record.py`. No FAIL in `read_results.py`.
- A pretend ESP32 proves the logic, not the wiring, motor directions, the Pi or the real cable.
- Known and harmless: `accel_limit.py` prints a traceback (`ExternalShutdownException`) when the launch is stopped with Ctrl+C.
- Harry's merged `main` (`af43bb9`, with his pin change `c503eb2`): C3 all 27 checks `ok`, compiles. The pretend ESP32 cannot check pins, F1 on the robot does.
- 29 Dec, 01:03: Pi set up over SSH, `setup_pi.sh` ends with `Ready`. Everything of this night with commands, numbers, faults and fixes: `results/pi_setup_2026-12-29/README.md`.
- 29 Dec, 01:20 to 01:49: spare ESP32 flashed with Harry's `main`, first start of ROS on the Pi works. Found: unreadable USB data after every plug-in, fix E4b tested outside ROS (10 of 10), Huy types it. Record: `results/pi_setup_2026-12-29/README.md`, sections 10 and 11.
- 29 Dec, 02:20: E4b typed by Huy, 3 typing errors found by compiling a copy. Blind Gemini check (prompts 10a, 10b): one point accepted (`last_run_` after the loop). Late and missing ESP32 tested in the VM. Not built or run on the Pi yet.
- 29 Dec, 02:24: E4b finished by Huy. On the Pi 5 of 5 ROS starts work after a fresh USB connection (temporary build). `~/ROS2` on the Pi still has the old driver until the next push and pull.
- 29 Dec, 02:29: Pi updated to `d6c1969`, cable pulled by hand, `robot` starts correctly (7.48 s). Part E done except E7. Next: F1 on the real robot.
- 29 Dec, 02:38: looked for unfinished Nav2 work. Nothing unpushed on the laptop or in the VM. The school PC pushed last on 24 Dec, 20:44, but three things named here are not in the repo: `school_pc.txt`, `tag_distance_school_pc.csv` and the lens calibration (fx 464). The school PC itself was not looked at. Steps for `decide.py`, wide inflation and `nav_to_pose.xml` were never written, noted in `delivery_and_health_steps_for_huy.md`. Step G1 tested on a copy: works (`experiments/nav_check/`).
- 29 Dec, 03:05: Huy exported the chat of the school PC (22 to 25 Dec). It shows work after 24 Dec, 20:44 that is neither on GitHub nor on the laptop: at least 3 commits of 24 Dec and the `decide.py` of 25 Dec. **As reported in that chat, not checked here:** (1) `decide.py` kept 20.5 cm on each side instead of 15 and stood for 55 of 60 s at a 78 cm gap, new version through in 11 to 14 s, (2) it aims for the middle of a gap, (3) it moves away first when it stands too close to something, (4) heading from the EKF, not the wheels, and parallel to the walls, (5) lidar in Gazebo with `ogre2`, because `ogre` misses a thin chair leg nearer than about 30 cm. **Checked here:** the laptop's `decide.py` has fault (1), in `allowed()`: `half` holds 0.055 and `gap` adds 0.15. Point (4), EKF, is already in step A7 (`odom` goes to `/odometry/filtered`). All lidar files still say `ogre`. The last test of 25 Dec was not finished.

### 29 Dec 2026, 03:05 to 03:30: cascade between the lessons, rebuilt fixes, whole run for Thursday (Claude, Huy asked)
- **Cascade, only code that was written already:** Nav2 settings lesson 10 -> `rmit_ros2_ws`. Tag size lesson 6 -> `rmit_ros2_ws`. `rmitbot_interface.cpp` `rmit_ros2_ws` -> lessons 7 to 10. `accel_limit.py` -> lessons 5, 6, 10. EKF topics lesson 9 -> 8. Keyboard program lesson 6 -> 7, 8, 9. All 7 changed workspaces build. Lessons 5 and 6 limiter test and lesson 7 drive test pass. Lessons 8, 9, 10 only built. From now on lessons 7 to 10 fit Harry's firmware only (wheel order).
- **The school is closed until 4 Jan**, so the fixes of 25 Dec were written again from the chat and tested here: F61, F62, F63. Not the same code as on the school PC.
- **Meetings with one or two people, 30 s each:** 200 with legs and 200 with round bodies (two sets of random numbers), 0 touched. Narrow passages: mostly waits. **Gaps** 75 to 110 cm: 80 of 80 through.
- **Whole run** (map, SLAM, delivery, back, 3 people): `experiments/full_run/README.md`.
- **Gemini, blind, 11a:** found by it and fixed: lift restart after `x`, `Ctrl+C` did not stop Nav2, turning without lidar, `line_up()` pushed away, panel crash when the cable comes out, legs and lidar seam, Wi-Fi loss ends the programs (`tmux`), and `full` declared after its use in step A10. The last one was checked: with the old order **nothing** starts without `full:=true` (`launch configuration 'full' does not exist`), so F1 to F5 would have failed on Thursday. Claude's first quick check had missed it. Not accepted: lower MPPI limits (measured 23 Dec: gets stuck in doorways), `inf_is_valid`, wider spacing in SLAM (ours was tested better).
- **Gemini, blind, 11b (people and delivery code only):** 5 small faults fixed, 3 limits noted, several points wrong because the question left out that the mast is filtered. All in F64 and F65. Numbers after the fixes: gaps 80 of 80, 100 meetings with legs 0 touched.
- **29 Dec, 03:35 to 04:00:** a full run failed (door post taken for a person, F66), fixed, then four of four passed. Third blind Gemini check (11c): two small faults fixed (F68). The robot is up to 33 deg off parallel in a doorway (F67, open). Nav2 uses MPPI, checked in the file and in the start log.

- 29 Dec, 13:35 to 14:20: Gemini now searches a clean copy of the code by itself (own folder, no notes, no agreed decisions). Hidden test files outside: refused, control without limits: read. Two blind chats opened 103 and 106 of 114 files, a third argued with our measurements. Results F69 to F71 and table below them. No code changed, three sentences in the steps corrected.
- 29 Dec, 14:20 to 15:05: **robot tests for Thursday as three commands** (`robot_tests/day.py`: `~/t air`, `floor`, `room`), everything saved in `~/results` on the Pi, paper sheet for the tests by hand (outside this repo). `setup_pi.sh` puts `~/t` in place. Tested in the VM with a pretend robot (`experiments/day_test`), not on the Pi. Gemini checked it blind (review 14). New for Huy to type: A11 (gyro before wheels) and A12 (tag 16). Lift time limit and badge: lines for Harry written, his repo not touched. F72 to F75.

## 29 Dec 2026, evening (Claude, side chat): Thursday steps made clearer
Huy: "I should be able to do it without thinking too much". `instructions/thursday_31dec_full_run_for_huy.md` rewritten: a table per test (motor power, what you do), what you should see, what to do if not, the reasons moved to part D. Code blocks unchanged except A11 (now find and replace, same result) and one more edit in A10 (a comment that was no longer true). The old version is kept outside the repo.
- **New:** `experiments/full_run/check_part_a.py` (is everything typed? 28 edits and copies, brackets), `experiments/robot_tests/usb_names.sh` (names by plugging in, no socket numbers to copy).
- **Found by Gemini (17, not our notes shown), confirmed in the code:** after a lidar FAIL the repaired model was not loaded, because ROS stayed on. The delivery letters had no order. `~/t drive` after the map deletes the map. Backwards the robot stops after 15 cm while mapping. `day.py` now stops ROS after a lidar FAIL.
- **Checked:** steps typed into a copy: all fit, builds in the VM. Checker: finds two planted mistakes. `usb_names.sh` with pretend devices: normal, socket changed, socket of the wheels refused, nothing plugged in. VM: lidar right PASS, lidar reversed FAIL and ROS stopped, link lost 4 of 4 PASS. Not on the Pi.
- **Second reading by Gemini (18):** ten points, all confirmed in the code and corrected: lid letters typed before the tray is up do not count, `x` ends the delivery, `Ctrl+C` more than once before power comes on again, the second `Lower tray`, walk straight behind the robot, not beside it. After these word changes only the code steps were checked again.

## 29 Dec 2026, evening: tests cut to what makes the robot fail (question of Huy)
Asked Gemini (19) to cut without politeness, our own cut not shown. Both agree on most. **Rule taken: cut hand work, keep what the Pi does alone.**
- `~/t air`, `floor`, `room` without: voltage in the air, standing still, camera, second and third 1 m drives, starts 2 and 3. New group `~/t later`: camera, blocked, nobadge, still.
- Sheet: from 5 pages to 2, and a third with everything put off. Emergency stop 4 instead of 10, stopping distance 3 instead of 9, lock 2 instead of 6.
- **Price:** the numbers promised in the proposal (U23 10 of 10, V3 9 of 10, V1 repeated, U13, U18, U19) are not reached on Thursday. The report must say how often it was really tested.
- **Not taken from Gemini:** link lost only 2 times (it runs alone, so 4 stay), tipping U18 before people (no luggage scale. Instead: nobody leans on the raised tray).
- **Gemini found:** U16 cannot be measured in a delivery, the wheels stand still when the lift starts.
- **Checked in the VM, pretend robot:** air 5 of 5 PASS (about 1.5 min), floor 6 of 6 PASS (about 1.5 min). camera, blocked, nobadge, still (20 s instead of 120) PASS by name. `~/t later` as one command: camera and blocked failed because the pretend camera and door were off under that word, not run again as a group. room not run again, only camera was taken out of it. Not on the Pi.
- **Emergency stop tests taken out of Thursday (Huy).** No emergency stop is fitted, there are only fuses and no TVS. Claude had assumed one without asking. U23 = not tested. Thursday still needs a switch that cuts the motors while the Pi stays on. Asked, not answered yet.
- **Motor switch planned (Huy): relay, KCD4 in the coil wire, TVS. Not built yet.** Gemini asked twice (20a own design, 20b fault check of Claude's wiring). Its file access was refused by a mistake in the folder place, so it answered from memory and calculation only. Same circuit in both. Corrected in Claude's version: own 1 A fuse for the coil (not shared with the Pi), LED with 1 kohm after the relay (shows a welded contact and empties the capacitors), current surge at switching on was missing, so no extra capacitors after the relay. Not taken for Thursday: 40 to 70 A car relay, 12 AWG.
- **Motor switch and emergency stop written as part B2 of the Thursday file, with a drawing** (`instructions/motor_switch_wiring.svg`). KCD4 on the body and a button (NC) on top of the mast in series in the coil wire, relay, 1N5819, TVS, LED, on perfboard, motor current only in 14 AWG along the relay pins. Gemini checked it (21a, 21b, 22b, 22c, 23a). 22 and 23b ran out of time. Found by Gemini and corrected: the drivers themselves were never measured, a long thin wire before the small fuses, heat shrink after soldering, no spare 1 A fuse, a gap in the drawing, KCD4 in the wrong position in test 2. **Not built, not tested.** U23 stays "not tested" until the real button has been tried while driving.
- **B2 reviewed in depth by Gemini (24a electrical and single failures, 24b building and testing, all 8 files read, nothing outside).** Verdict of both: build it with changes. Taken: check that the button stays down with the hand off, the two mast wires on different sides, 14 AWG at the TVS, copper scraped off around the relay pins (a bridge coil plus to MOTORS makes a relay that never lets go), all five drivers in the switching test, KCD4 stays OFF after an emergency stop, "unplug the battery" instead of "battery off". Not taken: coil fuse behind F6, resistor in series with the 1N5819, second KCD4 pole. Open: power returns if the button is released with the KCD4 ON, only a rule prevents it. The corrected text was not reviewed again.
- **Emergency stop in the middle of a delivery, simulated (29 Dec evening).** Real `rpi.launch.py`, Nav2, `deliver.py` and wheel firmware `af43bb9`, pretend motors and lidar, only the motors lose power, switch always ON. `ESTOP="8 20"` in `experiments/day_test`. Pressed 20 s: ROS notices nothing by itself, after the release the wheels reach 27.1 rad/s and the robot 1.19 m/s (limit 0.5), then it finishes the delivery and the test says PASS, because its "top speed" is the commanded one. Pressed 5 s: no jump in this run (ROS asked for 0 while pressed), but it drives on by itself. A trial firmware rule ("much power, wheel does not follow: stay at 0") kept it at 0.00 m/s in the first 3 s, then it also drove on by itself once Nav2 had paused. Firmware alone at 0.3 m/s: 9.5, 14.8, 20.7, 25.4 rad/s after 0.2, 0.4, 0.6, 0.8 s (`virtual_esp32/surge_check.py`). One run each, very busy PC, motor model without load.
- **Gemini on this (25a without our idea, 25b our rule, 26 the code):** confirms the surge, also for the lift, which has no time limit. Rejects the trial code for the test day: quick release still jumps, three wheels stay armed, it arms itself again after 2 s of zero with the power still off. Taken: after `Ctrl+C` wait 3 s before the release. Later: a wire that tells both ESP32 that the motors have power, and a START button. The trial code is not used.
- **Switches changed (Huy's idea, 29 Dec evening):** the red button on the mast alone switches the motors, the KCD4 switches the whole robot (Pi, ESP32s, servos, coil). Reason: nobody bends down, and the Pi draws nothing when the robot is off. Gemini chose the same out of four without knowing ours (27b). Assumption: the KCD4 carries the current of the converters at 12 V DC, no DC rating found, so its warmth is checked in test 9. Drawing, B2, part C, sheet and the messages of `day.py` and `link_lost.py` changed. `one_metre()` now asks for motor power before every run, in case it is ever set to more than one: driving with the button pressed stores power. Not built, not tested.
- **B2 and part C read once more by Gemini (28a, 28b):** 9 small findings, all taken (F6 and servo wire off the split first, green light must have stopped, press the button before restarting a frozen Pi, measure test 10 at a driver). Every row of the test table gives its result in the drawn circuit, on paper.
- Changed `day.py` rerun with the pretend robot: `air` 5 of 5 PASS, `floor` 5 PASS and `side` LOOK (a 0.12 s gap in the recording).

## 30 Dec 2026, day (Claude): test moved to this evening, last fixes, first check on the real Pi 5
**12:04 Huy: the test with the robot is tonight, not Thursday.** His remaining edits are in a new file, `instructions/tonight_30dec_edits_for_huy.md` (12 code steps, a 13th since 12:45, checked: none typed at 12:05, then the Pi). The Thursday file keeps its name and holds the evening itself (part C). Sheet: `test sheet Wednesday 30 Dec.docx`.
- **Tests of "another day" are back** (Huy): emergency stop, square, standing still, blocked way, no card, up to 10 deliveries, raised tray, camera. Ranked by importance inside each part (Huy). Tipping U18 optional, with a string and a 1 litre bottle, no scale. No counting of wheel turns by hand any more (Huy), `order` stays because it finds swapped cables before the motors get power.
- **Reviews by Gemini today:** 29a to 29c, then 30a and 30b on the corrected version (F84). Worst find: `power` drove the lift before its switches were tested.
- **Final programs with the pretend robot (VM):** air 6 of 6, floor 10 of 10, whole room incl. blocked way, no card, box, people, tray, camera: PASS. The pretend person now looks for itself, it no longer always says yes.
- **1 m test:** it stopped 6 cm too far. From the second run on it uses the measured rolling distance: 0 to 3 cm.
- **Real Pi 5 (4 GB), Huy's, with the spare ESP32, no robot:** reached over the laptop's hotspot (F87). Nav2, SLAM, lidar and tag packages were missing, now installed (F89). Voltage could not be read (F88). ESP32 answers 0.11 s after the port opens, 10 lines per second.
- **Whole room test on that Pi** (`results/pi_check_2026-12-30/`): real ROS, Nav2, SLAM, `decide.py`, only motors, lidar and people pretended.
- **Results on that Pi, 8 runs:** at first Nav2 gave up 6 to 10 times per run on a free way. Cause: slam_toolbox is up to 2 s late with the place on the map. Corrected in four places (F85): Nav2 waits up to 1 s, a new position every 15 cm instead of 5 cm (new step A13), `deliver.py` waits for a fresh place, `decide.py` checks the last command with every lidar picture. After that: 0 times given up, deliveries in 100 to 114 s.
- **Reviews 31 and 32 by Gemini** on every change of today: 49 points, about 33 taken (F91, F92), each checked in the code first, most of them run again with the pretend robot or on the Pi.
- **Shared memory (F86):** a killed ROS program can leave a lock that makes new ones hang. `~/t off` and every fresh start clear it now, proven.
- **Laptop of Huy:** sleep, hibernate and screen off set to never (12:07). Before: sleep 120 min plugged in, 3 min on battery, screen 60 and 3 min, hibernate on battery 960 min.

## 30 Dec 2026, afternoon (Claude): driving style of the hospital video, docking backwards
**Huy (after his video `1_hospital_normal 1.mp4`): nose along the hallway, 90 degree turn, into the dock backwards. "Just the necessary part."** The DWB solution of the other session comes on Monday 4 Jan and is not in here.
- **Changed (F93):** `vy_max` 0.1 to 0.03 (nose 3 instead of 10 degrees off), `deliver.py` turns 90 cm before the dock and goes in backwards. The turn at the ward was already like the video.
- **Gemini 33, 34, 35** (three new blind chats, 12 + 10 + 7 points: F94, F96, F97). All about the docking. The first two found that my new driving, and then my own correction of it, could back into something that the mast hides. Test for it: `experiments/delivery/test_behind_mast.py`.
- **Found by running on the real Pi, not by reading:** somebody who stood in the dock stays in SLAM's map as a wall, and no delivery starts any more (F95).
- **Load of the Pi (Huy's question):** table and one setting tried in `results/pi_check_2026-12-30/README.md`. My estimate was too good, the measured saving is 1 to 2 points.
- **Hospital in Gazebo with these programs:** `results/hospital_2026-12-30/README.md`.
- **Tipping method corrected:** a weight over an edge loses 25 to 40% by friction. Now a string between the tray and a door handle, a full 1 litre bottle in the middle, 17 cm lower than the ends per metre: 15 N (test sheet).
- **Tray on the approach (Huy's question):** built and tested, but off, because the proposal says "only when parked" (F98). Loading was already so: the tray rises while the pharmacist fetches the medicine.
- **AprilTag (Huy's question):** used only at the dock and only when a camera runs, so not tonight. The door tag of the proposal is missing, and a wrong dock tag would be believed (F99). The servo is only in the lesson 6 simulation.
- **Optional last test `early` (Huy):** up to 3 deliveries with the tray rising 1 m before the goal, all others only when parked. `day.py` now writes the time from `Approach` to `Badge` and the speed with the tray up for every delivery with the lift ESP32.
- **STOPPED at 15:07, Huy had to turn off the laptop and the Pi. Open:**
  1. `early` in `day.py` has not run to the end anywhere. It also changed the check of the normal deliveries. Run in the VM: `par.sh` with `map people tray early` (third number 2), folder `/var/tmp/day/exp21`.
  2. Gemini round 36 (last lines of the docking, `RAISE_AT`, `early`): not asked, quota back at about 16:07. Prompt is ready: `gemini review/prompt 36 docking fixes, third.md`, new room first.
  3. Part A is not typed yet. Then check, build in the VM, commit and push (ask Huy), and only then step B2 on the Pi.
- **16:25, `early` proven with the pretend robot (VM):** map, people, tray, 3 x early all PASS (`results/day_test_2026-12-30/early lift x2.csv`). From `Approach` to `Badge` 11.3 to 12.6 s (3 runs) against 18.0 s (1 run, tray only when parked), fastest 0.21 m/s while the tray was not down. Without a passed `tray` it is left out. Pretend lift: 6.5 s for the whole way, calculated, not measured.
- **17:30, programs frozen.** Gemini rounds 36 to 40 (five blind rooms, neutral prompts) on the docking and `early`. Found by Gemini, measured by Claude: the robot backed into somebody who walks into the shadow of the mast (F100). Four versions of the fix, three of them judged not good enough by Gemini or by the tests. Last one: `somebody_behind()` in `decide.py`. One case stays open, no program can solve it with this lidar: **nobody within 1 m of the dock when it comes home.**
- Points 1 and 2 of the list of 15:07 are done. Point 3 (part A, build in the VM, commit, push, B2) is next.
- **18:07, part A is in.** Huy typed A2 to A13 into `rmit_ros2_ws` and copied the files of A1. Claude found the typing faults (names in A2 and A7, one topic name in A7 that would have given no error, start order in A11, tag number in A12), Huy corrected them. `check_part_a.py`: complete. Built in the VM without errors, Release as on the Pi. Pretend robot with exactly these files: `room`, `floor` and `air` END PASS. `air` needed a second run, `link` failed once by one encoder step, then 15 of 15 (`results/day_test_2026-12-30/README.md`).
- **Not proven:** the last `deliver.py` and `decide.py` on the Pi 5, and everything on the real robot. That is tonight.
- Next: step B2 on the Pi (`git pull`, `setup_pi.sh full`), B3, B4, then part C. For Harry: the six edits for the lift ESP32 are still open.
- **18:20, step B1 done on the Pi 5 (Huy).** After the restart: `usb_max_current_enable` = `00 00 00 01`, `throttled=0x0`, `EXT5V_V` = 5.107 V. **With the official Raspberry Pi charger and almost no load (0.21), not with the supply of the robot.** So it proves the setting, not the converter: measure again on the robot with its own 5 V supply, with lidar and both ESP32 connected.
- The second `air` run of the typed files is saved too: `results/day_test_2026-12-30/typed part A, x9 air.csv`, 7 of 7 PASS.
- **18:35, step B2 done on the Pi (Huy):** new code, `laser-filters` installed, built. The first try to log in after B1 failed because the hotspot had dropped the Pi. Cause looked for in the logs of both sides, protection written (F101). Next on the Pi: B2b, B3, B4.
- **18:43, step B2b done on the Pi:** the Wi-Fi watchdog runs and starts by itself after a restart. `~/t check`: everything ok except the three USB names, nothing was plugged in. Next: B3 with lidar and both ESP32, then `~/t check` again.
- **18:53, voltage in the tests (Huy's wish):** `~/t check`, and so also `~/t air`, now judges the 5 V of the Pi (lowest and highest of 3 s, 4.75 to 5.25 V, the same limit as test `power`), looks at the USB setting of step B1, asks which supply it is, and saves everything in `~/results/checks.txt`. Every other test says LOOK when the 5 V leave these limits. Tried on the Pi with the official charger: 5.10 to 5.14 V, and with a pretend `vcgencmd` of 4.61 V: BAD. Then `air`, slow, forward, turn, map and one delivery with the pretend robot: all PASS. **The supply of the robot is not measured yet.**
- **19:11, lift program:** Huy typed the six edits for the lift ESP32 (time limit, card only reports). His text ran against a pretend lift: normal trips unchanged, broken top or bottom switch: motor off after 9 s, moves again after `s`, the right card only sends `badge`. Not compiled for the ESP32 and not on the robot yet. Found: the message was `lift timedout`, `panel.py` waits for `timeout`. Without the right word the Pi notices the fault only after its own 12 s. Comments judged by Gemini in two blind chats: understandable, but the reason for `badge` was missing. Huy changes both.
- **19:18, name of the message (Huy's idea):** `lift_timedout` instead of `timeout`, because it says what timed out. `panel.py` accepts `lift_timedout`, `timedout` and `timeout`. Tried on the Pi 5 with a pretend cable: fault at once with each of them, none with another word.
- **19:44, demo A to Z with one command (Huy's wish):** `~/t demo` = look at AprilTag 0 from the dock, map, delivery, AprilTag 16 at the goal, back into the dock with tag 0. Only `day.py` changed, not the ROS workspace. Huy decided: tag 0 = dock, tag 16 = hand-over. The place of tag 0 is measured from the dock, so nobody has to hang it exactly. It counts only when the map agrees within 30 cm (F99). **Pretend robot:** two demos in a row PASS, 2 cm from the outline. Tag 0 moved by 60 cm: ignored, docked by the map. No tags: delivered, LOOK. **Real detector on the Pi 5, computed pictures:** both tags found at 0.7 to 3 m, at most 3 cm wrong, 57% of one of four cores at 30 pictures per second. **Not tried:** a real webcam on the robot.
- **Found on the way:** `camera_param.yaml` says `/dev/video2`, on the Pi a webcam gets another number. `day.py` now finds it by itself. `ros2 launch rmitbot_vision vision.launch.py` by hand would still use `/dev/video2`.
- **Lift, soft start (Huy's wish):** PWM from 0 to full in 0.5 s, tried on a copy of `main.cpp` with the pretend lift: also when it reverses, a stop is still at once, a trip takes about 0.25 s longer, so the time limit goes from 9 to 10 s. Huy types it. Harry could not flash the first version: a `;` behind the library name in the local `platformio.ini`.
- **19:55, demo after Gemini's review (two blind chats, prompts 42a and 42b):** the geometry is right, worked through with numbers. Repaired: a tag picture keeps its own time (before, an old one could count for 0.8 s), the limit against the map is 20 cm instead of 30 (a map turned by 5 deg would have pulled the robot 17 cm to the side at 2 m), the tag only counts when the robot is turned by less than 20 deg, five wrong pictures switch it off, tag 0 at most 2 m away, its place can be measured later when the map exists already, Ctrl+C cannot leave the camera running. Detector with one thread: 44% of one core instead of 57%.
- **Huy, 19:55:** no webcam tonight, webcam and tags on Saturday 2 Jan. No soft start of the lift tonight. Harry swapped the two pins of the limit switches (his `main` `99ba789`, 19:42).
- **20:12, own fault, found and repaired:** `3811e4c` (on GitHub and on the Pi from 20:00) had `self.send` twice in the class `Robot`: the function that drives, and the new sender for the tag. Every test that drives by itself (`directions`, `link` not, `kill`, all of `floor`) stopped with `'TransformBroadcaster' object is not callable`, before anything moved. Not noticed, because after the last change only `demo` and `map` were repeated, and those drive with the keyboard and Nav2. Nobody had started a test with it. Lesson: after every change of `day.py` one test of each group.
- **20:12, Huy's wish:** every test says at its start and end where to write on the test sheet (`SHEET: section 5, line "more 1"`), or that there is nothing to write.
- **20:20, Gemini (two blind chats, prompts 43a and 43b):** 43a followed 13 tests of `day.py` from the command to the result: nothing to repair before tonight. For later, all rare: a short dip of the voltage is missed when the Pi had one before (`pi_summary`), `turn` says PASS without a measured angle, `map` needs `odom` but does not wait for it, `power` reads its file while it is still written, `b.up` is not set back between two deliveries, Ctrl+C in the first microseconds of a test. 43b: the lines for the sheet did not say what must be measured **while** the test runs (stopwatch, photo at the hand-over), `demo` took a line that the next delivery used again, the line after `floor` was off the screen. Repaired.
- **Wi-Fi, first real drop caught by the watchdog (F101):** 19:04:55 to about 19:05:30, by `wifi_keep` alone. Whether anybody touched the laptop then is not known. At 20:10 two missing answers, it came back by itself.
- **In the VM, F86 again:** with several pretend robots at once ROS did not start for `kill`. Not seen on the Pi. Repeated alone with empty shared memory.
- **21:05, on the robot's supply (Huy answered `r`):** `~/t check` finds all three names (`2-1` esp32, `4-2` rplidar, `4-1` esp_lift), 4.95 to 4.96 V, no low voltage since the start of the Pi. One point left: automatic updates, on again after a restart.
- **Two ends of the Pi without a shutdown in its log:** 20:36:05, and 20:48:42, one second after a USB device was plugged into socket `4-1`. The same socket was used again at 20:54:25 without a restart. 20:48 was Huy, who switched the power off by hand (his answer), so no fault of the supply. 20:36 was not asked.
- **21:08 and 21:10, real robot, `order` FAIL twice (front right).** Recording: the front left wheel made one full turn (6.1 to 6.5 rad) in one go. The program asks for "about one turn" but goes on after 3 rad, half a turn, so the second half was counted for the question about the front right wheel. A fault of the test program, not repaired yet: it must wait until the wheel has really stopped. For tonight: turn until it says `right`, then stop. The front right wheel stayed at 0.0 in both runs, whether it was turned is not known. In `hand` (21:13) it did count (up to 1.4 rad/s), so its sensor gives something.
- **`~/t drive 0.5` was refused, as planned:** `order`, `directions` and `link` have not passed today. The robot stands on the floor.
- **21:22, `~/t keys` (Huy's wish): wheels and lift with one keyboard,** 0.1 m/s. Before `order`, `directions` and `link` have passed it asks for wheels in the air. The lift keys work only after both limit switches have been proven with a finger, motor power off. On the floor it drives only after `lowered`. Any other key stops everything. Tried with the pretend robot: in the air, on the floor, and with the motor power gone (it stops and names the wheels). Not run on the real robot yet, not shown to Gemini yet.
- **21:28, `~/t keys` shortened (Huy: too many questions):** one question instead of the finger test of the switches. The Pi stops the lift at the first word of any switch, also when they are swapped, and after 10 s without one. In miniterm (about 21:20) both `raised` and `lowered` had come from the real lift ESP32. The rule "wheels in the air until `order`, `directions`, `link` have passed" stays.
- **31 Dec, 22:20, recordings of the evening read:** the Pi had no power from 21:26:43 (no shutdown), so it had not lost the Wi-Fi. `~/t keys` ran from 21:25:52: tray at the bottom said `lowered`, the top switch `raised`, so both are the right way round. Motors on at 21:26:34, key `i` at 21:26:36, front right 0.09 and rear right 0.13 rad/s at the end of the recording, 21:26:37. The rest is lost. The thing 24 cm behind the robot in `lidar` was there only from about 21:23 to 21:24: not a part of the robot.
- **31 Dec, Huy:** he switched the power off at 21:26 himself. No fault of the supply.

### 31 Dec 2026, late evening, VM session: one command for the keyboard, `order` repaired
- **Idea (Huy: as in the lessons, only what is needed):** `ssh -X`, then `ros2 launch rmitbot_bringup rpi.launch.py keyboard:=true`. Two edits in `rpi.launch.py` and `twistmux.launch.py`, Huy types them. Tried by Claude on a scratch copy with the pretend ESP32 and a stand-in for `xterm`: at most 0.105 m/s after the limiter, one publisher on the wheel topic, wheels stop after the key is let go. Not tried through a real `ssh -X` window.
- **`setup_pi.sh`:** installs `xterm` and `xauth`, adds the short name `robot`, upgrades the ROS packages only when a ROS package is missing (before: whenever anything was missing), and its check no longer wants `"keyboard": "false"`. Changed pieces tried alone, whole script not run yet.
- **`day.py`, test `order` (problem 1 of the handover):** goes on only when all wheels have stood still for 2 s. `try_day.py`: the pretend person now grips each wheel twice. Old program: 3 of 4 correct wheels called wrong. New program: PASS, and FAIL with a wrongly wired robot. `slow`, `estop` and `keys` PASS after the change.

### 1 Jan 2027: first map and first deliveries of the real robot, then one screen for all tests
- **Real robot, 00:30 to 03:00:** `start`, `order`, `directions`, `link` (4 of 4, braking starts after 0.20 s, about 0.55 m/s2), `kill`, `lidar`, `map` (1 cm), `empty` (121 s, 4 cm at the goal, 4 cm at the dock) and `box` (132 s, 3 cm, 3 cm) PASS. `slow` FAIL: 0.32 m, straight, but the wheels turn unevenly at low speed. Numbers: `robot results/results 2027-01-01`. Not done: lift, people, nobadge, blocked, power.
- **Found:** the four mecanum wheels were on the wrong sides (rollers a diamond instead of an X), slides went the other way and turns were 2.5 to 2.8 times too large. In the air that looks right. Claude had put the floor tests for slide and turn off, that was wrong. New test `moves`: 30 cm forward, 30 cm left, a quarter turn, before anything else on the floor.
- **Found:** lidar and lift cable swapped at the Pi, start too close to a wall (0.30 m, Nav2 found no way home), goal saved at the start, zero bytes in `results.csv` after a power cut (a passed test was not counted).
- **Huy's wish: one pleasant page for all tests.** `~/t` starts `screen.py`, a page for phone and laptop: what is done, one action per card, a picture, drive buttons, live map, one STOP. `words.py` has every sentence, `screen.html` the look, `day.py` the tests, `screen.py` runs them. The code for the motors is unchanged. `~/t NAME` in a terminal still works, `~/t list` = the old overview.
- **New in the tests:** the page asks once per start of the Pi what is on the robot and whether something was changed. No change = passed tests stay passed. Gemini advised to let them run out as before, Claude decided otherwise because Huy does not want to repeat them. Before a delivery Nav2 must find a way there and a way home. The map refuses a start closer than 0.42 m to something and a goal at the start. Without the mast one tap replaces typing u, o, c, b.
- **Own fault, found while trying:** started from a background shell, STOP halted the robot but did not end the test (Ctrl+C was switched off for all children). Repaired, tried again: 1.0 s.
- **Tried with the pretend robot only, not yet on the real one:** all air tests, `moves`, `lidar`, `hand`, `slow`, `forward`, `turn`, `map`, `empty`, `box`, with and without mast, a wrong wheel, a wrong slide, a lidar turned round, drive letters that stop coming (wheels at zero after about 1 s).

### 1 Jan 2027, night: the page rewritten, and why the robot hesitates
- **Page (Huy: looks AI-made, then: talks like a person, then: only necessary text):** white work sheet with black lines instead of the dark cards. All sentences new, short and neutral (3066 words to about 2300), Gemini audit 46. Groups on the left fold, the map only shows when it is needed. Pretend robot: all air tests, `moves`, `lidar`, `map`, `empty`, `box`, `people`, `lift` PASS with the new sentences (final text: `map`, `box`, `people`, `lift`, `moves`, `lidar`, `forward`, `turn`). On the Pi as files, not pushed (backup of the old ones: `~/before_look`).
- **`turn` FAIL and two gaps in `forward` in one pretend run:** three robots, two simulations and the page on one VM at once. Repeated alone: PASS and LOOK, so not the sentences.
- **Hesitation: F102.** Cause measured on the two real recordings, change proposed to Huy, not in the robot.
- **Who did what (for the AI declaration):** Huy saw the problem in his films and asked. Claude read the recordings, found the cause, wrote the replay and the versions. Gemini criticised twice. Huy decides and types.

### 1 Jan 2027, late evening: main menu, locations, demo page
- **Huy's wishes:** a page for the demo like the other team's film, distance over time, which way is out and back, a metro line from top to bottom, icons, "run" instead of "start", pause and STOP told apart, a saved map with named locations and their AprilTags, one menu for everything, what the robot does at each moment (as in the Gazebo and RViz films), few choices, more space, Menu at the top left, soft transitions, "Locations" instead of "Stops".
- **New:** `menu.html` (one highlighted next step), `demo.html`, `demo.rviz` with `rviz.sh`. `day.py`: pause (0 m/s on the topic of the keyboard, `twist_mux` prefers it to Nav2), metres from the map, save and load the map through slam_toolbox, chosen tag. `rmit_ros2_ws` unchanged.
- **STOP** ends the run and the robot stays. **Pause** holds. **Return to start** gives up the delivery and drives home.
- **Pretend robot:** demo to "Ward B" 15.5 m and 0 cm off. Metres on the page 14.2, true 14.24. STOP at 0.5 m/s: standstill after 1.5 s. Pause of 36 s, then it went on. `map` PASS (1 cm), `people` PASS. Map loaded after a full restart. Loading 1 m and 30 deg wrong: 42 % of the points on walls, refused. 10 cm and 5 deg wrong: 100 %, accepted.
- **Own faults found while trying:** typed text lost after a refused tag number, robot jumped on the map in steps of up to 15.6 cm (now 1.4), times cut off on the phone, STOP pushed off the screen by a title of two lines.
- **Gemini (50 to 57, strict):** judged the demo page cluttered (55), so the graph at the end was taken out. Not followed: another word for "Run", a pale STOP, no metres on the line.
- **Who did what:** Huy decided what the pages show and corrected them about ten times. Claude wrote and tried them. Gemini criticised.
- **Own mistake on the Pi (22:10 to 22:20):** the pretend runs there said "path blocked" for no reason. Cause: the old workspace copy `~/pi_test_30dec/ws` was used, without `transform_tolerance: 1.0` of 30 Dec. Not RViz and not the page. Repeated with `~/ROS2/rmit_ros2_ws`, numbers below.
- **`day.py` listens to less during a delivery** (`rest()`, `hear()`: wheels, gyro, both odometries off, `record.py` still saves them): 57 % of one core of the Pi before, about 32 % after.
- **End screen:** closed drop-down "Statistics" (`stats()` in `day.py`, names in `words.STATS`). A tick only where a limit was agreed. No tick for the distance from the exact location: the map of the robot cannot prove it, only the tape.
- **Huy, same evening:** name "ExcelBot 2026C", explanation when the mouse is on the title, no state in the menu without a connection, paler grey for what cannot be clicked, simpler words.
- **Repeated on the Pi with a copy of tomorrow's workspace (only the port name differs), pretend robot:** two demos in a row, 76 s and 79 s, 13.8 m each, 0 aborts of Nav2 (12 with the old copy). Pi load 69 and 71 % average, 99 % at the peak, with the page open and the pretend robot on the same Pi.
- **Fault found on the Pi: "Load map" said 0 %.** The place that belongs to the newest lidar picture came late, so there was nothing to compare, and the program took that as 0 %. `load()` now asks for up to 15 s and says "nothing could be compared" if it never gets an answer. After the change: 100 % on the Pi.
- **Names:** the test "Mapping" is now "Make map", as in the menu.
- **Ring around the robot (Huy's idea):** the 0.35 m that `decide.py` keeps to somebody who walks (`GAP_WALKING`), at true size. Walls and things may be closer (0.12 m), so the ring may touch a door frame. It is not an area where it is safe to stand. Dashed and 2.5 px thick, as Huy wanted.
- **Gemini 59 (words, 40 changes taken), 60 (eye path, text sizes):** taken: clock and old track go after a run, arrival time not larger than the state line, no jump on Pause, arrowheads at the locations, times in line with the buttons. Not taken: "Return to start" in red (red is STOP and faults), paler reason text in the locked menu lines (it says why the line is locked).
- Regression with the final words, pretend robot: map, people PASS. Before it with the changed `day.py`: map, people, nobadge PASS.
- **Gemini 61 (ring and last changes):** ring OK. Two real faults found and fixed: the old track stayed under "Choose a location" after a stopped run (checked with a STOP of the pretend robot), and the scale was too small on fine screens. "Statistics" now starts on the left edge of the column (Huy), measured equal to title and buttons.
- **Pushed 22:35 as `71f485f`** (Huy's yes). The Pi pulled it: its 8 files copied by hand were the same as the pushed ones, copies in `~/before_pull_1jan` there. Robot code not changed, no new build needed. `lesson5_ws` `display.rviz`: only window layout, saved by RViz on 21 Dec. Copy kept outside the repo, committed version back.

### 1 Jan 2027, 22:40 to 23:00: sizes that follow the window, new description
- **Huy:** the page is too big, 60 % zoom needed. Cause: the VM runs 2238 x 1231 at scale 2, Firefox has about 1063 x 543 left, the page was made for 1440 x 810 with fixed sizes.
- **Now:** all sizes in `menu.html`, `demo.html`, `screen.html` are in `rem`, one factor from width and height of the window (`html{font-size:...}`), signs on the map too. Floors: higher on coarse screens and for fingers, phones fixed. Assumption: what Huy called normal at 60 % is the right size.
- **Checked:** 1063 x 543 (live run: nothing wider than its box, STOP inside the window), 1920 x 1080, 1440 x 810, 375 x 812. One demo with the pretend robot complete.
- **Description under the title:** Huy wanted all questions of a reader answered, short. Gemini 62 listed 12 questions. In the box: what, why, driving, wheels, safety, what is still being tested. Left out: speed, accuracy, size. Not taken: Gemini's label "Goal" (on the demo page that is the place).
- **Own mistake, found before it was shown to anybody:** my text, and the facts I gave Gemini, said the red button works. It was **never tested on the real robot** (no `estop` in `results.csv`, the runs of last night had no button). Now in the line "Still testing". Proven instead: brakes when the commands end (`link` 4 of 4, `kill`).
- **Box on top of the menu:** first dark on dark, not seen as a layer (Huy). Now white, dark edge, shadow, menu pale behind it. Rows 16 px apart and columns 40 px at full size (Huy). No line between the columns: the gap and the grey names already separate them.
- **Who did what tonight (for the AI declaration):** Huy decided what the pages show and how they look, and corrected them many times. Claude wrote, tried and documented them. Gemini criticised (rounds 50 to 62). No real motor has run with these pages.
- **Pushed as `14f2f3a`, pulled on the Pi.** Own mistake there: my stop command for the page server also ended its own line, so the page was off for about a minute. Started again and checked.
- **Found by Huy on the Pi: no "Menu" at the question "No webcam found".** The page hid the link from the moment of "Run", also at a question before anything had begun. Now: at such a question "Menu" works and cancels the test (`leave()` in `screen.py`, same as STOP once). While a test runs it is grey instead of gone, because leaving would take STOP off the screen. `Run.begin()` in `day.py` says when a test has begun. The question now has "Check again" (looks for the webcam once more) and "Continue without webcam". My first new text was worse than the old one (Gemini 63): it said "check the cable", but nothing checked again. Huy had asked for this check. Gemini 64: better, green button and the word AprilTags changed after it.
- **Tried with the pretend robot without a webcam:** question, "Menu", first page, no "Test stopped" left behind. During `load`: grey, a click does nothing.
- **All words of the app checked (Huy's wish), with Gemini 65 to 67.** About 35 old sentences stood in `day.py` itself, long and with capitals. They are cards in `words.py` now: title, one action per line, a button that says what it does. In the other texts Gemini wanted to change about 12 %. Every change was checked against the code. Not taken, for example: "do not unplug the power cable" (it misread "opening the cable") and "turn off the motor power" alone at a sensor fault (the robot would jump, F104). Gemini then compared old with new and found steps that my shorter texts had lost, among them the power check before the 1 kg goes into the tray. Those are back.
- **Checked:** all cards fill in with and without the red button. All 97 cards fit at 1063x543 and 375x812. Pretend robot: `moves`, `turn`, `load` PASS with the new words (a first `load` said "Not passed", 52 %, because the two tests before had moved the robot. From the start position: 100 %).
- **Measurements (Huy: "I no longer see it here", "not very clear").** Typing was broken (F105). Besides: every test now says "To measure: ..." before "Run". Each measurement has a picture with a line from where to where. The distance at the goal has a field while the robot stands there, and it is filled in when it is asked at the end. `drive` asks for the stopping distance (optional).
- **Driving with the keyboard is there:** "Manual driving", "Additional tests". Arrows, A and D, space = STOP. Checked: six directions, stops at release.
- **Are all tests necessary? Gemini 68:** 7 of 32 can go (`moves`, `hand`, `slow`, `square`, `still`, `power`, `early`). Claude's check: `moves` must stay, it found the wheels on the wrong side on 1 Jan. Huy agreed. The page has the groups Safety, Accuracy, Map and deliveries, AprilTags and demo, After wheel change, Optional. The six hidden tests still run in a terminal (`~/t square`). `moves` moves up into Safety, before `estop`, after "Reset all tests". After a restart with a saved map, "Load map" is next, not "Make map". Still by hand: room length and narrowest corridor with the tape.

## 2 Jan 2027, morning: face and voice, no red button any more
- **Page `/face`** for a monitor on the robot: face, spoken sentence, same words as text. 17 kinds of sentences, 62 files, Kokoro `af_heart`, recorded on the laptop with `make_voice.py`. Guide: `instructions/face_and_voice.md`.
- **Checked with the pretend robot:** one whole delivery with a person who walks across (PASS, 74 s), every step spoken once, both givings-way spoken, STOP in the middle, server gone = grey dots, silent. Not on the real robot.
- **Huy decided: no red button and no relay, only the main switch.** Every text of the pages says switch now. `tray` and `estop` are off the page, because the switch can turn the Pi off in the middle of them. So nobody has tested how the robot stops when the power is cut while it drives, or if a raised tray sinks.
- **Who did what (AI declaration):** Huy chose the style of the face from pictures and rejected two versions, asked for the sentence with the sides, and decided on the switch. Claude wrote page, sentences and recorder. Gemini gave ideas (69), critique of face and sentences (70) and calm faces (71). Its claim that a face needs no mouth was wrong after reading the study it named.
- **Later the same day, `face.py`:** the face for a monitor at the Pi, without browser and desktop, started with `~/t face`. Huy chose it after a comparison with Chromium (Gemini 72 recommended it too). Claude wrote it. First version 52% of one core: clearing the picture with numpy took 13.8 ms, with cv2 2.2 ms, now 27%. Also fixed before the first use: after unplugging, the program kept the screen and could not start again. Tested on the Pi without a monitor and without sound.
- **Photos in the tests `camera` and `demo` (Huy's wish):** one picture of the webcam at the moments that count, `photo_*.jpg` in the folder of the run, 11 to 88 KB each at 640 x 480. Goal: tag seen or not seen. Dock: tag used, ignored (it disagrees with the map) or not seen. `camera`: when the distance is measured. No video. Checked on the laptop with the real webcam, `usb_cam` and `apriltag_ros`, the places of the tags pretended: three cases, the right photos each time. Repeated after the change below with artificial pictures, because the webcam was unplugged. Not with the webcam on the Pi yet.
- **Live webcam picture on the demo page (Huy's wish, also that it takes the corner with the least map under it).** Cost on the Pi with artificial pictures, 30 per second, robot programs off: this program goes from 4% to 13% of one core, 2.5 pictures per second arrive, the thread that hears the lidar is at most 1 ms late. Not measured: `usb_cam` and `apriltag_ros` themselves, and all of it while the robot navigates. Page checked with a stand-in picture on a wide screen and at phone size: right corner, no jumping, gone after the end.
- **Who did what (AI declaration):** Huy had the idea and chose the corner rule. Claude wrote it. Gemini (73) criticised the first version. Taken: picture work in its own thread, one lock for all messages (F108), the page does not wait for the picture, one subscription instead of a new one each time, picture cleared at the end. Not taken: its crash at an early stop (the function only starts after a step exists), and "no-store is missing" (it was there).
- **Webcam calibrated (Huy saw that it was off).** The robot still had the past team's file (F54). Three rounds: paper in the hand 453 +- 16, paper loose on the table 506, **taped flat 464.0 +- 0.5** like on 24 Dec. `apriltag_ros` reads only `projection_matrix`, so in our file it equals `camera_matrix`. `results/webcam_2027-01-02/`. `webcam_check.py` can also use a webcam that is plugged into the Pi (`--dev ssh:pi`). Open: proof with tag 16 and a tape measure. Huy took the pictures, Claude calculated.

- **`forward` on the real robot, both runs stopped (F109).** Claude read the recordings: one stop too strict (limit changed in `day.py`, replayed), one real (front left wheel blocked, rear left at 77 %). `lift` FAIL: no "raised" within 12 s, creaking.
