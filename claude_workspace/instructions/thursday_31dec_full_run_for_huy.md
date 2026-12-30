# The test with the robot: map, SLAM and one delivery with people

**Moved to tonight, Wed 30 Dec 2026** (Huy, 30 Dec 12:04). The file keeps its name so that links to it still work.

| Part | What | Who, where | When |
|---|---|---|---|
| **A** | Type the code, 13 steps: **`tonight_30dec_edits_for_huy.md`** | Huy, laptop | Wed 30 Dec, before the evening |
| **B** | Get the Pi and the material ready, 8 steps. **B2: build the emergency stop and the main switch** | Huy, laptop and Pi. B2 with Harry or Ben | Wed 30 Dec |
| **C** | **The day with the robot** | All four, print this part | **Wed 30 Dec, evening** |
| D | Why each step of part A, for Dr Vu | Huy | Before Dr Vu asks |
| E | Save the work on the school PC | Huy | Mon 4 Jan |

Do every step in order. If you do not see what the step says, stop and ask Claude.

---

# A. Code (laptop)

**Moved:** `tonight_30dec_edits_for_huy.md`, all 13 steps and the check. That is the only place now.

---

# B. Get ready (Wed 30 Dec)

Steps 1 and 2 change files on the laptop, so they come before the Pi gets the code.

- [ ] **1. Webcam lens** (only for the test `camera`, almost the last one of the day: can wait. 30 min, in the Ubuntu VM, webcam connected to the VM). Without it every tag distance is about 1.5 times too long. In the VM terminal, in the folder `claude_workspace/experiments/webcam_check`:
   ```bash
   python3 webcam_check.py board
   ```
   Print the PDF at 100%, tape it flat on something stiff. Measure 5 squares with a ruler, divide by 5. For 25 mm:
   ```bash
   python3 webcam_check.py calib --square 0.025
   ```
   Show the board near, far, tilted, and in every corner of the picture. **You see** `GOOD: all five checks passed`. If it says `CHECK`, do what the line says and repeat. The result is `webcam_calibration.yaml` in `logs/webcam/<date>/`. Copy its whole text over the whole text of `rmitbot_vision/config/ostwebcam.yaml` on the laptop.
- [ ] **2. Dock tag** (only for `camera`, can wait). Print tag 36h11 number **16**. Measure the side of the black square with a ruler. Not 12.96 cm? Write your value in metres behind `size:` in `rmitbot_vision/config/apriltag_params.yaml`.
- [ ] **3. Power line, rights and code: part B of `tonight_30dec_edits_for_huy.md`.** For the code, let Claude commit and push first. Then on the Pi, with internet:
   ```bash
   cd ~/ROS2 && git pull && bash setup_pi.sh full
   ```
   **You see** `Ready` at the end. Then log out (`exit`) and in again.
- [ ] **4. USB names, once.** On the Pi, with the wheel ESP32 in its own socket. The program tells you what to plug in and out:
   ```bash
   bash ~/ROS2/claude_workspace/experiments/robot_tests/usb_names.sh
   ```
   **You see** `ok` for `/dev/esp32` and `/dev/rplidar`, and for `/dev/esp_lift` if the lift ESP32 is on USB. Put tape with the name on each socket. From now on every device stays in its socket.
- [ ] **5. Camera number** (only for `camera`, can wait). Webcam in the Pi, then:
   ```bash
   v4l2-ctl --list-devices
   ```
   Look at the first `/dev/video` under the name of the webcam. Not `/dev/video2`? Change `video_device` in `rmitbot_vision/config/camera_param.yaml` **on the laptop**, push, and do step 3 again.
- [ ] **6. Ask Harry one question.** Does the lift stop at both limit switches? (The lift ESP32 on USB is there, Huy, 29 Dec.) Give Harry `lift changes for Harry.md` (folder `ED3 2026C ROS2`).
- [ ] **7. Last look.** On the Pi:
   ```bash
   tmux
   ```
   ```bash
   ~/t check
   ```
   **You see** `All fine.` Each `BAD` line says what to do. `BAD /dev/esp_lift`? Check its cable and step 4. If it stays `BAD`, a person types `u` and `d` for the lift.
- [ ] **8. Pack.** Everything in the list at the start of part C. Charge the battery.

