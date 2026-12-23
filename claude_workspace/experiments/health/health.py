#!/usr/bin/env python3
# Is every sensor still telling the truth? Watches lidar, gyro, wheels and commands and names what is wrong on /health ("ok" or the problems).
# Four questions per sensor: does it still talk, is the value possible, is it stuck, does it agree with the others?
# Give it the gyro as it comes (/imu_raw), not after gyro_zero.py: that one says exactly 0 while parked, which looks stuck.
# The limits: LIMITS below, each with "healthy" (worst seen in our recorded drives) next to it. How they were chosen: ../../methods/faults.md
import math
import numpy as np

LIMITS = {                      #  limit   healthy drives (Gazebo) / where the limit comes from
    'silent': 0.5,              # s        lidar 0.14, wheels and gyro 0.02 to 0.1. At 0.5 m/s the robot drives 25 cm blind in this time
    'lidar missing': 0.5,       # part     0.08 (bench: 0.08). Half the beams gone = covered, dirty or glass all round
    'lidar covered': 0.2,       # part     0.00. Beams shorter than 20 cm: something lies on it
    'lidar stuck': 0.5,         # part     0.08. Exactly the same distance as in the last picture: real beams always tremble by a mm
    'speed': 0.75,              # m/s      0.50. Nav2's cap is 0.5
    'turn': 4.0,                # rad/s    Nav2's cap is 1.5
    'gyro stuck': 1.0,          # s        exactly the same number for so long: a real gyro always trembles
    'gyro against wheels': 0.4, # rad/s    for 1 s: a wheel slips or stands still, or the gyro is wrong
    'not moving': 0.15,         # m/s      told to drive this much more than the wheels turn, for 1.5 s
    'gyro drift': 0.01,         # rad/s    average over some seconds while parked: 0.01 is 34 deg wrong after a minute. Real gyros need their zero measured at every start
    'four wheels': 0.08,        # m/s      0.00 in Gazebo (perfect wheels): this one must come from the real robot. Front pair against rear pair, for 1 s: four wheels, but only three ways to move, so one of them is wrong
    'moved while parked': 0.1,  # rad/s    gyro turns, wheels do not, no command, for 0.5 s: somebody pushes or carries it
}

WHEELS = ['front_left_wheel_joint', 'front_right_wheel_joint', 'rear_left_wheel_joint', 'rear_right_wheel_joint']


