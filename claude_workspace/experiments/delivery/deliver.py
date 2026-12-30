#!/usr/bin/env python3
# One delivery, step by step as in the ASM1 Proposal (Concept of operations, Table 3). The same program for Gazebo and the robot.
# Use: deliver.py X Y YAW [DOCK_X DOCK_Y DOCK_YAW]    where to park outside the room: metres on the map, YAW in degrees (facing the door), DOCK_YAW in radians
import math
import os
import signal
import sys
import time
import rclpy
from rclpy.utilities import remove_ros_args
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from rclpy.time import Time
from action_msgs.srv import CancelGoal
from geometry_msgs.msg import PoseStamped, Twist
from lifecycle_msgs.srv import GetState
from nav2_msgs.msg import SpeedLimit
from nav_msgs.msg import Path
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
RAISE_AT = min(1.0, float(os.environ.get('RAISE_AT', 0)))    # m before the ward: the tray starts to rise. 0 = only when parked (ASM1 DI5, DI6, O5). Only the test `early` sets 1.0. Not more: before that it still brakes from 0.5 to 0.2 m/s
TURN_AT = 0.9           # m before the dock: from here line_up() turns and slides at the same time. The last part is backwards, nose out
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
cancel_all = nav.create_client(CancelGoal, 'navigate_to_pose/_action/cancel_goal')
wheels = nav.create_publisher(Twist, 'cmd_vel_navigation_unstamped', 10)       # the same way as Nav2, which is silent then
tf = Buffer()
listener = TransformListener(tf, nav)
route = nav.create_publisher(Path, 'plan', 10)
step_pub = nav.create_publisher(String, 'delivery_step', QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))


def now():                  # s, the ROS clock: Gazebo's time in the simulation (often slower), the normal time on the robot
    return nav.get_clock().now().nanoseconds / 1e9


presses = []                # Ctrl+C that nobody has looked at yet


def ctrl_c(*_):             # [NOTE] Only a note, listen() looks at it. An error in the middle of a ROS call can leave its lock closed: then this program hears nothing any more
    presses.append(1)
    if len(presses) > 2:    # nobody looks: something hangs
        raise KeyboardInterrupt


signal.signal(signal.SIGINT, ctrl_c)


def listen(seconds):        # let the messages in. All waiting goes through here
    rclpy.spin_once(nav, timeout_sec=seconds)
    if presses:
        presses.pop()
        raise KeyboardInterrupt


def halt():
    nav.cancelTask()
    rclpy.spin_until_future_complete(nav, cancel_all.call_async(CancelGoal.Request()), timeout_sec=2)       # an empty request = every goal, also one that Nav2 has only just got
    wheels.publish(Twist())


def step(text):             # for the display, the base station and the log
    seen['step'] = text
    nav.info(text)
    step_pub.publish(String(data=text))


def wait_for(check, seconds=math.inf):
    end = now() + seconds
    while now() < end:
        listen(0.1)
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
    route.publish(Path())       # an empty route: decide.py must not push the robot along Nav2's old one now. It still keeps the distance
    still, end, place = now(), now() + 20, (math.inf, 0.0, 0.0)
    while now() < end and now() - still < 1.5 and not wrong():
        wait_for(lambda: False, 0.05)       # 20 times a second is enough
        here = where()
        if here is None:        # SLAM is late: wait for it, this is not "stands still"
            wheels.publish(Twist())
            still = now()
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


def spots():                # everything the lidar sees within 2 m: m ahead and m left of the middle of the robot
    try:
        t = tf.lookup_transform('base_footprint', seen['scan'].header.frame_id, Time()).transform
    except Exception:       # no picture yet
        return []
    m, turned = seen['scan'], 2 * math.atan2(t.rotation.z, t.rotation.w)
    return [(t.translation.x + r * math.cos(turned + m.angle_min + i * m.angle_increment),
             t.translation.y + r * math.sin(turned + m.angle_min + i * m.angle_increment)) for i, r in enumerate(m.ranges) if m.range_min < r < 2.0]


def dock_taken():           # something stands in the dock, as far as the lidar sees
    here = where()
    if here is None:        # not known = not free
        return True
    dx, dy, a = DOCK[0] - here[0], DOCK[1] - here[1], here[2]
    dock = math.cos(a) * dx + math.sin(a) * dy, math.cos(a) * dy - math.sin(a) * dx
    return any(math.dist(q, dock) < 0.3 for q in spots())


def make_room():            # [NOTE] A slip on a door strip can leave it against the frame. Nav2 then finds no way at all: first slide slowly away from what is too close
    end = now() + 8
    while now() < end:
        listen(0.05)
        q = min(spots(), key=lambda q: math.hypot(*q), default=None)      # the nearest thing
        if q is None or math.hypot(*q) > ROOM:
            break
        m = Twist()
        m.linear.x, m.linear.y = -0.05 * q[0] / math.hypot(*q), -0.05 * q[1] / math.hypot(*q)
        wheels.publish(m)
    wheels.publish(Twist())