**Only if you want RViz pictures** (lessons 9 and 10, not tested yet, the day works without it): VM network adapter on **Bridged**, laptop and Pi in the same Wi-Fi. On the Pi, then log out and in:
```bash
sed -i 's/^export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST/# &/' ~/.bashrc
```
While `~/t room` runs, `ros2 topic list` in the VM must show `/scan`.

## B2. Motor switch and emergency stop (Wed 30 Dec)
| | Turns off | Used |
|---|---|---|
| **Red button**, top of the mast | Only the motors, through the relay. Pressed = OFF, released = ON | Danger, and every normal stop |
| **KCD4**, low on the body | **Everything**: Pi, ESP32s, servos, and with them the relay | At the end, when `sudo poweroff` is done and the green light has stopped. Earlier only if the red button fails or the Pi is frozen |

**The button springs back, or there is none?** Do not build this, ask Claude first. Then nothing turns the motors off without the Pi.

**First agree where to cut, two places.** Harry or Ben shows you the split and what comes after it:
1. The one plus wire that goes only to the five motor fuses. The relay goes in there.
2. The plus wire to Pi, ESP32s and servos. The KCD4 goes in there. Are they separate wires at the split? Then all of them move behind the KCD4.

Not sure? Send Claude a photo.

![Wiring of the motor switch](motor_switch_wiring.svg)

It shows the connections, not where the pins sit on the relay. "Ground" is always battery minus, not the frame.

**Parts:** perfboard, relay SLA-12VDC-SL-A, rocker switch KCD4, emergency stop button that stays pressed until you turn it, diode 1N5819, TVS 1.5KE22**CA**, LED, 1 kohm 1/2 W, 1 A fuse with holder and **spare 1 A fuses**, wire 14 and 20 AWG, heat shrink, electrical tape, zip ties.

**Never**
- cut or switch a ground wire, or a wire between a driver and its motor
- put a wire from before and one from after the relay on the same terminal strip. The strip can join them, then the switch does nothing
- put a bigger fuse into the 1 A holder
- add capacitors after the relay. The surge at switching on can weld it shut

### 1. Measure the parts
`OL` (or `1`) on the meter means: no connection.

| Part | Meter on | Must be |
|---|---|---|
| Relay, two **thin** pins | Ohm | 140 to 185: the coil |
| Relay, two **wide** pins | Ohm | `OL`: the contact |
| Relay, each thin to each wide | Ohm | `OL` |
| KCD4 | Ohm | Pick two pins: under 1 when ON, `OL` when OFF. Write ON and OFF on it now. Heat shrink over the other two. We found no DC rating for it, so feel in test 9 if it gets warm |
| Emergency stop button | Ohm | Terminals `.1` and `.2`: under 1 when released. Press it and **take your hand off: it stays down and stays `OL`** until you turn it. It springs back? Do not use it |
| 1N5819 | Diode test | About 0.2 V with **black on the stripe**, `OL` the other way |
| TVS | Print, diode test | Print says `1.5KE22CA`, `OL` **both** ways. Else do not use it |
| Resistor | Ohm | 900 to 1100 |

### 2. Build the perfboard
The board only **holds** the parts. **The motor current never goes through its copper**, that is too thin.

- [ ] 1. Relay into the board, with the copper rings around its four pins scraped off, so nothing can join two pins. Widen the holes for the wide pins if needed. A zip tie round relay and board, no hot glue: the relay gets warm.
- [ ] 2. 1N5819 across the two thin pins, not touching a wide pin. The pin at the **stripe** is coil plus. Red 20 AWG wire there, black at the other thin pin.
- [ ] 3. **Try it. Shut the Pi down and unplug the battery from the robot first.** Then only: battery plus, 1 A fuse, red wire. Black wire to battery minus. Meter in beep mode across the two wide pins. **You hear a click**, and the meter beeps. Take the plus away: click, no beep.
   Fuse blown, no click? The 1N5819 is the wrong way round. Fit a new one and a new 1 A fuse.
