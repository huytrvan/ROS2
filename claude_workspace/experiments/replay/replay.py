#!/usr/bin/env python3
"""A real delivery again through decide.py, without the robot: how often does it stop for nobody?
    python3 replay.py RUN_FOLDER [decide.py ...]       RUN_FOLDER has bag/ in it (on the Pi: ~/results/MMDD_HHMMSS_test)
Put other versions of decide.py behind it to compare them on the same recording.
Limit: the robot moves as it did then. Only the decisions are new. So it shows false stops, not the new driving time."""
import glob, importlib.util, math, os, sys, types
import numpy as np, rclpy, rosbag2_py
from geometry_msgs.msg import TransformStamped
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = os.path.join(HERE, '../../../rmit_ros2_ws/src/rmitbot_navigation/scripts/decide.py')
TOPICS = ['/tf', '/tf_static', '/odometry/filtered', '/scan', '/plan', '/speed_limit', '/cmd_vel_navigation', '/delivery_step']


def turned(t):
    return 2 * math.atan2(t.rotation.z, t.rotation.w)


class Places:                       # answers decide.py's questions to TF from the recording
    def __init__(self):
        self.known = {}

    def lookup_transform(self, a, b, _):
        if b == 'laser_link':       # lidar on the robot, base_footprint and base_link are the same place
            a = 'base_link'
        if (a, b) in self.known:
            return self.known[a, b]
        t, back = self.known[b, a].transform, TransformStamped()
        w, x, y = turned(t), t.translation.x, t.translation.y
        back.transform.rotation.z, back.transform.rotation.w = math.sin(-w / 2), math.cos(w / 2)
        back.transform.translation.x, back.transform.translation.y = -math.cos(w) * x - math.sin(w) * y, math.sin(w) * x - math.cos(w) * y
        return back


def replay(run, program):
    spec = importlib.util.spec_from_file_location('decide', program)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    node, clock, places, out, rows = module.Decide(), [0.0], Places(), [], []
    node.now, node.tf = lambda: clock[0], places
    node.get_logger = lambda: types.SimpleNamespace(info=lambda text: None)
    node.safe = types.SimpleNamespace(publish=lambda m: out.append(math.hypot(m.twist.linear.x, m.twist.linear.y)))
    bag = rosbag2_py.SequentialReader()
    bag.open(rosbag2_py.StorageOptions(uri=f'{run}/bag', storage_id='mcap'), rosbag2_py.ConverterOptions('', ''))
    kind = {t.name: t.type for t in bag.get_all_topics_and_types()}
    bag.set_filter(rosbag2_py.StorageFilter(topics=[t for t in TOPICS if t in kind]))
    tick, started, last, switched = None, False, 1, 0
    while bag.has_next():
        name, raw, t = bag.read_next()
        t, m = t / 1e9, deserialize_message(raw, get_message(kind[name]))
        tick = tick or t
        while tick <= t:            # its own timer, ten times a second
            clock[0] = tick
            node.step()
            switched += started and (node.move == 1) != (last == 1)
            last, tick = node.move, tick + 0.1
        clock[0] = t
        if name.startswith('/tf'):
            places.known.update({(q.header.frame_id, q.child_frame_id): q for q in m.transforms})
        elif name == '/odometry/filtered':
            node.odom(m)
        elif name == '/scan' and ('base_link', 'laser_link') in places.known:
            node.scan(m)
        elif name == '/plan':
            node.path = m
        elif name == '/speed_limit':
            node.limit = m.speed_limit or math.inf
        elif name == '/delivery_step':
            started = True
        elif name == '/cmd_vel_navigation':
            want = math.hypot(m.twist.linear.x, m.twist.linear.y)
            node.nav(m.twist)
            out.clear()
            node.guard(m)
            if started and out:
                rows.append((t, want, out[-1], node.move))
    node.destroy_node()
    q = np.array(rows)
    dt, drives = np.minimum(np.diff(q[:, 0], append=q[-1, 0]), 0.2), q[:, 1] > 0.1
    person, near = drives & (q[:, 3] != 1), drives & (q[:, 2] < 0.5 * q[:, 1])
    print(f'{os.path.basename(run.rstrip("/")):20s} {os.path.basename(program):20s} Nav2 wants to drive {dt[drives].sum():5.1f} s, held back {dt[person | near].sum():4.1f} s '
          f'(person rule {dt[person].sum():4.1f} s, distance {dt[near].sum():4.1f} s), wait / go on switched {switched} times', flush=True)


rclpy.init()
for version in sys.argv[2:] or [NOW]:
    replay(sys.argv[1], version)
