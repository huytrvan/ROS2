# Lesson 6: your steps (23 Dec 2026)
PDF task: drive around, the camera detects the AprilTag. That works already. These steps correct the tag size (the PDF is wrong), put the camera on the mast
and let a servo tilt it, so a tag at any height is found. All of it was tested in a copy with tags at 0.2, 1.15 and 1.7 m.
Paths start at `lesson6_ws/src/`. Do A alone if time is short; B to D belong together.

## A. Tag size (1 line)
`rmitbot_vision/config/apriltag_params.yaml`

| Find | Replace with |
|---|---|
| `size: 0.1215 #6/8*0.162` | `size: 0.1296 # [BUG] Black square = 8 of the 10 squares of the picture: 0.8 * 0.162. The PDF's 6/8 makes every distance about 5% too short.` |

**Why:** distance = focal length x real size / size in pixels, so a wrong size gives a wrong distance. The picture is 10 squares wide: 1 white, 8 black, 1 white.

## B. The camera on the mast, on a hinge (2 files)
`rmitbot_description/urdf/rmitbot_camera.xacro`: replace the whole `camera_joint` with

```xml
    <!-- [NOTE] Webcam on the mast (see ASM1 Proposal), tilted by an MG90S servo. Turns about y: + = looks down. Position to be measured on the robot. -->
    <joint name="camera_tilt_joint" type="revolute">
        <parent link="base_link" />
        <child link="camera_link" />
        <origin xyz="-0.05 0 1.15" rpy="0 0 0" />
        <axis xyz="0 1 0" />
        <!-- [NOTE] A bit wider than the command limits in 'rmitbot_ros2_control.xacro': Gazebo locks a joint that rests on its limit. -->
        <limit lower="-0.6" upper="0.9" velocity="5.0" effort="0.2" />
    </joint>
```
and in `camera_link`, after `</visual>`:

```xml
        <!-- [NOTE] A moving link needs a mass, else Gazebo drops it. -->
        <inertial>
            <mass value="0.05" />
            <inertia ixx="0.00002" iyy="0.00002" izz="0.00002" ixy="0" ixz="0" iyz="0" />
        </inertial>
```
`rmitbot_description/urdf/rmitbot_ros2_control.xacro`: before `</ros2_control>` (after the lift joint)

```xml
        <!-- [NOTE] Camera servo: 0.5 rad (29 deg) up to 0.8 rad (46 deg) down. -->
        <joint name="camera_tilt_joint">
            <command_interface name="position">
                <param name="min">-0.5</param>
                <param name="max">0.8</param>
            </command_interface>
            <state_interface name="position" />
            <state_interface name="velocity" />
        </joint>
```
**Why:** the tag's place is calculated through the camera's angle. As a joint, the angle is in `/joint_states`, and TF follows by itself.

## C. A controller for the servo (2 files, same type as the lift)
`rmitbot_controller/config/rmitbot_controller.yaml`: after the `lift_controller:` / `type:` lines at the top

```yaml
    camera_tilt_controller:
      type: position_controllers/JointGroupPositionController
```
and after the `lift_controller:` block with `joints: ["lift_carriage_joint"]`

```yaml
camera_tilt_controller:
  ros__parameters:
    joints: ["camera_tilt_joint"]
```
`rmitbot_controller/launch/controller.launch.py`

| Find | Replace with |
|---|---|
| `'lift_controller','--param-file', config_controller` | `'lift_controller', 'camera_tilt_controller', '--param-file', config_controller` |

## D. The search (1 new file, 2 small edits)
New file `rmitbot_vision/scripts/tag_tilt.py`, then `chmod +x` it:

