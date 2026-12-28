# From the code to a ready Pi: 28 Dec 2026, 23:39 to 29 Dec, 02:29

Facts, commands and results for the final report. **This is evidence, not report text.** Huy writes the report himself.
Times are local (UTC+7). Logins, addresses and Wi-Fi names are left out on purpose, this repository is public.
Why each code edit was made: `../../instructions/today_28dec_robot_code_for_huy.md`. What happened before: `../../log.md`.

## 1. State at the end

| Item | State |
|---|---|
| ROS 2 code | `huytrvan/ROS2`, `main`, `d6c1969`, also on the Pi |
| ESP32 firmware | Harry's `main`, `af43bb9` (our `a869d6c` + his pin change `c503eb2`). On the spare ESP32: flashed and verified here. On Harry's board: confirmed by Huy, 29 Dec |
| Pi 5 (4 GB, Rev 1.0) | Ubuntu 24.04.5, kernel 6.8.0-1068-raspi, ROS 2 Jazzy, workspace built as Release |
| Robot | **Not driven, no motor had power.** ROS runs on the Pi with a spare ESP32 that has nothing connected to it |

## 2. What runs where

| Machine | Job |
|---|---|
| Windows laptop | Editing, Git, hotspot for the Pi, SSH to both others |
| Ubuntu VM `huy-vm` (i5-12500H, 8 cores given, 7.7 GiB) | Building, tests against a pretend ESP32, RViz |
| Raspberry Pi 5 | Only what the robot needs |
| ESP32 | Wheel speed control, IMU, braking when the Pi goes silent |

Command chain: keyboard, Xbox pad or Nav2 -> `twist_mux` -> `accel_limit` -> `mecanum_drive_controller` -> `rmitbot_interface` -> USB -> ESP32.

## 3. Timeline

| Time | What | Result |
|---|---|---|
| 28 Dec 22:23 | Commits `d38a921` (ROS 2) and `a869d6c` (firmware) | Pushed |
| 23:14 | Harry merges the firmware with his own pin change | `af43bb9` |
| 23:39 to 23:45 | SSH from the laptop to the VM with a key | Works |
| 23:45 | C2, build in the VM | 8 packages, 7.1 s |
| 23:46 | C3, code against the pretend ESP32 | **All 7 cases fail**, see 5.1 |
| 23:57 | C3 again | Fails again, see 5.2 |
| 23:58 | C3 again | **27 of 27 checks ok** |
| 23:59 | Firmware compiled for a real ESP32 | OK, 733 s the first time (tool download), 8.6 s later |
| 23:59 | C4, limiter | 50 messages a second |
| 29 Dec 00:00 | Rehearsal of the robot tests | No FAIL |
| 00:10 | Pi joins the laptop's hotspot | Reached over SSH |
| 00:18 | C3 and compile with Harry's merged `main` | 27 of 27 ok, compiles |
| 00:42 | E0: launch files for Pi and PC, `bfe76ca` | Pushed |
| 00:46 | Pi disappears from the network | See 5.5 |
| 00:49 | Pi back after its power was switched off and on | |
| 00:52 to 01:03 | E1 and E2: download, install, build on the Pi | `Ready`, 5 of 5 checks ok |
| before 01:20 | Spare ESP32 flashed and tested on the laptop, then moved to the Pi | Section 10 |
| 01:20 to 01:25 | First test on the Pi: no readable line. After opening the port again it works. First start of `rpi.launch.py` | Fault found, ROS starts |
| 01:26 to 01:30 | Unplugged and plugged in by hand, 5 times | Unreadable 5 of 5 |
| 01:31 to 01:46 | Ways to open the port compared, old and new C++ code compared, ROS with the old code | Section 11 |
| about 01:55 to 02:20 | Huy types the fix, compiler and Gemini check it, late and missing ESP32 tested in the VM | 3 typing errors, 1 improvement |
| 02:19 to 02:24 | Huy's code on the Pi, healthy link and 5 software reconnects | 6 of 6 starts good |
| 02:29 | Pi updated to `d6c1969`, cable pulled by hand, `robot` started | Good |

