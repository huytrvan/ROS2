# Hard limit: never more than 0.75 m/s² (steps for Huy, 23 Dec 2026)

**Why not in MPPI:** MPPI only suggests speeds, 20 times a second. With its own limit (`ax_max`) at 0.5 the robot got stuck in doorways (`methods/nav_tuning.md`),
and it knows nothing about the keyboard or a crash. A hard limit must be the **last step before the wheels**.

**Why the 0.5 in the wheel controller is not enough:** it limits x, y and turning each on its own, not the total.

| Largest acceleration, m/s² (simulation) | Today | With the limit |
|---|---|---|
| Nav2 driving round the wall (3 goals) | 0.73 and 0.80 (two runs) | 0.65 |
| Nav2, goal cancelled | 0.50 | 0.50 |
| Forward, then at once backward | 0.64 | 0.51 |
| Diagonal, then at once the other way | 0.71 | 0.52 |
| Full speed and full turn | **0.85** | 0.53 |
| Commands stop coming (Nav2 crash, key let go) | **5.0** | 0.51 |

**Newer version (24 Dec): 0.5 is now the limit for everything together**, braking and curves too (Huy: normally 0.5, up to 0.75 only as a rare peak). 200 000 random commands: never above 0.50, the version before reached 0.66. The push also grows softly (`MAX_JERK`).

The table is from the first version. There, 4000 random commands gave at worst 0.70. All Nav2 goals were still reached. The stop from 0.5 m/s is as long as before (0.25 m).

## A. New file `lesson5_ws/src/rmitbot_controller/scripts/accel_limit.py`
```python
#!/usr/bin/env python3
# Last step before the wheels: whatever Nav2, the keyboard or the pad asks, the robot accelerates and brakes with 0.5 m/s^2 in total.
# [NOTE] Total = change of speed + turning while driving (speed x turn rate, the push you feel in a curve). Our hard limit is 0.75.
import math
import rclpy
from geometry_msgs.msg import TwistStamped

DT = 0.02           # s, 50 times a second
MAX_ACCEL = 0.5     # m/s^2, speeding up, braking and sideways together (ASM1 DI5)
MAX_JERK = 4.0      # m/s^3, how fast the push itself may grow: full push after 0.13 s, not at once. Costs 3 cm of stop distance
MAX_CURVE = 0.2     # m/s^2, speed x turn rate
MAX_SPEED = 0.5     # m/s (ASM1)
MAX_TURN_ACCEL = 1.0  # rad/s^2
TIMEOUT = 0.6       # s without a command: brake softly to 0


def main():
    rclpy.init()
    node = rclpy.create_node('accel_limit')
    pub = node.create_publisher(TwistStamped, 'cmd_vel', 10)
    asked = {'x': 0.0, 'y': 0.0, 'turn': 0.0, 'time': node.get_clock().now()}
    now = {'x': 0.0, 'y': 0.0, 'turn': 0.0}     # what we last sent to the wheels
    push = {'x': 0.0, 'y': 0.0}                 # and the acceleration at that moment

    def on_command(msg):
        t = msg.twist
        asked.update(x=t.linear.x, y=t.linear.y, turn=t.angular.z, time=node.get_clock().now())

    def step():
        x, y, turn = asked['x'], asked['y'], asked['turn']
        if (node.get_clock().now() - asked['time']).nanoseconds * 1e-9 > TIMEOUT:
            x = y = turn = 0.0

        # 1. Too fast, or too fast for this curve: slow down, but keep the same curve.
        speed = math.hypot(x, y)
        k = min(1.0, MAX_SPEED / max(speed, 1e-6))
        curve = speed * k * abs(turn)
        c = min(1.0, math.sqrt(MAX_CURVE / max(curve, 1e-6)))
        x, y, turn = x * k * c, y * k * c, turn * c

        # 2. Turn rate: ramp, and never more than the speed we have now allows.
        most = MAX_CURVE / max(math.hypot(now['x'], now['y']), 1e-6)
        turn = max(-most, min(most, turn))
        now['turn'] += max(-MAX_TURN_ACCEL * DT, min(MAX_TURN_ACCEL * DT, turn - now['turn']))

        # 3. Speed: ramp x and y together, so a diagonal start is not harder than a straight one.
        # The push grows and fades with MAX_JERK. sqrt(2 x jerk x what is missing): it fades early enough, so the speed does not overshoot.
        dx, dy = x - now['x'], y - now['y']
        missing = math.hypot(dx, dy)
        ux, uy = dx / max(missing, 1e-6), dy / max(missing, 1e-6)
        cx, cy = -now['turn'] * now['y'], now['turn'] * now['x']      # the push of the curve
        side = ux * cx + uy * cy
        most = -side + math.sqrt(max(0.0, side**2 + MAX_ACCEL**2 - cx**2 - cy**2))      # so much on top of the curve that together they are 0.5
        want = min(most, math.sqrt(2 * MAX_JERK * missing), missing / DT) / max(missing, 1e-6)
        ax, ay = dx * want - push['x'], dy * want - push['y']       # change of the push that we want ...
        r = min(1.0, MAX_JERK * DT / max(math.hypot(ax, ay), 1e-6))   # ... and how much of it is allowed in this step
        push['x'] += ax * r
        push['y'] += ay * r
        now['x'] += push['x'] * DT
        now['y'] += push['y'] * DT
        k = min(1.0, MAX_SPEED / max(math.hypot(now['x'], now['y']), 1e-6))
        now['x'], now['y'] = now['x'] * k, now['y'] * k

        out = TwistStamped()
        out.header.stamp = node.get_clock().now().to_msg()
        out.header.frame_id = 'base_footprint'
        out.twist.linear.x, out.twist.linear.y, out.twist.angular.z = now['x'], now['y'], now['turn']
        pub.publish(out)

    node.create_subscription(TwistStamped, 'cmd_vel_mux', on_command, 10)
    node.create_timer(DT, step)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
```
```bash
chmod +x lesson5_ws/src/rmitbot_controller/scripts/accel_limit.py
```

