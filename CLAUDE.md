# Session context for the rmitbot / ExcelBot ROS 2 workspace

Written 2026-12-16 (updated 2026-12-17, 19 and 20). **Section 10 and `claude_workspace/log.md` are the newest state: read them first** (section 9 is partly stale: `--sim 2`, `--tip` and `--path` have since run on Mint, logs moved to `logs/`).
Read it fully before touching anything. Trust the code over this file if they disagree,
and re-verify before acting on "current state" claims.

**Newest, 31 Dec 2026: start with `claude_workspace/handover_30dec_robot_evening.md`** (first evening on the real robot: open problems, what to do next).

## 1. What this project is
- RMIT ED3 team project: **ExcelBot (`rmitbot`)**, a mecanum-wheel mobile base with a vertical lift/tray
  (hospital-style delivery robot). Course material comes from Dr Vu (lessons 1-8, ROS 2 **Jazzy**,
  **Gazebo Harmonic = `gz sim` 8**, `ros_gz`, `gz_ros2_control` 1.2.20, `ros2_control` Jazzy).
- Duy's ED3 CAD values (`ED3 (Duy)` comments in the xacro) were merged into the course URDF.
- The user (Huy) wants Gazebo as a **dynamic tipping sanity check** (accel/braking/push/strafe reversal,
  tray at 0.5 m and 1.0 m) plus a **lift they can raise and lower from keyboard and Xbox pad**.
  Gazebo supplements, it does not replace, the CAD tipping math and the physical 15 N push test (U18).

## 2. Layout
`/home/huy/Downloads/ROS2/` = **one git repo** (branch `main`, remote `origin` = github.com/huytrvan/ROS2, public).
- `lesson1_ws` .. `lesson8_ws`: independent colcon workspaces (`src/` committed; `build/ install/ log/` ignored).
- `run_colcon.bash`: `pkill -f "gz sim"` (kills ALL gz sims, intended), then `rm -rf build install log` and
  `colcon build --symlink-install` in one workspace. From any folder: `bash run_colcon.bash --lesson 3` (or just `3`;
  also `rmit`). With no argument it builds the `lessonN_ws` you are in (`source ../run_colcon.bash`), as before.
- The original per-lesson course repos (clones of github.com/ROS2-rmitbot/lessonN_ws, tracked build output)
  had their `.git` moved, not deleted, to `~/Downloads/ROS2_old_git/lessonN_git`. Restore by moving back.
- Commit trailer used: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Commit and push only
  when the user asks.

### Lessons (purpose -> done when -> what to carry over)
| # | Purpose | Done when | Carry over / update |
|---|---|---|---|
| 1 | Description: URDF/xacro, RViz, Gazebo spawn (`rsp`/`rviz` launches) | `check_urdf` passes, robot stable in Gazebo | prismatic lift, real inertials, skid collision box, track width |
| 2 | `ros2_control` + `mecanum_drive_controller`, keyboard/Xbox teleop, bringup | controllers active, drives x/y/yaw, lift moves with a ramp, wheel accel limits, tipping tests (3 payload cases) | see section 4 |
| 3 | IMU (`rmitbot_imu.xacro`, `/imu` bridge) + `robot_localization` EKF | `/imu`, `odom->base_footprint` from EKF (set controller `enable_odom_tf: false`), drift test | lift joint + masses; log roll/pitch for tipping |
| 4 | Lidar (`rmitbot_laser.xacro`) + `slam_toolbox` + worlds | `/scan` verified, map saved, `map->odom` | lift carry-over; **fix `slam.yaml`** (see gotchas) |
| 5 | Nav2 (Theta*, DWB, costmaps, `twist_mux`) | goal reached, recoveries ok | keep DWB limits = tipping-safe limits |
| 6 | Camera + AprilTag (`rmitbot_vision`) | image/info bridged, tag detected | camera is a child of `base_link`; re-parent to the carriage if it must ride the tray |
| 7 | Real hardware: Arduino/ESP32 firmware (PlatformIO) + `RmitbotInterface` ros2_control plugin | builds/flashes, encoders + wheel loop, controller manager on hardware, `use_sim_time` false | the plugin must export the lift joint if the xacro lists it |
| 8 | Real-robot bringup (`/dev/esp32`, EKF, teleop) | full stack on robot | same lift decision; `controller`/`localization` are commented out in its bringup launch |

Only lesson 2 has been worked on. Lessons 3-8 still use starter masses and a **fixed** lift. Their URDFs
all parse (`check_urdf`). `lesson3_ws/install` has no `rmitbot_description`, so lesson 3 was never built.

## 3. State of lesson2_ws (what was done this session)
Packages: `rmitbot_description`, `rmitbot_controller`, `rmitbot_bringup`.
- `urdf/common_properties.xacro` holds materials; the duplicates were removed from `rmitbot_platform.xacro`
  (duplicate material names made `check_urdf` fail, so nothing would load).
- `urdf/rmitbot_lift.xacro`: `lift_carriage_link` + **prismatic `lift_carriage_joint`** (axis +Z, parent
  `base_link`, origin z 0.3515, `lower=-0.01 upper=0.5 velocity=0.1 effort=100`; joint 0..0.5 = carriage
  floor 0.4..0.9 m above the ground).
  `lower` is deliberately -0.01, see gotcha G1. Joint value = metres above the lowest position, not height
  above the floor (carriage floor is about 0.19 m above ground at joint 0).
- `urdf/rmitbot_ros2_control.xacro`: wheel velocity interfaces (+/-30 rad/s) plus lift joint with
  `position` command (min 0, max 1) and `position`+`velocity` state interfaces.
  Stray prose on line 4 (outside an XML comment) is from the original lesson and harmless.
- `config/rmitbot_controller.yaml`: controllers `joint_state_broadcaster`, `mecanum_drive_controller`,
  `lift_controller` (`position_controllers/JointGroupPositionController`, `joints: [lift_carriage_joint]`).
  The block name must equal the registered controller name.
- `launch/controller.launch.py`: separate `lift_controller_spawner` (kept apart from the mecanum spawner on
  purpose, for fault isolation); both spawners are in the `OnProcessExit(joint_state_broadcaster)` list.
- `scripts/rmitbot_teleop_keyboard.py` (installed via `install(PROGRAMS ...)` in CMakeLists; deps in
  `package.xml`; used by `launch/teleopkeyboard.launch.py` in an `xterm`): copy of `teleop_twist_keyboard`
  (BSD, header kept) plus **`r` raise / `f` lower**, 2 cm per press, clamped 0..0.5, starts from measured
  `/joint_states`, stops the base while lifting, prints a live target/measured line. Publishes the goal
  (`std_msgs/Float64`) on `/lift_goal`. Params: `lift_joint`, `lift_topic`, `lift_step`, `lift_min`, `lift_max`.
- `scripts/lift_ramp.py` (node `lift_ramp`, started by `controller.launch.py`): robot-side trapezoidal motion
  profile. `/lift_goal` -> clamp 0..0.5 -> ramped setpoint on `/lift_controller/commands`
  (`lift_ramp:` block in the yaml: 0.05 m/s, 0.1 m/s^2, 50 Hz). Anything that moves the lift should publish
  to `/lift_goal`, never straight to the controller.
  Keyboard focus must be on the xterm window.