## 4. Results with numbers

**C3, pretend ESP32 running the real firmware source** (`raw/c3_harry_main_af43bb9.txt`):

| Checked | Result |
|---|---|
| Wheel order | Each wheel turned alone shows up under its own name, positive |
| Forward, left, backward 1.50 m | `/odom` 1.50 to 1.51 m |
| Turn on the spot 171 deg | `/odom` 172 deg |
| `/joint_states`, `/odom`, `/imu` | 100 a second each |
| One damaged line (letters, or too short) | Program stays alive, wheels keep their speed |
| ESP32 silent, or stops in the middle of a line | `/odom` 0.00 m/s, wheels 0.0 rad/s, and it works again afterwards |
| Cable pulled | ROS reports an error |
| ROS crashes while driving | Wheels stop, braking 0.5 m/s2 (hard limit 0.75) |

(Distances and angles are from the 23:58 run.)

**Link lost, `link_lost.py`** (CSV files in `raw/`):

| Speed | ESP32 notices after | Wheels still after | Braking |
|---|---|---|---|
| 0.1 m/s | 0.20 s | 0.8 s | Not judged at this speed |
| 0.5 m/s | 0.20 s | 1.6 s | About 0.50 m/s2, all four wheels |

**Full drive through `twist_mux` and `accel_limit`**, 26 s: forward, reversal, sideways, diagonal, turn, curve, then silence.
Highest speed sent 0.50 m/s, hardest push 0.50 m/s2, largest sudden step 0.00 m/s, 50 commands a second. Wheels within 0.1% of the wanted speed.
This drive used the launch file from **before** E0. Its CSV was overwritten by the next rehearsal, only the printed verdict is left. The numbers above are from it. `raw/rehearsal_drive.sh` repeats it.

**Pi after the install:** 21 GB of 29 GB free, 349 MiB of 3983 MiB memory used with ROS off, 52 C shortly after the build, build time 15.2 s, folder `~/ROS2` 117 MB with the build.
Versions: controller manager 4.50.0, mecanum controller 4.43.1, robot_localization 3.8.4, twist_mux 4.5.0, chrony 4.5.

## 5. Problems and how they were solved

| # | Symptom | Cause | Solution | Proven by |
|---|---|---|---|---|
| 5.1 | C3: controllers never start, `Waiting for data on 'robot_description'` | The **test** started only the controller. In `rmit_ros2_ws` the robot model has its own launch file | `link_check.py` starts `rsp.launch.py` too | Next run gets the model |
| 5.2 | C3: `Something went wrong while interacting with port /dev/ttyUSB0` | The new program in the test did not get the port of the pretend ESP32 | Same environment for both programs | 27 of 27 ok |
| 5.3 | `link_lost.py` says ROS is still running, but it is not | Two copies started at the same moment, probably each saw the other's search command | Start them 4 s apart | Both ran |
| 5.4 | SSH to the VM: `Connection refused`, then `chmod: cannot access` | `127.0.0.1` is the laptop itself. Then a typing error in the path | Address of the VM from VMware's list, permission set again | Login without password |
| 5.5 | Pi leaves the hotspot after 36 minutes, SSH `Connection reset` | **Not proven.** Its log stops at 00:45:42 without an error. It did not restart by itself: the only new start is 00:49:30. So it lost the Wi-Fi or froze. The hotspot stayed on. Clues: Wi-Fi power saving was on, an SD card clean-up (`fstrim`) had just ended | Power saving off (until the next restart), install inside `tmux`, hotspot on 2.4 GHz | Install went through. Signal afterwards -31 dBm, so distance is unlikely |
| 5.6 | Harry's phone, the Pi's only Wi-Fi, was not there | | The laptop's hotspot with the same name and password | Pi joined by itself |
| 5.7 | First version of `rpi.launch.py`: package `rmit_localization`, and `twistmux` not in the list | Typing error, and creating a launch part does not start it | Corrected by Huy. The check in `setup_pi.sh` would have missed the second one, now it does not | Check says BAD before, ok after |
| 5.8 | Folder `pi_budget` is missing on the Pi | Typing error in the E1 command (`experiements`) | `git -C ~/ROS2 sparse-checkout add claude_workspace/experiments/pi_budget` | Folder is there, 01:07 |
| 5.9 | After a start the Pi thinks it is 6 Dec, until it has internet | The clock does not keep the time without power | Wait for `System clock synchronized: yes` before ROS starts | Seen in its log |

