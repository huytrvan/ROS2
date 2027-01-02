# Questions Dr Vu can ask at the demo

1 Jan 2027. Collected by Claude and Gemini (reply 53), checked against the code and `test log.md`. Only questions and where the proof is. The answers are yours.

## The page shows it

| Question | Where on the page |
|---|---|
| Is it driving by itself? | Line below the title: "Autonomous, 0.5 m/s" |
| Where is it going, which way is out and which is back? | Title, metro line, blue = out, magenta = back |
| What does it do now, and why does it wait? | Title and the line below it: "Giving way", "Moving left", "Waiting" |
| How far and how long, each way? | Metres and times on the metro line |
| What does it see that is not on the map? | Red points, "Obstacle" |
| What distance does it keep to people? | Dashed ring: 0.35 m to somebody who walks (`GAP_WALKING` in `decide.py`). Walls and things may be closer (0.12 m) |
| Was the run a success? | "Statistics" at the end: values with their limits |
| What happens on a lost connection? | "Connection lost", "STOP not received: turn the switch on the robot off" |

## Measured on the real robot

| Question | Proof |
|---|---|
| What if the Pi or the cable fails? | Tests `link` (4 of 4) and `kill`, 1 Jan |
| How close does it come to the goal? | `empty`: 4 cm at the goal, 4 cm at the dock. `box`: 3 cm and 3 cm. By tape, **one run each** |
| Does it drive around an obstacle? | `box`, nearest thing 0.35 m from the middle of the robot |

## Missing. Most important first

| Question | What gives the proof |
|---|---|
| **How do you stop it in an emergency?** | Since 2 Jan no red button and no relay: STOP on the page (software), the ESP32 brakes by itself when the link is lost (`link`, `kill` passed), and the main switch cuts the power. The switch has not been tried while it drives |
| 1 m, three or four times: same error each time? Then is it slip or a wrong constant? | Tests `forward` and `side` |
| Does it give way to a real person? Show the film | Test `people`, filmed. So far only in simulation |
| Does the map agree with the real room? | Tape: one room length and the narrowest corridor, against the map |
| Does it fit through the narrowest place? | The same corridor width, against the radius in the costmap |
| What does the AprilTag add? | Test `camera`, then one delivery with and one without tags |
| Turn of 90 and 360 degrees: what error stays? | Test `turn` |
| How long from "sees it" to "stands"? | Recording of `people` |
| Can it reverse into something behind the mast? | It cannot see there (F100). Say so yourself before he finds it |
| What if it loses its place on the map? | Nothing notices this during a run. At loading, the page checks that 70 % of the lidar points lie on walls |
| Battery voltage? | Not measured by the Pi, only its own 5 V |

## Yours to explain, without notes

1. Why mecanum wheels and not two driven wheels?
2. Why a Pi 5 **and** an ESP32?
3. Why Nav2 and slam_toolbox and not something simpler?
4. How does the robot tell a walking person from a box?
5. Who wins when Nav2 and "giving way" both send a speed? (`twist_mux`, priorities)
6. Where do the metres on the page come from, the wheels or the map? What does slip do to each?
7. Where do the numbers in the EKF covariances come from?
8. Why is the pause limited to 30 s? (`movement_time_allowance` in `nav2_params.yaml`)
9. Which parts did an AI write, and how did you check them?

## The buttons

| Button | What it does | Motors | Can it go on? |
|---|---|---|---|
| Pause | Brakes, holds 0 m/s, at most 30 s | on | Yes, "Continue" |
| Return to start | Gives up the delivery, drives home with the item | on | No, a new run |
| STOP | Brakes and **ends the run**. The robot stays where it is | on | No. Drive it back by hand |
| Main switch on the robot | Cuts the power. Wheels roll out without brakes, a raised tray may sink: not measured | **off** | No |

STOP on the page needs Wi-Fi and software. In danger only the main switch counts.
