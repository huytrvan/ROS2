# What should ExcelBot do when something fails? (23 Dec 2026, Huy's question)
Battery life and numbers: `battery_and_faults.md`. Lift and cable rules: `integration_risks.md`. ASM1 Table 3, scenario 3 is the promise: stop, say what is wrong, call the base station.

## One rule for every fault
Ask: **can the robot still drive safely?**
- **Red, stop at once and stay:** it cannot see (lidar), cannot steer (wheels, ESP32), does not know where it is, or the tray is not surely down. Show the fault, tell the base station.
- **Yellow, finish nothing new, go home:** it can drive, but the delivery cannot be done (badge reader, camera, lid, battery low, base station not reachable).
- **Never** drive with the tray up, never guess with a broken sensor, never start again by itself after a red fault: a person looks and presses "continue".

This does not break Huy's rule "always back to the dock". It goes home whenever it can do so safely. After a red fault a person has to help.

## The cases, most important first
| # | What happens | How does it know | What it does | State today |
|---|---|---|---|---|
| 1 | Pi, ROS or the cable stops | ESP32: no command for 0.2 s (ASM1 U6) | the **ESP32 itself** stops the wheels | **missing in the firmware** (F40), Harry |
| 2 | Lidar dead, covered or frozen | `health.py` | red | tested, below |
| 3 | A wheel blocked, a motor or an encoder dead | `health.py`: told to drive, does not turn; gyro and wheels disagree | red | tested, below |
| 4 | Gyro dead, stuck, wrong | `health.py` | red: map matching alone is not enough while turning | tested, below |
| 5 | Lost on the map | the place jumps by more than 0.5 m, or the lidar fits the map badly | stop, wait 5 s, turn once slowly; still lost = red | not built |
| 6 | **Slippery floor** | wheels and map matching disagree | nothing special: it brakes gently and the map matching corrects the place | tested, "Slippery floor" below |
| 7 | Pushed or carried away | gyro turns, wheels do not | stop, find the place again (5) | detection tested. Carried straight without turning: only the map matching can notice |
| 8 | Lift stuck, switch broken | no switch after 30 s, or both switches at once | motor off. Tray surely down = yellow, else red | `deliver.py` waits 40 s, then "Fault: lift" |
| 9 | Nobody comes, lid left open | 2 min without a badge; lid switch | tray stays up while the lid is open; home with the load | in `deliver.py` |
| 10 | **Wi-Fi or internet out** | base station gives no answer for 10 s | **carry on.** Everything needed to drive must run on the Pi. Report when the link is back. No new delivery without a link | works only if Nav2 and SLAM run on the Pi, not on the PC (lesson 10 splits them) |
| 11 | **Battery low** | today only: time since full (45 min) | finish the delivery, then home, no new one | no battery sensor. See below |
| 12 | **Battery empty / power gone** | cannot be reported any more: it is off | wheels lose drive, the tray stays up by itself (screw), the lid stays locked. The base station must notice the silence: 10 s without a sign of life = "robot lost at its last place" | sign of life missing |
| 13 | Voltage dip: Pi restarts by itself | the Pi's own flag: `vcgencmd get_throttled` | after a start: never drive by itself, first self-check (below) | free, no extra part |
| 14 | Pi too hot | `vcgencmd measure_temp`: 80 deg C = the Pi slows itself down | 75: no new delivery. 80: stop at a free place | free |
| 15 | Emergency stop pressed | `health.py` after 1.5 s: wheels do not follow. Faster: the e-stop sense pin of ASM1 | red: the goal is cancelled, so it does not drive off when the button is released | **the firmware does not read that pin.** Its motor control keeps pushing while the power is off, so the wheels may jump on release: reset the PID, Harry |
| 16 | Way blocked for good | Nav2 finds no path twice | wait 60 s, try again, home | in `deliver.py`, tested |

## Self-check before every delivery (ASM1: "a self-check before reuse"), about 10 s, at the dock
1. All sensors "ok" for 5 s while standing still. 2. Gyro average while still: below 0.01 rad/s. 3. The place on the map is less than 30 cm from the dock.
4. Tray down (switch). 5. Pi: no voltage flag, below 75 deg C. 6. Base station answers. One "no" = no delivery, and it says which one.

