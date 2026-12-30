# Tonight, Wed 30 Dec: what you still have to edit

The test is **tonight**. Checked at 12:05: none of these edits is in `rmit_ros2_ws` yet. Do them in this order.

| Part | What | Where | Time (guess) |
|---|---|---|---|
| **A** | 13 code steps, then the check program | Laptop | 1 hour |
| **B** | Power line, rights, new code, USB names | Pi | 30 min |
| **C** | Things only you can do | Robot | depends |

Then the evening itself: parts C0 to C6 of `thursday_31dec_full_run_for_huy.md` (print them, and the test sheet). It says Thursday in its name only.

---

# A. Code (laptop)

**The same five moves for every edit:**
1. Open the file in VS Code. All paths start in `ED3 2026C ROS2\ROS2\rmit_ros2_ws\src\`.
2. Copy the first block, press `Ctrl+F`, paste. It must be found **once**.
3. Select that text and put the second block in its place.
4. Keep the spaces at the start of the lines.
5. Save with `Ctrl+S`.

Line numbers are those before your first edit of the file, so later ones move a little.

## A1. Copy four files (1 min)
PowerShell in the folder `ED3 2026C ROS2`. Paste all four lines at once:
```powershell
New-Item -ItemType Directory -Force ROS2\rmit_ros2_ws\src\rmitbot_navigation\scripts
Copy-Item ROS2\claude_workspace\experiments\delivery\deliver.py, ROS2\claude_workspace\experiments\delivery\decide.py ROS2\rmit_ros2_ws\src\rmitbot_navigation\scripts\
Copy-Item ROS2\claude_workspace\experiments\random_ward\nav_to_pose.xml ROS2\rmit_ros2_ws\src\rmitbot_navigation\config\nav_to_pose.xml
Copy-Item ROS2\claude_workspace\experiments\random_ward\nav2_hospital.yaml ROS2\rmit_ros2_ws\src\rmitbot_navigation\config\nav2_params.yaml
```
**You see:** a small folder list and no red text.

New in these files since 13:00, so that you can explain it:
| Where | What | Why |
|---|---|---|
| `nav2_params.yaml`, `vy_max: 0.03` | Nose along the corridor, as in your hospital video | Nav2 always slides sideways as fast as it may. With 0.1 the nose was 10 degrees off, with 0.03 it is 3 |
| `deliver.py`, `TURN_AT = 0.9` | Turns on the way into the dock, last part backwards, nose out | Before, it drove in nose first and turned 180 degrees on the spot |
| `decide.py`, `BACK = 0.4` | It may drive 40 cm backwards, before 15 | Docking needs about 30 cm |
| `decide.py`, `self.hidden` | It remembers for 10 s what the lidar saw before the mast hid it | The mast stands behind the lidar. So it does not back into a person or a box that it saw while it turned |
| `decide.py`, `somebody_behind()`, `BEHIND = 20.0` | Somebody walked close behind it: for 20 s it does not drive backwards towards that place. It still turns and slides | Their next step can be into the shadow of the mast. Then it gives up, drives 0.6 m forward and looks. 20 s = as long as `line_up()` tries |
| `deliver.py`, `into_dock()` | Looks first whether the dock is free. Checks place and angle at the end. Not good: 0.6 m out, look at the dock, once more | Without it, a person in the way could end as `Delivered` with the nose to the wall |
| `deliver.py`, `RAISE_AT` | 0: the tray rises only when the robot is parked. Only the optional last test `early` sets 1.0: it starts 1 m before the ward, at 0.2 m/s | The proposal promises "only when parked" (DI5, DI6, O5). `early` measures how much time the other way saves |
| `nav2_params.yaml`, `footprint_clearing_enabled` | Where the robot stands is no wall | Somebody who stood in the dock stays in SLAM's map as a wall. Then the next delivery did not start |
| `nav2_params.yaml`, `transform_tolerance: 1.0` | The part of Nav2 that follows the route waits up to 1 s for the place on the map | SLAM is sometimes late on the Pi. With 0.1 Nav2 gave up on a free way |
| `decide.py`, end of `scan()` | Every lidar picture checks the last command again, `step()` stops after 0.5 s without a command | While Nav2 waits, somebody can step in the way |

## A2. `rmitbot_navigation/CMakeLists.txt`

**Edit 1 of 1** (near line 13). Find:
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

**Edit 1 of 1** (near line 12). Find:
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

## A4. `rmitbot_navigation/config/nav2_params.yaml`
Edits 1 and 2 look alike: the first has quote marks, the second has none.

**Edit 1 of 3** (near line 42). Find:
```yaml
    odom_topic: "odom_ekf"
