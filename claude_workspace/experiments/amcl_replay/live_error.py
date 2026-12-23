# wrong place: odometry (wheels + IMU) against map matching, at the same simulated moment as Gazebo's true pose
import rclpy, threading, time, math, sys, bisect
from rclpy.time import Time
from tf2_ros import Buffer, TransformListener
from gz.transport13 import Node
from gz.msgs10.pose_v_pb2 import Pose_V
rclpy.init(); n=rclpy.create_node('err'); tf=Buffer(); TransformListener(tf,n); threading.Thread(target=rclpy.spin,args=(n,),daemon=True).start()
true=[]
def cb(m):
    for p in m.pose:
        if p.name=='rmitbot': true.append((m.header.stamp.sec+m.header.stamp.nsec/1e9,p.position.x,p.position.y,2*math.atan2(p.orientation.z,p.orientation.w)))
g=Node(); g.subscribe(Pose_V,'/world/ward/pose/info',cb); e=time.time()+float(sys.argv[1]); last=0
def at(frame,k):
    try: q=tf.lookup_transform(frame,'base_footprint',Time())
    except Exception: return '   -      -  '
    t=q.header.stamp.sec+q.header.stamp.nanosec/1e9
    if frame=='map':                                   # map->odom is stamped ahead: take odom's own time
        q=None
        try: t=tf.lookup_transform('odom','base_footprint',Time()).header.stamp; q=tf.lookup_transform('map','base_footprint',Time.from_msg(t)); t=t.sec+t.nanosec/1e9
        except Exception: return '   -      -  '
    b=min(true[-400:],key=lambda v:abs(v[0]-t)); x,y=q.transform.translation.x,q.transform.translation.y; a=2*math.atan2(q.transform.rotation.z,q.transform.rotation.w)
    return f'{math.hypot(x-b[1],y-b[2])*100:5.1f} cm {math.degrees((a-b[3]+math.pi)%(2*math.pi)-math.pi):6.1f} deg'
while time.time()<e:
    time.sleep(2)
    if true: b=true[-1]; print(f'{b[0]:6.1f} s at {b[1]:6.2f} {b[2]:6.2f} {math.degrees(b[3]):6.0f} | odom {at("odom",0)} | map {at("map",0)}',flush=True)
import os; os._exit(0)
