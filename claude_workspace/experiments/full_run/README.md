# The whole Thursday run without the robot (29 Dec 2026)
**What it is:** `rpi.launch.py full:=true` as on the Pi, only the ESP32 and the lidar driver are taken out. `pretend_world.py` plays the room, the wheels, the gyro, the lidar, three walking people, Harry's second ESP32 and the operator. No Gazebo, about 5 minutes.
```bash
python3 apply_steps.py      # types part A of the Thursday file into a copy, every find must fit exactly once
WS=copy/rmit_ros2_ws PEOPLE=3 SEED=1 bash run.sh OUT_DIR ROS_DOMAIN
```
More: `MAP_PEOPLE=1` (people walk while mapping), `ESP=0` (no second ESP32, tray typed by hand), `EXTRA` (a package that is unpacked, not installed).

**What is made worse on purpose:** wheels report 3 % too far and 4 % too much turning, gyro error 0.002 rad/s, 8 % of the lidar points missing, the lidar sees the robot's own mast, people are two legs (12 cm thick, 50 cm stride) because the lidar is 15 cm high.

| Run | Version | Result |
|---|---|---|
| no people, no second ESP32, seed 2 | old `decide.py` | Delivered, 93 s |
| 3 people, seed 1, three times | old `decide.py` | Blocked at the 1.2 m door. The old gap fault, and two mistakes of this test: people waited for ever, first facing the robot, then turning round to the same spot |
| 3 people, seeds 1 and 5 | gap fix, legs | **PASS, PASS.** 140 and 135 s, 4 and 5 cm off at the door, 1 cm off at the dock, nobody touched (closest 0.17 m), at most 0.66 m/s2 |
| 3 people, seeds 7 (people walk while mapping) and 11 (`ESP=0`) | people remembered for 2 s | PASS, PASS |
| 3 people, seeds 1 and 7 | tray slow | PASS, **FAIL**: a door post stayed "a person" (F66), 2 minutes beside the door |
| 3 people, seeds 1 and 13 | corrections of Gemini 11b, F66 still in | PASS, PASS. Way back 91 and 160 s. The second one was disturbed by a program of the failed run |
| 3 people, seeds 7, 13, 1, 21 | **F66 fixed** | **PASS, four times.** 128 to 268 s, 3 to 5 cm off at the door, at most 1 cm at the dock, nobody touched (closest 0.20 m), at most 0.63 m/s2 |
| 3 people, seed 30 | final code (second `Ctrl+C`, repeated lift stop) | **PASS.** 170 s, 5 cm off at the door, 0 cm at the dock, nobody touched (closest 0.13 m) |
| no people, seed 2 | final code, `Ctrl+C` twice by a script | Stops 0.04 s after the second one, as intended (the script prints FAIL, because it was not delivered) |

**Angle in the doorway (measured in the last four):** 3 to 31 deg off from parallel to the walls (middle of each pass), at most 33. See F67.

**What it cannot show:** wheel slip, bumps, the real lidar and its direction, the load of the Pi, how real people behave.
