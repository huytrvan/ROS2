#!/usr/bin/env python3
"""The robot tests on the Pi. Everything is saved in ~/results.
    ~/t          the test screen: a page for the phone or the laptop (screen.py). Every sentence is in words.py
The same tests in this terminal:
    ~/t air      wheels in the AIR: start of ROS, wheel order, directions, link lost, lift, voltages
    ~/t floor    on the FLOOR: emergency stop, 1 m drives, turning, 5 V, standing still, square
    ~/t room     lidar, map, deliveries, nobody shows a card, blocked way, more deliveries, tests at the tray, camera, early lift (optional)
Each goes through its tests in order, leaves out what has passed today, and stops where something must be repaired first.
Repaired? The same command again: it goes on there. ROS starts and stops by itself. Ctrl+C ends a test, the wheels then brake softly.
    ~/t list     what is done and what is next
    ~/t NAME     one test again: start order directions link kill power hand moves slow estop forward side turn power_floor still square
                 lidar map lift empty people box nobadge blocked more tray camera early
    ~/t demo     A to Z: map (only when there is none), load, drive, AprilTag at the goal, card, hand over, back into the dock. Again = the next delivery
    ~/t drive    only the keyboard, for the tests by hand: stopping distance. ~/t drive 0.5 = faster
    ~/t keys     wheels AND lift with one keyboard, 0.1 m/s. Before order, directions and link have passed: only with the wheels in the AIR
    ~/t face     face and voice on a monitor at the Pi (face.py).  ~/t face try = every state, ~/t face off = end
    ~/t check    programs, USB names, space, clock.      ~/t off    stop ROS"""
import base64, contextlib, csv, glob, json, math, os, re, select, shutil, signal, statistics, struct, subprocess, sys, threading, time, zlib

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import words
from read_results import K, WHEELS, targets, turned

RESULTS = os.path.expanduser(os.environ.get('RESULTS', '~/results'))
LAUNCH = os.environ.get('ROBOT_LAUNCH', 'rmitbot_bringup rpi.launch.py').split()       # another file only for the test without the robot
DOCK_TAG, WARD_TAG = 'dock_tag', 'ward_tag'      # AprilTag 0 at the dock, 16 at the goal. Own names: the name in deliver.py is only sent after the check against the map (F99)
CAMERA_FRAME = 'camera'      # frame_id in camera_param.yaml
STATE = f'{RESULTS}/robot.json'         # the running ROS: process number, drive or full, its log. And the goal of the map
TOPICS = ['/cmd_vel', '/cmd_vel_keyboard', '/cmd_vel_navigation', '/cmd_vel_give_way', '/cmd_vel_unguarded', '/cmd_vel_mux', '/rmitbot_controller/cmd_vel',
          '/joint_states', '/mecanum_drive_controller/odometry', '/odometry/filtered', '/imu_sensor_broadcaster/imu', '/tf', '/tf_static', '/robot_description',
          '/scan', '/scan_things', '/map', '/plan', '/speed_limit', '/give_way', '/delivery_step', '/lift_goal', '/lift_state', '/lid_closed', '/lid_locked', '/badge',
          '/navigate_to_pose/_action/status', '/detections', '/rosout']
RUNS = {'forward': 3, 'side': 3, 'square': 2}       # so many runs, else it is not finished
SAFE = ('order', 'directions', 'link')  # without a real PASS of these the robot does not drive on the floor
STARTS = 1                              # of ROS in the test start
DEMO = os.environ.get('SCREEN') == 'demo'     # started by the demo page: no questions in front of an audience
SCREEN = 'SCREEN' in os.environ         # screen.py has started this: the page shows the cards and sends the answers
run = None                              # the test that is running


# ---------- write everything down ----------
one_writer = threading.RLock()


def put(text):
    """Several threads write here. Without the lock long lines (map, webcam) get mixed: 1201 of 6000 in a test (F108)"""
    with one_writer:
        sys.stdout.write(text)
        sys.stdout.flush()


def say(text='', end='\n'):
    if 'TURN THE SWITCH OFF' in text:
        tell(alarm=words.STOP['cut'])
    put(text + end)
    if run:
        run.log.write(time.strftime('%H:%M:%S ') + text + '\n')


def tell(**what):
    """One line for screen.py: what the page shows"""
    if SCREEN:
        put('@' + json.dumps(what) + '\n')


def has(thing):
    """Is it on the robot today: lift, mast, camera? The page asks for it, without the page everything is there. No red button since 2 Jan 2027"""
    return thing != 'button' and state().get('has', {}).get(thing, True)


def card(name, **fill):
    """A card of words.py with its gaps filled in. A name that is not there is a plain sentence"""
    fill = {**words.STOP, **fill}
    put = lambda v: v.format(**fill) if isinstance(v, str) else [put(q) for q in v] if isinstance(v, (list, tuple)) else v
    if name in words.CARDS:
        return {k: put(v) for k, v in words.CARDS[name].items()} | {'id': name}
    return {'id': '', 'title': name if has('button') else re.sub(r'(?i)red button pressed\? (then )?|: press the red button|, press the red button now', '', name), 'do': []}


def typed(seconds=None):
    """One line from the person, or None when nothing comes in that time. Letter by letter, so that no line waits where select() does not see it"""
    if seconds is not None and not select.select([0], [], [], seconds)[0]:
        return None
    line = b''
    while not line.endswith(b'\n'):
        c = os.read(0, 1)
        if not c:
            raise EOFError
        line += c
    return line.decode(errors='replace').strip()


def show(name, kind='watch', **fill):
    """Shows a card. kind: watch = no answer wanted, ok, yes, number, text, drive"""
    c = card(name, **fill)
    text = ' '.join([c['title'] + ('' if c['title'][-1:] in '?.!:' else '.'), *c['do'], *([c['look']] if c.get('look') else [])])
    if run:
        run.log.write(time.strftime('%H:%M:%S ') + text + '\n')
    if SCREEN:
        tell(card={**c, 'kind': kind, 'text': text, 'fill': {k: v for k, v in fill.items() if isinstance(v, (str, int, float))}})
    else:
        keys = c.get('buttons') or ([('y', c.get('yes', 'yes')), ('n', c.get('no', 'no'))] if kind == 'yes' else [])
        print(f'>> {text}' if kind in ('ok', 'watch', 'drive') else f'?? {text}', *[f'  {k} = {v}' for k, v in keys], sep='\n')
        print({'ok': '   Press Enter.', 'watch': '', 'drive': ''}.get(kind, '   Your answer: '), end='' if kind not in ('ok', 'watch', 'drive') else '\n', flush=True)
    return c


NOT_IN_DEMO = dict(goal='', goal_off=None, home_off=None, touched=None, helped=None, done='')     # question: the answer that is taken instead. None = not asked


def ask(name, kind='text', **fill):
    """Shows a card and waits for the answer. yes: True or False, number: a number or None, text: also an empty line, ok: only go on"""
    if DEMO and name in NOT_IN_DEMO:
        return NOT_IN_DEMO[name]
    while True:
        c = show(name, kind, **fill)
        a = typed()
        if kind == 'ok':
            return a
        if run:
            run.log.write(f'   answer: {a}\n')
            run.answers.append(f'{c["title"]}: {a}')
        if c.get('buttons') and a in [k for k, _ in c['buttons']]:
            return a
        if kind == 'yes' and a.lower()[:1] in ('y', 'n'):
            return a.lower()[0] == 'y'
        if kind == 'number':
            try:
                return float(a.replace(',', '.').removesuffix('cm')) if a else None
            except ValueError:
                pass
        if kind == 'text':
            return a


def ready(name, **fill):
    ask(name, 'ok', **fill)


def hand_on_switch(where, free='1 m', pic='air'):
    if alive(state().get('group')):
        robot().quiet()                 # never ask for motor power while an old goal still wants to drive
    if not ask('power', 'yes', where=words.WHERE.get(where, where).format(free=free), pic=pic):
        raise SystemExit('Stopped, nothing moved.')


STOPWATCH = 'stopwatch from Load until it drives'
SHEET = {       # where a person writes by hand: the headings of "test sheet Wednesday 30 Dec.docx", and what must be measured while the test runs. A test that is not here: the Pi saves everything
    'kill': 'section 2 (Air), all four columns, from the film',
    'drive': 'section 3 (Floor), "Stopping distance", line ~/t drive NAME: press k exactly on a tape line, measure from the line. After the last one: "Warm parts"',
    'map': 'section 4 (The map), lines A, B, C: three straight distances with the tape, wall to wall or door width',
    'empty': f'section 5 (The deliveries), line "empty": {STOPWATCH}, did the card open the lock',
    'box': f'section 5 (The deliveries), line "box": {STOPWATCH}, did the card open the lock',
    'nobadge': f'section 5 (The deliveries), line "nobadge": {STOPWATCH}', 'blocked': f'section 5 (The deliveries), line "blocked": {STOPWATCH}',
    'people': f'section 5 (The deliveries), LINE: {STOPWATCH}, did the card open the lock, closest to a person in cm. '
              'In three of them also section 6 (The hand-over): photo from the side WHILE the person takes the item, height of the tray floor WHILE it is up. In one of them: the table "without Wi-Fi"',
    'demo': f'section 5 (The deliveries), LINE, write "demo" beside it: {STOPWATCH}, did the card open the lock',
    'tray': 'section 7 (Tray up), the whole table. Then the height of the tray floor when it is down',
    'early': 'section 7 (Tray up), the last line. Watch the last metre: does the mast swing or the box slide'}
SHEET_AFTER = {'check': 'section 1 (Before the first start), all four lines', 'floor': 'section 3 (Floor): now ~/t drive once and ~/t drive 0.5 twice for the stopping distance, then "Warm parts"', 'off': 'section 8 (At the end)'}


def sheet(test, name=''):
    """The place on the sheet, or ''"""
    line = 'line "people"' if test == 'people' else 'line "more 1"'
    if test in ('people', 'demo'):      # the first with people has its own line. All others, also a demo: more 1, more 2 ...
        before = [q['test'] for q in results() if q['test'] in ('people', 'demo') and q['time'] > today() and q['verdict'] != 'STOPPED']
        n = len(before) + ('people' not in before)      # the line "people" stays free until the first with people
        if test == 'demo' or 'people' in before:
            line = f'line "more {n}"' if n <= 8 else 'below the table, the lines are used up'
    return SHEET.get(test, '').replace('NAME', '(0.2 m/s)' if name == '0.2' else name).replace('LINE', line)


class Run:
    """One test: its own folder with everything that was printed, typed and measured."""
    def __init__(self, test, name='', ros=False, drive=False):
        self.test, self.name, self.ros, self.drive = test, name, ros, drive
        self.folder = f'{RESULTS}/{time.strftime("%m%d_%H%M%S")}_{test}' + (f'_{name}' if name else '')
        self.answers, self.helpers, self.ended = [], [], threading.Event()
        self.sheet = sheet(test, name)

    def __enter__(self):
        try:
            return self.begin()
        except BaseException as e:      # Python calls __exit__ only when this has ended well
            if run is self:
                self.__exit__(type(e), e, None)
            raise

    def begin(self):
        global run
        tell(begun=True)            # from here the page keeps STOP in view, before it "Menu" still works
        os.makedirs(self.folder)
        self.log, run = open(f'{self.folder}/log.txt', 'w', buffering=1), self
        say(f'\n=== Test {self.test} {self.name}')
        if self.sheet:
            say(f'SHEET: {self.sheet}')
        self.watcher = threading.Thread(target=watch_pi, args=(self,), daemon=True)
        self.watcher.start()
        if self.ros:
            self.helper(['ros2', 'bag', 'record', '--disable-keyboard-controls', '-o', f'{self.folder}/bag', '--qos-profile-overrides-path', f'{HERE}/bag_qos.yaml', '--topics', *TOPICS], 'bag.txt')
        if self.drive:
            self.helper([sys.executable, '-u', f'{HERE}/record.py', 'drive'], 'record.txt')
            now = lambda: tail(f'{self.folder}/record.txt').rsplit('\r', 1)[-1]        # it writes over its own line
            if not wait(lambda: 'NOTHING' not in now() and ' lines' in now(), 10):
                say(f'LOOK: record.py does not get everything: {now().strip()}')
        if self.ros and not wait(lambda: glob.glob(f'{self.folder}/bag/*.mcap'), 10):
            say('LOOK: ros2 bag does not record, see bag.txt. The test goes on without it')
        return self

    def helper(self, command, file):    # its own session: our Ctrl+C must not end it. nice: recording waits when the robot needs the processor (F85)
        env = {**os.environ, 'RESULTS': self.folder, 'PYTHONUNBUFFERED': '1'}
        p = subprocess.Popen(['nice', '-n', '10', *command], stdin=subprocess.DEVNULL, stdout=open(f'{self.folder}/{file}', 'w'), stderr=subprocess.STDOUT, start_new_session=True, env=env)
        self.helpers.append(p)
        return p

    def stop_helpers(self):
        hands = signal.signal(signal.SIGINT, signal.SIG_IGN) if threading.current_thread() is threading.main_thread() else None     # one more Ctrl+C must not leave the camera running
        try:
            for p in self.helpers:
                end_group(p.pid, 8)
            self.helpers = []
        finally:
            if hands is not None:
                signal.signal(signal.SIGINT, hands)

    def csv(self):
        return next(iter(sorted(glob.glob(f'{self.folder}/*_drive.csv'))), None)

    def result(self, verdict, numbers):
        self.stop_helpers()
        self.ended.set()
        self.watcher.join(3)
        flags, volts, load = pi_summary(f'{self.folder}/pi.csv')
        if flags:
            verdict, numbers = 'LOOK' if verdict == 'PASS' and self.test not in SAFE else verdict, f'{numbers}; the Pi reports low voltage or heat (throttled {flags})'
        if volts and not volts_ok([float(v) for v in volts.split(' to ')]):
            verdict, numbers = 'LOOK' if verdict == 'PASS' and self.test not in SAFE else verdict, f'{numbers}; the 5 V of the Pi left {VOLTS[0]} to {VOLTS[1]} V'
        if load:
            numbers += f'; Pi load {load}'
        if volts:
            numbers += f'; 5 V: {volts}'
        self.verdict = verdict
        say(f'--- {verdict}: {numbers}')
        say('SHEET: ' + (self.sheet or 'nothing to write, the Pi has saved it') + ('' if verdict == 'PASS' else '. Something went wrong? Also section 9'))
        asked, note = len(self.answers), ''
        if verdict != 'STOPPED':
            try:
                note = ask('done', verdict=verdict, numbers=numbers, test=self.test, help=words.FAILED.get(self.test, ['Do it once more.']))
            except (KeyboardInterrupt, EOFError):       # the result must be saved in every case
                say()
        new = not os.path.exists(f'{RESULTS}/results.csv')
        with open(f'{RESULTS}/results.csv', 'a', newline='') as f:
            w = csv.writer(f)
            if not new and open(f'{RESULTS}/results.csv', 'rb').read()[-1:] != b'\n':
                f.write('\n')           # the last line was cut off: never write on behind it
            if new:
                w.writerow(['time', 'test', 'run', 'verdict', 'numbers', 'answers', 'note', 'folder', 'commit', 'ros_log'])
            answers = self.answers[:asked]
            w.writerow([time.strftime('%Y-%m-%d %H:%M:%S'), self.test, self.name, verdict, numbers, ' | '.join(answers), note, os.path.basename(self.folder), commit(), os.path.basename(state().get('log') or '')])
            f.flush()
            os.fsync(f.fileno())        # a battery that is pulled now must not damage it (30 Dec)

    def __exit__(self, kind, error, _):
        global run
        if kind is not None and not self.ended.is_set():
            self.result('STOPPED', 'Ctrl+C' if kind is KeyboardInterrupt else f'{error}' or kind.__name__)
        self.stop_helpers()
        self.ended.set()
        run = None
        self.log.close()