- Verified: lift follows `r`/`f` in the GUI sim and in isolated headless runs (goal -> ramped setpoint -> joint).
- `mecanum_drive_controller` has rate limiters in the yaml (0.5 m/s^2 linear, 1.0 rad/s^2 angular).
  **`max_deceleration` must be NEGATIVE**; a positive value makes the controller fail to init, the spawner
  dies and the robot silently does not move. It subscribes to `TwistStamped` (not `Twist`) on `/cmd_vel`.

## 4. Open TODO (priority order)
1-3. DONE: lift follows keys in the GUI sim; wheel accel limits in the controller yaml; lift ramp as the
   robot-side `lift_ramp` node (see section 3). Keep controller limits, DWB limits and tipping math consistent.
4. **Xbox lift buttons.** `teleop_twist_joy` only publishes Twist, so add a small node subscribed to `/joy`
   (edge-detect presses; `joy_node` autorepeats at 20 Hz), publishing goals to `/lift_goal` (the ramp node does the rest). Avoid buttons 6/7
   (LB/RB in `config/xbox_teleop.yaml`); D-pad is usually an axis. Start it from `teleopjoy.launch.py`.
   Find indices with `ros2 topic echo /joy`. `joy_teleop` is not installed.
5. **Masses/inertials.** (Superseded by section 8: real Fusion masses, 9.89 kg empty.) Current URDF sums to about 6.1 kg (base_link 3.928 + carriage 0.891 + electronics 0.7
   + 4 x 0.1507). User's CAD says **13.49 kg**: base 6.90 (CoM z 0.08), mast 3.58 (0.57), tray+tote 2.01
   (~0.55 at 50 cm, ~1.05 at 1.0 m), payload 1.00 (0.57 / 1.07), total CoM height ~0.32 m (tray 50 cm) /
   ~0.43 m (tray 1.0 m); optional +3 kg steel ballast plate. The user said "assume the masses are right".
   Expose `payload_mass` as a xacro property and run three cases: empty (~12.3-12.5 kg), rated (1 kg),
   proof (2-2.5 kg). Put payload on the carriage so CoM rises with the lift. Inertias must match mass/box
   (no zeros or 1.0 placeholders). Carriage `effort` 100 N is generous: carriage alone is 8.7 N.
6. **Geometry check.** URDF uses half-track 0.1605 (track 321 mm), half-wheelbase 0.12 (240 mm). User notes
   say track **356 mm**. Ask which is right; the tipping pivot lines depend on it. Also no anti-tip skid
   collision box yet (notes: 194 mm behind centre, 10 mm above floor).
7. **Lidar test** (lesson 4 already has it all: RPLIDAR-A1-like gpu_lidar, 301 samples over 300 deg, 0.15-12 m,
   10 Hz, noise 0.01, `/scan` bridged). Test there first, then port `rmitbot_laser.xacro` + `laser_link.STL`
   (+ `/scan` in the bridge) to lesson 2. Checks: `ros2 topic hz /scan` about 10, 301 samples, RViz LaserScan on
   `laser_link` (best-effort QoS), known wall distance, rear +/-30 deg gap. Mesh clearance to the carriage at
   joint 0 is about 17 mm. `gpu_lidar` can misbehave in a VM.
8. Port the lift joint + `ros2_control` block + controller + accel limits + masses to lessons 3-8.
   In lessons 7/8 the lift joint must be exported by the firmware plugin or left out of the hardware block.
9. Tipping-test plan: Lesson 2 = main dynamic tests (sudden accel, hard brake from 0.5 m/s, strafe reversal,
   tray at 0.5 m vs 1.0 m, threshold strip 10-12.7 mm). Lesson 3 adds the IMU for roll/pitch logs (PlotJuggler is
   not installed). Gazebo models mecanum rollers as spheres with `mu2=0`/`fdir1`; it will not capture roller
   vibration or bracket flex, so real weighing and the U18 push test remain the proof.

## 5. Gotchas learned the hard way
- **G1 (the big one): a joint resting exactly on its limit is locked by Gazebo (DART limit constraint) and
  ignores ALL commands** (position or velocity). It looked like a controller bug. Keep `lower` slightly below
  the rest position (`-0.01`) and enforce the real floor in the command-interface `min`. Setting `lower=0.5`
  while the joint starts at 0 also makes the model snap 0.5 m at spawn (kicks the mast; RViz and Gazebo then
  disagree about the lift height).
- **G2:** `gz_ros2_control` implements a `position` command interface as
  `target_velocity = position_proportional_gain (default 0.1) * (cmd - pos) * update_rate`
  applied as a Gazebo velocity command (source: `gz_system.cpp`, jazzy branch). No motion profile, no
  trajectory smoothing. Log line "Enforcing command limits is disabled": URDF `<limit>` is NOT used as a
  command limiter by ros2_control here.
- **G3: stale simulators.** Two `gz sim` servers at once produced two `/controller_manager` nodes and spawner
  errors ("Controller already loaded", "no controller with this name exists"). Check
  `ros2 node list | sort | uniq -c` (all counts 1) before blaming config. Launch from ONE entry point:
  `ros2 launch rmitbot_bringup rmitbot.launch.py` (Gazebo + RViz + controllers after 3 s + keyboard).
  `ros2 control list_controllers` with nothing launched just waits; that is normal.
- **G4: xacro vs yaml.** `rmitbot_ros2_control.xacro` = hardware description (which joints, which command/state
  interfaces, limits; swapped for the real robot plugin in lessons 7/8). `rmitbot_controller.yaml` = controller
  software config (which controllers, which joints/interfaces they claim, gains, frames, limiters).
  A controller can only claim an interface the xacro exports. Names (registration, parameter block, spawner
  argument) must match exactly. A typo in the plugin type string is the usual failure; list valid types with
  `ros2 control list_controller_types`.
- **G5:** `slam.yaml` in lessons 4-6 has `scan_queue_size: 100 // from chatgtp` style lines (also
  `transform_tolerance`, `transform_timeout`). `//` is not a YAML comment, so those values become strings; fix
  before using SLAM. Not yet fixed.
- **G6:** The spawner accepts several controller names, but sharing a spawner couples failures and shares
  `--controller-ros-args` remaps. The mecanum remaps are mecanum-specific; the lift spawner has none.
- **G7:** Editing xacro under `--symlink-install` takes effect on relaunch (robot_description is re-read), but
  Gazebo must be restarted to respawn the model. Python scripts installed via `install(PROGRAMS)` need a
  rebuild only when first added.
- **G8 (tooling):** do not use `pkill -f "<pattern>"` from an agent shell when the pattern also appears in your
  own command line (it kills your own shell). `run_colcon.bash` kills every `gz sim`, including the user's.
- **G9 (20 Dec 2026): named wheel collisions kill the mecanum friction.** `rmitbot_gazebo.xacro`'s unnamed
  `<gazebo reference="..._wheel"><collision>` (mu2 0, fdir1) merges only into a collision with the default name;
  Duy's platform has `<collision name="wheel">`, so `gz sdf -p` drops it silently (no `fdir1` in the SDF) and the
  robot cannot strafe in Gazebo (odom 0.79 m sideways, Gazebo 0.00 m; turns 35% too fast). Fix: unnamed wheel
  collisions (verified: odom = Gazebo within 1.5 cm). In all 12 workspaces since the 17 Dec cascade; the test checks it offline.
- **G10 (20 Dec 2026): RoboStack solver drift.** Naming the core list stops removals, not upgrades: an extra moved
  libabseil 20260526 -> 20260817 and `ros_gz_bridge`/`gz_ros2_control` stopped loading (`libabsl_hash.so.2605.0.0`
  not found). Repaired by installing the core list plus `libabseil=20260526.0`; extras now use `--freeze-installed`.
