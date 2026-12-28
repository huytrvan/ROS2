# Mon 28 Dec: robot code ready, into Harry's repo, first drive

One list for today, in order. It replaces `lesson7_steps_for_huy.md` for `rmit_ros2_ws` (that file edits `lesson7_ws`).
You make the edits. Each one is find, replace, why.

| Part | Where | Result |
|---|---|---|
| A | `ROS2/rmit_ros2_ws` | ROS code fit for the robot, low-poly model (A4) |
| B | `Team-KISS-ED3/DC Motor Control` | The wheels stop when the Pi goes silent |
| C | VM | Builds, and passes against a pretend ESP32 |
| D | GitHub | Your repo pushed, two pull requests for Harry |
| E | Pi | **Everything about the Pi and its speed, only here.** Installed, built, started |
| F | Robot | U6, U16, V1, results on the laptop (F8) |

**If time runs out:** A, B, C, E and F1 to F3 are the minimum. D3 can wait. **B must be on the ESP32 before the robot touches the floor.**
**Order:** A to D is development, on your PC and in the VM. Finish it first. Nothing in it needs the Pi. Then do E. The Pi needs nothing before that.

---

## Why each edit (read this before you paste). The Pi reasons are in part E

"Tested" = seen with the pretend ESP32 or in Gazebo, F number in `../findings/bugs_and_fixes.md`. "Read" = found by reading the code.

| Edit | Without it | Why this solution | Known from |
|---|---|---|---|
| A1a time limit | Half a line on the cable freezes ROS | A line takes about 0.01 s, so 0.1 s is long enough and still short | Tested, F40 |
| A1b check the line | One damaged line switches the whole link off | Skipping one of 10 lines a second costs nothing, guessing its values could | Tested, F40 |
| A1c, A1e wheel order | Left and right are swapped: the robot turns the wrong way, and slides the wrong way | Swap on the ROS side, one file, Harry's code stays. **Assumes** the ESP32 runs his repo's code, F1 proves it | Read |
| A1d timer | Harry's `RX OK` resets the timer once a second and that bit of motion is lost, so the wheel **angles** (`/joint_states`, RViz) fall behind. The odometry is not affected, it uses the speeds. It also lets the 0.5 s check of A1a work: `RX OK` alone must not count as a good line | Count time only between two good lines | Read |
| A1a speed 0 | ESP32 silent or only damaged lines: `/odom` drives on for ever | 0.5 s = 5 missing lines, more than a hiccup | Tested, F40 |
| A2 limiter | Commands stop or jump: the wheels stop at once, 8 to 23 m/s$^2$ measured in Gazebo | The limiter brakes with 0.5, 0.6 s after the last key. So the standard ROS keyboard program is good enough, no copy of ours needed | Tested, F22, F41 |
| A3a, A3c limiter last | The controller limits x and y separately: diagonal is $0.5\sqrt{2} = 0.71$ m/s$^2$ | One limiter after `twist_mux` covers keyboard, pad and Nav2 | Tested, F41 |
| A3b keyboard switch | The Pi has no screen, `xterm` cannot open | Same launch file for PC and Pi, one argument | Read |
| A4 low-poly | RViz draws 372,888 triangles | Boxes and cylinders, as Dr Vu's lesson 1 | Counted |
| B1 to B5 link lost | Pi program or cable dead: the wheels keep turning | Only the ESP32 can notice this. 0.2 s = ASM1 U6. One factor for all wheels keeps the direction | Tested without the fix, F40. This version: calculated |
| B6 I2C 50 ms | A broken IMU wire blocks the ESP32 for 2 s, so also its stop | 50 ms is shorter than the 200 ms of the stop | Read |
| B7 `/ 4.0` | Whole-number division: speed jumps in steps of 0.19 rad/s | Steps become 0.05 | Read, compiled |
| B8 version 8.0.0 | A new install gets 9.0.0 and does not compile | 8.0.0 compiled with the encoder library | Tested, F42 |
| B9 stored motor command | Motor power off, wheel turned half a turn by hand or `i` pressed, power on: the wheel races up to 1.3 m/s by itself | The sum in the speed controller only goes away when the wheel turns. Clear it when target **and** speed are 0. 0.1 rad/s = 5 mm/s, just above one encoder step. **Assumes** the floor is flat: on a slope the robot may creep that slowly | Read in the PID library, calculated |
| B10 at most 30 rad/s | A lost decimal point makes 206 out of 2.06. One such line stores half the motor power, and the wheel kicks for about 0.1 s | Skip the line, the next one comes 10 ms later. Our fastest wheel needs less than 17 rad/s | Read, calculated |
| G1 Nav2 file | Robot counted as 0.18 m radius, its corner is at 0.27 m | Your file from lessons 5 and 10: 0.3 m, MPPI | Tested in Gazebo |
| G2 lidar direction | Turned by 180 degrees, obstacles in front appear behind | One box in front of the robot decides it | F57 |
| G3 tag size, lens | Distances to the tag are wrong | Measured values instead of the past team's | F31, F54 |

---

## A. ROS code

### A1. Serial link: `rmit_ros2_ws/src/rmitbot_firmware/src/rmitbot_interface.cpp`

**A1a.** Two edits. Find:
```cpp
  if (arduino_.IsDataAvailable()) {
```
Replace with:
```cpp
  // [NOTE] No good line for 0.5 s: the ESP32 is off, hangs or sends rubbish. Report speed 0, else the odometry drives on for ever.
  if ((rclcpp::Clock().now() - last_run_).seconds() > 0.5) {
    velocity_states_ = {0.0, 0.0, 0.0, 0.0};
    ang_vel_ = {0.0, 0.0, 0.0};
  }
  if (arduino_.IsDataAvailable()) {
```
Find:
```cpp
    arduino_.ReadLine(message);
```
Replace with:
```cpp
    // [NOTE] Wait 0.1 s at most for the end of the line, else a hanging ESP32 freezes ROS as well.
    try {arduino_.ReadLine(message, '\n', 100);} catch (...) {}
```

**A1b.** Find:
```cpp
      while (std::getline(ss, token, '\t')) {
        states_data.push_back(std::stof(token)); // Store the right_vel and left_vel in the vector
      }
```
Replace with:
```cpp
      // [BUG] Skip a damaged line. Without this, one bad line stopped the whole link while the wheels kept turning.
      try {
        while (std::getline(ss, token, '\t')) states_data.push_back(std::stof(token));
      } catch (...) { return hardware_interface::return_type::OK; }   // a letter where a number should be
      if (states_data.size() != 14) return hardware_interface::return_type::OK;   // 4 wheels + 10 IMU values
```

**A1c. Wheel order, receiving.** Find:
```cpp
      velocity_states_.at(0) = states_data.at(0); // front left wheel (order FL, FR, RL, RR = xacro joint order)
      velocity_states_.at(1) = states_data.at(1); // front right wheel
      velocity_states_.at(2) = states_data.at(2); // rear left wheel
      velocity_states_.at(3) = states_data.at(3); // rear right wheel
```
Replace with:
```cpp
      // [BUG] The ESP32 sends FR, FL, RR, RL. Our joints (xacro) are FL, FR, RL, RR, so swap each pair here and in write().
      velocity_states_.at(0) = states_data.at(1); // front left wheel
      velocity_states_.at(1) = states_data.at(0); // front right wheel
      velocity_states_.at(2) = states_data.at(3); // rear left wheel
      velocity_states_.at(3) = states_data.at(2); // rear right wheel
```

