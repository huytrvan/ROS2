# Session context for the rmitbot / ExcelBot ROS 2 workspace

Written 2026-12-16 (updated 2026-12-17) so another Claude session can continue.
Read it fully before touching anything. Trust the code over this file if they disagree,
and re-verify before acting on "current state" claims.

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
- `run_colcon.bash`: `pkill -f "gz sim"` (kills ALL gz sims, intended), then, **only if run from inside a
  `lessonN_ws` folder**, does `rm -rf build install log` and `colcon build --symlink-install`.
  Run it as `source ../run_colcon.bash` or `bash ../run_colcon.bash` from inside the lesson folder.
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
5. **Masses/inertials.** Current URDF sums to about 6.1 kg (base_link 3.928 + carriage 0.891 + electronics 0.7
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
