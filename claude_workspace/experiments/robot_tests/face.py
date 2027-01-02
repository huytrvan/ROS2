#!/usr/bin/env python3
"""The face and the voice of the robot on a monitor at the Pi itself, without a browser and without a desktop.

    ~/t face         start it (also again). The terminal can be closed
    ~/t face try     every state for 6 s, without a robot       ~/t face back    the monitor looks backwards
    ~/t face off     end it

It is face.html once more, in Python, because a browser costs the Pi more. CHANGE BOTH: MOODS, STEPS and the rules in Voice and Robot are the same there.
It only looks and speaks: it asks screen.py for the state (/now), and nothing here can move the robot.
It needs the groups video (screen) and audio (sound). cv2, numpy and PIL are there with ROS.
"""
import ctypes, fcntl, glob, json, math, mmap, os, random, re, signal, struct, subprocess, sys, threading, time, urllib.request

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.realpath(__file__))
RESULTS = os.path.expanduser(os.environ.get('RESULTS', '~/results'))
PORT = int(os.environ.get('SCREEN_PORT', 8080))
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
CALM_RATE, BUSY_RATE = 12, 25       # pictures per second: while it only breathes, and while it blinks, looks around or speaks
sec = time.monotonic

# ---------- how it feels, the same as in face.html. Colours: middle and edge, as red, green, blue ----------
LIGHT, YELLOW, RED, GREY = (0xa4f3fb, 0x82eaf5), (0xffe98a, 0xffd23e), (0xff6b62, 0xff4b41), (0x6d8291, 0x6d8291)
DARK, WORDS = 0x0b2437, 0xe6f7fa
MOODS = dict(
    ready={}, drive={}, load=dict(look=(0, .03)), collect=dict(tilt=2), person=dict(tilt=3), tray=dict(mouth='flat', look=(0, .04)), careful=dict(mouth='flat'), blocked=dict(mouth='o', tilt=-2), sorry=dict(mouth='flat'),
    arrive=dict(eyes='arc', mouth='line'), done=dict(eyes='arc', mouth='line'),
    left=dict(mouth='line', look=(.13, 0)), right=dict(mouth='line', look=(-.13, 0)),       # left and right of the robot. Seen from the front it is the other way round
    help=dict(mouth='flat', colour=YELLOW), stopped=dict(sign='!', colour=RED), sleep=dict(sign='...', colour=GREY))      # sleep = no connection
PLAIN = dict(eyes='on', mouth='smile', sign='', colour=LIGHT, look=(0, 0), tilt=0)
CALM = ('ready', 'load', 'drive', 'collect', 'person')      # only then it glances away


def bgr(c):
    return (c & 255, c >> 8 & 255, c >> 16, 0)


