# The test commands after the changes of 30 Dec 2026, run without the robot
**Tests of the test program, not results of the robot.** VM, pretend robot (`experiments/day_test`, what is pretended and what is real: `../day_test_2026-12-29/README.md`). One line per test, written by `day.py` itself. Lines "written by par.sh" are no tests: they only allow the floor and room tests to start.

| File | What | Result |
|---|---|---|
| `air.csv` | `~/t air`, all six | all PASS |
| `floor.csv` | `~/t floor`, all ten | no FAIL, three LOOK (below) |
| `room part 1 (stopped at people).csv` | `~/t room` | lidar, map, lift, empty PASS. Stopped by Claude in `people`: the pretend person stood still for good (F83) |
| `kill twice.csv` | `Ctrl+C` in `kill`, then `kill` again | first STOPPED, second PASS |
| `deliver_killed.csv` | `deliver.py` killed at 0.5 m/s | robot still after 0.56 m and stays there |
| `two quick ctrl c, before the last fix.csv` | emergency stop, two `Ctrl+C` 0.15 s apart, button released after 20 s | robot did not move after the release. `deliver.py` itself had crashed (F82) |
| `two quick ctrl c, after the last fix.csv` | the same | `Stopped by hand` |
| `dead lift switch.csv` | top switch dead | `lift` FAIL, motor off after 12 s. Delivery with the tray moved by a person: PASS, 117 s |

- LOOK `forward 1`, `side 3`: gaps of 0.32 and 0.26 s in the recording. Up to four robots shared one VM (load above 20 on 8 cores).
- LOOK `square 1_left`: the wheels were 1 cm wrong, wheels and gyro together 3 cm.
- Same overload in `dead lift switch`: "Cannot reach the dock: trying again". Nav2 gave up because positions came 30 to 160 ms late, `deliver.py` tried again and arrived. Whether the Pi 5 is fast enough is a question for Thursday (`Pi load` in every line).
- Programs: the files in this commit. `air` and `floor` ran before the last changes of `deliver.py`, which those tests do not use.

## Afternoon, 12:13 to 12:48: after the last check by Gemini (F91)
Files `afternoon n13.csv` to `n22.csv`, one per run, same setup. Every test of the evening passed at least once with the final programs, except the ones a person does by hand.

| File | What | Result |
|---|---|---|
| n13, n14 | air and floor | all PASS, but `side 1` LOOK (recording gap), `square 2` STOPPED `no wheel speeds any more` (not seen again), `square 4` LOOK (2 and 1 cm wrong) |
| n15, n19 | lift, power, emergency stop, tray | all PASS, 5 of 5 stops both times |
| n16 | room | lidar and map PASS, people STOPPED: `panel.py` said nothing (F86) |
| n17 | air | six PASS, then the start for `power` got no data (F86), repeated in n19 |
| n18 | emergency stop on the way, then two quick `Ctrl+C`, button released after 20 s | STOPPED as wanted. The robot did not move after the release |
| n20 | room, then an extra delivery | map LOOK (one jump of 26 cm, 5 cm off at the end), people 2 of 2 PASS |
| n21 | floor, beside another robot on the same VM | LOOK: gaps of 0.24 s in the recording, and the pretend person did not understand the new tape question (fault of `try_day.py`, corrected) |
| n22 | the same alone on the VM | 7 of 7 PASS, no gaps |
| n25 | emergency stop, forward, side, turn, tray, now with the check of the direction | all passed at least once, 3 single drives and the turn LOOK only because of recording gaps (two robots on one VM). No drive in a wrong direction |
| `hallway A.csv`, `C.csv` | map and two deliveries, `vy_max` 0.1 against 0.03 (F93) | all PASS, nose 10 deg against 3 deg off |
| `person in the dock e3.csv` | somebody steps into the dock when the robot is 1.6 m away, 40 s long (F94) | PASS: stops in front, goes 0.6 m out, looks, docks when it is free. 167 s in all, not touched, 7 cm off in the dock |

- `~/t off` proven at 12:39: 1011 old files in shared memory and one stuck lock before, 3 files and no lock after, 10 of 10 small programs start (F86).

## 16:25 to 18:10: tray on the approach, shadow of the mast (F100), and the files as Huy typed them
Same setup, pretend robot in the VM. `FAULT` names are in `experiments/day_test/README.md`.

| Files | Version | Result |
|---|---|---|
| `early lift x2` | first run of `early` | map, people, tray, 3 x early PASS |
| `after round 36, x3` a, taken, door | 1st fix of F100 | all PASS, but Gemini 37 showed that 4 s of memory are not enough |
| no file | 2nd fix (stand completely still) | dropped: it could stand still for ever in a corridor (Gemini 38). `people` and `box` with the walking person failed because of a fault in the test |
| `third fix, x6` all, behind, follows | 3rd fix (only backwards is forbidden) | all PASS |
| `last version, x7` all, follows, both | final `decide.py`, `deliver.py` | 6 of 7 deliveries PASS. **`box` in `both` FAIL: touched at about 0.1 m/s**, the person walked in the turning shadow and was seen for about 0.5 s. A limit of the lidar, so: nobody within 1 m of the dock |
| `typed part A, x8` room | **the files as Huy typed them**, Release build as on the Pi | map, people, box PASS |
| `typed part A, x8` floor | the same | END PASS. LOOK three times for a recording gap of about 0.25 s, once because wheels and gyro were both 2 cm off in the square |
| `typed part A, x8` air | the same | `link` FAIL: 1.1 s until all wheels stand, 0.9 s allowed. One wheel said 0.15 rad/s in one line (limit: below 0.15). ROS is off in this test, so not the typed files |
| `link` alone, 15 times | the same test program and pretend ESP32 | 15 of 15 PASS, 0.7 to 0.9 s. **The limit is close at 0.1 m/s: one encoder step more is a FAIL.** On the real robot: repeat once, then look at the curve |
