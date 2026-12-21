# Lesson 2: the code changes left for Huy (20 Dec 2026)

> **Status 21 Dec 2026:** A done by Huy (two bugs fixed by Claude, see `../findings/bugs_and_fixes.md` F12);
> B and C done by Claude at Huy's request; `--sim 2` passes. **Left: D (measure payload_z)**, then E `--tip` if wanted.

You make these edits yourself. Each step says **file**, **find** (the line as it is now), **replace with**, and
**why** (a short comment you can keep in the code). No old-code comments: git keeps the old version
(`git diff`, `git log -p <file>`).

Every edit below was first made on a scratch copy of `lesson2_ws` and tested there (xacro + check_urdf in both
`use_sim` modes, colcon build, the offline test, the headless Gazebo tests). The tested files are in
`claude_workspace/drafts/lesson2_xbox_lift_and_payload/`. If something does not work, compare your file with the
draft one: `diff lesson2_ws/src/<path> claude_workspace/drafts/lesson2_xbox_lift_and_payload/<file>`.

Order: A (payload as a launch argument, needed by the tipping test), B (Xbox lift buttons, optional L2-1),
C (stale comments), D (measure payload_z), then E (rebuild and test).

---

## A. Payload mass and height as launch arguments

**Why:** the tipping runs need three payloads (empty 0.001, rated 1, proof 2.5 kg). Today `payload_mass` is a
fixed property in `rmitbot_platform.xacro`, so each run would need a file edit and a rebuild. As a xacro argument
it is set at launch: `ros2 launch rmitbot_controller controller.launch.py payload_mass:=2.5`. `payload_z` (its
height) becomes an argument too, because 0.06 is a placeholder until you measure it (D).

### A1. `lesson2_ws/src/rmitbot_description/urdf/rmitbot.urdf.xacro`
Find:
```xml
    <xacro:arg name="use_sim" default="true" />
```
Add below it:
```xml

    <!-- [NOTE] Test payload on the tray, set at launch so tipping runs need no file edit:
         ros2 launch rmitbot_controller controller.launch.py payload_mass:=1.0 payload_z:=0.06
         payload_mass in kg (empty 0.001, rated 1, proof 2.5); payload_z = height of the payload's centre of mass
         in the carriage frame (tray floor top is at 0.01), see rmitbot_platform.xacro. -->
    <xacro:arg name="payload_mass" default="0.001" />
    <xacro:arg name="payload_z" default="0.06" />
```
A `xacro:arg` must be declared in the top file; included files can read it with `$(arg ...)`.

### A2. `lesson2_ws/src/rmitbot_description/urdf/rmitbot_platform.xacro`
Find:
```xml
<xacro:property name="payload_mass" value="0.001"/>
```
Replace with:
```xml
<xacro:property name="payload_mass" value="$(arg payload_mass)"/>   <!-- set in rmitbot.urdf.xacro or at launch -->
<xacro:property name="payload_z" value="$(arg payload_z)"/>
```
Then, in `electronics_joint`, find:
```xml
  <origin xyz="0.102 -0.0121 0.06" rpy="0 0 0"/>
```
Replace with:
```xml
  <origin xyz="0.102 -0.0121 ${payload_z}" rpy="0 0 0"/>
```
and in the `[NOTE]` just below, replace the line `- z is set to 0.06 as a placeholder for now until further testing.` with:
```
  - z = payload_z (default 0.06, a placeholder until measured). In this frame the tray floor top is at z 0.01, so
    payload_z = 0.01 + tote floor thickness + height of the payload's centre of mass above the tote floor
    (half its height for an evenly filled box). Higher = worse for tipping.
```

### A3. `lesson2_ws/src/rmitbot_controller/launch/controller.launch.py`
Find:
```python
    robot_description = ParameterValue(Command(['xacro ', urdf_path]), value_type=str)
```
Replace with:
```python
    # [NOTE] payload_mass / payload_z go to the xacro, so a tipping run is: ros2 launch ... payload_mass:=2.5
    robot_description = ParameterValue(Command(['xacro ', urdf_path,
                                                ' payload_mass:=', LaunchConfiguration('payload_mass'),
                                                ' payload_z:=', LaunchConfiguration('payload_z')]), value_type=str)
```
Then in the `return LaunchDescription([` list, add as the first two entries:
```python
            DeclareLaunchArgument('payload_mass', default_value='0.001', description='payload on the tray, kg (not 0)'),
            DeclareLaunchArgument('payload_z', default_value='0.06', description='payload centre of mass in the carriage frame, m'),
```
`DeclareLaunchArgument` and `LaunchConfiguration` are already imported at the top of this file.
Gazebo spawns the robot from `/robot_description` (`create -topic robot_description`), which this file
publishes, so the payload reaches both RViz and Gazebo.