- [ ] 4. Slide heat shrink on the two 14 AWG wires. Solder each **along a wide pin**, not to the copper. Either way round. Mark one `BATTERY`, the other `MOTORS`. Shrink the `BATTERY` one.
- [ ] 5. TVS from the `MOTORS` pin to a short **14 AWG** ground wire, soldered leg to wire, not over the copper. Either way round.
- [ ] 6. 1 kohm straight at the `MOTORS` pin, then the LED, **long** leg to the resistor, short leg to ground. Check: the resistor sits on `MOTORS`, not on the coil.
- [ ] 7. Ohm from coil plus to each wide pin: `OL` twice. Then tape over the whole underside and the `MOTORS` joint. Tie the thick wires to the board. Pull on each wire: nothing moves.

### 3. Into the robot
- [ ] 1. Battery unplugged. Photo of the wiring. Pull out all five motor fuses and mark the one of the lift.
- [ ] 2. Cut the motor plus wire **after the split, before the motor fuses**. Slide on heat shrink, solder, **shrink it**. `BATTERY` to the split side, `MOTORS` to the fuse side.
- [ ] 3. Fix the button on top of the mast and the KCD4 low on the body. Write on the KCD4: **Pi first!** The black block must sit tight behind the red head: loose, the button does nothing. The LED must be visible.
- [ ] 4. Take the plus wires of F6 and of the servo fuse **off the split**. Else the KCD4 does nothing. **14 AWG** from the split to the KCD4, and from the KCD4 to the small fuses: 1 A, F6 (5 A) and the one of the servos. They sit **right behind the KCD4**. Up to there only the 15 A fuse protects the wire, so nothing thinner.
- [ ] 5. 20 AWG: 1 A fuse, up the mast, button `.1`, from `.2` back down, red coil wire. **Up on one side of the mast, down on the other**: if these two touch, the button does nothing. Tie them right below the button and away from the lift.
- [ ] 6. All ground wires of the board to battery minus. Tape over the KCD4 pins and the screws of the button.

### 4. Test, in this order
**Always:** button **pressed** before the KCD4 goes ON. KCD4 OFF only when the Pi is shut down (`sudo poweroff`, its green light has stopped).

Something else happens? Press the button. Still wrong? Unplug the battery, stop, ask.

| # | Battery | KCD4 | Button | Motor fuses | Do | Must happen |
|---|---|---|---|---|---|---|
| 1 | Unplugged | OFF | Pressed | Out | Beep mode, on the robot's side: to ground from the split, from `MOTORS` and from behind the KCD4. Then split to `MOTORS` | No steady beep, four times. A short one is normal |
| 2 | Unplugged | OFF | Released, pressed (hand off), released | Out | 1 A fuse out. Ohm, its holder on the button side to ground, red on the holder. Then 1 A fuse in, **button pressed** | 140 to 185, `OL`, 140 to 185 |
| 3 | Plug in | OFF | Pressed | Out | Look | Nothing at all: Pi off, LED off |
| 4 | In | **ON** | Pressed | Out | Look | Pi starts, LED off |
| 5 | In | ON | **Released** | Out | Meter on **DC volts**, both contacts of **each of the five** motor fuse slots to ground | Click, LED on, 12 to 14.6 V at one contact of each slot |
| 6 | In | ON | **Press, hand off** | Out | DC volts at the output of the servo converter | Click, LED stays off. Pi and ESP32s stay on, converter about 5 V |
| 7 | In | ON, then **OFF** | Released, at the end pressed | Out | `sudo poweroff`, wait until the green light has **stopped**. Release the button (LED on). **KCD4 OFF.** Press the button | At KCD4 OFF: click, LED off, every light off |
| 8 | Unplug, **wheels in the air, tray free**, fuses in, plug in | Then **ON** | Pressed | **All five in** | DC volts at the plus of **each of the five drivers** | **Under 1 V at all five.** 12 V at one: it is still fed from before the relay |
| 9 | In | ON | Released, then pressed, 5 times | All five in | Hands away from wheels and tray. Wait until the LED is dark before each release. Then feel the KCD4 | LED on, then off or fading. Pi stays on every time, nothing moves. KCD4 not warm |
| 10 | In | ON | Pressed | All five in | DC volts, plus of any driver to ground | Under 1 V after a minute |

- **The LED stays bright with the button pressed?** KCD4 OFF. Still bright: the relay is stuck, **unplug the battery.**
- LED dark is no proof that the motors are off, it can be broken. That is why you measure in tests 8 and 10.
- A wheel or the lift moves by itself in test 9? Press, ask.
- After some minutes ON: relay or KCD4 too hot to touch? Press, shut down, ask.

