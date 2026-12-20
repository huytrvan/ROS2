import time, math, sys
from gz.transport13 import Node
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.entity_wrench_pb2 import EntityWrench
from gz.msgs10.entity_pb2 import Entity
from gz.msgs10.clock_pb2 import Clock
n = Node(); st = {}
def onp(m):
    for p in m.pose:
        if p.name == 'cal': st['p'] = (p.position.x, p.position.z, p.orientation.y, p.orientation.w)
def onc(m): st['t'] = m.sim.sec + m.sim.nsec * 1e-9
n.subscribe(Pose_V, '/world/empty/pose/info', onp); n.subscribe(Clock, '/clock', onc)
wp = n.advertise('/world/empty/wrench/persistent', EntityWrench); cp = n.advertise('/world/empty/wrench/clear', Entity)
time.sleep(2)
def ent():
    e = Entity(); e.name = sys.argv[1]; e.type = Entity.LINK; return e
def push(fx):
    w = EntityWrench(); w.entity.CopyFrom(ent()); w.wrench.torque.y = fx; wp.publish(w)
def wait(dt):
    t0 = st['t']
    while st['t'] - t0 < dt: time.sleep(0.005)
def show(tag):
    x, z, qy, qw = st['p']; print(tag, 't=%.3f x=%.4f z=%.4f pitch=%.2f deg' % (st['t'], x, z, math.degrees(2*math.atan2(qy, qw))))
show('start')
push(0.1); t0 = st['t']; wait(1.0); show('A: one persistent 2 N, 1 s (expect pitch 28.6 for 0.1 N m)')
cp.publish(ent()); time.sleep(0.05); push(2.0); wait(1.0); show('B: clear + 2 N again, 1 s more')
push(2.0); wait(1.0); show('C: a second 2 N without clear (accumulates if x grows faster)')
cp.publish(ent()); wait(0.5); show('D: cleared')