**A1d. End of `read()`.** Find:
```cpp
    }
    last_run_ = rclcpp::Clock().now();
  }
  return hardware_interface::return_type::OK;
```
Replace with:
```cpp
      last_run_ = rclcpp::Clock().now();   // [BUG] Only after a good line. 'RX OK' once a second also reset it, and that motion was lost.
    }
  }
  return hardware_interface::return_type::OK;
```

**A1e. Wheel order, sending, in `write()`.** Find:
```cpp
                 << velocity_commands_.at(0) << "\t" // front left wheel
                 << velocity_commands_.at(1) << "\t" // front right wheel
                 << velocity_commands_.at(2) << "\t" // rear left wheel
                 << velocity_commands_.at(3);        // rear right wheel
```
Replace with:
```cpp
                 << velocity_commands_.at(1) << "\t" // front right wheel
                 << velocity_commands_.at(0) << "\t" // front left wheel
                 << velocity_commands_.at(3) << "\t" // rear right wheel
                 << velocity_commands_.at(2);        // rear left wheel
```
**Why on our side:** Harry's repo (f21b257) and the firmware copy for the new boards both use FR, FL, RR, RL already, so one file changes, and the ESP32 stays as it is. It belongs in this file, because only this file talks to the cable.
**It rests on one assumption:** the ESP32 on the robot runs that code. Test F1 proves it. Do not swap the firmware as well.
**This changes the agreement of 17 Dec** (FL, FR, RL, RR everywhere): Harry's repo never got that change. Tell him the order on the cable stays as he has it.

### A2. The limiter into the controller package

**A2a.** Copy (PowerShell, from the folder `ED3 2026C ROS2`):
```powershell
New-Item -ItemType Directory -Force ROS2\rmit_ros2_ws\src\rmitbot_controller\scripts
```
```powershell
Copy-Item ROS2\claude_workspace\experiments\delivery\accel_limit.py ROS2\rmit_ros2_ws\src\rmitbot_controller\scripts\
```

**A2b.** `rmit_ros2_ws/src/rmitbot_controller/CMakeLists.txt`. Find:
```cmake
ament_package()
```
Replace with:
```cmake
# [NOTE] Python scripts need install(PROGRAMS), else ros2 cannot find them.
install(
  PROGRAMS scripts/accel_limit.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
```

### A3. The limiter as last step: `rmit_ros2_ws/src/rmitbot_navigation/launch/twistmux.launch.py`

**A3a.** Find:
```python
('/cmd_vel_out', '/rmitbot_controller/cmd_vel')
```
Replace with:
```python
('/cmd_vel_out', '/cmd_vel_mux')
```

**A3b.** Find:
```python
        remappings=[('cmd_vel', '/cmd_vel_keyboard')],
```
Replace with:
```python
        condition=IfCondition(LaunchConfiguration('keyboard')),  # [NOTE] false on the Pi: xterm needs a screen
        remappings=[('cmd_vel', '/cmd_vel_keyboard')],
```

**A3c.** Find:
```python
    return LaunchDescription([ 
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
```
Replace with:
```python
    # [NOTE] Last step before the wheels: at most 0.5 m/s^2 in total, also when commands stop coming.
    # [BUG] In this workspace '/cmd_vel' is Nav2's output, so the result must go to '/rmitbot_controller/cmd_vel'.
    accel_limit = Node(
        package=    'rmitbot_controller',
        executable= 'accel_limit.py',
        name=       'accel_limit',
        output=     'screen',
        parameters=[{"use_sim_time": False}],
        remappings=[
            ('cmd_vel_mux', '/cmd_vel_mux'),
            ('cmd_vel', '/rmitbot_controller/cmd_vel'), ],
    )

    return LaunchDescription([ 
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
        DeclareLaunchArgument('keyboard', default_value='true'),
        accel_limit,
```
The find text has one space after `([`. If the search finds nothing, search for the second line, then select the `return LaunchDescription([` line above it **as well** before you paste.

**Do not start `teleopkeyboard.launch.py` or `teleopjoy.launch.py` today.** They send straight to the wheels, past the limiter.

### A4. Low-poly robot model (not needed for the first drive, do it after A1 to A3)

**What it does and does not do.** It makes **RViz on the laptop or VM** lighter. It does **not** make the Pi faster: `robot_state_publisher` and the controller read only names, positions and masses from the URDF. Only a program that draws (RViz, Gazebo) opens a mesh, and none runs on the Pi.
**Dr Vu's way:** his lesson 1 model is "based on cubes and cylinders", with no mesh for the body and wheels. His detailed `base_link.STL` in the same package is not low-poly at all: 272,578 triangles. Ours has 372,888 for everything drawn (body 154,910, lidar 83,482, four wheels 113,264, carriage 17,064, IMU 4,168). After this step: 11 simple shapes.
Our collision shapes are boxes already, so the drawing uses the same sizes. Masses and joints stay as they are.

**A4a. Body.** `rmitbot_description/urdf/rmitbot_platform.xacro`. Find:
```xml
  <visual>
    <origin xyz="0 0 0" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_base_link.stl" scale="0.001 0.001 0.001"/>
    </geometry>
    <material name="white" />
  </visual>
```
Replace with:
```xml
  <!-- [NOTE] Low-poly: boxes instead of the CAD mesh (155 000 triangles), so RViz stays fast. Same sizes as the collision boxes below. -->
  <visual>
    <origin xyz="0 0 0.077" rpy="0 0 0"/>
    <geometry><box size="0.29 0.306 0.10"/></geometry>
    <material name="white"><color rgba="1 1 1 1"/></material>
  </visual>
  <visual>
    <origin xyz="-0.160 0 0.122" rpy="0 0 0"/>
    <geometry><box size="0.07 0.15 0.10"/></geometry>
    <material name="white" />
  </visual>
  <visual>
    <origin xyz="-0.120 0 0.627" rpy="0 0 0"/>
    <geometry><box size="0.04 0.02 1.0"/></geometry>
    <material name="white" />
  </visual>
```

**A4b. Lift carriage.** Same file. Find:
```xml
  <visual>
    <origin xyz="0.064 -0.0121 -0.17892" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_lift_carriage_1.stl" scale="0.001 0.001 0.001"/>
    </geometry>
    <material name="white" />
  </visual>
```
Replace with:
```xml
  <visual>
    <origin xyz="0.102 -0.0121 0.005" rpy="0 0 0"/>
    <geometry><box size="0.204 0.306 0.010"/></geometry>
    <material name="white" />
  </visual>
  <visual>
    <origin xyz="0.003 -0.0121 0.0595" rpy="0 0 0"/>
    <geometry><box size="0.006 0.306 0.119"/></geometry>
    <material name="white" />
  </visual>
```

**A4c. Four wheels.** Same file, one edit for each wheel. The wheel sits 17.5 mm outside its joint, as in the CAD.

Front left. Find:
```xml
    <origin xyz="-0.12 -0.1605 -0.04842" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_wheel_front_left_1.stl" scale="0.001 0.001 0.001"/>
    </geometry>
```
Replace with:
```xml
    <origin xyz="0 0.0175 0" rpy="1.5708 0 0"/>
    <geometry><cylinder radius="0.0484" length="0.054"/></geometry>
```

Front right. Find:
```xml
    <origin xyz="-0.12 0.1605 -0.04842" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_wheel_front_right_1.stl" scale="0.001 0.001 0.001"/>
    </geometry>
```
Replace with:
```xml
    <origin xyz="0 -0.0175 0" rpy="1.5708 0 0"/>
    <geometry><cylinder radius="0.0484" length="0.054"/></geometry>
```

