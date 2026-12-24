#!/usr/bin/env python3
# People and the robot, only with lidar and odometry, no camera. Three jobs:
# 1. Make way: somebody walks towards the robot and would pass too close. It turns 45 degrees to the side where people keep in this
#    country, moves over, stands still until they are past, then Nav2 drives on. Commands go to twist_mux (cmd_vel_give_way), above Nav2.
# 2. Keep the distance: every command for the wheels, whoever sent it, goes through guard():
#    twist_mux -> cmd_vel_unguarded -> guard() -> cmd_vel_mux -> accel_limit.py -> cmd_vel. If this program dies, the robot stops.
# 3. No detours because of people: /scan_things = /scan without them, for Nav2's route (global_costmap). The local_costmap still sees everybody.
# Use: give_way.py --ros-args -p keep:=right      right: Vietnam, Canada, USA, most of Europe. left: Australia, UK, Japan, Singapore
import math
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import Twist, TwistStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

# the robot
LIDAR_X = 0.12          # m, the lidar sits this far in front of the middle
LENGTH, SIDE = 0.195, 0.205     # m, half its length and width
CORNER = 0.27           # m from the middle to a corner
# who is a person?
SEE = 8.0               # m, look for people up to here, as far as the route map looks
WALK = 0.3              # m/s, faster than this = walks
CREEP = 0.12            # m/s, a patient can be this slow: a person too ...
STEP = 0.4              # m, ... if it also came this far since it was first seen. The edge of a door post seems to move a little too while the robot turns
STANDS = 3.0            # s at the same place = stands. Also: anything new must be there this long before the route goes around it
PASS = 0.7              # m beside a standing person: enough for the robot (0.41 m), the route bends round them
BLOCKS = 15.0           # s to wait for them when the gap is narrower. Then the route may take another way. Not earlier: a detour takes longer
# make way
REACT_AT = 4.5          # m, from here on
SOON = 5.0              # s, if they would reach the robot within this time
MISS = 0.75             # m, and would pass closer than this (middle to middle), else just drive on
TOO_LATE = 1.2          # m, closer than this: do not start to turn any more, only stand still
TILT = math.radians(45)
SPEED = 0.35            # m/s while moving over
AIR = 0.12              # m to leave to the wall
ENOUGH = 0.35           # m to move over at least, else the other side is better
LONGEST = 12.0          # s, then drive on
BOTH = 1.5              # m of free width: enough for the robot at the side and a person beside it. Narrower: the robot leaves, not the person
RETREAT = 3.0           # m, look this far back for such a place
# keep the distance
BRAKE = 0.4             # m/s^2, a bit less than accel_limit.py allows (0.5)
REACT = 0.2             # s until the brakes work: one lidar turn and the programs
GAP = 0.08              # m, never closer to a thing in the way
HURRY = 2.0             # s, they are here sooner than that (somebody runs): stand still, they find their way round us
OFF = 0.3               # m, a person this far to one side: never cross in front of them
TIGHT, SLOW = 0.15, 0.2 # m, m/s: anything this close, also beside the robot = slow
BACK = 0.15             # m, never further backwards: the lidar cannot see behind the robot, only the floor it has just driven over is surely free
GAP_WALKING = 0.35      # m, never drive closer to a person who walks, on any side
GAP_STANDING = 0.15     # m, to one who stands, or to anything of that size: creep past, else both wait for ever


def angle(a):
    return math.atan2(math.sin(a), math.cos(a))


class Track:                    # one thing the size of a person, as long as the lidar sees it
    def __init__(self, q):
        self.path = [q]         # (time, x, y), newest last, about 1.5 s
        self.first = q
        self.place = q          # where it stands, and since when
        self.person = False     # it has walked

    def add(self, q):
        self.path = (self.path + [q])[-12:]
        if math.dist(q[1:], self.place[1:]) > 0.25:
            self.place = q
        if math.hypot(*self.speed()) > CREEP and math.dist(self.first[1:], q[1:]) > STEP:
            self.person = True

    def at(self):
        return self.path[-1][1:]

    def speed(self):            # m/s in x and y, over the last 0.5 s or a bit more
        t, x, y = self.path[-1]
        old = next((q for q in reversed(self.path) if t - q[0] > 0.5), None)
        return ((x - old[1]) / (t - old[0]), (y - old[2]) / (t - old[0])) if old else (0.0, 0.0)

    def stands(self):           # s at the same place
        return self.path[-1][0] - self.place[0]


