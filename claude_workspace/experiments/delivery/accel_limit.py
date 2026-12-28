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
MAX_TURN = 1.5      # rad/s, turning on the spot. The keyboard can ask for more with every press of 'e'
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
        turn = max(-MAX_TURN, min(MAX_TURN, turn))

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
