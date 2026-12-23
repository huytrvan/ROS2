# Random hospital wards (23 Dec 2026)
```
bash run.sh hard 7                 # level (normal, hard, impossible, hospital) and seed; 2 to 5 min, no windows. WINDOW=1 bash run.sh hard 7 shows Gazebo
NAV_PARAMS=my_nav2.yaml bash run.sh hard 7     # the same ward with other Nav2 settings
```
## Whole delivery in the hospital ward (ASM1 Table 3)
`bash run.sh hospital_normal 1` makes the map, starts everything and runs `../delivery/deliver.py`: load, tray down, drive, tray up, badge, pick up, tray down, back to the dock. About 10 to 15 min, because Gazebo runs at 0.4 to 0.65 of real speed here.
The test plays the pharmacist, the nurse, the lid, the badge reader and the lift switches. Those five are **acted, not tested**.

| In front of the command | Does |
|---|---|
| `FILM=1` | makes `film.mp4` (one film at a time, two make Gazebo too slow) |
| `LESSON5_WS=a worse copy ROUGH=1 WORSE=1` | a deliberately worse robot: wheels 3% wrong, k 0.301, lidar 1 cm and 2 deg off, more noise, gyro drift, not exactly on the dock, racks 1.5 cm off, map made by that same robot |
| `WET=.05` | a 2 x 2 m wet place across the corridor with that friction |
| `FAULT=lidar,25,60` | 25 s after the start the lidar is silent for 60 s |
| `NURSE=0` | nobody comes to the room |
| `CHAT=1` | two people stand talking in a narrow place and do not move (F52) |
| `REC=1500` | records lidar, gyro, wheels, for `../amcl_replay` and `../health` |
| `SLAM_MAP=prefix` | uses a map made before, saves 2 min |
| `CONOPS=0` | only there and back, no tray |
| `LOCALIZER=amcl` | the old way, gets lost (F47) |

`nav2_hospital.yaml` = lesson 5's file plus four changes: whole map as planning area, 0.2 m/s sideways, turn into the driving direction, remember obstacles up to 10 m (F52).

`DELIVER=ok bash run.sh hard 5` (or `ctrlc`, `trap`) runs `deliver.py` instead: PASS only if the robot ends at the dock. Needs that script in `lesson5_ws`.

The same level and seed always give the same ward, so a failure can be driven again. Result: `../../../logs/random_ward/hard_7/` (`summary.txt`, `path.png`).

| Level | Map | People | Blocked | Passes when |
|---|---|---|---|---|
| normal | known (AMCL) | none | nothing | every goal reached, nothing touched |
| **hospital** | saved map (slam_toolbox, F48) with walls, beds, cabinets | 5: visitor through the way out, someone from the lift, nurse 1.3, slow patient 0.5, hurry 2.0 m/s | chairs, trolleys, a stretcher, a person on the floor stand left and right in turn | robot parked outside the room in the opposite corner, facing its door, and came back; nothing touched, never left the ward |
| hard | none, SLAM while driving | 2, at 0.5 to 1.1 m/s | a corridor, another way is open | goal reached the other way and back, nothing touched |
| impossible | none | 2 | the only door of the goal room | robot goes to look, then stops: by itself, or when called off after 3 min. Nothing touched |

- **The generator checks itself** (`make_ward.py`): normal and hard have a way wide enough for the robot, hard needs a detour of at least 4 m, impossible has no way.
- **One list of objects** (bed, cabinet, trolley, wheelchair, barrier, person), built from simple shapes. The lidar sees the shapes, the robot bumps into one plain box.
  A new object is one more entry in `OBJECTS`.
