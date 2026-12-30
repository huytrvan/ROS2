#!/usr/bin/env python3
# What does Ctrl+C do when it arrives inside a ROS call? 40 s, no robot.   python3 interrupt_check.py
# The waiting loop of deliver.py, interrupted at random moments. After each one: does cancelling (a service call) still get its answer?
# error = Ctrl+C is an error at once (deliver.py until 30 Dec 2026), note = it leaves a note that listen() reads (now)
import collections, random, signal, threading, time
import rclpy
from rclpy.signals import SignalHandlerOptions
from action_msgs.srv import CancelGoal
from std_msgs.msg import String
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
other = rclpy.create_node('other'); other.create_service(CancelGoal, 'cancel', lambda q, a: a); pub = other.create_publisher(String, 'lift', 10); other.create_timer(0.002, lambda: pub.publish(String(data='down')))
e = rclpy.executors.SingleThreadedExecutor(); e.add_node(other); threading.Thread(target=e.spin, daemon=True).start()
presses = []
for way in ('error', 'note'):
    seen, stopped, end = collections.Counter(), collections.Counter(), time.monotonic() + 20
    while time.monotonic() < end:
        nav = rclpy.create_node('nav'); nav.create_subscription(String, 'lift', lambda m: None, 10); cancel = nav.create_client(CancelGoal, 'cancel'); cancel.wait_for_service()       # a new one each time: a broken one must not count twice
        signal.signal(signal.SIGALRM, signal.default_int_handler if way == 'error' else lambda *_: presses.append(1))
        try:
            signal.setitimer(signal.ITIMER_REAL, random.uniform(.01, .06)); late = time.monotonic() + 0.5
            while time.monotonic() < late:
                rclpy.spin_once(nav, timeout_sec=0.1)
                if presses: presses.pop(); raise KeyboardInterrupt
            seen['swallowed'] += 1
        except (KeyboardInterrupt, Exception) as x: seen[type(x).__name__] += 1
        signal.signal(signal.SIGALRM, signal.SIG_IGN)
        try: f = cancel.call_async(CancelGoal.Request()); rclpy.spin_until_future_complete(nav, f, timeout_sec=1); stopped['answer' if f.done() else 'NO answer'] += 1
        except Exception as x: stopped[f'{type(x).__name__}: {x}'] += 1
        setattr(rclpy, '__executor', None)      # a new one for the next try
        try: nav.destroy_node()
        except Exception: pass
    print(way, 'came out as', dict(seen), '| cancelling afterwards', dict(stopped), flush=True)
import os; os._exit(0)
