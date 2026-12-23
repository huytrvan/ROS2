# Lesson 5: the robot always comes back to the dock (23 Dec 2026)
Nav2 only drives to the goal it is given. This script gives the goals: room, then always the dock (ASM1 DI10: blocked = wait 60 s, try again, return).
Paths start at `lesson5_ws/src/rmitbot_navigation/`. After you, I copy it to lessons 6 and 10.

## A. New file `scripts/deliver.py`, then `chmod +x` it
```python
#!/usr/bin/env python3
# [NOTE] One delivery: dock -> room -> dock. The robot comes back whether the delivery worked or not (see ASM1 Proposal, DI10).
# Use: ros2 run rmitbot_navigation deliver.py X Y    (metres on the map)
import sys
import time
import rclpy
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult

DOCK = (0.0, 0.0)       # the map starts where the robot stood when SLAM started
TIME_LIMIT = 180        # s for one try
BLOCKED_WAIT = 60       # s, then one more try (ASM1)
HAND_OVER = 10          # s at the room. Later: lift up, badge, lift down


def drive(nav, x, y):   # True = arrived
    goal = PoseStamped()
    goal.header.frame_id = 'map'
    goal.pose.position.x = x
    goal.pose.position.y = y
    goal.pose.orientation.w = 1.0
    if not nav.goToPose(goal):
        return False
    start = time.time()
    while not nav.isTaskComplete():
        if time.time() - start > TIME_LIMIT:
            nav.cancelTask()
    return nav.getResult() == TaskResult.SUCCEEDED


# [NOTE] Without this option Ctrl+C would end ROS at once and the robot could not be sent home any more.
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
nav = BasicNavigator()
nav.waitUntilNav2Active(localizer='robot_localization')
room = float(sys.argv[1]), float(sys.argv[2])
delivered = False

try:
    arrived = drive(nav, *room)
    if not arrived:
        nav.info('No way to the room: waiting, then one more try')
        time.sleep(BLOCKED_WAIT)
        arrived = drive(nav, *room)
    if arrived:
        time.sleep(HAND_OVER)
        delivered = True
except KeyboardInterrupt:
    nav.info('Ctrl+C: delivery called off, going home')
finally:                # [NOTE] Runs in every case: delivered, blocked, an error above, or Ctrl+C.
    while not drive(nav, *DOCK):
        nav.info('Cannot reach the dock: trying again in 10 s')
        time.sleep(10)
    nav.info('Back at the dock, ' + ('delivered' if delivered else 'NOT delivered'))
```

## B. `CMakeLists.txt`, before `ament_package()`
```cmake
install(
  PROGRAMS scripts/deliver.py
  DESTINATION lib/${PROJECT_NAME}
)
```

## C. `package.xml`, under the `nav2_msgs` line
```xml
  <exec_depend>nav2_simple_commander</exec_depend>
```

## D. Try it
1. `bash run_colcon.bash --lesson 5`, then `ros2 launch rmitbot_bringup rmitbot.launch.py`.
2. Second terminal: `lesson 5`, then `ros2 run rmitbot_navigation deliver.py 2.5 0`. The robot drives there, waits 10 s, and comes back.
3. Press Ctrl+C on the way: it turns round and comes home. Pressing it a second time ends the script, so press it once.

## Tested in random wards (`random_ward/run.sh`, `DELIVER=ok`, `ctrlc` or `trap` in front)
| Case | Ended |
|---|---|
| Delivered, people and a blocked corridor (hard 5) | 4 cm from the dock |
| No way into the room (impossible 5) | tried twice, 5 cm from the dock, "NOT delivered" |
| Boxed in at the room for 75 s (normal 1) | kept trying, 9 cm from the dock |
| Ctrl+C 3 m from the dock (normal 1, hard 5) | 9 and 4 cm from the dock, "NOT delivered" |

One run each, simulation only.

## What you need to understand (the lecturer may ask)
- **`try` / `finally`:** the `finally` part runs whatever happens in `try`, an error included. So later code (lift, badge) cannot leave the robot at the room.
- **Action:** `goToPose` sends a goal, `isTaskComplete` asks whether it is over, `getResult` says how it ended. A goal can end as succeeded, failed or cancelled.
- **Why retry for ever at the end:** with the dock as goal there is no better place to go. A blocked way often gets free again.
- **Dock = (0, 0):** the map starts where the robot stands when SLAM starts, so start it at the dock. With a saved map, put the dock's place on that map there.

## What it cannot do
- Flat battery, emergency stop, Nav2 or the Pi crashed, robot lost on its map. ASM1: on a fault the robot stops and tells the base station.
- It stops within about 20 cm of the dock (Nav2's goal tolerance). Self-docking is outside ASM1's scope.
- On the real robot run it **on the Pi**, else a Wi-Fi loss stops the return.
