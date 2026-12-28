#!/usr/bin/env python3
"""BARE ESP32 only, ROS off. sudo python3 usbtest.py : disconnects /dev/esp32 by software, connects it again and tries ways to open it.
Which way gives readable lines at once? Changes nothing that stays: ModemManager is paused for the last part and started again."""
import os, subprocess, sys, time, serial
DEV, PORT = '/sys/bus/usb/devices/2-1/authorized', '/dev/esp32'
if os.geteuid(): sys.exit('Start it with sudo.')
if not os.path.exists(DEV) or not os.path.exists(PORT): sys.exit('The ESP32 is not in socket 2-1.')
if subprocess.run(['pgrep', '-f', 'ros2_control_node'], capture_output=True).returncode == 0: sys.exit('Stop ROS first.')

def replug():
    for v in '01':
        open(DEV, 'w').write(v); time.sleep(1)
    end = time.time() + 5
    while not os.path.exists(PORT) and time.time() < end: time.sleep(.05)
    time.sleep(2.5)

def listen(p):                                       # 1.5 s, only the last second counts
    early = late = b''; t0 = time.time()
    while time.time() < t0 + 1.5:
        d = p.read(4096); time.sleep(.01)
        if time.time() < t0 + .5: early += d
        else: late += d
    return sum(l.startswith(b'<') and l.strip().endswith(b'>') for l in late.split(b'\n')), len(early) + len(late)

def plain(): return serial.Serial(PORT, 115200, timeout=0)
def other_speed_first():
    p = serial.Serial(PORT, 9600, timeout=0); time.sleep(.1); p.baudrate = 115200; return p
def open_twice():
    p = plain(); time.sleep(.2); p.close(); return plain()
def lines_off():
    p = serial.Serial(); p.port, p.baudrate, p.timeout, p.dtr, p.rts = PORT, 115200, 0, False, False; p.open(); return p

def tries(name, way, n=3):
    good = 0
    for i in range(n):
        try:
            replug(); p = way(); g, size = listen(p); p.close(); good += g >= 7
            print(f'  {name:28s} try {i + 1}: {g:2d} good lines, {size:6d} bytes', flush=True)
        except (OSError, serial.SerialException) as e: print(f'  {name:28s} try {i + 1}: error {e}', flush=True)
    return good

result = {'plain': tries('plain', plain)}
for name, way in (('other speed first', other_speed_first), ('open twice', open_twice), ('lines off (no reset)', lines_off)): result[name] = tries(name, way)
subprocess.run(['systemctl', 'stop', 'ModemManager'])
try: result['plain, ModemManager off'] = tries('plain, ModemManager off', plain)
finally: subprocess.run(['systemctl', 'start', 'ModemManager'])
print('\nGood at once, out of 3:')
for k, v in result.items(): print(f'  {k:28s} {v}')
