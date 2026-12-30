import rclpy, time, sys, os
from tf2_msgs.msg import TFMessage
rclpy.init(); n = rclpy.create_node('lag'); d = {}
def cb(m):
    now = n.get_clock().now().nanoseconds / 1e9
    for t in m.transforms: d.setdefault((t.header.frame_id, t.child_frame_id), []).append(now - t.header.stamp.sec - t.header.stamp.nanosec / 1e9)
n.create_subscription(TFMessage, '/tf', cb, 100); e = time.monotonic() + 15
while time.monotonic() < e: rclpy.spin_once(n, timeout_sec=.1)
for k, v in d.items(): v.sort(); print(k, len(v), 'per 15 s; age (s): middle %.3f, 99%% %.3f, worst %.3f' % (v[len(v)//2], v[int(len(v)*.99)], v[-1]))
