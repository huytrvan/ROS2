#!/usr/bin/env python3
"""Remove commented-out code from the lesson workspaces (22 Dec 2026, Huy: "clean up all commented code").

Rule: a comment that is code (an old value, a disabled node, a debug print, a whole old block) is deleted; git keeps
the old version. A comment that is prose stays. A commented line that is a *switch* someone is meant to flip (Xbox
instead of keyboard, nodes that run on the Pi, the serial port before the udev rule) becomes one [NOTE] line that
says what to change, so the information is kept without commented code.

  python3 clean_commented_code.py            dry run: prints the diff
  python3 clean_commented_code.py --write    writes the files
Scope: lesson1_ws .. lesson10_ws and rmit_ros2_ws, files tracked by git under src/. Not ed3_lab_ws (Duy's).
"""
import re, sys, subprocess, difflib, os

WRITE = '--write' in sys.argv
ROOT = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
os.chdir(ROOT)
FILES = [f for f in subprocess.run(['git', 'ls-files'], capture_output=True, text=True).stdout.split('\n')
         if re.match(r'(lesson\d+_ws|rmit_ros2_ws)/src/', f)]

# ---------------------------------------------------------------- switches -> [NOTE] (exact stripped comment line)
# key: (file name, stripped line) -> replacement comment text (without the '# '); None = delete the line
NOTES = {
    ('rmitbot.launch.py', '# teleopjoy,'): '[NOTE] Xbox pad instead of the keyboard: put teleopjoy in this list in place of teleopkeyboard.',
    ('rmitbot.launch.py', '# controller,'): '[NOTE] controller and localization run on the Pi; to run everything on the PC, add them to this list (checklist L8-3 / L9-2).',
    ('rmitbot.launch.py', '# localization,'): None,
    ('rmitbot.launch.py', '# rplidar,'): '[NOTE] rplidar and slamtoolbox run on the Pi too; for the all-on-the-PC test add them to this list (checklist L9-2).',
    ('rmitbot.launch.py', '# slamtoolbox,'): None,
    ('rmitbot.launch.py', '# mapping,'): None,
    ('rpi.launch.py', '# rplidar,'): '[NOTE] Not started yet: add rplidar and slamtoolbox to this list once the lidar is on the robot (pc.launch.py expects SLAM on the Pi).',
    ('rpi.launch.py', '# slamtoolbox,'): None,
    ('rmitbot_ros2_control.xacro', '<!-- <param name="port">/dev/ttyUSB0</param> -->'):
        '<!-- [NOTE] /dev/esp32 is the udev alias (checklist L9-1). Until that rule exists, use /dev/ttyUSB0 here. -->',
    ('rmitbot_ros2_control.xacro', '<!-- <param name="port">/dev/esp32</param> -->'):
        '<!-- [NOTE] /dev/ttyUSB0 until the udev rule (checklist L9-1) gives the ESP32 the fixed name /dev/esp32. -->',
    ('gazebo.launch.py', "# world_path = os.path.join(pkg_path_description, 'world', 'room_8x8.world')   # lab world, use it to compare with the course answers"):
        "[NOTE] To compare with the course answers, use the lab world: 'room_8x8.world' in place of 'ed3_room.sdf'.",
    ('gazebo.launch.py', "# world_path = os.path.join(pkg_path, 'world', 'room_8x8.world')   # lab world, use it to compare with the course answers"):
        "[NOTE] To compare with the course answers, use the lab world: 'room_8x8.world' in place of 'ed3_room.sdf'.",
    ('ekf.yaml', '# imu0_config: [x, y, z,'): '[NOTE] The 15 values of imu0_config / odom0_config, in order: x, y, z, roll, pitch, yaw, vx, vy, vz, vroll, vpitch, vyaw, ax, ay, az (true = use it).',
    ('ekf.yaml', '#               roll, pitch, yaw,'): None,
    ('ekf.yaml', '#               vx, vy, vz,'): None,
    ('ekf.yaml', '#               vroll, vpitch, vyaw,'): None,
    ('ekf.yaml', '#               ax, ay, az] set true to use the value. Set false to ignore the value.'): None,
    # lesson 7 firmware: the IMU is switched on in lesson 8 (keep the hint, not the commented calls)
    ('main.cpp', '// IMUBegin();          // Initialize the IMU'): '[NOTE] No IMU in lesson 7. Lesson 8 calls IMUBegin() here and IMUGetData() in loop().',
    ('main.cpp', '// IMUGetData();                // Get the data from the IMU'): None,
}
# rplidar_ros is a real dependency where the real lidar is driven (rplidar.launch.py): enable it there, delete elsewhere
REAL_LIDAR_WS = ('lesson9_ws', 'lesson10_ws', 'rmit_ros2_ws')
# Prose that only introduced a deleted code block (would be left orphaned)
ORPHANS = {
    ('slam.yaml', "# if you'd like to immediately start continuing a map at a given pose"),
    ('slam.yaml', '# or at the dock, but they are mutually exclusive, if pose is given'),
    ('slam.yaml', '# will use pose'),
}