## 6. Decisions

| Decision | Reason | Assumption |
|---|---|---|
| Braking and the limiter run on the Pi, not on the PC | Lost Wi-Fi must not matter for braking | The Pi itself keeps running. If not, the ESP32 brakes |
| No separate repository for the Pi | A sparse clone downloads only the robot code, and there is one home for it | The Pi can reach GitHub |
| Release build, no RViz or Gazebo started on the Pi | The Pi only runs what the robot needs | The gain is not measured |
| ROS workspace goes into Harry's repository after the first drive | Else two copies must be kept equal while bugs are fixed | |

## 7. Commands to repeat it

VM:
```bash
cd ~/Downloads/ROS2 && git pull && bash run_colcon.bash --lesson rmit
```
```bash
cd ~/Downloads/ROS2 && WS=$PWD/rmit_ros2_ws CASES="drive letters short half silent unplug crash" bash claude_workspace/experiments/virtual_esp32/run.sh "$HOME/Downloads/Team-KISS-ED3/DC Motor Control" logs/virtual_esp32_rmit
```
Pi:
```bash
tmux new -A -s setup
```
```bash
sudo apt update && sudo apt install -y iw && sudo iw dev wlan0 set power_save off
```
```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/huytrvan/ROS2.git ~/ROS2 && git -C ~/ROS2 sparse-checkout set rmit_ros2_ws/src claude_workspace/experiments/pi_budget claude_workspace/experiments/robot_tests
```
```bash
bash ~/ROS2/setup_pi.sh
```
`setup_pi.sh` found 4 programs missing: `robot_localization`, `twist_mux`, `twist_stamper`, `teleop_twist_keyboard`.

## 8. Not proven yet

- Pins and turning directions of the real wheels (test F1). A pretend ESP32 cannot check them.
- Everything on the real robot: F1 to F8. The new `rpi.launch.py` was first started at 01:25, with a bare ESP32, see section 11.
- Load of the Pi while driving (F6), and whether the Wi-Fi now stays connected.

- Whether the unreadable USB data also appears with Harry's board, and when Pi and ESP32 are switched on together. Its cause.
- Whether Harry's board needs more than 2 s before its first line, because its IMU starts first.

## 9. Who did what (for the AI declaration)

- **Huy:** edited the ROS 2 code and the firmware from written instructions, corrected E0 after the review, set up SSH, the hotspot and the Pi. Typed the fix for the serial link (E4b) from code that Claude had written and tested, added his own comments, corrected 3 typing errors after the review, did the plugging and all steps with administrator rights.
- **Harry:** his firmware, pins, merge, first installation of the Pi.
- **Claude:** instructions, reviews, `setup_pi.sh`, the test scripts, ran C1 to C4 and the rehearsal, read the logs, wrote this record. Flashed the spare ESP32, found the USB fault, wrote and tested the code of the fix.
- **Gemini:** reviewed the plan, the typed code and the comments before this evening. In this record: checked the fix for the serial link in two blind chats. It found the same 3 typing errors and proposed to set `last_run_` after the loop, which was taken over. Two of its statements about ROS were wrong, shown by tests (section 11).

## 10. After 01:03: spare ESP32 on the desk

The wheel ESP32 is soldered to its board and was not there. A spare one took its place: **nothing on its pins, no IMU, no encoders, no motors.**

