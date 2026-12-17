# ed3_lab_ws: ROS 2 workspace for the ED3 robot

ROS 2 Jazzy + Gazebo Harmonic. Based on the lab code (lesson10_ws, lesson 6 for
the simulation), with the ED3 robot ported in. Every change from the lab code,
and why, is in [src/ED3_CHANGES.md](src/ED3_CHANGES.md).

## Laptop (simulation)
    cd ed3_lab_ws
    rm -rf build install log && colcon build && source install/setup.bash
    ros2 launch rmitbot_bringup rmitbot_sim.launch.py          # add joy:=true for the Xbox controller

## Raspberry Pi (real robot)
First time:

    git clone https://github.com/hazzgo/Team-KISS-ED3.git ~/Team-KISS-ED3
    cd ~/Team-KISS-ED3/ed3_lab_ws
    bash pi_setup.sh                                           # installs the Pi-side packages (once)
    source /opt/ros/jazzy/setup.bash && colcon build

After changes are pushed:

    cd ~/Team-KISS-ED3 && git pull
    cd ed3_lab_ws && rm -rf build install log && colcon build

Then in each new terminal: `source ~/Team-KISS-ED3/ed3_lab_ws/install/setup.bash`.
What to run on the Pi and on the laptop: see "Run" in src/ED3_CHANGES.md.

## Scripts
- `pi_setup.sh`: one-time package setup on the Pi (no Gazebo, RViz or Nav2).
- `deploy_to_pi.sh user@host [--setup]`: alternative to git: copies src from the
  laptop to the Pi over SSH and builds it there.

## ESP32 firmware
The firmware is in this repo's `DC Motor Control` folder.
<!-- Duy: The real-robot ros2_control joints are listed FR, FL, RR, RL to match its serial packet order. -->
Merge 17 Dec: the real-robot joints are listed FL, FR, RL, RR, and the firmware packet order must be FL, FR, RL, RR too (the changed `MySerial.cpp`).