Rear left. Find:
```xml
    <origin xyz="0.12 -0.1605 -0.04842" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_wheel_rear_left_1.stl" scale="0.001 0.001 0.001"/>
    </geometry>
```
Replace with:
```xml
    <origin xyz="0 0.0175 0" rpy="1.5708 0 0"/>
    <geometry><cylinder radius="0.0484" length="0.054"/></geometry>
```

Rear right. Find:
```xml
    <origin xyz="0.12 0.1605 -0.04842" rpy="0 0 0"/>
    <geometry>
      <mesh filename="package://rmitbot_description/meshes/ed3_wheel_rear_right_1.stl" scale="0.001 0.001 0.001"/>
    </geometry>
```
Replace with:
```xml
    <origin xyz="0 -0.0175 0" rpy="1.5708 0 0"/>
    <geometry><cylinder radius="0.0484" length="0.054"/></geometry>
```

**A4d. Lidar.** `rmitbot_laser.xacro`, **both places** (Replace All). Find:
```xml
<mesh filename="package://rmitbot_description/meshes/laser_link.STL" />
```
Replace with:
```xml
<cylinder radius="0.036" length="0.054" />
```

**A4e. IMU.** `rmitbot_imu.xacro`, **both places** (Replace All). Find:
```xml
<mesh filename="package://rmitbot_description/meshes/imu_link.STL" />
```
Replace with:
```xml
<box size="0.017 0.021 0.003" />
```
It is checked in C2.
A plain cylinder looks the same while it turns. To see a wheel turn, use `/joint_states`, not RViz. Keep the STL files: the lessons use them, and git has the old model.

### What you need to understand (Dr Vu may ask)
- **The chain:** keyboard, pad or Nav2 -> `twist_mux` picks one -> `/cmd_vel_mux` -> `accel_limit` -> `/rmitbot_controller/cmd_vel` -> wheel controller -> `write()` -> ESP32.
- **Who stops the robot:** key let go: `accel_limit`, after 0.6 s. Pi program or cable dead: the ESP32 (part B). ESP32 itself hangs: only the main switch.
- Wrong wheel order hides well: driving straight still works, and `/odom` still looks right, because both directions are swapped the same way.

---

## B. ESP32: stop when the Pi goes silent (you edit, Harry reviews it as a pull request)

Folder `Team-KISS-ED3/DC Motor Control`. First make a branch, so his `main` stays untouched:
```powershell
git -C Team-KISS-ED3 switch -c pi-ros2
```

**B1.** `src/MySerial.cpp`. Find:
```cpp
unsigned long Serial_time = 0;
```
Replace with:
```cpp
unsigned long Serial_time = 0;
static unsigned long lastPacketMs = 0; // time of the last valid wheel command
```

**B2.** Same file. Find:
```cpp
    rearLeft.setTarget(targets[3]);
```
Replace with:
```cpp
    rearLeft.setTarget(targets[3]);
    lastPacketMs = millis();
```

**B3.** Same file, add at the very end:
```cpp

// [NOTE] No valid command for 0.2 s (Pi program or cable dead): brake softly to 0.
// The fastest wheel loses 10 rad/s per second = 0.485 m/s^2 with r = 0.0485 m. All four are multiplied by the
// same factor, so the robot keeps its direction. Taking the same amount off each wheel would turn it while braking.
void SerialWatchdog(MotorChannel &frontLeft, MotorChannel &frontRight,
                    MotorChannel &rearLeft, MotorChannel &rearRight)
{
    static unsigned long lastStepMs = 0;
    static bool lost = false;
    const unsigned long now = millis();

    if (now - lastPacketMs < 200)
    {
        lost = false;
        lastStepMs = now;
        return;
    }
    if (now - lastStepMs < 10)
        return;
    const double seconds = fmin((now - lastStepMs) / 1000.0, 0.05); // at most 0.05 s per step: after a slow loop() the wheels must not lose a lot of speed at once
    lastStepMs = now;

    MotorChannel *wheels[] = {&frontLeft, &frontRight, &rearLeft, &rearRight};
    double fastest = 0;
    for (MotorChannel *wheel : wheels)
        fastest = fmax(fastest, fabs(wheel->getTarget()));
    if (fastest == 0)
        return;

    if (!lost)
        Serial.println("!LINK_LOST"); // ROS skips lines that do not start with '<'
    lost = true;

    const double factor = fmax(fastest - 10.0 * seconds, 0.0) / fastest;
    for (MotorChannel *wheel : wheels)
        wheel->setTarget(wheel->getTarget() * factor);
}
```

**B4.** `include/MySerial.h`. Find:
```cpp
void SerialDataWrite(MotorChannel &frontLeft, MotorChannel &frontRight, MotorChannel &rearLeft, MotorChannel &rearRight);
```
Replace with:
```cpp
void SerialDataWrite(MotorChannel &frontLeft, MotorChannel &frontRight, MotorChannel &rearLeft, MotorChannel &rearRight);
void SerialWatchdog(MotorChannel &frontLeft, MotorChannel &frontRight, MotorChannel &rearLeft, MotorChannel &rearRight);
```

**B5.** `src/main.cpp`. Find:
```cpp
  SerialDataWrite(frontLeftMotor, frontRightMotor, rearLeftMotor, rearRightMotor);
```
Replace with:
```cpp
  SerialDataWrite(frontLeftMotor, frontRightMotor, rearLeftMotor, rearRightMotor);
  SerialWatchdog(frontLeftMotor, frontRightMotor, rearLeftMotor, rearRightMotor);
```

**B6.** `src/MyIMU.cpp`. Find:
```cpp
    Wire.setTimeOut(2000);
```
Replace with:
```cpp
    Wire.setTimeOut(50); // [BUG] Was 2000 ms: a broken IMU wire then blocks loop(), so SerialWatchdog() cannot brake the wheels in that time
```

**B7.** `src/MyEncoder.cpp`. Find:
```cpp
_encoder.getCount() / 4 * 2 * PI
```
Replace with:
```cpp
_encoder.getCount() / 4.0 * 2 * PI
```
Speed then moves in steps of 0.05 instead of 0.19 rad/s. V1 allows 5% of 6.2 rad/s = 0.31, so 0.19 uses up most of it.

**B8.** `platformio.ini`. Find:
```ini
platform = espressif32
```
Replace with:
```ini
platform = espressif32 @ 8.0.0
```
Without a number, a new computer gets 9.0.0, and the encoder library does not compile there.

**B9.** `src/MyController.cpp`. Find:
```cpp
    _PID.SetTunings(_kp, _ki, _kd); // Set the PID tuning parameters
```
Replace with:
```cpp
    // [BUG] When the wheel should stand still and does, clear the PID's stored sum. Without this, a wheel turned by hand or a command given
    // while the motor power is off stays stored, and the wheel races as soon as the power comes on.
    if (*_ref == 0 && fabs(*_input) < 0.1)
    {
        _PID.SetMode(MANUAL);
        *_output = 0;
        _PID.SetMode(AUTOMATIC); // starts again from output 0
        return;
    }
    _PID.SetTunings(_kp, _ki, _kd); // Set the PID tuning parameters
```

**B10.** `src/MySerial.cpp`. Find:
```cpp
        if (end == cursor || !isfinite(targets[i]))
```
Replace with:
```cpp
        if (end == cursor || !isfinite(targets[i]) || fabs(targets[i]) > 30) // rad/s, same limit as in the xacro
```

