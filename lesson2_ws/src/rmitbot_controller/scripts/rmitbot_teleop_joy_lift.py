#!/usr/bin/env python3
"""Xbox pad buttons for the lift: hold LB + Y to raise, hold LB + A to lower, let go to stop.

Hold-to-run, not one step per press: the lift is a crushing hazard (see ASM1 Proposal, DI6), so it
only moves while a person holds both buttons, and stops when either is released. LB is the same
enable button the drive needs (xbox_teleop.yaml), so a bumped button alone does nothing.
The tray moves only when the robot is parked (see ASM1 Proposal, DI5): a press is ignored while
the base moves, and a running lift stops if the base starts to move.

Publishes the wanted height (m above the lowest position) as std_msgs/Float64 on /lift_goal;
the lift_ramp node turns it into a smooth setpoint (accelerate, cruise 22.5 mm/s, brake).

Parameters (config/xbox_teleop.yaml, block rmitbot_teleop_joy_lift):
    enable_button, raise_button, lower_button, lift_joint, lift_topic, lift_min, lift_max,
    lift_accel, parked_speed, parked_turn
"""
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Joy, JointState
from std_msgs.msg import Float64


class JoyLift(Node):
    def __init__(self):
        super().__init__('rmitbot_teleop_joy_lift')
        p = self.declare_parameter
        self.enable = p('enable_button', 6).value     # LB
        self.raise_btn = p('raise_button', 4).value   # Y
        self.lower_btn = p('lower_button', 0).value   # A
        self.joint = p('lift_joint', 'lift_carriage_joint').value
        topic = p('lift_topic', '/lift_goal').value
        self.lift_min = p('lift_min', 0.0).value      # m, = lift_ramp lift_min
        self.lift_max = p('lift_max', 0.5).value      # m, = lift_ramp lift_max
        self.accel = p('lift_accel', 0.1).value       # m/s^2, = lift_ramp lift_accel (for the stop point)
        self.parked_speed = p('parked_speed', 0.02).value   # m/s, below this the base counts as parked
        self.parked_turn = p('parked_turn', 0.05).value     # rad/s

        self.pub = self.create_publisher(Float64, topic, 10)
        self.create_subscription(Joy, 'joy', self.on_joy, 10)
        self.create_subscription(JointState, 'joint_states', self.on_joint_states, 10)
        self.create_subscription(Odometry, 'odom', self.on_odom, 10)
        self.pos = None       # measured lift height
        self.vel = 0.0        # measured lift speed
        self.parked = True
        self.moving = 0       # +1 raising, -1 lowering, 0 stopped (what we last asked for)
        self.get_logger().info('Xbox lift: hold LB (%d) + Y (%d) to raise, LB + A (%d) to lower, release to stop'
                               % (self.enable, self.raise_btn, self.lower_btn))

    def on_joint_states(self, js):
        if self.joint in js.name:
            i = js.name.index(self.joint)
            self.pos = js.position[i]
            if i < len(js.velocity):
                self.vel = js.velocity[i]

    def on_odom(self, m):
        t = m.twist.twist
        self.parked = (abs(t.linear.x) < self.parked_speed and abs(t.linear.y) < self.parked_speed
                       and abs(t.angular.z) < self.parked_turn)
        if self.moving and not self.parked:
            self.get_logger().warn('Base is moving: lift stopped (the tray moves only when parked)')
            self.stop()

    def pressed(self, joy, b):
        return 0 <= b < len(joy.buttons) and joy.buttons[b] == 1

    def on_joy(self, joy):
        # joy_node repeats the same message at 20 Hz while a button is held, so act on changes only.
        want = 0
        if self.pressed(joy, self.enable):
            up, down = self.pressed(joy, self.raise_btn), self.pressed(joy, self.lower_btn)
            want = 1 if up and not down else -1 if down and not up else 0
        if want == self.moving:
            return
        if want == 0:
            self.stop()
        elif self.pos is None:
            self.get_logger().warn('No lift position on /joint_states yet: lift not moved')
        elif not self.parked:
            self.get_logger().warn('Base is moving: park first (the tray moves only when parked)',
                                   throttle_duration_sec=2.0)
        else:
            self.moving = want
            self.send(self.lift_max if want > 0 else self.lift_min)

    def stop(self):
        # Stop where the ramp can stop: measured height plus the braking distance v^2 / (2 a),
        # so the lift_ramp node brakes smoothly instead of turning back.
        if self.pos is not None:
            self.send(self.pos + self.vel * abs(self.vel) / (2.0 * self.accel))
        self.moving = 0

    def send(self, goal):
        goal = min(max(goal, self.lift_min), self.lift_max)
        self.pub.publish(Float64(data=float(goal)))


def main():
    rclpy.init()
    node = JoyLift()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
