import time, math, sys
import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64
from sensor_msgs.msg import JointState
from gz.transport13 import Node as GzNode
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.entity_wrench_pb2 import EntityWrench
from gz.msgs10.entity_pb2 import Entity
from gz.msgs10.clock_pb2 import Clock
rclpy.init(); rn = Node('tq'); st = {'lift': None}
rn.create_subscription(JointState, '/joint_states', lambda m: st.__setitem__('lift', m.position[m.name.index('lift_carriage_joint')]) if 'lift_carriage_joint' in m.name else None, 10)
lp = rn.create_publisher(Float64, '/lift_goal', 10)
g = GzNode()
def onp(m):
    for p in m.pose:
        if p.name == 'rmitbot':
            o = p.orientation; st['pitch'] = math.degrees(math.asin(max(-1, min(1, 2*(o.w*o.y - o.z*o.x)))))
g.subscribe(Pose_V, '/world/empty/pose/info', onp); g.subscribe(Clock, '/clock', lambda m: st.__setitem__('t', m.sim.sec + m.sim.nsec*1e-9))
wp = g.advertise('/world/empty/wrench/persistent', EntityWrench); cp = g.advertise('/world/empty/wrench/clear', Entity)
def spin(dt):
    t0 = st['t']
    while st['t'] - t0 < dt: rclpy.spin_once(rn, timeout_sec=0.01)
while 'pitch' not in st or st['lift'] is None or 't' not in st: rclpy.spin_once(rn, timeout_sec=0.05)
q = float(sys.argv[2])
while abs(st['lift'] - q) > 0.003: lp.publish(Float64(data=q)); spin(0.5)
spin(1.0)
link, kind = sys.argv[1].split(':')
def ent():
    e = Entity(); e.name = 'rmitbot::' + link; e.type = Entity.LINK; return e
v = 1.0
while v < 80:
    cp.publish(ent()); w = EntityWrench(); w.entity.CopyFrom(ent())
    if kind == 'torque': w.wrench.torque.y = v      # +y torque = nose down = tip forward
    else: w.wrench.force.x = v                       # +x force
    wp.publish(w); spin(0.4)
    if abs(st['pitch']) > 2: print('%s %s lift %.2f: tips at %.1f (pitch %.1f deg)' % (link, kind, q, v, st['pitch'])); break
    v += 0.5
    if int(v) == v and int(v) % 5 == 0: print("  at", v, "pitch %.3f" % st["pitch"], flush=True)
cp.publish(ent())