## How do we set the limits? Four questions for every sensor
1. **Does it still talk?** Limit = 3 to 4 normal gaps. Lidar: 0.14 s between two pictures, so 0.5 s. At 0.5 m/s that is 25 cm driven blind, so it may not be longer.
2. **Is the value possible?** Limit from physics, not from taste: Nav2 allows 0.5 m/s, so 0.75 m/s cannot be true.
3. **Is it stuck?** A real sensor always trembles a little. Exactly the same number again and again = frozen. This is the fault that a "does it still talk" check misses.
4. **Does it agree with the others?** The only way to catch a value that is possible but wrong. Wheels and gyro both measure turning, wheels and lidar both measure driving.

**Choosing the number:** (a) record healthy drives, the wilder the better; (b) take the worst value seen; (c) put the limit at 2 to 3 times that, but below the value where it becomes dangerous;
(d) it must last (0.1 to 1.5 s), because one bad message is normal; (e) test both ways: every fault built in must be found, and healthy drives must give **no** alarm. A robot that stops for nothing gets switched off by the staff.
If (b) and "dangerous" are too close together, that sensor cannot catch that fault: use question 4.

The numbers are in `experiments/health/health.py` (`LIMITS`), each with the healthy value beside it. **They come from Gazebo. On the real robot: record 5 drives, run `try_faults.py`, correct them.**

## Results: 14 faults built into a recorded hard delivery (6 min, `experiments/health/try_faults.py`)
**All 14 found, no false alarm in the healthy drive.** (Simulation, one drive: more in "still open".)

| Fault | Found after | By question |
|---|---|---|
| lidar dead / gyro dead / wheel cable out | 0.6 s | 1, silent |
| gyro says nan, encoder jumps | 0.1 s | 2, impossible |
| lidar motor stands still, same picture again | 0.5 s | 3, stuck |
| gyro stuck at one number | 1.0 s | 3 |
| cloth over the lidar, 60% of the beams gone | 1.2 s | 2 |
| wheels told to drive, stand still | 1.5 s | 4, command against wheels |
| gyro 0.6 rad/s wrong | 1.0 s | 4, gyro against wheels |
| pushed or carried while parked | 0.5 s | 4 |
| gyro drifts slowly (0.02 rad/s) | 4.4 s, only while parked | 4, wheels stand still but the gyro turns |
| one encoder dead | ENCODER | 4, front pair against rear pair |

The last two were missed at first. A tighter limit would have given false alarms, a better question found them.

## What it does then (`deliver.py`)
Cancel the drive and stand still, show `Stop: lidar: silent`. All fine again for 3 s within 30 s: carry on by itself (a loose message). Else `Fault: ..., needs help`, and it waits until somebody has looked and taps a badge. No messages from `health.py` for 1 s counts as a fault too.
LIVE

## Slippery floor (`experiments/slip/run.sh FRICTION`, simulation)
| Floor (friction) | stops from 0.5 m/s within | the wheels say |
|---|---|---|
| dry (1), wet vinyl (0.3), soap (0.1) | 25 to 26 cm | 25 cm |
| oil or ice (0.05) | **37 cm** | 25 cm |

- Our gentle limit (0.5 m/s2 braking) is why soap does not matter: braking needs a friction of about 0.07 (0.5 / 9.81, times 1.4 because the rollers stand at 45 deg). The 0.75 m/s2 hard limit needs 0.11.
- Below that it slides past the 30 cm of ASM1 DI6, and **the wheels do not notice**. Only the lidar does. So: no driving over a "wet floor" sign, and the staff mark spills as closed.
- Whole ward with an icy patch across the corridor: WETWARD
- The friction values for soap and vinyl are typical ones, not measured on our rollers. Real test: pull the braked robot with the spring scale on the wet floor; force / weight = friction.

## Battery without a battery sensor
- ASM1 promises "below 20% go home", but no part measures the battery, and the voltage of LiFePO4 is nearly flat until the end.
- **This week (no new parts):** count time since full: standing 17 W, driving 43 W (ASM1 Table 22), stop taking orders at 20% of 76.8 Wh. Write the counter to a file, so that a restart does not reset it.
- **Later:** a current sensor (e.g. INA226 on the battery line). The BMS cuts everything off without warning, so the counter must be on the careful side. Real value from test U25.
