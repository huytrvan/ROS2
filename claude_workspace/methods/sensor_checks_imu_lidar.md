# Sensor checks: is the hardware what we think, and where do the measured numbers go (22 Dec 2026)

Today every sensor number in the sim is a placeholder: datasheet values, course defaults or Duy's choices. The plan is to
measure the real parts once and put the numbers into three places:

1. **The Gazebo model**, so the sim behaves like the robot: noise, rate, range, field of view.
2. **The ROS config**, so the EKF knows how much to trust each sensor: covariances.
3. **The sensor itself.** This applies only to bias offsets the chip can store (the IMU gyro). Everything else stays in ROS.

## 1. IMU (ICM-20948 on the main ESP32)

### What the "DOF" words mean
- **3 DOF:** gyroscope only (turn rate about x, y, z).
- **6 DOF:** gyroscope + accelerometer (which way is down, so roll and pitch).
- **9 DOF:** adds a magnetometer (compass, which gives an absolute heading).

The ICM-20948 is 9 DOF. Harry's firmware (`MyIMU.cpp`) asks the chip's DMP for the *game rotation vector*. That is a
6-axis fusion that ignores the compass: yaw is integrated gyro and drifts slowly. A planar robot's EKF needs one number
from the IMU, the yaw rate (gyro z), so even a 3-DOF part would do for driving. What matters is the gyro z bias.

### Is it a real ICM-20948? `experiments/imu_check/` (ESP32 sketch, PlatformIO)
`pio run -t upload && pio device monitor`. It prints:
- **I2C scan.** The IMU answers at 0x68 or 0x69. Harry's firmware uses `begin(Wire, 0)` = 0x68; if the board answers
  at 0x69, his `IMUBegin()` fails.
- **WHO_AM_I** (register 0x00, read directly, not through the library):
  - `0xEA` = ICM-20948 (SparkFun library `ICM_20948_WHOAMI`).
  - `0x71` = MPU-9250, `0x70` = MPU-6500 (6-axis), `0x68` = MPU-6050 family.
  - Clone boards sold as "ICM-20948" with another chip show up here.
- **Magnetometer ID** (`magWhoIAm()`, AK09916 WIA1/WIA2 = 0x48/0x09). A failure means no working compass. The firmware
  does not use the compass, so this alone does not stop the robot; it only tells you what the part is.
- **Still test, 30 s, board flat:** mean = bias and std = noise per axis.
  - |acc| should be about 1000 mg.
  - |mag| should be 25–65 µT (more near motors or steel).
  - It also prints the heading drift per minute that the gyro z bias alone would cause, and the gyro z variance for ROS.
- **Move test, 20 s:** turn the board about every axis. An axis whose min and max barely change is dead.

The sketch has not been compiled or run yet: there is no PlatformIO on the school PC. Library calls are from SparkFun's
`ICM_20948.h`: `begin`, `magWhoIAm`, `getAGMT`, `gyrX..magZ`, `statusString`, `dataReady`.

### On the robot (ROS, lesson 8), after the sketch says it is genuine
- **Heading drift:** robot still for 10 min. Record `/imu` orientation yaw at the start and end
  (`ros2 topic echo /imu_sensor_broadcaster/imu`, or a bag). Drift / time = deg per minute. This is the DMP's own result,
  including whatever bias correction it does.
- **10 turns in place against a tape mark** (as `--path 3` in the sim): read the `/odom` and `/odom_ekf` yaw at the
  mark. Wheel slip per turn and EKF error per turn on our real floor. Full procedure and what to do with the result: checklist L8-6.

### Where the numbers go

| Measured | Goes into | Now (placeholder) |
|---|---|---|
| gyro noise std (rad/s) | sim: `rmitbot_imu.xacro` `<angular_velocity><noise><stddev>` | 2e-4 (course) |
| accel noise std (m/s²) | sim: `<linear_acceleration><noise><stddev>` | 1.7e-2 (course) |
| gyro bias (rad/s) | sim: `<bias_mean>` / `<bias_stddev>` in the same noise blocks | 0 (placeholder, lessons 3-6) |
| gyro z variance, yaw drift | real: `imu_sensor_broadcaster` `static_covariance_angular_velocity`, `static_covariance_orientation` (lesson 8 `rmitbot_controller.yaml`) | **all 0 (default)** |
| gyro bias offsets | the chip: `setBiasGyroX/Y/Z()` (SparkFun DMP functions), only if the DMP's own calibration is not enough | not used |

- **Zero covariances matter.** With all zeros, the EKF is told the IMU orientation is perfect, so on the real robot it
  follows the drifting DMP yaw completely. Set them from the measurements before tuning anything else (checklist L8-4).
- **The sim is too kind.** The Gazebo IMU's orientation is ground truth, whatever the gyro noise. For a sim that drifts
  like the real IMU, fuse only the IMU yaw rate in the sim EKF (`imu0_config`: yaw false, vyaw true), with the measured
  gyro bias in the xacro. Yaw false is set in lessons 3 to 6 (22 Dec 2026); the bias is still a placeholder (0). The real
  robot's lessons (8 to 10) and `rmit_ros2_ws` still fuse yaw: decide after the 10-minute still test.

## 2. Lidar (RPLIDAR A1M8)

### Datasheet values vs what is in the sim (`rmitbot_laser.xacro`, lessons 4–6)

