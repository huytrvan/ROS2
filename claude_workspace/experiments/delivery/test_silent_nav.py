"""Nav2 falls silent while the robot drives 0.5 m/s, and at that moment somebody steps into its way. How close does it get?   (F85)
test_silent_nav.py DECIDE.PY ACCEL_LIMIT.PY     own ROS_DOMAIN_ID. Real programs, only the robot (it does what accel_limit.py says) and the lidar are pretended."""
import math, subprocess, sys, threading, time
import rclpy
from geometry_msgs.msg import TransformStamped, TwistStamped
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import StaticTransformBroadcaster
rclpy.init(); n = rclpy.create_node('pretend'); v, x, wall = [0.0], 0.0, 99.0
n.create_subscription(TwistStamped, 'cmd_vel', lambda m: v.__setitem__(0, m.twist.linear.x), 10)
cmd, odom, scan = n.create_publisher(TwistStamped, 'cmd_vel_unguarded', 10), n.create_publisher(Odometry, 'odom', 10), n.create_publisher(LaserScan, 'scan', qos_profile_sensor_data)
t = TransformStamped(); t.header.frame_id, t.child_frame_id, t.transform.rotation.w = 'base_footprint', 'laser_link', 1.0
b = StaticTransformBroadcaster(n); b.sendTransform(t)
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start()
ps = [subprocess.Popen([sys.executable, p], stdout=subprocess.DEVNULL) for p in sys.argv[1:3]]; time.sleep(4)
try:
    for silence, free in ((0.0, 0.75), (0.4, 0.75), (1.0, 0.75), (1.0, 0.65), (3.0, 3.0)):     # s without a command; m free in front of the robot when the thing appears
        x, wall, start, quiet, last, i = 0.0, 99.0, time.time(), None, time.time(), 0
        while True:
            time.sleep(max(0, start + i * 0.02 - time.time())); i += 1; now = time.time(); x += v[0] * (now - last); last = now
            o = Odometry(); o.pose.pose.position.x, o.pose.pose.orientation.w = x, 1.0; odom.publish(o)
            if quiet is None and now - start > 3: quiet, wall, at = now, x + 0.195 + free, x
            if i % 3 == 0 and (quiet is None or now - quiet >= silence):
                m = TwistStamped(); m.twist.linear.x = 0.5; cmd.publish(m)
            if i % 7 == 0:
                s = LaserScan(); s.header.frame_id, s.angle_min, s.angle_increment, s.range_min, s.range_max = 'laser_link', -math.pi, math.radians(1), .15, 12.
                s.ranges = [(wall - x) / math.cos(a) if abs((wall - x) * math.tan(a)) < .15 and math.cos(a) > 0 else math.inf for a in (math.radians(k - 180) for k in range(360))]; scan.publish(s)
            if quiet and now - quiet > 6: break
        print(f'silent {silence} s, {free} m free: drove on {x - at:.2f} m, ends {wall - x - 0.195:+.2f} m before it', flush=True)
        wall = 99.0
        for _ in range(100): cmd.publish(TwistStamped()); time.sleep(.02)
finally:
    for p in ps: p.kill()
