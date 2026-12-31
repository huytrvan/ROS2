# Handover: first evening on the real robot, 30 December 2026

For a Claude that starts in the VM without the earlier chat. Written 31 December 2026. **Read this, then the last entries of `log.md`.** Trust the code over this file.

## 1. Where things stand

- Robot: mecanum base, Pi 5 (ROS 2 Jazzy), one ESP32 for the wheels, one for the lift, RPLIDAR. Code for it: `rmit_ros2_ws`.
- Test program on the Pi: `claude_workspace/experiments/robot_tests/day.py`, called as `~/t NAME`. `~/t` alone shows what has passed.
- **Passed on the robot:** `start`, `hand`. **Failed or stopped:** `order`, `lidar`. **Never run:** `directions`, `link`, `kill`, `lift`, `power`, all of `floor`, map, deliveries, `demo`.
- The motors were on for the first time at 21:26 with `~/t keys`. Huy switched the power off a few seconds later, so nobody knows from the recordings how it went.
- The Pi is at `4dd3ba5`. **`ec97edc` (`~/t keys` with one question only) and everything later is not on it yet:** `git -C ~/ROS2 pull` there.
- Recordings: `results/robot_2026-12-30/` (text and CSV). The bags (91 MB) are on the Pi in `~/results` and on Huy's laptop, not in this repo.

## 2. Problems that are still open

| # | Problem | Evidence | Cause | What to do |
|---|---|---|---|---|
| 1 | `order` fails: "wrong: FRONT RIGHT" twice, REAR RIGHT once | `1230_210817_order/log.txt`, `1230_211057_order/log.txt`. In the second run the front left wheel made one full turn (6.1 rad) in one go | **Fault of the test program.** `order()` in `day.py` says "about one turn" but goes on at 3 rad. The wait after it ends at the first moment below 0.1 rad/s, so the rest of the same turn counts for the next wheel | In `order()`: go on only when all wheels have stood still for about 1.5 s, and say "until it says right, then stop". Test: a pretend person who makes a whole turn (`spin` in `try_day.py` is shorter today, so it never showed this) |
| 2 | Front right wheel: sensor good? | 0.0 in both `order` runs, once for 40 s. But it counted in `1230_211310_hand` (in the bag, up to 1.4 rad/s) and at the motor start in `1230_212552_keys/1230_212553_drive.csv` (0.09 rad/s) | Probably good. Whether it was turned in the 40 s is not known. A loose plug is possible | Repeat `order` after repair 1. If it stays at 0.0 while it turns: motor power off, look at the plug. Its controller would then push to full power |
| 3 | `lidar`, FRONT: nearest thing 0.24 m at -151 deg | Bag of `1230_212159_lidar`: nearest thing 0.58 m until 21:22:20, 0.24 m at -151 deg from about 21:23:21 to 21:24:09, then gone | Something or somebody stood there. **Not a part of the robot** | Repeat with nobody within 1 m. No code change needed |
| 4 | **Closed.** Ends of the Pi without a shutdown: 20:36:05, 20:48:42, 21:26:43 | System log of the Pi. No low voltage in it | 20:48 and 21:26 were Huy, by hand (his answers). 20:36 was not asked, probably the change to the supply of the robot | Nothing to repair. `sudo poweroff` before the switch, else the last seconds are lost (problem 5) |
| 5 | Last seconds before a power cut are lost | `results.csv` ended with 400 zero bytes, `metadata.yaml` of the last bag is empty | The files were not on the card yet | Optional: `flush` and `os.fsync` after a result line in `Run.result()` |
| 6 | Automatic updates on in all five checks | `checks.txt` | Every start of the Pi switches them on again. The stop command was not run after the start at 20:52 | Ask Huy: switch them off for good on the Pi (`systemctl disable --now` with the same three names as `STOP_UPDATES`) |
| 7 | The wheel ESP32 answers after 10.2 s and 5.1 s | `1230_210726_start`, kernel messages `cp210x ttyUSB0/1: failed set request 0x12 status: -110`, six times, both ESP32 | Not known. ROS started every time | Watch. Compare with F59 in `findings/bugs_and_fixes.md`, try another cable |
| 8 | 5 V on the robot 4.90 to 4.96 V (official charger 5.10 to 5.14 V) | `pi.csv` of each run | Within 4.75 to 5.25 V, measured almost without motors | `~/t power` |

