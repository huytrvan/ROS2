"""Does decide.py back into somebody who walks into the shadow of the mast?
test_walk_behind.py DECIDE.PY SPEED STOP [ANGLE [ASIDE]]     own ROS_DOMAIN_ID. The robot goes from x = 0 to its dock at x = -0.7 as line_up() does, 0.15 m/s, and turns there from ANGLE to 0 deg. It starts ASIDE m beside the line. A leg (10 cm) comes from the left, walks SPEED m/s along x = -0.6
and stops at y = STOP (0 = right behind the robot, -3 = walks past). It is told to go on until it has stood still for 1.5 s. KEEP=1: for 23 s. Only robot, leg and lidar (50 deg behind hidden, 8% lost) are pretended."""
import math, os, random, subprocess, sys, threading, time
import rclpy
from geometry_msgs.msg import TransformStamped, TwistStamped
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import StaticTransformBroadcaster
speed, stop, angle, aside = [float(q) for q in sys.argv[2:]] + [0.0] * (6 - len(sys.argv))
rclpy.init(); n = rclpy.create_node('pretend'); v = [0.0, 0.0, 0.0]
n.create_subscription(TwistStamped, 'cmd_vel_mux', lambda m: v.__setitem__(slice(3), (m.twist.linear.x, m.twist.linear.y, m.twist.angular.z)), 10)
cmd, odom, scan = n.create_publisher(TwistStamped, 'cmd_vel_unguarded', 10), n.create_publisher(Odometry, 'odom', 10), n.create_publisher(LaserScan, 'scan', qos_profile_sensor_data)
t = TransformStamped(); t.header.frame_id, t.child_frame_id, t.transform.rotation.w, t.transform.translation.x = 'base_footprint', 'laser_link', 1.0, .12
b = StaticTransformBroadcaster(n); b.sendTransform(t)
threading.Thread(target=lambda: rclpy.spin(n), daemon=True).start()
p = subprocess.Popen([sys.executable, sys.argv[1]], stdout=subprocess.DEVNULL); time.sleep(4)
try:
    x, y, a, place, since = 0.0, aside, math.radians(angle), (9.0, 0.0, 0.0), 0.0; close = mine = 9.0; still = longest = 0.0; gave_up = False; start = last = time.time(); i = 0; leg = 2.0
    go = 3.0 - (2.0 / speed - 1.5)                   # the leg is behind the robot about 1.5 s after the robot starts
    while time.time() - start < 26:
        time.sleep(max(0, start + i * .02 - time.time())); i += 1; now = time.time(); d, last = now - last, now
        x += (v[0] * math.cos(a) - v[1] * math.sin(a)) * d; y += (v[0] * math.sin(a) + v[1] * math.cos(a)) * d; a += v[2] * d
        if math.dist(place[:2], (x, y)) > .01 or abs(place[2] - a) > .02: place, since = (x, y, a), now
        if now - start > go + (.0 if go > 0 else -go): leg = max(stop, leg - speed * d)
        f, l = math.cos(a) * (-.6 - x) + math.sin(a) * (leg - y), -math.sin(a) * (-.6 - x) + math.cos(a) * (leg - y); gap = math.hypot(max(abs(f) - .195, 0), max(abs(l) - .205, 0)) - .05
        close = min(close, gap)
        if math.hypot(v[0], v[1]) > .01: mine = min(mine, gap)        # while the robot itself drives
        still = now - since if now - start > 3.5 else 0.0; longest = max(longest, still); gave_up |= still > 1.5 and 'KEEP' not in os.environ
        o = Odometry(); o.pose.pose.position.x, o.pose.pose.position.y, o.pose.pose.orientation.z, o.pose.pose.orientation.w = x, y, math.sin(a / 2), math.cos(a / 2); odom.publish(o)
        if i % 3 == 0:
            m = TwistStamped(); ahead, left = math.cos(a) * (-.7 - x) - math.sin(a) * y, -math.sin(a) * (-.7 - x) - math.cos(a) * y; k = min(1., .15 / max(math.hypot(ahead, left), 1e-6))
            if now - start > 3 and not gave_up: m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = k * ahead, k * left, max(-.6, min(.6, -a))
            cmd.publish(m)
        if i % 7 == 0:
            s = LaserScan(); s.header.frame_id, s.angle_min, s.angle_increment, s.range_min, s.range_max = 'laser_link', -math.pi, math.radians(.5), .15, 12.
            lx, ly = x + .12 * math.cos(a), y + .12 * math.sin(a); far, to = math.hypot(-.6 - lx, leg - ly), math.atan2(leg - ly, -.6 - lx) - a
            s.ranges = [math.inf if random.random() < .08 else math.nan if abs(k - 360) > 310 else far - .05 if abs(math.remainder(math.radians(k / 2 - 180) - to, 2 * math.pi)) < .05 / far else 3. for k in range(720)]; scan.publish(s)
    print(f'leg {speed} m/s, stops at {stop}, robot from {angle:.0f} deg, {aside} m aside: robot drove {-x:.2f} m back, nearest {close:+.2f} m, nearest while the robot drove {mine:+.2f} m, stood still up to {longest:.1f} s', flush=True)
finally:
    p.kill()
