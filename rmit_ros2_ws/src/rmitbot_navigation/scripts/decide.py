#!/usr/bin/env python3
# People and the robot, only with lidar and odometry, no camera. Three jobs:
# 1. Decide: when somebody walks nearby, imagine 17 moves (stand still, or drive slow / fast in 8 directions) for the next 3 s, with everybody walking on
#    as they do now, and take the cheapest one. "Straight on" cheapest = Nav2 drives. Commands go to twist_mux (cmd_vel_give_way), above Nav2.
# 2. Keep the distance: every command for the wheels, whoever sent it, goes through guard():
#    twist_mux -> cmd_vel_unguarded -> guard() -> cmd_vel_mux -> accel_limit.py -> cmd_vel. If this program dies, the robot stops.
# 3. No detours because of people: /scan_things = /scan with only what stayed 3 s at its place, for Nav2's route (global_costmap).
# Use: decide.py --ros-args -p keep:=right      right: Vietnam, Canada, USA, most of Europe. left: Australia, UK, Japan, Singapore
import math
from copy import deepcopy
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from geometry_msgs.msg import Twist, TwistStamped
from nav2_msgs.msg import SpeedLimit
from nav_msgs.msg import Odometry, Path
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from tf2_ros import Buffer, TransformListener

# the robot
LENGTH, SIDE = 0.195, 0.205     # m, half its length and width
CORNER = 0.27                   # m from the middle to a corner
PERSON = 0.25                   # m, radius of a person
# the price of a move
CLOSE = 10.0                    # passing somebody without any space. Falls to 0 at COMFORT
LATE = 2.0                      # every metre less on the way than straight on
SWING = 0.1                     # every radian to turn
SIDEWAYS = 1.0                  # straight to the side: rather diagonally out, straight past and diagonally back (Nav2 does the last part), as people do
WRONG_SIDE = 0.4                # passing on the side where people do not expect it in this country
CHANGE = 2.0                    # another move than the last one: do not hesitate, people must see what it is up to
NARROW = 1.5                    # m, a person and the robot do not fit side by side: whoever is not in there yet waits outside, and that is us
COMFORT = 0.8                   # m of space people like to have
MOVES = [(0.0, 0.0)] + [(math.radians(d), v) for d in (0, 25, -25, 45, -45, 90, -90, 180) for v in (0.45, 0.2)]      # (direction seen from the route, m/s)
TIMES = np.arange(0.2, 3.1, 0.2)        # s
# keep the distance
BRAKE, REACT = 0.4, 0.35        # m/s^2 (a bit less than accel_limit.py allows), s until the brakes work: lidar picture 0.14, this program 0.1, brakes growing 0.1
GAP, GAP_SIZE, GAP_STANDING, GAP_WALKING = 0.12, 0.13, 0.22, 0.35       # m, never closer to: a thing in the way, anything of a person's size (15 cm less 2 cm lidar noise), somebody who walked and now stands, somebody who walks
#                                 For people from the leg: the lidar is 15 cm high, shoulders and feet stick out about 10 cm further
#                                 0.12: closer than 0.30 m to our middle, Nav2 thinks it has hit something and does not move any more
BESIDE = 0.055                  # m, a thing we only pass, beside us
TIGHT, SLOW = 0.15, 0.2         # m, m/s: anything this close, also beside the robot = slow
BACK = 0.4                      # m, never further backwards: the mast hides a part of what is behind the robot. Docking needs about 0.3
BEHIND = 20.0                   # s, not backwards towards a place within 1.5 m where somebody walked behind the robot: the mast can hide them now. As long as line_up() in deliver.py tries at most. It gives up, drives forward and looks
REMEMBER = 10.0                 # s, what the lidar saw there before the mast hid it still counts for so long. Turning into the dock and driving in takes 8 s
STANDS = 3.0                    # s at the same place = stands
LEG, STRIDE = 0.2, 0.7          # m, a leg is narrower, and its two are never further apart
WAITS = 8.0                     # s, somebody who has walked is no furniture yet, only waits for us: no detour round them. Longer costs time at people who really just stand there


