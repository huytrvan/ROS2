#!/usr/bin/env python3
# Where am I on the map, and what does the lidar see nearest, as seen from the robot? Once per second. Moves nothing.
# Use: here.py        The first three numbers are exactly what deliver.py wants: X Y YAW
import math
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformListener

rclpy.init()
node = rclpy.create_node('here')
tf = Buffer()
listener = TransformListener(tf, node)
last = {'scan': None}
node.create_subscription(LaserScan, 'scan', lambda m: last.update(scan=m), qos_profile_sensor_data)


def look(a, b):
    t = tf.lookup_transform(a, b, Time()).transform
    return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)


def tell():
    try:
        x, y, a = look('map', 'base_footprint')
        place = f'{x:.2f} {y:.2f} {math.degrees(math.remainder(a, 2 * math.pi)):.0f}'
    except Exception:
        place = 'no map yet'
    m, near = last['scan'], 'NO LIDAR'
    if m:
        try:
            lx, ly, la = look('base_footprint', m.header.frame_id)
            dots = [(lx + r * math.cos(la + m.angle_min + i * m.angle_increment), ly + r * math.sin(la + m.angle_min + i * m.angle_increment)) for i, r in enumerate(m.ranges) if math.isfinite(r) and r > 0]
            px, py = min(dots, key=lambda p: math.hypot(*p))
            way = math.degrees(math.atan2(py, px))
            side = 'FRONT' if abs(way) < 45 else 'BEHIND' if abs(way) > 135 else 'LEFT' if way > 0 else 'RIGHT'
            near = f'{math.hypot(px, py):.2f} m from the middle of the robot, {side} ({way:.0f} deg)'
        except Exception as e:
            near = f'lidar, but nothing seen ({type(e).__name__})'
    print(f'X Y YAW = {place}     nearest: {near}', flush=True)


node.create_timer(1.0, tell)
try:
    rclpy.spin(node)
except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
    pass
