# ROS 2 lessons 2 to 11: purpose, done checklist, changes to make

First written 20 Dec 2026 on the Windows PC from the Canvas PDFs (`ED3/Canvas Content/02 - Resources and Materials/files`)
and the code. **Updated 20 Dec 2026 on the school Mint PC** after the first real runs (`--env`, `--sim 2`, `--tip`).
Paths are relative to the repo `~/Downloads/ROS2/`.

**House style (changed 20 Dec 2026):** no more "old line commented, new line below". Each change says *find* / *replace
with* and a short why-comment (`[NOTE]` why, `[BUG]` trap). Git keeps the old version (`git diff`, `git log -p <file>`).
You (Huy) make the lesson code changes; Claude edits the test/setup scripts and does the cascade.

---

## The whole course in a few lines
- **Lessons 2 to 6 run in Gazebo:** motors (2) -> better pose (3) -> map (4) -> drives itself (5) -> sees tags (6).
- **Lessons 7 to 11 repeat the layers on the real robot:** ESP32 motors (7) -> real IMU (8) -> real lidar (9) -> real
  navigation (10) -> real camera (11).
- Each lesson adds one package `rmitbot_<layer>` plus a line in `rmitbot_bringup/launch/rmitbot.launch.py`.
  Ask: **which package is new, which topic does it publish, and who reads that topic?**

## Suggested order
| # | Do | Why | State |
|---|---|---|---|
| 1 | Lesson 2 steps A to E (`lesson2_steps_for_huy.md`) | payload argument for tipping, Xbox lift, stale comments | to do |
| 2 | Tell Claude "lesson 2 done" -> cascade to lessons 1, 3-10, rmit, ed3_lab | wheel collision fix (G9) is missing everywhere else | waits on 1 |
| 3 | `bash test_ros2_packages.sh --sim 3` .. `--sim 6` | lessons 3-6 never run in Gazebo since the cascade | waits on 2 |
| 4 | L8-1 EKF topic fix | real bug: EKF gets no data | to do (5 min) |
| 5 | L7-1, L7-2 firmware (tell Harry) | accuracy and safety on the real robot | to do |
| 6 | L10-1 PC / Pi launch files | lessons 9, 10 need them | to do |
| 7 | Hardware checks 7 to 11 | needs the robot and the Pi | later |
| opt | L5-1 MPPI | team promise (ASM1 DI10), not a lesson task | agree with Harry |

Build loop for every lesson (from inside `lessonN_ws`):
```bash
source ../run_colcon.bash
```
```bash
source install/setup.bash && ros2 launch rmitbot_bringup rmitbot.launch.py
```
Automated checks (from `~/Downloads/ROS2`): `bash test_ros2_packages.sh N` (offline), `--sim N` (Gazebo, headless,
lessons 2-6), `--tip` (lesson 2 tipping), `--env` (install + builds). Logs: `logs/` (git-ignored).
Before blaming the config: `ros2 node list | sort | uniq -c` (every count 1; two Gazebos give duplicate nodes).

---

