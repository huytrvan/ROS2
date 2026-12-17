#!/usr/bin/env python3
"""Trapezoidal motion profile for the lift, on the robot side.

Anything that wants to move the lift (keyboard, Xbox pad, a script, Nav2) publishes the height it
wants (m above the lowest position) as std_msgs/Float64 on `goal_topic`. This node turns that goal
into a smooth setpoint (accelerate, cruise at lift_speed, brake) and publishes it to the
lift_controller. It is needed because gz_ros2_control only chases a position command
proportionally, with no motion profile.

Parameters (see config/rmitbot_controller.yaml, block `lift_ramp`):
    goal_topic, command_topic, lift_joint, lift_min, lift_max, lift_speed, lift_accel, lift_rate
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64, Float64MultiArray


class LiftRamp(Node):
    def __init__(self):
        super().__init__('lift_ramp')
        goal_topic = self.declare_parameter('goal_topic', '/lift_goal').value
        command_topic = self.declare_parameter('command_topic', '/lift_controller/commands').value
        self.joint = self.declare_parameter('lift_joint', 'lift_carriage_joint').value
        self.lift_min = self.declare_parameter('lift_min', 0.0).value      # m, floor of the command
        self.lift_max = self.declare_parameter('lift_max', 0.5).value      # m, top of the travel
        # self.speed = self.declare_parameter('lift_speed', 0.05).value      # m/s cruise
        self.speed = self.declare_parameter('lift_speed', 0.0225).value    # m/s cruise = ASM1 22.5 mm/s
        self.accel = self.declare_parameter('lift_accel', 0.1).value       # m/s^2 ramp up and down
        rate = self.declare_parameter('lift_rate', 50.0).value             # Hz
        self.dt = 1.0 / rate

        self.goal = None    # where we are asked to go
        self.cmd = None     # ramped setpoint sent to the controller (starts at the measured position)
        self.vel = 0.0      # speed of that setpoint

        self.pub = self.create_publisher(Float64MultiArray, command_topic, 10)
        self.create_subscription(Float64, goal_topic, self.on_goal, 10)
        self.create_subscription(JointState, 'joint_states', self.on_joint_states, 10)
        self.create_timer(self.dt, self.tick)
        self.get_logger().info(
            'lift ramp: %s -> %s, %.3f m/s, %.3f m/s^2' % (goal_topic, command_topic, self.speed, self.accel))

    def on_joint_states(self, js):
        # Start the ramp from where the lift really is, once, so the first goal does not jump.
        if self.cmd is None and self.joint in js.name:
            self.cmd = js.position[js.name.index(self.joint)]

    def on_goal(self, msg):
        self.goal = min(max(msg.data, self.lift_min), self.lift_max)

    def tick(self):
        if self.goal is None or self.cmd is None:
            return
        goal, cmd, v = self.goal, self.cmd, self.vel
        rem = goal - cmd
        if abs(rem) <= 1e-3 and abs(v) <= 2.0 * self.accel * self.dt:
            if cmd == goal:
                return                                # arrived and already published
            cmd, v = goal, 0.0
        else:
            d = 1.0 if rem > 0 else -1.0
            if v * d >= 0.0 and abs(rem) > v * v / (2.0 * self.accel):
                v = max(-self.speed, min(self.speed, v + d * self.accel * self.dt))   # speed up / cruise
            elif v * d < 0.0:
                v += d * self.accel * self.dt         # moving away from the goal: turn around
            else:
                v -= d * self.accel * self.dt         # inside braking distance: slow down
            new = cmd + v * self.dt
            if (goal - new) * rem <= 0.0:             # would overshoot: stop on the goal
                new, v = goal, 0.0
            cmd = new
        self.cmd, self.vel = cmd, v
        self.pub.publish(Float64MultiArray(data=[float(cmd)]))


def main():
    rclpy.init()
    node = LiftRamp()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