### 5. Using it
**Turn on:** 1. Button pressed. 2. Battery in, KCD4 ON. 3. Start the program. 4. It asks for motor power: release the button.

**Normal stop:** wheels still (`k` when you drive with the keys), then press the button.

**Danger: hit the button.** The wheels roll out without brakes. **The motors stay on? KCD4 OFF at once**, the Pi does not matter then. Still on: unplug the battery.

**After an emergency stop:**
1. Button stays pressed. `Ctrl+C` until the program has **ended**, the Typer says "stopped". One `Ctrl+C` can mean "drive home".
2. **Wait 3 seconds.** The ESP32 brakes first and forgets its stored power.
3. Release the button only when the next program asks for motor power.

**Released too early, the robot jumps and drives on by itself** (simulated: more than 1 m/s). It does not notice an emergency stop.

**Pi frozen?** Press the button, leave it pressed, KCD4 OFF, wait 10 seconds, ON. This also clears the lift: its ESP32 remembers "up" or "down".

**Turn off:** 1. Program ended, tray down. 2. Press the button. 3. `sudo poweroff`, wait until the green light has stopped. 4. KCD4 OFF. 5. Unplug the battery when nobody is there, and for charging.

- **Every day before driving:** wheels in the air, no program. Release (LED on), press, hand off (LED stays off). A loose button or two touching mast wires show only here.
- Hands off the raised tray before you press. Try once with 1 kg in the raised tray, hands away: press, does it stay up?
- The 15 A fuse blew? The Pi goes off too. Unplug the battery, find the cause, then a new 15 A.

---

# C. The evening with the robot (print this part)

## C0. Before you start

| Job | Does |
|---|---|
| **Typer** | Reads the screen aloud, types the answers |
| **Switch** | One hand at the red button on the mast, always the same person. **Pressed = motor power OFF, released = ON** |
| **Walker** | Turns wheels, holds the box, walks in front of the robot, measures |
| **Writer** | Films, fills in the test sheet |

**You must have**
- [ ] Robot with Pi, lidar, wheel ESP32 and its USB cable, charged battery
- [ ] **The motor switch of part B2, tested.** Without it: no driving on the floor
- [ ] Red button tested **today**, wheels in the air, no program: release (LED on), press, hand off (LED stays off)
- [ ] Spare fuses: 15 A, 5 A, 1 A
- [ ] Laptop, and the Wi-Fi that the Pi knows
- [ ] Stand or blocks: all four wheels off the ground, and it cannot fall
- [ ] Tape measure and masking tape
- [ ] A big box
- [ ] 1 kg: a sealed 1 litre bottle of water

**Nice to have. You do not have it? Skip what stands beside it**

| Thing | Without it |
|---|---|
| Multimeter with clips | Press only Enter at the voltage questions, the Pi measures its own 5 V. Skip the battery on the sheet |
| Phone with slow motion | Answer `kill` by eye. Skip the film table |
| Lift ESP32 on USB | `lift` and `tray` are left out, `power` starts four motors. Type `u` and `d` in the deliveries. For `Tray up` on the sheet move the tray by hand |
| Card for the lock | Type `b` in the deliveries. Skip the card lines of the sheet |
| Printer | Fill in the Word file on the laptop |
| A second card that is **not** allowed | Skip that line of `Tray up` |
| Empty zip bag, dry | Skip `lid and bag` |
| Webcam on the Pi, printed tag 16 | Answer `n` when `camera` fails |
| 70% alcohol, cloth | Skip `Cleaning` |
| Two flat strips, 1 cm and 1.3 cm high | Skip the strips on the sheet |
| String of 2 m, 1 litre bottle with a handle, two wedges | Skip the tipping test, it is optional |

**Order of the day:** air, floor, room. In each part the most important test comes first. **Late? Answer `n` at `Go on ...`, or stop with `Ctrl+C`, and start the next part.** Only `~/t air` must be complete: without it the robot does not drive.

**Rules**
- **Danger: red button first**, then talk.
- Release the button (motor power ON, LED on) only when the program asks for motor power. **After every test press it again.**
- **After an emergency stop:** 1. Button stays pressed. `Ctrl+C` until the test has **ended** (in a delivery, in `map` and in `drive` more than once), the Typer says "stopped". 2. **Wait 3 seconds.** 3. Release only when the next test asks for motor power. Too early: it jumps and drives on by itself.
- **The button does not stop the motors:** KCD4 OFF. Still on: unplug the battery.
- **Pi frozen:** press the button, leave it pressed, KCD4 OFF, 10 seconds, ON.
- Never KCD4 OFF in any other case while the Pi runs.
- Hands off the raised tray before you press the button.

