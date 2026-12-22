# Lesson 6: your steps (23 Dec 2026)
PDF task: drive around, the camera detects the AprilTag. Everything is in place; one number is wrong, and it comes from the PDF.

## A. Correct the tag size (1 line, no rebuild, just relaunch)
File: `lesson6_ws/src/rmitbot_vision/config/apriltag_params.yaml`, line 5

| Find | Replace with |
|---|---|
| `size: 0.1215 #6/8*0.162` | `size: 0.1296 # [BUG] Black square = 8 of the 10 squares of the picture: 0.8 * 0.162. The PDF's 6/8 makes every distance about 5% too short.` |

**Why:** the camera works out the distance from how big the black square looks, so it must know the real size. The picture is 10 x 10 squares: 1 white,
8 black (its border and pattern), 1 white. The PDF counted 6 of 8, but 6 is only the pattern inside the border.
Measured on the same pictures: 0.1215 gives 5 to 6% too short, 0.1296 is right to 1.5% (F31).

**Simulation = real life (Huy, 23 Dec):** the yaml must hold the black square of the tag the camera is looking at. 0.1296 is right for the simulated tag. When the
door tags are printed (no size is fixed yet):
1. Print at 100% ("actual size", not "fit to page"), keep the white edge around the black square.
2. Measure the black square with a ruler, outer edge to outer edge = B. Put B in the yaml of the real robot.
3. Make the simulated tag the same: in `models/apriltag_36h11_0/model.sdf` both `<size>` lines become B / 0.8, and lesson 6's yaml gets B too.
Printing the whole picture, white edge included, at 162 mm gives B = 129.6 mm: then simulation and real life match with no further change.

## B. What you need to understand (the lecturer may ask)
- **Chain:** Gazebo camera -> `/camera/image` and `/camera/camera_info` -> `apriltag_node` -> `/detections` (which tag) and TF `tag36h11:0` (where it is).
- **`camera_info`** holds the focal length. Distance = focal length x real size / size in pixels, so a 6% wrong size gives a 6% wrong distance.
- **`camera_link_optical`:** cameras use z forward, x right, y down; robots use x forward, y left, z up. This extra frame turns one into the other.
- **Use:** the tag's place is known, so seeing it tells the robot where it really is (docking, stopping at a door).

## C. Check it yourself
The tag is at x 3.8 m, behind our middle wall (x 1 m), so it cannot be seen from the start.
1. `ros2 launch rmitbot_bringup rmitbot.launch.py`, drive around the wall with the keyboard.
2. RViz: "2D Goal Pose" at about x 2.5, y 0, arrow away from the wall. The Image panel shows the tag.
3. `ros2 topic echo /detections` lists `id: 0`; `ros2 run tf2_ros tf2_echo map tag36h11:0` says about 3.8, 0, 0.2.

In the Gazebo window the tag can look plain white. That is only the window's renderer; the robot's camera sees it properly (F32).
