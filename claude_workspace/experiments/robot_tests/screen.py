#!/usr/bin/env python3
"""The tests as a web page, for a phone or a laptop. ~/t starts it and prints the address.

    words.py      every sentence      <- change words here
    menu.html     the first page: one line for each job
    screen.html   the page of the tests, pictures, at /robot      <- change the look here
    demo.html     the page for the demo, at /demo. /demo?stops = name the stops, /demo?sign = a phone on the robot
    day.py        the tests           <- change a test here
    screen.py     this file: runs `day.py NAME`, shows its cards on the page, hands the answers back

day.py prints a line that starts with @ for everything the page must show. An answer is one line to its keyboard.
STOP on the page is Ctrl+C. That also works when a test hangs, because every test is its own program."""
import base64, json, math, os, re, signal, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import day, words

PORT = int(os.environ.get('SCREEN_PORT', 8080))
BOOT = open('/proc/sys/kernel/random/boot_id').read().strip()
now = dict(test=None, begun=False, leaving=False, card=None, live=None, live_at=0, since=0, began=None, phase=None, stopping=False, map_n=0, goal=None, hint=None, alarm=None, problem=None, last='', camera_n=0, camera_at=0, camera_tags=[])     # what the page shows now
shot = {}                           # the last picture of the webcam
log, room, child = [], {}, None
trip = dict(way=[], time=[])        # a delivery: [x, y, stage] every 5 cm, and [seconds, metres, stage, gives way] every half second
lock = threading.Lock()


