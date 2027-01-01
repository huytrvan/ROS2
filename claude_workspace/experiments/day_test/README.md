# The robot tests (`~/t`) without the robot
Checks `robot_tests/day.py` before it meets the robot. Real: `rpi.launch.py`, the ESP32 link, Harry's wheel firmware (as a PC program, `virtual_esp32`), SLAM, Nav2, `decide.py`, `deliver.py`, `panel.py`. Pretend: motors, gyro, lidar in the test room, lift, camera, and an operator who reads the questions and types.
```bash
WS=/built/copy ESP32_BIN=/built/esp32 EXTRA=/unpacked/laser_filters bash par.sh OUT "air 61 0 air" "floor 62 1 floor" "room 63 2 room"
```
Each entry: name, ROS domain, 1 = pretend that the tests in the air have passed, then the words for `~/t`. In the copy the port must be `$(optenv ESP32_PORT /dev/esp32)`. `FAULT=wrong_wheel | lidar_back | lift_switch | stop_link` (Ctrl+C in the link test) builds in a fault, `CTRL_C="Drive to ward"` calls off a delivery at that step. `ESTOP="8 20"`: emergency stop 8 s after "Drive to ward" for 20 s, only the motors lose power (`"8 20 stop"`: Ctrl+C in between).
`FAULT=no_button`: the red button does nothing. `ESTOP="8 20 quick"`: two `Ctrl+C` at once. `ESTOP="8 0 dead"`: `deliver.py` is killed while the robot drives. Third number of an entry: 2 = `lift` has passed too. `FAULT=dock_taken`: in `people` and `box` somebody steps into the dock when the robot is 1.6 m away and stays 40 s. `FAULT=walks_behind`: in `people` and `box` somebody walks behind it while it backs into the dock, stands there 15 s. `FAULT=follows`: the person with the red button walks 0.9 m behind it all the time, and stays where they are when it turns into the dock. Both: `FAULT=follows,walks_behind`. `FAULT=at_door`: in `early` somebody steps in front of it while the tray rises.
In `people` a pretend person walks across the way at 0.8 m/s and stops when the robot is near. "Did it touch anything" is answered from the true distance to walls, boxes and the person.
**What it cannot show:** the Pi itself (speed, 5 V: `vcgencmd` is pretended), real wiring, slip, people.

## Since 1 Jan 2027: the pretend person reads the cards of the test screen

`try_day.py` starts `day.py` with `SCREEN=1`, as `screen.py` does, and answers the cards by their name in `words.py`. So every run also tests the path of the page. New: `HAS='{"mast":false,"lift":false}'` = what is on the robot, `FAULT=diamond` = the person sees a wrong slide.

`bash page.sh OUT_DIR` opens the page itself with a pretend robot, for changing words or pictures without the robot.

## Loading a saved map: how sure is the page that the robot is at its start? (`FIT` in `day.py`)

Share of lidar points on a wall of the map, pretend robot, 1 Jan 2027: at the start 100 %, 10 cm and 5 deg off 100 %, 1 m and 30 deg off 42 %. Limit 70 %. Rests on one assumption: the real room looks like its map, no moved furniture. `echo "place X Y DEG" > OUT_DIR/do` puts the pretend robot anywhere.
