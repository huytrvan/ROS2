# Rebuilding everything from scratch (for the report)

These are the exact steps that produced the results in `../results/`, on the school Linux Mint PC (no sudo) on
20 Dec 2026. On Ubuntu 24.04 with sudo, or on the Raspberry Pi 5, the same commands use apt instead of RoboStack.

## 1. Get the code
```bash
git clone https://github.com/huytrvan/ROS2.git ~/Downloads/ROS2
```
The commit that holds a result is in `../log.md` and in `git log`.

## 2. Install ROS 2 Jazzy, Gazebo Harmonic and every package the lessons use
```bash
bash ~/Downloads/ROS2/setup_ros2_ubuntu.sh
```
What it does (see its header for options):
- **no sudo** (school PC): micromamba in `~/ros2_env`, RoboStack env `~/ros2_env/envs/jazzy` with `python=3.12`,
  `ros2-distro-mutex=0.19` and the core list (`ros-jazzy-desktop`, `ros-jazzy-ros-gz`, `ros-jazzy-gz-ros2-control`,
  `ros-jazzy-ros2-control`, `ros-jazzy-ros2-controllers`, `xacro`, `teleop-twist-keyboard`, `robot-localization`,
  `slam-toolbox`, `navigation2`, `nav2-bringup`, `twist-mux`, `twist-stamper`, `usb-cam`, `rplidar-ros`, colcon,
  compilers). Extras are installed with `--freeze-installed` so the solver cannot change the core (G10).
  `libabseil=20260526.0` is pinned (F4). apriltag_ros is built from source into `~/ros2_env/apriltag_ws` with the
  OpenCV 5 patch (F1).
- **sudo** (Ubuntu / Pi): the official ROS apt repository, `ros-jazzy-*` packages.
- Builds every `*_ws` with `colcon build --symlink-install`, adds a `ros2 lessons` block to `~/.bashrc`
  (environment + a `lesson N` helper), then runs `test_ros2_packages.sh --env`.
The script updates itself from GitHub before it runs (F2). Logs: `~/Downloads/ROS2/logs/ros2_setup*.log`.

## 3. Build one lesson again after editing it
```bash
cd ~/Downloads/ROS2/lesson2_ws && source ../run_colcon.bash
```
(`run_colcon.bash` kills every running `gz sim`, deletes `build install log` and rebuilds.
Without `cd`, from any folder: `bash ~/Downloads/ROS2/run_colcon.bash --lesson 2`; also `rmit`, `lab`.)

## 4. Run the lesson by hand (GUI)
```bash
lesson 2 && ros2 launch rmitbot_bringup rmitbot.launch.py
```
Gazebo + RViz + controllers + the keyboard window (`r` / `f` move the lift). Xbox pad: in a second terminal
`lesson 2 && ros2 launch rmitbot_controller teleopjoy.launch.py`.

## 5. Reproduce the test results (headless)
From `~/Downloads/ROS2`:
```bash
bash test_ros2_packages.sh 2
```
Offline checks (~1 min).
```bash
bash test_ros2_packages.sh --sim 2
```
Live test (~5 min): drive, odom vs Gazebo, simulated Xbox pad, lift, measurements -> `logs/lesson2_measurements/<date>/`.
```bash
bash test_ros2_packages.sh --tip
```
Tipping runs (~10 min, needs the payload argument, lesson 2 step A) -> `logs/tipping/<date>/`.
```bash
bash test_ros2_packages.sh --path
```
The four MATLAB WP1 paths (~2 min) -> `logs/paths/<date>/` (paths.png, one CSV per path).
Each line of the output is ✔ / ✘ (with a fix) / ○ to do / ◇ optional / – skipped / • check yourself; full log `logs/ros2_test.log`.

## 6. Figures for the report
- Plots: the PNGs the tests write; for an older CSV `python3 claude_workspace/experiments/plots/plot_lesson2_csv.py <folder>`.
- PlotJuggler, rqt_graph: `../instructions/lessons_2-11_checklist.md`, lesson 2, "Making the report figures".

## 7. What each step changed, and why
- Lesson code: `git log -p -- lesson2_ws` (Huy's commits; the why-comments are in the files).
- Bugs found on the way and their fixes: `../findings/bugs_and_fixes.md`.
- Parameters and their sources: `parameter_sources.md`. Test methods: `testing_methods.md`.
