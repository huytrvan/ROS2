#!/usr/bin/env python3
"""What do the recorded tests say? Needs only Python, runs on the laptop (Windows too) and on the Pi.
    python read_results.py FILE.csv [FILE2.csv ...]          all numbers of these tests
    python read_results.py FILE.csv --tape 1.02              also compares with the distance you measured, in metres
PASS and FAIL are limits of the project. LOOK means: no project limit, but worth a look. 'info' is only a number."""
import csv, math, sys

R, K = 0.0485, 0.2805                                        # m, wheel radius and k = l + w, as in rmitbot_controller.yaml
WHEELS = ['front_left', 'front_right', 'rear_left', 'rear_right']


def say(word, text):
    print(f'  {word:5s} {text}')


def limit(ok, text):
    say('PASS' if ok else 'FAIL', text)


def number(text):
    return float(text) if text else math.nan


def targets(x, y, turn):
    """Wheel speeds in rad/s that belong to a robot speed (front left, front right, rear left, rear right)."""
    return [(x - y - K * turn) / R, (x + y + K * turn) / R, (x + y - K * turn) / R, (x - y + K * turn) / R]


def link_lost(rows):
    """U6, from link_lost.py."""
    events = {r['event']: float(r['time_s']) for r in rows if r['event']}
    if 'RUNAWAY' in events:
        return limit(False, 'a wheel raced away: motor and encoder disagree about the direction. Do not drive, tell Harry')
    if 'NOT_TURNING' in events:
        return limit(False, 'a wheel reported no speed or the wrong direction: motor power off, loose plug, driver or encoder. Repair, then repeat')
    if 'SILENT' not in events:
        return say('LOOK', 'the test was stopped before the commands ended, repeat it')
    silent = events['SILENT']
    noticed = [float(r['time_s']) for r in rows if r['event'] == 'LINK_LOST' and float(r['time_s']) >= silent]
    if not noticed:
        return limit(False, 'the ESP32 did not notice that the commands stopped: part B is not on it. Not on the floor')
    start = noticed[0] - silent
    limit(0.15 <= start <= 0.30, f'the ESP32 notices it {start:.2f} s after the last command (0.2 wanted, 0.15 to 0.30 allowed for the measuring)')

    wheels = ['front_right', 'front_left', 'rear_right', 'rear_left']
    data = [(float(r['time_s']) - silent, [float(r[w]) for w in wheels]) for r in rows if r['front_right']]
    asked = max(float(r['sent_rad_s']) for r in rows if r['sent_rad_s'] and float(r['time_s']) <= silent)
    end = events_end(rows, silent)
    before = [v for t, v in data if -1.0 < t <= 0]
    after = [(t, v) for t, v in data if start - 0.15 <= t < end]     # one line before the braking belongs to it
    if len(before) < 5 or len(after) < 10 or after[-1][0] < 0.2 + asked / 10 + 1:
        return say('LOOK', 'too short or too few wheel speeds: let the program end by itself, repeat')
    full = [sum(v[i] for v in before) / len(before) for i in range(4)]
    say('info', 'steady speed before: ' + ', '.join(f'{w} {f * R:.2f}' for w, f in zip(wheels, full)) + ' m/s')
    if min(full) < 0.7 * asked:
        return limit(False, f'at least one wheel did not reach the speed of {asked * R:.2f} m/s, or reports the wrong direction. The test does not count')

    stop = next((t for i, (t, v) in enumerate(after) if all(max(map(abs, x)) < 0.15 for _, x in after[i:])), None)
    most = 0.2 + 1.5 * asked / 10 + 0.4
    if stop is None:
        limit(False, 'the wheels do not stop, or do not stay still')
    else:
        limit(stop <= most, f'all wheels stand still {stop:.1f} s after the last command and stay still (at most {most:.1f} s)')
    if asked * R < 0.25:
        return say('info', 'braking strength: not judged below 0.25 m/s, the wheels stop before there is enough to measure')
    for i, w in enumerate(wheels):
        part = [(t, v[i] / full[i]) for t, v in after]
        low = crossing(part, 0.2, math.inf)
        high = crossing(part, 0.8, low) if low is not None else None
        if low is None:
            limit(False, f'{w}: did not slow down below 20% of its speed')
            continue
        if high is None:
            limit(False, f'{w}: was already below 80% of its speed when the braking began. Uneven speed or a hard stop: repeat')
            continue
        a = 0.6 * full[i] * R / (low - high)
        limit(0.3 <= a <= 0.75, f'{w}: brakes with about {a:.2f} m/s2 (0.5 wanted, 0.3 to 0.75 allowed)' + (', a hard stop' if a > 0.75 else ', too weak' if a < 0.3 else ''))