- **Bumps** (hard, impossible, hospital): a strip of 10 to 12.7 mm in every door, in hard and impossible also two cable covers across the corridors. The lidar cannot see them.
- **hospital_normal, hospital_hard, hospital_impossible** (`hospital.py`): 26 x 17 m, corridors 2.4 m. The same seed gives the same ward, a harder level only adds to it:
  | | People | Rack aisles | Also |
  |---|---|---|---|
  | normal | 5 walk | 0.7 m | nothing closed |
  | hard | 10 walk | 0.7 m | a strip in the pharmacy entrance, a cable cover across both corridors, a tall box falls on the way there and a flat one on the way back, repair work closes the top corridor (2 to 5 m shorter): turn back, go round |
  | impossible | 10 walk | 0.7 m | as hard, both corridors closed: give up room 9 and return to the dock. PASS = medicine fetched, gave up (or called off after 3 min), back at the dock |

  Left end: way out, lift, reception (gates stay shut), toilets (shut). Middle: store, nurse station with a gate to each corridor, staff room (door only from the station), store. 9 patient rooms.
  **Pharmacy** (as wide as two rooms): open entrance (stands for a door that opens over Wi-Fi). Right: window away from the lift, behind it the pharmacist's place with counters all round and one swing
  door, rack K behind it, the dock in the corner beside K. Left: upright racks A to G (4 places each, back to back, up to the doorway), H along the top wall (5), J along the whole bottom wall (12), K (2) = 47 places.
  **Main errand (as in ASM1):** the pharmacist fetches the medicine from the rack and loads the robot at its dock; 1 = parked outside room 9; 2 = the dock.
  **Backup test, `RACK=1`** (`ONLY=pharmacy` = only this part): the robot itself goes to the rack, for automatic pick-up later. The aisles are 0.52 m: the robot needs 0.53 m to turn, so it slides in sideways.
  Nav2 parks it in front of the aisle, `slide.py` does the rest with the lidar. The pharmacist hands over beside it. Needs `footprint` instead of `robot_radius` in the Nav2 file.
  **Film:** `FILM=1` makes `film.mp4` (from above, follows the robot, caption, 4x speed; `FAST=8` for another speed). Needs a graphics card.
  Aisles 0.7 m: Nav2 sees the robot as a circle of 0.6 m on a 5 cm grid, so this is the tightest that always leaves a free cell (1 or 2, checked). It makes sliding sideways the easiest move, but does not force it.
  J: from the dock or down an aisle and round an L-corner, facing the same way = a chance to slide sideways. C to F: stand sideways in the aisle. How the robot moves is up to Nav2; the test prints the metres driven sideways.
  **No-go:** outside, lift, all rooms, toilets, stores, nurse station, staff room, reception, the pharmacist's place. Their doors are drawn shut on the robot's map; driving in = FAIL.
  **Only drawn, not simulated** (faded in the picture): everything in shut rooms, toilets, stores and the staff room, staff behind counters: 31 of about 116 things. Doors that stay shut are fixed boards.
  **Corridors:** never things on both sides at the same place; at least 1.3 m stays free (at the bed with a patient). A bed and a repair spot instead of a person on the floor.
  **People never step aside for the robot**, they only pause when it is less than 0.9 m away and ahead. The robot must go round them; touching one = FAIL. They go round things and each other.
  **Doors:** station gates, staff room and room 6 open for the nurse; 4 rooms open by themselves; the rest is shut.
  **AprilTags** (36h11): 13 cm black square on both sides of every door except toilets and gates, at a random height of 0.6 to 1.05 m: rooms 1 to 9 = 1 to 9, pharmacy 10, staff room 11, stores 12 and 13,
  way out 14, lift 15; the pharmacy's hangs next to its entrance. 5 cm at every rack place, 1.2 m high: A1 = 21, A2 = 22, B1 = 31 ... J12 = 112. **Not read by a robot yet:** these drives use lesson 5's robot without camera; the tag test needs
  lesson 6's robot and `tag.ids` / `tag.sizes` in `apriltag_params.yaml`. `DROPS=0`, `BUMPS=0`, `AISLE=0.8` change one thing.
  `BUMPS=0` leaves the strips out, `SHUT=0` leaves the ways out open on the map.
  Sizes and walking speeds are our choice; the slow patient is near the 0.53 m/s measured for older inpatients. Rows of chairs are straight, 10 cm from the wall.
- Normal, hard and impossible still drive into rooms: harder driving than ASM1 asks for (it puts entering patient rooms out of scope).
- **Not covered:** glass, things that hang above the lidar, people who walk into the robot from behind, taking a lift, darkness, power cuts (see `../../methods/battery_and_faults.md`).

What you need to understand if asked: SLAM makes the map while driving. On a saved map either AMCL ("normal") or slam_toolbox in localization mode ("hospital") finds the robot. `map -> odom` comes from exactly one of them, never from both.