def into_dock():            # turn on the way, the last part backwards. True = it stands in the dock, nose out
    x, y, yaw = DOCK
    wait_for(where, 3)
    at = where()
    if at is None:
        return False
    look = math.atan2(y - at[1], x - at[0])       # the direction to the dock
    if math.dist(at[:2], (x, y)) > 0.15 and abs(math.remainder(at[2] - look, 2 * math.pi)) > math.pi / 2:      # its back is to the dock already: turn round and look first
        line_up(at[0], at[1], look)
        wait_for(where, 3)
        at = where()
        if at is None or abs(math.remainder(at[2] - look, 2 * math.pi)) > 0.5:      # somebody right beside it: it may not turn
            return False
    if dock_taken():        # do not turn the back to somebody who stands there
        return False
    line_up(*DOCK)
    if wrong():
        return False
    wait_for(where, 3)
    at, tag = where(), see_dock_tag()
    if at:
        turn = math.remainder(yaw - at[2], 2 * math.pi)
        off = math.hypot(tag.x - TAG_AWAY * math.cos(turn), tag.y - TAG_AWAY * math.sin(turn)) if tag else math.dist(at[:2], (x, y))
        if off < 0.15 and abs(turn) < 0.2:
            return True
    # somebody stood in the way. Go 0.6 m in front of the dock and look at it: the lidar cannot see it past the mast
    line_up(x + 0.6 * math.cos(yaw), y + 0.6 * math.sin(yaw), yaw + math.pi)
    return False


def drive(x, y, yaw, waits=2, raise_tray=False):      # True = arrived. waits: so often it waits before a detour. raise_tray: already on the slow approach
    if not tray('down'):    # [NOTE] Every drive starts with the tray surely down, also the second try
        fault('lift')
    speed_limit.publish(SpeedLimit(speed_limit=0.0))
    if wrong():
        check_up()
    make_room()
    wait_for(where, 3)
    at = where()
    if (x, y, yaw) == DOCK and at and math.dist(at[:2], DOCK[:2]) < TURN_AT + 0.1:      # a second try: already in front of it
        return into_dock()
    goal = PoseStamped()
    goal.header.frame_id = 'map'
    goal.pose.position.x, goal.pose.position.y = x, y
    goal.pose.orientation.z, goal.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    nav.clearGlobalCostmap()    # a new drive looks afresh: what blocked the way last time may be gone. During a drive nothing is forgotten (nav_to_pose.xml)
    nav.feedback = None     # else the first one still belongs to the last drive
    if not nav.goToPose(goal):
        return False
    start, slow, since, left, rising = now(), False, math.inf, math.inf, False
    while not nav.isTaskComplete():
        listen(0)
        if wrong():
            nav.cancelTask()
            check_up()
            return drive(x, y, yaw, waits, raise_tray)
        if rising and seen['lift'] == 'fault':
            halt()
            fault('lift')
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
                return drive(x, y, yaw, waits - 1, raise_tray)
            near = there.distance_remaining < APPROACH
            if near and not slow:
                step('Approach, 0.2 m/s')
                since = now()
            at = where()
            if raise_tray and slow and now() - since > 1 and there.distance_remaining < RAISE_AT and at and math.dist(at[:2], (x, y)) < RAISE_AT:      # both: Nav2 can still have the route of the last goal. 1 s: braking from 0.5 to 0.2 m/s
                rising = True
            slow = near or rising       # [NOTE] Once the tray goes up it stays slow until the tray is down again, also when the way gets longer once more
            if rising:
                lift_goal.publish(Float64(data=9.0))      # again and again, as in tray(). That it is up is only checked when the robot stands
            if (x, y, yaw) == DOCK and there.distance_remaining < TURN_AT and at and math.dist(at[:2], DOCK[:2]) < TURN_AT + 0.1:      # both: Nav2 can still have the route of the last goal
                nav.cancelTask()
                if not wait_for(nav.isTaskComplete, 3):       # else both send commands to the wheels
                    halt()
                    return False
                speed_limit.publish(SpeedLimit(speed_limit=0.0))
                return into_dock()
        speed_limit.publish(SpeedLimit(speed_limit=SLOW if slow else 0.0))      # 0 = no limit
    if not rising:          # else decide.py could slide aside fast with the tray up
        speed_limit.publish(SpeedLimit(speed_limit=0.0))
    wait_for(where, 3)      # [NOTE] SLAM on the Pi can be up to 2 s late with the place on the map. Without this line that counted as "not arrived" (F85)
    at = where()            # [NOTE] Do not trust Nav2's "succeeded" alone: once it said so 5 m away, because it still had the route of the last goal
    if nav.getResult() != TaskResult.SUCCEEDED or at is None or math.dist(at[:2], (x, y)) > 0.5:
        return False
    if (x, y, yaw) == DOCK:
        return into_dock()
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
    listen(0)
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
    arrived = drive(*room, raise_tray=True)
    if not arrived:
        step('Blocked: wait 60 s')
        wait_for(lambda: False, BLOCKED_WAIT)
        step('Try again')
        arrived = drive(*room, raise_tray=True)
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
    try:
        halt()              # after Ctrl+C or an error Nav2 still drives to the room
        listen(0)           # a second Ctrl+C has already come? Then stop here, do not move the tray
        if seen['lid closed'] is False:      # Ctrl+C while somebody has a hand in the box
            step('Close the lid')
            wait_for(lambda: seen['lid closed'])
        lock.publish(Bool(data=True))
        step('Lower tray')
        if not tray('down'):
            fault('lift')
        step('Return')
        while not drive(*DOCK):
            step('Cannot reach the dock: trying again')
            wait_for(lambda: False, 10)
        step('Delivered' if delivered else 'Not delivered')
        wait_for(lambda: False, 1)      # [NOTE] A program that ends at once can lose its last message
    except (KeyboardInterrupt, Exception) as e:      # Ctrl+C a second time, or any error: stop here
        nav.info(f'stopped by {e!r}')
        halt()
        step('Stopped by hand')