## Lessons 1 to 5 against the lecturer's PDFs (22 Dec 2026)
| Lesson | In the PDF | State |
|---|---|---|
| 1 | build, RViz, Gazebo, topic / node lists, future work: own CAD model as URDF | done (Duy's CAD body). `display.launch.py` in the PDF is `rviz.launch.py` + `rsp.launch.py` in the repo; the bringup starts both |
| 1, 2 | look at `rqt_graph` | open: screenshot for the report |
| 2 | controllers, keyboard; future work: joystick, speed in PlotJuggler | done in the tests; open: real Xbox pad, PlotJuggler screenshot. PDF names `diff_drive` and `/rmitbot_controller/cmd_vel`: ours is the mecanum controller on `/cmd_vel` |
| 3 | IMU, EKF, `enable_odom_tf: false`, `view_frames`; future work: quantify the heading error with PlotJuggler | done (F16: wheels 7.4 deg off in 10 turns, EKF 0.0); open: PlotJuggler screenshot |
| 3 | `package.xml` must include `ros_gz_bridge` | done (L3-1: Huy, 22 Dec, cascaded to all workspaces) |
| 4 | add shapes, see them in the scan, build the map; future work: a more complicated world | done (`ed3_room`, `experiments/room_world`, Huy's map) |
| 5 | goal in RViz, keyboard above Nav2, add obstacles: seen and avoided; future work: tune the yaml | tested without windows, all pass with the new settings; open: Huy's 8 yaml lines (`lesson5_steps_for_huy.md`) |

### L3-1: declare the Gazebo bridge
`lesson3_ws/src/rmitbot_description/package.xml`. Find `  <exec_depend>ros_gz_sim</exec_depend>`, add below it:
```xml
  <exec_depend>ros_gz_bridge</exec_depend>
```
**Why:** `gazebo.launch.py` starts `parameter_bridge` for `/clock` and `/imu`. It works on our PCs because the setup script installs it; on a
new PC `rosdep install` would skip it. Then Claude copies it to the other lessons that use the bridge.

---

## Lesson 2: Robot Controller (sim)
**Purpose:** make the robot move. `ros2_control` reads the wheel joints (`joint_state_broadcaster`);
`mecanum_drive_controller` turns `/cmd_vel` into four wheel speeds (inverse kinematics) and wheel speeds back into
`/odom` (forward kinematics).
**Key idea:** `rmitbot_ros2_control.xacro` = hardware side (joints, interfaces); `rmitbot_controller.yaml` = software
side (which controller claims them).

Done checklist (✔ = passed in `--sim 2` on Mint, 20 Dec 2026, 15:36; see `claude_workspace/results/`):
- [x] ✔ `list_controllers`: `joint_state_broadcaster`, `mecanum_drive_controller`, `lift_controller` active
- [x] ✔ drives forward (0.79 m), strafes (0.79 m), turns (1.35 rad); `/odom` = Gazebo true pose within 1.2 cm / 0.002 rad
      (after the unnamed-wheel-collision fix, gotcha G9; before it the robot could not strafe in Gazebo)
- [x] ✔ lift follows `/lift_goal`; `r` / `f` in the GUI (checked by hand earlier)
- [x] ✔ `/cmd_vel` is TwistStamped with `mecanum_drive_controller` subscribed (the PDF's `/rmitbot_controller/cmd_vel`
      is remapped to `/cmd_vel` and `/odom` on purpose)
- [x] ✔ real masses load (9.90 kg), robot stands still 8 s (no sinking, no drift)
- [x] ✔ Xbox drive with a simulated `/joy`: no motion without LB, 0.87 m with LB held
- [x] ✔ measurements (the PDF's "Future works"): steady 0.500 m/s, 95 % in 0.97 s, stop 0.253 m, lift 0 to 0.5 m in 22.7 s
- [ ] **decision: stop distance** 0.253 m + 0.05 m reaction = 0.303 m vs the ASM1 0.3 m (DI6). ASM1 DI5 caps acceleration
      at 0.5 m/s^2 and its own appendix gets exactly 0.30 m with these numbers, so braking harder contradicts ASM1.
      Recommendation: keep -0.5 and state the 0.30 m as the design value in the report (no margin; the real reaction time decides).
- [x] tipping runs (`--tip`), see "Lesson 2 tipping results" below
- [ ] steps A to E in `lesson2_steps_for_huy.md` (payload argument, Xbox lift buttons L2-1, stale comments, payload_z)
- [ ] rqt_graph screenshot and PlotJuggler screenshots for the report (how: next section)
- [ ] real Xbox pad: drive with LB, lift with LB + Y / LB + A
- [x] ✔ path tests (`--path`, 20 Dec 16:46): the four MATLAB WP1 paths (1 m square at 0.5 m/s, 1 m circle at constant
      heading and facing the centre at 0.3 m/s, ward route 3 m + 0.6 m sideways), sent open loop on `/cmd_vel`.
      Gazebo ends 0 / 1 / 7 / 6 mm from the plan (at most 6 mm off the path); `/odom` = Gazebo within 7 mm, 0.75 deg.
      MATLAB's ideal model: 0.2 mm. `claude_workspace/results/paths_2026-12-20/paths.png` (figure F1 of the proposal, in Gazebo).
      The real robot will drift more (slip, rollers): repeat on the floor in lesson 7, and with the EKF in lesson 3.

### Making the report figures: PlotJuggler, rqt_graph, plots
`--sim 2` saves everything to `logs/lesson2_measurements/<date>/`: `drive.csv`, `lift.csv`, `drive.png`, `lift.png`,
`graph.txt` (node and topic list), `graph.png` (node/topic graph like rqt_graph). PNGs of an older run:
`python3 claude_workspace/experiments/plots/plot_lesson2_csv.py logs/lesson2_measurements/<date>`.

**PlotJuggler from the CSV (no sim needed):**
```bash
ros2 run plotjuggler plotjuggler
```
File -> Load Data -> `drive.csv` -> "use column as X axis": `t_s` -> OK. Drag `cmd_vx` and `odom_vx` onto one plot,
the four `wheel_*_rad_s` onto a second (right-click -> Split horizontally). Same for `lift.csv` (`goal_m`, `lift_pos_m`,
`lift_vel_m_s`). File -> Save layout, and screenshot the window for the report.

**PlotJuggler live:** start the sim, then PlotJuggler -> Streaming: "ROS2 Topic Subscriber" -> Start -> tick `/cmd_vel`,
`/odom`, `/joint_states`, `/lift_goal`. Drive with the keyboard; drag `/odom/twist/twist/linear/x` etc. onto the plot.

How to read them:
- `cmd_vx` is a step (0 -> 0.5 m/s); `odom_vx` is a ramp with slope 0.5 m/s^2 (the limiter), so 0 -> 0.5 takes 1 s.
  A steeper ramp means the limiter is off; a slower one means the wheels can't follow (clamp, torque).
- Plateau = 0.500 m/s: wheel radius and clamp are right. Wheel speed at the plateau = 0.5 / 0.0485 = 10.3 rad/s.
- Driving straight, all four wheels are equal. Strafing, FL and RR turn one way and FR and RL the other.
  Turning, left and right wheels are opposite. A wheel that differs is wired or ordered wrong (wheel order FL, FR, RL, RR).
- Stop distance = area under `odom_vx` after `cmd_vx` drops to 0 (v^2 / 2a = 0.25 m), plus 0.05 m reaction (0.1 s at 0.5 m/s).
- Lift: `lift_pos_m` is a trapezoid in speed: accelerate at 0.1 m/s^2, cruise 0.0225 m/s, brake. 0.5 m takes ~22.7 s.

**rqt_graph (live, for the report):** with the sim running,
```bash
ros2 run rqt_graph rqt_graph
```
Top-left choose "Nodes/Topics (all)", untick "Hide: Debug" only if you want `/rosout`. Expected chain:
keyboard (`rmitbot_teleop_keyboard`) -> `/cmd_vel` -> `mecanum_drive_controller` -> `/odom`;
keyboard -> `/lift_goal` -> `lift_ramp` -> `/lift_controller/commands` -> `lift_controller`;
`joint_state_broadcaster` -> `/joint_states` -> `robot_state_publisher` -> `/tf`, `/robot_description`;
`ros_gz_bridge` -> `/clock`. A node with no arrow in or out is not connected (wrong topic name or remap).

### Lesson 2 tipping results (`--tip`, 20 Dec 2026, scratch copy with the payload argument from step A)
Gazebo, true pose, lift at 0 and 0.5 m, 0.5 m/s braking and strafe reversal through the 0.5 m/s^2 limiters, then
15 N pushes at the tray (0.91 m above the floor, lift top) and a slow ramp (+1 N every 0.5 s) in the weakest direction.
Full output and plots: `claude_workspace/results/tipping_2026-12-20/`.

| Payload | Mass | CoM low / top | Driving (lift low and top) | 15 N sudden push, lift top | Slow ramp: tips at (hand calc) |
|---|---|---|---|---|---|
| 0.001 kg | 9.90 kg | 0.372 / 0.516 m | 0.00 deg tilt (limits 2.1-4.1 m/s^2) | rocks up to 3.2 deg | **14 N** backwards (11.9 N) ✘ |
| 1.0 kg | 10.90 kg | 0.380 / 0.557 m | 0.00 deg (limits 2.0-4.0) | rocks up to 3.0 deg | 15 N backwards (13.6 N), marginal |
| 2.5 kg | 12.40 kg | 0.390 / 0.606 m | 0.00 deg (limits 1.9-3.9) | 0.00 deg | 18 N forwards (15.9 N) ✔ |

What it means:
- Driving within the ASM1 limits never lifts a wheel: the limiters (0.5 m/s^2) are 4-8x below the tipping accelerations.
- **The ASM1 15 N push at the tray (DI5, test U18) fails with the lift at the top and an empty or 1 kg tray**, pushing
  backwards. The empty robot's CoM is ~8 mm behind the centre (chassis CoM x -0.027, carriage +0.031), so the rear wheel
  line is the short lever. The payload sits in front (x +0.038), so more payload helps, until at 2.5 kg the front becomes
  the weak side. Options for the report / design: ballast low at the front of the base,
  limit the push test to the lowered tray, or a wider wheelbase. The real U18 push test remains the proof.
- Gazebo needs 10-20 % more force than the hand calculation (14 vs 11.9 N, 15 vs 13.6, 18 vs 15.9): the hand calculation
  is a little conservative, so it is fine for the report.
- A sudden 15 N push makes the robot rock (±3 deg, damped over ~10 s) even below the static limit: a step load gives up to
  2x the static response. The slow ramp is the one to compare with the real push test.

### L2-1 (optional): Xbox lift buttons
Moved to `lesson2_steps_for_huy.md`, step B. Changed from the first plan (one 2 cm step per press) to **hold-to-run**
(hold LB + Y raise, LB + A lower, release stops): crushing hazard, ASM1 DI6. The why is there.

### Lesson 2 why-comments
Done (your `[NOTE]` / `[BUG]` comments, commit `fb8f31e` and the 20 Dec clean-up). Nothing left from the old list.

---

## Lesson 3: Robot Localization (sim)
**Purpose:** wheel odometry drifts. Add an IMU and fuse wheels + IMU with an EKF (`robot_localization`). The EKF now
publishes `odom -> base_footprint`, so the controller must not (`enable_odom_tf: false`).
**Key idea:** exactly one node may publish each transform.

Code: correct (`enable_odom_tf: false`; EKF reads `/odom` and `/imu`; output `/odom_ekf`; IMU bridged). Lesson 2
cascade is in (`16f1bd8`). Only old-code comments are left: **steps in `lesson3_steps_for_huy.md`** (A: ekf.yaml,
rmitbot_imu.xacro, gazebo.launch.py; B: tests; C: report items; F: keyboard stop; G: RViz topic typo).

Done checklist:
- [x] Builds; `bash test_ros2_packages.sh --sim 3` passes (22 Dec, school PC, after the test fix F14)
- [x] `/imu` ~100 Hz; `/odom_ekf` publishes; `odom -> base_footprint` exists (checked by `--sim 3`)
- [x] `odom -> base_footprint` comes from the EKF (30.2 Hz, controller `enable_odom_tf` False); PDF in `logs/tf_tree/` (`--sim 3`)
- [x] Lift `r` / `f` work in the keyboard node (`--sim 3` presses the keys since 22 Dec)
- [x] Step F: releasing a key slows down on the ramp and stops a turn (`--sim 3`; Huy, 22 Dec, cascaded to 2, 4, 5, 6, ed3_lab)
- [x] Step G: RViz shows the EKF arrows (`/odom_efk` -> `/odom_ekf`; Huy, 22 Dec)
- [ ] Step E1: real gyro z noise and bias in `rmitbot_imu.xacro` (after `imu_check` on the robot)
- [x] Future works (quantify the orientation error): `bash test_ros2_packages.sh --path 3`. 10 turns in place:
      wheels 7.41 deg off, EKF 0.00 deg (F16; the sim IMU has no yaw drift, so repeat on the real robot in lesson 8)
- [x] Step A comments (Huy, 22 Dec), cascaded to lessons 4-6

---

## Lesson 4: Robot Mapping (sim)
**Purpose:** lidar + `slam_toolbox`. SLAM publishes `map -> odom`, which corrects the drift the EKF cannot.
**Key idea:** `map` fixed, `odom` drifts, `base_footprint` = robot now.
Code: `slam.yaml` comments fixed, `slam_params_file` key, default world `ed3_room.sdf`. Correct.

Done checklist:
- [x] `--sim 4`; `ros2 topic hz /scan` ~10 Hz, 301 ranges (22 Dec)
- [x] the scan lines up with the walls: median error 8 mm, no stray beam (`experiments/lesson4_map/run.sh`, 22 Dec)
- [x] `/map` grows, `map -> odom` exists; saved map vs real room: median 1.2 cm, 95% within 6.2 cm (same run)
- [x] Huy drove it in RViz, both sides of the wall (22 Dec). No dots in RViz: set the LaserScan's Reliability to Best Effort
- [x] save the map: `ros2 run nav2_map_server map_saver_cli -f ~/ed3_room_map` (22 Dec, `results/lesson4_map_2026-12-22/huy_loop_map`)
- [x] lidar sees past the lift carriage (no hit nearer than the furniture, lift at 0 and 0.15 m). Sim only, and the sim lift starts
  0.4 m up: the real lowest carriage (0.179 m in CAD) and the rear gap are checked with the real lidar in lesson 9

### L4-1: scan rate of the real lidar (**done**: Huy, 22 Dec 2026, cascaded to lessons 5 and 6)
`lesson4_ws/src/rmitbot_description/urdf/rmitbot_laser.xacro`. Find `<update_rate>10</update_rate>   <!-- ED3 (Duy): RPLIDAR A1-class, 10 Hz -->`, replace with:
```xml
            <update_rate>7.3</update_rate>   <!-- [NOTE] Measured on our real A1M8 (bench, 22 Dec 2026); the datasheet maximum is 10 Hz -->
```
**Why:** at 0.5 m/s the robot moves 7 cm between scans, not 5 cm, so Nav2 (lessons 5, 6) is tuned on what the real robot sees. Tried on a
scratch copy: scan on the walls within 7 mm, map median 3.3 cm. Then Claude copies it to lessons 5 and 6.
**Leave the rest:** noise 0.01 m (real 1 to 4 mm on still, light surfaces, so the sim is on the safe side), 301 points over 300 deg (real 0.5 deg
steps, so also on the safe side; 300 deg waits for the mast measurement), `slam.yaml`.

---

## Lesson 5: Robot Navigation (sim)
**Purpose:** Nav2 plans and follows a path through costmaps. `twist_mux`: keyboard/joystick high priority, Nav2 low.
**Key idea:** Nav2 or keyboard -> `twist_mux` -> `twist_stamper` -> `/cmd_vel` -> controller.

Done checklist:
- [x] The 8 yaml lines in `lesson5_steps_for_huy.md` (step A, Huy, 22 Dec, F28), tested live, cascaded to lessons 6 and 10
- [ ] Huy: look at it once in RViz (step C of the same file)
- [x] `--sim 5` (22 Dec); goal behind the wall, box dropped on the path, key press over Nav2, boxed in -> recoveries move the wheels:
      `experiments/lesson5_nav/run.sh tour|events`, results in `results/lesson5_nav_2026-12-22/`
- [x] Nav2 limits (0.5 m/s, 0.5 m/s^2, 1.0 rad/s^2) = controller limiters = tipping-safe limits (lesson 10 too, 23 Dec)
- [x] Does it jerk? Small twitches with DWB, half as many with MPPI: F29, `run.sh jerk`, `results/lesson5_jerk_2026-12-22/`

### L5-1 (optional, team promise): MPPI in Omni mode
ASM1 (DI10) promises MPPI so the robot can strafe to line up with a door. Agree with Harry (Nav2 owner) first.
**Tried 22 Dec 2026:** the first version of the block below crept at 0.02 m/s: with 0.5 m/s^2 MPPI may add only 0.025 m/s per step, and Nav2 rounds a
measured speed below 0.02 m/s to 0. With `a*_max` 3.0 / 3.5 and the three `min_*_velocity_threshold` at 0.001 it reached 4 of 4 goals (one run; the
controller's own limiter still keeps the wheels at 0.5 m/s^2). Two more runs: 8 of 8 goals, half the twitches of DWB, 25 s instead of 29 s per goal (F29).
The start that hung is a general Nav2 start-up fault (F30). One early run aborted, not explained. Open: top speed 0.55 m/s on diagonals (cap 0.5),
load on the Pi 5. MPPI is a team decision.
Same change in `lesson6_ws` and `lesson10_ws`. File `lesson5_ws/src/rmitbot_navigation/config/nav2_params.yaml`:
1. Find `    FollowPath:` (line 64, the DWB block) and rename it to `    FollowPathDWB:` (kept to compare; it is no
   longer used because `controller_plugins` lists only `FollowPath`).
2. Find `    controller_frequency: 30. #20.` and replace with `    controller_frequency: 20.0` (MPPI is designed for ~20 Hz, `model_dt` = 1 / frequency).
3. Add above the renamed block (same indentation):
```yaml
    # [NOTE] MPPI, Omni = mecanum can strafe (see ASM1 Proposal, DI10). Speeds = ASM1 corridor 0.5 m/s.
    FollowPath:
      plugin: "nav2_mppi_controller::MPPIController"
      time_steps: 56                # 56 x 0.05 s = 2.8 s look-ahead
      model_dt: 0.05                # = 1 / controller_frequency
      batch_size: 1000              # lower than the 2000 default, lighter for a VM / Pi
      iteration_count: 1
      temperature: 0.3
      gamma: 0.015
      motion_model: "Omni"
      vx_std: 0.2
      vy_std: 0.2
      wz_std: 0.4
      vx_max: 0.5
      vx_min: -0.35
      vy_max: 0.5
      wz_max: 1.5
      ax_max: 3.0                   # not 0.5: see "Tried" above; the limiter in rmitbot_controller.yaml does the 0.5
      ax_min: -3.0
      ay_max: 3.0
      az_max: 3.5
      prune_distance: 1.7
      transform_tolerance: 0.1
      critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic",
                "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "TwirlingCritic"]
      ConstraintCritic: {enabled: true, cost_power: 1, cost_weight: 4.0}
      CostCritic: {enabled: true, cost_power: 1, cost_weight: 3.81, critical_cost: 300.0,
                   consider_footprint: false, collision_cost: 1000000.0,
                   near_goal_distance: 1.0, trajectory_point_step: 2}
      GoalCritic: {enabled: true, cost_power: 1, cost_weight: 5.0, threshold_to_consider: 1.4}
      GoalAngleCritic: {enabled: true, cost_power: 1, cost_weight: 3.0, threshold_to_consider: 0.5}
      PathAlignCritic: {enabled: true, cost_power: 1, cost_weight: 14.0, max_path_occupancy_ratio: 0.05,
                        trajectory_point_step: 4, threshold_to_consider: 0.5,
                        offset_from_furthest: 20, use_path_orientations: false}
      PathFollowCritic: {enabled: true, cost_power: 1, cost_weight: 5.0,
                         offset_from_furthest: 5, threshold_to_consider: 1.4}
      PathAngleCritic: {enabled: true, cost_power: 1, cost_weight: 2.0, offset_from_furthest: 4,
                        threshold_to_consider: 0.5, max_angle_to_furthest: 1.0, mode: 0}
      TwirlingCritic: {enabled: true, cost_power: 1, cost_weight: 10.0}   # stops needless spinning (Omni)
```
`PreferForwardCritic` is left out on purpose (it would stop strafing). The critic weights are the Nav2 documentation
defaults (not tuned for ExcelBot). Also set the three `min_*_velocity_threshold` at the top of `controller_server` to `0.001`. Check: the log says `Created controller : FollowPath of type nav2_mppi_controller::MPPIController`;
a goal to the side makes it strafe instead of turning first.

---

## Lesson 6: Robot Vision (sim)
**Purpose:** camera + AprilTag. A tag at a known place gives an absolute position (docking, drift reset).
**Key idea:** tag size = black square only = 8/10 x 0.162 = **0.1296 m** (`apriltag_params.yaml`; the PDF's 6/8 = 0.1215 is wrong, F31).
apriltag_ros is built from source on the no-sudo PC (OpenCV 5 patch, gotcha in `claude_workspace/findings/bugs_and_fixes.md`).

Done checklist:
- [ ] **Huy: tag size 0.1296** (`lesson6_steps_for_huy.md`, step A), then `--sim 6` again
- [x] PDF read (23 Dec): camera, tag and detector are all there, no other task
- [x] `--sim 6`; `/camera/image` and `/camera/camera_info` publish; RViz Image shows the world
- [x] tag in view (`--sim 6` now drives round the wall and checks it): `ros2 topic echo /detections` lists id 0, TF has `tag36h11:0` near the world position (PDF [3.8, 0, 0.2])
- [ ] decide whether the camera rides the tray (child of `base_link` now; re-parent to `lift_carriage_1` if needed)

---

## Lesson 7: Robot Controller with ESP32 (real)
**Purpose:** swap Gazebo for the real robot. `RmitbotInterface` sends 4 wheel targets over serial and reads 4 speeds + IMU.
**Key idea:** packet order FL, FR, RL, RR on both sides (agreed 17 Dec). Flash **Harry's firmware**
(`Team-KISS-ED3/DC Motor Control`), not the starter in `lesson7_ws/src/rmitbot_firmware/`.

**Steps for Huy: `lesson7_steps_for_huy.md`** (L7-1 to L7-4 and the real-robot order). Tested without the robot: `--sim 7`.

Done checklist:
- [x] PDF read, launch file and firmware tested against each other with a pretend ESP32 (23 Dec)
- [ ] L7-3 damaged serial lines, L7-4 keyboard (Huy, steps A and B)
- [ ] L7-1, L7-2 in Harry's repo (step C)
- [ ] firmware builds and flashes (PlatformIO; `platform = espressif32@8.0.0`, compiled here 23 Dec, not flashed yet)
- [ ] lifted-wheel test: roll each wheel forward by hand, its `/joint_states` speed is positive and has the right name
- [ ] ESP32 on the PC (`/dev/ttyUSB0`): bringup, active controllers, keyboard drives, RViz agrees
- [ ] then the Pi: `controller.launch.py` on the Pi (the PDF's `rmit_controller` is a typo), display + keyboard on the PC
- [ ] `ping` ~10 ms; `chrony` on both; same `ROS_DOMAIN_ID`
- [ ] unplug USB while driving: wheels stop (needs L7-2)

### L7-1: encoder integer division (accuracy)
`Team-KISS-ED3/DC Motor Control/src/MyEncoder.cpp`, line 25. Find:
```cpp
    th = _encoder.getCount() / 4 * 2 * PI / _ENC_RES; // motor angular position in radians
```
Replace with:
```cpp
    th = _encoder.getCount() / 4.0 * 2 * PI / _ENC_RES; // [BUG] 4.0, not 4: integer division dropped counts
```
(The starter firmware in `lesson7_ws` to `lesson10_ws` has the same line.)

### L7-2: watchdog (safety; ASM1 promises one)
`Team-KISS-ED3/DC Motor Control/src/MySerial.cpp`:
1. After `unsigned long Serial_time = 0;` add `unsigned long lastPacketMs = 0; // [NOTE] watchdog: time of the last valid wheel packet`
2. In `applyPacket`, after `rearRight.setTarget(targets[3]);` add `    lastPacketMs = millis();`
3. At the end of the file (brakes softly, because of our 0.75 m/s² limit):
```cpp
// [NOTE] Watchdog: no valid packet for 0.5 s (ROS or the cable is dead) -> brake softly to 0.
// 0.1 rad/s less every 10 ms = 10 rad/s^2 at the wheel = 0.5 m/s^2 for the robot. A hard stop would break our 0.75 m/s^2 limit.
void SerialWatchdog(MotorChannel &frontLeft, MotorChannel &frontRight,
                    MotorChannel &rearLeft, MotorChannel &rearRight)
{
    static unsigned long lastStepMs = 0;
    if (millis() - lastPacketMs < 500 || millis() - lastStepMs < 10)
        return;
    lastStepMs = millis();
    for (MotorChannel *wheel : {&frontLeft, &frontRight, &rearLeft, &rearRight})
    {
        const double target = wheel->getTarget();
        wheel->setTarget(target > 0 ? fmax(target - 0.1, 0.0) : fmin(target + 0.1, 0.0));
    }
}
```
`include/MySerial.h`, after the `SerialDataWrite` line:
`void SerialWatchdog(MotorChannel &frontLeft, MotorChannel &frontRight, MotorChannel &rearLeft, MotorChannel &rearRight);`
`src/main.cpp`, in `loop()` after `SerialDataWrite(...)`: `  SerialWatchdog(frontLeftMotor, frontRightMotor, rearLeftMotor, rearRightMotor);`
Tested with the pretend ESP32 (brakes at 0.5 m/s²) and compiled for the real one (23 Dec). First test with the lift **low**. Tell Harry (his repo).

---

## Lesson 8: Localization with ICM-20948 (real)
**Purpose:** lesson 3 with the real IMU (ESP32 packet -> `imu_sensor_broadcaster` -> `/imu` -> EKF).
**Key idea:** carry the robot and turn it by hand: wheel odometry stays still, the fused pose turns.

### L8-1: EKF listens to topics that do not exist (real bug, fix first)
`controller.launch.py` remaps the topics to `/imu` and `/odom`, but `ekf.yaml` still uses the old names, so `/odom_ekf`
stays empty. File `lesson8_ws/src/rmitbot_localization/config/ekf.yaml`. Find `      imu0 : /imu_sensor_broadcaster/imu`, replace with:
```yaml
      imu0 : /imu    # [BUG] controller.launch.py remaps imu_sensor_broadcaster/imu:=imu
```
Find `      odom0: /mecanum_drive_controller/odometry`, replace with:
```yaml
      odom0: /odom   # [BUG] controller.launch.py remaps mecanum_drive_controller/odometry:=odom
```
(The offline test flags this as L8-1.)

### L8-5: RViz listens to the old topic names (F23, 22 Dec 2026)
Also lessons 9, 10 and `ed3_lab_ws`. Fixed 22 Dec 2026 (table in `lesson3_steps_for_huy.md` step G4).

### L8-2: serial port until the udev rule exists
`lesson8_ws/src/rmitbot_description/urdf/rmitbot_ros2_control.xacro`, find `<param name="port">/dev/esp32</param>`,
replace `/dev/esp32` with `/dev/ttyUSB0`. Change it back once `/dev/esp32` exists (L9-1). The [NOTE] above the line
says the same (since 22 Dec there are no commented-out lines, so the second port is in the note, not a commented line).

### L8-4: IMU covariances (found 22 Dec 2026)
`lesson8_ws/src/rmitbot_controller/config/rmitbot_controller.yaml`, block `imu_sensor_broadcaster:`. It sets only
`sensor_name` and `frame_id`, so `static_covariance_orientation`, `..._angular_velocity` and `..._linear_acceleration`
are the defaults, all 0. That tells the EKF the IMU is perfect, so it follows the drifting DMP yaw completely. After the
IMU check (`claude_workspace/methods/sensor_checks_imu_lidar.md`), add the measured variances as 9-value row-major
matrices (diagonal only), e.g. `static_covariance_angular_velocity: [vx, 0, 0, 0, vy, 0, 0, 0, vz]`.

### L8-6: keep the heading error small (22 Dec 2026)
In the sim, 10 turns leave the wheels 7.42 deg off and the EKF 0.06 deg (no gyro bias set, so a best case). On the robot the two
sources fail differently: wheel error grows with every **turn**, gyro error grows with **time**. Do L8-1 first, then in this order:

1. **Measure the wheel spacing** (robot switched off): left to right wheel centre / 2 = w, front to rear axle / 2 = l. The code
   has w = 0.1605, Fusion says 0.1807. `k = l + w` goes in `rmitbot_controller.yaml`
   (`sum_of_robot_center_projection_on_X_Y_axis`, now 0.2805). If Fusion is right, k is 0.3007 and the wheels are about 26 deg
   off **per turn** until it is changed. If w changes, the wheel joints in `rmitbot_platform.xacro` change too.
2. **Turn test, before.** Tape a line on the floor along the robot. Turn slowly (about 0.5 rad/s) until the robot is back on the line.
   - Yaw from a topic: `ros2 topic echo /odom --once --field pose.pose.orientation`, then `yaw = 2 * atan2(z, w)`. Same for `/odom_ekf`.
   - Do **1 turn first**. Yaw wraps at 180 deg, so 10 turns are only readable when the error is well below 18 deg per turn.
   - Then 10 turns left and 10 turns right. `odom angle = 3600 + (end yaw - start yaw)` in the turning direction;
     `real angle = 3600 + ` what the tape shows. Write down the wheel and the EKF error: this is the "before" row of the report.
3. **Tune k:** `new k = old k * (odom angle / real angle)`, averaged over left and right. This also removes the average slip.
   Tune on the real floor only; the sim's k stays geometric. Same k in lessons 7 to 10 and `rmit_ros2_ws`.
4. **Gyro bias** (firmware, Harry; F26). At start, robot still for 3 s: average gyro z, then subtract it from every reading. Count
   only **new** samples. 0.002 rad/s left over is about 7 deg per minute.
   This corrects `gyr`, **not** the chip's own yaw (the DMP quaternion). Lesson 8's EKF uses both, so it only pays off fully if
   the EKF uses the yaw rate alone (`imu0_config`: yaw false, as in lesson 3). Decide after the 10-minute still test: if the
   chip's yaw stays steady, keep it.
5. **Real noise values:** L8-4.
6. **Turn gently:** the slower the turn and the softer the start, the less the wheels slip.
7. **Turn test, after:** repeat step 2 for the "after" row.
8. **What is left** is corrected by the lidar: SLAM / AMCL moves `map -> odom` (lessons 9, 10); an AprilTag can do it at the door.
   No compass indoors: motors and steel disturb it.

### L8-3: bringup with the ESP32 on the PC
`lesson8_ws/src/rmitbot_bringup/launch/rmitbot.launch.py`: add `controller,` and `localization,` to the return list
(the [NOTE] there marks the place) for the "ESP32 on the computer" test (PDF 2.1). On the Pi (PDF 2.2) run `controller.launch.py` and
`localization.launch.py` there instead. One copy only, never both.

Done checklist:
- [ ] `/imu` ~10 Hz, `/odom_ekf` publishes; still robot: no drift over 1 min
- [ ] L8-6: wheel spacing measured; 10-turn error of the wheels and the EKF written down before and after
- [ ] carry-and-yaw test (90 deg by hand); axes: nose down and roll left match x fwd, y left, z up
- [ ] `view_frames`: `odom -> base_footprint` from `ekf_filter_node`

---

## Lesson 9: Mapping with RPLIDAR (real)
**Key idea:** launch file uses `frame_id: laser_link` (the PDF's `lidar_link` would break the TF) and `/dev/rplidar`.

### L9-1: udev rule (Pi and PC; needs sudo, so not on the school PC)
1. One device at a time: `lsusb`, note `ID vvvv:pppp`.
2. `sudo nano /etc/udev/rules.d/99-serial-aliases.rules`:
```
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", SYMLINK+="esp32"
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", SYMLINK+="rplidar"
```
   (your IDs; these are the PDF's examples)
3. `sudo udevadm control --reload-rules && sudo udevadm trigger`, then `ls -l /dev/esp32 /dev/rplidar`.
Trap: ESP32 boards often use the same CP2102 chip as the RPLIDAR adapter (`10c4:ea60`); add `ATTRS{serial}=="..."`
from `udevadm info -a -n /dev/ttyUSB0 | grep '{serial}' | head -1`, or use `/dev/serial/by-id/`.

### L9-3: scan mode and mounting (measured 22 Dec 2026)
**Scan mode done** (Huy, lesson 9; cascaded to lesson 10 and `rmit_ros2_ws`). The numbers are from the bench: measure again once the lidar is
screwed to the robot (`lidar_check.sh`, which also shows what the mast blocks), then update this and the sim.
`lesson9_ws/src/rmitbot_mapping/launch/rplidar.launch.py`, also in `lesson10_ws` and `rmit_ros2_ws`. Find `'scan_mode': 'Standard',`, replace with:
```python
                'scan_mode': 'Sensitivity',  # [NOTE] Measured on our A1M8: 8% of the points missing, against 53% in Standard
```
**Why:** more points on the walls for SLAM. Mount the lidar with its **narrow (motor) end towards the front of the robot**: that is 0 deg.
Screw it down: the motor's jerk at start turned it about 11 deg on the bench. Then park the robot square to a wall and check in RViz that the scan
line is square too; if not, correct the yaw in `laser_joint` (`rmitbot_laser.xacro`, third `rpy` value).
Numbers: `methods/sensor_checks_imu_lidar.md` section 2.

### L9-2: bringup
`lesson9_ws/src/rmitbot_bringup/launch/rmitbot.launch.py`: add `controller,`, `localization,`, `rplidar,`, `slamtoolbox,`
to the return list (the [NOTE]s there mark the place) for a first all-on-PC test. Until udev exists, apply the L8-2 port swap here too.

Done checklist:
- [ ] `ros2 run rplidar_ros rplidar_composition --ros-args -p serial_port:=/dev/ttyUSB0 -p frame_id:=laser_link -p angle_compensate:=true -p scan_mode:=Sensitivity`, RViz (fixed frame `laser_link`) shows the room
- [ ] lidar measured again on the robot (rate, missing points, noise, blocked sector, 0 deg against a wall)
- [ ] same on the Pi over SSH; `/dev/esp32` and `/dev/rplidar` survive swapping USB ports
- [ ] box in front shows in front in RViz (else `laser_joint` yaw needs pi); build and save a lab map

---

## Lesson 10: Navigation on the real robot
**PDF split:** PC = RViz, SLAM, Nav2; Pi = controller, rplidar.

### L10-1: one launch file per machine
`lesson10_ws/src/rmitbot_bringup/launch/rmitbot.launch.py` leaves out `mapping` (Nav2 gets no map) and has no Pi side.
1. Copy it to `pc.launch.py` and `rpi.launch.py` in the same folder (rebuild once).
2. `pc.launch.py` return list:
```python
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'),  # true = Xbox controller
        display,
        twistmux,
        mapping,            # [NOTE] SLAM on the PC (PDF lesson 10)
        navigation_delayed,
    ])
```
3. `rpi.launch.py` return list:
```python
    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'),
        controller,         # [NOTE] Pi = hardware side
        localization,       # [NOTE] EKF next to the sensors (30 Hz, less Wi-Fi lag)
        rplidar,
    ])
```
4. Pi: `ros2 launch rmitbot_bringup rpi.launch.py`; PC: `ros2 launch rmitbot_bringup pc.launch.py`.
`rmit_ros2_ws` has the same split but nobody starts the lidar or SLAM there; fix it the same way if the team uses it.

Done checklist:
- [ ] robot not tethered; same Wi-Fi, `ROS_DOMAIN_ID`, chrony
- [ ] PC sees the Pi's nodes; `/scan`, `/odom_ekf`, `/map` arrive
- [ ] 2D Goal Pose: real robot gets there around a box; keyboard / Xbox overrides Nav2
- [ ] `htop` on the Pi while navigating (ASM1 U24)

---

## Lesson 11: Vision with the camera (real)
The team uses a **USB webcam** (`usb_cam`), not Camera Module 3 / `camera_ros`. There is no `lesson11_ws`; the package
is `rmit_ros2_ws/src/rmitbot_vision`.
1. Pi: `sudo apt install ros-jazzy-usb-cam ros-jazzy-image-transport-plugins v4l-utils`
2. `v4l2-ctl --list-devices`; set `video_device` in `rmit_ros2_ws/src/rmitbot_vision/config/camera_param.yaml`
   (now `/dev/video2`; often `/dev/video0` on the Pi).
3. Keep `image_width: 640` / `image_height: 480`. (Changed 23 Dec 2026: 320 x 240 cannot read our door tag from 2 m, `methods/tag_limits.md`. Fewer pictures per second save time instead.)
   (`# [NOTE] less lag over Wi-Fi (PDF lesson 11)`).
4. Pi: `ros2 launch rmitbot_vision vision.launch.py`; PC: RViz -> Image, `/image_raw` (or `/image_raw/compressed`).

Done checklist:
- [ ] `ros2 topic hz /image_raw` >= 10 Hz on the PC (ASM1 U9)
- [ ] calibration matches your camera (`ostwebcam.yaml` is the past team's): `ros2 run camera_calibration cameracalibrator --size 8x6 --square <m> --ros-args -r image:=/image_raw`
- [ ] AprilTag on the real camera (measure the black square with a ruler: 0.1296 if the whole tag is printed at 0.162); door tag from 2 m (ASM1 U9)
- [ ] ASM1 text: D4.2 and Table 33 say Camera Module 3 / `camera_ros` -> change to USB webcam / `usb_cam`

---

## After the lessons
- **Wheel track:** URDF 0.1605 vs Fusion 0.1807 (k 0.2805 vs 0.3007). Measure before changing; the lesson 3 yaw test shows the error.
- **Lift bottom height:** measure (rule: carriage bottom at least ~0.227 m above the floor), then set the carriage joint z.
- **payload_z:** measure (lesson 2 step D).
- Commit after each session: `git add <files>` (never `logs/`, `_v1/`), `git commit`. Push from Mint with the GitHub
  token (`git config credential.helper 'cache --timeout=28800'`, then `git push origin main`). `credential.helper=manager` is Windows only.
