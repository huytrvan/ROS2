# ED3 changes to the lab code (lesson10_ws)

Base: https://github.com/ROS2-rmitbot/lesson10_ws (src only), cloned 17 Dec 2026.
Everything else is the lab code as-is. Every edited line is marked `ED3` in the files.

## Run
    # Gazebo (laptop): Gazebo + RViz + controller + EKF + SLAM + Nav2,
    # keyboard teleop in an xterm (add joy:=true for the Xbox controller)
    ros2 launch rmitbot_bringup rmitbot_sim.launch.py

    # Real robot (lesson 10 split; corrected 17 Dec, see "Fixes from the code review")
    #   Pi:
    ros2 launch rmitbot_controller controller.launch.py      # ESP32 interface + mecanum controller + IMU broadcaster
    ros2 launch rmitbot_localization localization.launch.py  # EKF: publishes odom -> base_footprint
    ros2 launch rmitbot_mapping rplidar.launch.py            # lidar (needs the /dev/rplidar udev rule)
    #   Laptop:
    ros2 launch rmitbot_mapping mapping.launch.py            # SLAM (lab 10 runs it on the PC; it can also run on the Pi)
    ros2 launch rmitbot_bringup rmitbot.launch.py            # RViz + twist_mux/teleop + Nav2 (joy:=true for the Xbox controller)

    # First wheel test, robot on a box, only the ESP32 plugged into the Pi:
    #   Pi:     ros2 launch rmitbot_controller controller.launch.py
    #   Laptop: ros2 launch rmitbot_navigation twistmux.launch.py   (joy:=true for the Xbox controller)

## Robot (rmitbot_description)
- `urdf/rmitbot_platform.xacro`: the ED3 body from Fusion ("Robot v4 - Gazebo Sim")
  replaces the lab's box robot. Lab names kept: base_footprint -> base_link,
  front_left_wheel / front_left_wheel_joint etc.
  - base_link is on the floor (base_joint z = 0, lab: 0.05).
  - Wheel joints at (+-0.12, +-0.1605, 0.04842) m, spinning about +Y with rpy 0
    (the lab rotates the joint instead; same direction: + = rolling forward).
  - Fusion meshes `meshes/ed3_*.stl` (mm, scale 0.001), simple collision boxes and
    spheres (r 0.0484), lift platform fixed at its lowest position, 0.7 kg
    electronics allowance. Total mass 6.19 kg.
- `urdf/rmitbot.urdf.xacro`: new xacro arg `use_sim` (default false).
- `urdf/rmitbot_ros2_control.xacro`: `use_sim` false = lesson 10's ESP32 hardware
  block; true = lesson 6's GazeboSimSystem block + gz_ros2_control plugin.
  Real robot: joints listed **FR, FL, RR, RL**, because the hardware interface
  sends the wheels in list order and the ED3 firmware reads
  `<front-right front-left rear-right rear-left>`. Port `/dev/ttyUSB0`
  (switch to `/dev/esp32` once the udev rule from lab 7 is set up).
- `urdf/rmitbot_imu.xacro`: imu_joint z 0.06 (placeholder).
- `urdf/rmitbot_laser.xacro`: laser_joint (0.12, 0, 0.150) (placeholder); sim scan
  300 deg centred forward (the mast and lift block the rear 60 deg).
- `urdf/rmitbot_gazebo.xacro`: unchanged (the link names match).
- `world/ed3_room.sdf`: ED3 test room (interior wall with a 1 m gap, beds,
  cabinet, trolley), no world plugins, like the lab's room_8x8.world.
  `CMakeLists.txt` installs `world`.
- `launch/gazebo.launch.py`: lesson 6's sim version with the ED3 world; apriltag
  and camera parts left out.
- `launch/display.launch.py`: `use_sim_time` launch arg (default false).

## Controller (rmitbot_controller)
- `config/rmitbot_controller.yaml`: wheels_radius 0.0484 (lab 0.05),
  sum_of_robot_center_projection_on_X_Y_axis 0.2805 (lab 0.29).
- `launch/controller.launch.py`: `use_sim_time` launch arg (default false). When
  true: xacro use_sim:=true, no ros2_control_node (Gazebo runs it), no IMU
  broadcaster (/imu comes from the Gazebo bridge).

