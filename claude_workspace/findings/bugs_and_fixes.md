# Bugs found and how they were fixed (with evidence)

One entry per problem: symptom, how it was found, root cause, fix, evidence (a file in this folder or a commit).
Newest at the bottom. Short ids (G1, G9, ...) match the gotchas in `../../CLAUDE.md` section 5.

---

## 20 Dec 2026, school Mint PC (first real runs of the scripts)

### F1. apriltag_ros does not build: OpenCV 5 moved `solvePnP` (setup, nosudo route)
- **Symptom:** `setup_ros2_ubuntu.sh` failed building apriltag_ros from source: `calib3d` not found / `cv::solvePnP` undefined.
- **Cause:** RoboStack ships OpenCV 5.0, where `calib3d` was split; `solvePnP` now lives in the `geometry` module. The
  upstream package also builds with `-Werror`, so new deprecation warnings stop the build.
- **Fix (in the setup script, commit `ac741c2`):** sed apriltag_ros to `COMPONENTS core geometry`, `opencv_geometry`,
  `<opencv2/geometry.hpp>`, drop `-Werror`. Built into `~/ros2_env/apriltag_ws`; `ldd` clean.

### F2. The setup run used an old copy of the script (the F1 fix "did not work")
- **Symptom:** the 14:20 setup run failed the same way after F1 was fixed.
- **Cause:** the script built apriltag *before* it pulled the repo, so it ran the stale local copy.
- **Fix:** self-update block at the top of `setup_ros2_ubuntu.sh`: fetch (30 s timeout); if behind and the tree is
  clean, `merge --ff-only` and re-`exec` itself; uncommitted edits or a failed merge stop with instructions; offline
  only warns; `SKIP_SELF_UPDATE=1` skips. Tested in throw-away git repos (behind+clean, up to date, behind+dirty,
  skip flag, offline): all behaved as intended (`../methods/testing_methods.md`, "Self-update test").

### F3. Mass printed as "8,00 kg": locale (`LC_NUMERIC=vi_VN`)
- **Cause:** with a Vietnamese numeric locale, awk/mawk read "6.438" as 6 (comma decimal separator).
- **Fix:** `export LC_NUMERIC=C` at the top of `test_ros2_packages.sh` (after `set -uo pipefail`).

### F4 (= G10). `--sim 2`: "controllers not active after 2 minutes"; ros_gz_bridge and gz_ros2_control do not load
- **Symptom:** `libabsl_hash.so.2605.0.0` not found in the launch log.
- **Cause:** an extra-package install (the apriltag attempt at 12:38) let the micromamba solver *upgrade* libabseil
  20260526 -> 20260817. Naming the core list prevents removals, not upgrades.
- **Fix:** reinstall the core list plus `libabseil=20260526.0` (41 packages changed, none removed; an `ldd` scan of the
  whole env found no missing libraries); rebuilt apriltag; extras now install with `--freeze-installed`.

### F5 (= G9). Robot cannot strafe in Gazebo; `/odom` and Gazebo disagree (0.73 m, 0.465 rad)
- **Symptom:** in `--sim 2`, odometry vs Gazebo true pose differed after driving.
- **How found:** `experiments/odom_vs_gazebo/odomcheck.sh` drives forward, strafe, turn, back in an isolated sim and
  prints `/odom` and the Gazebo pose after each move.
  - `result_2_named_wheel_collisions_BAD.txt`: strafe 0.3 m/s -> odom y 0.793, Gazebo y 0.000; turn -> odom 1.347 rad,
    Gazebo 1.815 rad (35 % too fast).
  - `result_3_unnamed_wheel_collisions_GOOD.txt`: same moves, odom = Gazebo within 1.5 cm and 0.005 rad.
  - (`result_1_stale_sim_ignore.txt` is a first attempt that hit a leftover sim; ignore.)
- **Cause:** `rmitbot_gazebo.xacro` sets the mecanum friction (`mu2 0`, `fdir1`) with `<gazebo reference="..._wheel"><collision>`.
  That block merges only into a collision with the *default* name. Duy's platform names it `<collision name="wheel">`,
  so `gz sdf -p` silently drops the friction (no `fdir1` in the SDF): the wheels grip in every direction.
- **Fix:** Huy changed the four wheel collisions to unnamed `<collision>` in lesson 2 (verified by `--sim 2`: 0.012 m,
  0.002 rad). The offline test now checks `gz sdf -p <urdf> | grep -c '<fdir1'` >= 4 for lessons 1-6.
  **Still to cascade** to the other 11 workspaces (all have `<collision name="wheel">` x4).

### F6. Leftover simulators after a test
- **Cause:** `setsid` from an agent shell with job control forks, so `kill -- -PGID` misses the children.
- **Fix:** kill by an environment marker: every test sim gets a unique `GZ_PARTITION`; kill each PID whose
  `/proc/<pid>/environ` contains it (`../methods/testing_methods.md`). The test script uses process groups (works from a
  normal terminal); the marker method is for agent shells.

### F7. `tip_test: command not found`
- **Cause:** bash runs top to bottom; the `(( TIP_MODE )) && tip_test` call came before the function definition.
- **Fix:** moved the call below the definitions.

### F8. Tipping test needed ~2x the hand-calculated force (28 N vs 13.6 N)
The longest debug of the day. Steps, each with its script in `experiments/`:
1. **Is the force applied fully, and where?** `wrench_calibration/cal.py` in a zero-gravity world with a free 2 kg box
   (`world_tail.xml`): one persistent 2 N for 1 s moved it 0.5 m (= full force, F = m a). `calt.py` with a 0.1 N m
   torque gave 28.6 deg in 1 s (= full torque). The plugin applies the force **at the link origin**, not at the CoM,
   so the tipping script adds the torque r x F to move it to the tray point. Persistent wrenches **add up** until cleared.
2. **Is it the push height?** `tipping_debug/tq.py`: pure torque on `rmitbot::base_footprint` (SDF lumps `base_link`
   into `base_footprint`, so that is the link name), lift 0, ramp +0.5 N m every 0.4 s: tipped at **22.5 N m**, hand
   calculation m g d = 10.895 x 9.81 x 0.124 = 13.3 N m. Still 1.7x, so not a height problem.
   `gz_model_links_payload1kg.txt` (`gz model -m rmitbot -l`) confirmed Gazebo loaded the URDF masses and CoMs.
3. **Is it the wheel controllers?** `tq2.py` with ros2_control removed (free wheels): 38 N m. Worse, not better.
4. **Is it the method?** Same `tq2.py` on a plain 10 kg box (`box_world_tail.xml`, 0.24 x 0.3 x 0.1): 45 N m vs
   theory 10 x 9.81 x 0.12 = 11.8 N m. **The method was wrong.**
5. **Cause:** each step sent `clear` and a new `persistent` wrench at the same moment. When both reach Gazebo in one
   step it can apply the clear last, so the push is dropped for that step (or for good). `tq3.py` (only add +0.5 N m
   increments, never clear while pushing): box tips at **12.0 N m vs 11.8**.
6. **Fix in `test_ros2_packages.sh` (tip.py):** `add()` only adds; `clear()` only on release; the ramp adds +1 N every
   0.5 s. Also: a push is released as soon as the tilt passes 2 deg (as a person would), and a payload run stops if the
   robot has fallen (tilt > 10 deg after release).
- **Result after the fix:** Gazebo tips at 14 / 15 / 18 N vs hand 11.9 / 13.6 / 15.9 N (payload 0.001 / 1 / 2.5 kg):
  10-20 % above the hand calculation. `../results/tipping_2026-12-20/`.

### F9. Pushed robot slides in Gazebo while `/odom` says it stands still (open)
- In the tipping runs, a 15 N sideways push at the tray moved the parked robot ~0.5 m (Gazebo true pose) while `/odom`
  stayed at 0: the wheels held still and the robot slid on the rollers.
- Likely cause: the Gazebo mecanum model (sphere wheels, friction only along `fdir1`, `mu2 = 0`) lets the robot slide in
  the zero-friction directions; real locked mecanum wheels resist sideways pushes better. Not investigated further.
- Effect: the push results are a bit optimistic in y (sliding absorbs some of the push). The x results (the weak
  direction) are less affected. Mention it as a simulation limit in the report.

### F10. A sudden 15 N push makes the robot rock ±3 deg (expected, not a bug)
- `results/tipping_2026-12-20/payload_1.0kg/tipping.png`: after each step push the pitch rocks ±3 deg and settles in
  ~10 s, even in directions where 15 N is below the static limit. A step load gives up to 2x the static response
  (dynamic overshoot), and the contacts are slightly soft. The slow ramp is the quasi-static number to compare with the
  real push test (U18).

### F11. Xbox lift "kept moving ~21 mm after release": a test bug (resolved 20 Dec 16:44)
- Scratch `--sim 2` with the draft node: after release the lift went 0.104 -> 0.125 m.
- Cause: the test read the height right after the LB+Y publisher ended, *before* it published the release. Starting
  `ros2 topic pub` takes ~1 s, and until the release arrives the last message (LB+Y held) still counts, so the lift kept
  rising at 22.5 mm/s (~1 s x 22.5 mm/s = the 21 mm). The node itself was right.
- Fix in `test_ros2_packages.sh`: publish the release first, then read. Re-run: stops with 0.0000 m after release; all
  lesson 2 live checks pass with the draft node (`results/lesson2_measurements_2026-12-20_1644_scratch_with_xbox_lift/`).

### F12. Huy's step A edits: two bugs that stop the robot loading (fixed 21 Dec 2026)
- `rmitbot.urdf.xacro`: `<xacro:arg name="payload_mass" value="0.001"/>`. `xacro:arg` takes `default=`, not `value=`
  (`value=` belongs to `xacro:property`). xacro stops with `xacro:arg: missing attribute 'default'`, so every launch
  that reads the model fails. Fix: `default="0.001"`.
- `controller.launch.py`: `Command(['xacro', urdf_path, ...])`. `Command` joins its pieces with **no** spaces, so the
  shell got `xacro/home/huy/.../rmitbot.urdf.xacro` (no such command) and `/robot_description` would be empty: no
  model in RViz, nothing to spawn in Gazebo. Fix: `'xacro '` with the trailing space. The old `robot_description = ...`
  line above it was left in too (overwritten at once, so harmless); removed.
- Also missing: `CMakeLists.txt` already listed `scripts/rmitbot_teleop_joy_lift.py` but the file had not been copied,
  so `colcon build` would fail at install. Claude added the node, its launch entry and the yaml block (steps B, C).

### F13. `gz` fails inside the test in a half-set-up shell (fixed 21 Dec 2026)
- On a fresh VM (`huy-vm`) the offline test said "Mecanum wheel friction missing (fdir1 on 0 of 4)" and "Tool missing:
  gz", but `gz sdf -p` by hand gave fdir1 on all 4 wheels. Inside the test `gz` printed
  "I cannot find any available 'gz' command ... set GZ_CONFIG_PATH".
- Cause: `activate_ros` skipped sourcing `/opt/ros/jazzy/setup.bash` whenever `ros2` was already on PATH. The agent
  shell had PATH but not `GZ_CONFIG_PATH` (a normal terminal that sources ~/.bashrc has both).
- Fix: skip only when `GZ_CONFIG_PATH` is set too (or there is no /opt/ros, i.e. the RoboStack route).

### F14. "No odom -> base_footprint" and "No map -> odom" in `--sim 3`..`6`: a test bug (fixed 22 Dec 2026)
- First `--sim 3 4 5 6` run (22 Dec, school PC): every EKF lesson said "No odom -> base_footprint transform", lessons
  4-6 also "No map -> odom", although `/odom_ekf` and `/map` were published (SLAM cannot build a map without both).
- Reproduced headless (`experiments/tf_check/run_lesson3_headless.sh`): `tf2_echo odom base_footprint` prints the
  transform. Against the same running sim, the test's line `timeout -s INT 8 ... tf2_echo ... | grep -q Translation`
  returned false, the new one true.
- Cause: the script runs with `set -o pipefail`. tf2_echo never exits by itself, so it always ends by `timeout` (or
  SIGPIPE after `grep -q` matched): a non-zero status that pipefail makes the result of the whole pipeline.
- Fix: `tf_seen()` reads tf2_echo's output into a variable, then greps it. The Nav2 goal check now keeps the
  `send_goal` output the same way and prints the final status when it fails.
- Robot code: nothing wrong. Lesson 3's EKF publishes `odom -> base_footprint` (`publish_tf: true`).

### F15. Lessons 4-6 drive test hit the ed3_room wall (fixed in the test 22 Dec 2026)
- `--sim 4` / `--sim 5`: "Odometry and Gazebo disagree after driving (0.093 m, 0.193 rad)"; lesson 6 passed only
  narrowly (0.089 m, 0.149 rad, limit 0.15). Lessons 2-3 (empty world) agree within 0.011 m.
- Cause: `ed3_room.sdf` (default world in lessons 4-6 since 17 Dec) has `wall_mid` at x = 1 m, 0.1 m thick, so its
  face is 0.95 m in front of the spawn point. The test drives 0.8 m forward and the bumper is ~0.17 m ahead of the
  centre: the robot touches the wall, the wheels keep turning, odometry runs on and the robot twists.
- Fix (test only): in ed3_room the drive check goes 0.8 m **backward** (free space to the bed at x = -2.6 m).
  Robot code unchanged. Same trap for anyone driving by hand: from the spawn point, the wall is less than 1 m ahead.
- The same run's "Nav2 did not reach a goal at the start point" (lessons 5, 6) had the same cause: after the fix,
  `--sim 4 5` and `--sim 6` pass everything, odom = Gazebo 0.016 m / 0.003 rad, Nav2 goal SUCCEEDED.