def start(name, demo=False):
    """Runs one test. Only one at a time. demo: for the page /demo, without questions about the result"""
    global child
    with lock:
        if child and child.poll() is None or name not in (*words.TESTS, 'off'):
            return
        now.update(test=name, begun=False, leaving=False, since=time.time(), began=None, phase=None, stats=None, stopping=False, card=None, live=None, hint=None, alarm=None, problem=None, last='')
        log.clear()
        trip.update(way=[], time=[])
        if name in ('map', 'start', 'lidar'):
            now.update(map_n=now['map_n'] + 1, goal=None)
            room.clear()
        child = subprocess.Popen([sys.executable, '-u', f'{day.HERE}/day.py', name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace',
                                 start_new_session=True, env={**os.environ, 'SCREEN': 'demo' if demo else '1'})
    threading.Thread(target=listen, args=(child, name), daemon=True).start()


def listen(p, name):
    """Everything the test says, until it ends"""
    for line in p.stdout:
        if not line.startswith('@'):
            log.append(line.rstrip())
            now['last'] = now['last'] if line.startswith('SHEET') else line.strip() or now['last']
            continue
        try:
            what = json.loads(line[1:])
        except ValueError:              # one damaged line must not freeze the page
            continue
        if 'map' in what:
            room.update(what['map'])
            now['map_n'] += 1
        elif 'camera' in what:          # live only: the next picture takes the place of this one
            shot['jpg'] = base64.b64decode(what['camera']['jpg'])
            now.update(camera_n=now['camera_n'] + 1, camera_at=time.time(), camera_tags=what['camera']['tags'])
        elif 'hint' in what:
            now['hint'] = [time.time(), what['hint']]
        else:
            now.update(what)
            follow(what)
    failed, said = p.wait() != 0, ' '.join(log[-4:])
    if failed and not now['leaving']:
        title, do = next(((t, d) for part, t, d in words.PROBLEMS if re.search(part, said)), ('Test stopped', [now['last']]))
        now['problem'] = dict(title=title, do=do, test=name)
    elif name == 'check':
        day.save_state(checked=BOOT)
    now.update(test=None, card=None, live=None)
    shot.clear()
    if room:
        with open(f'{day.RESULTS}/room.json', 'w') as f:       # the picture of the map, for this page after a restart of screen.py
            json.dump(room, f)


def follow(what):
    """For the demo page: the stage of the delivery, and the trip so far"""
    live, card = what.get('live') or {}, what.get('card') or {}
    if card.get('kind') == 'step' and not (now['stopping'] and not card['text'].startswith('Stopped')):      # a STOP is two Ctrl+C: between them it wants to go home
        now['began'] = now['began'] or time.time()
        stage, text = next(((s, t) for step, s, t in words.DEMO if card['text'].startswith(step)), (None, card['title']))
        now['phase'] = [now['phase'][0] if stage is None and now['phase'] else stage or 0, text, time.time()]
    if live:
        now['live_at'] = time.time()
    if live.get('at') and now['phase']:
        t, stage, (x, y) = time.time() - now['began'], now['phase'][0], live['at'][:2]
        if not trip['way'] or math.dist((x, y), trip['way'][-1][:2]) > 0.05:
            trip['way'].append([round(x, 2), round(y, 2), stage])
        if not trip['time'] or t - trip['time'][-1][0] >= 0.5 or stage != trip['time'][-1][2]:
            trip['time'].append([round(t, 1), live['gone'], stage, bool(live.get('says'))])


def answer(text):
    if child and child.poll() is None:
        now['card'] = now['card'] if now['card'] and now['card']['kind'] in ('drive', 'step') else None
        try:
            child.stdin.write(text.replace('\n', ' ') + '\n')
            child.stdin.flush()
        except OSError:
            pass


def stop(times):
    """1 = Ctrl+C: the test ends, a delivery drives home. 2 = a delivery stops where it is"""
    now['stopping'] = times == 2
    for _ in range(times):
        if child and child.poll() is None:
            child.send_signal(signal.SIGINT)
            time.sleep(0.4)


def leave():
    """"Menu" at a question before the test has begun: the same as STOP, only without "Test stopped" afterwards"""
    if now['test'] and not now['begun'] and (now['card'] or {}).get('kind') in ('ok', 'yes', 'choice', 'number', 'text'):
        now['leaving'] = True
        stop(1)


def tests():
    """The list on the page. Left out is what the robot does not have today"""
    s = day.state()
    has, skip, rows = s.get('has', {}), s.get('skip', []), day.results()
    alive = day.alive(s.get('group')) and s.get('goal')
    out = []
    saved, driven = bool(day.glob.glob(f'{day.MAPS}/*/room.posegraph')), day.passed('empty') or day.passed('box')
    plan = [(part, [n for n in names if n != 'moves' or not driven] + (['moves'] if driven and part == 'After wheel change' else [])) for part, names in words.PLAN]
    for part, names in plan:
        for n in names:
            if day.has(words.NEEDS.get(n)):
                mine = [q for q in rows if q['test'] == n and q['time'] > day.today()]
                done = s.get('checked') == BOOT if n == 'check' else bool(alive) if n == 'load' else day.passed(n) and (n != 'map' or bool(alive) or saved)      # the map is gone after a restart, the saved one is not
                title, why, pic, need = words.TESTS[n]
                out.append(dict(name=n, part=part, extra=part in words.EXTRA, title=title, why=why, pic=pic, need=need, measure=words.MEASURE.get(n, ''), done=done, skip=n in skip, failed=bool(mine) and mine[-1]['verdict'] == 'FAIL', said=mine[-1]['numbers'] if mine else ''))
    return dict(tests=out, has=has, asked=s.get('boot') == BOOT, goal=s.get('goal') if alive else None)


def setup(has, changed):
    """The questions after every start of the Pi: what is on the robot, and was something changed? Then all tests count anew"""
    day.save_state(has=has, boot=BOOT, skip=[], **({'since': time.strftime('%Y-%m-%d %H:%M:%S')} if changed else {'since': day.today()}))


def stops():
    """The named stops of the loaded map, and which one is the goal"""
    s = day.state()
    if not (s.get('map') and day.alive(s.get('group')) and os.path.exists(f'{s["map"]}/stops.json')):
        return dict(stops=[], stop=0)
    return dict(stops=json.load(open(f'{s["map"]}/stops.json')), stop=s.get('stop') or 0)


def set_stops(new, chosen):
    """new: the whole list, or None = as it is. Saved with the map. The chosen one becomes the goal of the next delivery"""
    old = stops()
    if child and child.poll() is None or not old['stops']:
        return
    if new is not None:
        new = [dict(name=str(q['name']).strip()[:18] or 'Stop', at=[round(float(v), 2) for v in q['at']][:3], tag=int(q['tag']) if str(q.get('tag') or '').isdigit() else None) for q in new][:8]
        with open(f'{day.state()["map"]}/stops.json', 'w') as f:
            json.dump(new, f)
    new = new or old['stops']
    i = min(max(int(chosen), 0), len(new) - 1)
    day.save_state(goal=new[i]['at'], tag=new[i]['tag'], stop=i)
    now['goal'] = new[i]['at']


def menu():
    """The first page: the four jobs, what their state is, and whether they can be done now"""
    t, s, saved = tests(), stops()['stops'], sorted(day.glob.glob(f'{day.MAPS}/*/room.posegraph'))
    main = [q for q in t['tests'] if not q['extra']]
    unsafe = [words.TESTS[n][0] for n in day.SAFE if not day.passed(n)]
    made = os.path.basename(os.path.dirname(saved[-1])) if saved else ''
    made = time.strftime('%-d %b %H:%M', time.strptime(made, '%Y-%m-%d_%H%M')) if made else ''
    some = f'{len(s)} location' + 's' * (len(s) != 1) if s else 'Map not loaded' if made else 'No map'
    line = lambda id, to, now, ok=True: dict(id=id, name=words.MENU[id], to=to, now=now, ok=ok)
    return dict(title=words.MENU['title'], about=words.MENU['about'], next='tests' if unsafe else 'map' if not made else 'demo', lines=[
        line('tests', '/robot', f'{sum(q["done"] for q in main)} of {len(main)} passed'),
        line('map', '/robot?map', 'Safety tests first' if unsafe else f'Saved {made}' if made else 'No map', not unsafe),
        line('stops', '/demo?stops', some, bool(made)),
        line('demo', '/demo', 'Running' if now['test'] == 'demo' else 'Safety tests first' if unsafe else 'Ready' if s else some, bool(made) and not unsafe)])


def key():
    """Six digits, made once. Without them nobody in the same Wi-Fi can move the robot"""
    path = f'{day.RESULTS}/screen_key'
    if not os.path.exists(path):
        os.makedirs(day.RESULTS, exist_ok=True)
        with open(path, 'w') as f:
            f.write(f'{int.from_bytes(os.urandom(4), "big") % 900000 + 100000}')
    return open(path).read().strip()


class Page(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, body, kind='application/json', code=200):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        page = {'/': 'menu.html', '/robot': 'screen.html', '/demo': 'demo.html', '/face': 'face.html'}.get(self.path.split('?')[0])
        if page:
            return self.send(open(f'{day.HERE}/{page}', 'rb').read(), 'text/html; charset=utf-8')
        if re.fullmatch(r'/voice/\w+\.(mp3|json)', self.path):         # the recorded sentences for /face: no secret, so no key
            file = f'{day.HERE}{self.path}'
            return self.send(open(file, 'rb').read(), 'audio/mpeg' if file.endswith('mp3') else 'application/json') if os.path.exists(file) else self.send({}, code=404)
        if self.headers.get('X-Key') != KEY:
            return self.send({}, code=403)
        if self.path == '/camera':
            jpg = shot.get('jpg')
            return self.send(jpg, 'image/jpeg') if jpg else self.send({}, code=404)
        what = {'/now': lambda: {**now, 'time': time.time()}, '/tests': tests, '/map': lambda: room, '/trip': lambda: trip, '/menu': menu, '/words': lambda: dict(stages=words.STAGES, person=words.PERSON, gives=words.GIVES_WAY, stats=words.STATS, **stops(), saved=len(day.glob.glob(f'{day.MAPS}/*/room.posegraph')), sign=words.SIGN, stopped=words.STOPPED, missing=[words.TESTS[n][0] for n in day.SAFE if not day.passed(n)] + ([] if tests()['goal'] else [words.TESTS['map'][0]])), '/log': lambda: log[-200:]}.get(self.path)
        self.send(what() if what else {}, code=200 if what else 404)

    def do_POST(self):
        if self.headers.get('X-Key') != KEY:
            return self.send({}, code=403)
        q = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or '{}')
        if 'start' in q:
            start(q['start'], bool(q.get('demo')))
        elif 'answer' in q:
            answer(str(q['answer'])[:200])
        elif 'stop' in q:
            threading.Thread(target=stop, args=(2 if q['stop'] == 2 else 1,), daemon=True).start()
        elif 'leave' in q:
            leave()
        elif 'chosen' in q:
            set_stops(q.get('stops'), q['chosen'])
        elif 'skip' in q:
            day.save_state(skip=sorted({*day.state().get('skip', []), q['skip']}))
        elif 'has' in q:
            setup({k: bool(v) for k, v in q['has'].items()}, bool(q.get('changed')))
        elif 'ok' in q:
            now.update(alarm=None, problem=None, phase=now['phase'] if not now['stopping'] else None)
        elif 'poweroff' in q and not (child and child.poll() is None):
            day.subprocess.run([sys.executable, f'{day.HERE}/day.py', 'off'], input='y\n', text=True, capture_output=True, timeout=60)
            now['last'] = 'off' if subprocess.run(['sudo', '-n', 'poweroff'], capture_output=True).returncode == 0 else 'Type in a terminal:  sudo poweroff'
        self.send({})