def crossing(part, level, before):
    """Last moment before 'before' at which the speed falls below 'level', between two lines. For the lowest level: the first."""
    found = None
    for (t1, f1), (t2, f2) in zip(part, part[1:]):
        if f1 >= level > f2:
            t = t1 + (t2 - t1) * (f1 - level) / (f1 - f2)
            if t >= before:
                break
            found = t
            if before == math.inf:
                break
    return found


def events_end(rows, silent):
    """Time when link_lost.py itself starts to send again (its last zeros), measured from the silence."""
    later = [float(r['time_s']) - silent for r in rows if r['sent_rad_s'] and float(r['time_s']) > silent]
    return min(later, default=math.inf)


def steady_parts(d):
    """Pieces of at least 0.5 s with the same command. The first 0.3 s are left out, the wheels still settle there."""
    parts, first = [], 0
    for i in range(1, len(d) + 1):
        if i == len(d) or any(abs(d[i][c] - d[first][c]) > 0.005 for c in ('sent_x', 'sent_y', 'sent_turn')):
            if d[i - 1]['time_s'] - d[first]['time_s'] >= 0.8 and max(map(abs, targets(*(d[first][c] for c in ('sent_x', 'sent_y', 'sent_turn'))))) > 0.5:
                parts.append([r for r in d[first:i] if r['time_s'] >= d[first]['time_s'] + 0.3])
            first = i
    return parts


def turned(d, name):
    """Total angle in degrees, also over more than one turn."""
    total, values = 0.0, [r[name] for r in d if not math.isnan(r[name])]
    for a, b in zip(values, values[1:]):
        total += math.remainder(b - a, 2 * math.pi)
    return math.degrees(total)


