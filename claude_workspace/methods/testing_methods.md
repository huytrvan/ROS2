# How the tests work (methods for the report)

Everything here is automated in `test_ros2_packages.sh` (repo root) unless it says otherwise. The one-off scripts used to
find bugs are in `../experiments/`. All Gazebo runs are **headless** (server only, `gz sim -s -r`), so they run on a
PC with no screen and never touch a simulation someone has open.

## 1. Isolation: one test never disturbs another
- Each run gets its own `ROS_DOMAIN_ID` (80-99, random) and `GZ_PARTITION` (e.g. `rostip_<pid>_<payload>`). ROS 2 nodes
  only see nodes in the same domain; Gazebo transport only sees the same partition. Two Gazebos therefore cannot
  produce duplicate `/controller_manager` nodes (gotcha G3).
- Processes start under `setsid` and are killed by process group at the end. From an agent shell (job control) `setsid`
  forks, so the experiments kill by **environment marker** instead:
  `for p in /proc/[0-9]*; do tr '\0' '\n' < $p/environ | grep -qx "GZ_PARTITION=$GZ_PARTITION" && kill ${p#/proc/}; done`
- `LC_NUMERIC=C` so awk reads `6.438` as a number in any locale (F3).
- The keyboard teleop opens an `xterm`; the test puts a dummy `xterm` first on `PATH` and sends the commands itself.

## 2. Ground truth: Gazebo's pose, not odometry
`/odom` is what the robot *believes* (wheel odometry); RViz draws that. Gazebo's world pose is where it *is*. The test
reads `gz topic -e -t /world/<world>/pose/info` (or the Python binding `gz.transport13`, message `Pose_V`) and picks the
entry named `rmitbot`. Comparing the two after the same moves is what exposed the wheel friction bug (F5 / G9):
`../experiments/odom_vs_gazebo/odomcheck.sh`.

## 3. Lesson 2 live test (`--sim 2`)
Order: controllers active (`ros2 control list_controllers`, 3 x active) -> stands still 8 s (odom drift, Gazebo height,
roll, pitch, lift holds) -> `/cmd_vel` type and subscriber (`ros2 topic info -v`) -> drive forward / strafe / turn with
`ros2 topic pub -r 20 -t 40` (2 s) -> odom vs Gazebo -> lift to 0.1 m -> simulated Xbox pad -> measurements.
- Expected distances include the controller's `reference_timeout: 1.0` s: after the last command the controller keeps it
  for up to 1 s, so 2 s of 0.3 m/s gives ~0.8 m, and 2 s of 0.5 rad/s gives ~1.35 rad.
- **Simulated pad:** `ros2 topic pub /joy sensor_msgs/msg/Joy` with the Bluetooth layout (15 buttons, 8 axes). Stick
  forward without LB must not move the base; with LB (button 6) it must. Lift: Y alone nothing; LB+Y for 4 s raises;
  the release message (all buttons 0) stops it within 6 mm; LB+A lowers. The height is read only *after* the release
  message has been sent (F11).
- **Measurements** (node `measure.py`, written by the test): 5 s step of 0.5 m/s then 0, sampled at 50 Hz from `/odom`
  and `/joint_states`.
  - steady speed = mean `odom_vx` over the last 1 s before the command drops to 0;
  - t95 = time from the step until `odom_vx` >= 0.95 x 0.5 m/s;
  - stop distance = odom distance from the moment the command drops to 0 until `|odom_vx|` < 0.01 m/s;
  - **+ 0.05 m reaction** = 0.1 s at 0.5 m/s, the same reaction time ASM1's appendix uses for its 0.30 m (DI6);
  - lift: `/lift_goal` 0.5 from 0; lift time = until within 5 mm of 0.5; cruise speed = slope between 0.1 and 0.4 m.
  CSV to `logs/lesson2_measurements/<date>/`, plus `drive.png`, `lift.png`, and `graph.png` (node/topic graph built
  with `rclpy` graph queries, drawn by Graphviz `dot`; same content as rqt_graph's "Nodes/Topics (all)").

### 3.1 Keyboard, who owns the transform, remembered results (22 Dec 2026)
- **Keyboard:** the launch file starts the keyboard node in `xterm`. The test puts its own `xterm` first on the PATH: a
  Python stand-in that runs the same node in a pseudo-terminal and types what arrives in a pipe. So the lesson's own
  launch arguments and remaps are tested (`/cmd_vel_keyboard` + twist_mux in lessons 5, 6). Keys: `r r` (+0.04 m), `f f`
  (back), then `,` held 1.3 s with a 0.5 s auto-repeat delay and ~33 keys/s, and released. The peak deceleration is read
  from the `/odom` speed over 0.1 s windows: the ramp gives ~0.5 m/s^2, a dead stop several m/s^2 (F22).
- **Who sends `odom -> base_footprint`:** TF in Jazzy carries no sender name, so two facts are combined: the controller's
  live `enable_odom_tf` is False, and the `view_frames` rate is `ekf.yaml`'s `frequency` within 20% (the controller runs at
  100 Hz). The PDF is kept in `logs/tf_tree/`.
- **Run live tests one at a time.** Three at once (lessons 2, 4, 6) slowed Gazebo to about 1/5 speed (`/imu` 18 Hz instead
  of 100) and gave false failures in 4 and 6; alone, both pass. A low `/imu` or `/scan` rate is the sign.
- **Remembered results:** a passed `--sim` / `--path` leaves a stamp in `logs/passed/` with the test's start time. The offline
  checklist then reports it as passed, or asks for a new run when a file in the lesson's `src/` is newer (RViz files excepted).

