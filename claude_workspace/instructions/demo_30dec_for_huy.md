# The demo A to Z with one command (30 Dec)
Map, load, drive, AprilTag at the goal, card, hand over, back into the dock: `~/t demo`.

**Tonight, Wed 30 Dec: without the webcam** (Huy, 19:55). The program asks `No webcam on the Pi. Go on without the AprilTags`: `y`. The robot goes into the dock by the map alone, and the run ends with `LOOK` instead of `PASS`. Leave out everything about tags and `~/t camera` below. **Webcam and tags: Saturday, 2 Jan.**

## Before
- [ ] `~/t air` has passed (without it the robot refuses to drive), then `~/t slow` and `~/t estop` on the floor.
- [ ] Webcam on a USB socket of the Pi, fixed on the robot, looking **straight ahead**. No webcam: the demo asks, and drives by the map alone.
- [ ] AprilTags **0** and **16**, family 36h11, printed so that the **black square is 12.96 cm wide**, flat on card. Measure it: another size makes every distance wrong.

| Tag | Where | What it does |
|---|---|---|
| **0** | 1.5 to 2 m in front of the docked robot, at most 40 cm to the side, as high as the camera, **not in its way** | The robot uses it for the last metre into the dock |
| **16** | At the goal, as high as the camera, 1 m in front of the camera when the robot is parked | Says on the screen "the right door". It steers nothing and stops nothing |

**Tag 0 must not move after the start.** The program measures its place once. Does it differ from the map by more than 20 cm, it is ignored and the map counts.

Try the camera first, nothing moves (tag 16, 1 m away):
```bash
~/t camera
```

## The demo
Robot in the taped outline of its dock, nose out, 1 m free in front. Everybody out of the room, Switch behind the robot.
```bash
~/t demo
```
1. It looks at tag 0 and writes down where it is.
2. **Map:** once round the room with the keys, park in front of tag 16, `k`, `Ctrl+C`. Back into the outline, `k`, `Ctrl+C`. As in part C3 of `thursday_31dec_full_run_for_huy.md`.
3. **Delivery:** `Load`: wait until the tray is up, put it in, `o`, `c`. At `Badge` the card (or `b`). At `Pick up` take it out, `o`, `c`. Each with Enter.
4. **Return: nobody within 1 m of the dock.**

**Stop:** danger = red button. `Ctrl+C` once = go home, twice = stop. `x` and Enter = lift stop. Stay out of the camera's view at the goal until the screen says `AprilTag 16 seen`. Questions with the tape: only Enter = not measured.

**Once more?** The same command. The map is kept, so it goes straight to the delivery. `~/t air`, `floor`, `lidar`, `drive`, `off` and a restart of the Pi delete the map.

| It says | Means |
|---|---|
| `PASS` | Delivered, both tags seen |
| `LOOK ... NOT seen` or `NOT used` | Delivered, but by the map alone. Check height, light and size of that tag, then `camera_0.txt` and `camera_1.txt` in the folder of the test |
| `!! AprilTag 0 says ... the map says ...` | Tag 0 was moved, or the map is more than 20 cm wrong. The tag is ignored |

It rests on one assumption: the camera looks straight ahead and does not move on the robot between the map and the demo.
