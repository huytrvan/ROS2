# Whole delivery and sensor watch: steps for Huy (23 Dec 2026)
This replaces the shorter `deliver.py` in `lesson5_return_to_dock_for_huy.md`. Do it in `lesson5_ws` first, I copy it to lessons 6 and 10 after you.
Ready programs (tested, about 150 lines each, read them before you copy them): `claude_workspace/experiments/delivery/deliver.py` and `claude_workspace/experiments/health/health.py`.

## A. `deliver.py`: one delivery, step by step as in ASM1 Table 3
1. Copy it to `lesson5_ws/src/rmitbot_navigation/scripts/deliver.py`, `chmod +x` it.
2. `CMakeLists.txt`, before `ament_package()`: `install(PROGRAMS scripts/deliver.py DESTINATION lib/${PROJECT_NAME})`
3. `package.xml`, under the `nav2_msgs` line: `<exec_depend>nav2_simple_commander</exec_depend>` and `<exec_depend>lifecycle_msgs</exec_depend>`
4. Use: `ros2 run rmitbot_navigation deliver.py X Y YAW --ros-args -p use_sim_time:=true` (without the last part on the robot).

It needs three topics from the second ESP32: `/lift_state` (`up`, `down`, `moving`, `fault`), `/lid_closed` (true, false), `/badge` (text). **Harry's firmware does not send them yet** (`methods/integration_risks.md`, section 2).
To try it without them, publish them by hand: `ros2 topic pub -r 5 /lift_state std_msgs/msg/String "{data: up}"`.

## B. `health.py`: is every sensor still telling the truth?
1. Copy it to `lesson3_ws/src/rmitbot_localization/scripts/health.py` (it watches what the EKF uses), `chmod +x`, install it like A2, start it in `localization.launch.py`.
2. `ros2 topic echo /health` says `ok` or what is wrong. Try it: pull the lidar cable, or lift the robot and turn it.
3. The limits stand at the top with the reason. **They come from Gazebo.** On the robot: record drives, run `experiments/health/try_faults.py`, correct them.

## Gyro drift while loading (F51)
Best in Harry's firmware. If he has no time: `experiments/health/gyro_zero.py` beside `health.py`, let the IMU publish on `/imu_raw` instead of `/imu`, and give `health.py` the raw one (`-r imu:=imu_raw`), so that it still sees the real drift.

## C. Nav2, two changes (`nav2_params.yaml`, `FollowPath`)
Under `vx_min: 0.0 ...` add:
```yaml
      vy_max: 0.2 # [NOTE] ASM1: 0.5 m/s along the corridor, 0.2 m/s sideways to the door.
```
Right after the list of critics (after the line `"TwirlingCritic"]`) add, as far to the right as `critics:`:
```yaml
      PathAngleCritic:
        cost_weight: 14.0 # [NOTE] Must count more than TwirlingCritic (10), else the robot never turns into the corridor and drives most of it sideways.
        max_angle_to_furthest: 0.5
```
Why: before, the robot drove 22.7 of 24.9 m sideways.

In `global_costmap`, `obstacle_layer`, `scan` (not in `local_costmap`), change two numbers (F52):
```yaml
          raytrace_max_range: 10.0
          obstacle_max_range: 10.0 # [NOTE] The lidar sees 12 m. With 2.5 and 3.0 a blocked way was erased again as soon as the robot was between 2.5 and 3 m away, so it went back and forth.
```

**Not in lesson 5, only with a saved map (final project):** `global_costmap` with `rolling_window: false` and no `width`/`height`.

Whole file that was tested: `experiments/random_ward/nav2_hospital.yaml`.

## What you need to understand (the lecturer may ask)
- **Why does it ask the limit switch and not wait 22 s?** A time does not prove that the tray is down. The robot may only drive when the switch says so.
- **`finally`:** runs in every case, so the robot always goes home. Only a fault stops that: it would not be safe to drive.
- **Speed limit topic:** Nav2 listens to `/speed_limit`. 0.2 for the last 1.5 m, 0 means "no limit".
- **ROS clock:** with `use_sim_time` the program counts Gazebo's seconds. With the PC's clock a slow simulation gave a false lift fault.
- **Lifecycle node:** Nav2's programs first load (`configure`), then work (`activate`). `deliver.py` asks `bt_navigator` until it is `active`.
- **Four questions for a sensor:** does it talk, is the value possible, is it stuck, does it agree with the others? (`methods/faults.md`)
