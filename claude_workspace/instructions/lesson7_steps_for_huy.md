# Lesson 7: steps for Huy (23 Dec 2026)

> For the robot (`rmit_ros2_ws`) use `today_28dec_robot_code_for_huy.md`. This file is for `lesson7_ws` only, and its 0.5 s stop is now 0.2 s.

Tested without the robot: your launch file against a pretend ESP32 that runs Harry's real firmware code with simulated motors
(`bash test_ros2_packages.sh --sim 7`, 1 minute). Driving, wheel order and `/odom` are right today. These faults are not:

| What happens while driving | Today | After the steps |
|---|---|---|
| ROS crashes | wheels keep turning | stop after 0.5 s (step C) |
| One damaged line on the cable | ROS drops the link, wheels keep turning | line skipped, drives on (step A) |
| ESP32 stops in the middle of a line | ROS freezes, wheels keep turning | ROS stays alive, robot stops when told (step A) |
| ESP32 sends nothing | `/odom` drives on at 0.3 m/s for ever | `/odom` says 0 (step A) |
| You let go of a key | brakes at 3.5 m/s² | brakes at 0.5 m/s² (step B) |

## A. `lesson7_ws/src/rmitbot_firmware/src/rmitbot_interface.cpp`, function `read()`
**A1.** Find:
```cpp
    arduino_.ReadLine(message);
```
Replace with:
```cpp
    // [NOTE] Wait 0.1 s at most for the end of the line (it takes 0.01 s), else a hanging ESP32 freezes ROS as well.
    try {arduino_.ReadLine(message, '\n', 100);} catch (...) {}
```
**A2.** Find:
```cpp
      while (std::getline(ss, token, '\t')) {
        states_data.push_back(std::stof(token)); // Store the right_vel and left_vel in the vector
      }
```
Replace with:
```cpp
      // [BUG] A damaged line must be skipped. Without this check, one bad line stopped the whole link while the wheels kept turning.
      try {
        while (std::getline(ss, token, '\t')) states_data.push_back(std::stof(token));
      } catch (...) { return hardware_interface::return_type::OK; }   // a letter where a number should be
      if (states_data.size() != 14) return hardware_interface::return_type::OK;   // 4 wheels + 10 IMU values
```
Why: `stof` and `.at(13)` throw an error on a bad line, and ros2_control then switches the hardware off.

**A3.** Find (end of `read()`):
```cpp
    }
    last_run_ = rclcpp::Clock().now();
  }
  return hardware_interface::return_type::OK;
```
Replace with:
```cpp
      last_run_ = rclcpp::Clock().now();
    }
  }

  // [NOTE] No good line for 0.5 s: the ESP32 is off or hangs. Report speed 0, else '/odom' drives on with the last speed for ever.
  if ((rclcpp::Clock().now() - last_run_).seconds() > 0.5) velocity_states_ = {0.0, 0.0, 0.0, 0.0};
  return hardware_interface::return_type::OK;
```
**A4.** Wrong comments only (the order in the code is right). In `read()` and `write()`, `.at(0)` to `.at(3)` are
**front left, front right, rear left, rear right**.

## B. Our keyboard program instead of the standard one
The standard one sends nothing when you let go, so the controller stops the wheels dead after 1 s (F22, as in lesson 3).
**B1.** Copy the program from lesson 6:
```bash
mkdir -p lesson7_ws/src/rmitbot_controller/scripts && cp lesson6_ws/src/rmitbot_controller/scripts/rmitbot_teleop_keyboard.py lesson7_ws/src/rmitbot_controller/scripts/
```
**B2.** `rmitbot_controller/CMakeLists.txt`, above `ament_package()`:
```cmake
# [NOTE] Python scripts need install(PROGRAMS), else ros2 launch can't find them.
install(
  PROGRAMS scripts/rmitbot_teleop_keyboard.py
  DESTINATION lib/${PROJECT_NAME}
)
```
**B3.** `rmitbot_controller/launch/teleopkeyboard.launch.py`, the four values in the node:
```python
        package=    'rmitbot_controller',
        executable= 'rmitbot_teleop_keyboard.py',
        name=       'rmitbot_teleop_keyboard',
        ...
            {"use_sim_time": False},
```
`r` / `f` do nothing here: the second ESP32 drives the real lift.

