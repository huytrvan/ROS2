# Final project: `rmit_ros2_ws` (decided by Huy, 22 Dec 2026)

`rmit_ros2_ws` is the only workspace that goes on the robot. The order is:
1. Finish the lessons in their own folders.
2. Put all the lesson code into `rmit_ros2_ws`.
3. Optimize the packages to run very efficiently on the Raspberry Pi 5.

Nothing below is started. The ROS 2 code is Huy's to write (`../../CLAUDE.md` section 10), unless he hands a piece to Claude.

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

## Worth taking from the archived `ed3_lab_ws`
Get a file back with `git show 0bb7e49:ed3_lab_ws/<path>`:
- `deploy_to_pi.sh`: copies `src` from the laptop to the Pi and builds it there.
- `pi_setup.sh`: one-time Pi install without Gazebo, RViz and Nav2, plus serial access and clock sync (chrony).
- `src/ED3_CHANGES.md`: Duy's reasons for his changes.
- `src/rmitbot_bringup/launch/rmitbot_sim.launch.py`: starts the whole robot in Gazebo from one workspace. `rmit_ros2_ws` has
  no such launch file, so after the merge there is no full simulation of the final code without it.

## Pi 5 optimization: ideas to measure first, not decisions
Measure before changing anything: `htop` per node (ASM1 U24), `ros2 topic hz` and `ros2 topic bw` for the big topics.
- Run only what must be on the robot (ESP32 link, controllers, EKF, lidar, camera driver); RViz stays on the PC. Where SLAM and
  Nav2 run (Pi or PC) is a trade between Pi load and Wi-Fi dropouts.
- Build with `--cmake-args -DCMAKE_BUILD_TYPE=Release`.
- Camera: small image, low frame rate, compressed over Wi-Fi.
- Nav2 costmap size and rates, SLAM scan rate; MPPI costs more CPU than DWB.
- Composable nodes (one process, no copying) for the image pipeline and Nav2.
- Leave packages that only simulation needs out of the Pi install.
