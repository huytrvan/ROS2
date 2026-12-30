#!/usr/bin/env python3
"""What did the map do? Needs ROS (VM or Pi).   python3 read_bag.py TEST_FOLDER [SECONDS]
Prints every SECONDS (default 5): where the EKF (wheels and gyro) and the map think the robot is. JUMP = the map suddenly moved the robot by more than 15 cm or 5 deg."""
import math, sys
import rosbag2_py
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

folder, every = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 5
reader = rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=f'{folder}/bag', storage_id='mcap'), rosbag2_py.ConverterOptions('', ''))
kinds = {t.name: get_message(t.type) for t in reader.get_all_topics_and_types() if t.name in ('/tf', '/delivery_step')}      # the others need packages that a laptop may not have
reader.set_filter(rosbag2_py.StorageFilter(topics=['/tf', '/delivery_step']))
place, start, shown, last = {}, None, -1e9, None
yaw = lambda q: 2 * math.atan2(q.z, q.w)
while reader.has_next():
    topic, data, t = reader.read_next()
    t /= 1e9
    start = start or t
    m = deserialize_message(data, kinds[topic])
    if topic == '/delivery_step':
        print(f'{t - start:6.1f} s  --> {m.data}')
        continue
    for q in m.transforms:
        place[q.header.frame_id, q.child_frame_id] = (q.transform.translation.x, q.transform.translation.y, yaw(q.transform.rotation))
    a, b = place.get(('map', 'odom')), place.get(('odom', 'base_footprint'))
    if not a or not b:
        continue
    spot = lambda m: (m[0] + math.cos(m[2]) * b[0] - math.sin(m[2]) * b[1], m[1] + math.sin(m[2]) * b[0] + math.cos(m[2]) * b[1])
    jump = last and (math.dist(spot(a), spot(last)) > 0.15 or abs(math.remainder(a[2] - last[2], 2 * math.pi)) > 0.09)
    if t - shown > every or jump:
        x, y = spot(a)
        print(f'{t - start:6.1f} s  EKF {b[0]:6.2f} {b[1]:6.2f} {math.degrees(math.remainder(b[2], 6.28318)):5.0f}   map {x:6.2f} {y:6.2f} {math.degrees(math.remainder(a[2] + b[2], 6.28318)):5.0f}   turned by the map {math.degrees(math.remainder(a[2], 6.28318)):4.0f} deg' + ('   JUMP' if jump else ''))
        shown = t
    last = a
