#!/usr/bin/env python3
# One delivery, step by step as in the ASM1 Proposal (Concept of operations, Table 3). The same program for Gazebo and the robot.
# Use: deliver.py X Y YAW [DOCK_X DOCK_Y DOCK_YAW]    where to park outside the room: metres on the map, YAW in degrees (facing the door)
import math
import sys
import time
import rclpy
from rclpy.utilities import remove_ros_args
from rclpy.qos import QoSProfile, DurabilityPolicy
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import PoseStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.msg import SpeedLimit
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from std_msgs.msg import Bool, Float64, String

WORDS = remove_ros_args(sys.argv)
DOCK = tuple(map(float, WORDS[4:7])) or (0.0, 0.0, 0.0)      # x, y, yaw (radians) on the saved map. Without: the map starts at the dock
TIME_LIMIT = 180        # s for one try
BLOCKED_WAIT = 60       # s, then one more try (ASM1 Table 3)
BADGE_WAIT = 120        # s for the nurse to tap the badge (ASM1 Table 3)
LIFT_WAIT = 40          # s, the lift needs 22 s
APPROACH = 1.5          # m before the goal: slow down
SLOW = 0.2              # m/s on the approach (ASM1 DI6)

# [NOTE] Without this option Ctrl+C would end ROS at once and the robot could not be sent home any more.
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
nav = BasicNavigator()
seen = {'lift': None, 'lid closed': None, 'badge': None, 'health': 'ok', 'health at': None}     # the last message of the second ESP32 and of health.py
nav.create_subscription(String, 'lift_state', lambda m: seen.update({'lift': m.data}), 10)            # up, down, moving, fault
nav.create_subscription(Bool, 'lid_closed', lambda m: seen.update({'lid closed': m.data}), 10)
nav.create_subscription(String, 'badge', lambda m: seen.update({'badge': m.data}), 10)
nav.create_subscription(String, 'health', lambda m: seen.update({'health': m.data, 'health at': now()}), 10)      # 'ok' or what is wrong
lift_goal = nav.create_publisher(Float64, 'lift_goal', 10)
speed_limit = nav.create_publisher(SpeedLimit, 'speed_limit', 10)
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
        lift_goal.publish(Float64(data=0.5 if where == 'up' else 0.0))      # again and again: a message can get lost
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


def drive(x, y, yaw):       # True = arrived
    goal = PoseStamped()
    goal.header.frame_id = 'map'
    goal.pose.position.x, goal.pose.position.y = x, y
    goal.pose.orientation.z, goal.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    nav.feedback = None     # else the first one still belongs to the last drive
    if not nav.goToPose(goal):
        return False
    start, slow = now(), False
    while not nav.isTaskComplete():
        if wrong():
            nav.cancelTask()
            check_up()
            return drive(x, y, yaw)
        there = nav.getFeedback()
        if now() - start > TIME_LIMIT:
            nav.cancelTask()
        if there and there.navigation_time.sec >= 2 and there.distance_remaining > 0:      # 0 = Nav2 has no path at the moment, not "arrived"
            near = there.distance_remaining < APPROACH
            if near and not slow:
                step('Approach, 0.2 m/s')
            slow = near
        speed_limit.publish(SpeedLimit(speed_limit=SLOW if slow else 0.0))      # 0 = no limit
    speed_limit.publish(SpeedLimit(speed_limit=0.0))
    return nav.getResult() == TaskResult.SUCCEEDED


def lid_used():             # someone opened the lid and closed it again: only then the tray may move
    wait_for(lambda: seen['lid closed'] is False)
    wait_for(lambda: seen['lid closed'])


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
room = float(WORDS[1]), float(WORDS[2]), math.radians(float(WORDS[3]))
delivered = False

try:
    step('Load')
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
        step('Raise tray')
        if not tray('up'):
            fault('lift')
        seen['badge'] = None
        step('Badge')
        if wait_for(lambda: seen['badge'], BADGE_WAIT):
            step('Pick up')
            lid_used()      # the nurse takes the item
            delivered = True
except KeyboardInterrupt:
    nav.info('Ctrl+C: delivery called off, going home')
finally:                    # [NOTE] Runs in every case: delivered, blocked, nobody came, an error above, or Ctrl+C.
    step('Lower tray')
    if not tray('down'):
        fault('lift')
    step('Return')
    while not drive(*DOCK):
        step('Cannot reach the dock: trying again')
        wait_for(lambda: False, 10)
    step('Delivered' if delivered else 'Not delivered')
