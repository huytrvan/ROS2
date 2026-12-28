# Thursday 31 Dec: map, SLAM and one delivery with people. Steps for Huy

**You type the code, part A. Part B is the day itself.** Everything runs on the Pi, from one launch file: map the room with the keyboard, then deliver **in the same session**. No saved map to load, no Nav2 on the laptop, so a Wi-Fi dropout cannot stop the robot half way.
This rests on one assumption: ROS is not restarted between mapping and delivery. If it is, put the robot back on the dock and map again.

G1 and G3 (tag size) are done already (Claude copied them on 29 Dec, because you asked for the cascade). This file replaces G2.

## How the parts talk to each other
```
lidar -> /scan_raw -> filter (cuts out the robot itself) -> /scan -> SLAM, Nav2, decide.py
deliver.py -> goal -> Nav2 -> /cmd_vel -> twist_stamper -> twist_mux -> /cmd_vel_unguarded -> decide.py -> /cmd_vel_mux -> accel_limit.py -> wheels
```

| New program | Job |
|---|---|
| `decide.py` | Keeps the distance to people and things. Goes round somebody or waits. **If the lidar or this program stops, the robot stops.** |
| `deliver.py` | The delivery step by step: load, tray down, drive, tray up, badge, pick up, tray down, back to the dock |

---

# A. Code (on the laptop, about 45 minutes)

## A1. Copy four files
PowerShell, from the folder `ED3 2026C ROS2`:
```powershell
New-Item -ItemType Directory -Force ROS2\rmit_ros2_ws\src\rmitbot_navigation\scripts
```
```powershell
Copy-Item ROS2\claude_workspace\experiments\delivery\deliver.py, ROS2\claude_workspace\experiments\delivery\decide.py ROS2\rmit_ros2_ws\src\rmitbot_navigation\scripts\
```
```powershell
Copy-Item ROS2\claude_workspace\experiments\random_ward\nav_to_pose.xml ROS2\rmit_ros2_ws\src\rmitbot_navigation\config\nav_to_pose.xml
```
```powershell
Copy-Item ROS2\claude_workspace\experiments\random_ward\nav2_hospital.yaml ROS2\rmit_ros2_ws\src\rmitbot_navigation\config\nav2_params.yaml
```
The last one replaces the lesson 10 settings by the newest ones of 24 Dec. Git keeps the old file. Read both programs before Thursday, Dr Vu may ask.

## A2. `rmitbot_navigation/CMakeLists.txt`
Find:
```cmake
ament_package()
```
Replace with:
```cmake
# [NOTE] Python scripts need install(PROGRAMS), else ros2 cannot find them.
install(
  PROGRAMS scripts/deliver.py scripts/decide.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
```

## A3. `rmitbot_navigation/package.xml`
`nav2_bringup` goes out: our launch file does not use it, and on the Pi it would install Gazebo parts.
Find:
```xml
  <exec_depend>nav2_bringup</exec_depend>
```
Replace with:
```xml
  <exec_depend>navigation2</exec_depend>
  <exec_depend>nav2_simple_commander</exec_depend>
  <exec_depend>lifecycle_msgs</exec_depend>
  <exec_depend>rclpy</exec_depend>
```

## A4. `rmitbot_navigation/config/nav2_params.yaml`: names of this workspace
Find:
```yaml
    odom_topic: "odom_ekf"
```
Replace with:
```yaml
    odom_topic: /odometry/filtered
```
Find:
```yaml
    odom_topic: odom_ekf
```
Replace with:
```yaml
    odom_topic: /odometry/filtered
```
Find:
```yaml
    default_nav_to_pose_bt_xml: "BT_FOLDER/nav_to_pose.xml" # run.sh fills in this folder
```
Replace with:
```yaml
    # The file itself is named in nav.launch.py, because only the launch file knows the folder.
```

## A5. `rmitbot_navigation/launch/nav.launch.py`
Find:
```python
        name=       'bt_navigator',
        output=     'screen',
        parameters=[{'use_sim_time': False}, nav_config_file]
```
Replace with:
```python
        name=       'bt_navigator',
        output=     'screen',
        parameters=[{'use_sim_time': False}, nav_config_file,
                    {'default_nav_to_pose_bt_xml': os.path.join(nav_pkg_path, 'config', 'nav_to_pose.xml')}]
```

## A6. `rmitbot_navigation/config/twistmux.yaml`
Find:
```yaml
      navigation: 
        topic: /cmd_vel_navigation # Input topic for navigation commands 
```
Replace with:
```yaml
      give_way: # [NOTE] decide.py makes way for a person: stronger than Nav2 (5), weaker than the pad (10) and the keyboard (20).
        topic: /cmd_vel_give_way
        priority: 8
        timeout: 0.3
      navigation: 
        topic: /cmd_vel_navigation # Input topic for navigation commands 
```