def angle(a):
    return math.atan2(math.sin(a), math.cos(a))


class Track:                    # one thing the size of a person, as long as the lidar sees it
    def __init__(self, q):
        self.path = [q]         # (time, x, y), newest last, about 1.5 s
        self.first = self.place = q     # where it was at first; where it stands, and since when
        self.person = False     # it has walked

    def add(self, q):
        self.path = (self.path + [q])[-12:]
        if math.dist(q[1:], self.place[1:]) > 0.25:
            self.place = q
        if math.hypot(*self.speed()) > 0.12 and math.dist(self.first[1:], q[1:]) > 0.4:     # patients can be this slow
            self.person = True

    def at(self):
        return self.path[-1][1:]

    def speed(self):            # m/s in x and y, over the last 0.5 s or a bit more
        t, x, y = self.path[-1]
        old = next((q for q in reversed(self.path) if t - q[0] > 0.5), None)
        return ((x - old[1]) / (t - old[0]), (y - old[2]) / (t - old[0])) if old else (0.0, 0.0)

    def stands(self):           # s at the same place
        return self.path[-1][0] - self.place[0]


class Decide(Node):
    def __init__(self):
        super().__init__('decide')
        self.keep = -1 if self.declare_parameter('keep', 'right').value == 'right' else 1      # -1 = right, +1 = left
        self.x = self.y = self.a = 0.0      # where the robot is (odom frame)
        self.back = 0.0                     # m driven backwards since it last drove forwards
        self.told = self.scanned = -math.inf        # when Nav2 last wanted to drive; time of the last lidar picture
        self.behind = []                    # when and where (odom frame) people walked close behind the robot, the last 20 s
        self.lidar = None                   # where the lidar sits on the robot (m ahead, m left, turned): scan() asks TF once. The real one is turned 180 deg
        self.points = np.zeros((0, 2))      # that picture, odom frame
        self.hidden = np.zeros((0, 4))      # what it saw before the mast hid it: x, y, when, and the distance to keep
        self.known, self.gap = np.zeros((0, 2)), np.zeros(0)      # both together, and the distance to keep from each point
        self.cells = {}                     # which 25 cm squares are taken: since when, and seen last
        self.tracks = []
        self.people = []                    # the persons among the tracks, 2 s longer than the lidar sees them
        self.path = None                    # Nav2's route (map frame)
        self.side = 1                       # where it slid last time: 1 = left, -1 = right
        self.limit = math.inf               # m/s, from deliver.py: slow on the last 1.5 m, people stand at the door
        self.asked, self.asked_at = None, 0.0       # the last command for the wheels, and when it came
        self.move = 1                       # the last decision: number in MOVES, 1 = straight on
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, self)
        self.create_subscription(Odometry, 'odom', self.odom, 10)
        self.create_subscription(Path, 'plan', lambda m: setattr(self, 'path', m), 10)
        self.create_subscription(Twist, 'cmd_vel_navigation_unstamped', self.nav, 10)
        self.create_subscription(SpeedLimit, 'speed_limit', lambda m: setattr(self, 'limit', m.speed_limit or math.inf), 10)      # 0 = no limit
        self.create_subscription(LaserScan, 'scan', self.scan, qos_profile_sensor_data)
        self.create_subscription(TwistStamped, 'cmd_vel_unguarded', self.guard, 10)
        self.cmd = self.create_publisher(TwistStamped, 'cmd_vel_give_way', 10)
        self.safe = self.create_publisher(TwistStamped, 'cmd_vel_mux', 10)
        self.things = self.create_publisher(LaserScan, 'scan_things', qos_profile_sensor_data)
        self.say = self.create_publisher(String, 'give_way', 10)
        self.create_timer(0.1, self.step)

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def odom(self, m):
        p, q = m.pose.pose.position, m.pose.pose.orientation
        self.back = max(0.0, self.back - (p.x - self.x) * math.cos(self.a) - (p.y - self.y) * math.sin(self.a))
        self.x, self.y, self.a = p.x, p.y, 2 * math.atan2(q.z, q.w)

    def nav(self, m):
        if abs(m.linear.x) + abs(m.linear.y) + abs(m.angular.z) > 0.03:
            self.told = self.now()

    # ---- find the people ----
    def scan(self, m):
        now, far = self.now(), np.where(np.isfinite(m.ranges), m.ranges, 99.0)
        if self.lidar is None:
            try:
                t = self.tf.lookup_transform('base_footprint', m.header.frame_id, Time()).transform
            except Exception:
                return
            self.lidar = t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)
        lx, ly, turned = self.lidar
        before, after = np.roll(far, 1), np.roll(far, -1)
        far = np.where((far > 12) & (before < 12) & (abs(before - after) < 0.15), (before + after) / 2, far)      # one lost beam does not cut a thing in two
        b = self.a + turned + m.angle_min + m.angle_increment * np.arange(len(far))
        spot = np.stack([self.x + lx * math.cos(self.a) - ly * math.sin(self.a) + far * np.cos(b), self.y + lx * math.sin(self.a) + ly * math.cos(self.a) + far * np.sin(b)], 1)     # where every beam ends
        # what was seen a moment ago, and is now where no beam looks: remember it. NaN = the beam ends on our own mast. Straight behind also inf: the real lidar loses 1 beam in 12
        n = len(self.points)
        old = np.vstack([np.column_stack([self.points, np.full(n, self.scanned), np.minimum(self.gap[:n], GAP_STANDING)]), self.hidden])
        px, py = self.x + lx * math.cos(self.a) - ly * math.sin(self.a), self.y + lx * math.sin(self.a) + ly * math.cos(self.a)
        beam = np.round((np.arctan2(old[:, 1] - py, old[:, 0] - px) - b[0]) % (2 * math.pi) / m.angle_increment).astype(int) % round(2 * math.pi / m.angle_increment)
        blind = np.append(np.isnan(m.ranges) | np.isinf(m.ranges) & (np.cos(b - self.a) < -0.88), True)[np.minimum(beam, len(far))]
        self.hidden = old[blind & (now - old[:, 2] < REMEMBER) & (np.hypot(old[:, 0] - self.x, old[:, 1] - self.y) < 1.0)]
        self.points, self.scanned = spot[far < 12], now
        self.known = np.vstack([self.points, self.hidden[:, :2]])
        self.gap = np.append(np.zeros(len(self.points)), self.hidden[:, 3])
        rear = int(np.argmin(np.cos(b - self.a)))        # start behind us: a lidar turned 180 deg begins and ends straight ahead, and would cut a person there in two
        f, s = np.roll(far, -rear), np.roll(spot, -rear, 0)
        jumps, seen = np.flatnonzero(np.abs(np.diff(f)) > 0.15) + 1, []
        for i, j in zip(jumps, jumps[1:]):        # beams i to j-1 hit one thing, both neighbours further away. The lidar is 15 cm high: a person can be one thing up to 80 cm wide or two legs
            wide = math.dist(s[i], s[j - 1])
            if j - i < 3 or f[i] > 8 or f[i - 1] < f[i] or f[j] < f[j - 1] or not 0.03 < wide < 0.8:
                continue
            at = s[i:j].mean(0)
            if wide < LEG and seen and seen[-1][1] < LEG and math.dist(seen[-1][0], at) < STRIDE:
                seen[-1] = (seen[-1][0] + at) / 2, 9.0      # the second leg
            else:
                seen.append((at, wide))
        for at, _ in seen:
            q = (now, *map(float, at))
            old = min(self.tracks, key=lambda t: math.dist(t.at(), q[1:]), default=None)
            if old and math.dist(old.at(), q[1:]) < 0.45 and old.path[-1][0] < now:
                old.add(q)
            else:
                new = Track(q)
                for p in self.people:             # seen anew where somebody just was: still that person (legs hide each other), who stands there as long as before
                    if math.dist(p.at(), q[1:]) < 0.5:
                        new.person, new.place = True, (p.place[0], *q[1:])
                self.tracks.append(new)
        self.tracks = [t for t in self.tracks if now - t.path[-1][0] < 0.8]
        self.people = [t for t in {*self.people, *self.tracks} if t.person and now - t.path[-1][0] < 2]
        self.behind = [q for q in self.behind if now - q[0] < BEHIND]
        for t in self.tracks:                     # somebody walks close behind us (120 deg wide, the mast hides 50): their next step can be into its shadow
            dx, dy = t.at()[0] - px, t.at()[1] - py
            if t.person and t.stands() < STANDS and math.hypot(dx, dy) < 1.5 and dx * math.cos(self.a) + dy * math.sin(self.a) < -0.5 * math.hypot(dx, dy):
                self.behind.append((now, *t.at()))
        for t in self.tracks:                     # everything of a person's size: who has not moved yet can be one too
            hit = np.hypot(self.known[:, 0] - t.at()[0], self.known[:, 1] - t.at()[1]) < 0.4
            self.gap[hit] = np.maximum(self.gap[hit], GAP_SIZE if not t.person else GAP_WALKING if t.stands() < STANDS else GAP_STANDING)
        # for the route: only what has been at its place for 3 s and is not a waiting person
        square = [tuple(q) for q in np.round(4 * spot).astype(int).tolist()]
        self.cells = {k: v for k, v in self.cells.items() if now - v[1] < 1.0}
        for k, r in zip(square, far):
            if r < 12:
                self.cells.setdefault(k, [now, now])[1] = now
        old = {(i + a, j + b) for (i, j), (since, _) in self.cells.items() if now - since >= STANDS for a in (-1, 0, 1) for b in (-1, 0, 1)}
        waiting = np.zeros(len(far), bool)
        for t in self.tracks:
            if t.person and t.stands() < WAITS:
                waiting |= np.hypot(spot[:, 0] - t.at()[0], spot[:, 1] - t.at()[1]) < 0.4
        m.ranges = [math.inf if r > 12 else float(r) if k in old and not w else math.nan for k, r, w in zip(square, far, waiting)]
        self.things.publish(m)
        # [NOTE] Nav2 can be silent for up to 1 s while it waits for its place on the map, and accel_limit.py goes on with the last command for 0.6 s.
        # So every lidar picture checks that command again. step() ends it after 0.5 s.
        if self.asked and 0.1 < self.now() - self.asked_at < 0.5:
            self.check(deepcopy(self.asked))

    # ---- decide ----
    def route(self):                              # direction of the route 1.5 m ahead (odom frame)
        if self.path is None or not self.path.poses:
            return None
        try:
            t = self.tf.lookup_transform('odom', 'map', Time()).transform
        except Exception:
            return None
        a = 2 * math.atan2(t.rotation.z, t.rotation.w)
        q = np.array([(p.pose.position.x, p.pose.position.y) for p in self.path.poses])
        q = np.stack([t.translation.x + math.cos(a) * q[:, 0] - math.sin(a) * q[:, 1], t.translation.y + math.sin(a) * q[:, 0] + math.cos(a) * q[:, 1]], 1)
        d = np.hypot(q[:, 0] - self.x, q[:, 1] - self.y)
        ahead = np.arange(len(q)) >= d.argmin()
        if d[-1] < 0.5:                           # nearly there: deliver.py lines up now, do not push it away. guard() still keeps the distance
            return None
        k = np.flatnonzero(ahead & (d > 1.5))
        k = k[0] if len(k) else len(q) - 1
        return math.atan2(q[k, 1] - self.y, q[k, 0] - self.x)

    def prices(self, h, people):
        spots, v = np.array([t.at() for t in people]), np.array([t.speed() for t in people])
        then = spots[:, None] + v[:, None] * TIMES[None, :, None]                                   # person, time, x/y
        still = self.points[(np.hypot(*(self.points[:, None] - spots[None]).transpose(2, 0, 1)) > 0.45).all(1)]     # everything but the people
        rel = still - (self.x, self.y)
        wait = self.narrow(rel, h, 0.0) > NARROW > min(self.narrow(rel, h, d) for d in (0.6, 0.9, 1.2, 1.5)) and any(self.comes(t, h) for t in people)
        price, close = [], []
        for k, (turn, speed) in enumerate(MOVES):
            c, s = math.cos(h + turn), math.sin(h + turn)
            along, across = rel[:, 0] * c + rel[:, 1] * s, np.abs(-rel[:, 0] * s + rel[:, 1] * c)
            room = max(0.0, along[(along > 0) & (across < CORNER)].min(initial=9.0) - CORNER - 0.05)       # m free that way
            swing = abs(angle(h + (turn if turn > 2 else 0.0) - self.a)) if speed else 0.0
            way = np.clip(speed * (TIMES - 0.3 - max(0.0, swing - 0.5)), 0.0, room)                 # m driven at each time: it turns at 1 rad/s first
            me = np.stack([self.x + way * c, self.y + way * s], 1)
            gap = np.hypot(*(then - me[None]).transpose(2, 0, 1)) - PERSON - 0.22
            near = np.clip(1 - gap / COMFORT, 0, 1.5) ** 2 * (1 - TIMES / 5)                        # what is far in the future is less certain
            close.append(near.max(1).sum())
            price.append(CLOSE * close[-1] + LATE * (1.2 - way[-1] * math.cos(turn)) + SWING * swing + SIDEWAYS * (1.5 < abs(turn) < 2)
                         + WRONG_SIDE * (turn * self.keep < 0 and speed > 0) + CHANGE * (k != self.move) + 99 * (wait and speed > 0 and abs(turn) < 1))
        if close[0] == close[1] == 0 and not wait:             # nobody comes near, whether we wait or go on
            price[1] = -1.0
        return price

    def narrow(self, rel, h, d):                  # m from the left to the right side, d m ahead of us
        along, across = rel[:, 0] * math.cos(h) + rel[:, 1] * math.sin(h) - d, -rel[:, 0] * math.sin(h) + rel[:, 1] * math.cos(h)
        here = across[abs(along) < 0.25]
        return here[here > 0].min(initial=9.0) - here[here < 0].max(initial=-9.0)

    def comes(self, t, h):                        # somebody ahead of us who walks towards us
        dx, dy, (vx, vy) = t.at()[0] - self.x, t.at()[1] - self.y, t.speed()
        return dx * math.cos(h) + dy * math.sin(h) > 0 and vx * math.cos(h) + vy * math.sin(h) < -0.1

    def step(self):
        now = self.now()
        if self.asked and max(now - self.asked_at, now - self.scanned) > 0.5:      # no new command or no lidar picture any more: stop. Here and not in scan(), so that it also works without lidar
            old, self.asked = self.asked, None
            old.twist = Twist()
            self.safe.publish(old)
        people = [t for t in self.tracks if t.person and t.stands() < 1.0 and math.dist(t.at(), (self.x, self.y)) < 6]
        h = self.route() if people and now - self.told < 0.5 and now - self.scanned < 0.5 else None
        last, self.move = self.move, 1 if h is None else int(np.argmin(self.prices(h, people)))
        turn, speed = MOVES[self.move]
        if self.move != last and h is not None:
            near = min(people, key=lambda t: math.dist(t.at(), (self.x, self.y)))
            self.get_logger().info(f'person at {math.dist(near.at(), (self.x, self.y)):.1f} m, {math.hypot(*near.speed()):.1f} m/s: ' + ('go on' if self.move == 1 else f'{math.degrees(turn):.0f} deg, {speed} m/s' if speed else 'stand still'))
        if self.move == 1:                        # straight on: that is Nav2's job
            self.say.publish(String(data=''))
            return
        m = TwistStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = 'base_footprint'
        if speed:
            way = angle(h + turn - self.a)        # seen from the robot
            err = way if turn > 2 else angle(h - self.a)      # it slides aside and stays parallel to the corridor: turned it would be wider. Only for going back it turns round
            if abs(err) < 0.8:
                m.twist.linear.x, m.twist.linear.y = speed * math.cos(way), speed * math.sin(way)
            m.twist.angular.z = max(-1.0, min(1.0, 2.0 * err))
        self.cmd.publish(m)
        self.say.publish(String(data='Person comes: ' + ('wait' if not speed else 'make way' if abs(turn) > 2 else 'move ' + ('right' if turn < 0 else 'left') if turn else 'slow')))

    # ---- keep the distance ----
    def guard(self, m):                           # every new command
        self.asked, self.asked_at = deepcopy(m), self.now()
        self.check(m)

    def check(self, m):                           # makes a command slower, never faster. Another direction only if the wanted one is blocked: slide()
        if self.now() - self.scanned > 0.5:       # no lidar picture: stand still, do not turn either
            m.twist = Twist()
            self.safe.publish(m)
            return
        vx, vy = m.twist.linear.x, m.twist.linear.y
        if self.back > BACK or self.somebody_behind():
            vx = max(vx, 0.0)
        v = math.hypot(vx, vy)
        if v > 0.01:
            limit = min(self.limit, self.allowed(vx / v, vy / v))      # Nav2 keeps to self.limit itself, step() does not know it
            if limit < 0.05 < v:
                vx, vy = self.slide(math.atan2(vy, vx))
            else:
                vx, vy = vx * min(1.0, limit / v), vy * min(1.0, limit / v)
        m.twist.linear.x, m.twist.linear.y = vx, vy
        beside = np.hypot(self.known[:, 0] - self.x, self.known[:, 1] - self.y).min(initial=9.0)
        if beside < 0.31 or any(t.person and math.dist(t.at(), (self.x, self.y)) < CORNER + 0.25 for t in self.tracks):
            m.twist.angular.z = 0.0               # something is right next to us: the corners (0.28 m from the middle) must not swing into it
        self.safe.publish(m)

    def somebody_behind(self):                    # still behind us, and not beside or ahead because we have turned: there the lidar sees them
        return any(self.now() - t < BEHIND and math.dist((x, y), (self.x, self.y)) < 1.5 and (x - self.x) * math.cos(self.a) + (y - self.y) * math.sin(self.a) < 0 for t, x, y in self.behind)

    def slide(self, way):                         # Nav2 cuts a corner: move along the thing in the way, slowly, in the free direction nearest to the wanted one
        for d in range(15, 91, 15):
            for side in (self.side, -self.side):  # the last side first, else it goes left and right in turn
                a = way + side * math.radians(d)
                if (math.cos(a) >= -0.01 or self.back < BACK and not self.somebody_behind()) and self.allowed(math.cos(a), math.sin(a)) > 0.1:
                    self.side = side
                    return 0.1 * math.cos(a), 0.1 * math.sin(a)
        return 0.0, 0.0

    def allowed(self, ux, uy):                    # fastest speed (m/s) in this direction (seen from the robot) that still stops in time
        if not len(self.known):
            return 9.0
        c, s = math.cos(self.a), math.sin(self.a)
        dx, dy = self.known[:, 0] - self.x, self.known[:, 1] - self.y
        u, w = c * dx + s * dy, -s * dx + c * dy
        free = np.hypot(np.maximum(abs(u) - LENGTH, 0), np.maximum(abs(w) - SIDE, 0))      # m from the outside of the robot
        gap = self.gap
        along, across, far = u * ux + w * uy, abs(-u * uy + w * ux), np.hypot(u, w)
        half = SIDE * abs(ux) + LENGTH * abs(uy)      # half as wide as the robot is in this direction: diagonally the corners stick out
        passing = (gap == GAP_WALKING) & (along > -0.5 * far)       # on every side, only not when we drive away from them
        nearer = np.sign(u) * np.maximum(abs(u) - LENGTH, 0) * ux + np.sign(w) * np.maximum(abs(w) - SIDE, 0) * uy > 0      # beside the rear half too, when we slide towards it
        way = passing | (((along > 0) | nearer) & (across <= half + np.maximum(gap, BESIDE)))      # in the way
        stop = np.maximum(0.0, free - np.maximum(gap, GAP))[way].min(initial=9.0)
        best = math.sqrt((BRAKE * REACT) ** 2 + 2 * BRAKE * stop) - BRAKE * REACT      # v*REACT + v^2/(2*BRAKE) = stop
        return min(best, SLOW) if ((free < TIGHT) & (along > -0.8 * far)).any() else best


if __name__ == '__main__':
    rclpy.init()
    try:
        rclpy.spin(Decide())
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