| Item | Result |
|---|---|
| Spare | ESP32-D0WD-V3, 4 MB flash, USB chip CP2102 (10c4:ea60), USB serial number `0001` |
| Firmware | Harry's `main`, `af43bb9`, built in the VM, flashed from the laptop with `esptool` 5.4.0, all parts verified |
| Messages, 5 s | 50 complete lines (10 a second), longest gap 0.104 s, no damaged line |
| Speeds without encoders | 0.00 rad/s on all four, so the open pins gave no false counts |
| Pi goes silent, 10 times (`bench_link.py`) | `!LINK_LOST` after 0.212 to 0.223 s, mean 0.215 s. Wanted 0.2 s |

The time includes the way through USB and the laptop. Raw output: `raw/bench_link_laptop.txt`. This is the first run of the firmware on a **real ESP32** instead of the pretend one.
It proves the messages and the 0.2 s check. It does not prove pins, encoders, IMU or braking of real wheels.

**Decision, name of the ESP32 on the Pi:** by USB socket (`KERNELS=="2-1"`), not by chip. Reason: Harry's board and the spare both report serial number `0001`, so the chip numbers cannot tell two boards apart. Assumption: the wheel ESP32 always stays in this socket.

**Decision, start command on the Pi:** the alias `robot` runs `chronyc waitsync 60 0.1 0 1` before the launch file. Reason: after a start the clock jumped by 1 943 495 s (22 days) about 16 s later, and a jump while driving makes the odometry jump. Tested on the Pi: goes on when the clock is right, stops when it is not.

## 11. After 01:20: ESP32 on the Pi, first start of ROS (bare ESP32, no motors)

**First start of `rpi.launch.py` on the Pi, 01:25** (`raw/first_start_pi.txt`, `.csv`, `_launch.log`):

| Checked | Result |
|---|---|
| Controllers | 3 of 3 active |
| Commands from the limiter | 50 a second, at most 0.50 m/s, hardest push 0.50 m/s2, no sudden step |
| Slow control loops (overruns) | 0 |
| ESP32 notices silence, 10 times | 0.212 to 0.215 s, mean 0.213 s |
| Load of the Pi | Processor 12%, memory 16%, 54 C (limit 80%). Lidar, SLAM, camera and Nav2 are not in it. The recorder of the test alone is 5.8 of the 12% |

**Fault found: after plugging in, the Pi gets unreadable data from the ESP32.**

| Test | Result | File in `raw/` |
|---|---|---|
| Unplugged and plugged in by hand, 5 times | Unreadable 5 of 5. Resetting the ESP32 did not help | `usb_1_replug_by_hand.txt` |
| Software replug, port opened once (Python) | Readable 0 of 3 | `usb_2_ways_to_open.txt` |
| ... without touching the reset lines | 0 of 3 | same |
| ... modem program of Ubuntu paused | 1 of 3 | same |
| ... opened at another speed first | 2 of 3 | same |
| ... opened, closed, opened again | 3 of 3 | same |
| C++ code as in `d38a921` (opens once) | **0 of 4** | `usb_3_old_and_new_code.txt` |
| C++ code that checks and opens again | **10 of 10**, 9 times at the second attempt, about 7 to 8 s | same |
| ROS with the old code after a replug | Says `Hardware started`, but the control loop hangs 0.1 to 0.2 s again and again, for the whole 22 s. `/joint_states` 45 instead of 100 a second | `usb_4_ros_old_code.txt` |
| ROS with the old code, started a second time | Same fault. So opening again once is not always enough, the code must **check** | same |

- **Cause:** not proven. The same board and firmware worked on the laptop, the garbled text includes the ESP32's own start-up message, and data came faster than 115200 baud allows. So it is most likely the USB chip (CP2102) or its Linux driver, not our firmware. The Pi's log also shows `cp210x: failed set request 0x12 status: -110`, and closing the port then takes 5 s.
- **Fix:** after opening, wait for one readable line. If none comes in about 2 s, close and open again, at most 5 times. If it still fails, ROS stops with an error instead of saying that the hardware is ready. The fix does not depend on the cause. It also catches a dead ESP32 or wrong firmware.
- **Only tested with the spare board.** Harry's board has the same USB chip type and serial number, but was not tested.
- The test scripts `link_lost.py` and `bench_link.py` got the same check.
- **Who:** Claude found and measured it, Huy plugged, ran the tests with administrator rights, and types the fix into the ROS code.