```
Replace with:
```yaml
    odom_topic: /odometry/filtered
```

**Edit 2 of 3** (near line 170). Find:
```yaml
    odom_topic: odom_ekf
```
Replace with:
```yaml
    odom_topic: /odometry/filtered
```

**Edit 3 of 3** (near line 167). Find:
```yaml
    default_nav_to_pose_bt_xml: "BT_FOLDER/nav_to_pose.xml" # run.sh fills in this folder
```
Replace with:
```yaml
    # The file itself is named in nav.launch.py, because only the launch file knows the folder.
```

## A5. `rmitbot_navigation/launch/nav.launch.py`

**Edit 1 of 1** (near line 57). Find:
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

**Edit 1 of 1** (near line 16). Find:
```yaml
      navigation:
```
Replace with:
```yaml
      give_way: # [NOTE] decide.py makes way for a person: stronger than Nav2 (5), weaker than the pad (10) and the keyboard (20).
        topic: /cmd_vel_give_way
        priority: 8
        timeout: 0.3
      navigation:
```

## A7. `rmitbot_navigation/launch/twistmux.launch.py`

**Edit 1 of 3** (near line 8). Find:
```python
from launch.conditions import IfCondition # ED3 (Duy)
```
Replace with:
```python
from launch.conditions import IfCondition # ED3 (Duy)
from launch.substitutions import PythonExpression
```

**Edit 2 of 3** (near line 54). Find:
```python
            ('/cmd_vel_out', '/cmd_vel_mux')],
```
Replace with:
```python
            # [NOTE] With guard:=true every command goes through decide.py first, also the keyboard's.
            ('/cmd_vel_out', PythonExpression(["'/cmd_vel_unguarded' if '", LaunchConfiguration('guard'), "'.lower() in ('true', '1') else '/cmd_vel_mux'"]))],
