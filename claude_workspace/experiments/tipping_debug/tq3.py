import time, math, sys
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.entity_wrench_pb2 import EntityWrench
from gz.msgs10.entity_pb2 import Entity
from gz.msgs10.clock_pb2 import Clock
st = {}; g = GzNode()
def onp(m):
    for p in m.pose:
        if p.name == 'rmitbot':
            o = p.orientation; st['pitch'] = math.degrees(math.asin(max(-1, min(1, 2*(o.w*o.y - o.z*o.x)))))
g.subscribe(Pose_V, '/world/empty/pose/info', onp); g.subscribe(Clock, '/clock', lambda m: st.__setitem__('t', m.sim.sec + m.sim.nsec*1e-9))
wp = g.advertise('/world/empty/wrench/persistent', EntityWrench); cp = g.advertise('/world/empty/wrench/clear', Entity)
while 'pitch' not in st or 't' not in st: time.sleep(0.05)
def spin(dt):
    t0 = st['t']
    while st['t'] - t0 < dt: time.sleep(0.005)
spin(2.0); print('start pitch %.3f' % st['pitch'])
def ent():
    e = Entity(); e.name = 'rmitbot::base_footprint'; e.type = Entity.LINK; return e
v = 1.0
while v < 60:
    w = EntityWrench(); w.entity.CopyFrom(ent()); w.wrench.torque.y = (1.0 if v == 1.0 else 0.5); wp.publish(w); spin(0.4)
    if abs(st['pitch']) > 2: print('increment-only ramp, torque: tips at %.1f N m (pitch %.1f)' % (v, st['pitch'])); break
    v += 0.5