def addresses():
    names = subprocess.run(['hostname', '-I'], capture_output=True, text=True).stdout.split()
    tail = [a for a in names if a.startswith('100.')]           # Tailscale: the same address everywhere, and the name works too
    return ([socket.gethostname()] if tail else []) + tail + [a for a in names if '.' in a and a not in tail]


KEY = key()
if __name__ == '__main__':
    if sys.argv[1:] != ['serve']:       # ~/t: start it in the background, so that the terminal can be closed, and say where it is
        with socket.socket() as s:
            running = s.connect_ex(('127.0.0.1', PORT)) == 0
        if not running:
            subprocess.Popen([sys.executable, os.path.realpath(__file__), 'serve'], stdin=subprocess.DEVNULL, stdout=open(f'{day.RESULTS}/screen.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)
            time.sleep(1.5)
        print('\n  The test screen is on. Open one of these in a browser:\n')
        print('\n'.join(f'     http://{a}:{PORT}/#{KEY}' for a in addresses()) + '\n\n  You can close this terminal.\n')
    else:
        signal.signal(signal.SIGINT, signal.default_int_handler)        # started in the background, Ctrl+C can be switched off, also for every test: STOP would do nothing
        if tests()['goal'] and os.path.exists(f'{day.RESULTS}/room.json'):
            room.update(json.load(open(f'{day.RESULTS}/room.json')))
            now.update(map_n=1, goal=tests()['goal'])
        ThreadingHTTPServer(('0.0.0.0', PORT), Page).serve_forever()