## A7. `rmitbot_navigation/launch/twistmux.launch.py`
**Import.** Find:
```python
from launch.conditions import IfCondition # ED3 (Duy)
```
Replace with:
```python
from launch.conditions import IfCondition # ED3 (Duy)
from launch.substitutions import PythonExpression
```
**Where twist_mux sends to.** Find:
```python
            ('/cmd_vel_out', '/cmd_vel_mux')], 
```
Replace with:
```python
            # [NOTE] With guard:=true every command goes through decide.py first, also the keyboard's.
            ('/cmd_vel_out', PythonExpression(["'/cmd_vel_unguarded' if '", LaunchConfiguration('guard'), "' == 'true' else '/cmd_vel_mux'"]))], 
```
**The new program.** Find:
```python
    return LaunchDescription([ 
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
```
Replace with:
```python
    # [NOTE] decide.py gives way to people and stops before anything the lidar sees. No lidar picture for 0.5 s = the robot stops.
    decide = Node(
        package=    'rmitbot_navigation',
        executable= 'decide.py',
        name=       'decide',
        output=     'screen',
        parameters=[{"use_sim_time": False}, {'keep': 'right'}],
        remappings=[
            ('odom', '/odometry/filtered'),
            ('cmd_vel_navigation_unstamped', '/cmd_vel'),
        ],
        condition=  IfCondition(LaunchConfiguration('guard')),
    )

    return LaunchDescription([ 
        DeclareLaunchArgument('guard', default_value='false'), # true needs the lidar
        decide,
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller
```

## A8. `rmitbot_localization/config/ekf.yaml`: do not count the wheels twice
Position **and** speed both come from the same wheels. Take only the speed, the filter adds it up itself.
Find:
```yaml
      odom0_config: [true, true, false,     # x, y, z
                     false, false, true,    # roll, pitch, yaw
```
Replace with:
```yaml
      odom0_config: [false, false, false,   # x, y, z
                     false, false, false,   # roll, pitch, yaw
```
Find:
```yaml
      # [NOTE] 'odom0_differential: true' means the EKF only listens to what just changed in the wheel pose, not using the wheel pose itself, so past wheel slip cannot pull the robot's estimate off track.
      odom0_differential: true
```
Replace with:
```yaml
      # [NOTE] Only the speeds of the wheels. Their position is the same information once more, then the EKF trusts the wheels too much.
      odom0_differential: false
```

## A9. The lidar must not see the robot itself
The real lidar looks all the way round, so it sees our mast. In Gazebo it did not. Without this filter `decide.py` takes the mast for an obstacle and the robot never moves.
**New file** `rmitbot_mapping/config/lidar_filter.yaml`:
```yaml
scan_to_scan_filter_chain:
  ros__parameters:
    use_sim_time: false
    filter1:
      name: robot_itself
      type: laser_filters/LaserScanBoxFilter
      params: # [NOTE] m, seen from the middle of the robot. Our outline (0.195 and 0.205) and 1 cm. Everything in this box is ourselves.
        box_frame: base_footprint
        min_x: -0.205
        max_x: 0.205
        min_y: -0.215
        max_y: 0.215
        min_z: -0.5
        max_z: 1.0
        invert: false
```
**`rmitbot_mapping/launch/rplidar.launch.py`, import.** Find:
```python
from launch_ros.actions import Node
```
Replace with:
```python
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
```
**The filter.** Find:
```python
                'use_sim_time': False, # This is important for simulation/hardware
            }]
        )
```
Replace with:
```python
                'use_sim_time': False, # This is important for simulation/hardware
            }],
            remappings=[('scan', '/scan_raw')],
        ),

        # [NOTE] The lidar sees our own mast. This filter takes out everything inside the outline of the robot: /scan_raw -> /scan
        Node(
            package='laser_filters',
            executable='scan_to_scan_filter_chain',
            output='screen',
            parameters=[os.path.join(get_package_share_directory('rmitbot_mapping'), 'config', 'lidar_filter.yaml')],
            remappings=[('scan', '/scan_raw'), ('scan_filtered', '/scan')],
        ),
```
**`rmitbot_mapping/package.xml`.** Find:
```xml
  <exec_depend>rplidar_ros</exec_depend>
```
Replace with:
```xml
  <exec_depend>rplidar_ros</exec_depend>
  <exec_depend>laser_filters</exec_depend>
```