Check: `xacro lesson2_ws/src/rmitbot_description/urdf/rmitbot.urdf.xacro payload_mass:=2.5 | grep -A3 'electronics_link'`
shows `mass value="2.5"`.

---

## B. Xbox lift buttons (L2-1, optional)

> Tested 20 Dec 16:44 on a scratch copy: every lesson 2 live check passes with this node, including "release stops the lift".

**Which buttons, and why these.** Read off your pad over Bluetooth (the layout `xbox_teleop.yaml` already uses):
A 0, B 1, X 3, Y 4, LB 6, RB 7 (2 and 5 are unused on this layout).
- **LB + Y = raise, LB + A = lower.** Y is the top face button and A the bottom one, so up/down is easy to
  remember. LB is already the "dead-man" enable button for driving, so the same rule holds for everything:
  nothing moves unless LB is held. A bumped Y or A alone does nothing.
- **Hold-to-run, not 2 cm per press** (the old checklist proposed steps). The lift can crush fingers (see ASM1
  Proposal, DI6): it should move only while a person holds the buttons, and stop when they let go. With steps,
  a few quick presses queue a move that keeps going after the hands are off.
- **Not while driving** (see ASM1 Proposal, DI5: the tray moves only when parked). A press is ignored while
  `/odom` shows motion, and a running lift stops if the base starts to move.
- Not B, X, RB: RB is turbo; B and X are left free for later (e.g. a door or lock command).
- **Over USB the numbers differ** (A 0, B 1, X 2, Y 3, LB 4, RB 5). Check with `ros2 run joy joy_node` and
  `ros2 topic echo /joy`, press each button, and change the numbers in the yaml (B4) if needed.

How it stops smoothly: on release it sends the goal "here plus the braking distance" (`pos + v|v| / 2a`), so the
`lift_ramp` node brakes at 0.1 m/s^2 instead of turning back.

### B1. New file `lesson2_ws/src/rmitbot_controller/scripts/rmitbot_teleop_joy_lift.py`
Copy the tested file and make it executable:
```bash
cp ~/Downloads/ROS2/claude_workspace/drafts/lesson2_xbox_lift_and_payload/rmitbot_teleop_joy_lift.py ~/Downloads/ROS2/lesson2_ws/src/rmitbot_controller/scripts/
```
```bash
chmod +x ~/Downloads/ROS2/lesson2_ws/src/rmitbot_controller/scripts/rmitbot_teleop_joy_lift.py
```
Read it once: the docstring at the top explains the behaviour, `on_joy` is the button logic, and `stop` is the
smooth stop. It is about 110 lines and uses only `/joy`, `/joint_states`, `/odom` in and `/lift_goal` out.

### B2. `lesson2_ws/src/rmitbot_controller/CMakeLists.txt`
Find:
```cmake
  PROGRAMS scripts/rmitbot_teleop_keyboard.py scripts/lift_ramp.py
```
Replace with:
```cmake
  PROGRAMS scripts/rmitbot_teleop_keyboard.py scripts/lift_ramp.py scripts/rmitbot_teleop_joy_lift.py
```

### B3. `lesson2_ws/src/rmitbot_controller/launch/teleopjoy.launch.py`
In the header comment, below `# - Hold LB to drive, also RB for max speed.`, add:
```python
# - Lift: hold LB + Y to raise, LB + A to lower, release to stop.
```
After the `twist_stamper_node = Node(...)` block (before `return LaunchDescription(`), add:
```python
    # [NOTE] Lift on the pad: hold LB + Y to raise, LB + A to lower, release to stop. teleop_twist_joy only makes a Twist, so this node turns the buttons into a /lift_goal (lift_ramp does the smooth motion).
    joy_lift = Node(
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_joy_lift.py',
        name=       'rmitbot_teleop_joy_lift',
        output=     'screen',
        parameters=[
            config_teleop,
            {"use_sim_time": use_sim_time}],
    )
```
and add `joy_lift,` after `twist_stamper_node,` in the list.
(`config_teleop` is the path to `xbox_teleop.yaml` that the other nodes in this file already use. The node reads
only the block with its own name.)