# ---------------------------------------------------------------- classifiers: is this comment text code?
PY = re.compile(r"""^(
    [A-Za-z_][\w.]*\s*=(?!=)\s*\S |            # x = y
    [A-Za-z_][\w.]*\s*\(.*[),(]\s*$ |         # call(...)  (prose like "f() returns a string" ends in a word)
    [A-Za-z_][\w]*\s*,\s*$ |                   # name,
    ['"][^'"]*['"]\s*[,:\])] |                 # 'str',  'key': ...
    \(['"].*['"]\s*,.*\)\s*,?\s*\]?\s*,?$ |    # ('/a', '/b'),
    [\])}]+\s*,?\s*[\])}]*\s*,?\s*$ |          # ) ], ),
    from\s+[\w.]+\s+import\s+\w | import\s+[\w.]+(\s+as\s+\w+)?\s*$ |   # not licence text "from this software" 
    (def|return)\s+\w.*[:)\]]\s*$ |
    \#
)""", re.X)
YAML_KEY = re.compile(r"^([a-z_][a-z0-9_./]*)\s*:\s*(.*?)\s*(#.*)?$")
# A value that looks like YAML data, not prose: empty (a block starts), number, bool, quoted, [list], {map}, /topic, one token
YAML_VAL = re.compile(r"""^(|-?[\d.]+(e-?\d+)?|true|false|True|False|null|\[.*\]|\{.*\}|'.*'|".*"|/[\w/.-]*|[\w.:/-]+)$""")
CMAKE = re.compile(r"^([a-z_]+\s*\(|\)\s*$|[A-Z_]+\s+\S|\$\{|[\w./${}-]+\s*$)")
CPP = re.compile(r"(;\s*(//.*)?$|^\s*[{}]\s*$|^\s*(while|if|for)\s*\(|RCLCPP_|^\s*[\w:<>]+\s+[\w_]+\s*=)")

def lang(f):
    if f.endswith('.py'): return 'py'
    if f.endswith(('.yaml', '.yml')): return 'yaml'
    if f.endswith('CMakeLists.txt'): return 'cmake'
    if f.endswith(('.xacro', '.urdf', '.sdf', '.world', '.xml')): return 'xml'
    if f.endswith(('.cpp', '.h', '.hpp', '.ino', '.c')): return 'cpp'
    if f.endswith('.ini'): return 'yaml'
    return None

def hash_is_code(text, L):
    t = text.strip()
    if not t or t.startswith(('[NOTE]', '[BUG]', '[Note]', 'ED3', 'PC:', 'RPI:', 'Pi:')): return False
    if L == 'py': return bool(PY.match(t))
    if L == 'yaml':
        if ' // ' in t: return True                   # old "value // from chatgtp" lines (G5)
        m = YAML_KEY.match(t)
        return bool(m) and bool(YAML_VAL.match(m.group(2)))   # "- bullet" prose and "key: some words" stay
    if L == 'cmake': return bool(CMAKE.match(t))
    return False

def clean(f, s):
    L = lang(f); name = os.path.basename(f)
    if L is None: return s
    if L == 'xml':
        def rep(m):
            inner = m.group(1).strip()
            key = (name, m.group(0).strip())
            if inner == '<exec_depend>rplidar_ros</exec_depend>' and f.startswith(REAL_LIDAR_WS):
                return '<exec_depend>rplidar_ros</exec_depend>'
            if key in NOTES: return NOTES[key] if NOTES[key] else ''
            # a comment whose content is markup (a disabled tag or block) is code
            if inner.startswith('<') and not inner.startswith('<!'): return '\x00DEL\x00'
            return m.group(0)
        s = re.sub(r'<!--(.*?)-->', rep, s, flags=re.S)
        out = []
        for line in s.split('\n'):
            if '\x00DEL\x00' in line:
                rest = line.replace('\x00DEL\x00', '').strip()
                if rest: out.append(line.replace('\x00DEL\x00', '').rstrip())
                continue
            out.append(line)
        return '\n'.join(out)
    lines = s.split('\n'); out = []
    cm = '//' if L == 'cpp' else '#'
    i = 0
    while i < len(lines):
        line = lines[i]; st = line.strip()
        m = re.match(r'^(\s*)' + re.escape(cm) + r'(.*)$', line)
        if m and (L != 'cpp' or not st.startswith('///')):
            key = (name, st)
            if key in NOTES:
                if NOTES[key]: out.append(m.group(1) + cm + ' ' + NOTES[key])
                i += 1; continue
            if key in ORPHANS: i += 1; continue
            text = m.group(2)
            if L == 'cpp':
                if CPP.search(text) and not re.match(r'^\s*=+\s*$', text): i += 1; continue
            elif hash_is_code(text, L):
                i += 1; continue
        out.append(line); i += 1
    return '\n'.join(out)

changed = 0
for f in FILES:
    if lang(f) is None or not os.path.isfile(f): continue
    s = open(f, encoding='utf-8', errors='surrogateescape').read()
    n = clean(f, s)
    n = re.sub(r'\n{3,}(\s*\))', r'\n\n\1', n)   # no blank-line pile-ups where a block went
    if n != s:
        changed += 1
        if WRITE: open(f, 'w', encoding='utf-8', errors='surrogateescape').write(n)
        else: sys.stdout.writelines(difflib.unified_diff(s.splitlines(True), n.splitlines(True), f, f, n=1))
print('\n%d files %s' % (changed, 'written' if WRITE else 'would change'), file=sys.stderr)
