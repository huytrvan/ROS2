# Hospital ward, normal level, evening of 24 Dec 2026 (simulation, MPPI, measured lift)
Every row changed only what the last column says. All passed (nobody touched, back at the dock). Whole delivery in seconds.

| Run | Ward | Time | Nearest person / thing | What was new |
|---|---|---|---|---|
| m1 | 1 | 226 | 6 / 7 cm | slides aside, tray up on the approach |
| m2, e2 | 1, 2 | 254, 247 | 6 / 9, 9 / 1 cm | acceleration 0.5 in total, route kept until 0.5 m before the goal |
| m3 | 2 | 230 | 14 / 4 cm | exact docking, reaction time 0.35 s |
| n1, n3 | 1, 3 | 285, 211 | 4 / 14, 12 / 14 cm | gap to things 12 cm |
| p1 | 1 | 214 | 10 / 14 cm | waiting people are not furniture for 20 s (ward 2: lost minutes at somebody who just stood there, run stopped) |
| **r1, r2** | 1, 2 | **197, 319** | 18 / 7, 7 / 16 cm | 8 s instead of 20 |
| s2 | 2 | 212 | 11 / 17 cm | tried and not kept: still make room for somebody who stands (ward 1 jammed with it, run stopped) |

## State before the last changes
**The gap of 1.3 m between bed and desk.** When a person comes the other way they sometimes stand nose to nose, up to 2 minutes (r2). Nobody gets hurt, it only costs time.
Side by side they need 1.2 m at the very least, so 1.3 m only works when the robot stands exactly right. It cannot go back out: it sees nothing behind it.
Tried without gain (640 test meetings): the rule of s2, and "only moves that are possible right now" (22 of 240 not through instead of 2 to 6).
For the demo: keep 1.5 m free.

## Last version (later the same evening). Every start 0 to 2 degrees crooked, chosen at random or by hand
| Run | Ward, robot | Time | Nearest person / thing | Dock | What was new |
|---|---|---|---|---|---|
| e1w, e2w | 1, 2 | 227, 307 | `runs.txt`, 4 / 7 cm | 7, 6 cm, 0 deg | waits outside when the way is under 1.5 m and somebody comes. Still blocked beside the bed: a person rested there |
| h1, h2, h3 | 1, 2, 3 | 203, 209, 218 | 2 / 11, 15 / 9, 10 / 7 cm | 5, 6, 7 cm, 0 deg | that person no longer **rests** in the 1.3 m gap (F58): this makes the test easier |
| c1 | 1, with camera | 201 | 8 / 6 cm | 1 cm, 0 deg | AprilTag 16 in front of the dock |
| **f1, f2** | 1, 2, with camera | **200, 202** | 14 / 16, 13 / 15 cm | **0, 1 cm, 0 deg** | **final:** slides without turning, rather diagonally than straight sideways |

- Nose turn or not: 280 quick meetings each, no difference. Without it the robot is narrower, so it is out.
- Straight sideways costs a little more now (`SIDEWAYS`): in 200 quick meetings 1268 instead of 2256 decisions for 90 deg, nothing worse. 60 deg instead of 90: people waited much longer in narrow gaps, not kept.
- **Does it always go right? No (Huy's question).** One person walking towards it, 204 cases: person on its right -> left 57, straight on 15, never right. Person on its left -> right 68, straight on 4. Only straight ahead the country's side counts a little (right 36, left 24).
  Tried and not kept: the side set by where the person is, and "only nudge until they chose a side". 260 quick meetings each: no difference, so no extra code.
- Ward 3 was not driven again with the final version. One drive per ward: the times can be some seconds different next time.
- **Still so:** a person who really stays standing in a gap of 1.3 m blocks the robot. For the demo keep 1.5 m free.