### B4. `lesson2_ws/src/rmitbot_controller/config/xbox_teleop.yaml`
Add at the end of the file:
```yaml

# [NOTE]
# - Lift buttons (scripts/rmitbot_teleop_joy_lift.py): hold LB + Y to raise, LB + A to lower, release to stop.
# - Hold-to-run because the lift can crush fingers (see ASM1 Proposal, DI6); LB is the same enable button as driving.
# - Numbers follow the Bluetooth layout this pad already uses for LB 6 / RB 7: A 0, B 1, X 3, Y 4 (2 and 5 unused).
#   Over USB the layout differs (A 0, B 1, X 2, Y 3, LB 4, RB 5): check with `ros2 topic echo /joy` and press each button.
# - Ignored while the base moves, and a running lift stops if it starts to move (see ASM1 Proposal, DI5: tray moves only when parked).
rmitbot_teleop_joy_lift:
  ros__parameters:
    enable_button: 6    # LB, same as teleop_twist_joy
    raise_button: 4     # Y (top face button)
    lower_button: 0     # A (bottom face button)
    lift_min: 0.0       # m, = lift_ramp lift_min
    lift_max: 0.5       # m, = lift_ramp lift_max
    lift_accel: 0.1     # m/s^2, = lift_ramp lift_accel (used to stop without turning back)
    parked_speed: 0.02  # m/s, below this the base counts as parked
    parked_turn: 0.05   # rad/s
```

---

## C. Stale comments in `xbox_teleop.yaml` (header, lines 9 to 12)
These still describe the old set-up (no button to hold, turbo 0.6):
```yaml
#   - Sticks drive straight away (no button to hold)
#   - Hold LB (button 6) to drive; also hold RB (button 7) for max speed.
#   - Let go of the sticks and the robot stops.
#   - For the real robot, consider require_enable_button: true again (hold LB),
#   - so a bumped stick can't move it.
```
Replace with:
```yaml
#   - Hold LB (button 6) to drive (require_enable_button: true, so a bumped stick can't move it);
#     also hold RB (button 7) for turbo (0.5 m/s, the ASM1 cap).
#   - Let go of LB or the sticks and the robot stops.
```

---

## D. Measuring payload_z (yes, 0.06 must be measured)
`payload_z` is the height of the payload's centre of mass **in the carriage frame** (`lift_carriage_1`), where the
top of the tray floor is at z = 0.01 m (Duy's CAD; the same point the tipping test pushes on).
1. Put the real tote on the tray. Measure the tote floor thickness `t` (inside floor to the bottom of the tote).
2. For the test payload (e.g. a 1 kg box or bottle), measure its height `h`. For an evenly filled box, its centre
   of mass is at `h/2`.
3. `payload_z = 0.01 + t + h/2`. Example: 3 mm tote floor, 120 mm tall box: 0.01 + 0.003 + 0.06 = 0.073.
4. Put the value in the default in A1 (and A3), or pass it at launch: `payload_z:=0.073`.
A higher payload_z lowers the tipping force: F_tip = m g d / H and the CoM rises. The tipping test prints the CoM
height for each payload, so you can see the effect.

---

## E. Rebuild and test
From `~/Downloads/ROS2/lesson2_ws` (a new script needs one rebuild):
```bash
source ../run_colcon.bash
```
Then, from `~/Downloads/ROS2`:
```bash
bash test_ros2_packages.sh 2
```
Expect L2-1 ✔ and no ✘. Then the live tests (headless, its own ROS domain, does not disturb an open sim):
```bash
bash test_ros2_packages.sh --sim 2
```
This now also checks the pad lift (Y alone: no motion; LB + Y: up; release: stops; LB + A: down) with a simulated `/joy`.
```bash
bash test_ros2_packages.sh --tip
```
About 10 minutes: payloads 0.001, 1 and 2.5 kg. Results in `logs/tipping/<date>/payload_*kg/` (timeseries.csv, tipping.png).
For your measured payload only: `TIP_PAYLOADS="1.0" bash test_ros2_packages.sh --tip`.

Real pad (not automated): `ros2 launch rmitbot_bringup rmitbot.launch.py`, then in a second terminal
`ros2 launch rmitbot_controller teleopjoy.launch.py`. Hold LB + Y: the lift rises at 22.5 mm/s and stops when you let go.

When it all passes, commit (one commit for lesson 2), and tell Claude "lesson 2 is done" for the cascade to the
other workspaces (see `../log.md`, "Cascade list").
