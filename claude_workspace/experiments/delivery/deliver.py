#!/usr/bin/env python3
# One delivery, step by step as in the ASM1 Proposal (Concept of operations, Table 3). The same program for Gazebo and the robot.
# Use: deliver.py X Y YAW [DOCK_X DOCK_Y DOCK_YAW]    where to park outside the room: metres on the map, YAW in degrees (facing the door), DOCK_YAW in radians
import math
import sys
import time
import rclpy
from rclpy.utilities import remove_ros_args
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from rclpy.time import Time
from geometry_msgs.msg import PoseStamped, Twist
from lifecycle_msgs.srv import GetState
from nav2_msgs.msg import SpeedLimit
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Float64, String
from tf2_ros import Buffer, TransformListener

WORDS = remove_ros_args(sys.argv)
DOCK = tuple(map(float, WORDS[4:7])) or (0.0, 0.0, 0.0)      # x, y, yaw (radians) on the saved map. Without: the map starts at the dock
TIME_LIMIT = 300        # s for one try. Not less: in a busy corridor it stops for many people, that is not "blocked"
BLOCKED_WAIT = 60       # s, then one more try (ASM1 Table 3)
DETOUR = 4.0            # m, the way suddenly gets this much longer: something blocks it ...
DETOUR_WAIT = 10        # s, ... wait, look again, and only then go round. Often it was only people
BADGE_WAIT = 120        # s for the nurse to tap the badge (ASM1 Table 3)
LIFT_WAIT = 40          # s, the lift needs 4 to 22 s
APPROACH = 1.5          # m before the goal: slow down
SLOW = 0.2              # m/s on the approach (ASM1 DI6)
ROOM = 0.33             # m from the middle of the robot to the nearest thing. Below 0.30 Nav2 thinks it has hit something and finds no way
DOCK_TAG, TAG_AWAY = 'tag36h11:16', 1.5     # the AprilTag straight in front of the docked robot, as high as the camera, and m from it to the middle of the robot

# [NOTE] Without this option Ctrl+C would end ROS at once and the robot could not be sent home any more.
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
nav = BasicNavigator()
seen = {'lift': None, 'lid closed': None, 'badge': None, 'health': 'ok', 'health at': None, 'scan': None}     # the last message of the second ESP32 and of health.py
nav.create_subscription(String, 'lift_state', lambda m: seen.update({'lift': m.data}), 10)            # up, down, moving, fault
nav.create_subscription(Bool, 'lid_closed', lambda m: seen.update({'lid closed': m.data}), 10)
nav.create_subscription(String, 'badge', lambda m: seen.update({'badge': m.data}), 10)
nav.create_subscription(String, 'health', lambda m: seen.update({'health': m.data, 'health at': now()}), 10)      # 'ok' or what is wrong
nav.create_subscription(LaserScan, 'scan', lambda m: seen.update({'scan': m}), qos_profile_sensor_data)
lift_goal = nav.create_publisher(Float64, 'lift_goal', 10)
speed_limit = nav.create_publisher(SpeedLimit, 'speed_limit', 10)
lock = nav.create_publisher(Bool, 'lid_locked', 10)
wheels = nav.create_publisher(Twist, 'cmd_vel_navigation_unstamped', 10)       # the same way as Nav2, which is silent then
tf = Buffer()
listener = TransformListener(tf, nav)
step_pub = nav.create_publisher(String, 'delivery_step', QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))


def now():                  # s, the ROS clock: Gazebo's time in the simulation (often slower), the normal time on the robot
    return nav.get_clock().now().nanoseconds / 1e9


def step(text):             # for the display, the base station and the log
    seen['step'] = text
    nav.info(text)
    step_pub.publish(String(data=text))


def wait_for(check, seconds=math.inf):
    end = now() + seconds
    while now() < end:
        rclpy.spin_once(nav, timeout_sec=0.1)
        if check():
            return True
    return False


def tray(where):            # 'up' or 'down'. True = its limit switch says it is there
    seen['lift'] = None
    end = now() + LIFT_WAIT
    while now() < end and seen['lift'] != 'fault':
        lift_goal.publish(Float64(data=9.0 if where == 'up' else 0.0))      # again and again: a message can get lost. 9 = all the way: lift_ramp.py stops at lift_max
        if wait_for(lambda: seen['lift'] in (where, 'fault'), 1) and seen['lift'] == where:
            return True
    return False


def wrong():                # '' = all sensors are fine
    if seen['health at'] and now() - seen['health at'] > 1.0:
        return 'no health messages'
    return '' if seen['health'] == 'ok' else seen['health']