def tail(path, size=400):
    try:
        with open(path, 'rb') as f:
            f.seek(max(0, os.path.getsize(path) - size))
            return f.read().decode(errors='replace')
    except OSError:
        return ''


def commit():
    p = subprocess.run(['git', '-C', HERE, 'describe', '--always', '--dirty'], capture_output=True, text=True)
    return p.stdout.strip() or 'unknown'


def wait(check, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return True
        time.sleep(0.05)
    return bool(check())


# ---------- the Pi itself ----------
def vcgencmd(*words):
    for front in ([], ['sudo', '-n']):
        try:
            p = subprocess.run([*front, 'vcgencmd', *words], capture_output=True, text=True, timeout=2)
            if p.returncode == 0 and '=' in p.stdout:
                return p.stdout.split('=')[1].strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    return ''


def watch_pi(r):
    """Twice a second: processor, temperature, low-voltage flag and the 5 V that the Pi measures itself."""
    def cpu():
        v = [int(x) for x in open('/proc/stat').readline().split()[1:9]]
        return sum(v), v[3] + v[4]
    before = cpu()
    with open(f'{r.folder}/pi.csv', 'w', buffering=1) as f:
        f.write('time,cpu_percent,temperature_c,throttled,volts_5v\n')
        while not r.ended.wait(0.5):
            now = cpu()
            load, before = 100 * (1 - (now[1] - before[1]) / max(1, now[0] - before[0])), now
            try:
                hot = int(open('/sys/class/thermal/thermal_zone0/temp').read()) / 1000
            except (OSError, ValueError):
                hot = 0
            f.write(f'{time.time():.2f},{load:.0f},{hot:.0f},{vcgencmd("get_throttled")},{vcgencmd("pmic_read_adc", "EXT5V_V").rstrip("V")}\n')


STOP_UPDATES = 'sudo systemctl stop unattended-upgrades apt-daily.timer apt-daily-upgrade.timer'


def updates():
    """Can Ubuntu update itself in the middle of a test? On the real Pi this made Nav2 give up on a free way (F85)."""
    p = subprocess.run(['systemctl', 'is-active', 'apt-daily.timer', 'apt-daily-upgrade.timer'], capture_output=True, text=True)
    return 'active' in p.stdout.split() or subprocess.run(['pgrep', '-f', 'bin/unattended-upgrade$'], capture_output=True).returncode == 0


VOLTS = 4.75, 5.25           # the 5 V of the Pi


def volts_ok(values):
    return all(VOLTS[0] <= v <= VOLTS[1] for v in values)


def pi_summary(path):
    try:
        rows = [q for q in csv.DictReader(open(path)) if q['volts_5v'] is not None]
    except OSError:
        return '', '', ''
    load, volts = [float(q['cpu_percent']) for q in rows], [float(q['volts_5v']) for q in rows if q['volts_5v']]
    flags = [int(q['throttled'], 16) for q in rows if q['throttled'].startswith('0x')] or [0]
    new = flags[-1] & ~flags[0] | flags[-1] & 0xF       # during this test or now. The high bits stay set until the Pi restarts
    return (hex(new) if new else '', f'{min(volts):.2f} to {max(volts):.2f}' if volts else '',
            f'{statistics.mean(load):.0f}% average, {max(load):.0f}% most' if load else '')


# ---------- start and stop ROS ----------
def state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def save_state(**more):
    os.makedirs(RESULTS, exist_ok=True)
    now = {**state(), **more}           # read first: opening the file for writing empties it
    with open(STATE + '.new', 'w') as f:
        json.dump(now, f)
    os.replace(STATE + '.new', STATE)   # in one step: the page reads it at the same time


def results():
    """The lines of results.csv. A pulled battery can leave zero bytes in it, they do not count"""
    try:
        text = open(f'{RESULTS}/results.csv', errors='replace').read().replace('\0', '')
    except OSError:
        return []
    return [q for q in csv.DictReader(text.splitlines()) if q.get('time') and q.get('verdict')]


def today():
    """Results from before this time do not count. The page knows when something on the robot was changed, else 16 hours"""
    return state().get('since') or time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.time() - 16 * 3600))


def passed(name):
    """Did the last run of this test end without a FAIL, since today()? With several runs: the last ones."""
    mine = [q['verdict'] for q in results() if q['test'] == name and q['time'] > today()]
    n = RUNS.get(name, 1)
    return len(mine) >= n and all(v in (('PASS',) if name in SAFE else ('PASS', 'LOOK')) for v in mine[-n:])


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except (OSError, TypeError):
        return False


def end_group(group, seconds):
    for sig, sec in ((signal.SIGINT, seconds), (signal.SIGTERM, 3), (signal.SIGKILL, 2)):
        try:
            os.killpg(group, sig)
        except OSError:
            return
        end = time.monotonic() + sec
        while time.monotonic() < end:
            try:
                os.waitpid(group, os.WNOHANG)       # only if it is our own child: else it stays in the list as a zombie
            except OSError:
                pass
            if not alive(group):
                return
            time.sleep(0.1)


def running(name):
    """Process numbers of a program, only in our own ROS domain (on the Pi there is only one)."""
    def domain(pid):
        try:
            return re.search(r'(?:^|\0)ROS_DOMAIN_ID=(\d+)', open(f'/proc/{pid}/environ', errors='replace').read())
        except OSError:
            return None
    p = subprocess.run(['pgrep', '-f', name], capture_output=True, text=True)
    ours = os.environ.get('ROS_DOMAIN_ID', '0')
    return [int(x) for x in p.stdout.split() if int(x) != os.getpid() and ((m := domain(x)) and m.group(1) or '0') == ours]


def ros_off(ask_first=True):
    s = state()
    if alive(s.get('group')):
        if ask_first and s.get('goal') and not ask('map_lost', 'yes'):
            raise SystemExit('Nothing changed.')
        say('Stopping ROS ...')
        time.sleep(2)                   # the limiter has braked by then
        end_group(s['group'], 15)
    save_state(group=None, mode=None, goal=None, map=None)
    if _robot:
        _robot.tf.clear()               # the places of the old map
    if running('ros2_control_node'):
        raise SystemExit('ROS still runs in another window, started by hand. Ctrl+C there, then again.')


def clean_memory():
    """New ROS programs can hang on a lock that a killed one has left in shared memory (F86). Clears it like a restart does, but only when nobody uses it."""
    with contextlib.suppress(subprocess.TimeoutExpired):
        subprocess.run(['ros2', 'daemon', 'stop'], capture_output=True, timeout=20)

    def uses(pid):
        try:
            return '/dev/shm/fastrtps' in open(f'/proc/{pid}/maps', errors='replace').read()
        except OSError:
            return False
    if any(uses(p) for p in os.listdir('/proc') if p.isdigit()):
        return False
    for f in glob.glob('/dev/shm/*fastrtps*'):
        with contextlib.suppress(OSError):      # belongs to another user
            os.remove(f)
    return True


def off():
    ros_off()
    say('ROS is off.' if clean_memory() else 'ROS is off. Another ROS program still runs, so the shared memory stays as it is.')


def ros_on(mode, fresh=False, tell=True):
    """mode: drive = wheels, gyro, limiter. full = also lidar, map, Nav2, decide.py. Returns the seconds until the ESP32 answered, None = was running."""
    s = state()
    if alive(s.get('group')) and s.get('mode') == mode and not fresh and running('ros2_control_node'):      # without the last one it is only half alive, after `kill`
        robot().need('wheels', 'imu', 'ekf')
        return None
    ros_off()
    forget_robot()                      # our own node uses the shared memory too
    clean_memory()
    if tell:
        ready('ros')
    if updates():
        say(f'LOOK: automatic updates are on, they can disturb a test. In a second window: {STOP_UPDATES}')
    os.makedirs(RESULTS, exist_ok=True)
    log = f'{RESULTS}/{time.strftime("%m%d_%H%M%S")}_ros_{mode}.log'
    start = time.monotonic()
    p = subprocess.Popen(['ros2', 'launch', *LAUNCH, f'full:={"true" if mode == "full" else "false"}'], stdin=subprocess.DEVNULL, stdout=open(log, 'w'), stderr=subprocess.STDOUT,
                         start_new_session=True, env={**os.environ, 'PYTHONUNBUFFERED': '1'})
    save_state(group=p.pid, mode=mode, log=log, goal=None, map=None, dock_tag=None)
    text = lambda: open(log, errors='replace').read()
    try:
        wait(lambda: re.search('Hardware started|No readable data|interacting with port|Caught exception in launch', text()) or p.poll() is not None, 60)
    except KeyboardInterrupt:
        ros_off(False)
        raise
    if 'Hardware started' not in text():
        why = 'No readable data from the ESP32 (F70)' if 'No readable data' in text() else 'The port of the ESP32 does not open: cable, name /dev/esp32' if 'interacting with port' in text() else 'ROS did not start'
        ros_off(False)
        raise SystemExit(f'{why}. See {log}')
    took = time.monotonic() - start
    say(f'The ESP32 answers after {took:.1f} s. Waiting for the gyro ...')
    robot().need('wheels', 'imu', 'ekf')
    time.sleep(1)                       # a robot that turns before the EKF knows the gyro has a wrong heading for ever (F74)
    return took


