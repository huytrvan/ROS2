"""Plays the lidar and wheel positions of recorded tests to slam_toolbox alone, at the real speed, and measures how late map -> odom gets.
replay.py SLAM_YAML SECONDS BAG [BAG ...]     own ROS_DOMAIN_ID for every variant"""
import math, subprocess, sys, threading, time
import rclpy, rosbag2_py
from rclpy.serialization import deserialize_message
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy
from tf2_msgs.msg import TFMessage
from sensor_msgs.msg import LaserScan
rclpy.init(); n = rclpy.create_node('replay'); lag, last = [], [None]
pt, ps = n.create_publisher(TFMessage, '/tf', 100), n.create_publisher(LaserScan, '/scan', qos_profile_sensor_data)
pst = n.create_publisher(TFMessage, '/tf_static', QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
pose = [None]
def tf(m):
    for t in m.transforms:
        if t.header.frame_id == 'map': last[0] = t.header.stamp.sec + t.header.stamp.nanosec / 1e9; pose[0] = (t.transform.translation.x, t.transform.translation.y, 2 * math.degrees(math.atan2(t.transform.rotation.z, t.transform.rotation.w)))
n.create_subscription(TFMessage, '/tf', tf, 200)
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start()
p = subprocess.Popen(['/opt/ros/jazzy/lib/slam_toolbox/async_slam_toolbox_node', '--ros-args', '-r', '__node:=slam_toolbox', '--params-file', sys.argv[1], '-p', 'use_sim_time:=false'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)
from lifecycle_msgs.srv import ChangeState
from lifecycle_msgs.msg import Transition
c = n.create_client(ChangeState, '/slam_toolbox/change_state'); assert c.wait_for_service(30), 'no slam'
for tr in (1, 3):
    f = c.call_async(ChangeState.Request(transition=Transition(id=tr)))
    while not f.done(): time.sleep(.05)
    assert f.result().success, tr
static = TFMessage(); began = time.time(); cut = float(sys.argv[2]); used = 0
def cpu(): f = open(f'/proc/{p.pid}/stat').read().rsplit(')', 1)[1].split(); return (int(f[11]) + int(f[12])) / 100
c0 = cpu()
for bag in sys.argv[3:]:
    r = rosbag2_py.SequentialReader(); r.open(rosbag2_py.StorageOptions(uri=bag, storage_id='mcap'), rosbag2_py.ConverterOptions('', '')); t0 = None
    while r.has_next() and time.time() - began < cut:
        topic, data, t = r.read_next()
        if topic not in ('/tf', '/tf_static', '/scan'): continue
        if t0 is None: t0 = t / 1e9; w0 = time.time()
        d = t / 1e9 - t0 - (time.time() - w0)
        if d > 0: time.sleep(d)
        now = n.get_clock().now().to_msg()
        if topic == '/scan': m = deserialize_message(data, LaserScan); m.header.stamp = now; ps.publish(m)
        else:
            m = deserialize_message(data, TFMessage); m.transforms = [q for q in m.transforms if q.header.frame_id != 'map']
            for q in m.transforms: q.header.stamp = now
            if topic == '/tf_static': static.transforms += m.transforms; pst.publish(static)
            elif m.transforms: pt.publish(m)
        if last[0]: lag.append(time.time() - last[0])
lag.sort(); print(f'{sys.argv[1].split("/")[-1]:22s} late by: middle {lag[len(lag)//2]:.2f}  99% {lag[int(.99*len(lag))]:.2f}  99.9% {lag[int(.999*len(lag))]:.2f}  worst {lag[-1]:.2f} s, over 0: {100*sum(x > 0 for x in lag)/len(lag):.2f} %, processor {100*(cpu()-c0)/(time.time()-began):.0f} %, end correction {pose[0][0]:.2f} {pose[0][1]:.2f} {pose[0][2]:.1f}', flush=True)
p.kill()
