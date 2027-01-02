# One page for the tests and the demo

State: 1 Jan 2027, 23:00. Installed on the Pi, tried only with the pretend robot.

Start it on the Pi, then open the address it prints (phone or laptop):

```bash
~/t
```

## Order on the robot

1. **Robot tests.** What is missing is not ticked. Main switch within reach (no red button since 2 Jan).
2. **Make map.** Robot at its start, side 25 cm from the wall. The map and the goal are saved.
3. **Locations.** "Add location": tap the position, tap where the robot faces, then name and AprilTag number. Tag 0 is the start.
4. **Demo.** Choose a location, "Run to ...". Page on the projector.

After the Pi was switched off: put the robot at its start and load the saved map. Less than 70 % of the lidar points on the walls = the robot is not at its start, the page refuses.

Phone on the robot as a sign: open the demo page and put `?sign` after `/demo`.

The dashed ring around the robot is the 0.35 m it keeps to somebody who walks. It is not an area where it is safe to stand.

Keep the browser at 100 % zoom (`Ctrl+0`), the page fits itself to the window.

Mouse on the title: what the robot is. The last line there, "Still testing", is in `words.py`, `MENU`. Take a word out when the real robot has shown it.

At the end: "Statistics" opens all values of the run with their limits.

## RViz beside it

On the laptop with Ubuntu, in its own terminal, after the robot software has started:

```bash
bash ~/Downloads/ROS2/claude_workspace/experiments/robot_tests/rviz.sh
```

It only looks. Nothing in it can move the robot. It costs the Pi computing time: try it in a test run first, and close it when the robot hesitates or says "path blocked" without a reason.

## Check on the real robot, not known yet

- Arrival time on the metro line: speeds come from the pretend robot.
- The limit of 70 % when loading a map: real walls are less clean.
- RViz over Wi-Fi: map, lidar, route and robot came through from the Pi for 30 s (pretend robot). A whole run not tried.
- Load of the Pi with the page open: see "Pi load" in the statistics. Last night without the page 52 to 61 %.
- Webcam and AprilTags: a location with another tag number than 16.

## Order of the tests (since 1 Jan, late evening)

The page suggests the next test itself, from top to bottom. What has passed stays passed until "Reset all tests", which is for a change of wheels, motors, cables or ESP32 software.

1. **Safety.** Before any demo. `tray` and `estop` needed the red button, they are off the page since 2 Jan.
2. **Accuracy:** 1 m forward and sideways, three runs each, one full turn. The page asks for the tape values.
3. **Map and deliveries:** "Load map" when the room is the same, else "Make map".
4. **AprilTags and demo.**

"Optional" has driving by hand, with the buttons or the keyboard. A loaded map stays. Six more tests run only in a terminal: `hand`, `slow`, `square`, `still`, `power`, `early`.

## Photos of the webcam (2 Jan)
`camera` and `demo` save single photos in the folder of the run (`~/results/.../photo_*.jpg`), no video and nothing in the other tests. The name says what happened: `goal_tag_seen`, `goal_tag_not_seen`, `dock_tag_used`, `dock_tag_ignored`, `dock_tag_not_seen`, `tag_distance`. People can be on them: look before you share one.

**Live picture on the demo page:** from the arrival at the goal until the end of the run, 2.5 pictures per second, with a green frame around each AprilTag. It is not recorded. It sits in the corner where it covers least of the map, and moves only when the robot would come under it. The phone on the robot does not show it. No webcam: no picture, the rest of the demo is the same.

Before the first demo with the webcam on the Pi: run `camera` and read the pictures per second. In the virtual machine on the laptop it was only 4.4.

**Tag number of a location:** typed when the location is added (Demo, "Add location"). To change it later: remove the location and add it again. The first goal of a new map always gets 16. Tag 0 is only for the dock.