```

**Edit 3 of 3** (near line 109). Find:
```python
    return LaunchDescription([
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
```

## A8. `rmitbot_localization/config/ekf.yaml`

**Edit 1 of 2** (near line 25). Find:
```yaml
      odom0_config: [true, true, false,     # x, y, z
                     false, false, true,    # roll, pitch, yaw
```
Replace with:
```yaml
      odom0_config: [false, false, false,   # x, y, z
                     false, false, false,   # roll, pitch, yaw
```

**Edit 2 of 2** (near line 30). Find:
```yaml
      # [NOTE] 'odom0_differential: true' means the EKF only listens to what just changed in the wheel pose, not using the wheel pose itself, so past wheel slip cannot pull the robot's estimate off track.
      odom0_differential: true
```
Replace with:
```yaml
      # [NOTE] Only the speeds of the wheels. Their position is the same information once more, then the EKF trusts the wheels too much.
      odom0_differential: false
```

## A9. Lidar filter: one new file, two files to edit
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

Open `rmitbot_mapping/launch/rplidar.launch.py`.

**Edit 1 of 2** (near line 3). Find:
```python
from launch_ros.actions import Node
```
Replace with:
```python
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
```

**Edit 2 of 2** (near line 18). Find:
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

Open `rmitbot_mapping/package.xml`.

**Edit 1 of 1** (near line 12). Find:
```xml
  <exec_depend>rplidar_ros</exec_depend>
```
Replace with:
```xml
  <exec_depend>rplidar_ros</exec_depend>
  <exec_depend>laser_filters</exec_depend>
```

## A10. `rmitbot_bringup/launch/rpi.launch.py`

**Edit 1 of 7** (near line 4). Find:
```python
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
```
Replace with:
```python
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
```

**Edit 2 of 7** (near line 12). Find:
```python
def include(package, file, arguments={}):
```
Replace with:
```python
def include(package, file, arguments={}, condition=None):
```

**Edit 3 of 7** (near line 14). Find:
```python
    return IncludeLaunchDescription(path, launch_arguments=arguments.items())
```
Replace with:
```python
    return IncludeLaunchDescription(path, launch_arguments=arguments.items(), condition=condition)
```

**Edit 4 of 7** (near line 23). Find:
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

**Edit 5 of 7** (near line 26). Find:
```python
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
```
Replace with:
```python
        DeclareLaunchArgument('joy', default_value='false'), # ED3 (Duy): true = Xbox controller, connected to the Pi.
        DeclareLaunchArgument('full', default_value='false'), # true = also lidar, SLAM, Nav2 and decide.py
```

**Edit 6 of 7** (near line 31). Find:
```python
        # [NOTE] Not started yet: add rplidar and slamtoolbox to this list once the lidar is on the robot (pc.launch.py expects SLAM on the Pi).
```
Replace with:
```python
        rplidar,
        slam,
        navigation,
```

**Edit 7 of 7** (near line 10). Find:
```python
# - Nav2 runs on the PC for the first tests. For the final run it must come here, else lost Wi-Fi connection will stop the robot.
```
Replace with:
```python
# - Nav2 runs here on the Pi, else a lost Wi-Fi connection would stop the robot.
```

## A11. `rmitbot_controller/launch/controller.launch.py`

**Edit 1 of 2** (near line 55). Find:
```python
    # controller must be spawned after the jsb
    controller_spawner_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=jsb_spawner,
            on_exit=[controller_spawner],
            )
        )
```
Replace with:
```python
    # [NOTE] Start order: joint states, gyro, wheels. It is set further down, below the gyro.
```

**Edit 2 of 2** (near line 73). Find:
```python
    imu_broadcaster_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=controller_spawner,
            on_exit=[imu_broadcaster],
            )
        )
```
Replace with:
```python
    # [NOTE] Order: joint states, gyro, wheels. The wheels come last: a robot that turns before the EKF knows the gyro keeps a wrong heading.
    imu_broadcaster_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=jsb_spawner,
            on_exit=[imu_broadcaster],
            )
        )

    controller_spawner_delayed = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=imu_broadcaster,
            on_exit=[controller_spawner],
            )
        )
```

## A12. `rmitbot_vision/config/apriltag_params.yaml`

**Edit 1 of 1** (near line 22). Find:
```yaml
      ids: [0, 1]            # tag ID
      frames: [apriltag_36h11_0, apriltag_36h11_1]  # optional frame name
```
Replace with:
```yaml
      ids: [16]                  # the tag at the dock
      frames: ["tag36h11:16"]    # the name that deliver.py looks for
```

## A13. `rmitbot_mapping/config/slam.yaml`
New since 12:45, found on the real Pi 5: it calculated a new position for every 5 cm, fell up to 2 s behind, and Nav2 gave up on a free way.

**Edit 1 of 1** (near line 41). Find:
```yaml
    minimum_travel_distance: 0.05
    minimum_travel_heading: 0.05
```
Replace with:
```yaml
    minimum_travel_distance: 0.15 # [NOTE] m. With 0.05 the Pi 5 fell up to 2 s behind. In between, wheels and gyro know the way well enough.
    minimum_travel_heading: 0.2 # [NOTE] rad