# ---------- the monitor: one picture in the memory of the graphics chip, set up with the calls of the kernel (drm_mode.h) ----------
class Monitor:
    def __init__(self, card, connector, mode=None):
        self.fd, self.crtc, self.memory = os.open(card, os.O_RDWR | os.O_CLOEXEC), None, None
        try:
            crtcs, encoders, modes = self.look(connector)
            mode = mode or self.best(modes)
            self.w, self.h = self.size(mode)
            self.crtc = next(c for e in encoders for i, c in enumerate(crtcs) if self.call(0xA6, '5I', e)[3] >> i & 1)
            handle, pitch, size = self.call(0xB2, '6IQ', self.h, self.w, 32)[4:7]
            picture = self.call(0xAE, '7I', 0, self.w, self.h, pitch, 32, 24, handle)[0]
            self.memory = mmap.mmap(self.fd, size, offset=self.call(0xB3, '2IQ', handle)[2])
            self.pixels = np.frombuffer(self.memory, np.uint8)[:pitch * self.h].reshape(self.h, pitch // 4, 4)[:, :self.w]
            self.pixels[:] = bgr(DARK)
            one = (ctypes.c_uint32 * 1)(connector)
            self.call(0xA2, 'Q7I68s', ctypes.addressof(one), 1, self.crtc, picture, 0, 0, 0, 1, mode)
        except BaseException:
            self.close()
            raise

    def call(self, number, form, *values):
        form = '=' + form
        empty = [b'' if p == 's' else 0 for n, p in re.findall(r'(\d*)([A-Za-z])', form) for _ in range(1 if p == 's' else int(n or 1))]
        data = bytearray(struct.pack(form, *values, *empty[len(values):]))
        fcntl.ioctl(self.fd, 3 << 30 | len(data) << 16 | ord('d') << 8 | number, data)
        return struct.unpack(form, data)

    def look(self, connector):
        n = self.call(0xA0, '4Q8I')
        crtcs = (ctypes.c_uint32 * n[5])()
        self.call(0xA0, '4Q8I', 0, ctypes.addressof(crtcs), 0, 0, 0, n[5])
        n = self.call(0xA7, '4Q12I', 0, 0, 0, 0, 0, 0, 0, 0, connector)
        modes, encoders = (ctypes.c_char * (68 * max(1, n[4])))(), (ctypes.c_uint32 * n[6])()
        self.call(0xA7, '4Q12I', ctypes.addressof(encoders), ctypes.addressof(modes), 0, 0, n[4], 0, n[6], 0, connector)
        return list(crtcs), list(encoders), [modes.raw[i * 68:i * 68 + 68] for i in range(n[4])]

    @staticmethod
    def best(modes):
        """1920 x 1080 if the monitor can do it: more would only cost the Pi more. Else what the monitor likes best, it lists that first"""
        return next((m for m in modes if Monitor.size(m) == (1920, 1080)), modes[0])

    @staticmethod
    def size(mode):
        return struct.unpack_from('<H', mode, 4)[0], struct.unpack_from('<H', mode, 14)[0]

    def close(self):
        self.pixels = None      # both must go before the memory can be given back, else the next start is refused
        if self.memory:
            self.memory.close()
        try:
            if self.crtc:
                self.call(0xA2, 'Q7I68s', 0, 0, self.crtc)       # socket off
        except OSError:
            pass
        os.close(self.fd)


def plugged():
    """Path, number and name of the first HDMI socket with a monitor, or None"""
    for s in sorted(glob.glob('/sys/class/drm/card*-HDMI-A-*')):
        if open(f'{s}/status').read().strip() == 'connected':
            return f'/dev/dri/{os.path.basename(s).split("-")[0]}', int(open(f'{s}/connector_id').read()), s
    return None


# ---------- the voice, the same rules as in face.html ----------
RANK = dict(stopped=4, fault=4, tray=3, back=3, keepright=2, keepleft=2, aside=2, wait=2)       # a higher one interrupts. All others: 1
AGAIN = dict(load=45, collect=30, card=30, blocked=25, fault=40)        # s, said again as long as nobody comes, three times at most
REST = dict(wait=15, aside=15, keepright=15, keepleft=15, back=8, thanks=60)        # s, not the same kind again before that
STAY = ('load', 'collect', 'card', 'blocked', 'fault', 'stopped')       # these words stand there until something else happens
SIDES = ('keepright', 'keepleft')
LATE = .15      # s from starting ffplay to the first sound, for the mouth


class Voice:
    def __init__(self):
        d = json.load(open(f'{HERE}/voice/lines.json'))
        self.lines, self.step = d['lines'], d['step']
        self.last, self.said, self.playing, self.next, self.quiet_at, self.words, self.words_off, self.device, self.silent = {}, {}, None, None, -99, '', 0, None, False

    def hush(self):
        if self.playing:
            self.playing['player'] and self.playing['player'].terminate()
            self.playing, self.quiet_at, self.words = None, sec(), ''

    def ago(self, kind):
        return sec() - self.said.get(kind, -99)

    def say(self, kind):
        """Asks to speak. The best one waits for its turn: 3 s, while it gives way 1 s"""
        rank = RANK.get(kind, 1)
        if self.ago(kind) < REST.get(kind, 0):
            return
        if kind in SIDES and any(q != kind and self.ago(q) < 15 for q in SIDES):        # never "your right" and then "your left" to the same person
            self.hush()
            return self.say('aside')
        if self.playing and rank > RANK.get(self.playing['kind'], 1):
            self.hush()
        if not self.next or rank >= RANK.get(self.next[0], 1):
            self.next = kind, sec()

    def speak(self):
        p, t = self.playing, sec()
        if p and t - p['t'] > p['line']['seconds'] + LATE:
            if p['player'] and p['player'].poll() and not self.silent:
                self.silent = True
                print('NO SOUND. ffplay says:', p['player'].stderr.read().decode(errors='replace').strip()[-300:], flush=True)
            self.playing, self.quiet_at, self.words_off = None, t, 0 if p['kind'] in STAY else t + 2
        if self.words_off and t > self.words_off and not self.playing:
            self.words, self.words_off = '', 0
        if not self.next or self.playing or t - self.quiet_at < .35:
            return
        kind, at = self.next
        self.next = None
        if t - at > (1 if RANK.get(kind) == 2 else 3):
            return
        n = len(self.lines[kind])
        i = random.choice([i for i in range(n) if i != self.last.get(kind) or n == 1])
        self.last[kind], self.said[kind], line = i, t, self.lines[kind][i]
        player = subprocess.Popen(['ffplay', '-nodisp', '-autoexit', '-loglevel', 'error', f'{HERE}/voice/{line["file"]}'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                  env={**os.environ, 'SDL_AUDIODRIVER': os.environ.get('SDL_AUDIODRIVER', 'alsa'), **({'AUDIODEV': self.device} if self.device else {})})
        self.playing, self.words, self.words_off = dict(kind=kind, line=line, t=t, player=player), line['text'], 0

    def mouth(self):
        """How far the mouth is open, 0 to 1"""
        if not self.playing:
            return .5
        m, i = self.playing['line']['mouth'], int(max(0, sec() - self.playing['t'] - LATE) / self.step)
        return int(m[i]) / 9 if i < len(m) else 0


# ---------- what the robot does: mood and sentence, the same as hear() in face.html ----------
STEPS = [(re.compile(a), *b) for a, *b in (       # start of the step in deliver.py: mood, what it says. The first that fits counts
    ('Load', 'load', 'load'), ('(Lower|Raise) tray', 'tray', 'tray'), ('Drive to ward', 'drive', 'go'), ('Approach', 'drive', ''), ('Badge', 'arrive', 'card'), ('Pick up', 'collect', 'collect'), ('Close the lid', 'collect', ''),
    ('Return', 'drive', 'return'), ('Fault', 'help', 'fault'), ('Stop: ', 'careful', ''), ('Way blocked|Blocked|Cannot reach', 'blocked', 'blocked'), ('Try again', 'careful', ''), ('Delivered', 'done', 'done'), ('Not delivered', 'sorry', 'notdone'), ('Stopped', 'stopped', 'stopped'))]
WAY = {'wait': ('person', 'wait'), 'slow': ('person', ''), 'move left': ('left', 'aside'), 'move right': ('right', 'aside'), 'make way': ('careful', 'back')}       # decide.py gives way. Sides of the robot


class Robot:
    def __init__(self, voice):
        self.voice, self.mood, self.was, self.heard, self.way, self.way_said = voice, 'sleep', '', '', '', ''
        self.said_at = self.heard_at = self.way_at = self.gave_at = self.waited = self.times = 0
        self.ok, self.answer = -99, None

    def listen(self):
        """Runs beside the drawing: asks the page server for the state five times a second"""
        while True:
            try:
                key = open(f'{RESULTS}/screen_key').read().strip()
                with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}/now', headers={'X-Key': key}), timeout=2) as r:
                    self.answer = json.load(r)
            except (OSError, ValueError):       # not there yet, or gone: the face shows "No connection"
                pass
            time.sleep(.2)

    def follow(self):
        now, self.answer, v = self.answer, None, self.voice
        if now:
            card, live, t = now.get('card') or {}, now.get('live') or {}, sec()
            if not (now.get('test') and live and now['time'] - now.get('live_at', 0) > 2):       # old news is no news
                self.ok = t
                if now.get('test'):
                    text = card['text'] if card.get('kind') == 'step' else ''
                elif now.get('problem') is not None and now.get('phase'):
                    text = 'Stopped' if now['phase'][1] == 'Stopped' else 'Fault'
                else:
                    text = self.was if self.was.startswith(('Delivered', 'Not delivered')) and t - self.said_at < 8 else ''
                self.hear(text, (live.get('says') or '').replace('Person comes: ', ''), any(k[0] == 'b' for k in card.get('keys') or []))
            if live.get('hold') is not None and self.mood not in ('stopped', 'help'):
                self.mood = 'ready'
        if sec() - self.ok > 2.5:
            self.mood, self.was, self.way, v.next = 'sleep', '', '', None
            v.hush()
            v.words = 'No connection'
        elif v.words == 'No connection':
            v.words = ''

    def hear(self, text, gives, has_card):
        """text = step of the delivery, it must last half a second: a STOP runs through other steps. gives = what decide.py does for a person"""
        v, t = self.voice, sec()
        _, mood, kind = next((s for s in STEPS if s[0].match(text)), (0, 'ready', ''))
        kind = 'collect' if kind == 'card' and not has_card else kind
        driving = text.startswith(('Drive to ward', 'Approach', 'Return'))
        if gives and driving:
            move, facing = gives.replace(', facing', ''), gives.endswith(', facing')
            mood, line = WAY.get(move, ('person', ''))
            self.gave_at = t
            if gives != self.way:
                self.way, self.way_at = gives, t
            if line and self.way_said != self.way and t - self.way_at > .5:       # half a second the same, else it is only a flicker
                self.way_said = self.way
                v.say({'move right': 'keepright', 'move left': 'keepleft'}.get(move, line) if facing else line)       # the robot goes to ITS right: the person has it on the left and keeps to the right
            if move == 'wait':
                self.waited = self.waited or t
        elif self.way and t - self.gave_at > 1.5:
            if driving and self.waited and self.gave_at - self.waited > 2:
                v.say('thanks')
            self.way = self.way_said = ''
            self.waited = 0
        elif self.way and driving:
            mood = self.mood
        self.mood = mood
        text = 'Stopped' if text.startswith('Stopped') else text
        if text != self.heard:
            self.heard, self.heard_at = text, t
        quiet = gives and driving
        if text != self.was and (t - self.heard_at > .5 or not self.was):
            self.was, self.said_at, self.times = text, t, 1
            if v.next and v.next[0] not in RANK:
                v.next = None
            if not v.playing:
                v.words = ''
            if kind and not quiet:
                v.say(kind)
            elif not text:
                v.hush()
        elif kind in AGAIN and self.times < 3 and t - self.said_at > AGAIN[kind] and not quiet:
            self.said_at, self.times = t, self.times + 1
            v.say(kind)


# ---------- drawing, the same movements as in face.html. Sizes in parts of u, nearly the height ----------
class Face:
    BLINK = .26

    def __init__(self, w, h, back=False):
        self.w, self.h, self.u, self.side = w, h, min(h, w * .6), -1 if back else 1
        self.pic = np.zeros((h, w, 4), np.uint8)
        self.pic[:] = bgr(DARK)
        self.now, self.glance = {**PLAIN, **MOODS['sleep']}, (0, 0)
        self.x = self.y = self.ex = self.ey = self.tilt = self.nod = 0
        self.loud = self.up = .5
        self.before, self.blink_at, self.glance_at, self.changed_at, self.twice = sec(), sec() + 2, sec() + 4, -9, False
        self.rows, self.shown, self.busy = (0, h), None, True
        self.font = ImageFont.truetype(FONT, int(min(w * .042, h * .07)))

    def clear(self, a, b):
        if b > a:
            cv2.rectangle(self.pic, (0, a), (self.w, b - 1), bgr(DARK), -1)        # six times as fast as with numpy

    def to(self, name, value, dt, t):
        old = getattr(self, name)
        setattr(self, name, old + (value - old) * (1 - math.exp(-dt / t)))

    def caption(self, text):
        """The words as a picture, at most two lines of about the same length"""
        wide, parts = self.w * .88, text.split()
        lines = [text]
        if self.font.getlength(text) > wide:
            cut = min(range(1, len(parts)), key=lambda i: max(self.font.getlength(' '.join(parts[:i])), self.font.getlength(' '.join(parts[i:]))))
            lines = [' '.join(parts[:cut]), ' '.join(parts[cut:])]
        high = int(self.font.size * 1.25)
        im = Image.new('L', (self.w, high * 2))
        for i, line in enumerate(lines):
            ImageDraw.Draw(im).text((self.w / 2, high * (2 - len(lines) + i + .5)), line, 255, self.font, anchor='mm')
        a = (np.asarray(im, np.float32) / 255)[..., None]
        return (np.array(bgr(DARK)) * (1 - a) + np.array(bgr(WORDS)) * a).astype(np.uint8)

    def draw(self, mood, voice):
        """Draws the next picture and returns the rows that have changed"""
        t, want, talking = sec(), {**PLAIN, **MOODS[mood]}, bool(voice.playing)
        dt, self.before = min(.1, t - self.before), t
        same = all(self.now[k] == want[k] for k in ('eyes', 'mouth', 'sign', 'colour'))
        if not same and t < self.blink_at:
            self.blink_at = t       # the expression changes only while the eyes are shut
        if same or t > self.blink_at + self.BLINK * .4:
            self.changed_at = self.changed_at if same else t
            self.now = want
        if t > self.blink_at + self.BLINK:
            self.twice = not self.twice and random.random() < .15
            self.blink_at = t + (.12 if self.twice else 2.5 + random.random() * 4.5)
        if t > self.glance_at:
            away = not self.glance[0] and mood in CALM and not talking
            self.glance = (random.choice((-1, 1)) * (.03 + .03 * random.random()), (random.random() - .6) * .03) if away else (0, 0)
            self.glance_at = t + (.7 + random.random() if away else 5 + random.random() * 6)
        if talking or mood not in CALM:
            self.glance = 0, 0      # it looks at the person it talks to
        q = (t - self.blink_at) / self.BLINK
        open_ = 1 if q < 0 else 1 - math.sin(q / .4 * math.pi / 2) if q < .4 else 1 - math.cos(min(1, (q - .4) / .6) * math.pi / 2)        # shuts fast, opens slower
        n, still, since, u = self.now, not self.now['sign'], t - self.changed_at, self.u
        lx, ly = n['look'][0] * self.side, n['look'][1]
        glad = math.sin(since * 9) * math.exp(-since * 2) * .03 if n['eyes'] == 'arc' and since < 1.4 else 0        # one small bounce
        old = self.ex, self.ey, self.x, self.up
        for name, value, slow in (('ex', lx + self.glance[0], .06), ('ey', ly + self.glance[1], .06), ('x', lx + self.glance[0] * .4, .22), ('y', ly + self.glance[1] * .4, .22), ('tilt', (n['tilt'] + lx * 18 + math.sin(t * .5) * .8) * still, .35),
                                  ('nod', (self.loud - .4) * .02 if talking else 0, .15), ('loud', voice.mouth(), .08), ('up', .41 if voice.words else .5, .3)):
            self.to(name, value, dt, slow)
        self.busy = talking or q > -.1 or glad != 0 or max(abs(a - b) for a, b in zip(old, (self.ex, self.ey, self.x, self.up))) > .0004
        breath = math.sin(t * 1.5) * still
        cx, cy = self.w / 2 + self.x * u, self.h * self.up + (self.y + self.nod + breath * .006 - glad) * u
        ey, my = cy - .12 * u + (self.ey - self.y) * u, cy + .2 * u

        top, low = max(0, int(cy - .36 * u)), min(self.h, int(cy + .35 * u))
        rows = min(top, self.rows[0]), max(low, self.rows[1])
        self.rows = top, low
        pic = self.pic
        self.clear(*rows)

        # everything turns and breathes around the middle of the face
        c, s, sx, sy = math.cos(math.radians(self.tilt)), math.sin(math.radians(self.tilt)), 1 + breath * .008, 1 + breath * .012
        edge, mid = bgr(n['colour'][1]), bgr(n['colour'][0])

        def at(x, y):
            x, y = (x - self.w / 2) * sx, (y - cy) * sy
            return self.w / 2 + x * c - y * s, cy + x * s + y * c

        def fill(x, y, rx, ry, colour=edge):
            p = at(x, y)
            cv2.ellipse(pic, (round(p[0] * 16), round(p[1] * 16)), (round(rx * 16), round(ry * 16)), self.tilt, 0, 360, colour, -1, cv2.LINE_AA, 4)

        def points(list_):
            return [np.array([[round(k * 16) for k in at(x, y)] for x, y in list_], np.int32)]

        def stroke(list_, thick, closed=False):
            cv2.polylines(pic, points(list_), closed, edge, max(1, round(thick)), cv2.LINE_AA, 4)

        def arc(x, y, rx, ry, a, b):
            return [(x + rx * math.cos(a + (b - a) * i / 24), y + ry * math.sin(a + (b - a) * i / 24)) for i in range(25)]

        line, w, big = .056 * u, .13 * u, .7 + .5 * self.loud if talking else 1
        if n['sign'] == '...':
            for i in (-1, 0, 1):
                k = .55 + .35 * math.sin(t * 2 - i * .9)
                fill(self.w / 2 + i * .2 * u, cy, .04 * u, .04 * u, tuple(round(a * k + b * (1 - k)) for a, b in zip(edge, bgr(DARK))))
        elif n['sign']:
            stroke([(cx, cy - .24 * u), (cx, cy + .06 * u)], .09 * u)
            fill(cx, cy + .22 * u, .055 * u, .055 * u)
        else:
            for side in (-1, 1):
                x, r = cx + side * .36 * u + (self.ex - self.x) * u, .15 * u
                if n['eyes'] == 'arc':
                    stroke(arc(x, ey + .05 * u, .115 * u, .11 * u * max(.15, open_), math.pi, 2 * math.pi), line)
                    continue
                ry = max(.022 * u, r * open_)
                for i in range(8):      # a little lighter towards the middle
                    k = i / 7
                    fill(x, ey, r * (1 - .8 * k), ry * (1 - .8 * k), tuple(round(a * (1 - k) + b * k) for a, b in zip(edge, mid)))
            if n['mouth'] == 'smile' or n['mouth'] == 'line' and talking:
                q, high = .03 * u, .125 * u * big
                a, b, y = cx - w + q / 2, cx + w - q / 2, my - .03 * u
                upper = [((1 - k) ** 2 * a + 2 * k * (1 - k) * cx + k * k * b, (1 - k) ** 2 * y + 2 * k * (1 - k) * (my - .012 * u) + k * k * y) for k in (i / 12 for i in range(13))]
                lower = [((1 - k) ** 2 * (1 + 2 * k) * b + k * k * (3 - 2 * k) * a, ((1 - k) ** 3 + k ** 3) * y + 3 * k * (1 - k) * (my + high * .95)) for k in (i / 24 for i in range(1, 24))]
                cv2.fillPoly(pic, points(upper + lower), edge, cv2.LINE_AA, 4)
                stroke(upper + lower, q, True)
            elif n['mouth'] == 'line':
                stroke(arc(cx, my - .02 * u, .12 * u, .085 * u, .12, math.pi - .12), line)
            elif n['mouth'] == 'o':
                fill(cx, my + .02 * u, .06 * u, .062 * u * big)
            else:
                stroke([(cx - .085 * u, my + .02 * u), (cx + .085 * u, my + .02 * u)], line * (.8 + .4 * self.loud if talking else 1))

        high = int(self.font.size * 1.25) * 2
        a, b = int(self.h * .95) - high, int(self.h * .95)
        if voice.words != self.shown or voice.words and rows[1] > a:
            if voice.words != self.shown:
                self.shown, self.text = voice.words, self.caption(voice.words) if voice.words else None
            if self.text is None:
                self.clear(max(a, rows[1]), b)
            else:
                letters = self.text[..., 1] != bgr(DARK)[1]
                self.clear(max(a, rows[1]), b)
                pic[a:b][letters] = self.text[letters]
            rows = rows[0], max(rows[1], b)
        return rows


# ---------- start ----------
TRY = [('', ''), ('Load', ''), ('Lower tray', ''), ('Drive to ward', ''), ('Drive to ward', 'wait'), ('Drive to ward', 'move right, facing'), ('Drive to ward', 'make way'), ('Way blocked', ''), ('Badge', ''), ('Pick up', ''),
       ('Return', ''), ('Delivered', ''), ('Not delivered', ''), ('Fault', ''), ('Stopped', '')]


def show(args):
    """Waits for a monitor, shows the face until it is unplugged, waits again"""
    os.nice(5)      # the navigation comes first
    cv2.setNumThreads(1)
    voice = Voice()
    robot, began = Robot(voice), sec()
    if 'try' not in args:
        threading.Thread(target=robot.listen, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())
    told = None
    while True:
        socket, problem = plugged(), 'No monitor at the HDMI sockets of the Pi. Waiting for one.'
        if socket:
            try:
                screen = Monitor(*socket[:2])
                problem = None
            except (OSError, StopIteration, IndexError) as e:
                problem = f'The monitor is there, but it cannot be used: {e!r}'
        if problem:
            if problem != told:
                told = problem
                print(problem, flush=True)
            time.sleep(2)
            continue
        told, voice.device = None, f'default:CARD=vc4hdmi{int(socket[2][-1]) - 1}'
        print(f'Monitor {os.path.basename(socket[2])}, {screen.w} x {screen.h}, sound {voice.device}', flush=True)
        face, heard, looked = Face(screen.w, screen.h, 'back' in args), 0, sec()
        try:
            while True:
                t = sec()
                if t - heard > .2:
                    heard = t
                    if 'try' in args:
                        robot.hear(*TRY[int((t - began) / 6) % len(TRY)], True)
                    else:
                        robot.follow()
                if t - looked > 2:
                    looked = t
                    if open(f'{socket[2]}/status').read().strip() != 'connected':
                        break
                voice.speak()
                a, b = face.draw(robot.mood, voice)
                screen.pixels[a:b] = face.pic[a:b]
                time.sleep(max(.005, 1 / (BUSY_RATE if face.busy else CALM_RATE) - (sec() - t)))
        finally:
            voice.hush()
            screen.close()


def main():
    args = sys.argv[1:]
    if args[:1] == ['show']:
        return show(args[1:])
    if not set(args) <= {'try', 'back', 'off'}:
        sys.exit(__doc__)
    me = os.path.realpath(__file__)
    was = subprocess.run(['pkill', '-u', str(os.getuid()), '-f', f'{me} show'], capture_output=True).returncode == 0
    if 'off' in args:
        return print('The face is off.' if was else 'The face was not on.')
    time.sleep(.5 if was else 0)
    log = f'{RESULTS}/face.log'
    os.makedirs(RESULTS, exist_ok=True)
    subprocess.Popen([sys.executable, me, 'show', *args], stdin=subprocess.DEVNULL, stdout=open(log, 'w'), stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(3)
    print('\n  ' + (open(log).read().strip() or 'The face starts.') + '\n')
    if not os.access('/dev/snd/timer', os.R_OK | os.W_OK):
        print('  No sound yet: this user may not use it. Type once, then start the Pi again:\n\n     sudo usermod -aG audio $USER\n')
    if 'try' not in args:
        print('  It follows the test page: start that too, with  ~/t\n')


if __name__ == '__main__':
    main()
