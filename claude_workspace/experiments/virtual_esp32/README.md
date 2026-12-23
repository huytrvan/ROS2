# Pretend ESP32 (lesson 7 without the robot)
Compiles **Harry's firmware** (`main`, `MySerial`, `MyEncoder`, `MyController`, `MyMotor`) for the PC with stand-in Arduino, encoder and PID files (`mock/`),
adds simulated motors and wheels (`esp32.cpp`), and opens a virtual serial port. The lesson's own launch file then talks to it.
- `bash run.sh [FIRMWARE_DIR] [OUT]`: all 8 cases at once, about 1 minute. `CASES="crash key"` for some, `WS=...` for another workspace. Same as `test_ros2_packages.sh --sim 7`.
- `link_check.py`: one case: drive (wheel order, `/odom` against the true path), letters / short (damaged lines), half, silent, unplug, crash, key (key let go).
- Works on a copy in `OUT/ws`; only the port in the xacro differs. Harry's code is private: nothing of it is stored here.
- Assumptions: motor 34 rad/s at full power, 0.1 s reaction, no slip, perfect IMU. Not covered: wiring, signs, real motor tuning, Arduino library differences.
