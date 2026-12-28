# Does step G1 work? Nav2 in `rmit_ros2_ws` with a pretend robot (29 Dec 2026)
VM, no Gazebo. `fake_robot.py` follows `/rmitbot_controller/cmd_vel` exactly and gives map, lidar, TF and odometry of an empty 10 x 10 m room with one box. `g1.sh` starts `twistmux.launch.py`, `nav.launch.py` and one goal.

| Checked, one run | Result |
|---|---|
| Goal 3 m ahead, box in the way | Reached after 10.4 s, 0.10 m beside the goal (tolerance 0.1 m) |
| Chain Nav2 -> stamper -> twist_mux -> limiter -> wheels | 208, 208 and 699 messages |
| Closest to the box | 0.67 m from the middle of the robot |
| Top speed, hardest push | 0.47 m/s, 0.51 m/s2 (0.5 wanted, measured over 0.1 s) |
| Backwards | Never |

**It proves** that the files load, the topic names fit and MPPI drives here. **It does not prove** anything about wheels, slip, the real lidar, SLAM or the load of the Pi.
