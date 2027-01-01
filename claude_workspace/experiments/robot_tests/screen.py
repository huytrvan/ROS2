#!/usr/bin/env python3
"""The tests as a web page, for a phone or a laptop. ~/t starts it and prints the address.

    words.py      every sentence      <- change words here
    screen.html   the page, pictures  <- change the look here
    day.py        the tests           <- change a test here
    screen.py     this file: runs `day.py NAME`, shows its cards on the page, hands the answers back

day.py prints a line that starts with @ for everything the page must show. An answer is one line to its keyboard.
STOP on the page is Ctrl+C. That also works when a test hangs, because every test is its own program."""
import json, os, re, signal, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import day, words

PORT = int(os.environ.get('SCREEN_PORT', 8080))
BOOT = open('/proc/sys/kernel/random/boot_id').read().strip()
now = dict(test=None, card=None, live=None, map_n=0, goal=None, hint=None, alarm=None, problem=None, last='')     # what the page shows now
log, room, child = [], {}, None
lock = threading.Lock()


def start(name):
    """Runs one test. Only one at a time"""
    global child
    with lock:
        if child and child.poll() is None or name not in (*words.TESTS, 'off'):
            return
        now.update(test=name, card=None, live=None, hint=None, alarm=None, problem=None, last='')
        log.clear()
        if name in ('map', 'start', 'lidar'):
            now.update(map_n=now['map_n'] + 1, goal=None)
            room.clear()
        child = subprocess.Popen([sys.executable, '-u', f'{day.HERE}/day.py', name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace',
                                 start_new_session=True, env={**os.environ, 'SCREEN': '1'})
    threading.Thread(target=listen, args=(child, name), daemon=True).start()


def listen(p, name):
    """Everything the test says, until it ends"""
    for line in p.stdout:
        if not line.startswith('@'):
            log.append(line.rstrip())
            now['last'] = now['last'] if line.startswith('SHEET') else line.strip() or now['last']
            continue
        what = json.loads(line[1:])
        if 'map' in what:
            room.update(what['map'])
            now['map_n'] += 1
        elif 'hint' in what:
            now['hint'] = [time.time(), what['hint']]
        else:
            now.update(what)
    failed, said = p.wait() != 0, ' '.join(log[-4:])
    if failed:
        title, do = next(((t, d) for part, t, d in words.PROBLEMS if re.search(part, said)), ('The test stopped', [now['last']]))
        now['problem'] = dict(title=title, do=do, test=name)
    elif name == 'check':
        day.save_state(checked=BOOT)
    now.update(test=None, card=None, live=None)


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
    for _ in range(times):
        if child and child.poll() is None:
            child.send_signal(signal.SIGINT)
            time.sleep(0.4)


def tests():
    """The list on the page. Left out is what the robot does not have today"""
    s = day.state()
    has, skip, rows = s.get('has', {}), s.get('skip', []), day.results()
    alive = day.alive(s.get('group')) and s.get('goal')
    out = []
    for part, names in words.PLAN:
        for n in names:
            if has.get(words.NEEDS.get(n), True):
                mine = [q for q in rows if q['test'] == n and q['time'] > day.today()]
                done = s.get('checked') == BOOT if n == 'check' else day.passed(n) and (n != 'map' or bool(alive))      # the map is gone after a restart
                title, why, pic, need = words.TESTS[n]
                out.append(dict(name=n, part=part, title=title, why=why, pic=pic, need=need, done=done, skip=n in skip, failed=bool(mine) and mine[-1]['verdict'] == 'FAIL', said=mine[-1]['numbers'] if mine else ''))
    return dict(tests=out, has=has, asked=s.get('boot') == BOOT, goal=s.get('goal') if alive else None)


def setup(has, changed):
    """The questions after every start of the Pi: what is on the robot, and was something changed? Then all tests count anew"""
    day.save_state(has=has, boot=BOOT, skip=[], **({'since': time.strftime('%Y-%m-%d %H:%M:%S')} if changed else {'since': day.today()}))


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
        if self.path.split('?')[0] == '/':
            return self.send(open(f'{day.HERE}/screen.html', 'rb').read(), 'text/html; charset=utf-8')
        if self.headers.get('X-Key') != KEY:
            return self.send({}, code=403)
        what = {'/now': lambda: {**now, 'time': time.time()}, '/tests': tests, '/map': lambda: room, '/log': lambda: log[-200:]}.get(self.path)
        self.send(what() if what else {}, code=200 if what else 404)

    def do_POST(self):
        if self.headers.get('X-Key') != KEY:
            return self.send({}, code=403)
        q = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or '{}')
        if 'start' in q:
            start(q['start'])
        elif 'answer' in q:
            answer(str(q['answer'])[:200])
        elif 'stop' in q:
            threading.Thread(target=stop, args=(2 if q['stop'] == 2 else 1,), daemon=True).start()
        elif 'skip' in q:
            day.save_state(skip=sorted({*day.state().get('skip', []), q['skip']}))
        elif 'has' in q:
            setup({k: bool(v) for k, v in q['has'].items()}, bool(q.get('changed')))
        elif 'ok' in q:
            now.update(alarm=None, problem=None)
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
        ThreadingHTTPServer(('0.0.0.0', PORT), Page).serve_forever()
