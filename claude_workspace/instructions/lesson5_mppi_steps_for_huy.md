# Lesson 5: from DWB to MPPI, and driving without a map (23 Dec 2026)
**Ready (23 Dec, 03:10).** Applied to a copy, these steps give exactly the tested file: 11 of 11 random ward runs passed.
One file: `lesson5_ws/src/rmitbot_navigation/config/nav2_params.yaml`. Four edits, then relaunch (no rebuild). After you, I copy it to lessons 6 and 10.
Results behind every number: `methods/nav_tuning.md`.

## 1. The path follower: MPPI instead of DWB
Delete the whole `# DWB CONTROLLER` part: from `FollowPath:` down to `Twirling:` / `scale: 1.`, up to the next `# =====` line. Put this there (same indentation):

```yaml
    # [NOTE] MPPI (see ASM1 Proposal, DI10): each time it tries 'batch_size' random paths, scores them with the critics and drives the weighted average.
    FollowPath:
      plugin: "nav2_mppi_controller::MPPIController"
      motion_model: "Omni" # [NOTE] Mecanum wheels can also drive sideways.
      batch_size: 1000 # [NOTE] 500 touched a wall in our test, 2000 is smoother but needs twice the processor time.
      wz_max: 1.5
      vx_min: 0.0 # [NOTE] No driving backwards: the lidar cannot see behind the robot. It turns or slides sideways instead.
      critics: ["ConstraintCritic", "CostCritic", "GoalCritic", "GoalAngleCritic", "PathAlignCritic", "PathFollowCritic", "PathAngleCritic", "TwirlingCritic"]
```

## 2. Numbers above it that MPPI needs
| Find | Replace with |
|---|---|
| `controller_frequency: 30. #20.` | `controller_frequency: 20.0 # [NOTE] MPPI plans in steps of 0.05 s = 1/20.` |
| `min_x_velocity_threshold: 0.02` | `min_x_velocity_threshold: 0.001 # [NOTE] MPPI must see slow speeds too, else it thinks the robot stands still.` |
| `min_y_velocity_threshold: 0.02` | `min_y_velocity_threshold: 0.001` |
| `min_theta_velocity_threshold: 0.05` | `min_theta_velocity_threshold: 0.001` |

## 3. Goals outside the map (`global_costmap`)
Under `track_unknown_space: true` add

```yaml
      rolling_window: true # [NOTE] Plan in a 30 x 30 m area around the robot, mapped or not. Without this Nav2 refuses every goal outside the map.
      width: 30
      height: 30
```

## 4. More patience between Nav2's programs (`bt_navigator`)
| Find | Replace with |
|---|---|
| `default_server_timeout: 20` | `default_server_timeout: 200 # [BUG] ms. With 20 a goal was aborted because the planner answered a little late; the Pi is slower.` |

## Check
`bash test_ros2_packages.sh --lesson 5`, then `bash claude_workspace/experiments/random_ward/run.sh hard 2` (about 4 min, ends with PASS or FAIL).
To watch it in Gazebo: `WINDOW=1` in front of `bash`.

## What you need to understand (the lecturer may ask)
- **Planner and controller:** the planner (Theta*) draws the route on the big map once a second. The controller (MPPI) follows it, 20 times a second, on the 2 x 2 m around the robot.
- **How MPPI chooses:** it takes its last plan, changes it randomly 1000 times, drives each version in its head for 2.8 s (56 steps of 0.05 s), and gives each a
  penalty from the critics. The answer is an average where good versions count more. DWB picks ONE of about 1200 fixed speeds instead, so it hops between neighbours.
- **Critics = judges:** Constraint (within the speed limits), Cost (away from obstacles), Goal and GoalAngle (arrive), PathAlign and PathFollow (stay on the route and get on
  with it), PathAngle (face the route), Twirling (do not spin for nothing).
- **Why it never reverses:** the lidar sees 300 deg, not the 60 deg behind the robot. Mecanum wheels can turn on the spot or slide sideways instead.
- **Random but repeatable:** the average of 1000 tries is steady; of 500 it is not, and that run touched a wall.
- **No map yet:** unknown space counts as free. The robot drives towards the goal, the lidar shows the walls, the route is redrawn every second. If there is no way at
  all, it looks everywhere first. So the delivery program needs its own time limit (ASM1: wait 60 s, then return to the sender).