### F16. Wheel odometry drifts 0.74 deg per turn in place; the EKF removes it (measurement, 22 Dec 2026)
- `--path 3` (new): 10 turns at 1 rad/s (1 rad/s^2 ramp = the controller's angular limiter). `/odom` says 3599.95 deg
  (exactly the command), Gazebo turned 3592.54 deg: **7.41 deg** short (0.21 %, 0.74 deg per turn). The wheels slip
  a little in rotation; odometry cannot see slip. `/odom_ekf` ends **0.00 deg** off: it takes yaw from the IMU.
- On the four WP1 paths (no or one slow turn) wheels and EKF are equally good (<= 22 mm, <= 0.74 deg).
- Caveat for the report: the Gazebo IMU has gyro and accelerometer noise but its orientation is ground truth with
  no drift, so the sim shows the best case for the EKF. A real ICM-20948 without a magnetometer drifts in yaw too
  (lesson 8): repeat the 10-turn test on the robot with a tape mark on the floor.
- The ±1 deg ripple in the plot is timing skew between `/odom`, `/odom_ekf` (30 Hz) and the Gazebo pose at 57 deg/s,
  not noise in the estimate. Results: `results/paths_2026-12-22_lesson3_ekf/` (paths.png, spin.csv).

### F17. Lesson 6 AprilTag is behind the ed3_room wall (open, 22 Dec 2026)
- `--sim 6`: "AprilTag not seen from the start point". The tag model is at x = 3.8 m (`model.sdf` `<pose>`). Since
  17 Dec the world is `ed3_room.sdf`, whose `wall_mid` at x = 1 m (y -3 to 2) stands between the spawn point and the tag.
  In the course's `room_8x8.world` there is no such wall. Fix (Huy's choice): move the tag in front of the wall, or drive
  through the 1 m gap before looking. The live test only skips this check, so it does not fail.