## Localization, mapping, navigation, bringup
- `use_sim_time` launch arg (default false) in localization.launch.py (overrides
  ekf.yaml), mapping.launch.py, nav.launch.py and twistmux.launch.py.
  Parameter files unchanged.
- `rmitbot_bringup/launch/rmitbot_sim.launch.py`: new, lesson 6's sim bringup
  with use_sim_time true (no vision).

## Not changed yet
- nav2_params.yaml (robot_radius 0.3, inflation 0.2 / 0.4, speeds 0.4 m/s),
  slam.yaml, ekf.yaml: lab values; tune for ED3 later.
- rmitbot_firmware: unchanged.

## Xbox controller (added 17 Dec)
- `rmitbot_navigation/config/joystick.yaml`: the ED3 Xbox mapping (from the old
  ed3_ws), no button to hold, RB = max speed.
- `rmitbot_navigation/launch/twistmux.launch.py`: `joy` launch arg (default false):
  joy_node + teleop_twist_joy + a twist_stamper into `cmd_vel_joystick`.
- `rmitbot_navigation/config/twistmux.yaml`: the lab's commented joy input enabled,
  priority 4 (lab: 10) so the idle controller's "stop" messages don't block Nav2.
- Both bringups take `joy:=true`. package.xml: joy, teleop_twist_joy, twist_stamper.

## Copying to the Pi (scripts in ~/ed3_lab_ws, outside src)
- `deploy_to_pi.sh user@host [--setup]`: run on the laptop. Copies src (and
  pi_setup.sh) to ~/ed3_lab_ws on the Pi and builds it there. The laptop is the
  master copy; nothing on the Pi is deleted.
- `pi_setup.sh`: run once on the Pi (`--setup` does it). Installs the Pi-side
  packages only (ros2_control, controllers, xacro, robot_localization,
  rplidar_ros, libserial), adds the dialout group, enables chrony. The lab
  package.xml files don't declare ros2_control, the controllers or xacro, so
  rosdep alone would miss them.

## Fixes from the code review (17 Dec 2026)
An independent review (static: the code was read and compared, not run) of this
workspace against lessons 6 and 10, the team firmware and the upstream ROS 2
Jazzy source. These are the changes made from it, with the reasons.

1. **SLAM parameter file was never loaded (lab trap).**
   `rmitbot_mapping/launch/mapping.launch.py` passed the file to slam_toolbox as
   `params_file`, but slam_toolbox's Jazzy `online_async_launch.py` only declares
   `slam_params_file`. ROS 2 launch ignores unknown arguments without an error,
   so slam_toolbox silently ran on its own default parameters and every setting
   in `slam.yaml` (e.g. `min_laser_range` 0.2, `minimum_travel_distance` 0.05)
   had no effect. Fix: renamed the key to `slam_params_file`.
   Source: https://github.com/SteveMacenski/slam_toolbox/blob/jazzy/launch/online_async_launch.py