- Wheel `joint_states` showed about +/-6.3 rad of rotation right after spawn and the model sat about 11 cm /
  6 deg off the origin: the spawn kick from G1. Re-check idle `/odom` drift after the fix.

## 6. How to test headless without disturbing the user's sim
Use an isolated ROS domain and Gazebo partition (the user's GUI sim stays untouched):
```
export ROS_DOMAIN_ID=77 GZ_PARTITION=exp_isolated
source /opt/ros/jazzy/setup.bash; source <ws>/install/setup.bash
export GZ_SIM_RESOURCE_PATH=<ws>/install/rmitbot_description/share
gz sim -s -r -v 2 empty.sdf &                       # server only, no GUI
ros2 run ros_gz_bridge parameter_bridge /clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock &
ros2 launch rmitbot_controller controller.launch.py &
ros2 run ros_gz_sim create -topic robot_description -name rmitbot
# wait ~20 s, then:
ros2 control list_controllers
ros2 topic pub --once /lift_goal std_msgs/msg/Float64 "{data: 0.15}"
ros2 topic echo /joint_states --once
```
Run it under `setsid` and kill by process group afterwards. For URDF experiments, copy the two packages to a
scratch workspace and `colcon build --symlink-install` there; never edit the user's files for an experiment.
Offline checks that worked well: `xacro <urdf.xacro> > x.urdf && check_urdf x.urdf`, `gz sdf -p x.urdf`,
`ros2 topic echo /controller_manager/introspection_data/full --once` (shows command/state interface values),
and `gz topic -e -t /world/empty/dynamic_pose/info -n 1` (true link poses).
Useful live checks: `ros2 control list_controllers -v`, `ros2 control list_hardware_interfaces`.

## 7. Update 2026-12-17 (Course Tutor study session: lessons 9-11, Harry's firmware, rmit_ros2_ws)
Added from a study-project session. Verify against the code before acting.

### 7.1 Lessons 9-11 and other repos
- `github.com/ROS2-rmitbot/lesson9_ws` and `lesson10_ws` exist (Dr Vu's starter, pushed 18 Nov 2025). Their `src` is copied to
  `Sources/ROS2/lesson9_ws` and `lesson10_ws` in the study project. They hold the **starter values** (radius 0.05, k 0.29,
  wheel clamp +/-1, DWB, `/dev/esp32`, `/dev/rplidar`): none of the ExcelBot edits below are in them.
- **There is no `lesson11_ws` repo.** Lesson 11 builds `libcamera` + `camera_ros` from source in `~/camera_ws` on the Pi.
  **The team uses a USB webcam, not Camera Module 3.** The ASM1 proposal text and Table 33 still say Camera Module 3 / `camera_ros`,
  so the proposal needs updating. The webcam route is `usb_cam` (`usb_cam_node_exe`), as in `rmit_ros2_ws/src/rmitbot_vision`
  (`vision.launch.py`, `camera_param.yaml`, `ostwebcam.yaml` calibration).
- `github.com/ROS2-rmitbot/rmit_ros2_ws` is a past team's complete workspace (March 2026: `pc.launch.py`/`rpi.launch.py`, rplidar,
  slam, nav, vision). Copied to `Sources/ROS2/rmit_ros2_ws` and **updated with our values** (7.3).
- Harry's hardware firmware is a separate private repo `hazzgo/Team-KISS-ED3`: `DC Motor Control` (main ESP32: PID, IMU, wheel
  speeds over serial), `Manual Motor Testing` (old), `Secondary ESP Firmware` (lift motor, RFID, lock).

### 7.2 Conventions agreed 17 Dec 2026 (firmware and ROS must match)
- **Wheel order everywhere: [FL, FR, RL, RR]** = the joint order in `rmitbot_ros2_control.xacro`. Harry's firmware used
  FR, FL, RR, RL and was changed to FL, FR, RL, RR (the packet it sends and the targets it reads). `rmitbot_interface.cpp` needs no
  reordering; only its comments were wrong (fixed in `rmit_ros2_ws`; `lesson7_ws`/`lesson8_ws` still have the old comments).