## 3. Solved that evening, do not search again

- Tests that drive stopped with `'TransformBroadcaster' object is not callable`: one name used twice in `Robot`, repaired in `1bc726a` before anybody ran it.
- USB names: `esp32` = socket `2-1`, `rplidar` = `4-2`, `esp_lift` = `4-1`. The names belong to the sockets.
- The two limit switches of the lift were swapped in the lift program. Now right, seen at 21:26: `lowered` at the bottom, `raised` at the top.
- "Lift is not working": the keyboard program of ROS only drives the wheels. The lift has its own serial cable (`f` up, `r` down, `s` stop, 115200).
- `~/t drive` refused on the floor: on purpose, see `SAFE` in `day.py`.
- The Pi was not reachable: it gets a new address at every start. After 21:26:43 it simply had no power.
- Wi-Fi drop at 19:05: `wifi_keep` connected again by itself after about 40 s (F101).

## 4. Work for this session, in this order

1. Repair problem 1 in `day.py`, with a test in `experiments/day_test/try_day.py` that fails before the repair.
2. Run one test of **each** group with the pretend robot after every change of `day.py`: `air`, `slow estop`, `map people`, `keys`. Reading is not enough, that is how the fault in section 3 got onto the Pi.
3. Problem 5 if Huy wants it. Problems 2, 3, 7 and 8 need the robot, 6 needs the Pi.
4. When Huy is at the robot: `git pull` on the Pi, then `~/t keys` if he only wants to drive (wheels in the air), else `~/t air`.

## 5. How to run the pretend robot in this VM

After a restart of the VM the link is gone, the folder stays:
```bash
ln -sfn /var/tmp/day /tmp/day
cd ~/Downloads/ROS2/claude_workspace/experiments
export WS=/tmp/day/wvL ESP32_BIN=/tmp/day/esp32_new EXTRA=/tmp/day/extra/opt/ros/jazzy WAIT=300
bash day_test/par.sh /tmp/day/NEW_NAME "air 61 0 air" "floor 62 2 slow estop" "keys 63 0 keys"
```
- Results: `/tmp/day/NEW_NAME/*/out.txt` (last line `END PASS` or `END FAIL`) and `screen_*.txt`.
- An entry is: name, ROS domain, what counts as passed already (0 nothing, 1 the air tests, 2 also `lift`), words for `~/t`.
- At most three entries at once. With more, ROS programs hang at their start (F86, only seen in the VM).
- `wvL` is a built copy of `rmit_ros2_ws` from 30 December. If the workspace has changed since, build a new copy and use that.
- The runs of 30 December were started from the laptop through copies (`exp37`), not from this clone. If something is missing, compare with `/var/tmp/day/exp37`.

## 6. Rules

- **Huy writes the ROS 2 code** (`rmit_ros2_ws`, lessons). Claude may change `claude_workspace/`. Never write text that Huy hands in.
- Ask Huy before pushing from this session. Only this repo, never Harry's. This repo is public: no passwords, addresses, Wi-Fi names or card numbers.
- `rmitbot_description/.../display.rviz` in this clone may have Huy's own changes: leave them.
- **When Huy asks for a control, give him the control,** with as few questions as possible. Put only what is needed for safety in front of it.
- Safety that stays: a hand on the red button whenever the motors have power. No driving on the floor before `order`, `directions` and `link` have passed, because it is not proven yet that the robot brakes by itself. At most 0.5 m/s2, never above 0.75. Never start motors from a distance.
- Write every result into `log.md`, new faults into `findings/bugs_and_fixes.md`. Have bigger changes reviewed blind by Gemini when Huy's laptop is available.

## 7. Ask Huy first

1. What did the wheels and the lift do after 21:26:37?
2. Was the front right wheel turned by hand at 21:09?
