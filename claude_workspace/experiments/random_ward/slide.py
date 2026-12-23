#!/usr/bin/env python3
"""Slides the robot sideways into (or out of) a narrow aisle. Nav2 first parks it in front of the aisle, already turned; then this keeps it in the middle between the racks with the lidar, not with the map,
because the robot's idea of its place on the map is up to 15 cm wrong while the aisle leaves only 7 cm on each side.   ok = Slide(node, tf_buffer).go(x, y, yaw)      x, y, yaw = goal on the map"""
import math, time
import numpy as np
from geometry_msgs.msg import Twist
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
LIDAR_X = .12                        # the lidar sits 12 cm in front of the robot's middle
FAST, SLOW = .15, .04                # m/s sideways (ASM1: at most 0.2 m/s on approach)
clip = lambda v, m: max(-m, min(m, v))
class Slide:
    def __init__(self, node, tf):
        self.tf, self.points = tf, None
        self.out = node.create_publisher(Twist, 'cmd_vel_navigation_unstamped', 1)
        node.create_subscription(LaserScan, 'scan', self.scan, qos_profile_sensor_data)
    def scan(self, m):               # lidar points as x (forward) and y (left) from the robot's middle
        r = np.array(m.ranges); a = m.angle_min + np.arange(len(r))*m.angle_increment; ok = np.isfinite(r) & (r > m.range_min) & (r < 2)
        self.points = np.c_[LIDAR_X + r[ok]*np.cos(a[ok]), r[ok]*np.sin(a[ok])]
    def drive(self, x=0.0, y=0.0, turn=0.0): t = Twist(); t.linear.x, t.linear.y, t.angular.z = float(x), float(y), float(turn); self.out.publish(t)
    def gap(self, side, far):        # free way in front (f) and behind (b) of the robot's middle, just beside the robot where it slides to
        p = self.points; s = p[:, 1]*side; x = p[(s > .2) & (s < far), 0]; f, b = np.sort(x[(x > 0) & (x < .45)]), np.sort(-x[(x <= 0) & (x > -.45)])
        return (f[2] if len(f) > 5 else None), (b[2] if len(b) > 5 else None)                      # the third nearest point: one wrong point does no harm
    def go(self, x, y, yaw, limit=90):
        side, half, end = 0, .26, time.time() + limit
        while time.time() < end:
            time.sleep(.05); q = self.tf.lookup_transform('map', 'base_footprint', Time()).transform; now = 2*math.atan2(q.rotation.z, q.rotation.w)
            dx, dy = x - q.translation.x, y - q.translation.y; ahead, left = dx*math.cos(now) + dy*math.sin(now), -dx*math.sin(now) + dy*math.cos(now)      # the goal, seen from the robot
            off = (yaw - now + math.pi) % (2*math.pi) - math.pi
            if not side and abs(off) > .1: self.drive(turn=clip(1.5*off, .5)); continue                                                                       # first turn, then slide
            side = side or math.copysign(1, left); left *= side                                                                                              # left = metres still to slide
            if left < .02: self.drive(); return abs(ahead) < .2
            f, b = self.gap(side, .7); middle = 0
            if f and b and f + b > .4: half, middle = (f + b)/2, (f - b)/2
            elif f and not b: middle = f - half                              # only one rack to be seen: keep half the aisle away from it
            elif b and not f: middle = half - b
            p = self.points; s = p[:, 1]*side; somebody = ((abs(p[:, 0]) < .1) & (s > .2) & (s < left + .27)).sum() > 2      # anything in the way, up to where the robot wants to stop: wait outside until it is gone
            straight = abs(middle) < .03 and abs(off) < .05
            self.drive(clip(middle, .08), side*max(SLOW, min(FAST, left)) if straight and not somebody else 0, clip(1.5*off, .3))
        self.drive(); return False