def drive(rows, tape):
    """A normal drive, from record.py."""
    d = [{k: number(v) for k, v in r.items()} for r in rows]
    if len(d) < 50:
        return say('LOOK', 'less than 1 s recorded, repeat')
    for name, what in (('front_left', 'wheel speeds'), ('odom_x', 'odometry'), ('imu_yaw', 'IMU')):
        if math.isnan(d[-1][name]):
            say('LOOK', f'no {what} in this file: was that controller active?')
    gap = max(b['time_s'] - a['time_s'] for a, b in zip(d, d[1:]))
    say('info' if gap < 0.1 else 'LOOK', f'{d[-1]["time_s"]:.0f} s recorded, longest gap between two lines {gap:.2f} s (normal 0.02)')

    # 1. The limiter
    top = max(math.hypot(r['sent_x'], r['sent_y']) for r in d)
    turn = max(abs(r['sent_turn']) for r in d)
    if top < 0.01 and turn < 0.02:
        return say('LOOK', 'the robot was never told to move. Is the keyboard window in front, and stamped:=true?')
    rate = (len(d) - 1) / max(d[-1]['time_s'] - d[0]['time_s'], 1e-6)
    limit(35 < rate < 65, f'{rate:.0f} commands a second to the wheels (50 wanted' + (': two programs steer at once)' if rate >= 65 else ': the limiter is slow or not in the chain)' if rate <= 35 else ')'))
    hardest, jump, j = 0, 0, 0
    for a, b in zip(d, d[1:]):                               # one step of the limiter is 0.01 m/s
        jump = max(jump, math.hypot(b['sent_x'] - a['sent_x'], b['sent_y'] - a['sent_y']) - 0.5 * abs(b['time_s'] - a['time_s']))
    for a in d:                                              # over 0.2 s, else the small clock errors count too much
        while j < len(d) and d[j]['time_s'] - a['time_s'] < 0.19:
            j += 1
        if j == len(d):
            break
        b = d[j]
        dt, w = b['time_s'] - a['time_s'], (a['sent_turn'] + b['sent_turn']) / 2
        x, y = (a['sent_x'] + b['sent_x']) / 2, (a['sent_y'] + b['sent_y']) / 2
        hardest = max(hardest, math.hypot((b['sent_x'] - a['sent_x']) / dt - w * y, (b['sent_y'] - a['sent_y']) / dt + w * x))
    limit(jump <= 0.02, f'no sudden step in the commands (largest {max(jump, 0):.2f} m/s, at most 0.02)' if jump <= 0.02 else f'the speed jumps by {jump:.2f} m/s at once: something drives past the limiter')
    limit(top <= 0.505, f'top speed sent to the wheels {top:.2f} m/s (at most 0.5)')
    limit(hardest <= 0.57, f'hardest push sent to the wheels {hardest:.2f} m/s2 (0.5 wanted, 0.57 allowed for the measuring)')
    limit(turn <= 1.51, f'fastest turn sent {turn:.2f} rad/s (at most 1.5)')

    # Turning wheels, but the odometry does not move: old numbers, do not judge them
    place = lambda r: (r['odom_x'], r['odom_y'], r['odom_yaw'])
    since = 0
    for i in range(1, len(d)):                         
        if place(d[i]) != place(d[i - 1]) or not all(abs(d[i][w]) >= 0.3 for w in WHEELS):
            since = i
        elif d[i]['time_s'] - d[since]['time_s'] > 0.5:
            return limit(False, f'wheel speeds and odometry freeze after {d[since]["time_s"]:.1f} s: the controller or the cable died. This run does not count')
            break

    # 2. The wheels
    parts = [] if math.isnan(d[-1]['front_left']) else steady_parts(d)
    if parts:
        p = max(parts, key=len)
        want = targets(*(sum(r[c] for r in p) / len(p) for c in ('sent_x', 'sent_y', 'sent_turn')))
        fastest = max(map(abs, want))
        say('info', f'longest steady part: {p[-1]["time_s"] - p[0]["time_s"]:.1f} s with x {p[0]["sent_x"]:.2f}, y {p[0]["sent_y"]:.2f} m/s, turn {p[0]["sent_turn"]:.2f} rad/s')
        for w, goal in zip(WHEELS, want):
            v = [r[w] for r in p if not math.isnan(r[w])]
            if len(v) < 0.8 * len(p):
                say('LOOK', f'{w}: the wheel speeds came too late, wait until the recorder stops saying NOTHING YET')
                continue
            mean = sum(v) / len(v)
            if abs(goal) < 0.3 * fastest:
                say('info', f'{w}: {mean:.2f}, wanted {goal:.2f} rad/s (too slow here to judge)')
                continue
            limit(abs(mean - goal) <= 0.05 * abs(goal), f'{w}: {mean:.2f}, wanted {goal:.2f} rad/s, {100 * (mean / goal - 1):+.1f}% (V1: 5%)')
            swing = (max(v) - min(v)) / 2 / abs(goal)
            if swing > 0.15:
                say('LOOK', f'{w} pulses, {100 * swing:.0f}% up and down at steady speed: tell Harry, speed controller')
    elif not math.isnan(d[-1]['front_left']):
        say('LOOK', 'no steady part of 0.8 s: hold the key longer to judge the wheel speeds')

    # 3. Way and angle
    if not math.isnan(d[-1]['odom_x']):
        a = next(r for r in d if not math.isnan(r['odom_x']))
        way = math.hypot(d[-1]['odom_x'] - a['odom_x'], d[-1]['odom_y'] - a['odom_y'])
        moving = max(abs(d[-1][w]) for w in WHEELS) > 0.15
        if moving:
            say('LOOK', 'the wheels were still turning at the end: wait 2 s before Ctrl+C')
        if tape is None:
            say('info', f'way from the wheels {way:.3f} m, straight from start to end (add --tape to compare)')
        else:
            limit(abs(way - tape) <= 0.05, f'way from the wheels {way:.3f} m, tape {tape:.3f} m, difference {100 * (way - tape):+.1f} cm (V1: 5 cm)')
            if sum(abs(r['sent_y']) for r in d) > 0.2 * sum(abs(r['sent_x']) for r in d):
                say('info', 'sideways the rollers always slip a little: do not change the wheel radius because of this run')
            elif way > 0.3:
                say('info', f'if the difference is the same share in every forward run: wheel radius {R * tape / way:.4f} m instead of {R}')
        wheels, imu = turned(d, 'odom_yaw'), turned(d, 'imu_yaw')
        say('info', f'turned: wheels {wheels:+.0f} deg, IMU {imu:+.0f} deg')
        if abs(wheels) > 45 and not math.isnan(d[-1]['imu_yaw']):
            if abs(imu) < 5:
                say('LOOK', 'the IMU did not see the turn: it is dead, unplugged or mounted on its side')
            elif wheels * imu < 0:
                say('LOOK', 'the IMU turns the other way: it is mounted upside down. Fix rmitbot_imu.xacro before SLAM')
            else:
                say('info' if abs(wheels / imu - 1) < 0.1 else 'LOOK', f'wheels / IMU = {wheels / imu:.3f}. New k would be {K * wheels / imu:.4f} instead of {K}. The tape on the floor decides, not this')


def main():
    args, tape = sys.argv[1:], None
    if '--tape' in args:
        i = args.index('--tape')
        try:
            tape = float(args[i + 1].replace(',', '.'))
        except (IndexError, ValueError):
            sys.exit('--tape needs a number in metres, for example: --tape 1.02')
        del args[i:i + 2]
    if not args or args[0].startswith('-'):
        sys.exit(__doc__)
    if tape is not None and len(args) != 1:
        sys.exit('--tape belongs to one file only.')
    for path in args:
        print(f'\n{path}')
        with open(path, newline='') as f:
            rows = [r for r in csv.DictReader(f) if None not in r.values()]    # a line that was cut off is left out
        if not rows:
            say('LOOK', 'the file is empty')
        elif 'event' in rows[0]:
            link_lost(rows)
        elif 'sent_x' in rows[0]:
            drive(rows, tape)
        else:
            say('LOOK', 'not a file from link_lost.py or record.py')


if __name__ == '__main__':
    main()