class Health:
    def __init__(self):
        self.last = {}          # sensor -> time of its last message
        self.since = {}         # problem -> since when it is seen
        self.scan = self.gyro = None
        self.gyro_same = 0.0
        self.turn = {'gyro': 0.0, 'wheels': 0.0}
        self.v = self.want = 0.0
        self.drift, self.parked_since = 0.0, None
        self.pairs = 0.0

    def hold(self, name, bad, t, seconds):      # a problem counts only when it lasts: one bad message is no reason to stop
        if not bad:
            self.since.pop(name, None)
        elif t - self.since.setdefault(name, t) >= seconds:
            return [name]
        return []

    def lidar(self, t, ranges):
        self.last['lidar'] = t
        r = np.nan_to_num(np.asarray(ranges, float), posinf=0.0)
        same = 0.0 if self.scan is None or len(self.scan) != len(r) else ((r == self.scan) & (r > 0)).sum() / max(1, (r > 0).sum())
        self.scan = r
        return (self.hold('lidar: most beams missing', (r <= 0).mean() > LIMITS['lidar missing'], t, 1.0)
                + self.hold('lidar: covered', ((r > 0) & (r < 0.2)).mean() > LIMITS['lidar covered'], t, 1.0)
                + self.hold('lidar: stuck picture', same > LIMITS['lidar stuck'], t, 0.4))

    def imu(self, t, z):
        self.last['gyro'] = t
        if z != self.gyro:
            self.gyro, self.gyro_same = z, t
        self.turn['gyro'] += 0.2 * (z - self.turn['gyro'])
        return (self.hold('gyro: impossible value', not abs(z) < LIMITS['turn'], t, 0.1)      # "not <" also catches nan
                + self.hold('gyro: stuck', t - self.gyro_same > LIMITS['gyro stuck'], t, 0.0) + self.compare(t))

    def wheels(self, t, vx, vy, wz):
        self.last['wheels'] = t
        self.v = math.hypot(vx, vy)
        self.turn['wheels'] += 0.1 * (wz - self.turn['wheels'])
        return (self.hold('wheels: impossible speed', not (self.v < LIMITS['speed'] and abs(wz) < LIMITS['turn']), t, 0.1)
                + self.hold('wheels: do not follow', self.want - self.v > LIMITS['not moving'], t, 1.5))

    def four_wheels(self, t, fl, fr, rl, rr):    # wheel speeds in m/s
        self.pairs += 0.1 * ((fl + fr - rl - rr) / 2 - self.pairs)
        return self.hold('wheels: one of the four is wrong', abs(self.pairs) > LIMITS['four wheels'], t, 1.0)

    def command(self, t, vx, vy, wz):
        self.want, self.want_turn, self.last_command = math.hypot(vx, vy), abs(wz), t
        return []

    def compare(self, t):
        g, w = self.turn['gyro'], self.turn['wheels']
        parked = self.v < 0.02 and abs(w) < 0.02 and (self.want < 0.02 and getattr(self, 'want_turn', 0) < 0.02 or t - getattr(self, 'last_command', 0) > 1)
        if not parked:
            self.drift, self.parked_since = 0.0, None
        elif self.parked_since is None:
            self.parked_since = t
        else:
            self.drift += 0.005 * (self.gyro - self.drift)       # 100 messages a second: the average of about 2 s
        return (self.hold('gyro: drifts', abs(self.drift) > LIMITS['gyro drift'], t, 3.0) + self.hold('gyro and wheels disagree', abs(g - w) > LIMITS['gyro against wheels'], t, 1.0)
                + self.hold('pushed or carried', parked and abs(g) > LIMITS['moved while parked'], t, 0.5))

    def silent(self, t):
        return [f'{k}: silent' for k, last in self.last.items() if t - last > LIMITS['silent']]


def main():                     # as a ROS node
    import rclpy
    from geometry_msgs.msg import TwistStamped
    from nav_msgs.msg import Odometry
    from rclpy.qos import qos_profile_sensor_data as fast
    from sensor_msgs.msg import Imu, JointState, LaserScan
    from std_msgs.msg import String
    rclpy.init()
    node, h, found = rclpy.create_node('health'), Health(), {}
    now = lambda: node.get_clock().now().nanoseconds / 1e9      # our own clock: works also when a sensor's clock is wrong
    keep = lambda problems: [found.__setitem__(p, now()) for p in problems]
    node.create_subscription(LaserScan, 'scan', lambda m: keep(h.lidar(now(), m.ranges)), fast)
    node.create_subscription(Imu, 'imu', lambda m: keep(h.imu(now(), m.angular_velocity.z)), fast)
    node.create_subscription(Odometry, 'odom', lambda m: keep(h.wheels(now(), m.twist.twist.linear.x, m.twist.twist.linear.y, m.twist.twist.angular.z)), fast)
    node.create_subscription(TwistStamped, 'cmd_vel', lambda m: h.command(now(), m.twist.linear.x, m.twist.linear.y, m.twist.angular.z), fast)
    def joints(m):
        v = dict(zip(m.name, m.velocity))
        keep(h.four_wheels(now(), *[0.0485 * v[k] for k in WHEELS]) if all(k in v for k in WHEELS) else [])
    node.create_subscription(JointState, 'joint_states', joints, fast)
    pub = node.create_publisher(String, 'health', 10)

    def tell():
        keep(h.silent(now()))
        bad = [p for p, t in found.items() if now() - t < 1.0]
        pub.publish(String(data=', '.join(bad) or 'ok'))
    node.create_timer(0.1, tell)
    rclpy.spin(node)


if __name__ == '__main__':
    main()