**Pins, news of 28 Dec, evening:** Harry sent his pin list again. Front right in it uses drive 4 and 16 and encoder 15 and 2, the same set as his code. **Leave `MySetup.h` as it is**, if the wiring is still the one of that list. The order inside the pairs differs between list and code, so F1 and the first run in the air must prove the directions.

**Pins:** this code has front right on drive 16/4 and encoder 2/15 (Harry's "tested pins"). Our note of 17 Dec says drive 16/2 and encoder 4/15. **Settle which one is wired before you flash or plug in the ESP32**, not only before motor power: with the wrong set, one of its outputs works against an encoder output as soon as it starts, and that can damage a pin. For Ben's board or our new boards, Harry sets the pins of the board that is fitted. Do not mix.

---

## C. Test in the VM, before the robot

**C1.** Get your edits into the VM: do D1, then `git pull` in the VM. Harry's branch the same way: do D2, then `git fetch` and `git switch pi-ros2` in the VM's `Team-KISS-ED3`.

**C2.** Build. It must end without `Failed`:
```bash
cd ~/Downloads/ROS2 && bash run_colcon.bash --lesson rmit
```
If you did A4, this must say `Successfully Parsed XML`:
```bash
source ~/Downloads/ROS2/rmit_ros2_ws/install/setup.bash && xacro ~/Downloads/ROS2/rmit_ros2_ws/src/rmitbot_description/urdf/rmitbot.urdf.xacro > /tmp/r.urdf && check_urdf /tmp/r.urdf | head -3
```

**C3.** Your code against a pretend ESP32 that runs the firmware from part B. About 1 minute, every line must say `ok`:
```bash
cd ~/Downloads/ROS2 && WS=$PWD/rmit_ros2_ws CASES="drive letters short half silent unplug crash" bash claude_workspace/experiments/virtual_esp32/run.sh "$HOME/Downloads/Team-KISS-ED3/DC Motor Control" logs/virtual_esp32_rmit
```
`drive` checks the wheel order, `crash` checks part B. This test does not include `accel_limit`: C4 does.

**C4.** Does the limiter start and send? Terminal 1:
```bash
source ~/Downloads/ROS2/rmit_ros2_ws/install/setup.bash && ros2 launch rmitbot_navigation twistmux.launch.py keyboard:=false
```
Terminal 2, must say about 50:
```bash
source ~/Downloads/ROS2/rmit_ros2_ws/install/setup.bash && ros2 topic hz /rmitbot_controller/cmd_vel
```

---

## D. GitHub (PowerShell, from the folder `ED3 2026C ROS2`)

**State on 29 Dec, 00:30:** D1 and D2 are done. Harry merged the firmware into his `main` (`af43bb9`), together with his own newer pin change (`c503eb2`). C3 passes with that version too. **So the ESP32 gets `main`, not `pi-ros2`.** D3 is open and can wait until the robot has driven.

**D1. Your repo.** The second command makes the limiter executable. Windows does not store that, and in the VM it would not start.
```powershell
git -C ROS2 add rmit_ros2_ws claude_workspace setup_pi.sh
```
```powershell
git -C ROS2 update-index --chmod=+x rmit_ros2_ws/src/rmitbot_controller/scripts/accel_limit.py
```
```powershell
git -C ROS2 commit -m "Robot workspace ready for the Pi: wheel order, damaged lines, acceleration limit"
```
```powershell
git -C ROS2 push
```

**D2. Pull request 1: the firmware (B1 to B10).**
```powershell
git -C Team-KISS-ED3 commit -am "Wheels brake when the Pi goes silent for 0.2 s"
```
```powershell
git -C Team-KISS-ED3 push -u origin pi-ros2
```
If the push is refused, you can only read his repo: ask Harry for write access.
Then open https://github.com/hazzgo/Team-KISS-ED3/compare/main...pi-ros2 and choose **Create draft pull request**. Tell him in it:
- what changes: braking after 0.2 s without a command, IMU timeout, `/ 4.0`, fixed platform version, and the speed controller forgets its stored sum when a wheel stands still (B9, the reason is in the comment), and wheel speeds above 30 rad/s are ignored
- what stays: pins, the wheel order on the cable, the numbers of the speed controller
- your question: is front right wired to drive 16/4 and encoder 2/15, or to 16/2 and 4/15?
- what is tested so far (C3), and what is not (the robot)

**Who flashes the ESP32, and from which branch, agree on it before motor power.** Flash `main` (merged on 29 Dec). After F3 (U6) passes, tell Harry the result.

**D3. Pull request 2: the ROS workspace, after C3 passes.** Its own branch, so Harry can merge the firmware without waiting for this. It can also wait until after the tests. Left out on purpose: the course's old firmware (wrong pins, somebody could flash it by mistake) and the calibration pictures.
```powershell
git -C Team-KISS-ED3 fetch
```
```powershell
git -C Team-KISS-ED3 switch -c ros2-workspace origin/main
```
```powershell
robocopy ROS2\rmit_ros2_ws Team-KISS-ED3\rmit_ros2_ws /E /XD arduino_firmware calibrationdatawebcam build install log /XF *.tar.gz
```
```powershell
Set-Content -Encoding ascii Team-KISS-ED3\rmit_ros2_ws\.gitattributes "* text=auto eol=lf"
```
```powershell
git -C Team-KISS-ED3 add rmit_ros2_ws
```
```powershell
git -C Team-KISS-ED3 update-index --chmod=+x rmit_ros2_ws/src/rmitbot_controller/scripts/accel_limit.py
```
```powershell
git -C Team-KISS-ED3 commit -m "Add the ROS 2 workspace for the Raspberry Pi"
```
```powershell
git -C Team-KISS-ED3 push -u origin ros2-workspace
```
Open https://github.com/hazzgo/Team-KISS-ED3/compare/main...ros2-workspace. Afterwards go back to the firmware: `git -C Team-KISS-ED3 switch main`.
After Harry has merged it, edit the workspace in **one** repo only and tell the other. Which one: you and Harry decide.

---

## E. The Pi: production only (start when C is all `ok`)

**Rule: the Pi only runs what the robot needs to work.** Drawing, simulating and trying out happens on the PC or in the VM.

| Runs on the Pi | Never on the Pi |
|---|---|
| ESP32 link and wheel controller, EKF, `twist_mux`, limiter | RViz, Gazebo, `display.launch.py`, `pc.launch.py` |
| From Thursday: lidar, SLAM, camera, tag detector | Pretend ESP32 (part C), `test_ros2_packages.sh`, `setup_ros2_ubuntu.sh`, lesson folders |
| For the final run: Nav2, `deliver.py`, `health.py` | PlatformIO: flash the ESP32 from a laptop |

By hand and only during a test: the keyboard program, `miniterm` (F1), `pi_load.py` (F6). They use nothing when closed.

| Edit | Without it | Why this solution | Known from |
|---|---|---|---|
| E0a Pi launch | `twist_mux` and the limiter are not started on the Pi | Everything needed to brake is on the robot, so lost Wi-Fi is harmless | Read |
| E0b PC launch | Two limiters send different speeds to the same wheels | One place only: the Pi | Read |
| E2 Release | The compiler leaves the C++ slow | Standard setting for a finished program | Not measured on our Pi |
| E4 `/dev/esp32` | The port number can change after a restart, then ROS opens the wrong device | A fixed name | Course lesson 9 |
| E1 small download | 376 MB with all lessons | 65 MB, only the robot workspace | Tested on this PC |
| E2 no `--symlink-install` | Changing a source file changes the running robot | The Pi runs a finished copy. A change counts only after a new build | Read |
| E2 own script for the Pi | The PC script builds the lesson workspaces and brings tests along | 19 packages for the first drive, 3 wheel and sensor controllers instead of all 28 | Tested with stand-in commands, not on a Pi |
| E6 no desktop | Desktop programs take memory and processor time | The robot has no screen | Size of the gain not measured |

**E0. Two launch files, on your PC.** They split the work between Pi and PC, so do both or none.

**E0a.** Replace all of `rmit_ros2_ws/src/rmitbot_bringup/launch/rpi.launch.py`
```python
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration

# On the Pi: ros2 launch rmitbot_bringup rpi.launch.py
# [NOTE] Only what the robot needs to work, RViz stays on the PC.
# Nav2 runs on the PC for the first tests. For the final run it must come here, else lost Wi-Fi stops the robot.


def include(package, file, arguments={}):
    path = os.path.join(get_package_share_directory(package), "launch", file)
    return IncludeLaunchDescription(path, launch_arguments=arguments.items())


def generate_launch_description():
    rsp =          include("rmitbot_description", "rsp.launch.py")              # robot model
    controller =   include("rmitbot_controller", "controller.launch.py")        # ESP32 link and wheel controller
    localization = include("rmitbot_localization", "localization.launch.py")    # EKF: wheels + IMU
    # [NOTE] The limiter runs here, not on the PC: if the Wi-Fi drops, the robot still brakes softly.
    twistmux = include("rmitbot_navigation", "twistmux.launch.py",
                       {"keyboard": "false", "joy": LaunchConfiguration("joy")})

    return LaunchDescription([
        DeclareLaunchArgument('joy', default_value='false'),    # true = Xbox controller, connected to the Pi
        rsp,
        controller,
        localization,
        twistmux,
        # [NOTE] Thursday (lesson 9): add rplidar and slamtoolbox here.
    ])
```

**E0b.** `rmit_ros2_ws/src/rmitbot_bringup/launch/pc.launch.py`
Find:
```python
        rviz, 
        twistmux, 
```
Replace with:
```python
        rviz, 
        # [BUG] twist_mux and accel_limit run on the Pi (rpi.launch.py). A second pair here would send its own speeds to the wheels.
```

Push (PowerShell). If D3 is done already: switch to `ros2-workspace`, then repeat D3 from `robocopy` on. The open pull request updates itself.
```powershell
git -C ROS2 commit -am "Pi and PC launch files: braking runs on the Pi"
```
```powershell
git -C ROS2 push
```
**Then check in the VM, before the Pi gets it.** The first must end without `Failed`. The second starts the launch file without a robot: it must name `accel_limit` and `twist_mux`, and complain that `/dev/esp32` is missing. `Ctrl+C`:
```bash
cd ~/Downloads/ROS2 && git pull && bash run_colcon.bash --lesson rmit
```
```bash
source ~/Downloads/ROS2/rmit_ros2_ws/install/setup.bash && ros2 launch rmitbot_bringup rpi.launch.py
```

**E0c. Reach the Pi over SSH.** The Pi has no screen: you type its commands from your laptop.
**From Harry, 28 Dec, evening:** Jazzy is installed, and the Pi connects to his phone. Put the laptop on the same phone. User name and address are in `ED3 2026C ROS2/CLAUDE.md`, not here, because this repository is public.

1. **Ask Harry** (he keeps the Pi): user name, password, address, and which Wi-Fi it knows. He planned Tailscale: then use its address, it works from any network. Never write the password or the Wi-Fi name into a file.
2. Without Tailscale, laptop and Pi must be on the **same Wi-Fi, not the university's** (Dr Vu, W6). Easiest: a phone hotspot with the same name and password as the Wi-Fi the Pi already knows. Then it connects by itself, and the phone lists its address.
3. In PowerShell. The first time answer `yes`. The password stays invisible while you type:
```powershell
ssh USER@ADDRESS
```
The address is a number such as `192.168.x.x`, or `NAME.local`.

| It says | Then |
|---|---|
| `Could not resolve hostname` | Use the number, not the name |
| `timed out` | Other network, or the Pi has no power. Wait 1 minute after switching on |
| `refused` | SSH is not switched on. Harry sets it up again with `rpi-imager` |
| `Permission denied` | Wrong user name or password |
| `HOST IDENTIFICATION HAS CHANGED` | Ask Harry if he set the Pi up again. Only then: `ssh-keygen -R ADDRESS` |

4. On the Pi. It must say `24.04` and `jazzy`, and `/` needs about 5 GB free:
```bash
grep VERSION_ID /etc/os-release; ls /opt/ros; df -h /; grep source ~/.bashrc
```
**If the last command shows another robot workspace** (Harry's copy), put a `#` before that line with `nano ~/.bashrc`: its packages have the same names as yours, and ROS would start the wrong ones. Then `exit` and log in again **before E1**, else the build still finds the old ones.
**If there is no `jazzy`**, install it once (official way, about 10 minutes):
```bash
sudo apt update && sudo apt install -y software-properties-common curl && sudo add-apt-repository -y universe
```
```bash
V=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F tag_name | awk -F'"' '{print $4}') && curl -L -o /tmp/ros2.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$V/ros2-apt-source_$V.noble_all.deb" && sudo dpkg -i /tmp/ros2.deb
```
```bash
sudo apt update && sudo apt upgrade -y && sudo apt install -y ros-jazzy-ros-base
```

**E1. Get the code.** ROS 2 Jazzy must be there already (`ls /opt/ros`). Only the robot workspace and the load meter come along:
```bash
sudo apt update && sudo apt install -y git
```
```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/huytrvan/ROS2.git ~/ROS2 && git -C ~/ROS2 sparse-checkout set rmit_ros2_ws/src claude_workspace/experiments/pi_budget claude_workspace/experiments/robot_tests
```

**E2. Install and build, one script for the Pi only.** It must end with `Ready`. Under "Left for you" it says what is still open.
```bash
bash ~/ROS2/setup_pi.sh
```
It installs what the first drive needs, allows the serial port, starts the clock service, makes the Release build and checks it. **Read it once, it is about 80 lines.** `setup_ros2_ubuntu.sh` is for the PC and the VM, never for the Pi.

**Then once:** keep ROS inside the Pi. Other teams use the same course code, so on a shared Wi-Fi their keyboard could drive your robot.
```bash
echo 'export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST' >> ~/.bashrc
```
Log out (`exit`) and in again, so the serial port and all settings count. When you need RViz on the PC later, take this line out and give Pi and PC the same `ROS_DOMAIN_ID`.

**E3. After every change you push:**
```bash
git -C ~/ROS2 pull && bash ~/ROS2/setup_pi.sh
```
If nothing is missing it installs and upgrades nothing, so a working Pi stays as it is before the demo.

**E4. Name for the ESP32, by USB socket.** Motor switch off, only the wheel ESP32 plugged in. Harry's rule already names one socket. Find it, this must show a line (else try the next socket):
```bash
ls -l /dev/esp_motors
```
Add our name for the same socket, load it and check. The last line must be `/dev/esp32 -> ttyUSB0` or similar:
```bash
echo 'SUBSYSTEM=="tty", KERNELS=="2-1", SYMLINK+="esp32"' | sudo tee /etc/udev/rules.d/99-serial-aliases.rules
```
```bash
sudo udevadm control --reload-rules && sudo udevadm trigger && sudo udevadm settle && ls -l /dev/esp32
```
Why the socket and not the chip numbers: Harry's board and the spare both have the serial number `0001`. So the wheel ESP32 **must always stay in this socket**, mark it with tape.

**E4b. The link must check itself (found on 29 Dec).** After plugging in, the Pi can get unreadable data from the ESP32, and ROS still said `Hardware started`. Evidence: `../results/pi_setup_2026-12-29/README.md`, section 11. In `rmit_ros2_ws/src/rmitbot_firmware/src/rmitbot_interface.cpp`, function `on_activate`.
Find:
```cpp
  try {
    arduino_.Open(port_);
    arduino_.SetBaudRate(LibSerial::BaudRate::BAUD_115200);
  } 
```
Replace with:
```cpp
  bool ready = false;
  try {
    for (int attempt = 1; attempt <= 5 && !ready; attempt++) {
      if (arduino_.IsOpen()) arduino_.Close();
      arduino_.Open(port_);
      arduino_.SetBaudRate(LibSerial::BaudRate::BAUD_115200);

      for (int i = 0; i < 10 && !ready; i++) {
        std::string line;
        try { arduino_.ReadLine(line, '\n', 200); } catch (...) {}
        ready = line.size() > 2 && line.front() == '<' && line.find('>') != std::string::npos;
      }
    }
  }
```
Then find:
```cpp
  RCLCPP_INFO(rclcpp::get_logger("RmitbotInterface"),"Hardware started, ready to take commands");
```
Put this **above** it:
```cpp
  if (!ready) {
    RCLCPP_FATAL_STREAM(rclcpp::get_logger("RmitbotInterface"), "No readable data from the ESP32 on " << port_);
    return CallbackReturn::FAILURE;
  }

```

Last, move the line `last_run_ = rclcpp::Clock().now();` from above `bool ready` to just above the `Hardware started` line. Otherwise the 7 s of opening count as driving time in the first step of `read()`.

**E5. Clock.** Must say `System clock synchronized: yes` before you start. A clock that jumps while driving makes the odometry jump. The alias `robot` waits for it by itself: `alias robot='chronyc waitsync 60 0.1 0 1 && ros2 launch rmitbot_bringup rpi.launch.py'` in `~/.bashrc`.
```bash
timedatectl
```

**E6. No desktop.** What does it say?
```bash
systemctl get-default
```
`multi-user.target`: nothing to do. `graphical.target`: first restart the Pi and log in over SSH **without** touching its screen, because on some set-ups the Wi-Fi starts only after the desktop login. If that works:
```bash
sudo systemctl set-default multi-user.target && sudo reboot
```
Back again: `sudo systemctl set-default graphical.target`.

**E7. Later settings, when lidar, camera and Nav2 are added (Tue to Thu).** Not needed for the first drive.

| File | Change | Why |
|---|---|---|
| `rmitbot_vision/config/apriltag_params.yaml` | `decimate: 1.0` to `2.0` | **The biggest saving:** 13.7 instead of 48.6 ms for each picture (school PC, 23 Dec). A clear tag must then be 24 instead of 16 pixels wide at 45 degrees, for a poor picture nothing changes |
| `rmitbot_vision/config/camera_param.yaml` | `framerate: 30.0` to `10.0` | A third of the pictures. Our webcam offers 10, and `../methods/pi_budget.md` assumes 10 |
| `rmitbot_mapping/config/slam.yaml` | `enable_interactive_mode: true` to `false` | For editing the map by hand in RViz. It keeps old scans in memory (slam_toolbox README) |
| Nav2, after G1 | On the Pi for the final run. `setup_pi.sh full` installs it | **Do not install `ros-jazzy-nav2-bringup` there:** it brings Gazebo parts. The past team's `nav.launch.py` needs it, yours from G1 does not |

`ros-jazzy-slam-toolbox` brings some RViz files along. That cannot be avoided, but nothing starts them.
**Do not tune further by guessing.** Measure with F6 first. Only above 80%: the list in `../methods/pi_budget.md`.

---

## F. On the robot, in this order. No step before the last one passes

One person keeps a hand on the main power switch whenever the motors have power. **Before the motor power goes on, every time:** nobody presses a key, and press `EN` (reset) on the ESP32. B9 should make this unnecessary, but it is not proven on the robot yet. Tray down, lift motor unplugged.
Battery: write the resting voltage at the start and the end. Charge at 12.8 V or below, and never drive while charging.
Open three SSH windows to the Pi. If one drops (Wi-Fi), the robot brakes, because the limiter runs on the Pi. Log in again and check that nothing old still runs, else two programs steer the wheels: `pgrep -af ros2` must show nothing before you start the launch file.
Write every result in `test log.md`: date, setup, result, commit.

**F1. Wheel order by hand. ROS off, motor power off.** Only after the front right pins are settled with Harry (end of part B).
```bash
python3 -m serial.tools.miniterm /dev/esp32 115200
```
**Only strange signs?** Known fault of the USB chip after plugging in. Leave with `Ctrl+]` and start the command again, up to 5 times.

Roll one wheel forward at a time. The first four numbers must be **front right, front left, rear right, rear left**, and positive. Leave with `Ctrl+]`.

| You see | Then |
|---|---|
| Right number, negative | Encoder wires A and B of that wheel swapped, Harry |
| Another number changes | The ESP32 runs other code or pins. **Stop**, fix it before any motor power |
| Nothing changes, front right | The pins again (end of part B). **Stop**, no motor power |
| Nothing changes, another wheel | A loose plug, or a missing pull-up resistor at a rear encoder (pins 34, 35, 36, 39 have none inside the ESP32), or the encoders have no power without the battery. Then take the motor wires off the four drivers first, switch on, and repeat. **Not** with the motors connected |

**F2. Wheels in the air, slow.** Terminal 1 on the Pi:
```bash
ros2 launch rmitbot_bringup rpi.launch.py
```
Terminal 2: three controllers must say `active`.
```bash
ros2 control list_controllers
```
**IMU, before the wheels turn.** Turn the robot by hand. `z` and `w` must change. If they stay at 0, 0, 0, 1 the IMU is dead: driving works, but `/odometry/filtered` is wrong.
```bash
ros2 topic echo /imu_sensor_broadcaster/imu --field orientation
```
Then drive, at 0.1 m/s. **Hand on the main switch, and tap `i` only once first.** If a motor turns the wrong way for its encoder, that wheel races to full speed and letting go of the key does **not** stop it. Main switch off. F1 showed that the encoder is right, so Harry swaps the two wires of that motor.
```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true -p frame_id:=base_footprint -p speed:=0.1 -p turn:=0.3 -r cmd_vel:=/cmd_vel_keyboard
```

| Key | Front left | Front right | Rear left | Rear right |
|---|---|---|---|---|
| `i` forward | forward | forward | forward | forward |
| `J` (shift) slide left | back | forward | forward | back |
| `j` turn left | back | forward | back | forward |

When the launch file starts, no wheel may twitch. **Tell Harry before you go on the floor if** a wheel pulses at steady speed, or kicks backwards when it stops: then his speed controller needs other numbers. Film it.

Letting go: the robot starts to brake 0.6 s later. `k`: it brakes at once. **Always press `k` and wait before `Ctrl+C` in terminal 1:** closing ROS while driving can stop the wheels hard.

**F3. U6, link lost. Wheels still in the air.** Two parts.

**1. The ESP32 alone, measured. ROS off** (`k`, wait, `Ctrl+C` in terminal 1). First slow, then three times at full speed:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/link_lost.py 0.1
```
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/link_lost.py 0.5
```
It speeds all four wheels up, goes silent, and only listens while the ESP32 brakes. If the ESP32 does not brake, the program does it after 1 s. It stops by itself after about 8 s: let it finish. `Ctrl+C` is safe, but then the run does not count. Read the result at once:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/read_results.py $(ls -t ~/results/*.csv | head -1)
```
**2. The whole robot, filmed, once.** Start the launch file and the keyboard with `speed:=0.5`. In a third window:
```bash
sleep 5; echo KILL; pkill -9 -f ros2_control_node
```
Click the keyboard window at once and hold `i` until well after `KILL`. Without the 5 s you would let go of `i` to type, and the limiter brakes before the link is dead. Film the screen and the wheels together in slow motion.
**Passes if** the wheels begin to slow down about 0.2 s after the kill, stop about 1.2 s after it, all four together, and stay still.
Afterwards: `Ctrl+C` in terminal 1, then start the launch file again. The other programs are still running, and two sets of them would fight.
Then once with the USB cable pulled. **This one counts only if the ESP32 stays on without the cable.** If it goes off with it, the wheels just roll out: write that down. Afterwards: `Ctrl+C` in terminal 1 **first**, then plug the cable in, check `ls -l /dev/esp32`, then start the launch file again. ROS does not reconnect by itself.
If they also roll out after the `pkill`, instead of braking for about 1 s, the ESP32 restarted when its port was closed. Then test with `pkill -STOP -f ros2_control_node`: it freezes ROS and the port stays open. Afterwards run the `pkill -9` line.
**Your table says "stop almost at once, 0.2 s". That cannot pass:** at 0.5 m/s$^2$ the stop from 0.5 m/s takes 1 s. You asked Harry on 27 Dec for braking that *starts* after 0.2 s (he has not confirmed it yet). Report it that way, with the reason. Calculated way on the floor from 0.5 m/s: 0.35 m straight, up to 0.46 m diagonally (0.2 s delay included).

**F4. U16, all motors together.** `throttled=0x0` before you start, else restart the Pi: it remembers every low voltage since its start.
```bash
sudo vcgencmd get_throttled
```
Multimeter on the 5 V of the Pi, **with clip leads fixed before anything moves**. A slipping probe can destroy the Pi. On the floor the multimeter rides on the robot, taped down, so the leads cannot pull tight. `speed:=0.5`, hold `i` for 1.5 s, `k`, wait, then `,` (backward) for 1.5 s, `k`. Five times each. In the air first, then on the floor after F5, with 2 m free in front and behind.
**Passes if** it stays between 4.75 and 5.25 V, the Pi never restarts, and the line above still says `0x0`.
**What this does not show:** a dip too short for the multimeter and above about 4.63 V, where the Pi's own warning starts (from memory, unverified). Write that in the log.

**F5. V1, on the floor with 1 kg.** 0.1 m/s first. Then `speed:=0.3`, tape on the floor at the front of the robot.
In the third window, a new name for each run:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/record.py v1_forward_1
```
1. Robot stands still on the start line. Start the recording. It must not say `NOTHING YET FROM`.
2. Drive about 1 m in one go, press `k`, wait 2 s, `Ctrl+C` in the recording. Measure with the tape in a **straight line from the start point to the end point**, and write it down next to the file name. Also write how far it drifted sideways: the script cannot see that.
3. Three times forward, three times sideways (`v1_side_1` ...): the speed comes only 10 times a second, and that alone can cost up to 2 cm in one run (calculated).

**Passes if** the way from the wheels differs from the tape by 5 cm at most, and every wheel is within 5% at steady speed ($0.3 / 0.0485 = 6.19$ rad/s). The script in F8 says both.
This is the wheels only, on purpose. `/odometry/filtered` mixes in the IMU, and its settings are not finished (part G, L8-4).

**F6. Load of the Pi, while someone drives.** This is only the start value. U24 (below 80%) counts when lidar, SLAM, camera and Nav2 run too, so repeat it then:
```bash
python3 ~/ROS2/claude_workspace/experiments/pi_budget/pi_load.py 60
```

**F7. Turn test, lesson 8, if there is time.** The IMU must have passed in F2.
The turn test is in `lessons_2-11_checklist.md`, L8-6, steps 1 and 2. Record it with `record.py turn_left_1`, one turn first, with `turn:=0.5` and `j`. The script adds the angle up, so you need no calculation.

**F8. Results to the laptop, and what they mean.** In PowerShell, from the folder `ED3 2026C ROS2`. The folder is outside the repo on purpose, because your repo is public:
```powershell
New-Item -ItemType Directory -Force "robot results"
```
```powershell
scp "USER@ADDRESS:results/*" "robot results/"
```
All tests at once:
```powershell
python "ROS2\claude_workspace\experiments\robot_tests\read_results.py" (Get-ChildItem "robot results\*.csv").FullName
```
One V1 run with your tape value in metres:
```powershell
python "ROS2\claude_workspace\experiments\robot_tests\read_results.py" "robot results\FILE.csv" --tape 1.02
```
It needs only Python. A teammate without it runs the same script on the Pi. Excel opens the files too.

`PASS` / `FAIL`: a limit of the project. `LOOK`: no limit, but look at it. `info`: a number only.

| It says | It means | Then |
|---|---|---|
| U6: every line PASS, in all three runs at 0.5 | The ESP32 protects the robot when the Pi dies | Floor allowed. Mark Harry's pull request ready |
| U6: `did not notice that the commands stopped` | The old firmware is on the ESP32 | Flash Harry's `main`, repeat. **Not on the floor** |
| U6: `a hard stop` or `too weak` | That wheel does not brake softly, or hardly brakes | One wheel: driver, motor, Harry. All four: B3 is wrong. Not on the floor |
| `a wheel raced away` | Motor and encoder disagree | Harry swaps the two motor wires, start again at F2 |
| `reported no speed`, `did not reach the speed` | Motor power off, plug, driver or encoder | Repair, repeat. The other lines of that file mean nothing |
| `100 commands a second` | Two launch files run at once | Stop both, `pgrep -af ros2` must show nothing, start one |
| `freeze` | ROS lost the ESP32 or the controller stopped | Look at terminal 1, cable, restart the launch file. The run does not count |
| `jumps` or `hardest push` FAIL | Something drives past the limiter | Check A3, and `ros2 topic info /rmitbot_controller/cmd_vel`: exactly 1 publisher |
| One wheel off by more than 5% | That wheel: friction, driver, encoder | Harry |
| All four wheels off by more than 5% | The speed controller is too weak or too slow | Harry |
| `pulses` | The speed controller is too nervous | Harry, before more speed |
| Wheels PASS, tape FAIL, always the same share, forward | The wheel radius is not exact | Use the new radius, repeat |
| Wheels PASS, tape FAIL, different every time | Slip, uneven load, or measuring | Same start line, repeat |
| `IMU turns the other way`, `dead` | Direction or wiring of the IMU | Before SLAM. Driving is not affected |

**What these files cannot show:**
- The direction a wheel really turns, and which wheel is which. Only your eyes see that (F1, table in F2).
- What the robot itself does: top speed and push are the **commands**, the wheel speeds come from the encoders.
- Slip: the encoder counts a wheel that spins on the spot as driving. Only the tape sees it.
- Short voltage dips (F4). And a test in the air says nothing about braking with 10 kg on the floor.

One good run is not a result yet: write all runs into `test log.md`, also the failed ones, with date, setup, load, battery voltage and commit (`git -C ~/ROS2 log -1 --oneline`).

**Switching off:** `k`, wait, `Ctrl+C`, motor power off, then `sudo poweroff`. Wait until the green light stops before you take the power away, else the SD card can be damaged.

---

## G. The older lesson instructions: what is left (checked against the code, 28 Dec)

**Nothing in them is needed today beyond parts A and B.** But most of your lesson 5 and 6 tuning never reached `rmit_ros2_ws`, and that matters on Thursday.

| Instruction file | In the lessons | For the robot (`rmit_ros2_ws`) |
|---|---|---|
| `lesson2_steps` | Done. Open: D, measure `payload_z` | Nothing. The pad lift is for the simulation, Harry's ESP32 drives the real lift |
| `lesson3_steps` | Done. Open: E1, real gyro numbers | Keyboard: A2. IMU numbers: after F7 |
| `lesson5_steps`, `lesson5_mppi_steps` | Done in 5, 6 and 10 | **Missing: before Nav2, G1** |
| `accel_limit_steps` | Not done in 5, 6, 10 | Parts A2 and A3 today. The lessons can stay as they are |
| `slam_more_often_steps` | Not done in 5 and 6 | Not needed, 0.05 m is already set |
| `lesson6_steps` | Done | **Missing: tag size, G3.** The camera servo needs Harry |
| `lesson7_steps` | Not done | Replaced by parts A, B and F |
| Lesson 8 (checklist L8-1, L8-4, L8-6) | L8-1 not done in `lesson8_ws` | L8-1 is right here already. L8-4 and L8-6 after F7. Together with L8-4: `ekf.yaml` counts the wheels twice. `odom0_config` takes position **and** speed while `odom0_differential` is true. Set x, y, yaw to `false` and `odom0_differential: false`, before SLAM is used |
| Lesson 9, 10 (checklist L9-1, L9-2, L10-1) | Partly | L9-1 is E4. The rest is G2, its Pi settings E7 |
| `lift_measured_steps` | Not done | Simulation only. Skip it, unless the report needs that simulation |
| `lesson5_return_to_dock`, `delivery_and_health_steps` | Not done | For the full run on 4 Jan. `deliver.py` waits for the lift, lid and badge messages from Harry's second ESP32 |

**Not written out in this file, because the drive does not need it.** Do these from their own files:
- Measured on the robot first: `payload_z` (lesson 2, D), gyro numbers (lesson 3, E1), IMU noise and turn test (checklist L8-4, L8-6).
- For the full run on 4 Jan: `delivery_and_health_steps_for_huy.md`, and its part C with the newest Nav2 numbers. Saved map, lift from ROS and battery limit: `final_project_rmit_ros2_ws.md`.
- Only in the lesson folders, the robot never runs them: limiter in 5, 6 and 10, L8-1 in `lesson8_ws`, lesson 7, lift measurements.

### G1. Before Nav2: your lesson 10 settings into the robot workspace (Tue or Wed)
**Why:** `rmit_ros2_ws` still has the past team's file. It treats the robot as a circle of 0.18 m radius. The corner of ours is 0.27 m from the middle, so it would plan too close to walls. Your tested file uses 0.3 m and MPPI.
```powershell
Copy-Item ROS2\lesson10_ws\src\rmitbot_navigation\config\nav2_params.yaml ROS2\rmit_ros2_ws\src\rmitbot_navigation\config\nav2_params.yaml
```
```powershell
Copy-Item ROS2\lesson10_ws\src\rmitbot_navigation\launch\nav.launch.py ROS2\rmit_ros2_ws\src\rmitbot_navigation\launch\nav.launch.py
```
Git keeps the old versions. Both files go together. Then, because the topic names differ here:
1. `nav2_params.yaml`, two places: `odom_topic: "odom_ekf"` and `odom_topic: odom_ekf` both become `odom_topic: /odometry/filtered`.
2. `nav.launch.py`, two places (`nav2_controller` and `nav2_behavior_server`): delete the line that starts with `remappings=[('/cmd_vel', '/cmd_vel_navigation_unstamped')]`. Here the `twist_stamper` listens to `/cmd_vel`.

### G2. Lidar and SLAM on the Pi (Tue or Wed, tested Thursday)
```bash
bash ~/ROS2/setup_pi.sh full
```
In `rpi.launch.py` (from E0a), above `return LaunchDescription([`, then add `rplidar,` and `slamtoolbox,` to the list:
```python
    rplidar =     include("rmitbot_mapping", "rplidar.launch.py")
    slamtoolbox = include("rmitbot_mapping", "slam.launch.py")
```
**Check the direction first.** This workspace says the lidar's 0 degrees points forward (`laser_joint`, yaw 0). Lesson 6 has it turned by 180 degrees, and our bug note F57 says the real one is turned too. Put a box in front of the robot: if RViz shows it behind, change the third `rpy` number in `rmitbot_laser.xacro` to 3.14.

### G3. Before the door tag test (Thursday, U9)
- `rmitbot_vision/config/apriltag_params.yaml`: `size: 0.117` becomes the black square you measure with a ruler, in metres. Printed at 100% it is 0.1296.
- `config/camera_param.yaml`: `video_device` is `/dev/video2`. Find the right one on the Pi with `v4l2-ctl --list-devices`.
- `config/ostwebcam.yaml` is the past team's lens (focal length 722). You measured 464 on 24 Dec, but that file is not in the repo. Copy it over, else distances are about 1.5 times too long.

---

## What was checked, and what was not (Claude, 28 Dec)
- **So will it work?** A and B should drive, but that is a prediction. It counts as working after C2 and C3 (builds, link), C4 (limiter) and F1 to F3 (real wheels). F1 is the biggest unknown: wheel order and pins.
- Every find text was applied to a copy of both repos: each fits exactly once. The changed Python files have correct syntax.
- The braking rule of B3 was calculated in Python, not run on an ESP32: starts after 0.20 to 0.21 s, at most 0.49 m/s$^2$, stopped after 1.23 s going straight, direction kept.
- **Not compiled:** no C++ compiler or ROS on the Windows PC. C2 and C3 are the real check, then Harry's build.
- Test scripts (`robot_tests/`): run on this PC with a pretend ESP32 (20 cases, most of them faulty) and a pretend robot (16 cases). Every fault was found, and 20 good runs with clock errors gave no false `FAIL`. Gemini found an unsafe `Ctrl+C` and several false `PASS` in the first version, all corrected. Not run on a Pi, not with the real cable.
- `setup_pi.sh`: run on this PC with stand-ins for `apt`, `colcon` and `ros2`: fresh Pi, second run, `full`, and five mistakes, all as intended. All package names exist for the Pi's processor. Not run on a Pi. Not tested: clearing an old `--symlink-install` build.
- B9: the PID library's calculation was copied into Python with an assumed motor. Without B9 a command given with the power off made the wheel race to 1.26 m/s at switch-on, with B9 it stood still. Normal driving was the same in 9 cases. Not run on an ESP32.
- `accel_limit.py`: its own calculation was run in Python: at most 0.50 m/s$^2$, also from turning into driving, and at most 1.5 rad/s.
- Gemini reviewed the code and the steps without seeing Claude's notes. B9, B10, the turn limit and the corrections in F1 and F3 to F6 come from it. Its prompts and answers are in `gemini review/`, beside the two repos.
- Known and left as it is: if `accel_limit.py` alone crashes, the wheels stop hard after 1 s. Main switch.
- `link_check.py` now also knows the topic names of `rmit_ros2_ws`. That change has not run yet.