## A10. `rmitbot_bringup/launch/rpi.launch.py`
Without anything it starts what it starts today, for tests F1 to F5. With `full:=true` also lidar, SLAM, Nav2 and `decide.py`.
**Import.** Find:
```python
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
```
Replace with:
```python
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
```
**The helper.** Find:
```python
def include(package, file, arguments={}):
```
Replace with:
```python
def include(package, file, arguments={}, condition=None):
```
Find:
```python
    return IncludeLaunchDescription(path, launch_arguments=arguments.items())
```
Replace with:
```python
    return IncludeLaunchDescription(path, launch_arguments=arguments.items(), condition=condition)
```
**The parts.** Find:
```python
    twistmux = include("rmitbot_navigation", "twistmux.launch.py", {"keyboard": "false", "joy": LaunchConfiguration("joy")})
```
Replace with:
```python
    twistmux = include("rmitbot_navigation", "twistmux.launch.py", {"keyboard": "false", "joy": LaunchConfiguration("joy"), "guard": LaunchConfiguration("full")})

    # [NOTE] full:=true = the whole robot. Nav2 runs here and not on the PC, so lost Wi-Fi cannot stop a delivery half way.
    full = IfCondition(LaunchConfiguration("full"))
    rplidar = include("rmitbot_mapping", "rplidar.launch.py", condition=full)
    slam = include("rmitbot_mapping", "slam.launch.py", condition=full)
    navigation = include("rmitbot_navigation", "nav.launch.py", condition=full)
```
**The argument.** It must stand before the parts that use it, else the launch fails when you do not type `full:=`. Find:
```python
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
```
Replace with:
```python
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
        DeclareLaunchArgument('full', default_value='false'), # true = also lidar, SLAM, Nav2 and decide.py
```
**The list.** Find:
```python
        # [NOTE] Not started yet: add rplidar and slamtoolbox to this list once the lidar is on the robot (pc.launch.py expects SLAM on the Pi).
```
Replace with:
```python
        rplidar,
        slam,
        navigation,
```
Also correct your note at the top of this file (`Nav2 runs on the PC for the first tests`): it is not true any more.

**Then tell Claude: check it, build it in the VM and run the test again on your version.**

---

# B. Before Thursday (Wed 30 Dec)

1. Part A typed, checked and pushed. On the Pi: `cd ~/ROS2 && git pull && bash setup_pi.sh full` (needs internet, installs lidar, SLAM, Nav2).
2. **USB names, once.** Three devices use the same USB chip, so name them by socket, not by chip. Plug one in at a time and note its socket: `udevadm info -a /dev/ttyUSB0 | grep -m1 'KERNELS=="[0-9]-[0-9.]*"'`. Then in `/etc/udev/rules.d/99-serial-aliases.rules`, one line each, with your socket:
   ```
   SUBSYSTEM=="tty", KERNELS=="SOCKET", SYMLINK+="rplidar"
   ```
   and the same with `esp_lift` for the second ESP32. `esp32` is there already. Then `sudo udevadm control --reload-rules && sudo udevadm trigger`, and `ls -l /dev/esp32 /dev/rplidar /dev/esp_lift`.
3. **Ask Harry:** is the second ESP32 on USB to the Pi, and does the lift stop at both limit switches? Its program has no time limit: with a broken switch the motor pushes on. `panel.py` switches it off after 35 s.
4. **Lens of the webcam (lesson 11), at home, laptop only:** the school is closed until Monday 4 Jan, and your calibration is on that PC. So calibrate again: `claude_workspace/methods/webcam_check.md`. Put the result into `rmitbot_vision/config/ostwebcam.yaml`. Without it every tag distance is wrong, about 1.5 times too long.
5. RViz on the laptop, for the screenshots of lessons 9 and 10: VMware, network adapter of the VM on **Bridged**, laptop and Pi in the same Wi-Fi, then `ros2 topic list` in the VM must show `/scan`. Not tested yet. If it fails, the day still works: `here.py` replaces RViz.
6. Charge the battery. Print tag 36h11 number 16.

---

# C. Thursday, in this order. No step before the last one passes
**On the Pi, start every terminal with `tmux`.** Without it a Wi-Fi dropout ends the launch file and the delivery. Wi-Fi back: log in and type `tmux attach`.
One person keeps a hand on the main power switch. Write every result into `test log.md`: date, setup, result, commit.

| # | What | Lesson | Passes if | How |
|---|---|---|---|---|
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
2. Terminal 3, 0.2 m/s: the keyboard line of F2, with `speed:=0.2`. `decide.py` watches here too: it slows down near things, and backwards it allows only 15 cm at a time, because the lidar cannot see behind the mast.
3. Drive once round the room and back, slowly, few turns on the spot. People stay out of the room, or stand still.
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

`Ctrl+C` in terminal 4 = go home. `x` in the panel = lift stops and stays stopped, `r` = lift is fine again. **Emergency: main switch.**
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

# D. What this does not do yet
- The badge and the lid are typed by a person. Harry's program does not report them.
- The robot finds the dock with the map only, not with the tag.
- In a passage of 1.0 to 1.4 m with a person in it, the robot mostly waits and does not pass.
- After a restart of ROS the map must be made again.

# E. Monday 4 Jan, school PC
It still has your work of 24 and 25 Dec (also another `decide.py`), only there. Do not restart it before this. In a terminal:
```bash
find ~/Downloads/ROS2 /tmp -name decide.py -printf '%TY-%Tm-%Td %TH:%TM %s %p\n' 2>/dev/null | sort
```
Newest one in `/tmp`? Show Claude first. Else:
```bash
cd ~/Downloads/ROS2 && git add -u && git commit -m "School PC: work of 24 and 25 Dec"; git push origin HEAD:refs/heads/school-pc
```
Its own branch, so nothing here is overwritten. Then Claude compares both versions.
