#!/usr/bin/env python3
"""Records one test drive on the Pi while ROS runs. It only listens, it never drives.
    python3 record.py NAME        for example: python3 record.py v1_forward_1
Start it while the robot stands still, drive, stop, wait 2 s, then Ctrl+C. Saves ~/results/DATE_NAME.csv, 50 lines a second."""
import math, os, re, sys, time
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, JointState

WHEELS = ['front_left', 'front_right', 'rear_left', 'rear_right']
COLUMNS = ['time_s', 'asked_x', 'asked_y', 'asked_turn', 'sent_x', 'sent_y', 'sent_turn', *WHEELS,
           'odom_x', 'odom_y', 'odom_yaw', 'imu_yaw', 'gyro_z']


def yaw(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y**2 + q.z**2))


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r'\w+', sys.argv[1]):
        sys.exit('Give the test a name with letters, numbers and _: python3 record.py v1_forward_1')
    folder = os.path.expanduser(os.environ.get('RESULTS', '~/results'))      # day.py gives every test its own folder
    os.makedirs(folder, exist_ok=True)
    path = folder + time.strftime(f'/%m%d_%H%M%S_{sys.argv[1]}.csv')
    rclpy.init()
    node = rclpy.create_node('record_test')
    now = dict.fromkeys(COLUMNS, '')                 # the newest value of everything, empty = nothing came yet
    count, start = [0], [None]
    file = open(path, 'w', buffering=1)              # each line is saved at once, also if the Wi-Fi drops
    file.write(','.join(COLUMNS) + '\n')

    def asked(m):
        now.update(asked_x=m.twist.linear.x, asked_y=m.twist.linear.y, asked_turn=m.twist.angular.z)

    def wheels(m):
        for name, speed in zip(m.name, m.velocity):
            if name.removesuffix('_wheel_joint') in WHEELS:
                now[name.removesuffix('_wheel_joint')] = speed

    def odom(m):
        p = m.pose.pose
        now.update(odom_x=p.position.x, odom_y=p.position.y, odom_yaw=yaw(p.orientation))

    def imu(m):
        now.update(imu_yaw=yaw(m.orientation), gyro_z=m.angular_velocity.z)

    def sent(m):                                     # the limiter sends 50 times a second: one line each
        stamp = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        start[0] = stamp if start[0] is None else start[0]
        now.update(time_s=stamp - start[0], sent_x=m.twist.linear.x, sent_y=m.twist.linear.y, sent_turn=m.twist.angular.z)
        file.write(','.join(v if v == '' else f'{v:.4f}' for v in now.values()) + '\n')
        count[0] += 1

    for kind, topic, what in ((TwistStamped, '/cmd_vel_mux', asked), (JointState, '/joint_states', wheels),
                              (Odometry, '/mecanum_drive_controller/odometry', odom), (Imu, '/imu_sensor_broadcaster/imu', imu),
                              (TwistStamped, '/rmitbot_controller/cmd_vel', sent)):
        node.create_subscription(kind, topic, what, qos_profile_sensor_data)

    def report():
        missing = [n for n in ('sent_x', 'front_left', 'odom_x', 'imu_yaw') if now[n] == '']
        print(f'\r{count[0]} lines' + (f', NOTHING YET FROM: {", ".join(missing)}' if missing else '') + ' ' * 20, end='', flush=True)
    node.create_timer(1.0, report)
    print('Recording. Ctrl+C when the robot has stood still for 2 s.')
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    file.close()
    print('\nSaved', path)


if __name__ == '__main__':
    main()