**How the program talks**

| You see | Do |
|---|---|
| `>> ... Then press Enter.` | Do it, then Enter |
| `?? ... [y/n]:` | Type `y` or `n`, Enter |
| `?? Anything you saw?` | Type a few words, or only Enter |
| `--- PASS` | Good, it goes on |
| `--- LOOK` | It counts, but write down what the line says |
| `--- FAIL` | Read the line, repair, type **the same command again**. What has passed is left out |
| `?? NAME did not pass. Go on ...` | `n` to repair now, `y` to do it later with `~/t NAME` |
| `!! PRESS THE RED BUTTON` | Red button at once |

**Start:** log in to the Pi with `ssh`, then type:
```bash
tmux
```
After **every** start of the Pi, stop the automatic updates, they disturb a test:
```bash
sudo systemctl stop unattended-upgrades apt-daily.timer apt-daily-upgrade.timer
```
Wi-Fi lost? Log in again and type `tmux attach`. The test is still there.

## C1. Wheels in the air
Robot on the stand, all four wheels free.
```bash
~/t air
```
| Test | Motor power | You do |
|---|---|---|
| `start` | OFF | Wait. ROS starts, up to 1 min |
| `order` | OFF | Turn the wheel it names forward by hand, one turn. No Enter |
| `directions` | ON | Compare the four wheels with the text. **Film it** |
| `link` | OFF, then ON | Watch: four times the wheels must brake softly by themselves. Type nothing |
| `kill` | ON | Film wheels **and** screen together, slow motion |
| `lift` | OFF, then ON | See below. With 1 kg in the tray |
| `power` | ON | Tray at the bottom. **Hands off wheels and tray**: all five motors start together, 10 times. Read the voltages on the multimeter (5 V of the Pi) |

**`lift`**: without the lift ESP32 on USB it is left out. Else: **red button pressed, then** Enter. Press each lift switch with a finger, but not one that the tray already presses (`n`). Then release the red button, hands away. It goes up and down three times, do not stop it. **It did not pass?** You can go on: a person moves the tray and types `u` and `d`, the Pi leaves the motor alone. First here, because `power` starts the lift motor too.

**You see** `This part is done.` Without a PASS of `order`, `directions` and `link` the robot refuses to drive on the floor.

## C2. On the floor
1 kg on the robot. 2 m free in front, behind and to the left. For the last test (`square`) 3 m in front, to the left **and** to the right. Multimeter clipped to the 5 V of the Pi, taped onto the robot with its cables.
```bash
~/t floor
```
| Test | Motor power | You do |
|---|---|---|
| `hand` | OFF | Lift the robot, turn it a quarter to the **left**, put it down |
| `slow` | ON | It drives 30 cm. Was it straight? |
| `estop` | ON | Five times: it drives, Switch presses the red button after about 2 s and **leaves it pressed**. Release only when the program asks |
| `forward` | ON | Three times. Mark the start **before** the button is released. Measure the way in **metres** (`0.98`), the drift in **cm** (left = +). Film it |
| `side` | ON | Three times, the same to the left. Drift to the front = + |
| `turn` | ON | Tape along one side, button still pressed. It turns once. Measure the angle that is too much (+) or missing (-). Film it |
| `power_floor` | ON | It drives forward and back 5 times. Read the voltages |
| `still` | OFF | Nobody touches the robot for 2 minutes |
| `square` | ON | Tape its outline, button still pressed. It drives a square of 2 m, once to the left, once to the right. Measure in **cm** how far it is from the outline. `One more pair`: 5 pairs are promised, `n` when you are late |

**Then, before the map,** the stopping distance (table on the sheet). It is important, do it even when you leave out `square`:
```bash
~/t drive
```
For the two fast runs, with 3 m free:
```bash
~/t drive 0.5
```
**Keys:** `i` forward, `,` back, `J` `L` slide, `j` `l` turn, `k` **stop**, `Ctrl+C` end. **Hold the key down.** One tap drives only half a second.