## B. `rmitbot_controller/CMakeLists.txt`
Add ` scripts/accel_limit.py` at the end of the `PROGRAMS ...` line.

## C. `rmitbot_navigation/launch/twistmux.launch.py`
**C1.** Find `('cmd_vel_out', 'cmd_vel')`, replace with `('cmd_vel_out', 'cmd_vel_mux')`.

**C2.** Above `return LaunchDescription([`:
```python
    # [NOTE] Last step before the wheels: never more than 0.5 m/s^2 in total, also when commands stop coming.
    accel_limit = Node(
        package=    'rmitbot_controller',
        executable= 'accel_limit.py',
        name=       'accel_limit',
        output=     'screen',
        parameters=[{"use_sim_time": True}],
    )
```
**C3.** In the list, under `twistmux_node,`: `        accel_limit,`

## D. Check
```bash
bash run_colcon.bash --lesson 5
```
```bash
bash claude_workspace/experiments/lesson5_nav/run.sh accel
```
(3 minutes, no windows, must end with PASS.) Then tell Claude: check and copy to lessons 6 and 10 (there with `use_sim_time` False).

## What you need to understand
- **The chain:** Nav2, keyboard, pad -> `twist_mux` picks one -> `/cmd_vel_mux` -> `accel_limit` -> `/cmd_vel` -> wheel controller.
- **Total acceleration** has two parts: the change of speed (at most 0.5) and the push in a curve = speed x turn rate (at most 0.2). They point in different directions, so the program works out how much is left in the direction it wants to go. Together 0.5 at most.
- **Driving fast and turning fast at once is not possible any more:** at 0.5 m/s at most 0.4 rad/s, at 0.2 m/s 1 rad/s, on the spot everything. Asked for more, it slows down
  and keeps the same curve.
- **Leave the wheel controller's 0.5 limits in the yaml:** they are the second safety net.

## What this cannot promise
- It limits what we **ask** of the wheels. Hitting something, driving over a door strip, the emergency stop or a pulled battery can give a higher spike. No software prevents that.
- If the ESP32 loses ROS, only the ESP32 can brake: the soft watchdog, `lessons_2-11_checklist.md`, L7-2 (0.5 m/s² with simulated motors).
- If `accel_limit` itself crashes, the wheel controller stops the wheels hard after 1 s.
- The real motors may overshoot. Measure it on the robot: push `/odom` and the IMU through the same check.
- "Total" is for the centre of the robot. Turning on the spot adds a little for a load that sits off centre.
