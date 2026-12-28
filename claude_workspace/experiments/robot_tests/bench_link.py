#!/usr/bin/env python3
"""USB link test with a BARE ESP32 on the desk (nothing on its pins, no motors), ROS OFF.
    python3 bench_link.py [PORT, default /dev/esp32]        needs only pyserial, also on Windows (COM3)
It listens for 5 s, then sends commands for 1 s and goes silent, 10 times: how long until the ESP32 says !LINK_LOST?
NEVER on the robot: it asks for 2 rad/s without checking the wheels. There use link_lost.py."""
import sys, time
import serial

if '--bare' not in sys.argv and input('Is this a bare ESP32 without motors? Type yes: ').strip() != 'yes':
    sys.exit('Stopped, nothing was sent.')
rest = b''


def lines():
    global rest
    rest += port.read(port.in_waiting or 0)
    *done, rest = rest.split(b'\n')
    return [l.decode('ascii', 'replace').strip() for l in done]


def numbers(line):
    try:
        v = [float(x) for x in line[1:-1].split('\t')]
    except ValueError:
        return None
    return v if line[:1] == '<' and line[-1:] == '>' and len(v) == 14 else None


def open_port(name):
    """On the Pi the USB chip can send garbage after it was plugged in. Opening the port again cures it."""
    for _ in range(5):
        port, data, end = serial.Serial(name, 115200, timeout=0), b'', time.monotonic() + 2
        while time.monotonic() < end:
            data += port.read(port.in_waiting or 0)
            if any(numbers(l.decode('ascii', 'replace').strip()) for l in data.split(b'\n')[:-1]):
                return port
            time.sleep(0.01)
        port.close()
    sys.exit('BAD  no readable line from the ESP32, also after opening the port 5 times')


port = open_port(sys.argv[1] if len(sys.argv) > 1 else '/dev/esp32')
end, first = time.monotonic() + 10, None                     # opening the port can restart the ESP32
while time.monotonic() < end and not first:
    first = next((l for l in lines() if numbers(l)), None); time.sleep(.005)
if not first:
    sys.exit('BAD  no complete line in 10 s')
print('first line:', first.replace('\t', ' '))

good, other, stamps, start = [], [], [], time.monotonic()
while time.monotonic() - start < 5:
    for l in lines():
        v = numbers(l)
        (good if v else other).append(v or l)
        if v: stamps.append(time.monotonic())
    time.sleep(.002)
gaps = [b - a for a, b in zip(stamps, stamps[1:])]
print(f'listening 5 s: {len(good)} complete lines, longest gap {max(gaps):.3f} s, other lines: {sorted(set(other)) or "none"}')
print('largest speed without a command (FR FL RR RL):', ' '.join(f'{max(abs(v[i]) for v in good):.2f}' for i in range(4)), 'rad/s')

times, acks, bad = [], 0, []
for n in range(10):
    lines(); early = False; t0 = time.monotonic()
    while time.monotonic() - t0 < 1:
        port.write(b'<2.00\t2.00\t2.00\t2.00>\n'); last = time.monotonic()
        for l in lines():
            acks += l == 'RX OK'; early |= l == '!LINK_LOST'
            if not numbers(l) and l not in ('RX OK', '!LINK_LOST'): bad.append(l)
        time.sleep(.01)
    found = None
    while time.monotonic() - last < 1 and found is None:
        if '!LINK_LOST' in lines(): found = time.monotonic() - last
        time.sleep(.001)
    if early: print(f'  BAD  round {n + 1}: LINK_LOST while commands were coming')
    if found is None: print(f'  BAD  round {n + 1}: no LINK_LOST within 1 s')
    else: times.append(found)
    time.sleep(.3)
port.close()
print(f'commands heard: RX OK {acks} times, damaged lines: {len(bad)} {bad[:3]}')
if times:
    ok = len(times) == 10 and .19 <= min(times) and max(times) <= .30
    print(('  ok   ' if ok else '  BAD  ') + f'silence noticed {len(times)} of 10 times after {min(times):.3f} to {max(times):.3f} s, mean {sum(times) / len(times):.3f} s (0.2 wanted, 0.19 to 0.30 allowed)')
