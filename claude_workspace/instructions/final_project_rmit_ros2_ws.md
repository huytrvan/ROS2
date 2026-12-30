# Final project: `rmit_ros2_ws` (decided by Huy, 22 Dec 2026)

`rmit_ros2_ws` is the only workspace that goes on the robot. The order is:
1. Finish the lessons in their own folders.
2. Put all the lesson code into `rmit_ros2_ws`.
3. Optimize the packages to run very efficiently on the Raspberry Pi 5.

**28 Dec: the driving part (ESP32 link, limiter, Pi launch file) is in `today_28dec_robot_code_for_huy.md`.** The rest below is not started. The ROS 2 code is Huy's to write (`../../CLAUDE.md` section 10), unless he hands a piece to Claude.

## What `rmit_ros2_ws` still needs (read from the code, 22 Dec 2026)
| From | What | State in `rmit_ros2_ws` |
|---|---|---|
| Lesson 9 | lidar on the Pi | `rplidar.launch.py` exists, but `rpi.launch.py` does not start it (it starts rsp, controller, localization) |
| Lessons 9, 10 | SLAM | `slam.launch.py` exists, but neither `pc.launch.py` nor `rpi.launch.py` starts it |
| Lesson 3 | keyboard with the lift keys and the smooth stop (F22, F25) | uses the stock `teleop_twist_keyboard`, so a released key stops the wheels dead |
| Lesson 2 | lift | fixed joint; the second ESP32 drives the real lift, only up to the top switch or down to the bottom switch, no height (Huy, 23 Dec 2026): decide how ROS sends up / down and hears that a switch was reached |
| Lesson 8 | IMU covariances (L8-4) and yaw or yaw rate only | after the IMU is measured |
| Lesson 11 | camera stays at 640 x 480, about 10 pictures per second (320 x 240 cannot read the tag from 2 m) | 640 x 480 already |
| Lesson 5, ASM1 DI10 | MPPI Omni without reversing, goals outside the map (`lesson5_mppi_steps_for_huy.md`) | DWB |
| Hospital ward test, 23 Dec | **Drive with a saved map: slam_toolbox in localization mode (F48, F49), not mapping while driving and not AMCL.** In `nav2_params.yaml`, `global_costmap`: `rolling_window: false`, and remove `width: 30` and `height: 30`. Then the planning area is the whole map. With 30 x 30 m every goal more than 15 m away is refused at once | SLAM and DWB |
| Same test | Draw the way out and the lift shut on the saved map (black line in the `.pgm`), so Nav2 never plans to leave the ward | no map yet |
| Low battery (`../methods/battery_and_faults.md`) | no new delivery after 45 minutes since the last full charge, until the battery can be measured | nothing |

## Worth taking from the archived `ed3_lab_ws`
Get a file back with `git show 0bb7e49:ed3_lab_ws/<path>`:
- `deploy_to_pi.sh`: copies `src` from the laptop to the Pi and builds it there.
- `pi_setup.sh`: one-time Pi install without Gazebo, RViz and Nav2, plus serial access and clock sync (chrony).
- `src/ED3_CHANGES.md`: Duy's reasons for his changes.
- `src/rmitbot_bringup/launch/rmitbot_sim.launch.py`: starts the whole robot in Gazebo from one workspace. `rmit_ros2_ws` has
  no such launch file, so after the merge there is no full simulation of the final code without it.

## Pi 5 optimization: ideas to measure first, not decisions
Measure before changing anything: `htop` per node (ASM1 U24), `ros2 topic hz` and `ros2 topic bw` for the big topics.
- **Measured on 30 Dec:** load per program and one setting tried: `../results/pi_check_2026-12-30/README.md`, last section. The Python programs that listen to every position message cost the most, not Nav2.
- Run only what must be on the robot (ESP32 link, controllers, EKF, lidar, camera driver); RViz stays on the PC. Where SLAM and
  Nav2 run (Pi or PC) is a trade between Pi load and Wi-Fi dropouts.
- Build with `--cmake-args -DCMAKE_BUILD_TYPE=Release`.
- Camera: small image, low frame rate, compressed over Wi-Fi.
- Nav2 costmap size and rates, SLAM scan rate; MPPI costs more CPU than DWB.
- Composable nodes (one process, no copying) for the image pipeline and Nav2.
- Leave packages that only simulation needs out of the Pi install.
- **Delivery and sensor watch:** `delivery_and_health_steps_for_huy.md` (`deliver.py`, `health.py`). Both run on the Pi, else a Wi-Fi loss stops the robot half way.
- **Start slam_toolbox by itself**, not in Nav2's `lifecycle_manager` (F49).
- **Place on the map:** slam_toolbox with `mode: localization` and the saved map, with the three matcher values of F49. AMCL lost the place in the big ward (F47). Settings that work: `experiments/amcl_replay/u_slam_angle_blur.yaml`. Measure again on the real robot, and its load on the Pi.
- **Nav2 footprint:** the robot's true shape instead of `robot_radius: 0.3` once it must work in narrow places (F46): `"[[0.17, 0.205], [0.17, -0.205], [-0.17, -0.205], [-0.195, -0.08], [-0.195, 0.08], [-0.17, 0.205]]"`, and `CostCritic: consider_footprint: true`.
- **Loading (Huy, 23 Dec 2026):** the pharmacist loads the robot at its dock (ASM1). Automatic pick-up at the rack is future work; `slide.py` is the first step towards it. One rule: a person or the robot in an aisle, never both.
- **Never drive where there is no map (F77, open):** `allow_unknown: false` for the planner together with the saved map and `rolling_window: false`. Try it in the simulation first.