def check_up():             # [NOTE] Never drive with a broken sensor: stand still until all are fine again, for 3 s without a break
    before = seen['step']
    step('Stop: ' + wrong())
    if not wait_for(lambda: not wrong(), 30) or wait_for(wrong, 3):
        step('Fault: ' + (wrong() or 'comes and goes') + ', needs help')
        seen['badge'] = None
        wait_for(lambda: seen['badge'] and not wrong())       # a person looked at it and tapped a badge
    step(before)


def where():                # x, y and yaw of the robot on the map. None = not known at the moment
    try:
        t = tf.lookup_transform('map', 'base_footprint', Time())
    except Exception:
        return None
    if now() - Time.from_msg(t.header.stamp).nanoseconds / 1e9 > 1.0:       # an old place: something has stopped
        return None
    t = t.transform
    return t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)


def see_dock_tag():         # where the tag is, seen from the robot (m ahead, m left). None = not in the picture now, or no camera
    try:
        t = tf.lookup_transform('base_footprint', DOCK_TAG, Time())
    except Exception:
        return None
    return t.transform.translation if now() - Time.from_msg(t.header.stamp).nanoseconds / 1e9 < 0.5 else None


def line_up(x, y, yaw):     # Nav2 stops within 20 cm and any angle. From there slide and turn at the same time to the exact place, until it stands still
    still, end, place = now(), now() + 20, (math.inf, 0.0, 0.0)
    while now() < end and now() - still < 1.5 and not wrong():
        wait_for(lambda: False, 0.05)       # 20 times a second is enough
        here = where()
        if here is None:
            wheels.publish(Twist())
            continue
        a = here[2]
        if math.dist(here[:2], place[:2]) > 0.01 or abs(math.remainder(a - place[2], 2 * math.pi)) > 0.02:
            place, still = here, now()      # it still moves
        dx, dy, turn = x - here[0], y - here[1], math.remainder(yaw - a, 2 * math.pi)
        ahead, left = math.cos(a) * dx + math.sin(a) * dy, math.cos(a) * dy - math.sin(a) * dx
        tag = see_dock_tag() if (x, y, yaw) == DOCK else None
        if tag:             # [NOTE] The camera is more exact than the map here. Only its distances: the angle of a flat tag seen from the front is poor, the lidar knows that better
            ahead, left = tag.x - TAG_AWAY * math.cos(turn), tag.y - TAG_AWAY * math.sin(turn)
        k = min(1.0, 0.15 / max(math.hypot(ahead, left), 1e-6))      # at most 0.15 m/s
        m = Twist()
        m.linear.x, m.linear.y = k * ahead, k * left
        m.angular.z = max(-0.6, min(0.6, turn))
        wheels.publish(m)
    wheels.publish(Twist())


def nearest():              # the nearest thing the lidar sees: m ahead and m left of the middle of the robot. None = no picture yet
    try:
        t = tf.lookup_transform('base_footprint', seen['scan'].header.frame_id, Time()).transform
    except Exception:
        return None
    m, turned = seen['scan'], 2 * math.atan2(t.rotation.z, t.rotation.w)
    spots = [(t.translation.x + r * math.cos(turned + m.angle_min + i * m.angle_increment),
              t.translation.y + r * math.sin(turned + m.angle_min + i * m.angle_increment)) for i, r in enumerate(m.ranges) if m.range_min < r < 2.0]
    return min(spots, key=lambda q: math.hypot(*q), default=None)


def make_room():            # [NOTE] A slip on a door strip can leave it against the frame. Nav2 then finds no way at all: first slide slowly away from what is too close
    end = now() + 8
    while now() < end:
        rclpy.spin_once(nav, timeout_sec=0.05)
        q = nearest()
        if q is None or math.hypot(*q) > ROOM:
            break
        m = Twist()
        m.linear.x, m.linear.y = -0.05 * q[0] / math.hypot(*q), -0.05 * q[1] / math.hypot(*q)
        wheels.publish(m)
    wheels.publish(Twist())


