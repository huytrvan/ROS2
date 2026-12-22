#!/usr/bin/env python3
# Derived from teleop_twist_keyboard (ros2/teleop_twist_keyboard).
# Added: r / f keys raise / lower the lift carriage.
#
# Copyright 2011 Brown University Robotics.
# Copyright 2017 Open Source Robotics Foundation, Inc.
# All rights reserved.
#
# Software License Agreement (BSD License 2.0)
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions
# are met:
#
#  * Redistributions of source code must retain the above copyright
#    notice, this list of conditions and the following disclaimer.
#  * Redistributions in binary form must reproduce the above
#    copyright notice, this list of conditions and the following
#    disclaimer in the documentation and/or other materials provided
#    with the distribution.
#  * Neither the name of the Willow Garage nor the names of its
#    contributors may be used to endorse or promote products derived
#    from this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
# "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
# LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS
# FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
# COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT,
# INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING,
# BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
# LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
# LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN
# ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.

import select
import sys
import threading

import geometry_msgs.msg
import rcl_interfaces.msg
import rclpy
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64

if sys.platform == 'win32':
    import msvcrt
else:
    import termios
    import tty


msg = """
Keyboard teleop for the rmitbot: base (Twist/TwistStamped) and lift.
It works best with a US keyboard layout.
---------------------------
Moving around:
   u    i    o
   j    k    l
   m    ,    .

For Holonomic mode (strafing), hold down the shift key:
---------------------------
   U    I    O
   J    K    L
   M    <    >

t : up (+z)
b : down (-z)

Lift carriage (the base stops while you press these):
r : raise     f : lower

anything else : stop

q/z : increase/decrease max speeds by 10%
w/x : increase/decrease only linear speed by 10%
e/c : increase/decrease only angular speed by 10%

CTRL-C to quit
"""

moveBindings = {
    'i': (1, 0, 0, 0),
    'o': (1, 0, 0, -1),
    'j': (0, 0, 0, 1),
    'l': (0, 0, 0, -1),
    'u': (1, 0, 0, 1),
    ',': (-1, 0, 0, 0),
    '.': (-1, 0, 0, 1),
    'm': (-1, 0, 0, -1),
    'O': (1, -1, 0, 0),
    'I': (1, 0, 0, 0),
    'J': (0, 1, 0, 0),
    'L': (0, -1, 0, 0),
    'U': (1, 1, 0, 0),
    '<': (-1, 0, 0, 0),
    '>': (-1, -1, 0, 0),
    'M': (-1, 1, 0, 0),
    't': (0, 0, 1, 0),
    'b': (0, 0, -1, 0),
}

speedBindings = {
    'q': (1.1, 1.1),
    'z': (.9, .9),
    'w': (1.1, 1),
    'x': (.9, 1),
    'e': (1, 1.1),
    'c': (1, .9),
}

# Lift keys: +1 = raise, -1 = lower (one lift_step per key press)
liftBindings = {
    'r': 1.0,
    'f': -1.0,
}


def getKey(settings, timeout):
    if sys.platform == 'win32':
        # getwch() returns a string on Windows
        key = msvcrt.getwch()
    else:
        tty.setraw(sys.stdin.fileno())
        # [NOTE] 
        # - Wait at most 'timeout' s for a key. 
        # - Input '' = no key came in that time, so the key was released (a terminal cannot see a release).
        ready, _, _ = select.select([sys.stdin], [], [],timeout)
        key = sys.stdin.read(1) if ready else ''
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    return key


def saveTerminalSettings():
    if sys.platform == 'win32':
        return None
    return termios.tcgetattr(sys.stdin)


def restoreTerminalSettings(old_settings):
    if sys.platform == 'win32':
        return
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)


def vels(speed, turn):
    return 'currently:\tspeed %.2f\tturn %.2f ' % (speed, turn)