## C. Harry's firmware (`Team-KISS-ED3/DC Motor Control`, his repo: agree it with Harry)
1. **L7-2 watchdog, must be in before the first drive on the floor.** Code: `lessons_2-11_checklist.md`, L7-2.
2. **L7-1:** `src/MyEncoder.cpp` line 25, `/ 4` becomes `/ 4.0`. Speed is then read in steps of 0.05 rad/s instead of 0.19.
3. **`platformio.ini`:** `platform = espressif32` becomes `platform = espressif32@8.0.0`. Without the number PlatformIO now installs 9.0.0 (Arduino 4.0.0), and the
   encoder library does not compile with it (`driver/pcnt.h: No such file`). 8.0.0 is Arduino 3.3, the same as Harry's own build.
   Compiled here on 23 Dec: Harry's original and the version with 1 and 2 both work (26% of the flash). Not flashed yet.

## D. Check
```bash
bash run_colcon.bash --lesson 7
```
```bash
bash test_ros2_packages.sh --lesson 7
```
The second one builds the firmware as well, from the `Team-KISS-ED3` folder it finds (or `FIRMWARE_DIR=...`).

## E. On the real robot (in this order)
Use the VM or the Pi: on the school PC your account may not open serial ports (not in the group `dialout`, no sudo).
1. **Wheels in the air, motor power off.** Plug in the ESP32, `ls /dev/ttyUSB*`, then `ros2 launch rmitbot_controller controller.launch.py`.
   In a second terminal: `ros2 topic echo /joint_states`. Roll each wheel forward by hand: its own name must show a **positive** speed.
   Negative = that encoder's A and B pins are swapped (Harry).
2. **Wheels in the air, motor power on, hand on the emergency stop.** Press `z` until the speed is 0.1 m/s, then `i`. All four must turn forward.
   One wheel racing to full speed = its motor and encoder disagree in sign: stop.
3. **Still in the air:** drive and pull the USB cable. The wheels must slow down and stop within about 2 s.
4. **On the floor, lift down,** 0.1 m/s first, then 0.5 m/s. RViz (`ros2 launch rmitbot_bringup rmitbot.launch.py`) moves the same way.
5. **Measure robot against RViz** (the PDF's future work). Tape measure, three runs each, use the average:
   - 2 m forward: new `wheels_radius` = 0.0485 x real distance / `/odom` distance
   - 5 turns on the spot: new `sum_of_robot_center_projection_on_X_Y_axis` = 0.2805 x `/odom` angle / real angle
     (this also settles the open question 0.2805 or 0.30)
6. **ESP32 on the Pi:** `controller.launch.py` on the Pi; `display.launch.py` and `teleopkeyboard.launch.py` on the PC. Same `ROS_DOMAIN_ID`,
   `ping` about 10 ms, `chrony` on both, `timedatectl` says synchronized.

## What you need to understand (the lecturer may ask)
- **What the plugin does:** the controller manager calls `read()`, then the controllers, then `write()`, 100 times a second. `read()` fills the
  speeds and IMU values, `write()` sends four wheel speeds. Same controllers as in Gazebo; only the `<plugin>` line in the xacro changed.
- **Position is calculated here:** the ESP32 sends only speed; `read()` adds speed x time.
- **Who stops the robot:** no `/cmd_vel` for 1 s: the controller. ROS or the cable dead: the watchdog in the ESP32. ESP32 itself hangs: **only the
  emergency stop**, the motor drivers keep the last power.
- **After a pulled cable** ROS switches the hardware off and says so in red. Plug in and launch again; it does not reconnect by itself.
- The watchdog brakes at 0.5 m/s², starting 0.5 s after the last packet, so from 0.5 m/s the robot still rolls about 0.5 m. First test with the lift down.

## Limits of the test
The motors, wheels and IMU are simulated (34 rad/s at full power, 0.1 s reaction, my assumption), so braking values are not the real robot's.
It cannot see wiring, wheel signs, motor tuning, slipping or radio delay: that is what E is for.