def drive(x, y, yaw, waits=2):      # True = arrived. waits: so often it waits before a detour
    if not tray('down'):    # [NOTE] Every drive starts with the tray surely down, also the second try
        fault('lift')
    make_room()
    goal = PoseStamped()
    goal.header.frame_id = 'map'
    goal.pose.position.x, goal.pose.position.y = x, y
    goal.pose.orientation.z, goal.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    nav.clearGlobalCostmap()    # a new drive looks afresh: what blocked the way last time may be gone. During a drive nothing is forgotten (nav_to_pose.xml)
    nav.feedback = None     # else the first one still belongs to the last drive
    if not nav.goToPose(goal):
        return False
    start, slow, left = now(), False, math.inf
    while not nav.isTaskComplete():
        if wrong():
            nav.cancelTask()
            check_up()
            return drive(x, y, yaw, waits)
        there = nav.getFeedback()
        if now() - start > TIME_LIMIT:
            nav.cancelTask()
        if there and there.navigation_time.sec >= 2 and there.distance_remaining > 0:      # 0 = Nav2 has no path at the moment, not "arrived"
            longer, left = there.distance_remaining - left > DETOUR, there.distance_remaining
            if longer and waits:
                before = seen['step']
                step('Way blocked: wait 10 s')
                nav.cancelTask()
                wait_for(lambda: False, DETOUR_WAIT)
                step(before)
                return drive(x, y, yaw, waits - 1)
            near = there.distance_remaining < APPROACH
            if near and not slow:
                step('Approach, 0.2 m/s')
            slow = near
        speed_limit.publish(SpeedLimit(speed_limit=SLOW if slow else 0.0))      # 0 = no limit
    speed_limit.publish(SpeedLimit(speed_limit=0.0))
    at = where()            # [NOTE] Do not trust Nav2's "succeeded" alone: once it said so 5 m away, because it still had the route of the last goal
    if nav.getResult() != TaskResult.SUCCEEDED or at is None or math.dist(at[:2], (x, y)) > 0.5:
        return False
    line_up(x, y, yaw)
    return True


def lid_used(seconds=math.inf):     # True = someone opened the lid and closed it again. Only here it is unlocked: who comes before the tray is up has to wait
    lock.publish(Bool(data=False))
    used = wait_for(lambda: seen['lid closed'] is False, seconds)
    wait_for(lambda: seen['lid closed'])
    lock.publish(Bool(data=True))
    return used


def fault(text):            # ASM1 Table 3, scenario 3. It still goes home (below) if the tray is surely down, else it stays and waits for people
    step('Fault: ' + text)
    sys.exit(1)


# [NOTE] Not nav.waitUntilNav2Active(): it asks once and waits for ever when the answer gets lost (seen 23 Dec 2026).
ready = nav.create_client(GetState, 'bt_navigator/get_state')
while True:
    answer = ready.call_async(GetState.Request())
    rclpy.spin_until_future_complete(nav, answer, timeout_sec=2)
    if answer.done() and answer.result().current_state.label == 'active':
        break
    time.sleep(1)
wait_for(lambda: now() > 0)     # in the simulation the clock is 0 until its first message: a time limit counted from 0 ends far too early
room = float(WORDS[1]), float(WORDS[2]), math.radians(float(WORDS[3]))
delivered = False

try:
    step('Load')            # at the same time: the tray goes up and the pharmacist, called by the base station, fetches the medicine
    if not tray('up'):
        fault('lift')
    lid_used()              # the pharmacist fills the box
    step('Lower tray')
    if not tray('down'):
        fault('lift')
    step('Drive to ward')
    arrived = drive(*room)
    if not arrived:
        step('Blocked: wait 60 s')
        wait_for(lambda: False, BLOCKED_WAIT)
        step('Try again')
        arrived = drive(*room)
    if arrived:
        step('Raise tray')  # the base station calls the nurse now, not only when the tray is up
        if not tray('up'):
            fault('lift')
        seen['badge'] = None
        step('Badge')
        if wait_for(lambda: seen['badge'], BADGE_WAIT):
            step('Pick up')
            delivered = lid_used(BADGE_WAIT)      # the nurse takes the item
except KeyboardInterrupt:
    nav.info('Ctrl+C: delivery called off, going home')
finally:                    # [NOTE] Runs in every case: delivered, blocked, nobody came, an error above, or Ctrl+C.
    nav.cancelTask()        # after Ctrl+C or an error Nav2 still drives to the room
    wheels.publish(Twist())
    if seen['lid closed'] is False:      # Ctrl+C while somebody has a hand in the box
        step('Close the lid')
        wait_for(lambda: seen['lid closed'])
    lock.publish(Bool(data=True))
    step('Lower tray')
    if not tray('down'):
        fault('lift')
    step('Return')
    try:
        while not drive(*DOCK):
            step('Cannot reach the dock: trying again')
            wait_for(lambda: False, 10)
        step('Delivered' if delivered else 'Not delivered')
    except KeyboardInterrupt:       # Ctrl+C a second time: stop here. Without this Nav2 drives on although this program has ended
        nav.cancelTask()
        wheels.publish(Twist())
        step('Stopped by hand')