## C3. The room

**First make the room ready:**
- [ ] All cables off the floor. The lidar does not see them and a wheel can wind them up.
- [ ] Tables, open chairs and trolleys out of the way. The lidar sees only their legs.
- [ ] Doors and passages at least 0.9 m wide, at least 1.5 m where people walk.
- [ ] Dock: robot parallel to a wall, **at least 25 cm of space** to it, tape its outline on the floor.
- [ ] Goal: as far away as the room allows, 10 m are promised. The program writes down where it is.

```bash
~/t room
```

### `lidar` (motor power OFF)
Robot **in the open**, not on the dock: more than 1 m from every wall. Hold the box 0.5 m in front of the robot, then 0.5 m to its left. Everybody else at least 1 m away. Then 20 s of waiting.

### `map` (motor power ON)
1. **Everybody out** of the room, the doors, the dock and the goal. Who stands still becomes a wall. Switch walks straight **behind** the robot, an arm's length from the mast (about 70 cm). Not beside it: the lidar sees the legs. It does not want to turn? Switch goes one step back.
2. Drive **slowly** round the room and once through every door. Same keys as above.
3. Park where the delivery ends, facing the door. `k`, then `Ctrl+C`.
4. **Press the red button, then put tape around the robot.** This is the mark of the goal. Then Enter. Release when the program asks.
5. Drive back into the outline of the dock. `k`, then `Ctrl+C`.
6. Measure in **cm** how far it is in front (+) and to the left (+) of its outline.

- It does not go back any more? Backwards it stops after 40 cm. Drive a little forward first.
- It does not turn? It is too close to a wall. Slide away first.
- `The map JUMPED`: type `~/t map` again and drive slower.
- **From now on do not type `~/t off`, `~/t drive` or `~/t air`.** They delete the map. Also not `~/t floor`, not a single test of C1 or C2, and not `~/t lidar`.

### `empty`, `people`, `box`: the deliveries (motor power ON)
Type in the same window, **each letter with Enter**:

| Screen says | You do | Type |
|---|---|---|
| `Load` | **Wait until the tray is up.** Then open the lid, put 1 kg in, close it | `o`, then `c` |
| `Lower tray` | Wait | |
| `Drive to ward` | Watch. Switch walks straight **behind** it, hand near the red button | |
| `Raise tray` | Wait | |
| `Badge` | **First measure** from the robot to its mark. Then show the card, within 2 min | Screen does not go on to `Pick up`, **also when the lock has opened**? `b`, before `o` and `c`. Never show the card twice: that locks it again |
| `Pick up` | Open the lid, take the item, close it, within 2 min | `o`, then `c` |
| `Lower tray` | Wait | |
| `Return` | Watch until `Delivered`. About 90 cm before the dock it turns its nose out and goes in **backwards**. **The dock and 1 m around it stay free, for everybody:** it cannot see behind its mast and would drive into a leg (0.15 m/s). Switch stays on the side that it comes from, somebody else keeps the others away | |

- **No lift ESP32 on USB?** Move the lift by hand, **only when the robot stands still**. Type `u` when the tray **is** up (at `Load` before you open the lid, and at `Raise tray`). Type `d` when it **is** down (at each `Lower tray`). You have 40 s each time.
- `o` and `c` typed too early do not count. It still says `Load`? Type `o`, then `c` again.
- `x` stops the lift **and ends the delivery** with `Fault: lift`. Then start the test again. Robot not at the dock? `~/t map` first.
- `Ctrl+C` once = go home. Twice = stop, the test ends as STOPPED.
- **`box`:** put the box on the way, at least 1 m free beside it.
- **`people`:** first one person, slowly, then more. Never run at the robot, no children. **Do not stay standing right beside it:** closer than about half a metre at a wall or door it waits until you walk on. Nobody closer than 30 cm in front of it at the start. It sees only what is 15 cm above the floor: legs yes, a hand no.

### `nobadge` and `blocked` (motor power ON)
- **`nobadge`:** load it as always. At `Badge` do **nothing**. After 2 minutes it must lower the tray and drive home.
- **`blocked`:** load it as always. When it drives, close a door on its way, or put boxes across the whole passage. Stand clear. It waits 60 s, tries again and comes home, about 4 minutes. Is it on its way back? Leave the way to the dock free.

