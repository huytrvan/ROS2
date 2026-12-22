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
