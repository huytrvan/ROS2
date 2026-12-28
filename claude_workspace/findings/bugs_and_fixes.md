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

## F54: the past team's webcam calibration is wrong (24 Dec 2026), OPEN until ours is measured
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