### `more`: deliveries until there are 10
It counts for you. `y` = one more with people, `n` = enough. Use them for the hand-over with three different people (sheet).

### `tray` (motor power ON, with the lift ESP32 on USB)
1. **Five stops while it lifts:** press the red button while the tray moves, leave it pressed, wait up to 12 s. Did it stop at once?
2. The tray goes to the top and stays there. **Press the red button.** Table `Tray up` on the sheet: the lock and the cards. Then Enter: the lock opens, do the rest. At the end put the tote with 1 kg back in and close the lid.
3. Enter. Release the button only when it asks. The tray goes down.

**Nobody leans on or pulls the raised tray**, except in the tipping test of the sheet.

### `camera` (nothing moves)
Hold tag 16 straight in front of the webcam, 1 m away. Type the distance in metres. This tests only the camera: in the deliveries the robot does not use it yet, it parks by the map.

### `early` (OPTIONAL, the very last, motor power ON, with the lift ESP32 on USB)
Up to 3 deliveries where the tray starts to rise 1 m before the goal, while the robot drives at 0.2 m/s. The program offers it only when `lift` and `tray` have passed. `n` = leave it out.
1. Robot back on its dock, nose out. It says `The robot is not on its dock`? `~/t map` again, then `~/t early`.
2. Load and hand over as in the other deliveries.
3. **Nobody between the robot and the goal, all hands away from the tray until the robot stands.** Hand on the red button: anything odd, press.

The Pi writes down the time from `Approach` to `Badge` and the speed while the tray is up, here and in all other deliveries. That is the comparison. The proposal says "only when parked" (DI5, DI6, O5), so all other deliveries stay that way.

## C4. By hand, without a program
**Tape measure:** three distances in the room, and every line on the sheet that is still empty.

## C5. Finish
- [ ] 1. **Red button pressed**, it stays pressed. Then on the Pi:
   ```bash
   ~/t off
   ```
   It asks if the map may go: `y`.
- [ ] 2. On the laptop, PowerShell in the folder `ED3 2026C ROS2`. Put in the login of the Pi for `USER@ADDRESS`:
   ```powershell
   scp -r "USER@ADDRESS:results" "robot results"
   ```
- [ ] 3. Look into `robot results`: there is a file `results.csv`. Only then on the Pi: `sudo poweroff`. When its green light has stopped: **KCD4 OFF, then unplug the battery.**
- [ ] 4. Photos of the paper sheet and the films into the same folder. Tell Claude: "Thursday results are in the folder".

## C6. If something fails

| What you see | Do |
|---|---|
| **`lidar`: FRONT about 180, LEFT about -90** | The lidar is mounted the other way round. See below |
| `lidar`: distance under 0.3 m | It sees the robot itself or somebody too close. Step away, again. Still? Ask Claude |
| `lidar`: too slow | Do not drive. Ask Claude |
| `No readable data from the ESP32` | Pull its USB cable, wait 5 s, plug it into the **same** socket, wait 10 s, again. The same twice? "ESP32 answers too late" below |
| `The port of the ESP32 does not open` | Cable out? Wrong socket? `ls -l /dev/esp32` |
| `ROS still runs in another window` | `Ctrl+C` in that window, again |
| `No map in this ROS` | `~/t map`, robot on the dock |
| `Blocked` although the way is free | Somebody stood still in the way before, the map keeps that as a wall. Put the robot onto the dock with the red button pressed, then `~/t map` again |
| `Cannot reach the dock` again and again | Is somebody or something in the dock? Take it away, it tries again every 10 s. Still the same although the dock is free? The map keeps it as a wall: `Ctrl+C` twice, red button, put it onto the dock, `~/t map` again |
| `The robot is not on its dock` | Putting it back is not enough, the map does not notice that. Red button, put it onto the dock, then `~/t map` again |
| `Button stays PRESSED: something still wants to drive` | An old goal is still alive. Do **not** release. `~/t off`, then again. In the room: `~/t map` again |
| A program says nothing at all when it starts | Red button, `Ctrl+C`, `~/t off`, then again (in the room: `~/t map` again). Still? `sudo reboot` |
| Low voltage | Press the button, `sudo poweroff`, green light has stopped, KCD4 OFF. Charge or change the battery |
| `~/t` itself does not work | All steps by hand: `thursday_steps_by_hand.md` |

