# drives 4 s forward, stops, 4 s sideways, stops; compares Gazebo's true way with what the wheels say
import math, sys, threading, time, rclpy
from geometry_msgs.msg import TwistStamped; from nav_msgs.msg import Odometry; from rclpy.qos import qos_profile_sensor_data
from gz.transport13 import Node; from gz.msgs10.pose_v_pb2 import Pose_V
rclpy.init(); n = rclpy.create_node('slip'); n.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=True)]); true, odom = [], []
pub = n.create_publisher(TwistStamped, 'cmd_vel', 10)
n.create_subscription(Odometry, 'odom', lambda m: odom.append((m.header.stamp.sec + m.header.stamp.nanosec/1e9, m.pose.pose.position.x, m.pose.pose.position.y, math.hypot(m.twist.twist.linear.x, m.twist.twist.linear.y))), qos_profile_sensor_data)
def cb(m):
    for p in m.pose:
        if p.name == 'rmitbot': true.append((m.header.stamp.sec + m.header.stamp.nsec/1e9, p.position.x, p.position.y, 2*math.atan2(p.orientation.z, p.orientation.w)))
g = Node(); g.subscribe(Pose_V, '/world/ward/pose/info', cb); threading.Thread(target=rclpy.spin, args=(n,), daemon=True).start()
def go(x, y, seconds):
    t0 = true[-1][0]
    while true[-1][0] < t0 + seconds: m = TwistStamped(); m.header.stamp = n.get_clock().now().to_msg(); m.twist.linear.x, m.twist.linear.y = float(x), float(y); pub.publish(m); time.sleep(.05)
end = time.time() + 40
while (not true or not odom) and time.time() < end: time.sleep(.2)
time.sleep(6)
for name, x, y in (('forward', .5, 0.), ('sideways', 0., .5)):
    go(0, 0, 1); a, oa = true[-1], odom[-1]; go(x, y, 4); b, ob = true[-1], odom[-1]; go(0, 0, 4); c, oc = true[-1], odom[-1]; d = lambda p, q: math.hypot(q[1] - p[1], q[2] - p[2])
    v = max(d(p, q)/(q[0] - p[0]) for p, q in zip(true, true[10:]) if a[0] < p[0] < c[0] and q[0] > p[0])
    print(f'friction {sys.argv[1]:4s} {name:8s}: top speed {v:.2f} m/s, stops within {d(b, c)*100:3.0f} cm (the wheels say {d(ob, oc)*100:3.0f}), whole way {d(a, c)*100:3.0f} cm (the wheels say {d(oa, oc)*100:3.0f}), turned {math.degrees(c[3] - a[3]):+.1f} deg', flush=True)
import os; os._exit(0)