```python
#!/usr/bin/env python3
# [NOTE] Tilts the camera to find an AprilTag at any height, then keeps it in the middle of the picture.
import rclpy
from rclpy.node import Node
from apriltag_msgs.msg import AprilTagDetectionArray
from std_msgs.msg import Float64MultiArray

UP, DOWN = -0.5, 0.8         # rad, same limits as in rmitbot_ros2_control.xacro (+ = down)
STEP = 0.02                  # rad per 0.05 s while searching = 0.4 rad/s
MIDDLE, FOCAL = 240, 528     # pixels: half the picture height, and fy from /camera/camera_info


class TagTilt(Node):
    def __init__(self):
        super().__init__('tag_tilt')
        self.angle = 0.0
        self.step = STEP
        self.no_tag = 0      # timer ticks since the last tag
        self.pub = self.create_publisher(Float64MultiArray, '/camera_tilt_controller/commands', 10)
        self.create_subscription(AprilTagDetectionArray, '/detections', self.on_tags, 10)
        self.create_timer(0.05, self.on_timer)

    def on_tags(self, msg):
        if msg.detections:
            self.no_tag = 0
            tag = min(msg.detections, key=lambda t: t.id)     # several tags in view: stay with one, the lowest number
            offset = tag.centre.y - MIDDLE                   # + = the tag is below the middle
            self.angle += 0.3 * offset / FOCAL               # pixels / focal length = angle; 0.3 = no overshoot

    def on_timer(self):
        self.no_tag += 1
        if self.no_tag > 20:                                 # no tag for 1 s: sweep up and down
            self.angle += self.step
            if self.angle > DOWN or self.angle < UP:
                self.step = -self.step
        self.angle = max(UP, min(DOWN, self.angle))
        self.pub.publish(Float64MultiArray(data=[self.angle]))


rclpy.init()
rclpy.spin(TagTilt())
```
`rmitbot_vision/CMakeLists.txt`, before `ament_package()`:

```cmake
install(
  PROGRAMS scripts/tag_tilt.py
  DESTINATION lib/${PROJECT_NAME}
)
```
`rmitbot_vision/launch/apriltag.launch.py`: before `return LaunchDescription([`

```python
    tag_tilt_node = Node(
        package='rmitbot_vision',
        executable='tag_tilt.py',
        output='screen',
    )
```
and `tag_tilt_node,` on a new line under `apriltag_node,`.

**Why it works:** no tag for 1 s: sweep up and down. Tag seen: its distance from the middle row, in pixels, divided by the focal length is the angle it is off.
Moving 0.3 of that each picture brings it to the middle without swinging past.

## E. Try it
1. In `rmitbot_description/models/apriltag_36h11_0/model.sdf` change the tag's height, the third number in `<pose> 3.8 0 0.2 ...`. Try 1.15 and 1.7.
2. `bash run_colcon.bash --lesson 6`, then `bash test_ros2_packages.sh --lesson 6`. It says at which angle the robot found the tag.
3. By hand: `ros2 launch rmitbot_bringup rmitbot.launch.py`, RViz "2D Goal Pose" at about x 2.5, y 0. The tag is behind our middle wall, so it cannot be seen from
   the start. `ros2 topic echo /detections` lists `id: 0`; `ros2 run tf2_ros tf2_echo map tag36h11:0` gives its place.
   In the Gazebo window the tag can look plain white: only that window's renderer does this, the robot's camera sees it (F32).

## What you need to understand (the lecturer may ask)
- **Chain:** camera -> `/camera/image` + `/camera/camera_info` (focal length) -> `apriltag_node` -> `/detections` (which number, where in the picture) and TF
  `tag36h11:0` (where in the room). `tag_tilt.py` reads `/detections` and commands the servo; the joint goes back into TF, so the place stays right while tilting.
- **`camera_link_optical`:** cameras use z forward, x right, y down; robots x forward, y left, z up. This frame turns one into the other.
- **Which room is it?** The map says where to drive, the tag's number confirms the door. The robot does not read every room. Several tags in view are all
  reported, each with its own number, so a number may be used only once. `tag_tilt.py` stays with the lowest number it sees.

## On the real robot
- **Print:** 100% size, white edge kept. Measure the black square with a ruler and put that into the yaml. 162 mm over everything gives 129.6 mm, the same as here.
- **Servo:** the angle must reach ROS, and the MG90S hangs on the second ESP32, so this needs Harry (he turned the tilt down in week 8). Not in
  `RmitbotInterface` as it is now: that plugin would treat the servo as a fifth wheel.
- **The servo stays (Huy, 23 Dec 2026): required, the one exception to the hardware freeze.** If it ever fails, camera fixed at 1.15 m, looking straight ahead: it sees whole tags whose middle is about 0.76 to 1.54 m high from 1 m
  away, and 0.31 to 1.99 m from 2 m (calculated: half the picture is 240 pixels, focal length 528). Lower or higher tags are missed.
- **Measure:** height of the lens and how far it is in front of or behind the wheel centre, then change `xyz` in B.