**Second opinion and further tests, about 01:55 to 02:20.** Two blind Gemini chats (it saw no solution of Claude in the second one). It also proposed: open, check for a readable line, try again up to 5 times.

Tests in the VM with a pretend ESP32, Huy's code with its three typing errors corrected, 5 s added to every close as on the Pi (`raw/usb_5_start_cases.txt`, `raw/start_*`):

| Case | Result |
|---|---|
| ESP32 answers at once | Controllers start |
| ESP32 never answers | After 30 s: `No readable data from the ESP32`, and `ros2_control_node` ends. The other programs of the launch file keep running |
| ESP32 answers late, start takes 14 s | All 3 controllers still start. They wait, they do not give up |
| Same, wheels turning at 2 rad/s during the start | Wheel position jumps by 28.5 rad (1.4 m of false travel), because `last_run_` was set before the loop |
| Same, `last_run_` set after the loop | 0.2 rad, no jump |

| Gemini's point | Decision |
|---|---|
| Set `last_run_` after the loop | Accepted, proven by the test |
| ROS keeps running after the failure, controllers give up after 10 s | Wrong for this version (ros2_control 4.50.0), see the tests and `controller_manager.cpp` line 930 |
| Check all 14 numbers at the start | Not taken. Garbage never passed the simple check in 10 replugs, and `read()` checks every line fully |
| Open at 9600 first | Not taken. 2 of 3 in the test, checking and opening again gave 10 of 10 |

**Test mistakes by Claude, not faults of the robot code:** `rsp.launch.py` was missing at first. The pretend port kept LibSerial's lock (`TIOCEXCL`), so a second opening failed. Four starts at the same time blocked each other, because the controller starters share one lock per computer.

**Still open:** whether the real board needs more than 2 s before its first line (its IMU starts then), and the same fault on Harry's board.

**Huy's finished code (E4b), 02:19 to 02:24.** Compiled without errors in the VM and on the Pi. The Pi used a temporary build next to the installed one. VM cases again with this code: normal, late (14 s) and missing ESP32 behave as above, no jump (`raw/usb_7_huys_code_vm.txt`).

Real ROS start (`rpi.launch.py`) on the Pi with the spare ESP32 (`raw/usb_6_ros_new_code.txt`):

| Start | Port ready after | Controllers | `/joint_states` | Slow loops |
|---|---|---|---|---|
| Healthy link | 0.11 s | 3 of 3 | 100.1 a second | 0 |
| After reconnect 1 | 7.34 s | 3 of 3 | 100.0 | 0 |
| After reconnect 2 | 7.56 s | 3 of 3 | 100.0 | 0 |
| After reconnect 3 | 7.40 s | 3 of 3 | 100.0 | 0 |
| After reconnect 4 | 0.10 s (no fault this time) | 3 of 3 | 100.0 | 0 |
| After reconnect 5 | 7.36 s | 3 of 3 | 100.0 | 0 |

Compare the old code: 2 of 2 starts with the fault, 45 and 50 messages a second, 43 and 44 lines with overrun warnings. These five reconnects were done by software. Not tested: a cold power-on of Pi and ESP32 together, and the real board.

**Installed version, 02:29.** Pi updated to `d6c1969` with `git pull` and `setup_pi.sh`. Huy pulled the USB cable by hand, plugged it in again and started `robot`: port ready after 7.48 s, 3 of 3 controllers active, `/joint_states` 100.0 and `/odometry/filtered` 30.0 a second, no slow loops, no errors. Part E is done for the first drive, except E7 (camera, lidar, Nav2 settings, later). Log: `raw/usb_8_installed_version_launch.log`.
