#!/usr/bin/env python3
"""Test U6 on the Pi, ROS OFF, WHEELS IN THE AIR: does the ESP32 brake by itself when the commands stop?
    python3 link_lost.py [SPEED in m/s, default 0.1]
Speeds all wheels up, holds 2 s, then goes silent and only listens. Saves ~/results/DATE_link_lost_SPEED.csv.
If the ESP32 does not brake within 1 s, this program brakes for it. The hand stays on the red button anyway."""
import os, subprocess, sys, time
import serial

R = 0.0485                  # m, wheel radius
RAMP = 10.0                 # rad/s per second = 0.485 m/s^2
PORT = os.environ.get('ESP32_PORT', '/dev/esp32')


def read_lines(port, rest):
    """All complete lines that have arrived, without waiting."""
    rest[0] += port.read(port.in_waiting or 0)
    *lines, rest[0] = rest[0].split(b'\n')
    return [l.decode('ascii', 'replace').strip() for l in lines]


def speeds(line):
    """Four wheel speeds (front right, front left, rear right, rear left), or None for any other line."""
    if not (line.startswith('<') and line.endswith('>')):
        return None
    try:
        v = [float(x) for x in line[1:-1].split('\t')]
    except ValueError:
        return None
    return v[:4] if len(v) == 14 else None


def open_port(name):
    """On the Pi the USB chip can send garbage after it was plugged in. Opening the port again cures it."""
    for _ in range(5):
        port, data, end = serial.Serial(name, 115200, timeout=0), b'', time.monotonic() + 10      # after a restart the gyro needs about 5 s (calculated, F70)
        while time.monotonic() < end:
            data += port.read(port.in_waiting or 0)
            if any(speeds(l.decode('ascii', 'replace').strip()) for l in data.split(b'\n')[:-1]):
                return port
            time.sleep(0.01)
        port.close()
    sys.exit('BAD  no readable line from the ESP32, also after opening the port 5 times')


def main():
    speed = float(sys.argv[1]) if len(sys.argv) > 1 else 0.1
    if not 0 < speed <= 0.5:
        sys.exit('The speed must be above 0 and at most 0.5 m/s.')
    goal = speed / R
    try:
        if 'RESULTS' not in os.environ and subprocess.run(['pgrep', '-f', 'ros2_control_node'], capture_output=True).returncode == 0:      # day.py has looked already
            sys.exit('ROS is still running and uses the same cable. Stop it first (Ctrl+C in its window).')
    except FileNotFoundError:
        pass
    port, rest = open_port(PORT), [b'']

    def standing():
        """Waits for a new line from the ESP32. All four wheels must stand still."""
        port.reset_input_buffer()
        rest[0], end = b'', time.monotonic() + 10
        while time.monotonic() < end:
            for v in filter(None, map(speeds, read_lines(port, rest))):
                if max(map(abs, v)) > 0.1:
                    sys.exit(f'!! PRESS THE RED BUTTON. A wheel turns, and nothing was sent: {v}')
                return v
            time.sleep(0.01)
        sys.exit('No wheel speeds from the ESP32 in 10 s. Is the cable loose, or ROS still running?')

    print('Waiting for the ESP32 (opening the port can restart it) ...')
    standing()
    print('Wheels in the air, one hand on the red button, motor power on (button released, LED on)? Type yes:')      # a whole line: day.py waits for it
    if input().strip() != 'yes':
        sys.exit('Stopped, nothing was sent.')
    first = standing()                      # again: the motor power may have come on only now

    folder = os.path.expanduser(os.environ.get('RESULTS', '~/results'))
    os.makedirs(folder, exist_ok=True)
    path = folder + time.strftime(f'/%m%d_%H%M%S_link_lost_{speed:g}.csv')
    file = open(path, 'w', buffering=1)
    file.write('time_s,sent_rad_s,front_right,front_left,rear_right,rear_left,event\n')
    start, sent, port.write_timeout = time.monotonic(), 0.0, 0.5
    t = lambda: time.monotonic() - start
    last = {'v': first, 'lost': False}

    def send(v):
        port.write(b'<' + b'\t'.join([b'%.2f' % v] * 4) + b'>\n')

    def listen(sent_now):
        for line in read_lines(port, rest):
            v = speeds(line)
            if v:
                last['v'] = v
                file.write(f'{t():.3f},{sent_now},{",".join(f"{x:.2f}" for x in v)},\n')
            elif line == '!LINK_LOST':
                last['lost'] = True
                file.write(f'{t():.3f},{sent_now},,,,,LINK_LOST\n')

    def drive(to, hold=0.0, guard=True):
        """Ramp to a speed and hold it, 100 commands a second. Returns the name of the fault, or None."""
        nonlocal sent
        stop_at = None
        while stop_at is None or t() < stop_at:
            sent += max(-RAMP * 0.01, min(RAMP * 0.01, to - sent))
            send(sent)
            listen(f'{sent:.2f}')
            if guard and max(abs(x) for x in last['v']) > goal * 1.5 + 4:
                return 'RUNAWAY'
            if sent == to and stop_at is None:
                stop_at = t() + hold
            # A wheel that seems to stand gets more and more power: loose encoder, or no motor power.
            if guard and stop_at and t() > stop_at - hold + 0.7 and min(last['v']) < 0.3 * goal:
                return 'NOT_TURNING'
            time.sleep(0.01)
        return None

    try:
        fault = drive(goal, 2.0)
        if fault:
            sent = 0.0                      # at once, the wheels are in the air
            print(f'!! PRESS THE RED BUTTON. {fault}, wheel speeds: {last["v"]}')
            file.write(f'{t():.3f},,,,,,{fault}\n')
            return
        file.write(f'{t():.3f},,,,,,SILENT\n')
        silent, last['lost'] = t(), False
        print('Silent now. The wheels must brake by themselves.')
        while t() < silent + 1.0:
            listen(''); time.sleep(0.002)
        if not last['lost']:
            print('!! The ESP32 did not notice. Part B is not on it. This program brakes now.')
            file.write(f'{t():.3f},,,,,,NOT_NOTICED\n')
            return
        while t() < silent + goal / RAMP + 3.0:
            listen(''); time.sleep(0.002)
    finally:
        try:
            # Also after Ctrl+C: brake softly from the speed the wheels have now. Never from the old command,
            # else wheels that the ESP32 has already stopped would start again.
            sent = min(sent, max(0.0, min(last['v'])))
            drive(0.0, 0.3, guard=False)
        finally:
            file.close(); port.close()
            print('Saved', path)


if __name__ == '__main__':
    main()
