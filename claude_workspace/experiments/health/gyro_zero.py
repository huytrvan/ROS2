#!/usr/bin/env python3
# A gyro always reports a tiny turn, even when the robot stands still. While it is loaded for 2 minutes that adds up to 15 or 25 deg, and then it cannot leave the dock (F51).
# When the wheels have stood still for a second, the gyro must say 0: what it says instead is its error. Take it off, also later while driving.   /imu_raw + /odom -> /imu
import rclpy
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu

STILL = 1.0         # s without any wheel movement
PUSHED = 0.05       # rad/s: more than any gyro error, so somebody really turns the robot. Let that through

rclpy.init()
node = rclpy.create_node('gyro_zero')
pub = node.create_publisher(Imu, 'imu', 10)
error, moved_at = 0.0, 0.0
now = lambda: node.get_clock().now().nanoseconds / 1e9


def wheels(m):
    global moved_at
    v = m.twist.twist
    if abs(v.linear.x) + abs(v.linear.y) + abs(v.angular.z) > 0.002:
        moved_at = now()


def gyro(m):
    global error
    z = m.angular_velocity.z
    if now() - moved_at > STILL and abs(z - error) < PUSHED:
        error += 0.01 * (z - error)         # the average of about the last 100 messages
        m.angular_velocity.z = 0.0
    else:
        m.angular_velocity.z = z - error
    pub.publish(m)


node.create_subscription(Odometry, 'odom', wheels, qos_profile_sensor_data)
node.create_subscription(Imu, 'imu_raw', gyro, qos_profile_sensor_data)
rclpy.spin(node)
