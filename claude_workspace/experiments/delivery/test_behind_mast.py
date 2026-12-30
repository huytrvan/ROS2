"""Does decide.py back into something that the mast hides?   (F93)
test_behind_mast.py DECIDE.PY     own ROS_DOMAIN_ID. The robot turns 180 deg on the spot, a post 0.6 m in front of it ends up behind the mast. Then it is told to drive 0.15 m/s backwards.
Only the robot (it does what decide.py says) and the lidar (50 deg behind it hidden, 8% of the beams lost) are pretended."""
import math, random, subprocess, sys, threading, time
import rclpy
from geometry_msgs.msg import TransformStamped, TwistStamped
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import StaticTransformBroadcaster
rclpy.init(); n = rclpy.create_node('pretend'); v = [0.0, 0.0, 0.0]
n.create_subscription(TwistStamped, 'cmd_vel_mux', lambda m: v.__setitem__(slice(3), (m.twist.linear.x, m.twist.linear.y, m.twist.angular.z)), 10)
cmd, odom, scan = n.create_publisher(TwistStamped, 'cmd_vel_unguarded', 10), n.create_publisher(Odometry, 'odom', 10), n.create_publisher(LaserScan, 'scan', qos_profile_sensor_data)
t = TransformStamped(); t.header.frame_id, t.child_frame_id, t.transform.rotation.w, t.transform.translation.x = 'base_footprint', 'laser_link', 1.0, .12
b = StaticTransformBroadcaster(n); b.sendTransform(t)
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start()
try:
    for post in (True, False):
        p = subprocess.Popen([sys.executable, sys.argv[1]], stdout=subprocess.DEVNULL); time.sleep(4)
        x = y = a = 0.0; close = 9.0; start = last = time.time(); i = 0
        while time.time() - start < 14:
            time.sleep(max(0, start + i * .02 - time.time())); i += 1; now = time.time(); d, last = now - last, now
            x += (v[0] * math.cos(a) - v[1] * math.sin(a)) * d; y += (v[0] * math.sin(a) + v[1] * math.cos(a)) * d; a += v[2] * d
            u, w = math.cos(a) * (.6 - x) - math.sin(a) * y, -math.sin(a) * (.6 - x) - math.cos(a) * y; close = min(close, math.hypot(max(abs(u) - .195, 0), max(abs(w) - .205, 0)) - .05)      # post of 10 cm to the outline of the robot
            o = Odometry(); o.pose.pose.position.x, o.pose.pose.position.y, o.pose.pose.orientation.z, o.pose.pose.orientation.w = x, y, math.sin(a / 2), math.cos(a / 2); odom.publish(o)
            if i % 3 == 0:
                m = TwistStamped(); left = math.pi - a
                if now - start > 1: m.twist.angular.z = max(-.6, min(.6, left)); m.twist.linear.x = -.15 if left < .05 else 0.
                cmd.publish(m)
            if i % 7 == 0:
                s = LaserScan(); s.header.frame_id, s.angle_min, s.angle_increment, s.range_min, s.range_max = 'laser_link', -math.pi, math.radians(1), .15, 12.
                lx, ly = x + .12 * math.cos(a), y + .12 * math.sin(a); far, to = math.hypot(.6 - lx, -ly), math.atan2(-ly, .6 - lx) - a
                s.ranges = [math.inf if random.random() < .08 else math.nan if abs(k - 180) > 155 else far - .05 if post and abs(math.remainder(math.radians(k - 180) - to, 2 * math.pi)) < .06 / far else math.inf for k in range(360)]; scan.publish(s)
        print(f'{"post 0.6 m away" if post else "nothing there"}: turned {math.degrees(a):.0f} deg, drove {x:.2f} m back and {abs(y):.2f} m aside' + (f', nearest to the post {close:+.2f} m' if post else ''), flush=True); p.kill()
finally:
    p.kill()
