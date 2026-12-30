# Whole delivery and sensor watch: steps for Huy (23 Dec 2026)
This replaces the shorter `deliver.py` in `lesson5_return_to_dock_for_huy.md`. Do it in `lesson5_ws` first, I copy it to lessons 6 and 10 after you.
Ready programs (tested, about 200 lines each, read them before you copy them): `claude_workspace/experiments/delivery/deliver.py` and `claude_workspace/experiments/health/health.py`.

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

## C. Nav2 (`nav2_params.yaml`), new numbers of 24 Dec 2026
**`FollowPath`:** replace the line `vx_min: 0.0 ...` by
```yaml
      vx_min: -0.1 # [NOTE] Only to park. The lidar cannot see behind the robot, so decide.py stops it after 15 cm backwards.
      vy_max: 0.1 # [NOTE] With 0.2 the robot drove the corridors crabwise, nose 20 degrees off.
      prune_distance: 2.5 # [NOTE] m of the route that MPPI looks at. The local_costmap must be larger.
```
Right after the list of critics (after the line `"TwirlingCritic"]`), as far to the right as `critics:`:
```yaml
      PathFollowCritic:
        cost_weight: 10.0 # [NOTE] Twice the normal value: faster in the corridors.
        threshold_to_consider: 0.5 # [NOTE] m. Follow the route until 0.5 m before the goal. With 1.4 it went straight for the dock, across the corner of the counter, and stood still.
      GoalCritic:
        threshold_to_consider: 0.5 # [NOTE] The same distance: from here on straight to the goal.
      PathAngleCritic:
        cost_weight: 14.0 # [NOTE] Must count more than TwirlingCritic (10), else the robot never turns into the corridor.
        max_angle_to_furthest: 0.05 # [NOTE] rad. Always turn the nose into the route.
```
**`general_goal_checker`:** `xy_goal_tolerance: 0.2`, `yaw_goal_tolerance: 3.14`. Only together with `deliver.py`: its `line_up` slides and turns the last bit.
**`progress_checker`:** `movement_time_allowance: 30.0` (it may stand still that long to let people pass).
**`local_costmap`:** `width: 5`, `height: 5`, in `scan`: `raytrace_max_range: 4.0`, `obstacle_max_range: 4.0`.
**`global_costmap`**, in `scan`: `raytrace_max_range: 8.0`, `obstacle_max_range: 8.0` (F52: with 2.5 and 3.0 a blocked way was forgotten and the robot went back and forth).

**Not in lesson 5, only with a saved map (final project):** `global_costmap` with `rolling_window: false` and no `width`/`height`.

Whole file that was tested: `experiments/random_ward/nav2_hospital.yaml`.

**Missing in the list above (found 29 Dec, by comparing with the tested file).** The steps for these were never written:
- `global_costmap`, `inflation_layer`: `inflation_radius: 1.3`, `cost_scaling_factor: 1.5` (lesson 5 has 0.7 and 4.0). It keeps the robot in the middle of the corridor.
- `global_costmap`, `scan`: `topic: /scan_things`. Only `decide.py` sends it, so without that program the planner sees no obstacles.
- `bt_navigator`: `default_nav_to_pose_bt_xml`, the file `experiments/random_ward/nav_to_pose.xml`.
- `decide.py` (gives way to people) runs between `twist_mux` and `accel_limit.py`. `vx_min: -0.1` is only safe together with it.

So take all of part C together with `deliver.py` and `decide.py`, not piece by piece. For the first Nav2 test on the robot use G1 of `today_28dec_robot_code_for_huy.md`.

## D. AprilTag at the dock (lesson 6 and later, 24 Dec 2026)
`deliver.py` already does it: while the robot parks and sees tag 16, it takes the distances from the tag, else from the map. No new node, no change in the EKF.
1. Print tag **36h11 number 16**, black square 130 mm (the size in `apriltag_params.yaml` must be the measured one).
2. Hang it **straight in front of the docked robot**, flat, as high as the camera lens (1.15 m), 1.5 m from the middle of the robot. Another distance: change `TAG_AWAY` in `deliver.py`.
3. The camera must be calibrated (`methods/webcam_check.md`), else every distance is wrong by the same factor.
4. Check: `ros2 run tf2_ros tf2_echo base_footprint tag36h11:16` with the robot at the dock must say about `[1.5, 0.0, 1.15]`.

## What you need to understand (the lecturer may ask)
- **Why does it ask the limit switch and not wait 22 s?** A time does not prove that the tray is down. The robot may only drive when the switch says so.
- **`finally`:** runs in every case, so the robot always goes home. Only a fault stops that: it would not be safe to drive.
- **`line_up`:** where am I on the map (TF `map` -> `base_footprint`), how far is it, drive that way slowly until nothing moves any more. Nav2 is finished then and sends nothing.
- **Why the tag at the dock?** The map is 2 to 7 cm off, the tag 1 cm, because it is close and fixed to the place where the robot has to stand. `apriltag_ros` publishes the tag as a TF frame, so "where is the tag, seen from the robot" is one lookup.
- **Why not the angle from the tag?** A flat tag seen straight from the front looks almost the same when it is turned a few degrees. The lidar map knows the angle better.
- **Why not into the EKF, as the lesson 6 PDF says?** Possible, but then a wrong reading shifts the robot everywhere. Here it only matters for the last few centimetres.
- **Tray on the approach:** only when parked, as ASM1 promises. `RAISE_AT = 1.0` lets it start 1 m before the door, at 0.2 m/s (F98). Every drive starts with `tray('down')`, so it never drives off with the tray up.
- **Speed limit topic:** Nav2 listens to `/speed_limit`. 0.2 for the last 1.5 m, 0 means "no limit".
- **ROS clock:** with `use_sim_time` the program counts Gazebo's seconds. With the PC's clock a slow simulation gave a false lift fault.
- **Lifecycle node:** Nav2's programs first load (`configure`), then work (`activate`). `deliver.py` asks `bt_navigator` until it is `active`.
- **Four questions for a sensor:** does it talk, is the value possible, is it stuck, does it agree with the others? (`methods/faults.md`)
