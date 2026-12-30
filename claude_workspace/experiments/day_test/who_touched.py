"""who_touched.py BAG: robot, lidar and the person at the dock during the last docking"""
import sys, math, rosbag2_py, numpy as np
from rclpy.serialization import deserialize_message as de
from rosidl_runtime_py.utilities import get_message
r=rosbag2_py.SequentialReader(); r.open(rosbag2_py.StorageOptions(uri=sys.argv[1],storage_id=''),rosbag2_py.ConverterOptions('',''))
ty={t.name:t.type for t in r.get_all_topics_and_types()}; od=[];cm=[];sc=[];st=[];un=[]
while r.has_next():
    n,d,t=r.read_next(); t/=1e9
    if n=='/mecanum_drive_controller/odometry': m=de(d,get_message(ty[n])); p=m.pose.pose; od.append((t,p.position.x,p.position.y,2*math.atan2(p.orientation.z,p.orientation.w)))
    elif n in('/rmitbot_controller/cmd_vel','/cmd_vel_unguarded'): m=de(d,get_message(ty[n])).twist; (cm if 'rmit' in n else un).append((t,m.linear.x,m.linear.y,m.angular.z))
    elif n=='/scan': sc.append((t,de(d,get_message(ty[n]))))
    elif n=='/delivery_step': st.append((t,de(d,get_message(ty[n])).data))
for q in st: print(f'{q[0]-od[0][0]:.1f}',q[1])
ret=[t for t,s in st if s=='Return'][-1]; end=od[-1][0]
near=lambda L,t:min(L,key=lambda q:abs(q[0]-t))
t=ret; last=None
app=[t for t,s in st if s.startswith('Approach') and t>ret]; t=(app or [ret])[-1]
while t<min(end,(app or [ret])[-1]+40):
    o,c,u,(ts,m)=near(od,t),near(cm,t),near(un,t),near(sc,t)
    a=np.array([m.angle_min+i*m.angle_increment for i in range(len(m.ranges))]); R=np.array(m.ranges); rel=np.degrees(np.remainder(a+math.pi,2*math.pi)-math.pi); back=np.abs(rel)>100; ok=back&np.isfinite(R)&(R>.2)&(R<1.3)
    w=[f'{rel[i]:.0f}:{R[i]:.2f}' for i in np.flatnonzero(ok)][::4]
    print(f'{t-ret:5.1f} odom {o[1]:.2f} {o[2]:.2f} {math.degrees(o[3]):4.0f} | wanted {u[1]:+.2f} {u[2]:+.2f} {u[3]:+.2f} | sent {c[1]:+.2f} {c[2]:+.2f} {c[3]:+.2f} | rear', *w[:9]); t+=.4
