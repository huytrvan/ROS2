#!/usr/bin/env python3
# Joins deliver.py and Harry's second ESP32 (lift, lock). That board does not report the lid and the badge, so a person beside the robot types those.
# Use:  panel.py /dev/PORT      with the second ESP32 on USB
#       panel.py                without it: the person also types when the tray is really up or down
# Keys, each with Enter:  o = lid opened   c = lid closed   b = badge shown   u / d = tray is up / down (only without the ESP32)   x = lift stop   r = lift is fine again after a stop or a fault
import sys
import threading
import time
import rclpy
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import Bool, Float64, String

LIFT_TIME = 35      # s. Longer without a limit switch: motor off, fault (deliver.py itself waits 40 s)
rclpy.init()
node = rclpy.create_node('panel')
state_pub, lid_pub, badge_pub = node.create_publisher(String, 'lift_state', 10), node.create_publisher(Bool, 'lid_closed', 10), node.create_publisher(String, 'badge', 10)
port = None
if len(sys.argv) > 1:
    import serial
    serial.Serial(sys.argv[1], 115200, timeout=0.2).close()      # open twice: the first time after plugging in can give rubbish (F59)
    port = serial.Serial(sys.argv[1], 115200, timeout=0.2, write_timeout=0.5)
    time.sleep(2)       # opening can restart the ESP32
want, lift, since, sent, answered = None, 'unknown', 0.0, 0.0, 0.0
lid = True


def send(c):
    if port:
        try:
            port.write(c)
        except Exception as e:      # cable out
            broken(e)


def broken(e):
    global lift
    if lift != 'fault':
        print('LIFT FAULT: second ESP32 does not answer:', e, '. Cable in, then start panel.py again', flush=True)
    lift = 'fault'


def goal(m):
    global want, lift, since, sent
    if lift == 'fault':     # [NOTE] A stop stays a stop. deliver.py asks for "down" after every fault, that must not start the motor again
        return
    w, t = 'up' if m.data > 0.2 else 'down', time.monotonic()
    if w != want or (lift == w and port and t - answered > 1.5):      # a new wish, or an old answer: ask the switch again
        if w != want or lift != 'moving':
            print(f'TRAY {w.upper()}' + ('' if port else f': move it, then type {w[0]}'), flush=True)
        want, lift, since = w, 'moving', t
    if lift == 'moving' and t - sent > 1.0:
        send(b'f' if w == 'up' else b'r')
        sent = t


def tick():
    global lift
    if lift == 'moving' and port and time.monotonic() - since > LIFT_TIME:
        send(b's')
        lift = 'fault'
        print('LIFT FAULT: no limit switch, motor off', flush=True)
    if lift == 'fault':
        send(b's')      # again and again: x is typed in another thread, goal() could just have sent its last "go"
    state_pub.publish(String(data=lift))
    lid_pub.publish(Bool(data=lid))


def listen():           # what the ESP32 says
    global lift, answered
    while rclpy.ok():
        try:
            line = port.readline().decode(errors='ignore').strip()
        except Exception as e:
            broken(e)
            return
        if line in ('raised', 'lowered'):
            now = 'up' if line == 'raised' else 'down'
            if lift != 'fault' and now == want:
                lift, answered = now, time.monotonic()


def keys():
    global lift, lid, want
    for line in sys.stdin:
        k = line.strip().lower()
        if k in ('o', 'c'):
            lid = k == 'c'
        elif k == 'b':
            badge_pub.publish(String(data='by hand'))
        elif k in ('u', 'd') and not port:
            lift = 'up' if k == 'u' else 'down'
        elif k == 'x':
            lift = 'fault'      # first this, else goal() can start the motor again in between
            send(b's')
        elif k == 'r':
            lift, want = 'unknown', None
        elif k:
            print('o  c  b  x  r' + ('' if port else '  u  d'))
            continue
        print(f'tray {lift}, lid {"closed" if lid else "open"}', flush=True)


node.create_subscription(Float64, 'lift_goal', goal, 10)
node.create_subscription(Bool, 'lid_locked', lambda m: send(b'l' if m.data else b'u'), 10)
node.create_subscription(String, 'delivery_step', lambda m: print('-->', m.data, flush=True), rclpy.qos.QoSProfile(depth=1, durability=rclpy.qos.DurabilityPolicy.TRANSIENT_LOCAL))
node.create_timer(0.2, tick)
threading.Thread(target=keys, daemon=True).start()
if port:
    threading.Thread(target=listen, daemon=True).start()
print('Panel ready. o = lid open, c = lid closed, b = badge, x = lift stop, r = lift fine again' + ('' if port else ', u / d = tray is up / down'), flush=True)
try:
    rclpy.spin(node)
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    send(b's')
