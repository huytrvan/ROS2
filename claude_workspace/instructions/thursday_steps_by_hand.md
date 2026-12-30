# Thursday, all steps by hand
Only if the program `~/t` does not work. Moved here from `thursday_31dec_full_run_for_huy.md` on 29 Dec, unchanged.

# C. Thursday, in this order. No step before the last one passes
**On the Pi, start every terminal with `tmux`.** Without it a Wi-Fi dropout ends the launch file and the delivery. Wi-Fi back: log in and type `tmux attach`.
One person keeps a hand on the main power switch. Write every result into `test log.md`: date, setup, result, commit.

**Motor power on only after the launch file says `Hardware started`.** Front left hangs on pin 5, which can pulse when the ESP32 starts, so that wheel could twitch.

| # | What | Lesson | Passes if | How |
|---|---|---|---|---|
| 0 | Start with the real gyro, motor power off: start and end `rpi.launch.py` 3 times | 7 | 3 times `Hardware started`. `No readable data from the ESP32`: stop, tell Claude (F70). It is a small change in `on_activate()` | F2, first command |
| 1 | Wheel order by hand, motor power off | 7 | Right number, positive | F1 |
| 2 | Wheels in the air, all directions | 7 | As in the table of F2 | F2 |
| 3 | Link lost (U6) | 7 | Brakes by itself, 200 ms | F3 |
| 4 | On the floor, 1 m with tape (V1) | 7 | 5 cm at most. Film robot and RViz side by side | F5 |
| 5 | Carry and turn by hand, then 1 turn on the floor | 8 | `/odometry/filtered` turns the right way, about 360 deg | F7 |
| 6 | Stands still for 2 minutes | 8 | Turns less than 2 deg. More: tell Claude, there is a program for it (`gyro_zero.py`) | `here.py` |
| 7 | **Which way does the lidar look?** | 9 | Box in front says `FRONT`, box on the left says `LEFT` | below |
| 8 | Map the room with the keyboard | 9 | Walls straight and single | below |
| 9 | Drive to a goal without people, then with a box in the way | 10 | Arrives, touches nothing | below |
| 10 | Delivery with nobody walking, then with people | 10 | `Delivered` | below |
| 11 | Webcam picture, door tag | 11 | Picture arrives, tag distance within 5 cm at 1 m | below |

**All five lessons are done with `rmit_ros2_ws`,** it holds the code of lessons 7 to 10 and the camera. `lesson7_ws` to `lesson10_ws` need no separate run. What Dr Vu's guides ask for in every lesson: the robot and RViz do the same. Film both together once in 4, 5, 8 and 9.
F1 to F7 are in `today_28dec_robot_code_for_huy.md`. **If 1 to 3 are not done by noon, leave out 11 first, then the people.**

## Step 7. Lidar direction. Never skip it
Wheels in the air or motor power off. Terminal 1:
```bash
ros2 launch rmitbot_bringup rpi.launch.py full:=true
```
Terminal 2:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/here.py
```
Nothing else within 1 m, then hold a box 0.5 m in front. **`BEHIND`?** Then the lidar is mounted turned: in `rmitbot_laser.xacro`, `laser_joint`, change `rpy="0 0 0"` to `rpy="0 0 3.14"`, build, look again. With the wrong direction the robot drives **into** people, because it looks for them on the other side.
Nothing near, but it always says a distance under 0.3 m? Then the lidar sees a part of the robot outside the box of A9.

**Then, everything running, is the Pi fast enough?** Lidar about 7, commands about 50 while a key is held (wheels in the air). Below 6 or 40: stop and tell Claude, it would brake later than calculated.
```bash
ros2 topic hz /scan
```
```bash
ros2 topic hz /rmitbot_controller/cmd_vel
```

## Step 8. Map
1. Put the robot on its dock, parallel to a wall, and tape the outline on the floor. **Start the launch file there:** that place becomes 0, 0, 0.
2. Terminal 3, 0.2 m/s: the keyboard line of F2, with `speed:=0.2`. `decide.py` watches here too: it slows down near things, and backwards it allows only 40 cm at a time, because the lidar cannot see behind the mast.
3. Drive once round the room and back, slowly, few turns on the spot. **Nobody stands in the room, in a door, at the dock or at the goal while you map,** not even still: whoever stands where the robot never saw the floor empty stays in the map as a wall, and Nav2 finds no way there even after they left (F69). Whoever holds the switch walks behind the robot. Drive through every door once while it is empty. Stop with `k`, do not only let the key go.
4. Park where the delivery should end, facing the "door". Write down the three numbers of `here.py`.
5. Back to the dock. `here.py` must say about `0 0 0`. More than 0.10 m or 5 deg off: map again.
6. Save it, for the report:
```bash
mkdir -p ~/results && ros2 run nav2_map_server map_saver_cli -f ~/results/room_$(date +%H%M)
```
**Leave the launch file running.** Close the keyboard: it is stronger than Nav2.

## Steps 9 and 10. Drive and deliver
Terminal 3, the hand-over. With Harry's second ESP32:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/panel.py /dev/esp_lift
```
Without it, no port, and the person types `u` or `d` **only when the tray really is there**:
```bash
python3 ~/ROS2/claude_workspace/experiments/robot_tests/panel.py
```
Terminal 4, with your three numbers instead of `X Y YAW`:
```bash
ros2 run rmitbot_navigation deliver.py X Y YAW --ros-args -r cmd_vel_navigation_unstamped:=/cmd_vel
```

| It says | You type into the panel |
|---|---|
| `Load`, tray is up | put the item in: `o`, then `c` |
| `Badge` | the nurse shows the card: `b` |
| `Pick up` | item out: `o`, then `c` |

`Ctrl+C` in terminal 4 = go home. `x` in the panel = lift stops and stays stopped, `r` = lift is fine again. **Emergency: red button.** Then the steps in part C, Rules, of `thursday_31dec_full_run_for_huy.md`
**The way:** doors and passages at least 1.5 m wide where people walk. Without people at least 0.9 m: the robot can stand 33 deg turned in a doorway, then it is 56 cm wide (measured in the test room, F67). Tables, open chairs and trolleys away: the lidar sees only their legs, the mast hits the top. Drive over a door strip once at 0.2 m/s before the delivery, the wheels can slip there.
For step 9 use the same command, once with nobody near and once with a box on the way.
**People:** first one person, walking slowly, then more. Walk normally, never run at it, no children. It stops 0.35 m before somebody who walks. It sees only what is at the height of the lidar (15 cm): legs yes, a hand or a table top no.
**Nobody stands right in front of it:** nearer than about 8 cm to its front the lidar is blind and it would start driving. Look before every start, 30 cm free.
**Lid open and `Ctrl+C`:** it waits for `c` before the tray goes down.

## Step 11. Camera
Lesson 11 uses the Pi camera, we have a USB webcam, so `usb_cam` replaces `camera_ros`. First G3 of `today_28dec_robot_code_for_huy.md` (camera number, lens, tag size). The rest of the robot can be off.
```bash
ros2 launch rmitbot_vision vision.launch.py
```
```bash
ros2 topic hz /image_raw
```
```bash
ros2 launch rmitbot_vision apriltag.launch.py
```
Tag 1.00 m in front of the lens, by tape. The third number of `Translation` must say 0.95 to 1.05:
```bash
ros2 run tf2_ros tf2_echo camera tag36h11:16
```