- **Front-right pins** (PCB review 14 Dec, confirmed by Huy): drive 16/2, encoder 4/15 (Harry's code had drive 16/4, enc 2/15).
  Others: FL drive 5/17 enc 19/23; RL drive 32/33 enc 34/35; RR drive 26/25 enc 39/36.
  Struct order in `MySetup.h`: `{enabled, encoderA, encoderB, motorA, motorB, pwmA, pwmB}`.
- Harry's ESP32 and the ROS side must be flashed/built together, or left and right wheels swap.

### 7.3 ExcelBot values (already in `lesson2_ws`..`lesson8_ws`, now also in `rmit_ros2_ws`)
Wheel radius 0.0485 m (97 mm wheel); `sum_of_robot_center_projection_on_X_Y_axis` k = 0.2805 (= 0.12 + 0.1605, matches the URDF wheel
positions); velocity clamp +/-30 rad/s (motor max 34, MATLAB peak 10.3); `enable_odom_tf: false`; EKF `ekf.yaml`; Xbox teleop
(`teleopjoy.launch.py` + `config/xbox_teleop.yaml`, deps `joy`, `teleop_twist_joy`, `twist_stamper`); Duy's geometry
(`rmitbot_platform.xacro`, `rmitbot_imu.xacro` z 0.0115, `rmitbot_lift.xacro`).
In `rmit_ros2_ws` the joystick output goes to `/rmitbot_controller/cmd_vel` (that workspace remaps the controller reference to it)
and its Nav2 reads `/odometry/filtered`, so its `localization.launch.py` was **not** changed to the `odom_ekf` remap used in lesson 8.
Originals of every changed file are in `rmit_ros2_ws/_v1/` (study project only, not in this repo).
Not yet done in `rmit_ros2_ws`: its `rpi.launch.py`/`pc.launch.py` do not start the Xbox teleop; the lift is the fixed starter lift.

### 7.4 Open items found by comparing the code with ASM1 and the lesson traps
1. `lesson8_ws` xacro port is `/dev/esp32`, which only exists after the lesson 9 udev rule (`/etc/udev/rules.d/99-serial-aliases.rules`
   from `lsusb` vendor/product IDs). Until then use the commented `/dev/ttyUSB0` line. No udev file exists yet.
2. Firmware (Harry): encoder `getCount() / 4 * 2 * PI / _ENC_RES` is an integer division, use `/ 4.0`; **no watchdog** (wheel targets
   keep their last value if ROS or the cable dies; the proposal promises a watchdog and heartbeat); no visible right-side sign
   inversion (verify with the lifted-wheel test: every wheel must count UP when rolling forward); state is printed every 100 ms
   (starter 50 ms), check the EKF at 30 Hz; the `RX OK` debug print shares the serial line.
3. Nav2 uses DWB (`max_vel_y 0.2`). ASM1 (DI10) promises **MPPI in Omni mode**, 0.5 m/s corridor, 0.2 m/s approach.
   Change `FollowPath` to `nav2_mppi_controller::MPPIController`, `motion_model: "Omni"`, `vx_max`/`vy_max` 0.5, `wz_max` 1.5.
4. **Geometry decided 17 Dec 2026: use Duy's CAD value, w = 0.1605, l = 0.12, k = 0.2805** (track 321 mm). MATLAB `wp1Params.m`
   (WP1 v3 Final) was changed from w = 0.15 to match; the old line is commented out and a copy is in `_v1/`. The submitted proposal's
   WP1 figures and `results/summary.csv` were made with w = 0.15, so rerun `runWP1`/`sweepWP1` before quoting numbers again. The
   356 mm in the user's notes is probably the outside-to-outside width, not wheel centre to wheel centre.
5. `lesson9_ws`/`lesson10_ws` still need the ExcelBot values carried in. Lesson 10's bringup already has the PC/RPi split in comments.
6. `rmit_ros2_ws` laser mount (`laser_joint` z 0.12) was not re-checked against the new platform/lift geometry.
7. Camera: ASM1 says Camera Module 3, the team uses a USB webcam (7.1). AprilTag size: 0.1296 in the sim (8/10 x 0.162; the PDF's 0.1215 is wrong, F31); measure the black square of the printed tag.

### 7.5 ASM1 facts worth keeping (proposal "ExcelBot Absolute Final v3")
Kit frame 306 x 280 mm, 97 mm Mecanum wheels (r = 0.0485), JGB37-520 333 rpm motors (34 rad/s max, 330 counts/turn after the /4),
Pi 5 + two ESP32 (motor board + function board), RPLIDAR A1M8, ICM-20948 IMU, 4S LiFePO4. Speed caps 0.5 m/s (0.2 m/s on approach),
acceleration 0.5 m/s^2. Owners: Huy (WP1 MATLAB, D4.2 camera and door tags, integration log), Ben (lidar), Duy (SLAM, CAD),
Harry (firmware, Nav2).

### 7.6 Cascade from lesson 2 (17 Dec 2026)
Strategy: what is done in lesson 2 is cascaded forward to later lessons. `lesson2_ws` was first resynced from the repo (the local copy was stale). Originals of every file changed are in `lessonN_ws/_v1/<package>_<folder>/` (study project only).
- **Lessons 3 to 6 (Gazebo), full cascade:** prismatic lift joint + `lift_controller` + `lift_ramp` node, `/lift_goal` keyboard teleop with `r`/`f`, base acceleration limiters, `common_properties.xacro` (materials), lift joint in `rmitbot_ros2_control.xacro`, Xbox files where missing. Each lesson keeps its own `enable_odom_tf: false`, EKF, laser, camera.
- **Lessons 7 to 10 and `rmit_ros2_ws` (real hardware), partial cascade:** only the base acceleration limiters (lessons 9 and 10 also got radius 0.0485, k 0.2805, clamp +/-30 and the Xbox files, as in `rmit_ros2_ws`). Lesson 7 keeps `enable_odom_tf: true` (no EKF yet).
- **Not cascaded on purpose (conflicts):** the prismatic lift joint, `lift_controller` and `lift_ramp` in lessons 7 to 10 and `rmit_ros2_ws`. `RmitbotInterface` exports a velocity command interface for every joint in the hardware block, so a position-commanded lift joint would break the plugin, and the lift runs on the secondary ESP32. These lessons keep the fixed lift. Lessons 9 and 10 platform/laser geometry (152-line difference to lesson 8) was also not merged.
- **Flags for Huy:** (a) lift joint now starts at z 0.3515 in lessons 3 to 6 (was fixed at 0.1304), so CoM and carriage-to-lidar clearance changed; rebuild and re-test; (b) lesson 2 lift range 0 to 0.5 m (carriage floor 0.4 to 0.9 m) vs ASM1 tray 0.5 m to 1.0 m; (c) lift cruise 0.05 m/s vs ASM1 22.5 mm/s (22 s for 50 cm); (d) base deceleration -0.5 m/s^2 from 0.5 m/s stops in 0.25 m, which leaves 50 mm of the 0.3 m stop distance of DI6 and no reaction time; (e) angular limit 1.0 rad/s^2 vs Nav2 `max_vel_theta` 1.5 rad/s.
- Nothing was built or run after the cascade. First checks: `colcon build` in lessons 3 to 6, then `ros2 control list_controllers` (expect `joint_state_broadcaster`, `mecanum_drive_controller`, `lift_controller` active).

### 7.7 Duy's workspace merged (17 Dec 2026): `ed3_lab_ws`
**Archived 22 Dec 2026 (Huy): no longer the base workspace. The final project is `rmit_ros2_ws` only, see section 10.**
Duy's latest work (`ed3_lab_ws`, in the team repo `hazzgo/Team-KISS-ED3`, based on lesson 10 + lesson 6 sim) is in `Sources/ROS2/ed3_lab_ws` with our lesson 2 work merged in; his untouched copy is in `ed3_lab_ws/_v1/duy_src_17dec`. This is now the base workspace for both the simulation and the real robot (`use_sim_time` / `use_sim` switch). What was merged and why: `ed3_lab_ws/src/ED3_CHANGES.md`, section "Merge of 17 Dec 2026". Lessons 3 to 10 still use the older lab geometry (base_link at axle height); Duy's CAD body (base_link on the floor) is only in `ed3_lab_ws`. (Superseded by 7.8: Duy's body is now in every lesson.)
- Lift speed is `lift_speed: 0.0225` m/s (ASM1) in `lesson2_ws` to `lesson6_ws` and `ed3_lab_ws` (yaml and `lift_ramp.py` default).
- Conflicts left open for Huy: lift start height (sim 0.4 m above the floor vs Duy's CAD lowest 0.17892 m), real-robot wheel order and firmware, wheel radius 0.0485 vs 0.0484, Xbox turbo 0.6 m/s vs the 0.5 m/s cap, Nav2 0.4 m/s and DWB vs MPPI (ASM1), track width 0.2805 vs 0.301 (Duy's note, not measured), lessons 3 to 10 geometry.

### 7.8 Duy's work cascaded into every lesson and `rmit_ros2_ws` (17 Dec 2026)
Huy asked for Duy's `ed3_lab_ws` to be merged into the lessons and `rmit_ros2_ws`, not just kept as a new workspace. Rule used: each lesson gets what belongs to its level; later lessons get what earlier ones got. Originals of every changed file: `lessonN_ws/_v1/<package>_<folder>/<name> pre-Duy.<ext>` (study project only). `ed3_lab_ws` stays as the sim/real hybrid.
- **All 11 workspaces:** Duy's CAD body (`rmitbot_platform.xacro`, six `ed3_*.stl`). **base_link is now on the floor** (it was 0.0485 m up at axle height), so every child of base_link was shifted: IMU z 0.06 (was 0.0115), camera z 0.1285 (lesson 6), laser z 0.150 (lessons 4 to 6; lessons 9, 10, `rmit_ros2_ws` take Duy's (0.12, 0, 0.150)). The lift carriage and electronics are now part of the platform file; `rmitbot_lift.xacro` is kept but its include is commented out. Every urdf.xacro has a new `use_sim` arg: default `true` in lessons 2 to 6 (lift is prismatic, driven by `lift_controller`), `false` in lessons 1, 7 to 10 and `rmit_ros2_ws` (lift fixed at Duy's lowest position, z 0.17892).
- **Lesson 1:** the wheel macro `rmitbot_wheel.xacro` is no longer included (the wheels are in Duy's platform); `rmitbot_gazebo.xacro` is included instead for the wheel friction.
- **Lessons 4 to 6:** laser mount z, `ed3_room.sdf` replaced by Duy's no-plugin version (the launch files still default to `room_8x8.world`).
- **Lessons 4, 5, 6, 9, 10, `rmit_ros2_ws` (SLAM):** `slam.yaml` `//` comments changed to `#` (gotcha G5 is fixed) and the slam_toolbox launch key `params_file` changed to `slam_params_file` (before, slam_toolbox ignored `slam.yaml` completely).
- **Lessons 5, 6, 10:** Nav2 `behavior_server` output now goes to `/cmd_vel_navigation_unstamped` (recoveries reach the wheels).
- **Xbox through twist_mux with `joy:=true`:** lessons 5, 6 (already had it), 10 and `rmit_ros2_ws` (new). It is now OFF unless `joy:=true` is given, and the bringups pass the argument on. It keeps lesson 5's setup (LB held to drive, priority 10, `rmitbot_controller/config/xbox_teleop.yaml`), not Duy's newest `joystick.yaml` (no button, priority 4, turbo 0.6 m/s). Lessons 5, 6 keyboard in twist_mux now uses `rmitbot_teleop_keyboard.py` (r / f lift keys).
- **Not ported:** Duy's `use_sim_time` hybrid arguments on the display, mapping, navigation and localization launch files (the lessons stay single-mode; use `ed3_lab_ws` for the hybrid), `deploy_to_pi.sh`, `pi_setup.sh`, his `rmitbot_sim.launch.py`.
- **Checks done (offline only):** every xacro and `package.xml` parses; a small script that expands each `rmitbot.urdf.xacro` (includes, `use_sim` branches) found no duplicate links, joints or materials and a single root `base_footprint`; every `.py` parses. Not run: `xacro`, `check_urdf`, `colcon build`, Gazebo. First checks in the VM: `check_urdf` for each lesson, then lessons 2 and 6 in Gazebo (lift with `r` / `f`).
- Gotcha learned: `rmit_ros2_ws/.../rmitbot.urdf.xacro` had mixed CRLF/LF line endings; the merge script mis-joined two lines there. It was repaired by hand and checked; no other edited file had mixed endings.

### 7.9 Decisions and fixes after the 17 Dec merge (Huy's answers)
- **Pushed:** commit `5c22778` (cascade + `ed3_lab_ws`) is on `github.com/huytrvan/ROS2` main. A second commit follows with the changes below.
- **Line endings: LF everywhere** (what Ubuntu uses). 454 text files were converted from CRLF in the study copies (originals zipped in `Sources/ROS2/_v1/crlf_originals_before_lf_17dec.zip`), and the repo has a `.gitattributes` (`* text=auto eol=lf`, STL/images binary) so Windows checkouts cannot bring CRLF back (a `\r` after the `#!` line stops a script from running on Ubuntu).
- **Unused files moved, not deleted:** `rmitbot_lift.xacro` (lessons 1 to 8, `rmit_ros2_ws`) and lesson 1's `rmitbot_wheel.xacro` are now in `ROS2/archive/<ws>/` (top of the repo; git keeps their history and the new location). The commented include lines in each `rmitbot.urdf.xacro` say so.
- **Lift bottom rule (Huy, to be measured again):** the carriage bottom must be at least 10 cm above the top of the base, so it clears the lidar. In the model the chassis top is at 0.127 m (box centre 0.077 + half of 0.10), so the carriage bottom must be at least about **0.227 m** above the floor. Now: lessons 2 to 6 sim start at 0.4 m (passes); the fixed lift in lessons 1, 7 to 10, `rmit_ros2_ws` and `ed3_lab_ws` (real) is Duy's CAD 0.17892 m (fails by about 5 cm). **Pending: when Huy gives the measured value, change the carriage joint origin z in `rmitbot_platform.xacro` (both the fixed and the prismatic joint, 11 copies, they are identical) and check ASM1 tray 0.5 to 1.0 m.**
- **Xbox:** left as it is (lesson 5 set-up: hold LB, priority 10, `xbox_teleop.yaml` turbo 0.6 m/s). Revisit later.
- **`rmit_ros2_ws` Nav2:** it uses the stock `nav2_bringup navigation_launch.py`, which already sends `behavior_server` through `cmd_vel_nav` (checked in the Jazzy source). The recovery bug was only in the lessons' own `nav.launch.py`, so nothing to apply there.
- **Harry's firmware (Team-KISS-ED3 / DC Motor Control):** the FR-pin and wheel-order edits were redone as "comment the old line, write the new one below" (`MySetup.h`, `MySerial.cpp`; originals still in `_v1/`).
- **Consistency audit, lesson 2 forward (offline):** `lift_ramp.py`, `rmitbot_teleop_keyboard.py`, the platform xacro (one version for lessons 1 to 6, one for 7 to 10 / rmit / `ed3_lab_ws`), the base rate-limiter block, the lift yaml blocks, the controller launch (lift spawner + ramp), lift joint in `ros2_control` and CMake/package.xml are identical across lessons 2 to 6; hardware lessons all have wheel order FL, FR, RL, RR, clamp 30, radius 0.0485, k 0.2805. One real gap found and fixed: lesson 1's `common_properties.xacro` lacked the `electronics_green` and `lift_grey` materials the new platform refers to.
- **Default world (Huy, 17 Dec 2026):** lessons 4 to 6 `gazebo.launch.py` now start `ed3_room.sdf` (the 1 m gap, beds, cabinet, trolley); the `room_8x8.world` line is kept commented to compare with the course answers.

## 8. Update 2026-12-19: real masses from Fusion (in progress, Huy edits by hand)
Source: Fusion fork "Lift Mechanism v4 - Electronics layout (fork)" with real materials assigned (another Claude session audited it read-only,
nothing saved in Fusion). Huy is applying the edits to `lesson2_ws/.../rmitbot_platform.xacro` **himself** and runs `check_urdf` himself:
do not redo or overwrite his edit, `git diff` first. Nothing here is tested in Gazebo yet. Supersedes the "13.49 kg" CAD figure in section 4 item 5:
the Fusion model with real materials totals **9.89 kg empty** (the 13.49 kg could not be reproduced; CAD has no wiring/fasteners/payload,
so a scale reading is the better reference).

### 8.1 Values for `rmitbot_platform.xacro` (ROS axes, x fwd, y left, z up)
| Link | Mass kg | `<inertial><origin xyz>` | ixx, iyy, izz | ixy, ixz, iyz |
|---|---|---|---|---|
| `base_link` (everything fixed to the chassis) | 6.438 | -0.0266 0.0011 0.2286 | 0.6683, 0.7061, 0.1137 | 0.00007, 0.0963, 0.00054 |
| `lift_carriage_1` (everything on the slider) | 2.854 | 0.0951 0.0024 0.36388 (= Fusion COM 0.0311, 0.0145, 0.5428 minus link frame -0.064, 0.0121, 0.17892) | 0.0350, 0.0268, 0.0466 | -0.00073, -0.0024, 0.00028 |
| each wheel (x4) | 0.1507 | unchanged, already matches | 0.000149 about axle, 0.000098 others | 0 |
- Old lines are kept as XML comments above the new ones (Huy's convention). The old values: base 3.928 kg, carriage 0.891 kg.
- **`electronics_link` becomes the payload** (the CAD chassis already contains the electronics, the old 0.7 kg box double counts):
  `<xacro:property name="payload_mass" value="0.001"/>` above the link; mass `${payload_mass}`; inertia of a 0.24 x 0.18 x 0.03 box scaled by
  the mass (`ixx=m*(0.18^2+0.03^2)/12`, `iyy=m*(0.24^2+0.03^2)/12`, `izz=m*(0.24^2+0.18^2)/12`, products 0); `electronics_joint` parent
  `lift_carriage_1` (was `base_link`), origin `0.102 -0.0121 0.06` (z 0.06 is a **placeholder**, use the real payload COM height).
  Use 0.001 for "empty": exactly 0 can make Gazebo reject the link. Tipping cases = change `payload_mass` (empty ~0.001, rated 1 kg, proof 2-2.5 kg) and relaunch.
- Empty total 9.89 kg. COM height (above ground) about **0.308 m lowered, 0.452 m with the lift at the top**. Tipping limits at the top:
  sideways about 3.9 m/s^2, fwd/back about 2.4 m/s^2 (l = 0.12), about 5x the 0.5 m/s^2 limiter. An earlier estimate from the same session
  (sim lift starting 0.4 m up, older materials) gave 2.1 / 3.1 m/s^2 nominal and 1.8 / 2.6 worst case at COM 0.52-0.60 m; treat the Fusion-audit numbers as newer
  but re-derive them before quoting. The sim lift starts at 0.4 m above ground, the CAD lowest carriage position is 0.17892 m; when the real lowest height is
  measured (at least about 0.227 m) set the prismatic joint z to it (inertial offsets stay).
- After editing: rebuild, `check_urdf`, launch lesson 2. Robot must stand still (no sinking, no `/odom` drift), `r`/`f` still move the lift, and
  `lift_carriage_joint` in `/joint_states` must hold position without sagging (it now carries 2.9 kg plus payload).

### 8.2 How the numbers were made, and what is uncertain
- Mass = sum of density x CAD volume per link. Real library materials (PETG/PLA+ 85% fill, acrylic, ABS, aluminium, 0.85 kg/m mast) are trusted most.
  Battery 590 g, IBT-2 66 g, RPLIDAR A1M8 170 g, Pi 5 + cooler ~69 g, servos 13.4 g each were set via an effective density from a known weight
  (total right, spread inside the box assumed uniform). About 0.5 kg (perfboards, webcam, relay, buck converters, hinges, display, reed switch,
  Wago) is a pure estimate (~5%): weigh them if possible. Parts still in the model but possibly dropped on the real robot: display, reed switch, second servo, e-stop (~0.1 kg).
- Inertia: per-body moments from Fusion summed per link, shifted to the link COM with the parallel-axis theorem, rotated to ROS axes
  (`x_r = -y_c`, `y_r = x_c`; ixx/iyy swap, `ixz_ROS = -Iyz_CAD`). Chassis `ixz` 0.096 is 14% of the diagonal, do not zero it.
- **Unverified:** (a) signs of `ixy`, `ixz`, `iyz` (inferred Fusion's off-diagonal convention, not tested on a known shape); (b) left vs right
  (sign of ROS y, so of `ixy`/`iyz`): handoff doc says CAD -x is left, a right-handed-frame argument says left, unresolved but small terms; (c) which
  parts ride the carriage (switch blocks, collars, spacers were judgement calls; tote, tray, saddles, latch are clear); (d) Fusion medium accuracy
  (high only for the wheel); (e) the summed COM inertia was **not** compared with Fusion's own whole-assembly result. The diagonal terms matter most and pass the physical-validity checks.
- Checks that passed: component masses add to Fusion's root total (9.894 kg without the friend's reference box, 10.860 with); wheel 0.1507 kg
  vs 143 g plus coupling; wheel COM height 0.0484 m = radius; tray top 500 mm above ground.
- Do **not** change yet: wheel y (URDF 0.1605 vs Fusion 0.1807, which would make k = 0.30 instead of 0.2805, about 7% in yaw odometry) or `k` in the yaml.
  Measure the real wheel centres first. This reopens the 17 Dec geometry decision (7.4 item 4) if the CAD value turns out to be right.

### 8.3 Cascade plan (DONE 20 Dec 2026, see section 9.2)
Lessons 1, 3, 4, 5, 6 share lesson 2's version of the platform file: copy lesson 2's edited file over them. Lessons 7, 8, 9, 10 (and `rmit_ros2_ws`,
`ed3_lab_ws` outside this repo) share the other version: edit one by hand with the same steps, then copy. This repo holds 10 platform files (lessons 1-10).
Then re-run the offline URDF check and note it in `_Claude/ros2-lessons-status.md` (study project).

### 8.4 Archiving rule: git is the archive in this repo
The study project's rule (`python _Claude/archive.py ... --copy --to ".../_v1/..." --suffix " pre-mass"`) applies to the OneDrive copy only
(Windows paths, `archive.py` is not in this repo, no `_v1/` is tracked). Here the pre-change state is committed (`5c22778`), so edit directly and make
one commit per lesson (`git diff`, `git checkout 5c22778 -- <file>` to revert). Keep using `archive.py` only if editing the OneDrive copy by hand.
Before committing, `git status` must not list `_v1/`; add named paths if in doubt. Push needs Huy's sign-in; only on request.

### 8.5 Other tasks queued by the same session (not started)
- **PlotJuggler speed test** (DONE 20 Dec 2026 as an automated measurement in `--sim 2`, see 9.4; PlotJuggler is installed on the school PC, no sudo needed) (lesson 2, no code change): `sudo apt install ros-jazzy-plotjuggler-ros`, `ros2 run plotjuggler plotjuggler` with the sim running.
  Plot `/odom` twist x, y, yaw, `/cmd_vel` x, the four wheel velocities in `/joint_states`, `/lift_goal` vs lift position. Record steady speed (~0.5 m/s),
  time to speed (~1 s), stop from full speed (~0.25 m vs the 0.3 m spec), lift 0 to 0.5 m (~22 s), yaw 1 rad/s vs true turn rate (checks k). Save plots/CSV.
- **Xbox lift buttons** (open TODO 4): add `rmitbot_controller/scripts/rmitbot_teleop_joy_lift.py`, subscribes `/joy` and `/joint_states`, on the rising edge
  of a raise/lower button publishes (last target or measured) +/- 0.02 m, clamped 0..0.5, as `std_msgs/Float64` on `/lift_goal`. Find button numbers with
  `ros2 topic echo /joy` (not LB/RB 6 and 7). Start it from `teleopjoy.launch.py` (same `use_sim_time` pattern) and add it to `install(PROGRAMS ...)` in the package CMakeLists.
- **Tooling note:** `check_urdf` is the standard ROS tool from `ros-jazzy-urdfdom` (`/opt/ros/jazzy/bin/check_urdf`), not a script of ours or the lecturer's.
  It parses URDF only (not xacro): `xacro <rmitbot.urdf.xacro> > /tmp/x.urdf && check_urdf /tmp/x.urdf`.

## 9. Update 2026-12-20: install/test scripts, cascade done, lesson 2 checklist automated
Written by a Claude Code session on Huy's Windows PC (OneDrive copy of this repo). Nothing below has been run on
Linux unless it says so: Windows has no ROS. Verify on Mint before trusting "works" claims.

### 9.1 Working conventions (Huy, 20 Dec 2026)
- **Huy edits lesson files himself** (to learn the material). Give him old line / new line plus a short, human
  why-comment; do not edit his lesson files unless he asks. Comment style he uses: `[NOTE]` (why), `[BUG]` (trap),
  old line kept commented above the new one. Team choices cite "see ASM1 Proposal" by section (e.g. DI6), never a folder path.
- **Claude does the cascade** from lesson 2 to the other workspaces once Huy says a lesson is done.
- **Git is the backup here** (no `_v1/` copies, never commit `_v1/` or archive folders; `_v1/` is in `.git/info/exclude`).
  Commit per lesson; push only when Huy asks. Deleting tracked files is still not allowed.
- LF line endings only (`.gitattributes`). Editing on Windows can produce CRLF: check with Python
  (`open(p,'rb').read().count(b'\r')`), not `grep -c $'\r'`.
- Unstaged noise in the Windows copy, never commit: `.gitignore`, lesson1/lesson2 `display.rviz`,
  lesson2 `common_properties.xacro` (line endings only), `run_colcon.bash`, untracked `rmit_ros2_ws/README.md`.

### 9.2 Cascade of lesson 2 (20 Dec 2026, commits `7d86ac4`..`da3e957`, one per workspace)
- Source: lesson 2 commits `f34de0c` (Fusion masses, payload_mass on the carriage) and `fb8f31e` (Huy's comments,
  Xbox `require_enable_button: true`, turbo 0.5 m/s). Applied hunk by hunk from `git diff 6d0e579 HEAD -- lesson2_ws`
  to lessons 1, 3-10, `rmit_ros2_ws`, `ed3_lab_ws`; comments reworded where the code differs
  (`enable_odom_tf`: EKF lessons explain `false`, lesson 7 explains `true`). Lift-only comments skipped in 7-10/rmit (no lift joint).
- **Fixed `lift_carriage_joint` kept active everywhere.** Lesson 2's `fb8f31e` commented it out; with `use_sim:=false`
  that leaves `lift_carriage_1` unattached (2 root links). **Still broken in lesson 2 itself; Huy is to uncomment it**
  (the test flags it). Do not "sync" the copies back to lesson 2's version.
- `ed3_lab_ws` Gazebo `ros2_control` block: wheels got lesson 2's +/-30 rad/s clamp (they had none).
- Offline check (pip `xacro` on Windows, `$(find)` replaced by paths): every workspace expands with use_sim true and
  false, one root, physical inertias, all materials defined; mass 9.90 kg (9.97 kg with the lidar link, lessons 4-6, 9, 10, rmit, ed3_lab).
- Not done: no colcon build or Gazebo run of the cascaded lessons yet.
- Stale text left: `xbox_teleop.yaml` header still says the sticks drive with no button held (now LB is required).

### 9.3 `setup_ros2_ubuntu.sh` (repo root): one-shot install
- Picks `MODE=apt` (user in sudo group: Ubuntu, the Pi) or `MODE=nosudo` (school Linux Mint PC, no sudo: RoboStack
  micromamba env `~/ros2_env/envs/jazzy`, pins `python=3.12 ros2-distro-mutex=0.19`). ROLE rpi/pc from the device tree.
- Never re-downloads what is installed; apt route upgrades. Builds every `*_ws` (`--cmake-args -Wno-deprecated`,
  CXXFLAGS `-Wno-deprecated-declarations`), writes a `~/.bashrc` block (`lesson N` helper), ends with `test_ros2_packages.sh --env`.
- **micromamba trap (real, 20 Dec):** installing one extra with only the pins as specs let the solver REMOVE 77 core
  packages. Every install now names the whole core list. Solver output goes to `~/ros2_setup_extras.log`.
- **apriltag_ros on nosudo:** no RoboStack build for mutex 0.19, so it is built from source into
  `~/ros2_env/apriltag_ws` (AprilRobotics/apriltag v3.4.5, apriltag_msgs 2.0.2, apriltag_ros 3.4.0), sourced from `~/.bashrc`.
  First build failed: conda has **OpenCV 5.0**, where `calib3d` is split; `cv::solvePnP` is in module `geometry`. The script
  seds apriltag_ros to `COMPONENTS core geometry`, `opencv_geometry`, `<opencv2/geometry.hpp>`, and drops `-Werror` (`ac741c2`).
  **Not yet confirmed to build on Mint.** camera_ros left out on purpose (USB webcam, `usb_cam`).
- Status/pull ignore mode-only changes (`core.fileMode=false`): the setup `chmod +x`es lesson scripts.
- School PC (Mint): repo at `~/Downloads/ROS2`; pushing from there needs a GitHub fine-grained token
  (`credential.helper 'cache --timeout=28800'`, never `store`); `credential.helper=manager` is Windows only.

### 9.4 `test_ros2_packages.sh` (repo root): automated checklist
- `bash test_ros2_packages.sh` (all lessons offline), `... 2 5` (some lessons), `--env` (install + builds),
  `--sim 2 [3..6]` (live Gazebo test in its own `ROS_DOMAIN_ID` 80-99 and `GZ_PARTITION`, dummy `xterm`, killed by process group).
  Marks: pass / problem (+fix) / to do / optional / skipped / check yourself; summary table; log `~/ros2_test.log`; exit 0 = no problem.
- Offline per lesson: xacro + check_urdf in the default **and the other** use_sim mode, real-mass range, lift joint type,
  controller yaml (negative deceleration, enable_odom_tf vs EKF), EKF topics vs remaps (L8-1), SLAM yaml, Nav2 speed cap,
  tag size, ports, firmware L7-1/L7-2, bringup items. Lesson 2 adds: `/cmd_vel` and `/odom` remaps, Xbox LB required, turbo <= 0.5.
- Live (`--sim`): controllers active; stands still 8 s (odom drift, Gazebo true pose from `gz topic -e -t /world/<w>/pose/info`
  model "rmitbot": height, roll, pitch; lift holds); `/cmd_vel` TwistStamped with `mecanum_drive_controller` subscribed;
  forward / strafe / turn; odometry vs Gazebo pose after driving (RViz = Gazebo); lift to 0.1 m; lesson 3+ IMU/EKF/TF;
  4+ scan/map; 5+ Nav2 goal; 6 camera/tag.
  Lesson 2 only: `teleopjoy.launch.py` with a simulated `/joy` (no motion without LB, drives with LB; skipped if a real pad is opened),
  and a measurement node (`measure.py`, written to a temp dir) that records a 0.5 m/s step (5 s) and stop, then the lift 0 to 0.5 m:
  steady speed, time to 95%, stop distance (+0.05 m reaction vs ASM1 DI6 0.3 m), lift time (~22.4 s at 22.5 mm/s).
  CSVs to `~/ros2_lesson2_measurements/<date>/` (drive.csv, lift.csv, graph.txt) for PlotJuggler and the report.
- **Run status:** offline part ran on Windows without ROS (correct). On Mint only `--env` has run (install + 12 builds pass).
  **The `--sim` test has never run anywhere:** expect small fixes (awk on mawk, `gz topic` output format, timings).
- Left as "check yourself": rqt_graph screenshot, a real Xbox pad, PlotJuggler screenshots.

### 9.5 Open items (20 Dec 2026)
1. Huy: uncomment the fixed lift joint in lesson 2, run `--sim 2` on Mint, send failures.
2. Confirm the apriltag_ros source build on Mint, then `--sim 6`.
3. Stop distance from 0.5 m/s is ~0.25 m on paper + 0.05 m reaction = exactly ASM1's 0.3 m: no margin. The test marks it
   "to do" if the measured stop is longer; Huy decides (brake harder after a tipping check, or note it in the report).
4. Still from earlier sections: lessons L7-1/L7-2 firmware, L8-1 EKF topics, L8-3, L9-1/L9-2 udev and bringup, L10-1 SLAM
   in the PC bringup, L5-1 MPPI (optional), Xbox lift buttons (L2-1, optional); the exact edits are in the study project
   `_Claude/outputs/ROS2 lessons 2-11 checklist and changes (20 Dec 2026).md`.

## 10. Huy's standing instructions (20 Dec 2026, saved as he asked)
- **Final project = `rmit_ros2_ws` only (Huy, 22 Dec 2026).** When the lessons are done, their code goes into it, and then the
  packages are optimized to run very efficiently on the Raspberry Pi 5. Not before: finish the lessons first. Notes for that
  step: `claude_workspace/instructions/final_project_rmit_ros2_ws.md`. `ed3_lab_ws` is archived (local `archive/`, git-ignored;
  last commit with it: `0bb7e49`): do not cascade to it or build it. Older mentions of it in this file are history.
- Keep a **Claude workspace folder** in this repo, `claude_workspace/` (structure is Claude's choice; index in its
  `README.md`): context, work, findings, bugs, methodology, so future sessions know where everything came from and the
  final report can justify it. The lecturer wants the **exact steps to rebuild** what we did, and the team wants to know
  **how every parameter was derived**: save every script made for headless Gazebo / RViz testing there, with its results.
- Huy makes the ROS 2 lesson code changes himself from Claude's instructions (`claude_workspace/instructions/`: find /
  replace with / why). Claude edits `test_ros2_packages.sh`, `setup_ros2_ubuntu.sh`, CLAUDE.md and `claude_workspace/`.
- **Rule (Huy, 22 Dec 2026): all ROS 2 code is Huy's to write unless he allows Claude for that piece; the lecturer may
  test the team on it.** Claude writes only peripheral code that is not core to understanding ROS 2 (tests, world
  generators, measurement and setup scripts, optional extras such as the Xbox lift node). When such code uses ROS 2
  ideas (slam_toolbox params, lifecycle nodes, TF, map files), add a short "what you need to understand" section.
- **Hardware freeze (Huy, 23 Dec 2026):** no new hardware this week. The lift has no height sensor, only the limit switches; at the hand-off it goes
  all the way up to the top switch. The tray height per person (camera) is dropped. The camera tilt servo (MG90S, lesson 6)
  is the one exception: it is required.
- **The robot must return to its dock in every case (Huy, 23 Dec 2026):** `deliver.py`, `instructions/lesson5_return_to_dock_for_huy.md`.
- **Rule (Huy, 22 Dec 2026): read the lesson's PDF before calling it done.** They are in
  `~/[Study] Course Tutor/ED3/Canvas Content/02 - Resources and Materials/files` (`NN - ROS2 - Robot ....pdf`, `pdftotext -layout`).
  Check every task and "future work" in it, not only our checklist.
- No old-code comments any more (git is the history). Commit when a task is done; push only when asked.
- `archive/` is no longer tracked (git history keeps the files); `logs/` is git-ignored.
- `test_ros2_packages.sh --lesson N` = everything for one lesson (22 Dec 2026); the modes below are its parts.
- Test modes now: offline, `--env`, `--sim N`, `--tip` (tipping), `--path` (MATLAB WP1 paths). On Mint (20 Dec): `--sim 2` passes (stop distance left as a decision); `--tip` reports the 15 N push failing at the lift top for 0.001 / 1 kg (a design finding); `--path` passes; 21 Dec on the VM `huy-vm`: steps A-C are in lesson 2 (Claude did B and C on request) and `--sim 2` passes with them, pad lift included; step D (measure payload_z) is open. Lesson 2 cascaded to all 11 workspaces the same day (see the log). 22 Dec (school PC): `--sim 3 4 5 6` pass after two
  test fixes (F14 tf2_echo + pipefail, F15 ed3_room wall in front of the spawn point), Nav2 goal included; new `--path 3`
  (EKF): 10 turns in place, wheels 7.4 deg off, EKF 0.0 deg (F16). Lesson 3 steps for Huy: `instructions/lesson3_steps_for_huy.md`.
  Later 22 Dec: commented-out code removed from every lesson workspace (F18, Huy's request; switches are [NOTE]s, so "uncomment X"
  in old notes now means "add X"); sensor plan in `methods/sensor_checks_imu_lidar.md` (IMU covariances all 0 = L8-4).
- 22 Dec evening (school PC): lesson 3 runs live; F20 keyboard window (xterm stand-in), F21 Ogre 1 plugin, F22 keyboard
  release jolt (Huy applies `instructions/lesson3_steps_for_huy.md` step F himself, then Claude cascades to 2, 4-6). All
  done, cascaded and committed the same evening, his ogre2 edits included. Handover entry at the end of `claude_workspace/log.md`.
- **Lesson 7 without the robot (23 Dec 2026):** `--sim 7` runs its launch file against a pretend ESP32 with Harry's firmware (`experiments/virtual_esp32/`).
- **Hard limit (Huy, 23 Dec 2026): never more than 0.75 m/s², not even a spike.** `accel_limit.py` after `twist_mux` (`instructions/accel_limit_steps_for_huy.md`), soft watchdog in the ESP32. Check: `lesson5_nav/run.sh accel`.
- **Hospital ward test (Huy's ideas, 23 Dec 2026):** `experiments/random_ward/run.sh hospital_normal|hospital_hard|hospital_impossible SEED`: 26 x 17 m, people, moving doors, strips. The robot never enters
  a patient room (ASM1 scope, camera privacy): it parks outside, facing the door. Final robot: saved map, not SLAM (F43, F44). `methods/vision_and_bumps.md`, `methods/battery_and_faults.md`.
- **Rule (Huy, 23 Dec 2026): people never make way for the robot, the robot makes way for people.** In tests they may pause when it is close, never step aside; touching one = fail.
- **Loading (Huy, 23 Dec 2026):** main test = the pharmacist fetches the medicine and loads the robot at its dock (ASM1). The robot sliding into the rack aisle itself (`RACK=1`, `slide.py`) is the backup test, for automatic pick-up later. Never a person and the robot in one aisle.
- **Whole delivery as in ASM1 Table 3 (Huy, 23 Dec 2026):** `experiments/delivery/deliver.py` (load, tray down, drive, tray up, badge, pick up, tray down, dock). Never drives unless the bottom switch says the tray is down.
  The place comes from **slam_toolbox on a saved map**, not AMCL (F47 to F49). Sensor watch: `experiments/health/health.py` with the limits and `gyro_zero.py` (F51); on a fault it stops and waits for a badge. All cases: `methods/faults.md`.
  Always test with the deliberately worse robot too (`random_ward/README.md`): it found the gyro problem that the perfect one hid.
- **No-go (Huy, 23 Dec 2026):** the robot drives only in corridors and the pharmacy: never into rooms, toilets, stores, reception, nurse station, lift or outside. On the saved map their doors are drawn shut.
- **24 Dec evening (Huy):** acceleration 0.5 m/s² for everything together, 0.75 only as a rare peak. The tray may rise during the last 1.5 m before the door, else it drives only with the tray down.
  The robot slides aside diagonally **without** turning its nose (turned it is wider); sound may tell people later (`methods/speaker_later.md`). It docks with AprilTag 16 when it has a camera. Lift from the 3D model: 204 to 943 mm above the floor. Only normal runs for now. `decide.py` replaced `give_way.py`.
- 24 Dec: `bash claude_workspace/menu.sh` starts the most used tools (map a room with the real lidar, webcam checks, hospital ward).
- Latest state: `claude_workspace/log.md` (work log, cascade list, next), `findings/bugs_and_fixes.md` (F1-F58),
  `instructions/lessons_2-11_checklist.md` (replaces the study-project checklist named in 9.5), `methods/`.