class GiveWay(Node):
    def __init__(self):
        super().__init__('give_way')
        self.keep = -1 if self.declare_parameter('keep', 'right').value == 'right' else 1      # -1 = right, +1 = left
        self.x = self.y = self.a = 0.0      # where the robot is (odom frame)
        self.vx = self.vy = 0.0             # and how fast it moves in that frame
        self.back = 0.0                     # m driven backwards since it last drove forwards
        self.told = -math.inf               # when Nav2 last wanted to drive
        self.scanned = -math.inf            # time of the last lidar picture
        self.points = []                    # that picture, odom frame
        self.cells = {}                     # which 25 cm squares are taken: since when, and seen last
        self.tracks = []
        self.job = None                     # the person we make way for, and how
        self.create_subscription(Odometry, 'odom', self.odom, 10)
        self.create_subscription(Twist, 'cmd_vel_navigation_unstamped', self.nav, 10)
        self.create_subscription(LaserScan, 'scan', self.scan, qos_profile_sensor_data)
        self.create_subscription(TwistStamped, 'cmd_vel_unguarded', self.guard, 10)
        self.cmd = self.create_publisher(TwistStamped, 'cmd_vel_give_way', 10)
        self.safe = self.create_publisher(TwistStamped, 'cmd_vel_mux', 10)
        self.things = self.create_publisher(LaserScan, 'scan_things', qos_profile_sensor_data)
        self.say = self.create_publisher(String, 'give_way', 10)
        self.create_timer(0.05, self.step)

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def odom(self, m):
        p, q, v = m.pose.pose.position, m.pose.pose.orientation, m.twist.twist.linear
        ahead = (p.x - self.x) * math.cos(self.a) + (p.y - self.y) * math.sin(self.a)
        self.back = max(0.0, self.back - ahead)
        self.x, self.y, self.a = p.x, p.y, 2 * math.atan2(q.z, q.w)
        self.vx, self.vy = v.x * math.cos(self.a) - v.y * math.sin(self.a), v.x * math.sin(self.a) + v.y * math.cos(self.a)

    def nav(self, m):
        if abs(m.linear.x) + abs(m.linear.y) > 0.03:
            self.told = self.now()

    # ---- find the people ----
    def scan(self, m):
        now, c, s = self.now(), math.cos(self.a), math.sin(self.a)
        far = [r if math.isfinite(r) else 99.0 for r in m.ranges]
        spot = []                                 # where every beam ends (odom frame)
        for i, r in enumerate(far):
            b = m.angle_min + i * m.angle_increment
            u, v = LIDAR_X + r * math.cos(b), r * math.sin(b)
            spot.append((self.x + c * u - s * v, self.y + s * u + c * v))
        self.points = [q for q, r in zip(spot, far) if r < 12]
        self.scanned = now
        jumps = [i for i in range(1, len(far)) if abs(far[i] - far[i - 1]) > 0.15]
        for i, j in zip(jumps, jumps[1:]):        # beams i to j-1 hit one thing. A person: 10 to 80 cm wide, both neighbours further away
            if j - i < 3 or far[i] > SEE or far[i - 1] < far[i] or far[j] < far[j - 1] or not 0.1 < math.dist(spot[i], spot[j - 1]) < 0.8:
                continue
            q = (now, sum(p[0] for p in spot[i:j]) / (j - i), sum(p[1] for p in spot[i:j]) / (j - i))
            old = min(self.tracks, key=lambda t: math.dist(t.at(), q[1:]), default=None)
            if old and math.dist(old.at(), q[1:]) < 0.45 and old.path[-1][0] < now:
                old.add(q)
            else:
                self.tracks.append(Track(q))
        self.tracks = [t for t in self.tracks if now - t.path[-1][0] < 0.8]
        # for the route: leave out whatever could be a person, until it has stood still for long enough
        # [NOTE] Not only for what looks like a person: squeezed between a bed and a counter they look like a part of these, and the route took a long detour
        self.cells = {k: v for k, v in self.cells.items() if now - v[1] < 1.0}
        for x, y in self.points:
            self.cells.setdefault((round(4 * x), round(4 * y)), [now, now])[1] = now
        old = {(i + a, j + b) for (i, j), (since, _) in self.cells.items() if now - since >= STANDS for a in (-1, 0, 1) for b in (-1, 0, 1)}
        waits = [t.at() for t in self.tracks if t.person and t.stands() < BLOCKS and self.gap_beside(t) < PASS]
        m.ranges = [r if r > 12 or (round(4 * q[0]), round(4 * q[1])) in old and not any(math.dist(q, p) < 0.45 for p in waits) else math.nan for q, r in zip(spot, far)]
        m.ranges = [math.inf if r > 12 else r for r in m.ranges]
        self.things.publish(m)

    def gap_beside(self, t):                      # m free next to this person, on the better side, seen from the robot
        (px, py), best = t.at(), 0.0
        h = math.atan2(py - self.y, px - self.x)
        for side in (1, -1):
            lat = [side * (-(x - px) * math.sin(h) + (y - py) * math.cos(h)) for x, y in self.points
                   if abs((x - px) * math.cos(h) + (y - py) * math.sin(h)) < 0.5 and math.dist((x, y), (px, py)) > 0.4]
            best = max(best, min([d for d in lat if d > 0], default=2.0) - 0.25)
        return best

    # ---- keep the distance ----
    def guard(self, m):                           # makes a command slower, never faster and never another direction
        vx, vy = m.twist.linear.x, m.twist.linear.y
        if self.back > BACK:
            vx = m.twist.linear.x = max(vx, 0.0)
        v = math.hypot(vx, vy)
        if v > 0.01:
            limit = self.allowed(vx / v, vy / v) if self.now() - self.scanned < 0.5 else 0.0
            k = min(1.0, limit / v)
            m.twist.linear.x, m.twist.linear.y = vx * k, vy * k
        beside = min([math.dist(q, (self.x, self.y)) for q in self.points], default=9.0)
        if beside < CORNER + 0.02 or any(t.person and math.dist(t.at(), (self.x, self.y)) < CORNER + 0.25 for t in self.tracks):
            m.twist.angular.z = 0.0               # something or somebody is right next to us: the corners must not swing into it
        self.safe.publish(m)

    def allowed(self, ux, uy):                    # fastest speed (m/s) in this direction (seen from the robot) that still stops in time
        c, s = math.cos(self.a), math.sin(self.a)
        people = [(t.at(), GAP_WALKING if t.person and t.stands() < STANDS else GAP_STANDING) for t in self.tracks]      # everything of a person's size: who has not moved yet can be one too
        best = 9.0
        half = SIDE * abs(ux) + LENGTH * abs(uy) + 0.055      # half as wide as the robot is in this direction: diagonally the corners stick out
        for x, y in self.points:
            u, w = c * (x - self.x) + s * (y - self.y), -s * (x - self.x) + c * (y - self.y)
            free = math.hypot(max(abs(u) - LENGTH, 0), max(abs(w) - SIDE, 0))      # m from the outside of the robot
            if free > 1.2:
                continue
            along, across = u * ux + w * uy, abs(-u * uy + w * ux)
            if free < TIGHT and along > -0.8 * math.hypot(u, w):                   # everywhere but right behind us
                best = min(best, SLOW)
            gap = max([g for q, g in people if math.dist((x, y), q) < 0.4], default=0.0)
            passing = gap == GAP_WALKING and along > -0.5 * math.hypot(u, w)       # on every side, only not when we drive away from them
            if not passing and (along <= 0 or across > half + gap):                # not in the way
                continue
            stop = max(0.0, free - max(gap, GAP))
            best = min(best, math.sqrt((BRAKE * REACT) ** 2 + 2 * BRAKE * stop) - BRAKE * REACT)      # v*REACT + v^2/(2*BRAKE) = stop
        return best

    # ---- make way ----
    def coming(self, t):                          # will they walk into the robot soon?
        vx, vy = t.speed()
        v = math.hypot(vx, vy)
        dx, dy = t.at()[0] - self.x, t.at()[1] - self.y
        d = math.hypot(dx, dy)
        if not t.person or v < WALK or t.stands() > 1.0 or d > REACT_AT or abs(angle(math.atan2(dy, dx) - self.a)) > 1.4 or -(vx * dx + vy * dy) < 0.7 * v * d:
            return False
        rx, ry = vx - self.vx, vy - self.vy       # their speed seen from the robot
        meet = -(dx * rx + dy * ry) / (rx * rx + ry * ry)
        return 0 < meet < SOON and math.hypot(dx + meet * rx, dy + meet * ry) < MISS

    def room(self, h, side, who):                 # how far can the robot move over to this side?
        lat = [side * (-(x - self.x) * math.sin(h) + (y - self.y) * math.cos(h)) for x, y in self.points
               if -0.2 < (x - self.x) * math.cos(h) + (y - self.y) * math.sin(h) < 1.1 and math.dist((x, y), who.at()) > 0.6]
        return min([d for d in lat if d > 0.1], default=2.0) - CORNER - AIR

    def start(self, who, now):
        vx, vy = who.speed()
        h = math.atan2(-vy, -vx)                  # along the corridor: against the way they walk
        near, usual, other = math.dist(who.at(), (self.x, self.y)), self.room(h, self.keep, who), self.room(h, -self.keep, who)
        lat = -(who.at()[0] - self.x) * math.sin(h) + (who.at()[1] - self.y) * math.cos(h)      # m they are to the left of the robot already
        first = self.keep if abs(lat) < OFF else -1 if lat > 0 else 1      # away from them. Straight ahead: the side people use here
        free = {self.keep: usual, -self.keep: other}
        side = 0 if near < max(TOO_LATE, HURRY * math.hypot(vx, vy)) else first if free[first] >= ENOUGH else -first if abs(lat) < OFF and free[-first] >= ENOUGH else 0      # 0: too late or too narrow, just stand still
        far = min(0.7, free.get(side, 0.0))
        out = self.way_out(h) if max(usual, other) < ENOUGH and near > TOO_LATE else 0.0      # it is narrow here: they must not have to wait for us
        self.job = dict(who=who, h=h, side=side, far=far, start=now, x=self.x, y=self.y, there=side == 0, out=out, left=False)
        self.get_logger().info(f'person at {near:.1f} m, {math.hypot(vx, vy):.1f} m/s: ' + (f'narrow, back out {out:.2f} m' if out else f'{"right" if side < 0 else "left"}, {far:.2f} m' if side else 'stand still'))

    def way_out(self, h):                         # m back to the nearest place that is wide enough for both, 0 = none, or it is wide enough here
        still = [q for q in self.points if not any(t.person and math.dist(q, t.at()) < 0.45 for t in self.tracks)]      # people are no walls
        for k in range(int(RETREAT / 0.25) + 1):
            x, y = self.x - 0.25 * k * math.cos(h), self.y - 0.25 * k * math.sin(h)
            lat = [-(p - x) * math.sin(h) + (q - y) * math.cos(h) for p, q in still if abs((p - x) * math.cos(h) + (q - y) * math.sin(h)) < 0.4]
            left, right = min([d for d in lat if d > 0], default=2.0), min([-d for d in lat if d <= 0], default=2.0)
            if min(left, right) < CORNER:
                return 0.0                        # closed
            if left + right > BOTH:
                return 0.25 * k
        return 0.0

    def comes(self, t):                           # walks more or less towards us
        (vx, vy), dx, dy = t.speed(), t.at()[0] - self.x, t.at()[1] - self.y
        v, d = math.hypot(vx, vy), math.hypot(dx, dy)
        return v > WALK and d < 4 and -(vx * dx + vy * dy) > 0.5 * v * d

    def leave(self, now):                         # out of the narrow place, nose first: behind the robot the lidar sees nothing
        j = self.job
        back = j['h'] + math.pi
        lat = [-(x - self.x) * math.sin(back) + (y - self.y) * math.cos(back) for x, y in self.points if -0.2 < (x - self.x) * math.cos(back) + (y - self.y) * math.sin(back) < 0.8]
        left, right = min([d for d in lat if d > 0], default=0.8), min([-d for d in lat if d <= 0], default=0.8)
        err = angle(back + max(-0.4, min(0.4, min(left, 0.8) - min(right, 0.8))) - self.a)      # keep to the middle of the gap
        gone = -(self.x - j['x']) * math.cos(j['h']) - (self.y - j['y']) * math.sin(j['h'])
        if gone >= j['out'] or now - j['start'] > LONGEST:
            usual, other = self.room(back, -self.keep, j['who']), self.room(back, self.keep, j['who'])      # seen from the way back, left and right are swapped
            side = self.keep if usual >= min(ENOUGH, other) else -self.keep
            j.update(out=0.0, left=True, busy=now, start=now, x=self.x, y=self.y, side=side, far=max(0.0, min(0.7, max(usual, other) if side != self.keep else usual)), there=False)
        return (SPEED + 0.1 if abs(err) < 0.5 else 0.0), max(-1.0, min(1.0, 2.0 * err))

    def step(self):
        now = self.now()
        if self.job is None:
            who = next((t for t in self.tracks if self.coming(t)), None)
            if who is None or now - self.told > 0.5:      # nobody, or the robot is not on its way anyway
                self.say.publish(String(data=''))
                return
            self.start(who, now)
        j = self.job
        seen, x, y = j['who'].path[-1]
        ahead = (x - self.x) * math.cos(j['h']) + (y - self.y) * math.sin(j['h'])
        done = ('past' if ahead < -0.1 else 'out of sight' if now - seen > 1.0 else 'they stand still' if j['who'].stands() > 2.0
                else 'too long' if now - j['start'] > LONGEST else '')
        if j['left']:                             # who that was, the lidar lost while we left: wait until nobody comes towards us any more
            looks = abs(angle(j['h'] + math.pi - j['side'] * TILT - self.a)) < 0.3      # sideways: straight behind it the lidar is blind
            if not (j['there'] and looks) or any(self.comes(t) for t in self.tracks):
                j['busy'] = now
            done = 'they are past' if now - j['busy'] > 3.0 else 'too long' if now - j['start'] > 2 * LONGEST else ''
        if done and not j['out']:
            self.get_logger().info(f'{done}, {now - j["start"]:.1f} s')
            self.job = None
            return
        v = turn = 0.0
        if j['out']:
            v, turn = self.leave(now)
        elif j['side']:
            err = angle(j['h'] + j['side'] * TILT - self.a) if not j['left'] else angle(j['h'] + math.pi - j['side'] * TILT - self.a)      # after leaving it still looks away from them
            turn = max(-1.0, min(1.0, 2.0 * err)) if abs(err) > 0.05 else 0.0
            over = j['side'] * (-(self.x - j['x']) * math.sin(j['h']) + (self.y - j['y']) * math.cos(j['h']))
            j['there'] = j['there'] or over >= j['far'] - 0.05 or now - j['start'] > 4.0
            v = 0.0 if j['there'] or abs(err) > 0.9 else SPEED
        m = TwistStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = 'base_footprint'
        m.twist.linear.x, m.twist.angular.z = v, turn
        self.cmd.publish(m)
        self.say.publish(String(data='Narrow: make way for person' if j['out'] else 'Person comes: wait' if j['there'] else 'Person comes: move ' + ('right' if j['side'] < 0 else 'left')))


if __name__ == '__main__':
    rclpy.init()
    try:
        rclpy.spin(GiveWay())
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