| | Datasheet / vendor pages | Sim now (Duy) | Course | Verdict |
|---|---|---|---|---|
| Range | 0.15–12 m (A1M8-R5 and later; R4 and older 6 m) | 0.15–12 m | 0.12–12 | right; check the label for R5/R6 |
| Scan rate | typical 5.5 Hz, adjustable 2–10 Hz (motor PWM) | **10 Hz** | 5 Hz | 10 Hz is the A1's maximum, not its default; the real driver gives about 5.5 Hz unless set |
| Samples | 8000/s → about 1450 points per turn at 5.5 Hz; angular resolution ≤ 1° | 301 points over 300° (1°) | 360 over 360° | fine for the sim (cheaper); the real count depends on the scan mode |
| Range resolution | ≤ 1 % of range (Slamtec); < 0.5 mm (DFRobot) | 0.01 m | 0.02 m | sim is coarser than real; harmless |
| Accuracy | 1 % ≤ 3 m, 2 % 3–5 m, 2.5 % beyond | noise std 0.01 m | 0.01 m | about right up to 1 m; real error grows with range |
| Power | 5 V, 100 mA, 0.5 W | – | – | – |
| Field of view | 360° | 300° (rear ±30° blocked by the mast) | 360° | Duy's assumption, **measure it** |

### Battery and Pi load
- **Power:** the lidar draws about 0.5 W in total. That is small next to the Pi 5 and the four drive motors, and a
  slower scan rate saves almost nothing.
- **Pi CPU:** the driver only parses a 115200-baud serial stream.
- **SLAM (on the Pi in `rmit_ros2_ws/rpi.launch.py`):** slam_toolbox matches a scan only after the robot moves 0.5 m or
  turns 0.5 rad (`minimum_travel_distance/heading` in `slam.yaml`), so its load hardly depends on the scan rate.
- **Wi-Fi to the PC:** a few tens of kB/s, even at 1450 points.
- **What the scan rate does change is reaction time.** At 0.5 m/s the robot moves 9 cm between scans at 5.5 Hz and
  5 cm at 10 Hz. That counts against the 0.3 m stop distance (ASM1 DI6, already at its limit, F-list).
- **Recommendation:** keep the real lidar at its default and set the sim to the *measured* rate, so Nav2 tuning
  transfers.

### Measuring the real one: `experiments/lidar_check/lidar_check.sh`
1. **Port access.** Needs read/write on `/dev/ttyUSB*` (group `dialout`). The school PC has no sudo, so use `huy-vm`
   or the Pi.
2. **Run** `bash lidar_check.sh`. It lists the driver's scan modes, then for each mode prints: rate, points per scan,
   angle step, driver range limits, share of invalid points.
3. **Board on the bench.** `TARGET_DEG=0 TRUE_M=1.000 bash lidar_check.sh` with a flat board 1.000 m away (tape)
   gives range error and noise std. Repeat at 0.3, 2 and 3 m. The std goes into `<noise><stddev>`.
4. **On the robot, nothing near.** The "always closer than 0.30 m" and "always invalid" sectors show what the mast
   really blocks. That gives the sim's `min_angle` / `max_angle`.

The measuring part was tested on fake scans (it read a 1.000 m board as 0.9988 m, std 4 mm with 5 mm noise in).
The driver part first ran on 22 Dec 2026 on `huy-vm` (F27: driver name).

### Measured, 22 Dec 2026 (firmware 1.29, bench, white panel at 1.000 m by tape; `results/lidar_bench_2026-12-22/`)

| Mode | Scan rate | Slots per turn | Missing | Panel at 0 deg | Noise at 0.5-1.5 m / 3-6 m (median) |
|---|---|---|---|---|---|
| **Sensitivity** | 7.3 Hz | 720 | **8 %** | 0.996 m | 1.0 mm / 4.1 mm |
| Boost | 7.3 Hz | 720 | 10 % | 0.996 m | 2.7 mm / 14.6 mm |
| Express | 7.3 Hz | 360 | 22 % | 0.996 m | 1.2 mm / 5.4 mm |
| Standard (lessons 9, 10, rmit) | 7.4 Hz | 360 | **53 %** | 1.011 m (lidar had turned, see below) | 0.8 mm / too few beams |
| Stability | no scan in 260 s | | | | |

- **Use Sensitivity.** Standard takes only 2000 points/s: 2000 / 7.4 = 270 per turn, so at least a quarter of its 360 slots must stay empty.
- **0 deg = the narrow (motor) end**, positive angles to the left (the wall on the right was at -90 deg, 0.34 m). With `laser_joint` rpy 0
  the narrow end must face the front of the robot.
- The 4 mm at 1 m is within the tape's tolerance, so it is not a lidar error figure. The noise does not depend on the tape.
- **The lidar was not fixed to the table.** Huy: the motor jerks at every start and turned it, so he straightened it by hand each time.
  Lines fitted to the wall and the panel behind it show it: tilt about -2 deg in Boost, Express and Sensitivity, about +8.5 deg in Standard
  (11 deg turned), while the distances to both stayed within 1 mm (turned in place, did not slide). At that angle the 0 deg beam meets the
  panel slantwise: 1.011 m x cos(8.5 deg) = 1.000 m, so Standard's extra 11 mm is **not** a range error of the mode. Its 53 % missing points are
  not explained by the turn. The exact 0 deg direction is only known to a few degrees: align it on the robot against a wall (lesson 9).
- Next time: tape or screw the plate down before starting the driver. On the robot it must be screwed down, or every start turns the map.
- Sim vs real: sim 10 Hz (real 7.3), sim noise std 10 mm (real 1 to 4 mm: the sim is pessimistic, keep it), sim 1 deg step (real 0.5).
- Not measured: a flat target at 2 and 3 m, dark or shiny surfaces, and the sector the mast blocks (on the robot, lesson 9).