# ---------- listen and drive ----------
class Robot:
    def __init__(self):
        import rclpy
        from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
        from action_msgs.srv import CancelGoal
        from geometry_msgs.msg import TwistStamped
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import Image, Imu, JointState, LaserScan
        from std_msgs.msg import String
        from tf2_ros import Buffer, TransformBroadcaster, TransformListener
        rclpy.init(signal_handler_options=rclpy.signals.SignalHandlerOptions.NO)       # Ctrl+C is ours
        self.rclpy, self.Twist, self.node = rclpy, TwistStamped, rclpy.create_node('day')
        self.last, self.when, self.count, self.steps, self.top, self.top_up, self.up = {}, {}, {}, [], 0.0, 0.0, False
        self.pauses, self.photos, self.wanted, self.eyes = 0, {}, threading.Event(), {}       # photos: path and whether it is saved. eyes: what camera_watch listens to, once per program
        self.hold = None            # pause, since when: 0 m/s on the topic of the keyboard, which twist_mux prefers to Nav2. Nav2 waits at most 30 s, then it gives up this way (nav2_params.yaml)
        self.node.create_timer(0.1, lambda: self.hold and self.send(0, 0, 0))
        self.gone, self.gone_at = 0.0, None         # metres driven since the start of a delivery, and where that was last counted
        self.heard, self.kinds = {}, {n: (k, t) for k, t, n in ((JointState, '/joint_states', 'wheels'), (Odometry, '/mecanum_drive_controller/odometry', 'odom'), (Odometry, '/odometry/filtered', 'ekf'),
                                  (Imu, '/imu_sensor_broadcaster/imu', 'imu'), (LaserScan, '/scan', 'scan'), (TwistStamped, '/rmitbot_controller/cmd_vel', 'sent'))}
        self.hear()
        self.node.create_subscription(String, '/delivery_step', lambda m: self.steps.append((time.monotonic(), m.data, self.place())), QoSProfile(depth=20, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.node.create_subscription(String, '/lift_state', lambda m: setattr(self, 'up', m.data != 'down' if m.data != 'unknown' else self.up), 10)       # unknown = panel.py has not asked for a while: as before
        self.pub = self.node.create_publisher(TwistStamped, '/cmd_vel_keyboard', 10)
        self.canceller = self.node.create_client(CancelGoal, '/navigate_to_pose/_action/cancel_goal')
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self.node)
        self.tag_out = TransformBroadcaster(self.node)        # here, before the thread below starts
        if SCREEN:
            self.live()
        self.thread = threading.Thread(target=self.spin, daemon=True)
        self.thread.start()

    def spin(self):
        try:
            self.rclpy.spin(self.node)
        except Exception:
            pass

    def hear(self):
        from rclpy.qos import qos_profile_sensor_data
        for n, (kind, topic) in self.kinds.items():
            if n not in self.heard:
                self.heard[n] = self.node.create_subscription(kind, topic, lambda m, n=n: self.new(n, m), qos_profile_sensor_data)

    def rest(self, *names):
        """Stops listening to these, in the thread that listens. They come 30 to 100 times a second and Python pays for each one, Nav2 on the Pi needs that time. record.py saves them anyway"""
        def once():
            timer.cancel()
            for n in names:
                if n in self.heard:
                    self.node.destroy_subscription(self.heard.pop(n))
        timer = self.node.create_timer(0.1, once)

    def new(self, name, m):
        self.last[name], self.when[name] = m, time.monotonic()
        self.count[name] = self.count.get(name, 0) + 1
        if name == 'sent':
            self.top = max(self.top, math.hypot(m.twist.linear.x, m.twist.linear.y))
            if self.up:
                self.top_up = max(self.top_up, math.hypot(m.twist.linear.x, m.twist.linear.y))

    def watch_pictures(self):           # only the test `camera`: 30 pictures per second cost too much while it drives
        from sensor_msgs.msg import Image
        from rclpy.qos import qos_profile_sensor_data
        self.node.create_subscription(Image, '/image_raw', lambda m: self.new('image', m), qos_profile_sensor_data)

    def camera_watch(self, end, live=False):
        """Until `end`: saves the photos that photo() asks for. live: also a small picture for the demo page, at most 2.5 per second, with a frame around each AprilTag, never saved.
        The camera sends 30 pictures per second. The listening thread only keeps the newest one, still packed: it also hears the lidar and the place of the robot, so the work is done in a thread of its own"""
        import cv2
        import numpy
        from apriltag_msgs.msg import AprilTagDetectionArray
        from rclpy.qos import qos_profile_sensor_data
        from rclpy.serialization import deserialize_message
        from sensor_msgs.msg import Image
        eyes = self.eyes
        self.photos.clear()             # a photo that the last run could not take must not be taken now
        eyes.update(newest=None, tags=(0.0, []))
        if 'pictures' not in eyes:
            eyes['pictures'] = self.node.create_subscription(Image, '/image_raw', lambda data: eyes.update(newest=data), qos_profile_sensor_data, raw=True)
        if live and 'found' not in eyes:
            eyes['found'] = self.node.create_subscription(AprilTagDetectionArray, '/detections', lambda m: eyes.update(tags=(time.monotonic(), m.detections)), qos_profile_sensor_data)

        def work():
            while not end.is_set():
                self.wanted.wait(0.4)
                self.wanted.clear()
                data, eyes['newest'] = eyes['newest'], None
                m = deserialize_message(data, Image) if data else None
                if not m or not m.height:       # no camera yet. The pretend robot sends empty pictures
                    continue
                a = numpy.frombuffer(m.data, numpy.uint8).reshape(m.height, m.step)[:, :3 * m.width].reshape(m.height, m.width, 3)
                a = cv2.cvtColor(a, cv2.COLOR_RGB2BGR) if m.encoding == 'rgb8' else a.copy()
                for path in [p for p, done in list(self.photos.items()) if not done]:
                    self.photos[path] = cv2.imwrite(path, a)
                    if self.photos[path]:
                        say(f'   Photo saved: {os.path.basename(path)}')
                if live and not end.is_set():
                    at, found = eyes['tags']
                    found = found if time.monotonic() - at < 0.5 else []
                    for q in found:
                        cv2.polylines(a, [numpy.array([[round(c.x), round(c.y)] for c in q.corners], numpy.int32)], True, (60, 200, 60), 6)
                    small = cv2.resize(a, (320, 320 * m.height // m.width), interpolation=cv2.INTER_AREA)
                    tell(camera=dict(jpg=base64.b64encode(cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 70])[1]).decode(), tags=[q.id for q in found]))
        threading.Thread(target=work, daemon=True).start()

    def photo(self, folder, name):
        """One picture of the webcam as photo_NAME.jpg, once per run, taken by camera_watch. No video: that costs the Pi more and films people"""
        path = f'{folder}/photo_{name}.jpg'
        if path not in self.photos:
            self.photos[path] = False
            self.wanted.set()
        return path

    def fresh(self, *names, age=0.5):
        return all(time.monotonic() - self.when.get(n, -99) < age for n in names)

    def need(self, *names, seconds=40):
        if not wait(lambda: self.fresh(*names), seconds):
            raise SystemExit('Nothing arrives from: ' + ', '.join(n for n in names if not self.fresh(n)))

    def wheels(self):
        m = self.last['wheels']
        v = {n.removesuffix('_wheel_joint'): s for n, s in zip(m.name, m.velocity)}
        return [v.get(w, math.nan) for w in WHEELS]

    def yaw(self, name):
        q = self.last[name].orientation if name == 'imu' else self.last[name].pose.pose.orientation
        return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y**2 + q.z**2))

    def look(self, a, b, age=None, at=None):
        """x, y, z, yaw of b seen from a, or None. at: then, not now"""
        try:
            t = self.tf.lookup_transform(a, b, self.rclpy.time.Time.from_msg(at) if at else self.rclpy.time.Time())
        except Exception:
            return None
        if age and self.node.get_clock().now().nanoseconds / 1e9 - t.header.stamp.sec - t.header.stamp.nanosec / 1e9 > age:
            return None
        q, p = t.transform.rotation, t.transform.translation
        return p.x, p.y, p.z, 2 * math.atan2(q.z, q.w)

    def place(self):
        """x, y, degrees on the map"""
        p = self.look('map', 'base_footprint', 2)
        return None if p is None else (p[0], p[1], math.degrees(math.remainder(p[3], 2 * math.pi)))

    @contextlib.contextmanager
    def watch_map(self):
        """Collects by how much the map suddenly moves the robot: (metres, degrees), five times a second."""
        jumps, done, old = [], threading.Event(), None

        def look():
            nonlocal old
            while not done.wait(0.2):
                m, o = self.look('map', 'odom', 2), self.look('odom', 'base_footprint')
                if m and o:
                    at = lambda q: (q[0] + math.cos(q[3]) * o[0] - math.sin(q[3]) * o[1], q[1] + math.sin(q[3]) * o[0] + math.cos(q[3]) * o[1])
                    if old:
                        jumps.append((math.dist(at(m), at(old)), abs(math.degrees(math.remainder(m[3] - old[3], 2 * math.pi)))))
                    old = m
        t = threading.Thread(target=look, daemon=True)
        t.start()
        try:
            yield jumps
        finally:
            done.set()
            t.join()

    def way(self, start, end):
        """Metres that Nav2 would drive from start to end (x, y, degrees on the map), None = no way. Nothing moves"""
        from nav2_msgs.action import ComputePathToPose
        from rclpy.action import ActionClient
        self.planner = getattr(self, 'planner', None) or ActionClient(self.node, ComputePathToPose, 'compute_path_to_pose')
        if not self.planner.wait_for_server(15):
            raise SystemExit('Nothing arrives from: the planner')
        g = ComputePathToPose.Goal()
        g.use_start = True
        for p, (x, y, a) in ((g.start, start), (g.goal, end)):
            p.header.frame_id, p.pose.position.x, p.pose.position.y = 'map', float(x), float(y)
            p.pose.orientation.z, p.pose.orientation.w = math.sin(math.radians(a) / 2), math.cos(math.radians(a) / 2)
        sent = self.planner.send_goal_async(g)
        if not wait(sent.done, 5) or not sent.result().accepted:
            return None
        answer = sent.result().get_result_async()
        if not wait(answer.done, 10):
            return None
        p = [(q.pose.position.x, q.pose.position.y) for q in answer.result().result.path.poses]
        return sum(math.dist(u, v) for u, v in zip(p, p[1:])) if len(p) > 1 else None

    def live(self):
        """For the page, four times a second: place, lidar, speed. The map only when there is a new one"""
        from nav_msgs.msg import OccupancyGrid, Path
        from rclpy.qos import DurabilityPolicy, QoSProfile
        from std_msgs.msg import String

        def picture(m):             # a PNG with three colours: wall, free, and not seen yet = see-through
            self.new('map', m)
            w, h, data = m.info.width, m.info.height, bytes(q % 256 for q in m.data)
            data = data.translate(bytes(0 if v > 100 else 2 if v >= 50 else 1 for v in range(256)))
            part = lambda name, d: struct.pack('>I', len(d)) + name + d + struct.pack('>I', zlib.crc32(name + d))
            rows = b''.join(b'\0' + data[i * w:(i + 1) * w] for i in reversed(range(h)))
            file = b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0)) + part(b'PLTE', bytes((0, 0, 0, 255, 255, 255, 21, 24, 26))) + part(b'tRNS', b'\0\xff\xff') + part(b'IDAT', zlib.compress(rows)) + part(b'IEND', b'')
            r, o = m.info.resolution, m.info.origin.position
            tell(map=dict(png=base64.b64encode(file).decode(), x=o.x, y=o.y, w=w * r, h=h * r))
        self.node.create_subscription(OccupancyGrid, '/map', picture, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

        route, says = [], ['', 0.0]
        def plan(m):
            route[:] = [(round(p.pose.position.x, 2), round(p.pose.position.y, 2)) for p in [*m.poses[::4], *m.poses[-1:]]]
        self.node.create_subscription(Path, '/plan', plan, 10)
        self.node.create_subscription(String, '/give_way', lambda m: says.__setitem__(slice(None), [m.data, time.monotonic()]), 10)      # decide.py: why it does not simply drive on

        def look():
            at, v = self.place() if state().get('mode') == 'full' else None, self.last['sent'].twist if self.fresh('sent') else None
            if at and (self.gone_at is None or math.dist(at[:2], self.gone_at) > 0.05):       # steps of 5 cm: standing still must not count
                self.gone += math.dist(at[:2], self.gone_at) if self.gone_at else 0
                self.gone_at = at[:2]
            dots = [(round(x, 2), round(y, 2)) for x, y in self.spots()[::3]] if self.fresh('scan', age=1) else []
            seen = [(round(x, 2), round(y, 2)) for x, y in self.spots('map')[::2]] if DEMO and at and self.fresh('scan', age=1) else []
            tell(live=dict(at=at, hold=self.hold and round(time.monotonic() - self.hold, 1), gone=round(self.gone, 2), dots=dots, seen=seen, route=route, says=says[0] if time.monotonic() - says[1] < 1 else '', v=v and [round(q, 2) for q in (v.linear.x, v.linear.y, v.angular.z)]))
        self.node.create_timer(0.25, look)

    def fit(self):
        """Which part of the lidar points lies within 10 cm of a wall of the map. Low = it is not where the map thinks"""
        m, spots = self.last.get('map'), self.spots('map') or []
        if m is None or not spots:
            return None
        i, good = m.info, 0
        for x, y in spots:
            c, w = int((x - i.origin.position.x) / i.resolution), int((y - i.origin.position.y) / i.resolution)
            k = math.ceil(0.1 / i.resolution)
            good += any(m.data[v * i.width + u] >= 50 for v in range(max(0, w - k), min(i.height, w + k + 1)) for u in range(max(0, c - k), min(i.width, c + k + 1)))
        return good / len(spots)

    def spots(self, frame='base_footprint'):
        """What the lidar sees: metres ahead and left of the middle of the robot. frame='map': places on the map, where the robot was when it looked"""
        m = self.last['scan']
        l = self.look(frame, m.header.frame_id, at=m.header.stamp if frame == 'map' else None)
        if l is None:
            return []
        return [(l[0] + r * math.cos(l[3] + m.angle_min + i * m.angle_increment), l[1] + r * math.sin(l[3] + m.angle_min + i * m.angle_increment)) for i, r in enumerate(m.ranges) if math.isfinite(r) and r > 0]

    def nearest(self):
        """metres from the middle of the robot and direction in degrees (0 = front, 90 = left)"""
        spots = self.spots()
        if not spots:
            return None
        x, y = min(spots, key=lambda q: math.hypot(*q))
        return math.hypot(x, y), math.degrees(math.atan2(y, x))

    def send(self, x, y, turn):
        m = self.Twist()
        m.header.stamp, m.header.frame_id = self.node.get_clock().now().to_msg(), 'base_footprint'
        m.twist.linear.x, m.twist.linear.y, m.twist.angular.z = float(x), float(y), float(turn)
        self.pub.publish(m)

    def cancel(self):
        """Every goal of Nav2, also one whose program has been killed"""
        from action_msgs.srv import CancelGoal
        if state().get('mode') == 'full':
            if self.canceller.wait_for_service(2):
                wait(self.canceller.call_async(CancelGoal.Request()).done, 2)

    def quiet(self):
        """Waits until the wheels have been told 0 for half a second. Else the robot jumps when the button is released."""
        self.cancel()
        since = [math.inf]

        def zero():
            s = self.last['sent'].twist if self.fresh('sent') else None
            still = s and max(abs(s.linear.x), abs(s.linear.y), abs(s.angular.z)) < 0.001
            since[0] = min(since[0], time.monotonic()) if still else math.inf
            return time.monotonic() - since[0] > 0.5
        if not wait(zero, 10):
            raise SystemExit('Button stays PRESSED: something still wants to drive the wheels, or the limiter is silent. ~/t off, then again.')

    def drive(self, x, y, turn, until, most):
        """Sends the command until until() is true, at most so many seconds, then brakes. Stops at once if a wheel does something else."""
        if running('teleop_twist_keyboard'):
            raise SystemExit('The keyboard program still runs, it would steer too. Close it (Ctrl+C in its window).')
        self.need('wheels', 'sent', seconds=10)
        start = bad = time.monotonic()
        fault, v, turned = None, self.wheels(), False
        try:
            while time.monotonic() - start < most and not until():
                self.send(x, y, turn)
                time.sleep(0.05)
                if not self.fresh('wheels', 'sent'):
                    fault = 'no wheel speeds any more'
                    break
                s, v = self.last['sent'].twist, self.wheels()
                want = targets(s.linear.x, s.linear.y, s.angular.z)
                if max(map(abs, v)) > 1.5 * max(map(abs, targets(x, y, turn))) + 4:
                    fault = 'a wheel races away'
                    break
                if all(abs(w) < 1 or q * w > 0.3 * w * w for q, w in zip(v, want)):
                    bad = time.monotonic()
                    turned = turned or max(map(abs, want)) >= 1
                elif time.monotonic() - bad > (0.7 if turned else 1.2):      # it would get more and more power. From standing still on the floor a wheel needed up to 0.72 s (F109)
                    fault = 'a wheel does not turn, or turns the wrong way'
                    break
        finally:
            for _ in range(10):
                self.send(0, 0, 0)
                time.sleep(0.05)
        if fault:
            say(f'!! TURN THE SWITCH OFF. {fault}: ' + ', '.join(f'{w} {q:.1f}' for w, q in zip(WHEELS, v)))
            raise SystemExit(fault)
        wait(lambda: self.fresh('wheels') and max(map(abs, self.wheels())) < 0.1, 4)


def judge(path, *more):
    """read_results.py on one file. Returns its verdict and the lines that are not PASS."""
    if not path:
        return 'FAIL', 'no wheel speeds recorded, see record.txt'
    p = subprocess.run([sys.executable, f'{HERE}/read_results.py', path, *more], capture_output=True, text=True)
    say(p.stdout + p.stderr)
    lines = [l.strip() for l in p.stdout.split('\n')]
    bad = [l for l in lines if l.startswith(('FAIL', 'LOOK'))]
    word = 'FAIL' if any(l.startswith('FAIL') for l in bad) or p.returncode else 'LOOK' if bad else 'PASS'
    return word, '; '.join(re.sub(r'\s+', ' ', l) for l in bad)


# ---------- the tests ----------
def is_lidar(name):
    """Asks the device on this socket for its number, as the lidar program does. Only while ROS is off"""
    try:
        import serial
        with serial.Serial(name, 115200, timeout=0.5, write_timeout=0.5) as port:
            port.dtr = False
            time.sleep(0.5)
            port.write(b'\xa5\x25')        # stop, then: who are you
            time.sleep(0.1)
            port.reset_input_buffer()
            port.write(b'\xa5\x50')
            return port.read(7)[:2] == b'\xa5\x5a'
    except Exception:
        return False


def check():
    bad = 0

    def line(ok, text, help_=''):
        nonlocal bad
        bad += not ok
        seen.append(('  ok   ' if ok else '  BAD  ') + text + ('' if ok else f'   -> {help_}'))
        print(seen[-1])
    seen = []
    os.makedirs(RESULTS, exist_ok=True)
    home = os.path.expanduser('~/t')
    with open(home, 'w') as f:
        f.write(f'#!/bin/bash\nexec python3 "{HERE}/day.py" "$@"\n')
    os.chmod(home, 0o755)
    print(f'~/t is ready. Results: {RESULTS}, code: {commit()}')
    have = subprocess.run(['ros2', 'pkg', 'list'], capture_output=True, text=True).stdout.split()
    for p in ('rmitbot_bringup', 'rosbag2_storage_mcap', 'teleop_twist_keyboard', 'nav2_map_server', 'slam_toolbox', 'rplidar_ros', 'laser_filters', *(('usb_cam', 'apriltag_ros') if has('camera') else ())):
        line(p in have, p, f'The program {p} is missing. Type in a terminal: bash ~/ROS2/setup_pi.sh full')
    lidar_at = [d for d in ('/dev/rplidar', '/dev/esp_lift') if is_lidar(d)] if not alive(state().get('group')) else []
    line(lidar_at != ['/dev/esp_lift'], 'lidar in its own USB socket', 'The lidar and the lift cable are swapped. Change the two over at the Pi.')
    for dev, step in (('/dev/esp32', 'The ESP32 of the wheels is not found. Push its USB cable in, at the Pi and at the board. Same socket as always.'), ('/dev/rplidar', 'The lidar is not found. Push its USB cable in, at the Pi and at the lidar. Same socket as always.'),
                      ('/dev/esp_lift', 'The ESP32 of the lift is not found. Push its USB cable in. No lift today? Say so under "What is on the robot".')):
        if dev != '/dev/esp_lift' or has('lift'):
            line(os.path.exists(dev), dev, step)
    if has('camera'):
        line(bool(webcam()), f'webcam {webcam() or ""}'.strip(), 'The webcam is not found. Push its USB cable in, at the Pi. No webcam today? Say so under "What is on the robot".')
    gb = shutil.disk_usage(RESULTS).free / 1e9
    line(gb > 3, f'{gb:.0f} GB free', 'The memory card is almost full. Copy the folder results to the laptop, then make room.')
    clock = subprocess.run(['timedatectl', 'show', '-p', 'NTPSynchronized', '--value'], capture_output=True, text=True).stdout.strip()
    line(clock == 'yes', 'clock', 'The Pi has no internet, so its clock can be wrong. The tests still work.')
    flags, volts = vcgencmd('get_throttled'), []
    for _ in range(10):         # 3 s: one look can miss a dip
        volts += [float(v) for v in [vcgencmd('pmic_read_adc', 'EXT5V_V').rstrip('V')] if v]
        time.sleep(0.3)
    line(flags == '0x0', f'no low voltage since the start of the Pi ({flags or "vcgencmd does not answer"})', 'The Pi had too little voltage since it was switched on. Check the plug and the converter, then restart the Pi.')
    line(volts and volts_ok(volts), f'5 V of the Pi: {min(volts):.2f} to {max(volts):.2f} V' if volts else 'the Pi cannot measure its own 5 V', f'The Pi gets {min(volts):.2f} V, it needs {VOLTS[0]} to {VOLTS[1]} V. Check the converter, the cable and the plug.' if volts else 'The Pi cannot measure its own voltage. Use the multimeter.')
    try:
        usb = int.from_bytes(open('/proc/device-tree/chosen/power/usb_max_current_enable', 'rb').read(), 'big')
    except OSError:
        usb = 0
    line(usb == 1, 'USB sockets may give 1.6 A together', 'USB current too low for the lidar. Add usb_max_current_enable=1 to /boot/firmware/config.txt and restart the Pi.')
    line(not updates(), 'no automatic updates', f'Automatic updates can slow the Pi down in a test. Type in a terminal: {STOP_UPDATES}')
    line(SCREEN or 'TMUX' in os.environ, 'tmux', 'Start tmux first. Without it, a lost Wi-Fi connection ends the test.')
    line(not running('ros2_control_node') or alive(state().get('group')), 'no ROS from another window', 'The robot software already runs in another window. Press Ctrl+C there.')
    print('All fine.' if not bad else f'{bad} points above.')
    if SCREEN:
        points = [q.split('   -> ')[1] for q in seen if 'BAD' in q]
        tell(card={**card('check', title='System check passed' if not points else f'System check: {len(points)} fault{"s" * (len(points) > 1)}'), 'do': points or ['Cables, software, storage and voltage are in order.'], 'kind': 'ok', 'text': 'check'})
        typed()
    print('SHEET: ' + SHEET_AFTER['check'])
    supply = input('?? Which supply is the Pi on? (r = the robot, c = official charger, Enter = something else): ').strip().lower() if sys.stdin.isatty() else ''
    with open(f'{RESULTS}/checks.txt', 'a') as f:
        f.write(f'\n{time.strftime("%F %T")}, code {commit()}, supply: {dict(r="robot", c="official charger").get(supply, supply or "not said")}\n' + '\n'.join(seen) + '\n')


def start():
    with Run('start') as r:
        times, fault = [], ''
        for i in range(STARTS):
            say(f'Start {i + 1} of {STARTS}')
            try:
                times.append(ros_on('drive', fresh=True, tell=i == 0))
                robot().need('wheels', 'odom', 'imu', seconds=30)
            except SystemExit as e:
                fault = str(e)
                break
        r.result('FAIL' if fault else 'PASS', f'{len(times)} of {STARTS} starts, ESP32 answers after ' + ', '.join(f'{t:.1f}' for t in times) + ' s' + (f'. {fault}' if fault else ''))


def order():
    ros_on('drive')
    with Run('order', ros=True) as r:
        b, wrong = robot(), []
        b.need('wheels')
        for goal in WHEELS:
            name = goal.replace('_', ' ').upper()
            show('order', wheel=name.lower(), n=WHEELS.index(goal))
            way, start, last, moved = [0.0] * 4, time.monotonic(), time.monotonic(), time.monotonic()
            # goes on only when all wheels have stood still for 2 s: the rest of the same turn must not count for the next wheel (30 Dec)
            while time.monotonic() - moved < 2 or max(map(abs, way)) < 3 and time.monotonic() - start < 40:
                if time.monotonic() - start > 60:
                    raise SystemExit('A wheel does not come to rest. Motor power really OFF?')
                time.sleep(0.02)
                dt, last = time.monotonic() - last, time.monotonic()
                way = [a + v * dt for a, v in zip(way, b.wheels())]
                moved = last if max(map(abs, b.wheels())) > 0.1 else moved
                if 0.3 < max(map(abs, way)) < 3 and 2 < last - moved < 2.05:
                    tell(hint=words.HINTS['further'])
            i = max(range(4), key=lambda k: abs(way[k]))
            ok = WHEELS[i] == goal and way[i] >= 3 and all(abs(q) < 0.6 for k, q in enumerate(way) if k != i)
            say((f'   right, that was the {name.lower()} wheel: ' if ok else f'   WRONG, that was not only the {name.lower()} wheel: ') + ', '.join(f'{w} {q:+.1f}' for w, q in zip(WHEELS, way)) + ' rad')
            wrong += [] if ok else [name]
        r.result('FAIL' if wrong else 'PASS', 'wrong: ' + ', '.join(wrong) if wrong else 'all four: right wheel, positive')


def directions():
    ros_on('drive')
    with Run('directions', ros=True, drive=True) as r:
        b, wrong = robot(), []
        hand_on_switch('air')
        for name, x, y, turn in (('forward', .1, 0, 0), ('backward', -.1, 0, 0), ('slide LEFT', 0, .1, 0), ('turn LEFT', 0, 0, .3)):
            want, pic = targets(x, y, turn), 'dir_' + name.split()[0]
            say(f'{name}: ' + ', '.join(f'{w.replace("_", " ")} {"forward" if q > 0 else "BACK"}' for w, q in zip(WHEELS, want)))
            answer = 'again'
            while answer == 'again':
                ready('dir_go', move=f'Wheel test: {name}', pic=pic)
                seen = []
                b.drive(x, y, turn, lambda: seen.append(b.wheels()) or False, 3)
                mean = [statistics.mean(q[k] for q in seen[-20:]) for k in range(4)]
                good = all(abs(m - w) < 0.2 * abs(w) for m, w in zip(mean, want))
                say(f'   speed {"good" if good else "WRONG"}: ' + ', '.join(f'{w} {m:.2f}' for w, m in zip(WHEELS, mean)) + f' rad/s, wanted {abs(want[0]):.2f}')
                answer = ask('dir_saw', 'choice', pic=pic)
            if not good:
                wrong.append(f'{name}: speeds more than 20% off')
            if answer == 'n':
                wrong.append(f'{name}: seen differently')
        r.result('FAIL' if wrong else 'PASS', '; '.join(wrong) or 'all four directions right')


def link():
    ros_off()
    with Run('link') as r:
        ready('link_start')
        verdicts, texts, power = [], [], False
        for n, speed in enumerate(('0.1', '0.5', '0.5', '0.5')):
            say(f'\nLink lost at {speed} m/s')
            before = set(glob.glob(f'{r.folder}/*.csv'))
            p = subprocess.Popen([sys.executable, '-u', f'{HERE}/link_lost.py', speed], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, env={**os.environ, 'RESULTS': r.folder})
            words_ = []
            try:
                for l in p.stdout:          # live: "TURN THE SWITCH OFF" must be seen at once
                    if 'Type yes:' in l:    # the ESP32 answers and the wheels stand still
                        if not power:
                            hand_on_switch('air')
                        power = True
                        show('link_watch', n=n + 1)
                        p.stdin.write('yes\n')
                        p.stdin.close()
                        continue
                    say(l.rstrip())
                    words_ += [l.strip()] if l.strip() else []
                p.wait()
            finally:
                end_group(p.pid, 6)         # after Ctrl+C: it brakes softly by itself, then ends
            new = [f for f in set(glob.glob(f'{r.folder}/*.csv')) - before if 'link_lost' in f]
            word, text = judge(new[0]) if new else ('FAIL', 'no measurement: ' + (words_ or ['it said nothing'])[-1])
            verdicts.append(word)
            texts.append(f'{speed} m/s {word} {text}'.strip())
            if word == 'FAIL':
                break
        r.result('FAIL' if 'FAIL' in verdicts else 'LOOK' if 'LOOK' in verdicts else 'PASS', ', '.join(texts))


def kill():
    ros_on('drive')
    try:
        with Run('kill', ros=True, drive=True) as r:
            b = robot()
            hand_on_switch('air')
            show('link_watch', n=1)
            was = []

            def shoot():
                was.append(time.monotonic())
                if time.monotonic() - was[0] < 3:
                    return False
                for pid in running('ros2_control_node'):
                    os.kill(pid, signal.SIGKILL)
                say('\n' + '#' * 30 + '\n####      KILLED NOW      ####\n' + '#' * 30)
                return True
            b.drive(0.5, 0, 0, shoot, 5)
            good = ask('kill_saw', 'yes')
            r.result('PASS' if good else 'FAIL', 'seen by eye, times from the film')
    finally:                            # also after Ctrl+C: without its wheel program this ROS is of no use
        ros_off(False)


def power(where='air'):
    if where == 'floor':
        floor_allowed()
    ros_on('drive')
    with Run('power' if where == 'air' else 'power_floor', ros=True, drive=True) as r:
        b = robot()
        lift_ = Lift() if where == 'air' and lift_ok() else None      # in the air all five motors start together (U16)
        if where == 'air' and not lift_:
            say('No lift ESP32 on USB, or `lift` has not passed: only the four wheels start.')
        hand_on_switch(*(('floor', '2 m', 'dir_forward') if where == 'floor' else ('air',)))
        stop = None
        try:
            for i in range(5):
                say(f'{i + 1} of 5')
                for x, letter in ((0.5, b'f'), (-0.5, b'r')):
                    if lift_:
                        lift_.port.write(letter)
                        stop = threading.Timer(1.2, lift_.port.write, [b's'])      # b.drive() also waits until the wheels stand still, that is too long for the lift
                        stop.start()
                    b.drive(x, 0, 0, lambda: False, 1.5)
                    if lift_:
                        stop.join()
        finally:
            if stop:
                stop.cancel()           # after Ctrl+C it would write into a closed port
                if stop.is_alive():
                    stop.join()
            if lift_:
                lift_.close()
        r.stop_helpers()
        low, high = ask('volts_low', 'number'), ask('volts_high', 'number')
        rows = [float(q['volts_5v']) for q in csv.DictReader(open(f'{r.folder}/pi.csv')) if q['volts_5v']]
        values = rows + [v for v in (low, high) if v is not None]
        ok = volts_ok(values)
        r.result('LOOK' if not values else 'PASS' if ok else 'FAIL', f'10 starts of {"five" if lift_ else "four"} motors, ' + (f'{min(values):.2f} to {max(values):.2f} V ({VOLTS[0]} to {VOLTS[1]} allowed)' if values else 'no voltage measured'))


def distance(b, start):
    p = b.last['odom'].pose.pose.position
    return math.hypot(p.x - start[0], p.y - start[1])


def floor_allowed():
    """Our own safety rule: a robot that does not brake by itself when the Pi dies never touches the floor."""
    missing = [n for n in SAFE if not passed(n)]
    if missing:
        raise SystemExit('Not on the floor yet. Not passed today: ' + ', '.join(missing) + '. First: ~/t air')


def one_metre(name, count):
    floor_allowed()
    ros_on('drive')
    b = robot()
    slow, speed, way = name == 'slow', 0.1 if name == 'slow' else 0.3, 0.3 if name == 'slow' else 1.0
    roll = speed**2 + 0.1 * speed         # so far it still rolls after the stop: v^2 / (2 x 0.5), and a bit. From the second run on: as measured in the run before
    for n in range(count):
        ready('slow_start') if slow else ready('metre_start', side='to the left' if name == 'side' else 'in front')      # before Run: pushing it back must not be recorded
        with Run(name, str(n + 1), ros=True, drive=True) as r:
            b.need('odom', 'wheels')
            hand_on_switch('floor', pic='dir_forward')      # every run: driving with the button pressed stores power, and the robot jumps at the release
            p = b.last['odom'].pose.pose.position
            start, seen = (p.x, p.y), []
            b.drive(*((0, speed, 0) if name == 'side' else (speed, 0, 0)), lambda: seen.append(distance(b, start)) or seen[-1] > way - roll, way / speed + 4)
            time.sleep(1.5)
            if way - roll < seen[-1] and 0 < distance(b, start) - seen[-1] < 0.3:
                roll = distance(b, start) - seen[-1]
            r.stop_helpers()
            far = distance(b, start)        # now: while the questions are open, somebody pushes the robot back
            if slow:
                ok = ask('straight', 'yes')
                r.result('PASS' if ok else 'FAIL', f'{far:.2f} m')
                continue
            tape = ask('metre_far', 'number', pic='side' if name == 'side' else 'front')
            drift = ask('metre_off', 'number', pic='side' if name == 'side' else 'front', way='Forward +, backward -.' if name == 'side' else 'Left +, right -.')
            word, bad = judge(r.csv(), *(['--tape', str(tape)] if tape is not None else []))
            word = 'FAIL' if abs(drift or 0) > 5 else word if tape is not None or word == 'FAIL' else 'LOOK'
            if word == 'PASS' and abs(tape - way) > 0.05:
                word, bad = 'LOOK', 'more than 5 cm from 1.00 m'
            r.result(word, f'wheels {far:.3f} m, tape {tape} m, side {drift} cm' + (f'; {bad}' if bad else ''))


def moves():
    """The first moves on the floor: 30 cm forward, 30 cm to the left, a quarter turn. Finds wheels on the wrong sides: in the air they look right (1 Jan)"""
    floor_allowed()
    ros_on('drive')
    with Run('moves', ros=True, drive=True) as r:
        b, wrong, text = robot(), [], []
        b.need('odom', 'imu', 'ekf', 'wheels')
        for name, x, y, turn, pic in (('forward', 0.1, 0, 0, 'dir_forward'), ('slide', 0, 0.1, 0, 'dir_slide'), ('turn', 0, 0, 0.3, 'dir_turn')):
            hand_on_switch(words.WHERE[name], pic=pic)
            p, way = b.last['odom'].pose.pose.position, follow(b, {})
            start = p.x, p.y
            b.drive(x, y, turn, lambda: abs(follow(b, way)['odom']) > 87 if turn else distance(b, start) > 0.28, 9)
            for _ in range(50):
                follow(b, way)
                time.sleep(0.02)
            if name == 'turn':
                text.append(f'turn: wheels {way["odom"]:.0f}, gyro {way["imu"]:.0f} deg')
                wrong += [] if 0.7 < way['imu'] / (way['odom'] or 1) < 1.3 else ['turn: the gyro does not agree with the wheels']
            else:
                text.append(f'{name} {distance(b, start):.2f} m')
                ok = ask('straight', 'yes') if name == 'forward' else ask('moves_way', 'choice') == 'y'
                wrong += [] if ok else [f'{name}: seen differently']
        if any(q.startswith(('slide', 'turn')) for q in wrong):
            ready('moves_rollers')
        r.result('FAIL' if wrong else 'PASS', ', '.join(text + wrong))


def follow(b, way):
    """adds up the angle of gyro, wheels and EKF, also over more than one turn"""
    now = {n: b.yaw(n) for n in ('imu', 'odom', 'ekf')}
    for n in now:
        way[n] = way.get(n, 0) + math.degrees(math.remainder(now[n] - way.get('last_' + n, now[n]), 2 * math.pi))
        way['last_' + n] = now[n]
    return way


def hand():
    ros_on('drive')
    with Run('hand', ros=True) as r:
        b = robot()
        b.need('ekf', 'imu', 'odom')
        ready('gyro_mark')
        way, done = follow(b, {}), threading.Event()
        t = threading.Thread(target=lambda: [follow(b, way) for _ in iter(lambda: done.wait(0.02), True)], daemon=True)
        t.start()
        ready('gyro_turn')
        done.set()
        t.join()
        ok = 70 < way['imu'] < 110 and 70 < way['ekf'] < 110
        r.result('PASS' if ok else 'FAIL', f'gyro {way["imu"]:+.0f}, EKF {way["ekf"]:+.0f}, wheels {way["odom"]:+.0f} deg (about +90 wanted, carried wheels say 0)')


def turn():
    floor_allowed()
    ros_on('drive')
    ready('turn_start')
    with Run('turn', ros=True, drive=True) as r:
        b = robot()
        b.need('ekf', 'imu', 'odom')
        hand_on_switch('floor', pic='dir_turn')
        way = follow(b, {})
        b.drive(0, 0, 0.5, lambda: follow(b, way)['odom'] > 360 - 7.5, 20)       # 7.5 deg: braking from 0.5 rad/s with 1 rad/s2
        for _ in range(75):
            follow(b, way)
            time.sleep(0.02)
        r.stop_helpers()
        off = ask('turn_off', 'number')
        word, bad = judge(r.csv())
        text = f'wheels {way["odom"]:.0f}, gyro {way["imu"]:.0f}, EKF {way["ekf"]:.0f} deg'
        if off is not None:
            real = 360 + off
            text += f', really {real:.0f}. k would be {K * way["odom"] / real:.4f} instead of {K}'
            word = 'FAIL' if abs(way['ekf'] - real) > 10 else word
        r.result(word, text + (f'; {bad}' if bad else ''))


def square():
    """V2: the 2 m square (UMBmark). Where is it really at the end, and what do the wheels alone and wheels with gyro believe?"""
    floor_allowed()
    ros_on('drive')
    b = robot()
    for n in range(10):
        side = 'RIGHT' if n % 2 else 'LEFT'
        if n and not n % 2 and not ask('square_more', 'yes', n=n // 2):
            break
        with Run('square', f'{n + 1}_{side.lower()}', ros=True, drive=True) as r:
            b.need('odom', 'ekf', 'wheels', 'imu')
            ready('square_start', side=side.lower())
            hand_on_switch('square', f'3 m in front and to the {side.lower()}')
            start = {k: (b.last[k].pose.pose.position.x, b.last[k].pose.pose.position.y, b.yaw(k)) for k in ('odom', 'ekf')}
            way, side_ = follow(b, {}), -1 if n % 2 else 1
            for i in range(4):
                p = b.last['odom'].pose.pose.position
                corner = p.x, p.y
                b.drive(0.3, 0, 0, lambda: follow(b, way) and distance(b, corner) > 2 - 0.12, 12)          # 0.12 m: it still rolls so far, as in one_metre()
                time.sleep(0.7)
                b.drive(0, 0, 0.5 * side_, lambda: side_ * follow(b, way)['odom'] > 90 * (i + 1) - 9, 8)      # the angle from the start, so that small errors do not add up
                time.sleep(0.7)
                follow(b, way)
            r.stop_helpers()
            front = ask('square_front', 'number')
            left = ask('dock_left', 'number')
            if front is None or left is None:
                r.result('LOOK', 'not measured')
                continue
            wrong = {}
            for k, (x, y, a) in start.items():
                dx, dy = b.last[k].pose.pose.position.x - x, b.last[k].pose.pose.position.y - y
                wrong[k] = math.hypot(100 * (math.cos(a) * dx + math.sin(a) * dy) - front, 100 * (math.cos(a) * dy - math.sin(a) * dx) - left)
            r.result('PASS' if wrong['ekf'] <= max(1, wrong['odom'] / 2) else 'LOOK', f'really {front:+.0f} cm in front, {left:+.0f} cm left. Wheels alone are {wrong["odom"]:.0f} cm wrong, with gyro {wrong["ekf"]:.0f} cm (promised: half)')


def estop():
    """U23, driving. As soon as the wheels no longer follow, the program asks for 0: else the ESP32 stores power and the robot jumps at the release."""
    floor_allowed()
    ros_on('drive')
    with Run('estop', ros=True, drive=True) as r:
        b, rolled, tries = robot(), [], 0
        b.need('wheels', 'odom')
        while len(rolled) < 5 and tries < 8:
            x, tries, cut, fast = -0.3 if tries % 2 else 0.3, tries + 1, None, False
            hand_on_switch('square', '2 m in front and behind')
            ready('estop_go', n=len(rolled) + 1, way='backward' if x < 0 else 'forward')
            want, begin = abs(x) / 0.0485, time.monotonic()
            speed = lambda: statistics.mean(map(abs, b.wheels()))
            try:
                while time.monotonic() - begin < 4 and b.fresh('wheels', 'sent'):
                    b.send(x, 0, 0)
                    time.sleep(0.02)
                    if max(map(abs, b.wheels())) > 1.5 * want + 4:
                        raise SystemExit('a wheel races away')
                    fast = fast or speed() > 0.8 * want
                    if fast and speed() < 0.7 * want:
                        p = b.last['odom'].pose.pose.position
                        cut = p.x, p.y
                        break
            finally:
                for _ in range(100):            # 2 s of zeros, then the ESP32 has forgotten its power
                    b.send(0, 0, 0)
                    time.sleep(0.02)
            if not b.fresh('wheels', 'sent'):
                return r.result('FAIL', 'nothing from the wheels or the limiter any more: cable, or ~/t off and again')
            if not fast:
                say('   does not count: the wheels never got fast enough. LED on? Press the button later')
                continue
            if cut is None:
                if ask('estop_missed', 'yes'):
                    return r.result('FAIL', f'stop {len(rolled) + 1}: button pressed, motors stayed on. KCD4 OFF, repair, do not drive')
                continue
            wait(lambda: speed() < 0.1, 5)
            time.sleep(1)
            rolled.append(round(100 * distance(b, cut)))
            if not ask('estop_still', 'yes', cm=rolled[-1]):
                return r.result('FAIL', f'stop {len(rolled)}: LED on or robot not still')
        r.result('PASS' if len(rolled) == 5 else 'FAIL', f'{len(rolled)} of 5 stops at 0.3 m/s, motors off every time. Rolled on {rolled} cm after the wheels had slowed down')


def still():
    ros_on('drive')
    with Run('still', ros=True) as r:
        b = robot()
        b.need('ekf', 'imu')
        ready('still_start')
        first, last, z, x, y = (b.yaw('ekf'), b.yaw('imu')), 0, [], [], []
        seconds = float(os.environ.get('STILL_SECONDS', 120))
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            time.sleep(0.005)
            if b.count['imu'] != last:
                last, m = b.count['imu'], b.last['imu']
                z.append(m.angular_velocity.z), x.append(m.linear_acceleration.x), y.append(m.linear_acceleration.y)
        if not z:
            return r.result('FAIL', 'nothing from the gyro')
        ekf, imu = (math.degrees(math.remainder(b.yaw(n) - f, 2 * math.pi)) for n, f in zip(('ekf', 'imu'), first))
        frozen = len(set(z)) < 3
        rate = f'gyro {statistics.mean(z):+.5f} rad/s, variance: turn {statistics.pvariance(z):.2e}, push x {statistics.pvariance(x):.2e}, y {statistics.pvariance(y):.2e}'
        r.result('LOOK' if frozen else 'PASS' if abs(ekf) < 2 else 'FAIL', f'turned {ekf:+.2f} deg in {seconds:.0f} s (at most 2), gyro alone {imu:+.2f}. {rate}' + ('. The gyro always says the same: is it alive?' if frozen else ''))


def lidar():
    ros_on('full')
    wrong = ['stopped before the end']
    try:
        with Run('lidar', ros=True) as r:
            b = robot()
            b.need('scan', 'wheels', seconds=60)
            for name, goal in (('FRONT', 0), ('LEFT', 90)):
                ready('lidar_box', side={'FRONT': 'in FRONT', 'LEFT': 'to the LEFT'}[name], pic=name.lower())
                time.sleep(0.5)
                far, way = b.nearest() or (math.nan, math.nan)
                ok = abs(math.remainder(way - goal, 360)) < 40 and 0.3 < far < 1.2
                say(f'   nearest thing: {far:.2f} m from the middle of the robot, direction {way:.0f} deg ({goal} wanted): ' + ('right' if ok else 'WRONG'))
                wrong += [] if ok else [f'{name}: {way:.0f} deg at {far:.2f} m']
            show('lidar_wait')
            b.count.clear()
            start = time.monotonic()
            while time.monotonic() - start < 20:
                b.send(0, 0, 0)
                time.sleep(0.05)
            scan, sent = b.count.get('scan', 0) / 20, b.count.get('sent', 0) / 20
            if scan < 6 or sent < 40:
                wrong.append('too slow')
            wrong.pop(0)                # it came to the end
            r.result('FAIL' if wrong else 'PASS', '; '.join(wrong + [f'lidar {scan:.1f} per s (at least 6), commands {sent:.0f} per s (at least 40)']))
    finally:
        if wrong:
            say('ROS stops now, so that a repair counts at the next start.')
            ros_off(False)


def drive_by_hand(speed, name):
    """The page sends the letter of the held button ten times a second. Nothing for 0.4 s (finger off, tab closed, Wi-Fi gone): stop. 'end' = finished."""
    b, way, until, free, rest = robot(), (0, 0, 0), 0, time.monotonic(), time.monotonic()
    b.need('sent', 'wheels', 'imu')
    show(name, 'drive')
    try:
        while True:
            a = typed(0.05)
            while a != 'end' and (more_ := typed(0)) is not None:      # several at once after a bad connection: only the newest counts
                a = more_
            now = time.monotonic()
            if a == 'end':
                return
            if a is not None:
                way, until = (KEYS[a], now + 0.4) if a in KEYS else (way, 0)
            x, y, turn = way if now < until else (0, 0, 0)
            b.send(speed * x, speed * y, 0.3 * turn)
            if not b.fresh('sent', 'wheels', age=2):
                raise SystemExit('Nothing arrives from: wheels')
            q = b.last['sent'].twist            # what is left of it after decide.py and the limiter
            if not (x or y) or math.hypot(q.linear.x, q.linear.y) > 0.03:
                free = now
            elif now - free > 1:
                tell(hint=words.HINTS['back' if x < 0 else 'blocked'])
                free = now
            if max(map(abs, b.wheels())) > 0.1 or abs(b.last['imu'].angular_velocity.z) < 0.3:
                rest = now
            elif now - rest > 0.3:              # it turns, but no wheel does
                tell(hint=words.HINTS['carried'])
                say('LOOK: turned by hand')
                rest = now + 3
    finally:
        for _ in range(10):
            b.send(0, 0, 0)
            time.sleep(0.05)


def keyboard(speed=0.2, name='hand_drive'):
    """Drive by hand until it is finished: with the page, or with the keyboard in this window until Ctrl+C (it reads that as a key and ends)."""
    if SCREEN:
        return drive_by_hand(speed, name)
    ready(name)
    say('KEYS: HOLD i , = forward back, J L = slide, j l = turn, k = STOP. Finished = Ctrl+C')
    from ament_index_python.packages import get_package_prefix
    program = f'{get_package_prefix("teleop_twist_keyboard")}/lib/teleop_twist_keyboard/teleop_twist_keyboard'
    try:
        subprocess.run([program, '--ros-args', '-p', 'stamped:=true', '-p', 'frame_id:=base_footprint', '-p', f'speed:={speed}', '-p', 'turn:=0.3', '-r', 'cmd_vel:=/cmd_vel_keyboard'])
    finally:
        subprocess.run(['stty', 'sane'])


def drive(speed=0.2):
    """Only the keyboard, recorded: for the tests by hand (stopping distance)."""
    floor_allowed()
    ros_on('full' if alive(state().get('group')) and state().get('mode') == 'full' else 'drive')      # a loaded map stays: the robot can be driven back to its start without "Load map"
    with Run('drive', f'{speed}', ros=True, drive=True) as r:
        robot().need('wheels')
        hand_on_switch('floor', '3 m' if speed > 0.2 else '2 m', 'drive')
        keyboard(speed)
        time.sleep(2)
        far, good = ask('stop_far', 'number'), ask('drive_ok', 'yes')
        r.result('PASS' if good else 'LOOK', f'top speed {robot().top:.2f} m/s' + ('' if far is None else f', stopping distance {far} cm by tape'))


KEYS = {'i': (1, 0, 0), ',': (-1, 0, 0), 'J': (0, 1, 0), 'L': (0, -1, 0), 'j': (0, 0, 1), 'l': (0, 0, -1)}


def keys():
    """Wheels and lift with one keyboard. Hold a wheel key, one tap of f or r moves the lift to its end, every other key stops everything."""
    import termios, tty
    missing = [n for n in SAFE if not passed(n)]
    for name in ('teleop_twist_keyboard', 'miniterm'):
        if running(name):
            raise SystemExit(f'{name} still runs in another window. Close it first.')
    ros_on('drive')
    with Run('keys', ros=True, drive=True) as r:
        b, l, old = robot(), None, None
        b.need('wheels')
        try:
            if lift_port():
                l = Lift()                              # stops the lift itself at the first word of ANY switch, also when the two are swapped
            hand_on_switch('air' if missing else 'floor', '2 m', 'drive')
            say('KEYS: HOLD i , = forward back, J L = slide, j l = turn.' + (' TAP f = lift up, r = lift down.' if l else ' No lift.') + ' Every other key = STOP all. Ctrl+C = end')
            if SCREEN:
                tell(card={**card('hand_drive'), 'kind': 'drive', 'lift': bool(l), 'text': 'keys'})
            else:
                old = termios.tcgetattr(sys.stdin)
                tty.setcbreak(sys.stdin)
            way, until, moving, since, tray, heard, bad = (0, 0, 0), 0, '', 0, '?', b'', time.monotonic()
            while True:
                now = time.monotonic()
                key = os.read(0, 64).decode(errors='ignore').strip()[-3:] if select.select([0], [], [], 0.05)[0] else ''
                if key == 'end':
                    break
                key = key[-1:]
                if key and moving and key != moving:    # also a wheel key: first the lift stops
                    l.port.write(b's')
                    say('   lift stopped')
                    moving, until = '', 0
                elif key in KEYS and key:
                    if l and not missing and tray != 'lowered':
                        say('   on the floor it only drives with the tray at the bottom: r first')
                    else:
                        way, until = KEYS[key], now + 0.6       # so long the keyboard waits before it repeats a key
                elif key in ('f', 'r') and key and l and not moving:
                    until = 0
                    if max(map(abs, b.wheels())) > 0.1:
                        say('   the wheels still turn: again when they stand')
                    else:
                        l.port.reset_input_buffer()
                        l.port.write(key.encode())
                        moving, since, heard, tray = key, now, b'', '?'
                elif key and key != moving:
                    until = 0
                if moving:
                    heard += l.port.read(l.port.in_waiting or 1)
                    word = re.search(rb'(raised|lowered|timedout)\r?\n', heard)
                    if word or now - since > 10:
                        l.port.write(b's')
                        tray = word.group(1).decode() if word else 'no switch after 10 s, stopped'
                        say(f'   lift: {tray}')
                        if tray != {'f': 'raised', 'r': 'lowered'}[moving]:
                            raise SystemExit(f'TURN THE SWITCH OFF and look at the lift: {tray}')
                        moving = ''
                x, y, turn = (0.1 * way[0], 0.1 * way[1], 0.3 * way[2]) if now < until else (0, 0, 0)
                b.send(x, y, turn)
                if not b.fresh('wheels', 'sent', age=1):
                    raise SystemExit('TURN THE SWITCH OFF: no wheel speeds any more')
                q, v = b.last['sent'].twist, b.wheels()
                want = targets(q.linear.x, q.linear.y, q.angular.z)
                if all(abs(w) < 1 or m * w > 0.3 * w * w for m, w in zip(v, want)):
                    bad = now
                if now - bad > 0.7 or max(map(abs, v)) > 8:     # a wheel without a sensor gets more and more power
                    raise SystemExit('TURN THE SWITCH OFF. A wheel does not turn, turns the wrong way or races: ' + ', '.join(f'{w} {m:.1f}' for w, m in zip(WHEELS, v)) + f' rad/s, wanted {max(map(abs, want)):.1f}')
        except KeyboardInterrupt:
            pass
        finally:
            if old:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
            for _ in range(10):
                b.send(0, 0, 0)
                time.sleep(0.05)
            if l:
                l.close()
        r.result('PASS', f'by hand, wheels {"in the air" if missing else "on the floor"}, lift {"on" if l else "off"}, top speed {b.top:.2f} m/s')


ROOM = 0.42         # m from the middle of the robot to the nearest thing at its start. Nav2 needs 0.30, and the map is 5 cm coarse. With 0.30 it found no way home (1 Jan)


def map_():
    floor_allowed()
    while True:
        ready('map_dock')
        ros_on('full', fresh=True, tell=False)
        b = robot()
        b.need('scan', 'wheels', 'ekf', seconds=60)
        near = (b.nearest() or (9, 0))[0]
        if near > ROOM or not ask('map_tight', 'yes', cm=f'{100 * near:.0f}'):       # moved: the map must start at the new place, so ROS starts again
            break
    with Run('map', ros=True) as r:
        if not wait(b.place, 60):
            raise SystemExit('no map after 60 s')
        hand_on_switch('map', pic='map')
        with b.watch_map() as jumps:
            while True:
                keyboard(name='map_drive')
                time.sleep(2)
                if not wait(b.place, 10):
                    raise SystemExit('the map does not say any more where the robot is')
                goal = b.place()
                if math.hypot(*goal[:2]) > 1.5 or not ask('goal_near', 'yes', cm=f'{100 * math.hypot(*goal[:2]):.0f}'):
                    break
        before = [max(q) for q in zip((0, 0), *jumps)]         # metres and degrees each for itself: the largest turn can be in another jump
        say(f'   goal: {goal[0]:.2f} {goal[1]:.2f} {goal[2]:.0f}')
        tell(goal=goal)
        if has('button'):
            ready('goal_mark')
        after = (0, 0)
        while True:
            hand_on_switch('home', pic='dock')         # every time: a key with the button pressed stores power
            with b.watch_map() as jumps:
                keyboard(name='map_home')
            time.sleep(2)
            after = [max(q) for q in zip(after, *jumps)]
            if not wait(b.place, 10):
                raise SystemExit('the map does not say any more where the robot is')
            x, y, a = b.place()
            front = ask('dock_front', 'number') or 0
            left = ask('dock_left', 'number') or 0
            off = math.hypot(x - front / 100, y - left / 100)         # what the map says against the tape: parking exactly is not needed
            good = off < 0.10 and abs(a) < 8 and math.hypot(x, y) < 0.35
            if good or not ask('map_again', 'yes', map=f'{100 * x:.0f} cm in front, {100 * y:.0f} cm left, {a:.0f} deg turned', tape=f'{front:.0f} cm in front, {left:.0f} cm left'):
                break
        jumped = after[0] > 0.3 or after[1] > 8       # the goal was saved before the map moved: it is in the wrong place now
        good = good and not jumped
        alone = {n: 100 * math.hypot(b.last[n].pose.pose.position.x - front / 100, b.last[n].pose.pose.position.y - left / 100) for n in ('odom', 'ekf')}
        file = f'{r.folder}/room'
        saved = False
        for _ in range(3):              # it waits only 2 s for a map by itself, too short when the Pi is busy
            p = subprocess.run(['ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', file, '--ros-args', '-p', 'save_map_timeout:=15.0'], capture_output=True, text=True)
            run.log.write(p.stdout + p.stderr)
            saved = os.path.exists(f'{file}.pgm')
            if saved:
                break
        if good and saved:
            save_state(goal=goal, map=keep_map(goal), stop=0)
        r.result('FAIL' if not (good and saved) else 'LOOK' if before[0] > 0.2 or before[1] > 8 else 'PASS', f'back at the dock the map is {100 * off:.0f} cm off the tape (at most 10): map {x:.2f} {y:.2f} {a:.0f} deg, tape {front / 100:.2f} {left / 100:.2f}. Map picture {"saved" if saved else "NOT saved"}. Goal {goal[0]:.2f} {goal[1]:.2f} {goal[2]:.0f}. '
                 f'Without the map: wheels alone {alone["odom"]:.0f} cm off, with gyro {alone["ekf"]:.0f} cm. Largest jump of the map: {100 * before[0]:.0f} cm {before[1]:.0f} deg before the goal, {100 * after[0]:.0f} cm {after[1]:.0f} deg after it'
                 + ('. The map JUMPED after the goal was saved, so the goal is wrong: ~/t map again, slower' if jumped else '. Look at room.pgm: double walls? Then ~/t map again' if before[0] > 0.2 or before[1] > 8 else ''))
        say('ROS stays on: the map lives in it.')


MAPS = f'{RESULTS}/maps'         # one folder for each map: room.posegraph and room.data of slam_toolbox, stops.json


def slam(name, kind, **fields):
    """One of the two services of slam_toolbox. Returns its answer, or None"""
    import slam_toolbox.srv
    srv, b = getattr(slam_toolbox.srv, kind), robot()
    client = b.node.create_client(srv, f'/slam_toolbox/{name}')
    if not client.wait_for_service(10):
        return None
    answer = client.call_async(srv.Request(**fields))
    return answer.result() if wait(answer.done, 40) else None


def keep_map(goal):
    """Saves the map with its first stop, so that it survives a restart. Returns its folder"""
    folder = f'{MAPS}/{time.strftime("%Y-%m-%d_%H%M")}'
    os.makedirs(folder, exist_ok=True)
    a = slam('serialize_map', 'SerializePoseGraph', filename=f'{folder}/room')
    if a is None or a.result != 0 or not os.path.exists(f'{folder}/room.posegraph'):
        say('!! The map is not saved, it is lost when ROS stops.')
        return None
    with open(f'{folder}/stops.json', 'w') as f:
        json.dump([dict(name='Goal', at=[round(q, 2) for q in goal], tag=16)], f)
    return folder


def load():
    """The saved map instead of a new one. slam_toolbox goes on from its first place, so the robot must stand at its start"""
    if not SCREEN:
        raise SystemExit('Only on the page')
    found = sorted(glob.glob(f'{MAPS}/*/room.posegraph'))
    want = state().get('load')
    folder = want if want and f'{want}/room.posegraph' in found else os.path.dirname(found[-1]) if found else None
    if not folder:
        raise SystemExit('No saved map. First: ~/t map')
    ready('load_dock')
    ros_on('full', fresh=True, tell=False)
    b = robot()
    b.need('scan', 'wheels', 'ekf', seconds=60)
    if not wait(b.place, 60):
        raise SystemExit('no map after 60 s')
    with Run('load', ros=True) as r:
        before = b.count.get('map', 0)
        if slam('deserialize_map', 'DeserializePoseGraph', filename=f'{folder}/room', match_type=1) is None:       # 1 = it stands where the map began
            return r.result('FAIL', 'slam_toolbox does not read the map')
        wait(lambda: b.count.get('map', 0) > before + 1, 30)
        time.sleep(3)
        fits = []           # several times: on the Pi the place that belongs to the newest lidar picture comes late, then there is no answer
        good = wait(lambda: fits.append(b.fit()) or (fits[-1] or 0) >= FIT, 15)
        fit = max((q for q in fits if q is not None), default=None)
        if fit is None:
            return r.result('FAIL', 'no place on the map, nothing could be compared')
        if good:
            stops = json.load(open(f'{folder}/stops.json'))
            save_state(map=folder, goal=stops[0]['at'], stop=0)
            tell(goal=stops[0]['at'])
        r.result('PASS' if good else 'FAIL', f'{os.path.basename(folder)}: {100 * fit:.0f} % of the lidar points lie on a wall of the map (at least {100 * FIT:.0f})')


FIT = 0.7           # [NOTE] measured with the pretend robot, see README of day_test. Not yet with the real one


def lift_port():
    """The cable of the second ESP32, or None: then a person moves the tray"""
    name = os.environ.get('LIFT_PORT', '/dev/esp_lift')
    return name if os.path.exists(name) and has('lift') else None


def lift_ok():
    """The same, but only when `lift` has passed today: with a dead switch the motor would push against the end"""
    return lift_port() if passed('lift') else None


class Lift:
    def __init__(self):
        import serial
        if running('panel.py'):
            raise SystemExit('panel.py uses the same cable. Close it first.')
        serial.Serial(lift_port(), 115200).close()      # the first opening after plugging in can give garbage (F59)
        self.port = serial.Serial(lift_port(), 115200, timeout=0.05, write_timeout=1)
        time.sleep(2)                                   # opening can restart the ESP32

    def hear(self, word, seconds):
        """seconds until the ESP32 says it, or None"""
        start, rest = time.monotonic(), b''
        while time.monotonic() - start < seconds:
            rest += self.port.read(64)
            if re.search(rb'(^|\n)' + word.encode() + rb'\r?\n', rest):
                return time.monotonic() - start
        return None

    def go(self, letter, word):
        self.port.reset_input_buffer()
        try:
            self.port.write(letter)
            return self.hear(word, 12)
        finally:
            self.port.write(b's')                       # in every case, also when it has arrived

    def close(self):
        try:
            self.port.write(b's')
        finally:
            self.port.close()


def lift():
    if not lift_port():
        return say('No /dev/esp_lift: left out. Without it the tray moves by hand, a person types u and d.')
    with Run('lift') as r:
        ready('lift_start')
        l = Lift()
        try:
            bad = []
            for where, word in (('TOP', 'raised'), ('BOTTOM', 'lowered')):
                if ask('lift_finger', 'yes', where=where.lower()):
                    l.port.reset_input_buffer()
                    show('lift_press', where=where.lower())
                    if l.hear(word, 20) is None:
                        bad.append(f'{where} switch says nothing')
                    say('   works' if not bad or where not in bad[-1] else '   NOTHING HEARD')
                else:
                    ready('lift_untested', where=where.capitalize())
            if bad:
                return r.result('FAIL', ', '.join(bad) + '. Motor not started')
            times, load = [], ask('lift_load', 'number')
            hand_on_switch('tray')
            if l.go(b'r', 'lowered') is None:
                return r.result('FAIL', 'does not reach the bottom switch in 12 s, motor off')
            for i in range(3):
                for letter, word in ((b'f', 'raised'), (b'r', 'lowered')):
                    time.sleep(1)
                    t = l.go(letter, word)
                    if t is None:
                        return r.result('FAIL', f'no "{word}" after 12 s, motor off. Trips before: {times}')
                    say(f'   {word} after {t:.2f} s')
                    times.append(round(t, 2))
            way = ask('lift_way', 'number')
            r.result('PASS', f'up {times[0::2]} s, down {times[1::2]} s with {load} kg, {way} cm. LIFT_MAX_MS = {math.ceil(max(times) * 12) * 100}')
        finally:
            l.close()


def tray():
    """U23 while lifting, then the tray stays at the top for the tests by hand. After the deliveries: something may break here."""
    if not lift_ok():
        return say('No /dev/esp_lift, or `lift` has not passed: left out. Move the tray to the top by hand for the tests on the sheet.\nSHEET: ' + SHEET['tray'])
    with Run('tray') as r:
        ready('lift_connect')
        l = Lift()
        try:
            hand_on_switch('tray_first')
            if l.go(b'r', 'lowered') is None:
                return r.result('FAIL', 'does not reach the bottom switch in 12 s, motor off')
            done, tries = 0, 0
            while done < 5 and tries < 8:
                letter, word = ((b'f', 'raised'), (b'r', 'lowered'))[tries % 2]
                tries += 1
                ready('tray_go', n=done + 1, way='up' if letter == b'f' else 'down', when='halfway' if letter == b'f' else 'soon after it starts')
                if l.go(letter, word) is not None:
                    if ask('tray_end', 'yes'):
                        return r.result('FAIL', 'button pressed, the lift went on. KCD4 OFF, repair')
                    say('   does not count, once more')
                elif ask('tray_stop', 'yes'):
                    done += 1
                else:
                    return r.result('FAIL', f'stop {done + 1}: the tray did not stop at once')
                hand_on_switch('tray')
            sank = ask('tray_sank', 'number')
            if l.go(b'f', 'raised') is None:
                return r.result('FAIL', 'does not reach the top switch in 12 s, motor off')
            ready('tray_up')
            l.port.write(b'u')
            ready('tray_open')
            l.port.write(b'l')
            hand_on_switch('tray_down')
            down = l.go(b'r', 'lowered')
            r.result('PASS' if down is not None and done == 5 else 'FAIL', f'{done} of 5 stops while lifting, sank {sank} cm' + ('. It did not come down' if down is None else ''))
        finally:
            l.close()


def good_goal(b, goal):
    """Shows the goal on the map. Another place can be tapped. Goes on only when Nav2 finds a way there and a way home"""
    while True:
        tell(goal=goal)
        a = ask('goal', 'text')
        if len(a.split()) == 2:             # tapped: x y. It looks away from the start there, as it arrives
            x, y = map(float, a.split())
            goal = x, y, math.degrees(math.atan2(y, x))
            tell(goal=goal)
        there, home = b.way((0, 0, 0), goal), b.way(goal, (0, 0, 0))
        if there and home:
            save_state(goal=goal)
            say(f'   way to the goal {there:.1f} m, way home {home:.1f} m')
            if a:                       # a new place: show it once more
                continue
            return goal
        if not home and b.way((0, 0, 0), (0.4, 0, 0)) is None:
            raise SystemExit('No way home: the start is too close to something')
        ready('goal_bad')


def delivery(name):
    floor_allowed()
    goal = state().get('goal')
    if not alive(state().get('group')) or state().get('mode') != 'full' or not goal:
        raise SystemExit('No map in this ROS. First: ~/t map')
    if running('teleop_twist_keyboard') or running('panel.py') or running('/deliver.py'):
        raise SystemExit('Close the keyboard, panel.py and deliver.py in the other windows first.')
    from ament_index_python.packages import get_package_prefix
    with Run(name, ros=True, drive=True) as r:
        b = robot()
        b.need('scan', 'wheels', 'ekf', 'sent', seconds=20)
        b.rest('wheels', 'ekf', 'imu', 'odom')
        wait(b.place, 15)
        at = b.place()
        if at is None or math.hypot(at[0], at[1]) > 0.4:
            raise SystemExit(f'The robot is not on its dock, the map says {at}')
        goal = good_goal(b, goal)
        if name == 'blocked':
            ready('blocked_how')
        if name == 'nobadge':
            ready('nobadge_how')
        if name == 'box':
            ready('box_put')
        if name == 'early':
            ready('early_go')
        people = ask('people_many', 'number') if name == 'people' else 0
        port = [lift_ok()] if lift_ok() else []
        if lift_port() and not port:
            say('`lift` has not passed today, so the Pi does not move the tray. A person moves it, then types u or d.')
        say('o = lid open, c = lid closed, b = badge, x = lift stop, r = lift fine again' + ('' if port else ', u / d = tray IS up / down') + '. Each with Enter.\nWHEN IT COMES HOME: nobody within 1 m of the dock, it cannot see behind its mast.\nCtrl+C once = go home, twice = stop.')
        b.steps.clear()
        b.top = b.top_up = 0.0
        if port:
            ready('lift_connect')
        # Both in their own session: Ctrl+C goes to deliver.py only, through us
        out = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, env={**os.environ, 'PYTHONUNBUFFERED': '1', 'RAISE_AT': '1.0' if name == 'early' else '0'})
        panel = None
        script = f'{get_package_prefix("rmitbot_navigation")}/lib/rmitbot_navigation/deliver.py'
        start_robot = lambda: subprocess.Popen([sys.executable, script, *(f'{v:.2f}' for v in goal), '--ros-args', '-r', 'cmd_vel_navigation_unstamped:=/cmd_vel'], stdin=subprocess.DEVNULL, **out)
        def start_panel():
            return subprocess.Popen([sys.executable, f'{HERE}/panel.py', *port], stdin=subprocess.PIPE, **out)
        near, presses, typing, told, heard, readers, robot_ = 9.0, 0, True, False, [], [], None
        step, letters, send_at = None, [], 0
        tag, docked, tag_end, tag_looker = [], [], threading.Event(), None

        def read(p, mark):
            for l in p.stdout:
                heard.append(l)
                say(mark + l.rstrip())

        def reader(*what):
            readers.append(threading.Thread(target=read, args=what, daemon=True))
            readers[-1].start()
        try:
            for _ in range(2):              # a ROS program can hang at its start (F86). Nothing has moved yet, so simply once more
                panel = start_panel()
                reader(panel, '   ')
                if wait(lambda: any('Panel ready' in l for l in heard) or panel.poll() is not None, 15):      # it opens the port of the lift ESP32: before the motors get power
                    break
                say('   panel.py hangs, once more')
                end_group(panel.pid, 2)
                readers[-1].join(2)
                heard.clear()               # its "Panel ready" can still have come at the last moment
            if panel.poll() is not None or not any('Panel ready' in l for l in heard):
                raise SystemExit('panel.py does not start, see above. Nothing moved.')
            hand_on_switch('dock', pic='trip')
            b.gone = 0.0
            start, robot_ = time.monotonic(), start_robot()
            reader(robot_, '   | ')
            while robot_.poll() is None:
                try:
                    if b.steps and b.steps[-1] is not step:
                        step = b.steps[-1]
                        what = dict(next((w for n, w in words.STEPS.items() if re.match(n, step[1])), {'title': step[1], 'do': []}))
                        what['title'] = what['title'].format(what=step[1].split(': ')[-1])
                        if DEMO and step[1] == 'Badge':
                            what.pop('note', None)
                            what['do'] = what['do'][1:]      # nothing is measured in front of an audience
                        if name == 'nobadge' and step[1] == 'Badge':
                            what.update(do=words.CARDS['nobadge_how']['do'], keys=[], note=None)       # nobody takes the item in this test
                        elif has('mast') and what.get('mast'):
                            what['do'] = what['mast'][1 if DEMO else 0:]
                        what['do'] = [q.format(**words.STOP) for q in what['do']]
                        alone = has('mast')     # without the mast there is no tray and no lid: one tap plays all of it
                        keys = [k for k in what.get('keys', []) if not (port and k[0] in 'ud')]
                        tap = what.get('tap') if not alone and not (name == 'nobadge' and step[1] == 'Badge') else None
                        tell(card={**what, 'id': 'step', 'kind': 'step', 'keys': keys if alone else [], 'tap': tap, 'text': step[1]})
                        letters = list(what.get('send', '')) if not alone and not what.get('tap') else []
                        send_at = time.monotonic() + 1.5
                    line = typed(0.1) if typing else time.sleep(0.1)
                    if line in ('pause', 'continue'):
                        b.hold = time.monotonic() if line == 'pause' else None
                        b.pauses += line == 'pause'
                        r.log.write(f'   {line}\n')
                        continue
                    if line in ('go', '') and not has('mast') and step:
                        letters, send_at = list(what.get('send', '')), 0
                    elif line:
                        letters, send_at = [line], 0
                    if letters and time.monotonic() > send_at:
                        line, send_at = letters.pop(0), time.monotonic() + 0.8       # the lid must be seen open before it is closed
                        r.log.write(f'   typed: {line}\n')
                        try:
                            panel.stdin.write(line + '\n')
                            panel.stdin.flush()
                        except OSError:
                            typing = False
                            say('!! panel.py has ended, see above. Ctrl+C = go home')
                    if name == 'demo' and not tag_looker and webcam() and b.steps and b.steps[-1][1] in ('Raise tray', 'Badge'):
                        camera_on(r)
                        b.camera_watch(r.ended, live=SCREEN)
                        tag_looker = threading.Thread(target=follow_tags, args=(r, b, state().get('dock_tag'), tag, docked, tag_end), daemon=True)
                        tag_looker.start()
                    if not told and b.steps and b.steps[-1][1] == 'Badge':
                        told = True
                        say('>> Measure NOW with the tape: how far is the robot from its mark at the goal? It is asked at the end.'
                            + ('' if name == 'nobadge' else '\n>> Then show the card. The screen does not go on to "Pick up", also when the lock opened? b and Enter, before o and c. Never show the card twice: that locks it again'))
                    if b.last['sent'].twist.linear.x**2 + b.last['sent'].twist.linear.y**2 > 0.0004:
                        near = min(near, (b.nearest() or [9])[0])
                except EOFError:                # the keyboard is gone
                    typing = False
                except KeyboardInterrupt:
                    presses += 1
                    say('Ctrl+C: ' + ('going home' if presses == 1 else 'stop'))
                    if b.hold and presses == 1:         # released for the way home, but not when this is the first half of a STOP
                        threading.Timer(1.0, lambda: setattr(b, 'hold', b.hold if presses > 1 else None)).start()
                    if robot_.poll() is None:
                        os.killpg(robot_.pid, signal.SIGINT)
                    if presses > 2:
                        raise
        finally:
            hands = signal.signal(signal.SIGINT, signal.SIG_IGN)      # one more Ctrl+C must not interrupt this: panel.py or a goal would stay
            try:
                for p in filter(None, (robot_, panel)):
                    end_group(p.pid, 5)
                b.cancel()
                b.hear()
                b.hold = None
                tag_end.set()
                if tag_looker:
                    tag_looker.join(5)
                for t in readers:
                    t.join(2)           # else they still write while the log is closed
            finally:
                signal.signal(signal.SIGINT, hands)
        if presses > 1:
            raise KeyboardInterrupt         # stopped, no questions now
        took = time.monotonic() - start
        r.stop_helpers()
        steps = {}
        for t, text, where in b.steps:
            steps.setdefault(text, (t, where))
        last = b.steps[-1][1] if b.steps else 'no step at all'
        numbers = [f'{last}, {took:.0f} s in all'] + ([f'{b.gone:.1f} m driven'] if SCREEN else [])
        wanted = 'Not delivered' if name in ('blocked', 'nobadge') else 'Delivered'
        verdict = 'PASS' if last == wanted and not presses and {'blocked': 'Try again', 'nobadge': 'Badge'}.get(name, last) in steps else 'FAIL'     # the right end for the right reason
        if 'Raise tray' in steps and 'Drive to ward' in steps:
            t, where = steps['Raise tray']
            drive = t - steps['Drive to ward'][0]
            numbers.append(f'way to the ward {drive:.0f} s (at most 180)')
            verdict = verdict if drive <= 180 or wanted != 'Delivered' else 'FAIL'
            if where:
                numbers.append(f'at the goal {100 * math.dist(where[:2], goal[:2]):.0f} cm and {abs(math.remainder(where[2] - goal[2], 360)):.0f} deg off on the map')
        if port:
            slow = [t for t, text, _ in b.steps if text == 'Approach, 0.2 m/s' and 'Badge' in steps and t < steps['Badge'][0]]
            if slow:                            # to compare `early` with the others
                numbers.append(f'from Approach to Badge {steps["Badge"][0] - slow[-1]:.1f} s')
            numbers.append(f'fastest while the tray was not down {b.top_up:.2f} m/s')
            verdict = 'FAIL' if b.top_up > (0.25 if name == 'early' else 0.05) else verdict
        if name == 'demo':
            numbers.append(f'AprilTag {state().get("tag") or 16} at the goal: {f"seen, {tag[0]:.2f} m from the camera" if tag else "NOT seen"}')
            numbers.append('AprilTag 0 at the dock: ' + (f'used, at the end the tag says {100 * docked[0][0]:.0f} {100 * docked[0][1]:.0f} cm, the map {100 * docked[0][2]:.0f} {100 * docked[0][3]:.0f} cm' if docked else 'NOT used, the map alone'))
            verdict = 'LOOK' if verdict == 'PASS' and not (tag and docked) else verdict
        numbers.append(f'top speed {b.top:.2f} m/s, nearest thing while driving {near:.2f} m from its middle')
        verdict = verdict if b.top <= 0.505 else 'FAIL'
        tape = ask('goal_off', 'number')
        home = ask('home_off', 'number')
        touched, helped = ask('touched', 'yes'), ask('helped', 'yes')
        said = {True: 'YES', False: 'no', None: 'not asked'}
        if touched or helped or (tape or 0) > 30:
            verdict = 'FAIL'
        elif verdict == 'PASS' and wanted == 'Delivered' and ((tape or 0) > 10 or took > 180):
            verdict = 'LOOK'                    # promised: 10 cm at the door, and 10 deliveries in 30 minutes
            numbers.append('promised: at most 10 cm, and 180 s with loading')
        stats(r, name, b, steps, last == wanted, took, goal, near, tag, docked)
        cm = lambda q: 'not measured' if q is None else f'{q} cm'
        r.result(verdict, ', '.join(numbers) + (', distances by tape: not asked, ' if DEMO else f', at the goal {cm(tape)} by tape, back at the dock {cm(home)}, {people} people, ') + f'touched: {said[touched]}, helped: {said[helped]}')


def stats(r, name, b, steps, done, took, goal, near, tag, docked):
    """The drop-down at the end of the demo page: [words.STATS, value, limit, kept or not]. A limit only where one was agreed, else None"""
    took = b.steps[-1][0] - b.steps[0][0] if b.steps else took        # from "Load" to the last step, as the clock on the page
    row, off = [], lambda where, at: f'{100 * math.dist(where[:2], at[:2]):.0f} cm, {abs(math.remainder(where[2] - at[2], 360)):.0f}\N{DEGREE SIGN}'
    row.append(['done', 'yes' if done else 'no', 'yes', done])
    row.append(['total', f'{took:.0f} s', '180 s', took <= 180])
    t, where = steps.get('Raise tray', (None, None))
    if where and 'Drive to ward' in steps:
        row.append(['way', f'{t - steps["Drive to ward"][0]:.0f} s', '180 s', t - steps['Drive to ward'][0] <= 180])
    row.append(['speed', f'{b.top:.2f} m/s', '0.50 m/s', b.top <= 0.505])
    row.append(['near', f'{near:.2f} m', None, None])
    if where:                                   # no tick: its own map cannot prove this, only the tape can
        row.append(['goal', off(where, goal), None, None])
    if b.steps and b.steps[-1][2]:
        row.append(['home', off(b.steps[-1][2], (0, 0, 0)), None, None])
    if name == 'demo':
        row += [['tag', 'yes' if tag else 'no', None, None], ['tag0', 'yes' if docked else 'no', None, None]]
    row.append(['pauses', str(b.pauses), None, None])
    row.append(['load', (pi_summary(f'{r.folder}/pi.csv')[2] or '').split(',')[0] or 'not measured', None, None])
    tell(stats=[[words.STATS[q[0]], *q[1:]] for q in row])


def early():
    """Optional, the very last: does it save time when the tray rises on the last metre? The other deliveries are the comparison"""
    if not lift_ok() or not passed('tray'):
        return say('`early` left out: it needs the lift ESP32 on USB, and `lift` and `tray` passed today.')
    for i in range(3):
        if not ask('early_more', 'yes', n=i + 1):
            return
        ready('early_start')
        delivery('early')
        if not passed('early'):
            return say('`early` did not pass: no more of these today.')


def more():
    """V3: ten deliveries in one day"""
    while True:
        mine = [q['verdict'] for q in results() if q['test'] in ('box', 'people') and q['time'] > today() and q['verdict'] != 'STOPPED']
        say(f'{len(mine)} deliveries with a box or people today: {mine.count("PASS")} PASS, {mine.count("LOOK")} LOOK (arrived, but more than 10 cm off or later than 3 min), {mine.count("FAIL")} FAIL. Promised: 9 of 10 PASS')
        if len(mine) >= 10 or not ask('people_more', 'yes', n=len(mine)):
            return
        delivery('people')


def webcam():
    """Its /dev/videoN, or None. The Pi has more video devices, and the number of the webcam can change"""
    if os.environ.get('CAMERA_LAUNCH') == '':       # only the test without the robot: the pretend robot makes the pictures
        return 'pretend'
    return next((os.path.realpath(p) for p in sorted(glob.glob('/dev/v4l/by-id/*-video-index0'))), None)


def camera_on(r):
    """The same two programs and settings as vision.launch.py and apriltag.launch.py, but with the webcam that is there, and with two tags"""
    device = webcam()
    if device in (None, 'pretend'):
        return
    from ament_index_python.packages import get_package_share_directory
    config = get_package_share_directory('rmitbot_vision') + '/config'
    r.helper(['ros2', 'run', 'usb_cam', 'usb_cam_node_exe', '--ros-args', '--params-file', f'{config}/camera_param.yaml', '-p', f'video_device:={device}', '-p', f'camera_info_url:=file://{config}/ostwebcam.yaml'], 'camera_0.txt')
    r.helper(['ros2', 'run', 'apriltag_ros', 'apriltag_node', '--ros-args', '--params-file', f'{config}/apriltag_params.yaml', '-p', 'detector.threads:=1', '-p', f'tag.ids:=[0, {state().get("tag") or 16}]', '-p', f'tag.frames:=["{DOCK_TAG}", "{WARD_TAG}"]',
              '-r', 'image_rect:=/image_raw', '-r', 'camera_info:=/camera_info'], 'camera_1.txt')


def learn_dock_tag():
    """The robot stands exactly in its dock: where does the camera see tag 0? Measured, so the tag may hang a little to the side. Returns (m ahead of the lens, m left of it) or None"""
    with Run('dock_tag') as r:
        b, seen = robot(), []
        camera_on(r)
        b.camera_watch(r.ended)
        def look():
            q = b.look(CAMERA_FRAME, DOCK_TAG, 0.3)
            if q:
                seen.append((q[2], -q[0]))      # a camera counts z ahead and x to the right
            return len(seen) >= 40
        wait(look, 30)
        if len(seen) < 40:
            path = b.photo(r.folder, 'dock_tag_not_seen')
            wait(lambda: b.photos[path], 2)
            r.result('LOOK', f'AprilTag 0 not seen well from the dock: it will drive into the dock by the map alone. Why: camera_0.txt (webcam) and camera_1.txt (tags) in {r.folder}')
            return None
        spot = [statistics.median(v) for v in zip(*seen)]
        r.result('PASS', f'AprilTag 0 is {spot[0]:.2f} m ahead of the camera and {100 * spot[1]:.0f} cm to the left')
        return spot


def follow_tags(r, b, spot, found, docked, end):
    """From the goal on. Tag 16: is this the right door? It only tells. Tag 0: hands deliver.py the place of the dock, but only when the map agrees within 20 cm (F99)"""
    from geometry_msgs.msg import TransformStamped
    from ament_index_python.packages import get_package_prefix
    text = open(f'{get_package_prefix("rmitbot_navigation")}/lib/rmitbot_navigation/deliver.py', encoding='utf8').read()
    name, away = re.search(r"^DOCK_TAG, TAG_AWAY = '(.+?)', ([\d.]+)", text, re.M).groups()       # what deliver.py looks for: a tag so far straight ahead of the docked robot
    told, old, wrong = False, None, 0
    while not end.wait(0.05):
        at_ward = b.steps[-1][1] in ('Raise tray', 'Badge', 'Pick up')
        q = b.look(CAMERA_FRAME, WARD_TAG, 1.0) if at_ward and not found else None
        if q:
            found.append(math.hypot(*q[:3]))
            b.photo(r.folder, 'goal_tag_seen')
            say(f'>> AprilTag {state().get("tag") or 16} seen, {found[0]:.2f} m from the camera: the right door')
        if not at_ward and not found and not told:
            told = True
            say('!! AprilTag 16 was NOT seen')
            b.photo(r.folder, 'goal_tag_not_seen')
        q, m = b.look(CAMERA_FRAME, DOCK_TAG, 0.3), b.look('map', 'base_footprint', 2)
        if at_ward or not spot or not q or not m or math.hypot(m[0], m[1]) > 1.5 or abs(math.remainder(m[3], 2 * math.pi)) > 0.35 or wrong >= 5:      # turned by more than 20 deg: the camera is not in the middle of the robot, that counts then
            continue
        stamp = b.tf.lookup_transform(CAMERA_FRAME, DOCK_TAG, b.rclpy.time.Time()).header.stamp
        if stamp == old:                # no new picture
            continue
        old = stamp
        c, n = math.cos(m[3]), math.sin(m[3])
        x, y = spot[0] - (c * q[2] + n * q[0]), spot[1] - (n * q[2] - c * q[0])      # the place of the robot, seen from the dock
        if math.hypot(x - m[0], y - m[1]) > 0.2:        # not more: 5 deg of error in the heading of the map are 17 cm at 2 m, and the tag would pull the robot that far to the side
            wrong += 1
            if wrong == 5:              # five pictures: from now on without the tag, else it jumps between two places
                b.photo(r.folder, 'dock_tag_ignored')
                say(f'!! AprilTag 0 says {x:.2f} {y:.2f}, the map says {m[0]:.2f} {m[1]:.2f}: has somebody moved the tag? Ignored, the map counts')
            continue
        wrong = 0
        docked[:] = [(x, y, m[0], m[1])]
        b.photo(r.folder, 'dock_tag_used')
        dx, dy = float(away) - x, -y
        t = TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = stamp, 'base_footprint', name      # the time of the picture: deliver.py ignores an old one
        t.transform.translation.x, t.transform.translation.y, t.transform.rotation.w = c * dx + n * dy, c * dy - n * dx, 1.0
        b.tag_out.sendTransform(t)
    if spot and not docked and wrong < 5 and b.steps[-1][1] in ('Delivered', 'Not delivered'):        # back in the dock, and the tag did not help: why?
        path = b.photo(r.folder, 'dock_tag_not_seen')
        wait(lambda: b.photos[path], 2)


def demo():
    """A to Z with one command. The map and the place of the dock tag are kept for the next one"""
    floor_allowed()
    found = 'No webcam found'
    while not webcam() and not DEMO and ask('no_webcam', 'yes', found=found):     # yes = look again, no = go on without it. To give up: "Menu", STOP or Ctrl+C
        found = 'Still no webcam found'
    if not alive(state().get('group')) or state().get('mode') != 'full' or not state().get('goal'):
        if DEMO:
            raise SystemExit('No map in this ROS. First: ~/t map')
        spot = None
        if webcam():
            ready('tag_dock')
            spot = learn_dock_tag()
            ready('tag_goal')
        map_()
        if not passed('map'):
            raise SystemExit('The map did not pass. ~/t demo once more')
        save_state(dock_tag=spot)
    elif webcam() and not DEMO and not state().get('dock_tag') and ask('tag_unknown', 'yes'):
        ready('tag_dock')
        save_state(dock_tag=learn_dock_tag())
    delivery('demo')


def camera():
    if not webcam():
        raise SystemExit('No webcam on the Pi. Plug it in, then: ~/t camera')
    with Run('camera') as r:
        b = robot()
        b.watch_pictures()
        camera_on(r)
        b.camera_watch(r.ended)
        if not wait(lambda: b.fresh('image', age=2), 30):
            return r.result('FAIL', 'no picture in 30 s, see camera_0.txt')
        b.count['image'] = 0
        time.sleep(10)
        rate = b.count['image'] / 10
        say(f'   {rate:.1f} pictures per second')
        tape = ask('tag_far', 'number')
        ready('tag_still')
        b.photo(r.folder, 'tag_distance')
        seen, end = [], time.monotonic() + 5
        frame = b.last['image'].header.frame_id
        while time.monotonic() < end:
            q = b.look(frame, WARD_TAG, 0.5)
            seen += [math.hypot(*q[:3])] if q else []
            time.sleep(0.05)
        if not seen:
            return r.result('FAIL', f'{rate:.1f} pictures per s, but the tag is not seen from {frame}')
        d = statistics.median(seen)
        ok = tape and abs(d - tape) <= 0.05 * tape
        r.result('PASS' if ok else 'FAIL' if tape else 'LOOK', f'{rate:.1f} pictures per s, camera says {d:.3f} m, tape {tape} m (5% allowed)')


TESTS = {'start': start, 'order': order, 'directions': directions, 'power': power, 'link': link, 'kill': kill,
         'moves': moves, 'slow': lambda: one_metre('slow', 1), 'forward': lambda: one_metre('forward', 3), 'side': lambda: one_metre('side', 3), 'hand': hand, 'turn': turn, 'still': still, 'drive': drive, 'power_floor': lambda: power('floor'),
         'lidar': lidar, 'map': map_, 'load': load, 'lift': lift, 'empty': lambda: delivery('empty'), 'box': lambda: delivery('box'), 'people': lambda: delivery('people'), 'camera': camera,
         'blocked': lambda: delivery('blocked'), 'nobadge': lambda: delivery('nobadge'), 'square': square, 'estop': estop, 'tray': tray, 'more': more, 'early': early, 'demo': demo}
GROUPS = {'air': ['start', 'order', 'directions', 'link', 'kill', 'lift', 'power'], 'floor': ['hand', 'moves', 'forward', 'side', 'turn', 'power_floor', 'still', 'square'],
          'room': ['lidar', 'map', 'empty', 'people', 'box', 'nobadge', 'blocked', 'more', 'tray', 'camera', 'early']}      # what matters most first. tray after the deliveries: the robot is moved by hand there
GO_ON = ('power', 'forward', 'side', 'still', 'square', 'power_floor', 'lift', 'nobadge', 'blocked', 'camera')       # a FAIL here is no danger for the next test


def group(names):
    for name in names:
        if passed(name) and name != 'early' and not (name == 'map' and not (alive(state().get('group')) and state().get('goal'))):      # the map is gone when ROS was stopped
            print(f'{name}: passed today, left out. Again: ~/t {name}')
            continue
        TESTS[name]()
        if passed(name) or name in ('more', 'early') or name == 'lift' and not lift_port() or name == 'tray' and not lift_ok():
            continue
        if name not in GO_ON or not ask('next_anyway', 'yes', test=name):
            raise SystemExit(f'Stopped at {name}. Repair, then the same command again: it goes on here.')
    print('\nThis part is done.')
    overview()
    if names is GROUPS['floor']:        # last, else it is off the screen
        print('SHEET: ' + SHEET_AFTER['floor'])


def overview():
    rows = results()
    print(__doc__ + '\n')
    for part, names in GROUPS.items():
        for t in names:
            mine = [q for q in rows if q['test'] == t]
            print(f'{part:6s}{t:12s}' + ('-' if not mine else f'{sum(q["verdict"] == "PASS" for q in mine)} PASS of {len(mine)}, last {mine[-1]["verdict"]} {mine[-1]["time"][11:16]}  {mine[-1]["numbers"][:90]}'))


_robot = None


def forget_robot():
    global _robot
    if _robot:
        _robot.rclpy.shutdown()
        _robot.thread.join(5)
        _robot.node.destroy_node()
        _robot = None


def robot():
    global _robot
    _robot = _robot or Robot()
    return _robot


def main():
    if sys.argv[1:2] == ['face']:
        os.execv(sys.executable, [sys.executable, f'{HERE}/face.py', *sys.argv[2:]])
    word = sys.argv[1] if len(sys.argv) == 2 else '' if len(sys.argv) == 1 else '?'
    if sys.argv[1:] in (['drive', '0.3'], ['drive', '0.4'], ['drive', '0.5']):
        word = 'fast'
    todo = {**TESTS, 'fast': lambda: drive(float(sys.argv[2])), 'keys': keys, '': overview, 'check': check, 'off': off, **{g: lambda g=g: group(GROUPS[g]) for g in GROUPS}}
    if word == 'list':
        word = ''
    elif word == '':
        os.execv(sys.executable, [sys.executable, f'{HERE}/screen.py'])
    if word not in todo:
        sys.exit(__doc__)
    try:
        if word == 'air':
            check()
        todo[word]()
        if word == 'off':
            print('SHEET: ' + SHEET_AFTER['off'])
        code = 0
    except KeyboardInterrupt:
        print('\nStopped.')
        code = 1
    except SystemExit as e:
        print(e.code or '')
        code = 1
    sys.stdout.flush()
    os._exit(code)                      # rclpy's thread would hold the program


if __name__ == '__main__':
    main()