```

## Check your typing
PowerShell in the folder `ED3 2026C ROS2`:
```powershell
python ROS2\claude_workspace\experiments\full_run\check_part_a.py
```
**You see** at the end `Part A is complete`. A line with `MISSING` names the step to do again.

**Then write to Claude:** "Part A is typed. Check it, build it in the VM, commit and push it."

---

# B. On the Pi

Log in: `ssh`, name and address as today. The address can change: Windows Settings, Mobile hotspot, connected devices. **Leave the hotspot on**, switching it off and on breaks every connection.

## B1. USB power for a supply without USB-C PD
Without a "5 A" answer from the supply, the Pi 5 allows its USB sockets only 600 mA together. Lidar, two ESP32 and a webcam can need more. This line allows 1.6 A:
```bash
grep -q '^usb_max_current_enable=1' /boot/firmware/config.txt || printf '\n[all]\nusb_max_current_enable=1\n' | sudo tee -a /boot/firmware/config.txt
```
Allow your user to read the voltage, else the 5 V values of tonight stay empty:
```bash
sudo usermod -aG video $USER
```
```bash
sudo reboot
```
Log in again after a minute:
```bash
od -An -tx1 /proc/device-tree/chosen/power/usb_max_current_enable; vcgencmd get_throttled; vcgencmd pmic_read_adc EXT5V_V
```
**You see** `00 00 00 01`, then `throttled=0x0`, then about 5.0 to 5.2 V.
- **Do it again on the robot, with its own supply:** `~/t check` looks at all three now and asks which supply it is (type `r`). `~/t air` does it by itself at the start. The answers are saved in `~/results/checks.txt`.
- Not `0x0`? The voltage was too low, or the Pi was too hot, at least once. **The line does not help against low voltage**, it only lifts the USB limit. The converter must really give 5.1 V and 5 A, over a short thick cable.

## B2. The new code
Only after Claude has pushed:
```bash
tmux
```
```bash
cd ~/ROS2 && git pull && bash setup_pi.sh full
```
The first line keeps it running when the Wi-Fi drops: log in again, then `tmux attach`. **You see** `Ready` at the end. Then `exit` twice and log in again.

## B2b. Wi-Fi that comes back by itself (F101)
```bash
bash ~/wifi_fix.sh
```
**You see** `Power save: off` and `wifi_keep: active`. Then try it, **inside `tmux`**:
```bash
bash ~/wifi_fix.sh test
```
**You see** four times `no answer`, then the window hangs for up to a minute, then `connected again`. From now on log in with the name, it stays the same with the hotspot of the laptop: `pi.mshome.net` instead of the number.

## B3. USB names, once
All devices of the robot are needed. The program tells you what to plug in and out:
```bash
bash ~/ROS2/claude_workspace/experiments/robot_tests/usb_names.sh
```
**You see** `ok` for `/dev/esp32` and `/dev/rplidar`, and for `/dev/esp_lift` if the lift ESP32 is on USB. Tape a name on each socket.

## B4. Last look
```bash
tmux
```
```bash
sudo systemctl stop unattended-upgrades apt-daily.timer apt-daily-upgrade.timer
```
That stops the automatic updates. Today one took computing time in the middle of a test. They come back at the next start of the Pi, so repeat this line after every restart.
```bash
~/t check
```
**You see** `All fine.` Without the lift ESP32 on USB: `BAD` for `/dev/esp_lift` only, that is right. `BAD no automatic updates` after the line above: one is running at this moment, wait 5 minutes.

---

# C. Only you can do this
- [ ] **Red button and KCD4 built and measured:** part B2 of `thursday_31dec_full_run_for_huy.md`. Without it the robot does not drive on the floor.
- [ ] Harry: does the lift stop at both limit switches? Give Harry `lift changes for Harry.md`.
- [ ] Battery charged, material of the list in C0 packed, test sheet printed.
- [ ] Can wait, only for the test `camera`: steps 1, 2 and 5 of part B in the other file.
