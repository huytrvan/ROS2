# What can surprise us at integration (23 Dec 2026)
Huy: "Make sure that it can generalize in real world, I don't want surprises when we do integration."
A pass in Gazebo says the logic works. It says nothing about the parts below, because the simulation has them perfect or does not have them.

## 1. Missing: it works in Gazebo, but there is nothing behind it on the robot
| What | Simulation | Real robot, today | Who, what |
|---|---|---|---|
| **Lift** | `/lift_goal` (metres), measured height | Our copy of Harry's second ESP32 (17 Dec) only reads RFID cards: no lift motor, no limit switches, no link to ROS | Harry + Huy: agree on section 2, ask Harry for the newest code |
| Tray down before driving | the test waits for the height | nothing stops the robot from driving with the tray up | needs the bottom switch reported to ROS (section 2) |
| Wheels stop when ROS or the cable dies | not a topic | they keep turning (F40, tested with the pretend ESP32) | Harry: watchdog. ASM1 test U6: 200 ms |
| Emergency stop | not simulated | cuts the power, but the firmware does not read the sense pin of ASM1: its PID keeps pushing and the wheels may jump on release | Harry: read the pin, reset the PID, tell ROS |
| Lid switch, badge reader | acted by the test (`/lid_closed`, `/badge`) | the reader works in Harry's code, but nothing sends it to ROS | Harry: same cable as the lift |
| Sensor watch | `health.py`, tested | not in any lesson yet, limits from Gazebo | Huy: `instructions/delivery_and_health_steps_for_huy.md`, then correct the limits with real drives |
| Gyro drift while loading | corrected by `gyro_zero.py` (F51) | nothing corrects it after the start: 7 deg a minute, it could not leave the dock | Harry: average the gyro whenever the wheels stand still and take it off |
| EKF input | works | lesson 8 `ekf.yaml` listens to topics that do not exist | Huy: L8-1 |
| `rmit_ros2_ws` Nav2 file | lesson 5's (MPPI, radius 0.3 m) | still the old one (DWB, radius 0.18 m) | when lessons 7 to 10 are done |

## 2. Proposal for the lift, so that the simulation and the robot take the same commands
The real lift has no height sensor, only the two limit switches. So ROS may only use **up** and **down**, never "0.23 m".
- **ROS side, the same in both:** `/lift_goal`: 0.0 = down, 0.5 = up. New `/lift_state` (text): `down`, `up`, `moving`, `fault`. The delivery script waits for the state, never for a time or a height.
- **Cable, second ESP32 over USB, 115200, one line each:** ROS sends `<UP>`, `<DOWN>`, `<STOP>` and, like the wheels, something at least every 200 ms. The ESP32 answers `<TOP>`, `<BOTTOM>`, `<MOVING>`, `<FAULT>`.
- **ESP32 rules:** no message for 0.5 s = motor off (the screw holds the tray). No switch after 30 s (normal 22 s) = motor off, `<FAULT>`. After power-on it does not know where the tray is: go down slowly to the bottom switch first.
- **Driving rule:** no goal is sent to Nav2 unless the state is `down`. A fault at the ward: the robot stays and calls the base station, it does not drive with the tray up.

## 3. Different: works in both, but the numbers will not match
Column "tested worse" = what `ROUGH=1` and the rough copy of the robot (section 4) use.
| What | Simulation | Real robot | Tested worse |
|---|---|---|---|
| Wheel radius | exact | 0.0484 to 0.0485 m plus wear and load | 3% wrong |
| Wheel spacing k | exact | 0.2805 or 0.3007, not measured: up to 26 deg wrong per turn | 0.301 instead of 0.2805 |
| Gyro | no bias | about 0.002 rad/s after start-up correction (7 deg/min) | 0.002 rad/s |
| Lidar noise | 1 cm | measured 22 Dec, section 2 of `sensor_checks_imu_lidar.md` | 2 cm |
| Lidar position | exact | screwed on by hand | 1 cm and 2 deg off |
| Robot placed on the dock | exact | by hand | 5 cm, 4 cm, 4.6 deg off |
| Racks and the map | exact | map from SLAM | racks up to 1.5 cm off |
| Computer | 32 fast cores | Pi 5, 4 cores | not here: `pi_budget.md`, `pi_load.py` on the Pi |

## 4. Not in the simulation at all: only the robot can show it
- **Floor:** roller vibration, tiles, dust. Gazebo's wheels slide like perfect rollers, so sideways driving is probably better here than on the robot. Test sideways first.
- **Glass, mirrors, shiny metal, black surfaces:** the lidar sees them badly or not at all. Look for them on the demo route.
- **Anything not at 15 cm height:** table tops, a foot, a flat box. The lidar looks along one plane.
- **Three USB devices:** the lidar and many ESP32 boards have the same chip number (10c4:ea60). The names `/dev/esp32`, `/dev/esp32_lift`, `/dev/rplidar` must use the serial number or the USB port (L9-1), else they swap after a restart.
- **Wi-Fi and clocks (PC + Pi):** campus Wi-Fi often blocks the way ROS finds other computers, and a clock difference of 0.1 s already breaks TF. Own router or hotspot, `chrony` on both. Best: everything needed for driving on the Pi.
- **Supply voltage:** lift motor and four wheels start at the same time, the Pi may restart. The driving rule above also avoids this.

## 5. Order on the real robot: each step must pass before the next
1. Wheels off the floor: each wheel counts up when rolling forward, wheel order, cable out = wheels stop.
2. Lift alone: 10 times up and down, each switch, cable out half way (ASM1 U10).
3. On the floor by Xbox: 2 m forward, 2 m sideways, 10 turns. Measure with tape, correct wheel radius and k (L8-6).
4. Gyro: 5 min standing still (U7). Then covariances (L8-4).
5. Lidar on the robot: square to a wall, blocked sector, noise.
6. Map of the demo route: drive slowly, turn slowly, save under a new name, load it once (F49). Then drive by hand: compare the place with tape marks at 5 points.
7. One Nav2 goal 2 m away, empty room, hand on the emergency stop. Then the whole route, then a person in the way.
8. Whole delivery with the tray. 10 times (ASM1 goal: 9 of 10).
