# Lesson 3: the steps left for Huy (22 Dec 2026)

> **Status 22 Dec 2026:** the lesson 3 code works. It came from the course plus the lesson 2 cascade (`16f1bd8`).
> Tested on the school PC:
> - `--sim 3`: everything passes once the test's own transform-check bug was fixed (`../findings/bugs_and_fixes.md` F14).
> - `--path 3` (new): the lesson's "Future works" measurement (F16).
>
> **Left for you:** B (run the two tests yourself), C (report screenshots). A's clean-up was done by Claude in every
> lesson workspace on 22 Dec (Huy: "clean up all commented code"); A's [NOTE] why-comments are still yours to add if you want them.

Lesson 3 (`03 - ROS2 - Robot Localization.pdf`) adds an IMU and fuses it with the wheel odometry in an EKF
(`robot_localization`). The EKF publishes `odom -> base_footprint`, so the controller must not
(`enable_odom_tf: false`, already set and commented). The PDF's "Future works" asks you to quantify the error in
orientation. B2 does that.

Same format as lesson 2: **file**, **find**, **replace with**, **why** (a comment you can keep). No old-code comments:
git keeps the old version.

---

## A. Old-code comments: done by Claude, 22 Dec 2026 (optional why-comments left for you)

Removed in every lesson workspace with `claude_workspace/experiments/cascade/clean_commented_code.py`. In lesson 3
that was `# imu0 : /imu/out`, `# odom0_differential: false`, the two old IMU origins and `# remappings=[('/imu', ...)]`.
The 15-value legend in `ekf.yaml` became one [NOTE] line.

Optional, if you want the why in the code (`lesson3_ws/src/rmitbot_localization/config/ekf.yaml`):
- above `imu0 : /imu`:
  `# [NOTE] /imu is the topic the Gazebo bridge (gazebo.launch.py) publishes; the real IMU in lesson 8 must use the same name.`
- above `odom0_differential: true`:
  `# [NOTE] true = the EKF uses the change in the wheel pose, not the pose itself, so wheel drift does not pull the estimate back.`
- below `imu0_config: [...]`:
  `# [NOTE] In a 10-turn spin the wheels lose 7.4 deg (they slip); the EKF follows the IMU yaw and stays at 0.0 deg (--path 3).`

After that: `cd ~/Downloads/ROS2/lesson3_ws && source ../run_colcon.bash`, then B.

---

## B. Run the tests

```bash
cd ~/Downloads/ROS2 && bash test_ros2_packages.sh --sim 3
```
Expect all ✔:
- `/imu` at ~100 Hz;
- `/odom_ekf` publishes;
- `odom -> base_footprint` exists;
- lift 0.10 m;
- odometry = Gazebo within 0.011 m after driving.

```bash
cd ~/Downloads/ROS2 && bash test_ros2_packages.sh --path 3
```
About 4 min, no windows. Runs the four MATLAB WP1 paths plus 10 turns in place at 1 rad/s, with `/odom` (wheels),
`/odom_ekf` (wheels + IMU) and the Gazebo true pose. Output: `logs/paths/<date>_lesson3/paths.png` and one CSV per path.
School PC result, 22 Dec (saved in `claude_workspace/results/paths_2026-12-22_lesson3_ekf/`):

| Path | Wheels vs Gazebo at the end | EKF vs Gazebo at the end |
|---|---|---|
| 1 m square, 0.5 m/s | 21 mm, 0.02 deg | 22 mm, 0.00 deg |
| 1 m circle, constant heading | 0 mm, 0.00 deg | 0 mm, 0.00 deg |
| 1 m circle, facing the centre | 6 mm, 0.74 deg | 0 mm, 0.00 deg |
| Ward route 3 m + 0.6 m sideways | 6 mm, 0.02 deg | 6 mm, 0.00 deg |
| **10 turns in place, 1 rad/s** | **7.41 deg** (0.74 deg per turn) | **0.00 deg** |

**How to read it:**
- On straight legs the wheels are already good, so the EKF has nothing to fix.
- Wheel odometry drifts in yaw when the robot turns: the wheels slip, and odometry cannot see slip.
  The 10-turn spin makes that visible: odometry says 3600 deg, the robot turned 3592.5 deg.
- The EKF takes yaw from the IMU, so it stays on the truth.

**Caveat for the report:** the Gazebo IMU's orientation has no drift (only the gyro and accelerometer have noise), so
this is the best case for the EKF. The real ICM-20948 without a magnetometer drifts in yaw too. Repeat the 10 turns on
the real robot (lesson 8) with a tape mark on the floor and compare `/odom` and `/odom_ekf` with the mark.

---

## C. Report items (need your screen)

1. **TF tree.** With the sim running (`ros2 launch rmitbot_bringup rmitbot.launch.py`):
   ```bash
   cd /tmp && ros2 run tf2_tools view_frames
   ```
   Open `frames_<date>.pdf`. The `odom -> base_footprint` arrow must say `Broadcaster: /ekf_filter_node`.
   If it names the controller, `enable_odom_tf` is wrong. Save the PDF for the report.
2. **RViz.** Fixed frame `odom`, add two Odometry displays (`/odom` and `/odom_ekf`), drive in circles with the
   keyboard: the two arrows slowly separate in yaw.
3. **PlotJuggler** (the PDF's tool for "Future works"): `ros2 run plotjuggler plotjuggler`, then Streaming → ROS 2
   Topic Subscriber, and pick `/odom` and `/odom_ekf`. Plot `pose/orientation/yaw` of both (PlotJuggler offers
   quaternion → RPY). Or load `claude_workspace/results/paths_2026-12-22_lesson3_ekf/spin.csv` (Data → Load CSV,
   time column `t_s`) and plot `odom_yaw`, `ekf_yaw`, `gz_yaw`.
4. Lift `r` / `f` in the keyboard window still moves the tray (`--sim 3` checks the topic side).

---

## Traps found while testing lesson 3 (in `findings/bugs_and_fixes.md`)
- **F14:** the old test said "No odom -> base_footprint". That was a test bug (`tf2_echo` piped into `grep` under
  `pipefail`), not the EKF.
- **F15** (lessons 4 to 6, `ed3_room` world): a wall is 0.95 m in front of the spawn point. Driving 0.8 m forward hits
  it. Drive backward or sideways first.