### F18. Commented-out code removed from every lesson workspace (22 Dec 2026)
- Huy: "clean up all commented code ... for all lesson ws". Tool: `experiments/cascade/clean_commented_code.py` (dry run
  prints the diff; `--write` applies). 151 files in lessons 1-10 and `rmit_ros2_ws`, 647 lines removed. Not `ed3_lab_ws` (Duy's).
- Rules: code in a comment is deleted (git has it). Prose stays (licence text and bullet notes included; the first dry
  run would have deleted those, so the classifier was tightened before writing). Switches became one [NOTE]:
  Xbox vs keyboard, nodes that run on the Pi (L8-3, L9-2), `/dev/ttyUSB0` vs `/dev/esp32` (L8-2), the course world,
  lesson 7's IMU calls, the EKF's 15-value legend. `rplidar_ros` became a real `exec_depend` in lessons 9, 10 and
  `rmit_ros2_ws` (they drive the real lidar) and was dropped in lessons 4-6.
- Checked: every .py / .yaml / .xml / .xacro / .sdf parses; `rmitbot_firmware` builds in lessons 7-10 and rmit; offline
  test unchanged (only the old L8-1). The PlatformIO firmware copies in lessons 7-10 were only reviewed by diff
  (commented debug prints, an old PID line, an empty `while (1)` block).
- Left on purpose: stray copy files with spaces in the name (`nav2_params copy.yaml`, `room_8x8 copy.sdf`): deleting
  tracked files is not allowed without Huy.

### F19. PlatformIO in VS Code fails to install on the school PC (fixed in the setup script, run on the school PC 22 Dec 2026)
- Huy: the PlatformIO IDE extension stopped with a pip traceback from `~/ros2_env/envs/jazzy/lib/python3.12/site-packages/pip`.
  VS Code log: "Failed to install PlatformIO IDE", plus network errors from the extension's downloader.
- What was left: `~/.platformio/penv` made by `/opt/python-envs/ml/bin/python3 -m venv` (a school Python first in PATH),
  with no `bin/python`, `bin/pip` or `bin/pio`; then the ROS conda env's pip ran instead and failed.
- Cause: `setup_ros2_ubuntu.sh` installed only the extension; the extension builds PlatformIO Core on first start with
  whatever `python3` it finds first.
- Fix (section 5 of the setup script): before VS Code opens a PlatformIO project, install Core in `~/.platformio/penv`
  (where the extension looks) with PlatformIO's own installer `get-platformio.py`, run by `/usr/bin/python3 -I` with
  conda and the school Python removed from the environment. Fallback: a plain venv + `pip install platformio`. A broken
  penv is moved aside as `.broken-<date>`, never deleted. Log: `~/ros2_setup_platformio.log`. `pio` is added to the
  end of PATH in the `~/.bashrc` block (never in front of the ROS Python). apt route: also `python3-venv` if missing and
  PlatformIO's udev rule (`99-platformio-udev.rules`) for uploading. `test --env` checks that `pio` works.
- Checked on the school PC: the step alone, from no penv, installed PlatformIO Core 6.2.0 with get-platformio.py.
  Not yet checked: VS Code reopening a `platformio.ini` folder (it should find Core and install nothing), a first ESP32 build.
- Still true afterwards: building works without sudo, flashing needs read/write on `/dev/ttyUSB0` (group `dialout`,
  needs sudo). On the school PC, flash from huy-vm or the Pi.

### F20. Keyboard teleop window does not open from a VS Code terminal (fixed in the setup script 22 Dec 2026)
- `ros2 launch rmitbot_bringup rmitbot.launch.py` (lesson 3, school PC): `[xterm-5] # Error creating terminal: Failed to get
  screen from object path /org/gnome/Terminal/screen/...`, then the xterm process "finished cleanly": no keyboard window.
- Cause: the nosudo `xterm` stand-in (`~/ros2_env/extra/xterm`, written by `setup_ros2_ubuntu.sh`) runs `gnome-terminal`.
  VS Code was opened from a GNOME Terminal window, so its terminals inherit `GNOME_TERMINAL_SCREEN` naming that window;
  once it is closed, gnome-terminal asks for a screen that no longer exists.
- Fix: the stand-in unsets `GNOME_TERMINAL_SCREEN` and `GNOME_TERMINAL_SERVICE` before exporting the environment and
  starting gnome-terminal (setup script and the installed copy). Not yet confirmed by a relaunch.
- Meanwhile: run the keyboard node in a terminal of its own (`ros2 run rmitbot_controller rmitbot_teleop_keyboard.py
  --ros-args -p use_sim_time:=true -p stamped:=true`).

### F21. Gazebo window empty in lessons 1-3 and 7-10 on the school PC (fixed 22 Dec 2026)
- Lesson 3 launch: Gazebo opens, the entity tree lists `rmitbot`, but the 3D view stays blank. Log: `Failed to load plugin
  [gz-rendering-ogre] : couldn't find shared library ... In conda-forge, the ogre (Ogre 1.x) render engine is packaged separately`.
- Cause: the course's `gazebo.launch.py` in lessons 1-3 and 7-10 passes `--render-engine ogre` (Ogre 1). The RoboStack
  environment had only the `ogre2` plugin. Lessons 4-6 do not force an engine (default ogre2), so they showed fine.
- Fix (no lesson change): `micromamba install --freeze-installed gz-rendering8-ogre` (2 packages, nothing else changed;
  dry run first), and the setup script now installs it as an extra. The apt route (VM, Pi) ships Ogre 1 with Gazebo.

### F22. "Shaking" when strafing with the keyboard = the controller's timeout stop skips the ramp (found 22 Dec 2026; fix in lesson 3 steps F, Huy edits)
- Huy: with `u o m >` and the Shift (strafe) keys the base shakes; guessed the 0.5 m/s^2 ramp is too steep.
- Measured (`experiments/strafe_shake/run_shake.sh`, lesson 3 headless, 0.5 m/s, results `results/strafe_shake_2026-12-22/`):
  - With commands sent continuously, there is no shaking. Speeding up, steady speed and braking on a zero command all stay
    at IMU noise (0.0003 rad/s roll/pitch rate). The ramp works on x and y, and odom = Gazebo within 1 cm.
  - When messages simply stop (a released key: the keyboard node sends only on key presses), `mecanum_drive_controller`
    hits `reference_timeout: 1.0` and sets the wheels to zero **without the rate limiter**. Peak deceleration: 8.5 (forward),
    11.9 (strafe), 23.0 (diagonal), 8.3 m/s^2 (arc), against the 0.5 limit (ASM1 DI5) and the ~4.6 m/s^2 tipping estimate.
    Body rocking peaks at 0.36-0.48 rad/s; wheels skid (odom 27 cm off after the arc stop).
- So a gentler ramp would not help.
- Fix options:
  1. **Keyboard node:** like ROS 1 `teleop_twist_keyboard`'s `repeat_rate` / `key_timeout`. Re-send the last command at
     ~20 Hz, and send a zero command when no key arrives for ~0.6 s (longer than the keyboard's auto-repeat delay), so the
     stop goes through the ramp.
  2. **Real robot, same lesson:** a lost link must also stop on a ramp. The firmware watchdog (U6, 200 ms) should
     decelerate at the tipping-safe rate, not cut to zero.
  - Nav2 and the Xbox node publish continuously (and send zero on release), so they do not hit this. It is the keyboard,
    and any dropped link.
- Fix tested on a scratch copy (`experiments/strafe_shake/test_key_release.sh`, key U held 3 s through a pseudo-terminal
  with Mint's 0.5 s / 33 Hz auto-repeat). Current node: no command until it was closed, peak 11.9 m/s^2. Fixed node:
  zero after 0.67 s, peak 0.07 m/s^2, rocking at noise. Edits for Huy: `instructions/lesson3_steps_for_huy.md` step F.

## F23: RViz in lesson 3 listens to `/odom_efk` (22 Dec 2026)
- The EKF Odometry display in `lesson3_ws/.../display.rviz` has a wrong name, there since the first commit; the topic is `/odom_ekf`.
  RViz shows no error for a topic nobody publishes, it just draws nothing.
- Same effect in lessons 8, 9, 10 and `ed3_lab_ws`: RViz reads `/odometry/filtered` (lesson 8 also
  `/mecanum_drive_controller/odometry`), but the launch files rename these to `/odom_ekf` and `/odom`.
- Found when the offline test got a check of the RViz odometry topics. The test now checks every lesson
  that draws odometry, against the names in its own launch files. Huy fixes them: `lesson3_steps_for_huy.md` step G.

## F24: "built" did not mean "built from today's code" (22 Dec 2026)
- `--sim 2` failed on the school PC: `teleopjoy.launch.py` could not find `rmitbot_teleop_joy_lift.py`. The code came with a
  `git pull` on 22 Dec, but the workspace was last built on 20 Dec, before that script was in `CMakeLists.txt`. Six workspaces
  were outdated this way (1, 2, 4, 5, 6, `ed3_lab_ws`); the test called them all "built".
- Fix: rebuilt; the test now flags a workspace whose `CMakeLists.txt`, `package.xml`, `.cpp` or `.hpp` is newer than its build.
  Rule: after a `git pull`, rebuild (`run_colcon.bash --lesson N`) if one of those changed.

## F25: letting go of a turning key kept the robot turning (22 Dec 2026)
- In the key-release branch (F22 fix, lesson 3) `th = 0.0` was missing next to `x`, `y`, `z`. On release the node then sent
  "no translation, same turn rate", and since `th` stayed non-zero it re-sent that every 0.7 s, so the controller's 1.0 s
  timeout never fired: the robot would turn until another key was pressed.
- The live test missed it, because it only released `,` (backward). It now also holds `j` (turn left), lets go, and checks
  that the turn stops. Fixed before the cascade.

## F26: gyro bias and rounding in the ESP32 firmware (22 Dec 2026, read from the code, not run)
- **Course firmware (lesson 8):** `MySerial.cpp` prints the IMU values with `Serial.print(x)`, which rounds to 2 decimals. Gyro steps
  are then 0.01 rad/s (0.57 deg/s, five times a 0.002 rad/s bias) and the quaternion steps are about 1.1 deg of yaw.
  `IMUCalibrate()` averages 100 reads without checking that a new sample arrived, so zeros and repeats count too and the bias is wrong.
- **Harry's firmware (the one for the robot):** prints 6 decimals, so no rounding problem, but it has no bias correction at all.
- Both send the chip's own yaw (DMP quaternion); subtracting a gyro bias in the ESP32 does not change that one.
- To do: checklist L8-6 step 4.

## F27: `No executable found` when starting the real lidar on the VM (22 Dec 2026)
- `lidar_check.sh` and `map_with_lidar.sh` started `rplidar_node`. The RoboStack package on the school PC has `rplidar_node` and
  `rplidar_composition`, but the apt package on `huy-vm` has no `rplidar_node`. The lesson launch files were right all along
  (`rplidar_composition`). The first version of the check hid this: it waited for scans for 4 min instead of showing the driver's message.
- Fix: use the name that is installed; stop at once when the driver does not report a serial number.

## F28: Nav2 stands still at a corner (lesson 5, 22 Dec 2026)
- **Seen:** on the way around the wall end the robot stopped for up to a minute ("Failed to make progress"), with the position right to 2 cm.
- **Cause:** DWB `sim_time: .4`. From standstill at 0.5 m/s^2 the robot moves 4 cm in 0.4 s, less than one 5 cm cell, so standing still can score best.
  Raising only the costmap and turning values did not help (runs tC1, tC2 stalled too); adding `sim_time: 1.0` did.
- **Also found:** `BaseObstacle` scale 0 (no obstacle check in the path follower), local inflation 0.2 m below the robot radius 0.3 m, turning
  acceleration 3.0 against the 1.0 limiter, global path close to walls.
- **Fix:** 8 yaml lines, `instructions/lesson5_steps_for_huy.md`. After: 12 of 12 reachable goals in 13 to 37 s, no recoveries, 22 to 42 cm clearance
  (before: 17 to 18 cm in the run done alone). Results: `results/lesson5_nav_2026-12-22/`.
- **Test traps:** four simulations at once gave position errors up to 1.3 m, so run at most two. A goal outside the mapped area is refused ("outside
  bounds"). The lidar does not see the 60 deg behind the robot: a fence dropped there was driven into.

## F29: the robot twitches while Nav2 drives (lesson 5, 22 Dec 2026), open: team decision on MPPI
- **Question (Huy):** does the robot jerk during path planning? Measured with `experiments/lesson5_nav/run.sh jerk` (4 goals per run, Gazebo's true motion).

| Setting | Twitches per s (mean, range) | Speed jumps over 0.1 m/s in Nav2's commands, per run | Mean time per goal |
|---|---|---|---|
| By hand | 0.3 | - | - |
| Current settings (2 runs) | 4.6 (2.8 to 7.2) | 134 and 206 | 29 s |
| Old settings (before F28) | 3.9, plus 9 full stops | 423 | 3 of 4 goals |
| DWB with 20/20/5 samples | 3.3 | 53 | 28 s |
| `max_jerk` 2.0 in the wheel controller | 2.0, overshoots to 0.54 m/s | 130 | 29 s |
| Both | 2.5, overshoots to 0.54 m/s | 56 | 29 s |
| MPPI (2 runs) | 2.1 (1.3 to 2.9) | 10 and 18 | 25 s |

- A twitch = the forward or sideways speed goes up by over 0.02 m/s and down again (or the reverse).
- **Not mainly the planner:** a new path comes every 1 s. Mean acceleration is 0.27 m/s^2 in the 0.2 s after it and 0.22 later; 103 of 134 jumps came at other times.
- **Likely cause:** DWB picks from 10 fixed speeds per direction and scores them on 5 cm cells, so it hops between neighbours (0.16 / 0.20 m/s sideways).
- **Acceleration:** up to 0.71 m/s^2, because the limiter works on x and y separately (0.5 x sqrt 2 on a diagonal). Tipping limit about 1.8 m/s^2.
- **Jerk limit rejected:** it overshoots, hand driving gets wobbly too, and the stop distance has no margin left.
- **MPPI, still open:** top speed 0.55 m/s (x and y are capped separately, ASM1 cap 0.5), load on the Pi 5 not measured. One 1.13 m/s^2 spike was a 0.1 s wheel
  slip in the simulation, 50 cm from anything.

## F30: Nav2 sometimes hangs at start (22 Dec 2026)
- **Seen:** 2 of 12 starts, again on 23 Dec (normal ward 1). `nav.log`: "failed to send response to /planner_server/change_state (timeout)", then nothing; the robot ignores every goal.
- **Cause:** one start-up reply between Nav2's lifecycle manager and its servers is lost. Not tied to a setting (seen with DWB and with MPPI; both started on the next try).
- **What to do:** close the launch and start again. Check: `ros2 lifecycle get /bt_navigator` must say `active`.

## F31: the AprilTag size from the PDF is wrong (lesson 6, 23 Dec 2026), 1 line for Huy
- **Seen:** first check of the tag's position with the robot (`--sim 6`): 9.7 cm too close from 2.0 m, 6.3 cm from 1.2 m. An error that grows with distance = scale.
- **Cause:** `size: 0.1215` = 6/8 x 0.162. The black square is 8 of the picture's 10 squares (measured: 720 of 900 pixels), so 0.8 x 0.162 = **0.1296 m**.
- **Proof:** same pictures, both sizes, 0.5 to 2 m (`experiments/lesson6_tag/run.sh`, 7 s): 0.1215 is 4.8 to 5.9% short, 0.1296 is 0.4 to 1.5% long.
- **Our own error:** CLAUDE.md and the offline test demanded 0.1215. Both corrected. `rmit_ros2_ws` has 0.117 from a past team's print: measure ours.

## F32: the tag is plain white with the `ogre2` renderer (23 Dec 2026), no change needed
- The tag model glows (`<emissive>` 1), which `ogre2` turns into a white square. Lesson 6 sensors use `ogre` (`rmitbot_laser.xacro`), where it is fine.
  **Do not switch that line to `ogre2`.** Removing the glow is no fix: the room light comes from behind the tag, it gets dark and 2 m is 4% off (ogre) or not seen (ogre2).

## F33: leftover test programs used nine processes' worth of the school PC (23 Dec 2026), fixed
- **Seen:** `pi_load.py` showed `twist_mux` and others at 100% of a core each, hours after their test had ended. Six spun, three idled, all from `lesson5_nav/run.sh`.
- **Cause:** some ROS programs ignore the normal stop signal when Gazebo goes away first. **Fix:** every headless script now stops by force what is left after 2 to 4 s.
- Last night's results stay valid (32 cores, positions matched), but processor numbers measured before this are not.

## F34: Nav2 gives up when its own planner answers after 20 ms (23 Dec 2026), 1 line for Huy
- **Seen:** `--sim 6`: goal ABORTED without moving. `nav.log`: "Timed out while waiting for action server to acknowledge goal request for compute_path_to_pose". Next goal worked.
- **Cause:** `default_server_timeout: 20` (ms) in `bt_navigator`, Nav2's default. One late answer is enough; the Pi is slower than this PC, so expect it more often there.
- **Fix:** 200 ms. It is only a waiting limit, so normal driving does not get slower.

## F35: Nav2 refuses every goal outside the mapped area (23 Dec 2026), 3 lines for Huy
- **Seen:** random ward `hard`: goal ABORTED at once, robot never moved. Also when the robot itself stood just outside the map ("Start Coordinates outside bounds").
- **Fix:** `global_costmap`: `rolling_window: true`, `width: 30`, `height: 30`. Nav2 then plans in a 30 x 30 m area, unknown space counts as free, and the route is redrawn
  as the lidar sees walls. The route planner's own load stays about the same (2 to 4% of a core here).
- **Side effect:** without any way to the goal the robot looks into every room first. The delivery program needs its own time limit.

## F36: MPPI touched walls and door posts (23 Dec 2026), 1 line for Huy
- **Seen:** 3 of 7 random ward runs touched something. The repeats did not, closest 1 cm.
- **Likely cause (not proven):** it drove backwards 7 to 16% of the time in the repeats, and the lidar is blind for 60 deg behind the robot.
- **Fix:** `vx_min: 0.0`. Then 11 of 11 runs passed, closest 10 cm. DWB cannot do without reversing (1 of 6). Details: `methods/nav_tuning.md`.
- When Nav2 is stuck it can still back up a little by itself (its recovery), so the space behind the robot is not always safe.

## F37: the robot is sometimes wrong about its own position right at the start (23 Dec 2026), OPEN
- **Seen:** `ward_check.py` compares the map position with Gazebo: up to 20, 29 and 50 cm off in the first second of hard 8, normal 4 and impossible 7; those runs passed.
- **Maybe related:** hard 6 with the Collision Monitor gave up after 4 s because Nav2 thought the robot stood in an obstacle. Position error was not measured in that run.
- **Cause not known.** Next: record both positions from the spawn on, robot standing still.

## F38: the offline test called files fine that could not start (23 Dec 2026), fixed
- **Seen:** Huy's lesson 5 and 6 edits had typing slips: `FollowPath` indented outside `ros__parameters`, controller names spelled three ways, joint name different in two
  xacro files, `.` instead of `,` in a launch file, a wrong script name. The test only searched for words, so it passed.
- **Fix:** `check_files` in `test_ros2_packages.sh` (every lesson): Python parses, every setting is under `ros__parameters`, controllers match between list, own block and
  launch file, ros2_control joints exist, started scripts exist and are executable. Not caught: a wrong number (camera height 0.115 instead of 1.15).

## F39: without a map, a person in the corridor can send the robot back (23 Dec 2026), OPEN
- **Seen:** hard ward 2 took over 175 s in 2 of 2 runs today (113 s last night). In both it turned round in the lower corridor at 65 to 75 s, drove back to the start,
  then came again: `results/lesson5_6_done_2026-12-23/hard_2_turns_back_for_a_person.png`.
- **Likely cause:** a person walks in that corridor, Nav2 sees it as blocked and picks a way through space it does not know yet. Not proven, the costmap was not recorded.
- **Cost:** about 70 s. `deliver.py` allows 180 s per try and two tries. With a saved map there is no unknown space to try, so make the map first.

## F40: faults on the ESP32 cable leave the wheels turning (23 Dec 2026), steps written, Huy and Harry to apply
- **How found:** `experiments/virtual_esp32/`: lesson 7's launch file against a pretend ESP32 that runs Harry's firmware code. Results: `results/lesson7_link_2026-12-23/`.
- **ROS side (course code, lessons 7 to 10 and `rmit_ros2_ws`):** a damaged line makes `stof` or `.at(13)` throw, ros2_control switches the hardware off and nothing is
  sent any more. `ReadLine` had no time limit, so half a line froze ROS. With no lines at all, `/odom` kept the last speed for ever.
- **Firmware:** no watchdog, so in the first two cases and after a ROS crash the wheels keep the last speed.
- **Fix (tested in a copy, all 8 cases pass):** skip bad lines, 0.1 s limit, speed 0 after 0.5 s without data, watchdog 0.5 s. The watchdog alone stops the
  wheels, but the link stays dead until ROS is launched again, so both sides are needed.
- **F22 is in lesson 7 too:** the standard keyboard program brakes at 3.5 m/s2 (simulated motors) when a key is let go, ours at 0.5.
- **Cannot be fixed in software here:** if the ESP32 itself hangs, the motor drivers keep the last power. Only the emergency stop helps.

## F41: our hard limit of 0.75 m/s2 is exceeded today (23 Dec 2026), steps written for Huy
- **Huy's limit:** 0.75 m/s2, not even a spike. **Measured** (`lesson5_nav/run.sh accel`, results `results/accel_limit_2026-12-23/`): Nav2 driving 0.73 and 0.80, full speed with
  full turn 0.85, commands that stop coming 5.0.
- **Causes:** the wheel controller limits x, y and turning separately; it ignores the push in a curve (speed x turn rate); and after `reference_timeout` it stops without a ramp (F22).
- **Tried:** Nav2's velocity smoother as the last step with 0.35 per axis: 6 of 7 cases, still 0.78 at full speed with full turn, and a longer stop.
- **Fix (tested in a copy, 7 of 7):** `accel_limit.py` after `twist_mux`, 0.5 + 0.2 = 0.7 in total. `instructions/accel_limit_steps_for_huy.md`.
- **My first test drove into the wall at x = 1** and showed 1.3 to 2.8 in Gazebo; moved to open floor.

## F42: Harry's firmware does not compile with today's PlatformIO default (23 Dec 2026)
- `platform = espressif32` without a version installs 9.0.0 (Arduino 4.0.0); ESP32Encoder 0.11 needs `driver/pcnt.h`, which is gone there.
- **Fix:** `platform = espressif32@8.0.0` (Arduino 3.3.12). Compiled: original and with the encoder and watchdog fixes. My guess before ("too old") was wrong.

## F43: a door strip makes the robot lose its place (23 Dec 2026), steps written for Huy
- **Seen:** hard wards with 10 to 12.7 mm strips: 2 of 6 passed, the robot was up to 97 cm wrong about its place. Without strips such wards passed before.
- **Cause:** on the strip the wheels turn without driving (worst: 3.5 m counted, 1.0 m driven), the EKF believes them, and SLAM corrects only every 0.5 m.
- **Fix (tested in a copy, 5 of 6):** three numbers in `slam.yaml`. With a saved map 11 of 11 large-ward drives passed without it. `methods/vision_and_bumps.md`.

## F44: Nav2 refuses every goal more than 15 m away (23 Dec 2026), for the final project
- `global_costmap` is a 30 x 30 m window around the robot; the goal 19 m away in the hospital ward was refused after 0 s ("outside bounds"). ASM1's 10 m test is not affected.
- **Fix with a saved map:** `rolling_window: false`, no `width` and `height`. Written down in `instructions/final_project_rmit_ros2_ws.md`. The lessons stay as they are.

## F45: people still pass very close (23 Dec 2026), OPEN
- Closest 1 cm (hospital ward 2) and 2 cm (hard 4), nothing touched. Part of F36. Our people stop only when the robot is right in front of them.

## F46: Nav2 cannot enter an aisle that is too narrow to turn in (23 Dec 2026), solved in the test with a small slide program
- **Seen:** 52 cm aisles between the racks, robot 41 cm wide and 37 cm long, 53 cm needed to turn. The robot stood in front of the aisle at an angle, or turned there and got stuck.
- **Causes:** (1) Theta* plans where to go, not which way to face; (2) `robot_radius: 0.3` makes it a 60 cm circle; (3) MPPI's `PathAngleCritic` turns it to its driving direction; (4) Nav2's recovery spins it; (5) F47.
- **Did not hold:** true footprint + 2.5 cm map + that critic off between the racks. Passed 1 ward on the old layout, failed 2 of 2 on the next one.
- **Holds:** Nav2 only parks the robot in front of the aisle, already turned, with its true shape; `experiments/random_ward/slide.py` slides it in and keeps it in the middle with the lidar.
  Files frozen, then 5 of 5 wards passed (D2, J5, D1, C2, J5): in after 16 to 24 s, 1 to 6 cm from the place, no retries, 5 to 6 cm to the racks at the closest.
- **Limits:** racks E and F not in those five (E2 passed before the freeze); only simulation; `slide.py` sees a person only just beside it, it must first check the whole aisle.

## F47: AMCL loses the place in the big ward (23 Dec 2026), replaced by slam_toolbox on a saved map (F48)
- **Seen:** full hospital drives failed: up to 245 cm lost, parked 6 m away.
- **Cause:** every door strip costs 10 to 30 cm of wheel odometry. Between bed, closed corridor and people only 34 to 55% of the beams fit the map, and AMCL then slides away.
- **My first fix was wrong (overfitted):** `likelihood_field_prob` was best on two short pharmacy drives and failed the first full drive. Lesson: choose settings on drives the robot has not seen, and with a worse robot than the simulated one.
- Tried without success: 15 AMCL settings (beam skipping, recovery, more beams and particles), chairs drawn on the map.

## F48: slam_toolbox in localization mode keeps its place (23 Dec 2026), our choice for the final project
- **What:** the same package as in lesson 4, but it loads a saved map (`mode: localization`, `map_file_name`) and matches the lidar against it. It remembers the last scans too, so people and strips disturb it less.
- **Measured on recorded drives** (`experiments/amcl_replay/`): 3 to 6 cm mean, 26 cm at worst. "Worse robot" (3% too long, 5% sideways slip, 4% wrong turns, drifting gyro): 4 to 9 cm mean, 24 cm at worst, also with a map made by that worse robot. AMCL with the worse robot: 6 to 32 cm mean, 82 cm and more at worst.
- **Limits:** simulation only. The load on the Pi is not measured yet.

## F49: three traps with a saved slam_toolbox map (23 Dec 2026)
1. **Picture and map turned by 2 deg against each other.** The `.pgm` Nav2 plans on was turned by 2 deg against the place slam_toolbox reports: 60 cm wrong in the far corner, so it parked beside the room.
   Gone with `angle_variance_penalty: 0.03` (was 1.0), `minimum_angle_penalty: 0.5` (was 0.9), `correlation_search_space_smear_deviation: 0.05` (was 0.1): the matcher may now correct the heading. Found by trying five settings, not from the source code.
2. **Saved over an old file, two maps could not be loaded** (`vector::reserve`), although saving said "result=0". New names always worked. Save under a new name and **load it once before you trust it**.
3. **It loads longer than Nav2's lifecycle manager waits**, so Nav2 gives up at the start. Start slam_toolbox by itself, not in the `node_names` of `lifecycle_manager`.

## F50: two traps in the delivery program (23 Dec 2026), fixed in `experiments/delivery/deliver.py`
1. **"0 m to go" does not mean arrived.** When Nav2 has no path for a moment (a person in the way), `distance_remaining` is 0. The program took that for the approach and crept at 0.2 m/s for the rest of the way. Now 0 is ignored.
2. **`nav.waitUntilNav2Active()` can wait for ever:** it asks once, and an answer got lost ("failed to send response to /bt_navigator/get_state"). The program now asks again every 2 to 3 s. The same can happen on the Pi at start-up.

## F51: the gyro drifts while the robot is loaded, then it cannot leave the dock (23 Dec 2026), solved in the test, Huy/Harry for the robot
- **Seen** only with the deliberately worse robot: standing still at the dock for loading, it believed after 2 minutes that it had turned by 25 deg. Nav2: "Optimizer fail to compute path", for ever.
- **Cause:** a gyro always reports a tiny turn (0.002 rad/s here, 7 deg a minute). The EKF adds it up, and slam_toolbox does not match the lidar while the robot stands still.
- **Fix:** `experiments/health/gyro_zero.py`, 40 lines: wheels still for 1 s = the gyro must say 0, so what it says is its error, take it off (also while driving). After it: 0.1 deg.
- **On the robot** best inside Harry's firmware (it has wheels and gyro, 100 times a second, no load on the Pi). Else this program, with the IMU published as `/imu_raw`.
- **Lesson:** my "worse robot" in the recordings drifted only while driving, so it hid this.

## F52: the robot goes back and forth in front of a blocked place (23 Dec 2026), two numbers, Huy to add
- **Seen:** two people stood talking in a narrow place. The robot came, turned away, came back, for up to 6 minutes. Picture: `results/hospital_2026-12-23/full_deliveries/back_and_forth_before.png`.
- **Cause:** `global_costmap` adds obstacles up to 2.5 m away (`obstacle_max_range`) but erases them up to 3.0 m away (`raytrace_max_range`). From 2.5 to 3 m it wipes the blocked place off its own map, and the short way looks free again.
  Those are Nav2's usual numbers. Probably also the reason for F39 (hard ward too slow), not tested again.
- **Fix:** both 10.0 in `global_costmap` (the lidar sees 12 m). The same ward afterwards: home in 107 s instead of "too slow" (one run).
- **Tried first, did not help:** Nav2's behaviour tree that plans anew only every 10 s (one run).
- **Still open:** one corridor blocked for good and people in the narrow place of the other one (`CHAT=1`, normal 2 and 3 on the way there): too slow after 205 and 220 s. Nav2 finds no way, clears its map, tries the other side again.
  It does not wait a few seconds for a person to walk on. The robot stays safe: `deliver.py` waits 60 s, tries once more, then goes home. Not tuned further: two wards are too few, and a real ward is wider than our narrowest place (1.4 m).

## F53: a simulated person walked into the robot (23 Dec 2026), fault of the test, fixed
People stopped when the robot was in the direction they wanted to go, but not while they went round somebody else. Now that direction is checked too, and the test prints who moved towards whom. Two people who meet where only one fits: one turns back.

## F54: the past team's webcam calibration is wrong (24 Dec 2026), ours measured 2 Jan 2027 (`results/webcam_2027-01-02/`), file replaced in `rmit_ros2_ws` the same day, fixed. Open: proof with a tape measure
- **Seen:** `rmit_ros2_ws` `ostwebcam.yaml` has the lens centre at cy = 32 of 480 (normal: near 240). Our script on their 46 photos: 189 px off centre, error 1.2 px, fx/fy 2.3% apart.
- **Cause:** bent paper held by hand, some photos blurred. **Fix:** calibrate our webcam (`methods/webcam_check.md`), Huy replaces the file.
- **Also:** `apriltag.launch.py` in `rmit_ros2_ws` gives the tag reader `/image_raw`; `rectify_node` is written but not started, so the distortion stays in. Check in the final step.
- **Script traps:** OpenCV's older chessboard finder froze up to 9 s on a half visible board; its normal tag reader missed 31 of 40 clear pictures. Both replaced.

## F55: two copies of the simulation on one ROS domain (24 Dec 2026), fixed in the script
- **Seen:** `stay_open.sh` started twice. Every node twice, "Detected jump back in time", "Failed to configure controller"; after stopping one copy the other stayed broken (Nav2 unconfigured).
- **Fix:** the script refuses a second copy (tested). By hand: `ros2 node list | sort | uniq -c` must show only 1 (gotcha G3). Restart after a clash, do not repair.

## F56: Gazebo's window flashes on the VMware VM (24 Dec 2026), OPEN
- Also with one copy running. The driver reports 3D support. The robot is not affected: 83% of real speed, lidar steady. Cause not known.
- **Try next:** Ogre 1 for the window only (`gz sim --render-engine-gui ogre`); the simulated lidar already uses it here.

## F57: `decide.py` thought the lidar looks forward (24 Dec 2026), FIXED
- From lesson 6 on (and on the real robot) the lidar is mounted turned 180 deg. `decide.py` read its picture as in lesson 5: a person in front of the robot would have counted as **behind** it.
- Never seen in the ward tests, because they drove the lesson 5 robot. **Fix:** it asks TF once where the lidar sits (`base_footprint` -> frame of `/scan`). Tested with the lesson 6 robot (ward 1, passes).
- **Lesson:** never write a sensor's place into a program, the xacro already has it.

## F58: standing still beside the bed for minutes (24 Dec 2026), CAUSE IN OUR WARD, robot improved too
- In the recording the way there was 1.3 m wide, and a simulated person had their **resting place exactly in it**, beside the bed. While they stood there, nobody could pass, and no rule for the robot could change that.
- **Ward:** that person now walks on through the passage. They still meet the robot there, they just do not rest there. **This makes the test easier, say so when you show the times.**
- **Robot:** when somebody walks towards it and the way ahead is under 1.5 m (`NARROW`), it waits outside. 120 test meetings in gaps of 1.0 to 1.4 m: 3 not through in 60 s instead of 12, people lose 1.5 s instead of 6 s.
- **Still so:** somebody who really stays standing in a gap that narrow blocks the robot. It waits, tries the way round, and else needs help.

## F59: unreadable data from the ESP32 after plugging in, only on the Pi (29 Dec 2026), FIXED in `rmitbot_interface.cpp`, cause not proven
- After a new USB connection the first opening of the port gave garbage, and ROS still said `Hardware started`. `read()` then waited 0.1 to 0.2 s again and again. A second start of ROS did not help.
- Most likely the USB chip (CP2102) or its Linux driver: the same board and firmware worked on the laptop.
- **Fix:** `on_activate` waits for one readable line, opens the port again up to 5 times, and else fails with a clear error. `last_run_` is set after that, else the waiting time counts as driving time.
- Before 0 of 2 ROS starts good, after 7 of 7 (spare ESP32). Numbers: `../results/pi_setup_2026-12-29/README.md`, section 11.
- **Lesson:** an open port is not a working link. Check what comes out of it.

## F60: the real lidar sees the robot's own mast (29 Dec 2026), FIXED in the Thursday steps (A9), not yet seen on the robot
- In Gazebo the lidar looks 300 deg and never sees the mast. The real one looks 360 deg. `decide.py` then sees a thing right behind itself and allows no driving. Fix: a box filter cuts out the robot.

## F61: standing still at a gap that is wide enough (found 25 Dec on the school PC, fixed again here 29 Dec 2026), FIXED in `decide.py`
- **Cause:** beside the robot two margins were added, 5.5 cm + 15 cm, so it wanted 20.5 cm on each side. And when Nav2 cut a corner, the whole command was cancelled.
- **Fix:** only the larger margin counts, and `slide()` moves slowly along the thing in the way instead of stopping. `try_gap.py`, gaps 75 to 110 cm, 80 starts: before 57 through, now 80, nothing touched. 70 cm beside a small box still fails (2 of 8), which is right: the robot is 41 cm wide.
- The version of 25 Dec is still on the school PC (closed until 4 Jan). This one was written again from the description in the chat, so the two differ. Not taken over: nose parallel to the walls.
- `deliver.py` first moves away from what is closer than 33 cm (`make_room`), else Nav2 finds no way. Never needed in the full runs. Tested alone in 8 cases (wall in front, left, right, rear left, lidar turned 0 and 180 deg): 26 to 33 cm in 1.5 s.

## F62: people are legs for the lidar (29 Dec 2026), found by Gemini, FIXED in `decide.py`, real people not tested
- **Seen by Gemini in the code:** things narrower than 10 cm were no person, and somebody exactly at the start and end of the lidar's turn was cut in two. With the lidar mounted turned, that is straight ahead.
- **Test:** `LEGS=1 python3 try_decide.py`. 60 meetings, old: 21 not through, 1 touched. After the first fix still 3 touched of 100: legs hide each other, and the robot forgot that it was a person. Now it remembers 2 s: 0 of 200 touched, and 0 of 200 with round bodies.
- **Price:** in passages of 1.0 to 1.4 m with a person in them it mostly waits (18 of 20 not through in 30 s).

## F63: a stop that did not stay a stop (29 Dec 2026), found by Gemini, FIXED
- `x` in `panel.py` stopped the lift, then `deliver.py` asked for "tray down" and the motor started again. Now a fault stays until somebody types `r`.
- `Ctrl+C` in `deliver.py` did not stop Nav2 while the tray went down. Now it is cancelled first.
- Without a lidar picture the robot stopped driving but could still turn. Now it stands completely still.

## F64: fast sideways moves while the tray goes up (29 Dec 2026), FIXED in `decide.py`
- **Seen:** the pretend world printed "fastest with the tray not down 0.45 m/s" in three runs that said PASS.
- **Cause:** on the last 1.5 m Nav2 is held at 0.2 m/s (`speed_limit`), but `decide.py` makes way for people at up to 0.45 m/s and did not know about that limit.
- **Fix:** `guard()` listens to the same limit, so it holds for everybody who sends commands. `deliver.py` does not raise the tray while driving any more (Gemini, 11b: the distance can jump up again, then it drove fast with the tray up). It costs a few seconds at the door. Huy allowed the rise on the last 1.5 m on 24 Dec, so he can bring it back.
- **Lesson:** read the numbers of a run, not only its PASS.

## F65: second blind check of the people and delivery code (29 Dec 2026, Gemini, prompt 11b)
**Fixed:**
- `allowed()` only looked at things ahead of the robot's middle. Sliding diagonally, the rear half could touch something 1.5 cm beside it (recalculated: contact after 3.6 cm). Now also what gets nearer beside the rear half.
- Turning near things: the corner is 28.3 cm from the middle, the limit was 29 cm. Now 31 cm.
- `x` in `panel.py`: the stop is noted before it is sent, else the motor could start again in between.
- `Ctrl+C` with the lid open: waits until it is closed, then the tray goes down.
- `line_up()` stops when the place on the map is not known, before it drove on for 0.6 s.

**Open, known limits:**
- The A1M8 sees nothing nearer than 15 cm, that is 7.5 cm in front of the robot. A person standing there is invisible. For now a rule for people (Thursday file).
- `allowed()` does not count how fast a person walks towards the robot. Whoever walks into it on purpose is touched. 200 meetings with pretend legs: 0 touched, but those people slow down when close.
- `accel_limit.py` counts with a fixed 0.02 s. If the Pi is too slow, it brakes more softly than calculated. Measure `ros2 topic hz` on the real Pi.

**Not right, because the question left something out (Claude's mistake):** the mast is filtered out before (A9), `odom` is renamed in the launch file, `health.py` is not used on Thursday.
**Not taken over:** removing `slide()` (measured: without it 61 of 80 through the gaps of 75 to 110 cm, with it 80 of 80), giving up on the way to the dock (Huy: it returns in every case).

## F66: a door post stayed "a person" (29 Dec 2026), Claude's own mistake in F62, FIXED in `decide.py`
- **Seen:** full run `t2` (seed 7) FAIL, door 1.2 m. On the way back the robot stood beside the door for over 2 minutes, log: "person at 0.5 m, 0.0 m/s", again and again.
- **Cause:** the memory of F62 made everything that appears where somebody just was a person. A door post that disappears behind people and comes back became one, and renewed the memory itself, for ever.
- **Test:** a post beside a walking person, lidar sees it every other second. Before: 44 s of 60 "somebody who just walked", now 2 s.
- **Fix:** whoever is seen anew keeps the standing time of before. A first version that forgot after 8 s was wrong too: 1 of 100 touched. Final: 0 of 200 touched, gaps 80 of 80.
- **Also:** the failed run left `deliver.py` running, which disturbed the start of the next run (`u2`). `pretend_world.py` ends it now.

## F67: the robot does not stay parallel to the walls in a doorway (29 Dec 2026, asked by Huy), OPEN
- **Measured** in four full runs, door 1.2 m wide, six passes: middle 31, 9, 5, 3, 21, 13 deg off, at most 33. On the open floor the nose was 11 to 32 deg off from the driving direction (middle).
- **Effect:** at 33 deg the robot is 56 cm wide instead of 41. It passed the 1.2 m door each time without touching. For a door of about 75 cm that is too wide. `try_gap.py` starts straight, so its 80 of 80 does not show this.
- The version of 25 Dec on the school PC has a rule for it (as reported in the chat). Not written again here. Compare on 4 Jan.

## F68: third blind check (29 Dec 2026, Gemini, prompt 11c)
- **Fixed:** in a lift fault `panel.py` sends "stop" five times a second, because `x` and a last "go" could cross. A second `Ctrl+C` in `deliver.py` now stops Nav2 too, before it drove on without the program. Tested in a full run: second `Ctrl+C` on the way home, Nav2 stopped the robot 0.04 s later.
- **Again named, open:** walking speed towards the robot is not counted, blind 7.5 cm in front, fixed 0.02 s in `accel_limit.py` (see F65).
- **Not taken over for Thursday:** a saved map instead of live SLAM, 180 deg moves out of `decide.py`, a time limit for closing the lid (it must not drive with an open lid).
- Checked, no fault: Nav2's local map reads `/scan`, only the global one reads `/scan_things`.

## F69: a person who stands still during mapping becomes a wall for good (29 Dec 2026), found by Gemini (12a), measured, FIXED in the steps (rule, no code)
- **Measured** with `rpi.launch.py full:=true`, SLAM and Nav2, pretend lidar, door 1.2 m. Room mapped empty first: somebody walks through the door again and again, or stands in it for 8 s: 0 wall cells, way free again at the latest 6 s after they left.
- Somebody stands in the door from the first moment of mapping: 8 wall cells, `NO WAY`. Still so after they left, after `clearGlobalCostmap` and after three small moves of the robot.
- **Claude's mistake:** the Thursday steps said that people may "stand still" during mapping. Now nobody is there.
- **Not taken over:** `/scan_things` for SLAM (new walls 3 s late) or pausing SLAM (no position corrections any more). Gemini withdrew both. **Assumption:** the operator keeps the room empty.

## F70: the start may give up before the gyro is ready (29 Dec 2026), found by Gemini (12a), OPEN, needs the real board
- **Read:** `setup()` loads 14301 bytes into the gyro in blocks of 16 and reads them all back, at 100 kHz about 4 to 5 s (calculated from the library). Only then comes the first `<...>` line. `on_activate()` waits 10 lines or 2 s, then opens the port again, 5 times.
- **Only a fault if opening the port restarts the ESP32.** Our spare board has no gyro, so it never showed this. One of its 10 openings gave a good line after 0.11 s, so at least that one did not restart it.
- **Test:** `start` in `~/t air`. **If it fails:** the Thursday file, C6, has one command that lets the program wait 12 s. `link_lost.py` waits 10 s already.
- **30 Dec:** Gemini named it again, twice, as a sure stop. Not shared: a healthy link answered after 0.10 to 0.11 s, so opening the port did not restart that board (`results/pi_setup_2026-12-29/README.md`). Harry's board is not tested.

## F71: silence instead of a stop command: 0.56 m (29 Dec 2026), found by Gemini (12a), known limit
- **Calculated with the real `step()` of `accel_limit.py`:** from 0.5 m/s with a stop command 0.31 m, with silence (key let go, Nav2 dead) 0.56 m, because it waits 0.6 s. From 0.2 m/s: 0.06 and 0.16 m. `guard()` does not run during the silence. ASM1 O5 asks for 0.3 m.
- 0.6 s is needed: a held key repeats only after about 0.5 s. `key_timeout` and `repeat_rate`, which both chats proposed, do not exist in the Jazzy keyboard program.
- **For Thursday:** 0.2 m/s with the keyboard, stop with `k`. **Later, if wanted:** 0.6 s only for the first command, 0.2 s once commands stream (0.37 m).

## Other points of the blind check 12a / 12b (Gemini, two separate chats, then one that saw our measurements)
| Claim | Result |
|---|---|
| Wheel commands of `deliver.py` go nowhere | Right without the `-r` part of the command, which the steps have. The clean folder did not show it to Gemini |
| Nav2 starts too early | Not on the PC: sensors 25 s late, Nav2 ready 3 s after them. On the Pi: seen in step 7 |
| Encoder pins disagree | Claude's facts sheet was out of date, the firmware was right. Corrected |
| MPPI plans with 3 m/s2, limiter allows 0.5 | True (defaults). Four simulated deliveries fine. Not changed before Thursday |
| Gyro trusted without limit (covariance 0) | Known, L8-4, after the gyro is measured |
| Lidar direction, gyro address, wheel twitch at reset | Only the robot can show it. Steps 7, 5 and the new power rule |
| Lift: no time limit, single reading of the switch, badge opens the lock at any time | True, Harry's firmware. `panel.py` stops after 35 s, only while it runs |
| Wheels can be driven by keyboard while the tray is up | True. Close the keyboard before the delivery (in the steps) |

## F72: the lift had no time limit of its own, and the card opened the lock at any time (29 Dec 2026), changes written for Harry, not on the robot
- **Read** in the lift program on `main`: the motor stops only at a switch. `panel.py` stopped it after 35 s, and only while it runs. The card changed the lock whenever it was shown, also while driving, and shown twice it locked again.
- **Time:** 40 cm in 3.55 s (measured 24 Dec), so 74 cm in about 6.5 s (calculated). Limit 10 s until `~/t lift` has measured the whole way, `panel.py` 12 s.
- **Card, first idea:** open only while the top switch is pressed. Gemini (13): a card that stays near opens it again after the Pi has locked it, before the tray leaves the switch. **Now:** the ESP32 only says `badge`, the Pi opens the lock at the hand-over. Needs the second ESP32 on USB.
- **Tested** with the real program text against a pretend lift, compiled for the ESP32. The test caught Claude's own mistake: the limit was first inside the wrong bracket and worked only at the top. It had compiled.
- **`panel.py`, found by Gemini (13), corrected:** an old "down" could count although the switch was not asked again, an answer of the cable could undo an `x` (three threads, now a lock), a new direction came up to 1 s late. Not taken over: a stop of the lift when the Pi is silent for 1.5 s, because the time limit covers it.

## F73: the robot tests as three commands (29 Dec 2026)
- **Wish (Huy):** the Pi logs every test, as few commands as possible, tables for the tests by hand. `robot_tests/day.py` (`~/t air`, `floor`, `room`), paper sheet outside the repo.
- **Per test one folder:** what was printed and typed, `ros2 bag` of 29 topics, wheel speeds as CSV, load, temperature and 5 V of the Pi. One line per run in `results.csv`.
- **Safety:** no driving on the floor before wheel order, directions and link lost have passed that day. A wheel that stands, turns the wrong way or races stops the test.
- **Tested in the VM** with Harry's wheel firmware as a PC program, the real launch file, SLAM and Nav2 (`experiments/day_test`). Planted faults found: wheels swapped, lidar turned round, lift switch broken.
- **Mistakes of Claude that this test found:** the note that ROS runs was wiped when the goal was saved (a file opened for writing is empty at once), so every delivery refused to start. The map test punished bad parking although the map was right to 2 cm: now map against tape. The map was not saved when the computer was busy: 15 s and three tries.

## F74: a robot that drives before the gyro has started keeps a wrong heading (29 Dec 2026), step A11 for Huy
- **Seen** in a mapping test in the VM: PASS, but the goal was 1.5 m away from where the robot really stood, and the map was turned by about 12 deg with double walls.
- **Cause, from the recording:** `controller.launch.py` starts the gyro broadcaster after the wheel controller, here 3 to 5 s later. The robot was already turning. At the first gyro message the EKF heading jumped from 25 to 3 deg (`imu0_relative` takes the first gyro angle as zero) and stayed about 35 deg off the wheels.
- **Changed:** gyro before the wheels in the launch file (Huy types it, tried on the VM copy: 4 of 4 starts in the right order). `~/t` also waits for wheels, gyro and EKF before anything moves.
- **The map test was too weak:** back at the dock SLAM had corrected itself, so it said PASS although the saved goal was wrong. It now also watches for sudden jumps of the map (more than 0.3 m or 8 deg after the goal was saved = FAIL).
- **Found on the way:** `ros2 bag` had lost most of `/tf`, because its senders use different settings and the recorder takes those of the first one. `robot_tests/bag_qos.yaml` fixes it: before 4 refused senders in one run, now 0.

## F75: blind check of the test program by Gemini (review 14, 29 Dec 2026)
- 73 files opened, none outside the clean room. 19 points taken over, checked in the code first. The most important:
  - Link test: its output, also "MAIN SWITCH OFF", was shown only after it had ended, and `Ctrl+C` killed it before it could brake.
  - A "LOOK" in the link test was enough to let the robot onto the floor. Now only a PASS.
  - Three runs of 1 m counted as passed when only the last one was good, and 25 cm sideways was no fault.
  - `apriltag_params.yaml` allows only tags 0 and 1: the dock tag 16 would never have been reported (step A12).
  - Added: stopping distance at 0.5 m/s, blocked corridor, nobody shows a card, position error with and without gyro (V2).
- **Not taken over:** "gyro always says the same number = FAIL". A standing robot with a coarse sensor can do that honestly. It stays a LOOK, and test `hand` finds a dead gyro.
- **What it did not see:** the start order of F74. Running the program found that, reading it did not.
- **Claude's own mistake, found by running it:** the distance to the goal was asked when the robot was back at the dock. Now it asks for the measurement while the robot stands at the goal.

## F76: things lower than the lidar, for example a cable on the floor (29 Dec 2026, question of Huy), open limitation
- The lidar sees only what crosses its plane, about 15 cm above the floor. The robot drives onto a cable, and a loose one can wind round a Mecanum wheel.
- **For now an assumption, not a function:** corridors are kept free of cables. What the robot does with a caught wheel is not tested. Main switch.
- **Later:** a camera or a low sensor that looks at the floor ahead.

## F77: the robot does not refuse to drive where there is no map (29 Dec 2026, question of Huy), OPEN, final project
- **Read and asked, no drive into unmapped space tried:** `global_costmap` is a 30 x 30 m window around the robot "mapped or not", and the planner's `allow_unknown` is not set, so it is true (asked the running planner in the VM). So Nav2 may plan through space nobody has mapped. Only `~/t` refuses: no delivery without a map made in the same session.
- **Wanted:** saved map, `rolling_window: false` without `width` and `height` (F44: a goal outside is then refused), and `allow_unknown: false`. Test before use: small unseen spots behind furniture must not block a corridor.
- **Mapping in a working hospital:** a person drives the robot once by keyboard in a quiet hour. People who walk through leave nothing (F69: 0 wall cells). Who stands still from the start becomes a wall. Automatic exploring is not built: the robot would go into no-go areas, and it does not see glass, stairs or cables.
- **Things that move later:** the saved map holds what stays (walls, pillars). Beds, trolleys and chairs are seen live by the lidar in every drive. Remove movable things from the map picture, else their old place stays blocked. In the simulated ward only 34 to 55% of the beams fitted the map at the worst places, and slam_toolbox in localization mode stayed within 26 cm (F47, F48).
- **Not built:** a check "the lidar no longer fits the map: stop, ask for a new map".
- **Added 29 Dec 2026, start value for that check:** more than 15% of the beams go more than 30 cm through a mapped wall, for 3 s. Only calculated, not driven: `results/map_fit_2026-12-29/README.md`. **Corrected 30 Dec:** beams without an answer must be left out (else false alarms), and 1 m wrong along a corridor is seen only about half the time. It is one sign, not a proof. Order to build: saved map, `allow_unknown: false`, then the check, then `deliver.py` refuses at the dock and does not drive home while lost.

**Added to F72, 29 Dec 2026, 15:08:** whole deliveries in the VM with the new behaviour of the lift program (pretend lift, real `panel.py` and `deliver.py`). Card: the lock opened only with the tray at the top, `Delivered`. Dead top switch: `timeout` after 10 s, `Fault: lift`, the robot did not drive.

## F78: two quick `Ctrl+C` could leave Nav2 driving (30 Dec 2026), found by Gemini (29a), FIXED
- **Read:** after the first `Ctrl+C`, `deliver.py` cancels the goal. A second one in the middle of that ends the program, Nav2 keeps the goal. After an emergency stop the wheel ESP32 then stores power, and the robot drives off when the button is released.
- **How likely:** narrow. With 0.15 s between the two, the old program still cancelled in time (one run). Killing `deliver.py` leaves the goal alive for certain.
- **Changed, twice:** `deliver.py` lets no `Ctrl+C` interrupt the cancelling and cancels every goal, also one that Nav2 has only just got. `day.py` cancels too, and **asks for motor power only after the wheels have been told 0 for half a second**. Else: `Button stays PRESSED`.
- **Tested in the VM, pretend robot:** `deliver.py` killed at 0.5 m/s: the robot stood still after 0.56 m and stayed there.

## F79: a dead limit switch, and the delivery started the lift motor anyway (30 Dec 2026), found by Gemini (29a), FIXED
- `lift` said FAIL and did not start the motor. With `y` at "Go on" the delivery started it, up to 12 s against the end. Now the Pi moves the lift only when `lift` has passed on the same day. Else a person moves the tray and types `u` and `d`.
- Also: `lift` waits for Enter with motor power off before a finger goes to a switch, and the lift port is opened before motor power is asked for.

## F80: smaller faults of the test program (30 Dec 2026), found by Gemini (29a, 29b), all read in the code, FIXED
- After `Ctrl+C` in `kill` the half dead ROS was used again: 40 s of waiting, every time. The same after a missing lidar.
- "Largest jump of the map" compared pairs: a turn of 15 deg was hidden by a longer jump somewhere else, so `map` could pass with a wrong goal.
- A crash instead of the red button warning, when the wheel speeds stop at the very first moment. A crash when `~/results` does not exist. A tape value of 0 counted as "not measured".
- `twistmux.launch.py` (step A7): with `full:=True`, capital T, `decide.py` would have run without being in the way of the commands. `~/t` always writes `true`.
- `check_part_a.py` did not look at the fourth copied file, and an old line left in or a wrong indent passed. Now it compares every whole file with what the guide gives. Tried: finished = complete, other words in a comment = complete, five planted mistakes = five found.
- **Not taken over:** locks around single bytes to the lift, "go" sent again every second (the new lift program ignores repeats). 4096 instead of 4095 for full motor power is right: the ESP32 library itself turns 4095 into 4096, "fully on" (`esp32-hal-ledc.c`, versions 2.0.17 and 3.0.7).

## F81: what the pretend robot cannot show (30 Dec 2026), found by Gemini (29c)
- In `people` nobody walked, and "did it touch anything" was always "no". Now a pretend person walks across the way and the answer comes from the true distance.
- Still true: no slip, no gyro drift, no lidar shadow, invented motor behaviour. **Speeds after an emergency stop from this model are an order of size, not a number for the report.** That the jump exists follows from the real firmware: its controller reaches full power after about 0.7 s at 0.3 m/s (calculated).

## F82: `Ctrl+C` inside a ROS call is no `KeyboardInterrupt` (30 Dec 2026), found by running it, FIXED
- **Seen in the VM:** two quick `Ctrl+C`, the second one while `deliver.py` was on its way home. It came out of `rclpy.spin_once` as `RuntimeError: Unable to convert call argument`, went past `except KeyboardInterrupt`, and the program ended without its own stop. The robot stayed still after the red button was released, because `day.py` had cancelled the goal (F78).
- **Measured** (`experiments/delivery/interrupt_check.py`, interrupts at random moments, 500 messages per s, more than on the robot): 1 of 164 came out as `RuntimeError`, and after 3 of 164 the program heard no answer any more. Such a `deliver.py` would stay where it is instead of driving home.
- **Changed:** `Ctrl+C` only leaves a note, `listen()` looks at it between two ROS calls. Same check: 0 of 166 without an answer. On the way home any other error also cancels the goal. A third `Ctrl+C` that nobody has looked at ends the program at once.
- Three blind readings had not found it, one run did. Before the fix it needed bad luck: the second `Ctrl+C` has to arrive inside a ROS call.

## F83: somebody who stays standing right beside the robot holds it (30 Dec 2026), found by running it, behaviour as designed
- **Seen in the VM:** the pretend person stopped for good 35 cm from the robot, exactly between it and the opening in the wall. `decide.py` wanted to slide away, its distance guard (0.35 m to somebody who walks) did not allow that direction. The robot stood for more than a minute and touched nothing.
- **The pretend person was wrong:** real people walk on. Now they wait 4 s and walk back. Added to the Thursday file: do not stay standing right beside the robot.
- Not changed: the guard. Assumption: people walk on within a few seconds. If a test on Thursday shows otherwise, look at `passing` in `allowed()`.

## F84: the confirming round of Gemini (30 Dec 2026, 30a and 30b), final version, clean room, nothing told about 29
96 and 72 files read, nothing outside. Each point was checked in the code before it was taken over.
- **Would have hurt the robot, FIXED:** `power` in `~/t air` started the lift motor about 3 s each way before the limit switches had ever been tested. Named by both chats, missed by 29. Now `lift` runs in `~/t air` before `power`, the lift runs only 1.2 s, and only when `lift` has passed.
- **Hands beside live wheels, FIXED:** in `forward`, `side`, `turn`, `square` the tape was put down after motor power was on. Now before. In `map` the button is pressed while the goal is marked, and motor power is asked for again before the keys.
- **Wrong PASS, FIXED:** `blocked` without a second try, `nobadge` that never reached the goal, `forward` more than 5 cm from 1.00 m, a three times test after one run, `more` that counted late and inexact deliveries as good.
- **Quick second `Ctrl+C` was lost, FIXED** (found by us an hour earlier, F82). The test is now STOPPED instead of asking four questions.
- **The typing check said "complete" for `priority:8`** (no space, YAML reads it as text) and for a space inside a topic name, FIXED: it compares what the computer reads. 8 of 8 planted mistakes found, 3 of 3 harmless changes accepted.
- **The pretend person always said yes, FIXED:** now it looks whether wheels, robot and tray really stand still and whether the way was 1 m in the right direction.
- Smaller: `panel.py` that does not start ends the test before motor power, lift cable out = a person takes over, "hold the key down", card shown twice locks again, dock 25 cm from the wall.
- **Rejected:** "`nav2_simple_commander` will be missing on the Pi": `ros-jazzy-navigation2` depends on it (`apt-cache depends`, asked in the VM). "A lid left open blocks the robot for ever": wanted, it must not drive with an open lid. `decide.py` with an empty lidar picture: not seen, `~/t lidar` would show it.
- **Known, open:** the dock tag is not used in deliveries, there is no camera in the robot description and `rpi.launch.py` does not start it. The apriltag node gets the picture with lens distortion.
- **Honest count for the report:** V4 once instead of 5, V5 three times instead of 10, U16 only the 5 V of the Pi. Written on the sheet.

## F85: Nav2 gives up when the map position is late (30 Dec 2026), found by running it, FIXED
- **Seen:** first in the VM with three or four robots on it, then **on the real Pi 5 with one robot**: `Unable to transform goal pose into costmap frame`, `map` to `odom`, then sometimes `Blocked: wait 60 s` with a free way. 6 times in one delivery.
- **Cause 1:** `slam_toolbox` dates this position 0.5 s ahead (`transform_timeout`). On the Pi it is about 0.4 s ahead most of the time, but now and then the calculation of one lidar picture takes 0.5 to 1.6 s, and then Nav2 has no position for "now".
- **Cause 2, the one that matters:** the path follower (MPPI) waits only 0.1 s for it, its built-in value, then it throws the whole goal away. `failure_tolerance` does not help here.
- **Tried on the Pi, one change at a time** (numbers: `results/pi_check_2026-12-30/README.md`): position dated 1.0 s ahead, and a smaller search window for closed loops (3 m instead of 8 m). Both still gave up, so both were taken back.
- **Fix 1:** `transform_tolerance: 1.0` under `FollowPath` in `nav2_hospital.yaml` (step A1 copies it). Alone: 0 times given up in the delivery with a person, but still 2 times in the one with a box, there the position was up to 2.2 s late.
- **Fix 2:** less work. slam_toolbox calculated a new position every 5 cm. Now every 15 cm (`minimum_travel_distance`, step A13), the value that already worked in the simulated ward with door strips on 23 Dec. Recorded drive played back on the Pi, four settings beside each other: 24% to 9% of a core for 20 cm, no gain from switching off the search for closed loops or from a map every 10 s.
- **Both together:** 0 times given up in runs p6 to p9 (4 map runs, 9 deliveries). The map is still up to 1.8 s late now and then.
- **Third cause, seen in p7:** Nav2 said `Reached the goal!`, `deliver.py` said `Blocked: wait 60 s`. It threw the place on the map away because it was more than 1 s old, and counted that as "not arrived". **Fix 3:** it waits up to 3 s for a fresh place first.
- **My assumption was wrong, found by Gemini (32):** "`decide.py` still stops it in front of anything the lidar sees while Nav2 waits". No: it only looked when a command came, and `accel_limit.py` goes on with the last command for 0.6 s. **Fix 4:** every lidar picture checks the last command again, older than 0.5 s = stop. Tested with the real programs (`delivery/test_silent_nav.py`), somebody steps in 65 cm in front of the robot while Nav2 is silent for 1 s: it stops 9 cm before, now 14 cm, as without the silence.
- **Assumption now:** the lidar gives a picture at least every 0.2 s (7.3 per second measured with the pretend lidar on the Pi, the real one is measured tonight in `lidar`).
- **Second cause on that day:** Ubuntu was updating itself during the first runs. `~/t check` and every start of ROS now say so. Recordings run with lower priority (`nice`).

## F86: new ROS programs hang at their start (30 Dec 2026), seen in the VM only, cleaned at every start
- **Seen:** at 11:53, with several pretend robots on one computer, three things failed within one minute in three different runs: `ros2 bag does not record`, `panel.py` said nothing for 15 s, the keyboard program never showed its first line.
- **Measured:** ROS programs on one computer talk through shared memory (`/dev/shm`, Fast DDS 2.14.8). Of 302 locks there exactly one (`sem.fastrtps_port7031_mutex`) stayed locked, and the hanging keyboard program had that port open. All ROS domains share these ports, so runs that have nothing to do with each other can meet there.
- **Two ways compared while it was stuck,** 10 small programs each: shared memory 4 start, **6 hang**. Network inside the computer (UDP) **10 of 10 start**. The room also ran through over UDP with the lock still stuck.
- **First explanation, only half right:** "a killed program leaves the lock behind". Tested: a program killed on purpose while it held the locks (value 0). All 5 new programs start, and the value goes back to 1. Fast DDS repairs that by itself. So 11:53 needed something more, probably the many robots at once (assumption).
- **Fix tried and taken back:** `FASTDDS_BUILTIN_TRANSPORTS=UDPv4`. On the Pi `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` is set, so that other teams cannot drive our robot, and in that mode ROS uses shared memory whatever this setting says (seen: ROS did not start with both). Without LOCALHOST a lost Wi-Fi could also touch the robot.
- **Again at 12:30 and 12:36 in the VM:** first `panel.py`, then two programs of a ROS start said nothing. The same lock (`port7031`) was stuck since 12:36:11, 1011 old files lay in shared memory, and **no living program had it open**. So it is left over from programs that I had killed, and nobody repairs it.
- **Fix:** `~/t off` and every fresh start of ROS by `day.py` clear `/dev/shm` like a restart does, but only when no ROS program uses it. Proven: 1011 files, one stuck lock, then 3 files, no lock, 10 of 10 small programs start.
- **Also:** `day.py` starts `panel.py` a second time by itself when it hangs (nothing has moved yet), and `panel.py` prints where it hangs. Line in C6: nothing at a start = `~/t off`, again, else `sudo reboot`.
- **On the Pi:** not seen in 9 runs.

## F87: "I cannot ssh into the Pi" (30 Dec 2026), no fault of the Pi
- The hotspot gave the Pi a **new address** (not the one of 29 Dec), so the old command waited for nobody. The laptop shows the address: Settings, Mobile hotspot, connected devices.
- **Corrected in F101: at 11:55 the laptop had already dropped the Pi 52 s before the hotspot was restarted.**
- The two drops of about 18 s at 11:53 and 11:55 came from the laptop: its Wi-Fi log says the hotspot was stopped and started again by the user. The Pi did not restart (same start time 11:51:01), signal -29 dBm.
- Same Pi as on 29 Dec: the fingerprint of its key is the same.

## F88: the Pi cannot read its own voltage (30 Dec 2026), found on the real Pi, FIXED
- `vcgencmd` says `Can't open device file: /dev/vcio`: the file belongs to the group `video`, the user is not in it. All 5 V values and the low voltage warning of tonight would have been empty (test U16).
- Fix: `setup_pi.sh` adds the user to `video`, and the step is in `tonight_30dec_edits_for_huy.md`, B1.

## F89: `setup_pi.sh full` waits for ever on a question (30 Dec 2026), found on the real Pi
- 222 packages, 82 MB. At 12:02:46 `dpkg` stopped at `avahi-daemon`: "keep your settings file or take the new one?" Our files there are empty (0 bytes), so `y` is right. `openmpi` asks the same.
- What the Pi had before: no Nav2, no SLAM, no lidar driver, no tag detector, no webcam driver. 4 GB of memory.

## F90: USB power of the Pi 5 without USB-C PD (Huy asked, 30 Dec 2026)
- The Raspberry Pi page says: 1.6 A for all USB devices with a supply of 5 A, else 600 mA. `usb_max_current_enable=1` in `/boot/firmware/config.txt` lifts the limit. Source for the second half: `RP-009856.pdf`, p. 7 and 8, read in the PCB folder (`critique/reply 37.md`). The web page itself names the line only for starting from USB.
- Seen on the Pi before the change, on today's supply: `max_current` 5000 mA, `usb_max_current_enable` 1, no PD answer from the supply. So the board probably already has `PSU_MAX_CURRENT=5000` stored (assumption, reading it needs the password). The line in the file makes it certain.
- It does not give more current and does not stop low voltage. The converter must hold 5.1 V at 5 A.

## F91: last check of everything by Gemini, round 31 (30 Dec 2026)
Three separate chats, none knew of the others or of our notes: 31a plays the whole evening, 31b the code and Pi steps, 31c every change since yesterday. Prompts and replies: folder `gemini review`, outside this repository. Each point was checked in the code before it was accepted.
| From | Real, changed |
|---|---|
| 31a | **`forward`, `side`, `turn`: recording began before the robot was pushed back to its start, so a good run would have been a FAIL.** Now it starts after the mark is on the floor |
| 31a | `link`: motor power only after the cable of the ESP32 has been opened once. Lid opens for the tests by hand in `tray`. Red button before every tape measure. 1 kg into the tray before the motor power |
| 31a | Sheet: red button is tested with KCD4 on, X of the rollers seen from above, "does not sink" with the tray up, tipping before the tray comes down, eighth extra delivery, close the SSH window instead of the Wi-Fi |
| 31c | One more `Ctrl+C` while a delivery cleans up could leave `panel.py` and a goal of Nav2 behind |
| 31c | `deliver.py`: two quick `Ctrl+C` could still start the lift. Now it looks once more before it moves the tray |
| 31c | `estop`: a cut cable looked like "button not pressed", too few stops counted as LOOK. `tray`: the same. `lidar` stopped half way left ROS on |
| 31c | `panel.py`: two threads could write to the cable at the same time. `~/t off` could end before its cleaning. `square` stayed "not passed" after a stopped extra pair |
| 31b | `setup_pi.sh`: repairs a cut-off install, waits for a running update, asks no questions. B2 runs in `tmux`. Search texts without spaces at the end of a line |

| Not accepted | Why |
|---|---|
| 31b: `nav2_simple_commander` is missing on the Pi | It is there, `ros-jazzy-navigation2` brings it (`apt-cache rdepends` on the Pi) |
| 31a: `rmitbot_interface.cpp` gives up too early after opening the port | Opening does not restart the real ESP32 (measured today on the spare one: first data after 0.11 s, no start text). The row in C6 stays for the case that Harry's board does |
| 31a: motor power off before all four openings in `link` | Same measurement. Once is enough: wheels in the air, hand on the button |
| 31c: exit code of `deliver.py` after an error, a failed extra delivery makes `people` run again, crash of the check program without git | No harm, or wanted |

## F92: Gemini on the corrections themselves, round 32 (30 Dec 2026)
One new chat, only the changes since round 31. 12 points.
| Point | Decision |
|---|---|
| Nav2 may wait 1 s, the guard does not look meanwhile | **Real, the most important one.** Not the wait shortened to 0.3 s as it proposed (the map is up to 1.8 s late, Nav2 would give up again), but the guard made independent of Nav2 (F85, fix 4) |
| Shared memory is not cleaned after `kill`, because `day.py` itself still uses it | Real. It closes its own node first |
| Second start of `panel.py` could take the "ready" of the first | Real, cleared in between |
| `power`: timer could write into the closed port after `Ctrl+C` | Real, waits for it |
| `try_day.py` no longer noticed a drive in the wrong direction | Real, a capital letter. The tests n19 to n22 did not check the direction of `forward` and `side`, repeated |
| `setup_pi.sh` did not wait when Ubuntu updates itself at that moment | Real, waits |
| B4: `check` before the updates are stopped. Help text of `day.py`, one command in a README | Real, order and text corrected |
| `link`: motor power off before each of the four openings | Not taken, as in F91: opening does not restart the measured ESP32, wheels are in the air, hand on the button |
| Stop command does not end an update that is already running | On purpose, cutting an install in half is worse. The guide says: wait 5 minutes |
| `tmux` missing on the Pi | It is there |
| A1 changed at noon | Huy had not copied anything yet, `check_part_a.py` compares it |

## F93: nose along the corridor, and backwards into the dock (30 Dec 2026, asked by Huy after the hospital video)
Huy's wish, from `1_hospital_normal 1.mp4` (made in another Claude Code session whose DWB solution was never pushed): nose parallel to the corridor, 90 deg turn at the ward while it still moves, backwards into the dock with the tag in front.

**Measured before** (real Pi, pretend room, `experiments/pi_check/nose.py`): nose 9 to 11 deg off the driving direction in the corridor. At the dock 139 to 155 deg turned on the spot, 0 to 2 cm backwards, 11 s. The turn at the ward was already like the video.

**Cause, corridor:** Nav2 (MPPI) uses all the sideways speed that it may have. So the angle is $\arctan(v_{y,max}/0.5)$. This fits three measurements: 0.3 gave 28 deg (24 Dec), 0.1 gave 10 deg, 0.03 gives 3 deg.
**Cause, dock:** Nav2 drove nose first to within 20 cm, `line_up()` had to do all of the turn there.

| Change | Before | Now |
|---|---|---|
| `nav2_params.yaml`, `vy_max` | 0.1 | 0.03 |
| `deliver.py`, `TURN_AT` | Nav2 to the end | 0.9 m before the dock `line_up()` takes over, turns and slides at the same time |
| `decide.py`, `BACK` | 0.15 m | 0.4 m |

| Real Pi, all PASS | Nose off (middle) | Turned on the way | On the spot at the dock | Backwards | Dock error |
|---|---|---|---|---|---|
| p7, p8 (before) | 9 to 11 deg | 18 to 36 deg | 139 to 155 deg | 0 to 2 cm | up to 4 cm |
| p9, p10 (now) | 3 deg | 152 to 165 deg | 7 to 14 deg | 18 to 30 cm | 0 to 2 cm |

Time of a delivery with one person: 103 s before, 98 to 104 s now. Turn at the ward: no change (20 to 44 deg on the way, 9 s).
0.05 was not tried, 0.03 had no disadvantage. `TURN_AT` 0.7 was tried first: only 0 to 10 cm backwards in the VM.
**Assumption it rests on:** what is behind the robot in the dock does not appear in the 10 s after the lidar saw that place (F94).
**Compare later:** the DWB solution, when branch `school-pc` is pushed (Mon 4 Jan 2027). F67 (doorway) stays open until then.

## F94: Gemini on hallway and docking, round 33 (30 Dec 2026)
New chat, told only what Huy wants from the driving and which lines changed. 12 points, each checked in the code.
| Point | Decision |
|---|---|
| Backwards the mast hides a part, the program remembers nothing of what it saw there | **Real, the most important one.** `decide.py` remembers for 10 s what went behind the mast. `test_behind_mast.py`, post 0.6 m away: before 5 cm **into** it, now stops 9 cm before it. With nothing there both drive 40 cm |
| Between 0.9 and 0.5 m before the dock `decide.py` could push the robot along the old route because of a walking person | Real. `line_up()` sends an empty route first |
| A failed docking could repeat for ever: 40 cm backwards used up, nose already out | Real. `into_dock()`: 0.6 m out, turn, look at the dock, once more |
| Nav2 and `deliver.py` both send commands for a moment | Real, waits until Nav2 has ended |
| "Delivered" with the nose to the wall, or after a late map | Real. Checks place (15 cm) **and** angle (11 deg) in the dock. A late map does not count as "stands still" |
| Second start of the last command after 0.5 s hangs on the lidar | Real, moved to `step()`, which runs without lidar |
| First 2 s of a drive know neither 0.2 m/s nor `TURN_AT` | Real for the dock: already nearer than 0.9 m = no Nav2 at all. Not changed for the ward: `decide.py` brakes there |
| `power`: `Ctrl+C` between two lines could leave the lift running | Real, one line |
| Texts still said 15 cm, 26 cm | Real, corrected |
| Tag 16 is never seen in a delivery | Known, stands in the guide. The comment promised it, corrected |
| `vy_std` stays 0.2 | Not changed: measured 3 deg and no more jitter than before |
| `transform_tolerance` also for `bt_navigator` and the global map | Not changed: 0 times given up in 5 runs. The guide now says that only the part that follows the route waits |
| Ward: check the angle too, take over earlier | Not changed: 0 deg and 0 to 1 cm off in all runs. A person beside the robot can stop the turn there, then the tray still comes up |

## F95: after somebody stood in the dock, no delivery starts any more (30 Dec 2026)
**Seen:** real Pi, run p11: somebody stands in the dock for 40 s, leaves, the robot docks (PASS). The next delivery: "Blocked", it never moves, `Could not generate path`.
**Cause:** SLAM draws whoever stands still into its map as a wall. Two black cells stayed 18 cm from the middle of the dock, inside the robot's own outline (`results/pi_check_2026-12-30/pictures/p11 live map after map, box, people.png`). For Nav2 the robot stood in a wall.
**Fix:** `footprint_clearing_enabled: True` for the `static_layer` of the global costmap, one line in `nav2_params.yaml` (copied in A1). It is in the installed version 1.3.14. Where the robot stands is no wall.
**Proof:** run p12, same order, same person: all PASS, the delivery after it too (101 s).
**What stays:** a wall like that **beside** the robot, or in a doorway, is not removed. Then `~/t map` again (guide, help table).

## F96: Gemini on the corrections of F94, round 34 (30 Dec 2026)
New chat, only the changes of the last hour. 10 points.
| Point | Decision |
|---|---|
| The real lidar loses about 1 beam in 12 (`inf`). Each one deleted a remembered point behind the mast | **Real, the most important one, a fault of my fix.** `inf` straight behind counts as "not seen". `try_day.py` had no lost beams on the mast, so it could not show this, corrected |
| Nose out and nearer than 0.9 m: it would drive back without having looked | Real. Turns to the dock first, then docks |
| The place on the map can become too old between two lines, then the program ends with an error | Real, asked once and checked |
| Behind the mast a person counted as a thing: 12 cm instead of 22 | Real. The distance is remembered together with the point |
| Lidar fails while Nav2 is silent: 0.5 s longer blind | Real, `step()` looks at both |
| A wrong "0.9 m left" of Nav2 could start the docking far away | Real. The distance on the map must fit too |
| Somebody stays in the dock: it turns its back to them again every 25 s | Real. `dock_taken()`: it looks first, and waits with the nose to the dock |
| Tag check without the angle | Real, corrected, not used tonight |
| Sensor fault while docking | One line. Nothing sends `/health` tonight |
| `try_day.py`: person in the dock only in the first test | Real, corrected |

`test_behind_mast.py`, post 0.6 m away, 8% of the beams lost, smallest distance to the outline: version of 13:06 **5 cm into the post**, first fix 9 cm, now 14 cm.

On the Pi (p13), somebody steps into the dock in both deliveries: PASS, it waits with the nose to the dock, nearest 37 cm from the person. Before (p11, p12) 7 cm, because its corners turned beside them.

## F97: Gemini 35, the docking once more (30 Dec 2026)
New blind chat, only the changes since round 34. 7 points, each checked in the code.
| Point | Decision |
|---|---|
| Place on the map not known: `dock_taken()` answered "free" and it went in without looking | **Real.** Not known = not free, `into_dock()` waits up to 3 s for the place |
| The turn to look at the dock is blocked by somebody beside it: it went on backwards without having looked | **Real.** Checks its angle after the turn, else it tries again in 10 s |
| "Nose out" was measured against the dock's angle, not the direction to the dock | **Real** when it stands beside the dock. Corrected |
| Nav2 does not confirm the cancel within 3 s: return without a stop | **Real.** `halt()` first |
| Somebody in the dock before the robot is near: the map keeps a wall there and the robot tries for ever | **Real limit, not solved in code.** The robot stands still and says so. Guide, help table: `~/t map` again |
| `TURN_AT + 0.3` lets the docking start too far out for 40 cm backwards | Real. Now `TURN_AT + 0.1`, for both ways in |
| `spots()` uses an old lidar picture | Not changed: `decide.py` stops the wheels after 0.5 s without lidar |
| Edge of a 25 degree mast shadow, 0.8 to 1 m away | Not changed: the mast in the CAD model is 17 degrees to each side. **Rests on:** the real mast is not wider. The `air` tests show its shadow |

**Tested after these corrections:** Pi run p15 (somebody steps into the dock twice) and in the VM box, person, blocked way: all PASS. The two cases "turn blocked by somebody beside it" and "Nav2 does not confirm the cancel" were only read, not provoked. **Round 36** (only these corrections) got no answer at 14:26: Gemini's quota was used up. Claude read the lines once more and found nothing.

## F98: tray rises before the robot stands (30 Dec 2026), built, tested, OFF
**Huy's wish:** the tray may start near the ward, not only at a full stop. **His original video:** it starts just after the stop (2:49 standing, 2:51 tray +3 cm, 0.00 m/s), and stays down at the dock.
**The proposal:** "only when parked" (DI5, DI6, O5, the risk of a caught finger). It names no distance. So `RAISE_AT = 0.0` in `deliver.py`.
**With another number:** the tray starts that many metres before the ward, and the robot stays at 0.2 m/s until the tray is down again, also when the way gets longer (that was the reason to take it out in F64). The badge is asked for only when the top switch says "up".

| Pretend robot | Tray leaves the bottom | Fastest while the tray is not down | Tray when it stands |
|---|---|---|---|
| start at 1.5 m (Pi p16, VM) | 1.3 m before | **0.48 to 0.50 m/s**, it was still braking | up |
| start at 1.0 m (VM) | 0.95 m before, at 0.20 m/s | 0.21 m/s | up |

Somebody stepped in front while the tray rose (`FAULT=at_door`): waited, went on, no contact. Saves about 6 s per delivery. **Lesson:** p16 said PASS, only the printed speed showed the fault.

## F99: a wrong AprilTag at the dock is believed (30 Dec 2026), OPEN, not active tonight
**Read in the code:** `line_up()` and `into_dock()` take the distance from tag 16 without comparing it with the map. Tag 16 at another place, or moved: the robot follows it, up to 20 s at 0.15 m/s, and `into_dock()` can say "in the dock" at the wrong place. `decide.py` still keeps it off things. A half-covered or damaged tag is no danger: `max_hamming: 0` rejects it, then the map counts.
**Tonight:** no camera program runs in a delivery, only the map counts.
**Fix when the camera is used:** ignore the tag when it differs from the map by more than about 0.3 m (the map is 2 to 7 cm off in the simulation).
**Also open against the proposal:** the check of the room by the door tag (DI10, D4.2, V3) is not in `deliver.py`.

**30 Dec, 16:25:** now switched by the optional last test `early` (`RAISE_AT=1.0` from `day.py`), 0 in every other delivery. Three runs PASS: from `Approach` to `Badge` 11.3 to 12.6 s against 18.0 s (one normal run).

## F100: it backed into somebody who walks into the mast's shadow (30 Dec 2026, Gemini round 36), fixed
**Found by** Gemini (blind room, prompt `36b`), by reading `decide.py`. **Measured by Claude** with a new test, `experiments/delivery/test_walk_behind.py`: the robot drives backwards at 0.15 m/s, a leg comes from the side, 0.6 m behind its start.
**Cause:** `self.hidden` remembers a point only when its own place gets dark. Somebody who walks is already one step further, in the dark, and at their old place the lidar sees the wall. So they were forgotten.

| Leg | Before: nearest | After: nearest |
|---|---|---|
| 0.3 m/s, stops behind the robot | 7 cm | 9 cm |
| 0.5 m/s, stops behind the robot | **touched** | 35 cm |
| 1.0 m/s, stops behind the robot | **touched** | 22 cm |
| 1.4 m/s, stops behind the robot | **touched** | 18 cm |
| 0.5 m/s, walks past | 15 cm | 35 cm |
| 1.0 m/s, walks past | 17 cm | 22 cm |

**First fix (table above, right column):** somebody walks within 1.2 m in the rear 90 degrees, then no driving backwards for 4 s. **Not enough (Gemini round 37):** it still turned and slid, `line_up()` did not give up after 1.5 s, the 4 s ran out and it drove backwards after all. Measured with the real docking movement: touched in 2 of 6 cases.

**Second fix:** stand completely still for those 4 s, unless turned more than 57 degrees. Touched nothing in the small test and passed the deliveries. **Not good (Gemini round 38, read in the code):** it would also freeze in a corridor instead of stepping aside, at the door without turning to it, and at the dock because the person with the red button walks behind it. Never copied to the robot.

**Third fix:** `somebody_behind()`: only the part "backwards" is taken away, for `BEHIND = 20` s, and only while the place where somebody last walked is still behind the robot. Turned away from it, the lidar sees them again. 20 s = the time limit of `line_up()`, so the rule cannot run out while it still tries. Then `into_dock()` drives 0.6 m forward, looks, and tries again.

| Leg stops behind the robot | First fix | Third fix |
|---|---|---|
| 1.0 m/s, robot turning from 40 deg, 10 cm aside | **touched** | 18 cm |
| 1.4 m/s, robot 10 cm aside | **touched** | 24 cm |
| 0.5 m/s, robot turning from 90 deg | 18 cm | 18 cm |
| 1.0 m/s, robot turning from 90 deg | 11 cm | 12 cm |
| 0.3 m/s, robot straight | 9 cm | 30 cm |
| 1.0 m/s, robot turning from 60 deg, 30 cm aside | not run | 17 cm |
| 0.7 m/s, robot turning from -60 deg, the leg is in the shadow all the time | not run | **touched** |

**The last line cannot be solved with this lidar:** nothing ever sees that person. So the rule for tonight: nobody within 1 m of the dock when it comes home.
**Complete deliveries, pretend robot in the VM** (`results/day_test_2026-12-30/third fix, x6 *.csv`): somebody walks behind it at the dock and stands there 15 s (`FAULT=walks_behind`), the person with the red button 0.9 m behind it all the time (`FAULT=follows`), normal, tray, 3 x early: all PASS, nothing touched. The person who walked in came within 3 to 4 cm of the robot. The same test with the second fix said "touched", but there the person came when the robot already stood in the dock: a fault of the test, corrected.
**Added after Gemini round 39:** it remembered only one person, so the one with the red button could overwrite the one at the dock (real, tonight's situation). Now a list of all places of the last 20 s, and only those within 1.5 m of the robot count, so somebody passed 8 m back does not block it at the door.
| Not changed after round 39 | Why |
|---|---|
| One step of less than 0.4 m out of standing still into the shadow | Would need "everything of a person's size is a person", then furniture stops the docking. The 1 m rule covers it |
| `early`: lift fault during the last `line_up()` | The lift has already stopped, the robot moves at 0.15 m/s for some seconds |

**Gemini round 40 (this last version): "no showstopper that breaks normal deliveries or causes permanent standstill".** Programs frozen at 17:30.
| Still open, on purpose | Why |
|---|---|
| Seen for less than 0.5 s, or one short step into the shadow: not noticed | Not worse than before. The 1 m rule |
| Somebody walks 1.0 to 1.4 m beside the dock while it turns: it breaks off and tries again, about 20 s | The safe side. Only waiting |
| Turning round right in front of somebody who stands hidden less than half a metre behind it: the corner comes 7 cm nearer | Rare, the 1 m rule |
| With somebody 0.7 m behind it, it cannot drive back onto its mark at the ward | Runs with the person with the red button: 3 to 4 cm off, limit 10 cm |

**Last version, complete deliveries** (`last version, x7 *.csv`): normal (person, box, blocked way) and the person with the red button (person, box) all PASS. With both people (`FAULT=follows,walks_behind`): `people` PASS, **`box` FAIL, touched at about 0.1 m/s**. The recording (`experiments/day_test/who_touched.py BAG`) shows why: the robot turned clockwise at 34 deg/s, the person walked in from the same side at 0.8 m/s and stayed in the turning shadow. Only the edge of the leg was seen for about 0.5 s. A track needs more than 0.5 s and 0.4 m to count as a person.
**This is a limit of a lidar behind which a mast stands, not solved.** Honest for the report: the robot cannot promise "never touches" for somebody who walks into the dock behind it. Tonight a rule for people covers it: nobody within 1 m of the dock. Later: a sensor that looks backwards.

**Not run on the Pi.** Only `decide.py` and `deliver.py` changed since Pi run p18.

**Other points of round 36**
| Point | Decision |
|---|---|
| `early`: a start less than 1.5 m from the goal lifts the tray while it still brakes from 0.5 m/s | **Real.** First 1 s of slow driving, then the tray |
| `early`: lift stopped with `x` while driving, the robot drives on to the door | **Real.** Stops at once, also while Nav2 has no way (round 37) |
| `day.py`: the speed with the tray up was not counted once panel.py said `unknown`, and not checked in `blocked` | **Real.** Corrected, also the time when it approaches twice |
| `FAULT=at_door` could not happen any more | **Real.** Now in `early` |
| No wait for the place on the map after the turn in front of the dock | Real, 1 line |
| `dock_taken()` with an old lidar picture | Not changed: `decide.py` stops the wheels without lidar |
| `line_up()` ends after 20 s while still moving: the tray starts within 0.3 s of the stop | Not changed: only when it swings for 20 s. `day.py` then says FAIL |
| Wall 25 cm beside the dock and the map 10 cm off: "dock taken" | Not changed: the map test fails at 10 cm |

## F101: the Wi-Fi of the Pi is gone, and the Pi does not know it (30 Dec 2026), protection on the Pi, cause not proven
**Huy:** no connection at about 18:24, a restart of the hotspot did not help at once, so the plug was pulled.

| Time | Laptop (Windows Wi-Fi log) | Pi (journal) |
|---|---|---|
| 11:55:01 | drops the Pi | nothing |
| 11:55:53 to 58 | hotspot stopped by hand | only now "disconnected" |
| 18:23:35 | | last login ends normally, the Pi answers |
| 18:23:52 | drops the Pi | nothing |
| 18:24:26 to 29 | hotspot stopped and started by hand | only now "disconnected", then no more lines (power off) |
| 18:25:44 | the Pi is back after its start | four times "rejected" (status 16) before it was let in, 34 s |

- **Seen:** two drops in about 7 hours of hotspot on 29 and 30 Dec. Both start at the laptop, both times the Pi believes that it is still connected. Then it never searches again.
- **Not the cause:** signal (-26 dBm), low voltage (`throttled=0x0`), a crash of the Pi, the automatic switching off of the hotspot (`PeerlessTimeoutEnabled` is 0).
- **Likely, not proven:** hotspot of Windows with an Intel card (AX211, driver 23.80.1.3). Users report the same with the AX201: thrown out after some minutes, the device still says "connected". Intel could not repeat it and named no fixed driver. In our case the Pi was not idle: it had answered 17 s earlier.
- **Makes it worse:** the Wi-Fi chip of the Pi sleeps (`power_save on`). Ping over 45 s: mostly 4 to 48 ms, once 310 ms, that is three beacons of 102 ms. A sleeping device can miss the message that it was thrown out.
- **Protection:** `experiments/robot_tests/wifi_fix.sh`. No more sleeping, and every 3 s the question whether the hotspot still answers. Windows does not answer a ping, but it answers ARP. Four times no answer: connect again. **Assumption:** the drop is only one-sided and the hotspot itself still works.
- **Tested on the Pi, without changing anything:** silent partner: reacts after 16 s. Real hotspot: no false alarm in 50 s. **With the password (Huy, 18:39):** silent partner noticed after 16 s, connected again 7 s later, same address, and the test went on in `tmux`.
- **Measured at 18:43, power saving off:** 45 of 45 pings answered, longest 39 ms (before: 310 ms). The middle is the same, 6 ms against 5 ms, so only the long gaps are gone. One measurement of 45 s each. The watchdog needs 0.7% of one core and gave no false alarm in 3 minutes.
- **Still open:** whether it catches a real drop. Look tonight: `journalctl -u wifi_keep`.
- **A drop does not stop the robot:** ROS on the Pi runs with `LOCALHOST`, the tests run in `tmux`. Only the keys for the lid and the badge do not arrive in that time.
- **New address after a restart** (`.44`, then `.123`): the name `pi.mshome.net` always works with the hotspot of Windows.
- Sources: Intel Community threads 110519 and 114135, flaviof.com "five wrong theories about a raspberry pi wifi problem" (power saving off made it faster but did not end the drops, a watchdog did help).
**30 Dec, 19:05, first real drop:** the watchdog saw four missing answers from 19:04:55, connected again at 19:05:07, "not connected yet" at 19:05:28, then silent, so the connection was back. About 40 s. Whether anybody touched the laptop then is not known. The cause of the drop is still not proven.

## F102: it hesitates beside things that do not walk (1 Jan 2027), cause measured, change proposed, NOT in the robot yet
**Huy:** in the films of 1 Jan the robot is hesitant around obstacles and people.
**Cause, from the recordings:** `decide.py` took the speed of a thing from two points 0.5 s apart. One hidden leg, or the clothes rack from another angle, moves the middle by 30 cm = 0.6 m/s "walking". In a laundry room with one real person, `box` had 161 different "persons" after the first 10 s. Nav2 itself wanted to drive all the time. Never seen in simulation: the rooms there have smooth boxes and no clothes rack.

| Version of `speed()` | `box`, real recording: held back of 44.1 s, switches | `empty`, of 32.1 s | 400 meetings (used to choose): touched, smallest gap, not through |
|---|---|---|---|
| two points (now) | 7.3 s, 24 | 1.9 s, 8 | 0, 3.8 cm, 84 |
| mean of two halves | person rule 1.0 s, 2 | person rule 0 s, 0 | 0, 4.3 cm, 61 |
| the same, and only things on floor that was free before | person rule 1.0 s, 2 | person rule 0 s, 0 | **3 touched**, 37 (rejected) |
| median of steps over 3 pictures | 2.3 s, 2 | 1.0 s, 0 | **1 touched**, 64 (rejected) |
| **median of steps over 2 pictures (proposed)** | **2.3 s, 2** | **1.4 s, 2** | 0, 1.1 cm (robot stood), 74 |

**600 new meetings, not used to choose:** now 2 touched, 122 not through, mean 23.4 s. Proposed: 1 touched, 96 not through, mean 22.8 s. 1 against 2 is luck, so: not worse as far as this shows, not "safer".
**Whole delivery with the pretend robot and somebody who walks across (`people`), proposed version:** PASS, 83 s, 0.29 m or more from everything, one "stand still" per meeting and then "go on". One run.
**Price:** notices somebody who starts to walk at 1 m/s after 0.55 s instead of 0.17 s.
**Not shown:** driving time (the replay cannot), people with a walker or a wheelchair, the real robot. Two real recordings only.
**Left over:** 2.3 s in `box` and 1.0 s in `empty` come from `guard()`, the distance keeper. Not touched: it is the part that protects people.
Tools: `experiments/replay/replay.py` (real recording) and `experiments/delivery/try_decide.py` with `LEGS=1` (people). Steps: `instructions/hesitation_steps_for_huy.md`. Gemini 45 (would not average, wants a mask of the map) and 47 (claims must be smaller).

## F103: "Load map" says 0 % although the robot stands right (1 Jan 2027, pretend robot on the Pi), fixed
**Seen:** with the robot exactly at its start, the page refused the map: "0 % of the lidar points lie on a wall".
**Cause, from reading `load()`:** it asked once, 3 s after loading. On the busy Pi there was no place on the map yet for the newest lidar picture, so `fit()` had no answer, and no answer was written as 0 %.
**Fix:** `load()` in `day.py` asks for up to 15 s and takes the first answer of at least 70 %. Without any answer it says "nothing could be compared". Same Pi, same place after it: 100 %.
**Not shown yet:** the same on the real robot.

## F104: three wrong instructions on the test page (1 Jan 2027, found while checking all words), fixed

Found by reading every text against the code, with Gemini (reviews 65 to 67). Never met on the robot.

1. **`lift`, limit switches:** "Press it now (20 s)" was only printed, the page showed "Running". Nobody would have pressed the switch, and the test would have failed after 20 s. Now it is a card (`lift_press`). The same for "this switch is not tested" (`lift_untested`).
2. **`nobadge`, no collection:** at the goal the page said "Remove the item". In this test nobody may touch the robot. Now it says so.
3. **Sensor fault during a delivery:** the card said only "check the cable", with the motor power on. Now: power off, check, power on again BEFORE "Continue". The order matters: a drive command with the power off is stored, and the robot jumps later.

Checked with the pretend robot, not on the real lift.

## F105: no measurement could be typed on the test page (1 Jan 2027, in the page since 19:39, commit `509b47a`), fixed

- **Seen:** Huy missed the measurements. Typing into a field with the real keyboard left it empty.
- **Cause:** `onkeydown = e => e.key == 'Enter' && ...` returns `false` for every other key, and a handler that returns `false` tells the browser to ignore the key. My earlier checks sent the answers over HTTP and never typed, so they could not see it.
- **Fix:** the handler returns nothing. Checked with real key presses: `drive` saved "stopping distance 12.5 cm by tape", `empty` kept "3.5" from the goal to the end.
- **Results of last night are not touched:** they were typed in the terminal.
- **Rule:** a page is checked by typing and clicking, not only over HTTP.

## F106: "Manual driving" threw a loaded map away (1 Jan 2027), fixed

The page says "drive it back with Manual driving" when the robot is not at its start. That test started ROS again without the map, so "Load map" was needed afterwards. Now a running map stays, as in "Make map". Checked with the pretend robot: 0.73 m away, `empty` refuses, driven back by keyboard, `empty` runs. Assumption: the giving way of `decide.py` may also slow down driving by hand. For a stopping distance test, start without a map.

## F107: the face and the voice, faults found while testing (2 Jan 2027), fixed before the first use

- **Talks during STOP:** a STOP runs for a moment through "Return" and "Raise tray", so a tray sentence slipped in, and "I have stopped" came twice. Now a step must last 0.5 s. Checked with a scripted robot: once.
- **Wrong sentence while it waits:** path free again and a person near at the same moment gave "I am on my way". Now giving way wins.
- **Side of the person:** "keep left / keep right" is only true for somebody who walks towards the robot. `decide.py` does not say that yet, so the page says "I am moving aside". Change for Huy in `instructions/face_and_voice.md`.
- **Two faces were creepy** (Huy and a friend). Reasons and sources in the same file.
- **Not seen yet:** smooth motion. This virtual machine draws only 7 to 10 pictures per second (no graphics chip), an empty page 51.

## F108: long messages from two threads could mix (2 Jan 2027), fixed
`day.py` sends each message to the page as one line, from several threads. Lines longer than the buffer (map, webcam picture) are written in pieces. Test with four threads: 1201 of 6000 lines damaged. One damaged line ended the reader in `screen.py`, so the page would have stood still. Not seen in a real run. Now one lock around every write (0 of 6000 damaged), and `screen.py` skips a damaged line. Found by Gemini, measured by Claude.

## F109: the test `forward` stopped a wheel that was only slow to start (2 Jan 2027), fixed in `day.py`
- **Seen:** two runs of `forward`, both STOPPED with "a wheel does not turn, or turns the wrong way". Run 1 after about 0.2 m, run 2 after about 0.7 m (wheels). Each stop ends the whole test, so the next start began with run 1 again.
- **Run 1, too strict:** on the floor the wheels needed 0.66 to 0.72 s to reach 30 % of the wanted speed (in the air 0.42 s, `kill`, 1 Jan). The limit was 0.7 s. Now 1.2 s until all wheels have turned once, after that 0.7 s as before.
- **Run 2, a real fault:** the front left wheel fell from 6.6 to 0.2 rad/s within 0.2 s, for 0.8 s. All wheels got slower, the robot turned left. After the stop it came free and reached 17.6 rad/s: the speed control of the ESP32 had stored power. The gyro turned about 64 deg in all.
- **Also:** the rear left wheel reached 77 % of the wanted speed, on 1 Jan 101 to 107 %.
- **Checked:** `results/forward_2027-01-02/replay.py` runs the real `drive()` with both recordings: old stops both, new stops only run 2, at the same moment. A wheel that is dead from the start is stopped after 1.3 s instead of 0.8 s. Not run on the robot yet.
- **Again in `side` at 16:22, same limit:** front left and rear right needed 0.78 s, the other two 0.68 s, all in the right direction. Replayed: old stops, new goes on. The Pi still had the old program.
- **Found on the way:** the result line of `forward` measured the way after the questions, when somebody had pushed the robot back (0.704 m instead of 1.027 m). The judgement itself uses the recording and was right. Fixed.