## 4. Tipping runs (`--tip`)
### 4.1 Hand calculation (in the script, class `Model`)
Read from the URDF made by xacro with the payload argument:
- CoM = sum of each link's mass x (link frame position + inertial origin) / total mass. Link frame positions are the sum of
  joint origins up to the root (all joints have rpy 0), with the lift joint value `q` added to the carriage joint.
- Tipping edges = the wheel contact lines, from the wheel joint origins: front x 0.12, back x -0.12, left y 0.1605,
  right y -0.1605. `d` = horizontal distance from the CoM to the edge in each direction.
- Braking or accelerating at `a` tips the robot when `m a h > m g d`, so **a_max = g d / h** (h = CoM height).
- A horizontal push F at height H tips it when `F H > m g d`, so **F_tip = m g d / H**.
  H = carriage frame height + 0.01 m (tray floor top, `TRAY` in the script).
### 4.2 Gazebo runs
Per payload (0.001, 1, 2.5 kg, `payload_mass:=` at launch): lift at 0 and at 0.5 m; each time a 0.5 m/s step forward
then 0 (brake), the same backwards, and a strafe +0.5 -> -0.5 m/s, all through the 0.5 m/s^2 limiters. Then, lift at the
top and parked: 15 N at the tray in +x, -x, +y, -y for 3 s each (released early if the tilt passes 2 deg), then a slow
ramp from 5 N, +1 N every 0.5 s, in the weakest direction until the tilt passes 2 deg.
- Tilt = largest change of roll or pitch (Gazebo pose) from the value just before the manoeuvre.
- 2 deg = "a wheel has clearly left the floor" (rigid wheels: below the limit the tilt is ~0).
- Pushes use the **ApplyLinkWrench** Gazebo system (added to `empty.sdf` by the script) on `rmitbot::lift_carriage_1`,
  topic `/world/<w>/wrench/persistent`. Calibrated in `../experiments/wrench_calibration/`: full force, applied at the
  link origin, so the script adds the torque `r x F` (r = carriage origin -> tray point) to make it act at the tray.
  Wrenches add up until `/world/<w>/wrench/clear`; never send clear and a new wrench together (F8).
- Output per payload: `timeseries.csv` (time, phase, lift, command, push, odom, Gazebo x y z roll pitch), `tipping.png`.

## 5. Path tests (`--path`)
The four paths of the MATLAB WP1 v3 model (`wp1Paths.m`, same speeds and 0.5 m/s^2 trapezoids): 1 m square at constant
heading, 1 m circle at constant heading, 1 m circle facing the centre (strafes right at v while turning left at v / R),
ward route (3 m at 0.5 m/s, then 0.6 m to the left at 0.2 m/s). The planned **body** velocity is computed analytically
and streamed on `/cmd_vel` at 50 Hz (sim time), open loop, then 3 s of zero. The plan pose is the integral of that
velocity from (0, 0, 0); `/odom` and the Gazebo pose are expressed in their own start frame, so all three start at the
origin facing +x. Reported per path: end error Gazebo vs plan, odom vs plan, odom vs Gazebo (position and heading),
and the largest distance of the Gazebo path from the planned path. Pass lines: odom vs Gazebo < 50 mm and < 3 deg
(RViz shows the truth); Gazebo vs plan < 50 mm ("to do" otherwise, since open loop has no position correction).

Fifth run (22 Dec 2026): **10 turns in place** at 1 rad/s with a 1 rad/s^2 trapezoid (the controller's angular
limiter). It has no path, so it reports the yaw error of wheel odometry against Gazebo (pass < 1 deg per turn) and
is plotted as yaw error against time. The yaw is compared wrapped (atan2 of the difference) at the end. To get the
total turn, unwrap the CSV (`odom_yaw`, `gz_yaw`).

`--path 3` (22 Dec 2026) runs the same in `lesson3_ws`, adding the `/imu` bridge and `localization.launch.py`
(EKF). It also records `/odom_ekf` (`ekf_x`, `ekf_y`, `ekf_yaw` in the CSVs) and checks EKF vs Gazebo with the same
lines (< 50 mm, < 3 deg; spin < 1 deg). This answers the lesson 3 PDF's "Future works" (quantify the orientation
error). The Gazebo IMU's orientation is ground truth with no drift, so the EKF result is a best case.

Live-test gotcha (F14): never pipe a command that does not exit by itself (tf2_echo) straight into `grep -q` in this
script. `pipefail` makes the pipeline fail with the timeout's status even when grep matched; read into a variable.

## 6. Offline checks (no Gazebo)
Per lesson: `xacro` + `check_urdf` in both `use_sim` modes; total mass in range; one root link; lift joint type;
`gz sdf -p` has >= 4 `<fdir1` (lessons 1-6, G9); controller yaml (negative deceleration, `enable_odom_tf` vs EKF);
EKF topics vs launch remaps (L8-1); SLAM yaml; Nav2 speed cap; tag size; serial ports; firmware lines (L7-1, L7-2);
lesson 2: remaps, Xbox LB required, turbo <= 0.5, L2-1 parts present.

## 7. Self-update test of `setup_ros2_ubuntu.sh` (done once, by hand, 20 Dec 2026)
In a scratch folder: a bare repo `origin.git`, two clones `a` (the "PC") and `b` (pushes a newer script). Ran the
self-update block from `a` in five cases: behind + clean (pulled and re-ran itself), up to date (ran on), behind +
uncommitted edit (stopped with instructions), `SKIP_SELF_UPDATE=1` (ran the old copy), remote unreachable (warned, ran on).
