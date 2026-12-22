# Lesson 5: your steps (22 Dec 2026)
**Step A is done (Huy, 22 Dec) and tested.** Left: step C, once in RViz.
PDF tasks: goal in RViz, keyboard above Nav2, obstacles seen and avoided. Future work: tune the yaml. The code did the tasks already, but
Nav2 sometimes **stood still at the wall corner** for up to a minute. Step A fixes that and is the "tune the yaml" part.

## A. Tune Nav2
File: `lesson5_ws/src/rmitbot_navigation/config/nav2_params.yaml` (8 lines; no rebuild, just relaunch).

| Line | Find | Replace with |
|---|---|---|
| 76 | `acc_lim_theta: 3.0` | `acc_lim_theta: 1.0  # [NOTE] Same as the limiter in rmitbot_controller.yaml` |
| 79 | `decel_lim_theta: -3.0` | `decel_lim_theta: -1.0` |
| 83 | `sim_time: .4 #0.8 #1.7` | `sim_time: 1.0  # [NOTE] Look 1 s ahead. With 0.4 s the robot stalled at corners` |
| 95 | `scale: 0.` (under `BaseObstacle:`) | `scale: 0.02  # [NOTE] 0 switches the obstacle check of the path follower off` |
| 146 | `inflation_radius: 0.2` (local costmap) | `inflation_radius: 0.4  # [NOTE] Must be larger than robot_radius (0.3)` |
| 193 | `cost_scaling_factor: 10.0` (global costmap) | `cost_scaling_factor: 4.0  # [NOTE] Lower = cost fades more slowly, so the path keeps away from walls` |
| 194 | `inflation_radius: 0.4` (global costmap) | `inflation_radius: 0.7` |
| 244 | `rotational_acc_lim: 3.2` | `rotational_acc_lim: 1.0` |

## B. What you need to understand (the lecturer may ask)
- **Planner and controller:** the planner (Theta*) draws the whole path on the *global* costmap, once a second. The controller (DWB) picks the
  wheel speeds 30 times a second on the *local* costmap (2 x 2 m around the robot).
- **How DWB chooses:** it simulates many speeds for `sim_time` seconds and scores where each one ends (near the path, near the goal, no
  obstacle). From standstill at 0.5 m/s^2 the robot moves only 4 cm in 0.4 s, less than one 5 cm map cell, so standing still can score
  best. In 1 s it moves 25 cm, so moving wins.
- **Inflation:** every obstacle gets a ring of cost around it. A wider ring that fades slowly pushes the path to the middle of the free space.
- **Priorities (`twistmux.yaml`):** keyboard 20, Xbox 10, Nav2 5. The highest one that sent something in the last 0.5 s drives.
- **Recoveries:** if there is no path or no progress, Nav2 clears the costmaps, spins, waits and backs up, then tries again.
- **"outside bounds":** Nav2 refuses a goal outside the mapped area. Drive around with the keyboard first.
- **Blind sector:** the lidar model does not see the 60 deg behind the robot. Something placed there unseen counts as free, and a mecanum robot can drive
  backwards into it.

## C. Check it yourself in RViz
1. `ros2 launch rmitbot_bringup rmitbot.launch.py`, drive one loop with the keyboard.
2. "2D Goal Pose" on the other side of the wall: the robot drives there.
3. During a drive, press a key in the keyboard window: the robot obeys you; let go: Nav2 goes on.
4. In Gazebo put a box on the path: it appears in the costmap and the robot drives around it.

If the robot ignores every goal, run `ros2 lifecycle get /bt_navigator`: it must say `active`. If not, close everything and launch again (F30).
