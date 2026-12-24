# `map_with_lidar.sh` on the new VM, simulated lidar (24 Dec 2026)
Cart loop through `tutorial_room.sdf` (placeholder sizes), robot from lesson 5. Lined up with the true map by `experiments/room_world/compare_aligned.py`:
- `live.txt`: walls 2.9 cm off (median), 10.9 cm (95%), 81% of the true wall found within 10 cm. `room_map.pgm` is this map.
- `from_recording.txt`: the map made again from the recorded scans at 2.8x speed: 2.8 / 8.4 cm, 84%.
- 22 Dec map with the same comparison: 0.8 / 9.7 cm, 86%. Today the ward simulation ran beside the first part of the test, and the cart left before SLAM was ready.
- **Not done yet: the real lidar in the real tutorial room** (the lidar was not connected to this VM).