2. **Invalid comments in `slam.yaml` (lab trap, exposed by fix 1).**
   Three lines ended in `// from chatgtp`. YAML comments start with `#`; `//`
   is not a comment, so the values became text strings (e.g. "100 // from
   chatgtp") instead of numbers. slam_toolbox reads these parameters as numbers,
   so once fix 1 made the file load, the node would have stopped at startup.
   Fix: `//` changed to `#`. (Checked: the three values now load as 100, 0.3, 0.5.)
   Fix 1 and fix 2 have to be made together.

3. **Nav2 recovery behaviours did nothing (lab trap).**
   In `rmitbot_navigation/launch/nav.launch.py` the behavior_server's velocity
   output was remapped to `/cmd_vel_bt_server`, a topic nothing subscribes to.
   The recovery behaviours Nav2 uses when stuck (spin, back up) therefore never
   reached the wheels. Fix: remapped to `/cmd_vel_navigation_unstamped`, the
   same input the Nav2 controller_server uses, which goes through twist_stamper
   and twist_mux to the mecanum controller.

4. **Real-robot run instructions were incomplete.**
   The controller config has `enable_odom_tf: false` (lab setting), so the
   odom -> base_footprint transform comes only from the EKF
   (rmitbot_localization), and the map frame only from SLAM. The lab's
   `rmitbot.launch.py` (PC side) does not start either; the lab's own comment
   lists them on the Pi. The earlier instructions here only listed the
   controller and lidar on the Pi, which would leave Nav2 and RViz without the
   odom and map frames. Fix: "Run" section above now lists the EKF and SLAM.

5. **slam_toolbox added to `pi_setup.sh`,** so SLAM can run on the Pi as well as
   on the laptop.

6. **`deploy_to_pi.sh` wording and ROS_DOMAIN_ID check.** The header said nothing
   on the Pi is deleted, but the build step clears the Pi's build/install/log
   folders; reworded. The domain check compared "0" with "0 (not set)" and
   warned even though both mean domain 0; it now compares the numeric value.

### Review findings for the real robot (not code changes yet)
- **Serial port names:** `/dev/ttyUSB0` for the ESP32 is only safe while it is
  the only USB-serial device; with the lidar also plugged in the names depend
  on plug order. Set up the lab-7 udev rules and switch back to `/dev/esp32`.
- **Clock sync:** the laptop stamps each wheel command and the mecanum
  controller checks its age (`reference_timeout`, 1 s) against the Pi's clock.
  Pi ahead by more than 1 s: all commands rejected. Pi behind: stale commands
  never time out. Make the Pi sync to the laptop (chrony) and check before driving.
- **ESP32 stop timeout:** the firmware keeps the last wheel targets if commands
  stop (no watchdog). Add "no packet for ~0.5 s -> targets 0".
- **Lidar self-returns:** the real RPLIDAR scans 360 deg and will see the mast
  and lift base 0.2-0.3 m behind it (the sim scan is limited to 300 deg). Add a
  laser_filters angular-bounds filter, or raise `min_laser_range` in slam.yaml.
- **Track width:** the wheel inertia offset (y +-0.020 m from the joint)
  suggests the wheel contact centre is about 20 mm further out than the joint,
  which would make lx + ly about 0.301 instead of 0.2805 (~7 % yaw/odometry
  error). Suspected, not verified: measure the real track width.
- **Before the first drive:** wheel `reversed` flags in the firmware (on-a-box
  test), IMU mounting orientation in `rmitbot_imu.xacro`, and a dead-man button
  (`require_enable_button: true`) for the real robot.
- **Sim:** the centre of mass is high (~0.21 m); full-speed steps could tip the
  robot backwards. If seen, lower the speed or add acceleration limits.

## Merge of 17 Dec 2026 (Huy's lesson 2 work into Duy's workspace)
Duy's `ed3_lab_ws` (this folder) was merged with the lesson 2 to 6 work in the study project. Duy's original files are
kept in `_v1/duy_src_17dec/` (study project only). Lines changed in Duy's files are commented out and marked "Merge" or
"merge 17 Dec"; the rest is added.
Added (simulation only, `use_sim_time:=true`):
- Prismatic `lift_carriage_joint` (`rmitbot_platform.xacro`, `use_sim` true; false keeps Duy's fixed joint at z 0.17892),
  lift position interface in the Gazebo `ros2_control` block, `lift_controller`, `lift_ramp` node (`/lift_goal`, 0.0225 m/s,
  0.1 m/s^2), and `rmitbot_teleop_keyboard.py` with r / f lift keys (started by `twistmux.launch.py` in the simulation;
  the real robot keeps the plain keyboard).
- Base acceleration limiters in `rmitbot_controller.yaml` (0.5 m/s^2 linear, 1.0 rad/s^2 angular, decelerations negative).
Changed (all of Duy's values were kept except these):
- `wheels_radius` 0.0484 -> 0.0485 (ASM1: 97 mm wheel). The Gazebo wheel spheres stay 0.0484 (CAD).
- Real-robot wheel order FR, FL, RR, RL -> **FL, FR, RL, RR** (agreed 17 Dec; Harry's firmware in Team-KISS-ED3 was changed to
  send and read that order). Flash the changed firmware with this workspace, or the left and right wheels swap.
- Real-robot wheel velocity clamp +/-1 -> +/-30 rad/s (+/-1 rad/s is only 0.05 m/s).
Not copied: `teleopjoy.launch.py` and `xbox_teleop.yaml` from lessons 8 to 10 (Duy's `joy:=true` route through twist_mux replaces them).
Not run: nothing here has been built or launched since the merge.
