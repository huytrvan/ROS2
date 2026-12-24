# A real room in Gazebo: measure it with an iPhone, make a low-poly world (22 Dec 2026)

Goal: see how ExcelBot would work in our tutorial room (lidar, SLAM, Nav2), and later in a hospital layout, before
the real robot drives there. Low-poly is enough: walls, tables, chairs and cabinets as boxes. That is all a 2D
lidar at 0.15 m and Nav2 use, and boxes give clean, fast Gazebo collisions.

Tools (in `claude_workspace/experiments/room_world/`):
- `make_world.py ROOM.yaml`: room description → Gazebo world `<name>.sdf` plus a 2D map `<name>_map.pgm/.yaml`
  (what the lidar sees at its height, in Nav2's map format).
- `check_world.sh WORLD.sdf [LESSON]`: spawns the lesson's robot in the world headless and prints the lidar range in
  given directions next to the expected values.
- `tutorial_room.yaml`: the example room. **All its sizes are placeholders until measured.**

## 1. Measuring with the iPhone

### Does your iPhone have LiDAR?
Room scanning apps need the LiDAR sensor: the small black dot next to the camera lenses on the **Pro / Pro Max** models
(iPhone 12 Pro and later). A plain iPhone 13 or 13 mini has none, so use the tape route below. A LiDAR scan is quicker,
but the YAML gets the same numbers either way.

### Step 1 without LiDAR (iPhone 13 / 13 mini: Huy's phone): tape, photos, a sketch
The YAML only needs lengths and positions, so a tape works as well as a scan and is more accurate. Two people, about
30 minutes.
1. **Sketch the room** on paper (or a photo of a whiteboard). Pick the origin: one corner, x along one wall, y along
   the other.
2. **Walls:** measure each wall along the floor (tape or a laser distance meter, better for 5–10 m). Measure both
   diagonals too. If they are equal the room is rectangular; if not, it is a little skewed: add the measured
   corners as they are.
3. **Doors:** distance from the nearest corner to the door's first edge, and the clear opening with the door open.
4. **Furniture:** for each table, cabinet and bin, the distance of its centre (or two corners) from the x wall and
   the y wall, plus its size. For tables, also leg size and inset (table in step 2).
5. **Photos** of each wall with the phone (also for the report). Apple's **Measure** app works on the iPhone 13
   without LiDAR (AR, roughly ±1–2 cm per metre, worse on plain floors) and is fine for furniture sizes. Use the tape
   for wall lengths.
6. Then step 2 (what matters to the robot) and step 3 (the YAML).

### Step 1 with LiDAR (Pro models): scan the room
- **App:** use a room scanner built on Apple's RoomPlan. It recognises walls, doors, windows, tables and chairs and
  gives each one as a box with its size: the low-poly room we want. Examples: Polycam (room mode), Mini 3D Scanner,
  vPlan AR, Room(Scan). The scan and the on-screen measurements are usually free. Exporting files (OBJ, USDZ) is
  often a paid feature, and **we do not need the export** (step 3 says why).
- **Before scanning:** open the door fully, push the chairs in where they normally stand, turn on all the lights.
- **Scanning:** walk slowly round the room once, phone at chest height. Point it at every wall, the floor-wall edge,
  the doorway, and briefly under the tables. Finish where you started.
- **Results to keep:** screenshot the 2D floor plan with its measurements (wall lengths, door width and position).
  Tap each table and cabinet and screenshot its size.

### Step 2: measure by hand what the scan gets wrong for a robot
The scan sees a table as a box. The lidar, 0.15 m above the floor, sees only its **legs**, and the robot's tray and
mast (up to about 1.2 m) can hit the **top**. So measure with a tape or the Measure app:

| What | Why the robot cares |
|---|---|
| Table: top length × width × height, leg size (e.g. 5 × 5 cm), leg inset from the edge | Lidar sees legs; Nav2 will drive under the top unless told not to |
| Chairs: seat size and height, leg thickness | Thin legs (2–3 cm) are 1–2 lidar beams; may be missed at range |
| Door: clear opening with the door open (not the frame) | Robot is about 0.36 m wide; Nav2 needs the robot plus inflation |
| Door threshold strip height | Tipping: ASM1 tested 10–12.7 mm strips |
| Gaps under cabinets / beds (height of the gap) | Below 0.15 m the lidar sees the gap as free space |
| Glass, mirrors, very black surfaces (where they are) | The lidar may see through glass or get nothing back from black surfaces |
| Floor: carpet or hard | Wheel slip, odometry drift (`--path`) |

Write the sizes on a sketch of the floor plan, with **one corner chosen as the origin** (x along one wall, y along
the other).

### Step 3: turn the numbers into the YAML
Copy `tutorial_room.yaml` and replace the placeholders: outline corners, doors, tables, chairs, boxes, cylinders,
spawn point. Every key is commented in the file. You can also send Claude the screenshots and the sketch and it
fills in the YAML.

Exporting the scan mesh is optional: it makes the Gazebo room look like the real one. If the app exports OBJ (or DAE
or STL), copy it next to the `.sdf` and add it under `meshes:`.
- Most apps export Y-up, so set `up: y`.
- Keep `collision: false`, so physics stays on the clean boxes.
- Shift `pose` until the mesh lines up with the boxes.
- Reduce it to under about 50 k triangles first (in the app's export options, or in Blender: Decimate).

## 1b. Or: map the walls with the real lidar (no robot needed)
`experiments/room_world/map_with_lidar.sh` runs on huy-vm or the Pi, which have access to the lidar's serial port.
1. Put the RPLIDAR on a cart or chair, roughly 0.15 m up (the robot's lidar height).
2. Start the script and wait for "Mapping".
3. Push it slowly round the room (walking pace or slower, gentle turns) and finish where you started.
4. Press Enter. It saves `room_map.yaml/.pgm` and turns the map into a Gazebo world with `make_world.py`.

RViz opens by itself (`room_map.rviz`). Every scan is recorded in `bag/`, so a bad map can be made again without the lidar (command in the script's header).

- **What the lidar map gives you:** accurate walls, door gaps and table/chair legs, all at the lidar's height.
- **What it does not give you:** table tops and furniture heights. Add those to a YAML by hand (`map: room_map.yaml`
  plus `tables:`), or the Gazebo world has walls and leg posts only.
- **People walking past** leave specks. Set `map_min_blob: 3` in the YAML to drop them; it also drops thin legs.

Gazebo test (`test_map_with_lidar.sh`): the lesson 4 robot is teleported round the placeholder tutorial room like a
pushed cart, and the script sees only `/scan`.
Results, 22 Dec 2026, in `results/room_world_2026-12-22/lidar_only_mapping.txt` and `slam_vs_true_overlay_x4.png`:
- **Accuracy:** median SLAM wall error 5 cm (one map cell), 95% under 16 cm. Every table and chair leg, the cabinet,
  the lectern, the bin and the door gap are in the right place.
- **Drift:** it grows along the loop. In the world made from the map, the far wall is 6.05 m away instead of 6.15 m
  (1.6%).
- **Missed walls:** only 81% of the true wall cells are found within 10 cm, mostly the walls' outer faces, which no
  lidar inside the room sees.
- **Verdict:** good enough for Nav2 tests in the room. For exact wall lengths, tape-measure them and use the YAML
  outline. On the real robot, wheel odometry and the EKF should do better than odometry that never moves.
- **Not tested:** the real lidar on a cart (5.5 Hz instead of the sim's 10 Hz, and real noise).

### What you need to understand (ROS 2, for the lecturer)
The script is a convenience. What it does is ROS 2 that you should be able to explain:
- **TF chain `map -> odom -> base_link -> laser`.** slam_toolbox publishes `map -> odom`. On the robot, the
  controller or EKF publishes `odom -> base_link` from the wheels. On a cart there are no wheels, so the script
  publishes a *static* `odom -> base_link` (odometry that never moves) and leaves all the motion to scan matching.
- **Why `minimum_travel_distance` / `minimum_travel_heading` go from 0.5 to 0.** slam_toolbox only adds a scan once
  odometry says the robot moved that far. With odometry that never moves, it would never add one. Instead,
  `minimum_time_interval: 0.2` adds a scan every 0.2 s. The scan matcher searches about ±0.25 m
  (`correlation_search_space_dimension: 0.5`) and ±20° (`coarse_search_angle_offset: 0.349`) around the last pose,
  which is why you must push slowly: 0.3 m/s is 6 cm per added scan.
- **Lifecycle nodes.** In Jazzy, slam_toolbox is a lifecycle (managed) node. It starts *unconfigured* and does nothing
  until it is configured and activated. Lesson 4's `online_async_launch.py` does that for you; the script uses
  `ros2 lifecycle set /slam_toolbox configure` and `activate`. Found the hard way: without it no map appeared
  (`map_saver` "Failed to spin map subscription").
- **Map files.** `map_saver_cli` writes a `.pgm` image (0 = wall, 254 = free, 205 = unknown) and a `.yaml` with
  `resolution` (m per pixel) and `origin` (map position of the bottom-left pixel). Nav2's `map_server` reads the same
  pair.

## 2. Making and checking the world
```bash
cd ~/Downloads/ROS2/claude_workspace/experiments/room_world
python3 make_world.py tutorial_room.yaml        # writes tutorial_room.sdf, tutorial_room_map.pgm/.yaml
EXPECT="0:1.03 90:inf -90:6.15" bash check_world.sh tutorial_room.sdf 4
```
`EXPECT` = direction in degrees (0 ahead, 90 left) : distance from the lidar in metres. Work the distances out
from your sketch: distance from the spawn point to the wall, minus half the wall thickness (0.05), minus the lidar's
0.12 m forward offset when looking ahead. `inf` = nothing within 12 m (e.g. through the door).

Open the `_map.pgm` in an image viewer. It is the lidar's view: walls and cabinets are solid, tables are four
leg dots. That is what slam_toolbox will draw too.

## 3. Using it in the lessons (Huy's edits)
1. Copy `tutorial_room.sdf` into `lessonN_ws/src/rmitbot_description/world/` (lessons 4, 5, 6), plus the mesh if you
   used one.
2. In `lessonN_ws/src/rmitbot_description/launch/gazebo.launch.py`, change `'ed3_room.sdf'` in the `world_path` line
   to `'tutorial_room.sdf'` and add a `[NOTE]` saying why.
3. Rebuild (a new file in `world/` is only installed by a build), then launch as usual.
4. **Lesson 4:** drive round with the keyboard and run SLAM. Save the map and compare it with `tutorial_room_map.pgm`.
5. **Lesson 5:** run Nav2 with either the SLAM map or `tutorial_room_map.yaml` (made from the measurements, no SLAM
   needed), and send goals: through the door, between the tables, to the whiteboard.

`check_world.sh` passed on the placeholder room on 22 Dec 2026, lesson 4 robot: 0° 1.036 m (expected 1.03), 90° inf
(the door), −90° 6.151 m (expected 6.15). Result in `results/room_world_2026-12-22/`.

## 4. What to watch for (report material)
- **Table tops are invisible to the 2D lidar.** Nav2 plans under a table if the legs leave room. Below the top the
  robot fits, but its tray and mast (above about 0.73 m) do not. Options:
  - **Keep-out zones:** draw the table outlines into the map (the `_map.pgm` made here, or an edited SLAM map), or
    use a Nav2 keepout filter.
  - **3D sensing:** the camera or a depth camera in a voxel layer.

  This also applies to hospital beds and over-bed tables.
- **Thin chair legs** at 2–3 cm are 1–2 beams at 1 m (A1M8 angular step about 1°), so they may be missed further away.
- **Doors:** 0.9 m door, 0.36 m robot. With Nav2's inflation radius the planner may refuse the gap: check
  `inflation_radius` and the footprint in `nav2_params.yaml` in the room world.
- Gazebo floor friction is one number (0.8): carpet vs vinyl slip is not modelled.

## 5. Later: a hospital environment
Use the same YAML format.
- **Layout:** a corridor (two long walls with door gaps), wards as rooms off it, a nurses' station.
- **Beds** (about 2.0 × 0.9 m) as `tables` with legs, not `boxes`, if the real beds have an open gap under them.
- **Fixed furniture:** trolleys, cabinets.

A real ward's sizes can be measured the same way (iPhone scan + tape). The current `ed3_room.sdf` (Duy) was made by
hand. Its YAML can be written from it so all worlds come from one tool.