**ESP32 answers too late.** Its gyro may need about 5 s, our program waits 2 s and opens the cable again. This lets it wait 12 s. On the Pi, one after the other:
```bash
sed -i 's/i< 10 \&\& !ready/i< 60 \&\& !ready/' ~/ROS2/rmit_ros2_ws/src/rmitbot_firmware/src/rmitbot_interface.cpp
```
```bash
bash ~/ROS2/setup_pi.sh full
```
Then the same test again. Tell Claude later, the laptop needs the same change.

**Lidar the other way round.** On the Pi, one after the other:
```bash
sed -i '/laser_joint/,/<\/joint>/ s/rpy="0 0 0"/rpy="0 0 3.14"/' ~/ROS2/rmit_ros2_ws/src/rmitbot_description/urdf/rmitbot_laser.xacro
```
```bash
bash ~/ROS2/setup_pi.sh full
```
```bash
~/t lidar
```
**You see** `right` twice. Never drive before that. Tell Claude later, the laptop needs the same change.

---

# D. For Dr Vu: why each step of part A

```
lidar -> /scan_raw -> filter (cuts out the robot itself) -> /scan -> SLAM, Nav2, decide.py
deliver.py -> goal -> Nav2 -> /cmd_vel -> twist_stamper -> twist_mux -> /cmd_vel_unguarded -> decide.py -> /cmd_vel_mux -> accel_limit.py -> wheels
```

| Step | Why |
|---|---|
| A1 | `decide.py` keeps the distance to people and things. No lidar picture for 0.5 s = it stops the robot. `deliver.py` runs the delivery step by step. The other two are the newest Nav2 settings, of 24 Dec. **Read both programs** |
| A2 | Without `install(PROGRAMS)` ros2 does not find Python scripts |
| A3 | Our launch file does not use `nav2_bringup`, and on the Pi it would install Gazebo parts |
| A4, A5 | Topic names of this workspace. Only the launch file knows the folder of the behaviour tree |
| A6 | Making way for a person is stronger than Nav2 (5), weaker than the pad (10) and the keyboard (20) |
| A7 | Every command goes through `decide.py`, also the keyboard's |
| A8 | Position and speed come from the same wheels. Both together count them twice, then the EKF trusts the wheels too much |
| A9 | The real lidar sees our own mast. Unfiltered, `decide.py` takes it for an obstacle and the robot never moves. In Gazebo it did not see it |
| A10 | `full:=true` starts the whole robot on the Pi, so lost Wi-Fi cannot stop a delivery. The argument stands before the parts that use it, else the launch fails without it |
| A11 | The gyro started 1 to 5 s after the wheels. Turn the robot in that gap and the heading stays wrong: in the VM about 35 deg, the goal 1.5 m off (F74). A name must exist before Python uses it, so the order stands below the gyro |
| A12 | Only tags 0 and 1 were allowed, so tag 16 at the dock was never reported |

**The whole day rests on one assumption:** ROS is not restarted between mapping and delivery, because the map lives only while it runs.

**What it does not do yet**
- It does not notice by itself that the lid was opened. A person types it. The card too, with Harry's old program.
- It goes into the dock backwards, up to 40 cm. The mast hides a part of what is behind it. It remembers for 10 s what stood there. Somebody walks close behind it: it stops driving backwards, drives 0.6 m forward, looks, and tries again. Who stays exactly behind the mast is never seen, so **nobody within 1 m of the dock when it comes home**, also not the person with the red button.
- It finds the dock with the map only. `deliver.py` can use the tag, but `~/t` does not start the camera in a delivery.
- In a passage of 1.0 to 1.4 m with a person in it, it mostly waits.

---

# E. Monday 4 Jan, school PC
It still has your work of 24 and 25 Dec, only there. **Do not restart it before this.** In a terminal:
```bash
find ~/Downloads/ROS2 /tmp -name decide.py -printf '%TY-%Tm-%Td %TH:%TM %s %p\n' 2>/dev/null | sort
```
Is the last line in `/tmp`? Show Claude first. Else:
```bash
cd ~/Downloads/ROS2 && git add -u && git commit -m "School PC: work of 24 and 25 Dec"; git push origin HEAD:refs/heads/school-pc
```
It goes to its own branch, so nothing here is overwritten. Then Claude compares both versions.
