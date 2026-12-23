#!/usr/bin/env python3
# [NOTE] Tilts the camera to find an AprilTag at any height, then keeps it in the middle of the picture.
import rclpy
from rclpy.node import Node
from apriltag_msgs.msg import AprilTagDetectionArray
from std_msgs.msg import Float64MultiArray

UP, DOWN = -0.5, 0.8         # rad, same limits as in rmitbot_ros2_control.xacro (+ = down)
STEP = 0.02                  # rad per 0.05 s while searching = 0.4 rad/s
MIDDLE, FOCAL = 240, 528     # pixels: half the picture height, and fy from /camera/camera_info


class TagTilt(Node):
    def __init__(self):
        super().__init__('tag_tilt')
        self.angle = 0.0
        self.step = STEP
        self.no_tag = 0      # timer ticks since the last tag
        self.pub = self.create_publisher(Float64MultiArray, '/camera_tilt_controller/commands', 10)
        self.create_subscription(AprilTagDetectionArray, '/detections', self.on_tags, 10)
        self.create_timer(0.05, self.on_timer)

    def on_tags(self, msg):
        if msg.detections:
            self.no_tag = 0
            tag = min(msg.detections, key=lambda t: t.id)     # several tags in view: stay with one, the lowest number
            offset = tag.centre.y - MIDDLE                   # + = the tag is below the middle
            self.angle += 0.3 * offset / FOCAL               # pixels / focal length = angle; 0.3 = no overshoot

    def on_timer(self):
        self.no_tag += 1
        if self.no_tag > 20:                                 # no tag for 1 s: sweep up and down
            self.angle += self.step
            if self.angle > DOWN or self.angle < UP:
                self.step = -self.step
        self.angle = max(UP, min(DOWN, self.angle))
        self.pub.publish(Float64MultiArray(data=[self.angle]))


rclpy.init()
rclpy.spin(TagTilt())