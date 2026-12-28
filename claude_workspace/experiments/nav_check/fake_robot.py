# fake_robot.py : a point robot that follows /rmitbot_controller/cmd_vel exactly, in an empty 10 x 10 m room with one box. Gives odom, TF, map, scan. Sends one Nav2 goal.
import math, time, rclpy, numpy as np
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from geometry_msgs.msg import TwistStamped, Twist, TransformStamped, PoseStamped
from nav_msgs.msg import Odometry, OccupancyGrid
from sensor_msgs.msg import LaserScan
from nav2_msgs.action import NavigateToPose
from tf2_ros import TransformBroadcaster
BOX = (1.2, 1.8, -0.6, 0.3); GOAL = (3.0, 0.5)
def wall(x, y): return abs(x) > 4.9 or abs(y) > 4.9 or (BOX[0] < x < BOX[1] and BOX[2] < y < BOX[3])
class F(Node):
    def __init__(s):
        super().__init__('fake_robot'); s.p = [0., 0., 0.]; s.v = [0., 0., 0.]; s.log = []; s.nav = s.mux = 0; s.near = 9.; s.last = 0.
        s.tf = TransformBroadcaster(s); s.od = s.create_publisher(Odometry, '/odometry/filtered', 10); s.sc = s.create_publisher(LaserScan, '/scan', qos_profile_sensor_data)
        s.mp = s.create_publisher(OccupancyGrid, '/map', QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        s.create_subscription(TwistStamped, '/rmitbot_controller/cmd_vel', s.cmd, 10); s.create_subscription(Twist, '/cmd_vel', lambda m: setattr(s, 'nav', s.nav + 1), 10)
        s.create_subscription(TwistStamped, '/cmd_vel_mux', lambda m: setattr(s, 'mux', s.mux + 1), 10)
        m = OccupancyGrid(); m.header.frame_id = 'map'; m.info.resolution = .05; m.info.width = m.info.height = 200; m.info.origin.position.x = m.info.origin.position.y = -5.; m.info.origin.orientation.w = 1.
        m.data = [100 if wall(-5 + (i % 200 + .5) * .05, -5 + (i // 200 + .5) * .05) else 0 for i in range(40000)]; s.mp.publish(m)
        s.create_timer(.02, s.step); s.create_timer(.1, s.scan)
    def cmd(s, m): s.v = [m.twist.linear.x, m.twist.linear.y, m.twist.angular.z]; s.log.append((time.time(), *s.v))
    def step(s):
        x, y, a = s.p; vx, vy, w = s.v; d = .02; s.p = [x + (vx * math.cos(a) - vy * math.sin(a)) * d, y + (vx * math.sin(a) + vy * math.cos(a)) * d, a + w * d]
        t = s.get_clock().now().to_msg(); T = []
        for f, c, q in (('map', 'odom', (0., 0., 0.)), ('odom', 'base_footprint', s.p), ('base_footprint', 'laser_link', (0., 0., 0.))):
            k = TransformStamped(); k.header.stamp = t; k.header.frame_id = f; k.child_frame_id = c; k.transform.translation.x, k.transform.translation.y = float(q[0]), float(q[1]); k.transform.rotation.z = math.sin(q[2] / 2); k.transform.rotation.w = math.cos(q[2] / 2); T.append(k)
        s.tf.sendTransform(T); o = Odometry(); o.header.stamp = t; o.header.frame_id = 'odom'; o.child_frame_id = 'base_footprint'; o.pose.pose.position.x, o.pose.pose.position.y = s.p[:2]
        o.pose.pose.orientation = T[1].transform.rotation; o.twist.twist.linear.x, o.twist.twist.linear.y, o.twist.twist.angular.z = s.v; s.od.publish(o)
        dx = max(BOX[0] - s.p[0], 0, s.p[0] - BOX[1]); dy = max(BOX[2] - s.p[1], 0, s.p[1] - BOX[3]); s.near = min(s.near, math.hypot(dx, dy))
    def scan(s):
        m = LaserScan(); m.header.stamp = s.get_clock().now().to_msg(); m.header.frame_id = 'laser_link'; m.angle_min = -math.pi; m.angle_increment = math.pi / 90; m.angle_max = math.pi - m.angle_increment; m.range_min = .15; m.range_max = 12.; r = np.arange(.15, 8, .04); out = []
        for i in range(180):
            a = s.p[2] + m.angle_min + i * m.angle_increment; X = s.p[0] + r * math.cos(a); Y = s.p[1] + r * math.sin(a)
            h = (abs(X) > 4.9) | (abs(Y) > 4.9) | ((X > BOX[0]) & (X < BOX[1]) & (Y > BOX[2]) & (Y < BOX[3])); out.append(float(r[h.argmax()]) if h.any() else float('inf'))
        m.ranges = out; s.sc.publish(m)
rclpy.init(); n = F(); c = ActionClient(n, NavigateToPose, 'navigate_to_pose'); t0 = time.time(); res = None; h = None
def spin(sec, stop=lambda: False):
    e = time.time() + sec
    while time.time() < e and not stop(): rclpy.spin_once(n, timeout_sec=.05)
while time.time() - t0 < 30 and not (h and h.accepted):
    spin(1); 
    if c.server_is_ready():
        g = NavigateToPose.Goal(); g.pose = PoseStamped(); g.pose.header.frame_id = 'map'; g.pose.pose.position.x, g.pose.pose.position.y = GOAL; g.pose.pose.orientation.w = 1.
        f = c.send_goal_async(g); spin(3, f.done); h = f.result() if f.done() else None
print('goal accepted' if h and h.accepted else 'GOAL NOT ACCEPTED', 'after %.0f s' % (time.time() - t0)); t1 = time.time()
if h and h.accepted: r = h.get_result_async(); spin(35, r.done); print('result', {4: 'SUCCEEDED', 5: 'CANCELED', 6: 'ABORTED'}.get(r.result().status, '?') if r.done() else 'NOT FINISHED', 'after %.1f s' % (time.time() - t1))
spin(1.5); L = np.array(n.log) if n.log else np.zeros((2, 4)); v = np.hypot(L[:, 1], L[:, 2]); k = 5; dt = L[k:, 0] - L[:-k, 0]; ac = np.hypot(L[k:, 1] - L[:-k, 1], L[k:, 2] - L[:-k, 2]) / np.maximum(dt, .05)
print('messages: Nav2 /cmd_vel %d, after twist_mux %d, to the wheels %d' % (n.nav, n.mux, len(n.log))); print('end %.2f %.2f (goal %.1f %.1f), closest to the box %.2f m (middle of the robot), top speed %.2f m/s, hardest push %.2f m/s2, backwards at most %.2f m/s, top turn %.2f rad/s' % (*n.p[:2], *GOAL, n.near, v.max(), ac.max(), -min(0, L[:, 1].min()), abs(L[:, 3]).max()))
