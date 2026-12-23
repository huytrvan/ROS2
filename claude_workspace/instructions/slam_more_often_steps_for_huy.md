# SLAM: correct the position more often (23 Dec 2026)
Why: over a door strip the wheels slip, so the robot thinks it is up to 1 m from where it is. SLAM repairs that by comparing the lidar with the map, but only every 0.5 m.
Same wards with strips: 2 of 6 drives passed before, 5 of 6 after. Simulation only.

File: `lesson5_ws/src/rmitbot_mapping/config/slam.yaml`. After you, I copy it to lessons 4 and 6. Lessons 9 and 10 (Dr Vu's real-robot files) already use 0.0, 0.05 and 0.05, even more often.
| Find | Replace with |
|---|---|
| `minimum_time_interval: 0.5` | `minimum_time_interval: 0.2` |
| `minimum_travel_distance: 0.5` | `minimum_travel_distance: 0.15` |
| `minimum_travel_heading: 0.5` | `minimum_travel_heading: 0.2` |

Check: `bash test_ros2_packages.sh --lesson 5`, then `bash claude_workspace/experiments/random_ward/run.sh hard 3`. Ward 3 failed before.

**What you need to understand:** SLAM adds a new scan to the map only after the robot moved this far, turned this much, **and** waited this long. Smaller numbers = more corrections and more
processor work. `rmit_ros2_ws` has 0.05 already; that costs more, so look at its load on the Pi.