def main():
    settings = saveTerminalSettings()

    rclpy.init()

    node = rclpy.create_node('rmitbot_teleop_keyboard')

    # parameters
    read_only_descriptor = rcl_interfaces.msg.ParameterDescriptor(read_only=True)
    stamped = node.declare_parameter('stamped', False, read_only_descriptor).value
    frame_id = node.declare_parameter('frame_id', '', read_only_descriptor).value
    speed = node.declare_parameter('speed', 0.5, read_only_descriptor).value
    turn = node.declare_parameter('turn', 1.0, read_only_descriptor).value
    # [NOTE] 
    # - key_timeout > the keyboard's auto-repeat delay (threshold: 0.5 s).
    # - key_timeout < the controller's reference_timeout (threshold: 1.0 s).
    key_timeout = node.declare_parameter('key_timeout', 0.7, read_only_descriptor).value

    # lift parameters
    lift_joint = node.declare_parameter(
        'lift_joint', 'lift_carriage_joint', read_only_descriptor).value
    # [NOTE] 'lift_topic' publishes a goal/desired height, not a raw command and then 'lift_ramp' will smooth it. We set 2 cm change per key press.
    lift_topic = node.declare_parameter(
        'lift_topic', '/lift_goal', read_only_descriptor).value     # goal height, ramped by lift_ramp
    lift_step = node.declare_parameter('lift_step', 0.02, read_only_descriptor).value   # m per key press
    lift_min = node.declare_parameter('lift_min', 0.0, read_only_descriptor).value      # m, = joint lower limit
    lift_max = node.declare_parameter('lift_max', 0.5, read_only_descriptor).value      # m, = joint upper limit

    if not stamped and frame_id:
        raise Exception("'frame_id' can only be set when 'stamped' is True")

    if stamped:
        TwistMsg = geometry_msgs.msg.TwistStamped
    else:
        TwistMsg = geometry_msgs.msg.Twist

    pub = node.create_publisher(TwistMsg, 'cmd_vel', 10)
    lift_pub = node.create_publisher(Float64, lift_topic, 10)

    # [BUG] 'lift_state' is needed so that the lift can start from the measured lift height and the first key press doesn't jump to any made-up/random value.
    lift_state = {'pos': None, 'target': None, 'shown': ''}

    def on_joint_states(js):
        if lift_joint in js.name:
            lift_state['pos'] = js.position[js.name.index(lift_joint)]
            if lift_state['target'] is not None:
                line = 'lift target: %.3f m   (measured: %.3f m)' % (
                    lift_state['target'], lift_state['pos'])
                if line != lift_state['shown']:      # only redraw when the text changes
                    lift_state['shown'] = line
                    print('\r' + line + '\x1b[K', end='', flush=True)

    node.create_subscription(JointState, 'joint_states', on_joint_states, 10)

    spinner = threading.Thread(target=rclpy.spin, args=(node,))
    spinner.start()

    x = 0.0
    y = 0.0
    z = 0.0
    th = 0.0
    status = 0.0
    lift_target = None

    twist_msg = TwistMsg()

    if stamped:
        twist = twist_msg.twist
        twist_msg.header.stamp = node.get_clock().now().to_msg()
        twist_msg.header.frame_id = frame_id
    else:
        twist = twist_msg

    try:
        print(msg)
        print(vels(speed, turn))
        while True:
            key = getKey(settings, key_timeout)
            if key == '':
                # [BUG] Simulation and real robot:
                # - We need key released detection.
                # - Without this, the controller's reference_timeout stops the wheels dead, skipping the 0.5 m/s^2 ramp (8-23 m/s^2 measured, F22). 
                # - By sending one zero, then staying silent, the twist_mux can hand control back to Nav2 (lessons 5, 6).
                if x == 0.0 and y == 0.0 and z == 0.0 and th == 0.0:
                    continue
                x = 0.0
                y = 0.0
                z = 0.0
                th = 0.0
            elif key in moveBindings.keys():
                x = moveBindings[key][0]
                y = moveBindings[key][1]
                z = moveBindings[key][2]
                th = moveBindings[key][3]
            elif key in speedBindings.keys():
                speed = speed * speedBindings[key][0]
                turn = turn * speedBindings[key][1]

                print(vels(speed, turn))
                if (status == 14):
                    print(msg)
                status = (status + 1) % 15
            elif key in liftBindings.keys():
                # The lift only moves while the base is parked: stop the base too
                x = 0.0
                y = 0.0
                z = 0.0
                th = 0.0
                if lift_target is None:
                    lift_target = lift_state['pos'] if lift_state['pos'] is not None else lift_min
                lift_target += liftBindings[key] * lift_step
                lift_target = min(max(lift_target, lift_min), lift_max)
                lift_state['target'] = lift_target
                lift_pub.publish(Float64(data=float(lift_target)))   # the lift_ramp node ramps toward it
            else:
                x = 0.0
                y = 0.0
                z = 0.0
                th = 0.0
                if (key == '\x03'):
                    break

            if stamped:
                twist_msg.header.stamp = node.get_clock().now().to_msg()

            twist.linear.x = x * speed
            twist.linear.y = y * speed
            twist.linear.z = z * speed
            twist.angular.x = 0.0
            twist.angular.y = 0.0
            twist.angular.z = th * turn
            pub.publish(twist_msg)

    except Exception as e:
        print(e)

    finally:
        if stamped:
            twist_msg.header.stamp = node.get_clock().now().to_msg()

        twist.linear.x = 0.0
        twist.linear.y = 0.0
        twist.linear.z = 0.0
        twist.angular.x = 0.0
        twist.angular.y = 0.0
        twist.angular.z = 0.0
        pub.publish(twist_msg)
        rclpy.shutdown()
        spinner.join()

        restoreTerminalSettings(settings)


if __name__ == '__main__':
    main()
