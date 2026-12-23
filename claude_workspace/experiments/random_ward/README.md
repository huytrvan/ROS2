# Random hospital wards (23 Dec 2026)
```
bash run.sh hard 7                 # level and seed; 2 to 5 min, no windows. WINDOW=1 bash run.sh hard 7 shows Gazebo
NAV_PARAMS=my_nav2.yaml bash run.sh hard 7     # the same ward with other Nav2 settings
```
`DELIVER=ok bash run.sh hard 5` (or `ctrlc`, `trap`) runs `deliver.py` instead: PASS only if the robot ends at the dock. Needs that script in `lesson5_ws`.

The same level and seed always give the same ward, so a failure can be driven again. Result: `../../../logs/random_ward/hard_7/` (`summary.txt`, `path.png`).

| Level | Map | People | Blocked | Passes when |
|---|---|---|---|---|
| normal | known (AMCL) | none | nothing | every goal reached, nothing touched |
| hard | none, SLAM while driving | 2, at 0.5 to 1.1 m/s | a corridor, another way is open | goal reached the other way and back, nothing touched |
| impossible | none | 2 | the only door of the goal room | robot goes to look, then stops: by itself, or when called off after 3 min. Nothing touched |

- **The generator checks itself** (`make_ward.py`): normal and hard have a way wide enough for the robot, hard needs a detour of at least 4 m, impossible has no way.
- **One list of objects** (bed, cabinet, trolley, wheelchair, barrier, person), built from simple shapes. The lidar sees the shapes, the robot bumps into one plain box.
  A new object is one more entry in `OBJECTS`.
- **People** walk up and down one line and stop when the robot is right in front of them.
- **Not covered:** glass, doorsteps, things that hang above the lidar, people who walk into the robot from behind, lifts. A bigger building would not add these.

What you need to understand if asked: AMCL finds the robot on a saved map, SLAM makes the map while driving. `map -> odom` comes from AMCL in "normal" and from
slam_toolbox in the other two, never from both.
