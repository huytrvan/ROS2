# plays a recording to AMCL and compares its place with the true one.   replay.py REC.pkl MAP_DIR PARAMS.yaml FASTER
import rclpy, sys, pickle, math, time, subprocess, bisect, yaml, numpy as np
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
from rosgraph_msgs.msg import Clock
from nav_msgs.msg import OccupancyGrid
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage
from geometry_msgs.msg import TransformStamped, PoseWithCovarianceStamped
from lifecycle_msgs.srv import ChangeState
from rclpy.time import Time
rec,mapdir,par,fast=sys.argv[1:5]; fast=float(fast); ev,true=pickle.load(open(rec,'rb')); ev=[e for e in ev if e[0]>0]; ev.sort(key=lambda e:e[0])
import os
if os.environ.get('WORSE'):                # like a real robot: 3% too long forward, 5% slip sideways, 4% wrong turns, gyro drift 0.002 rad/s (7 deg a minute)
    q=None; X=Y=H=0.
    for t,k,m in ev:
        if k!='odom': continue
        tr=m.transform; c=(t,tr.translation.x,tr.translation.y,2*math.atan2(tr.rotation.z,tr.rotation.w))
        if q:
            dx,dy,da=c[1]-q[1],c[2]-q[2],(c[3]-q[3]+math.pi)%(2*math.pi)-math.pi; f,l=dx*math.cos(q[3])+dy*math.sin(q[3]),-dx*math.sin(q[3])+dy*math.cos(q[3]); f*=1.03; l*=1.05
            X+=f*math.cos(H)-l*math.sin(H); Y+=f*math.sin(H)+l*math.cos(H); H+=1.04*da+.002*(t-q[0])*(abs(f)+abs(l)+abs(da)>1e-5)
        q=c; tr.translation.x,tr.translation.y=X,Y; tr.rotation.z,tr.rotation.w=math.sin(H/2),math.cos(H/2)
SLAM=os.environ.get('SLAM_MAP')          # a map from map_drive.py: slam_toolbox on the saved map instead of AMCL
p=subprocess.Popen(['ros2','run','slam_toolbox','localization_slam_toolbox_node','--ros-args','--params-file',par,'-p','mode:=localization','-p','map_file_name:='+SLAM,'-p','map_start_pose:='+os.environ.get('START0','[0.0, 0.0, 0.0]')] if SLAM else ['ros2','run','nav2_amcl','amcl','--ros-args','--params-file',par],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
rclpy.init(); n=Node('replay'); L=QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL)
clk=n.create_publisher(Clock,'/clock',10); mp=n.create_publisher(OccupancyGrid,'map',L); sp=n.create_publisher(LaserScan,'scan',qos_profile_sensor_data); tp=n.create_publisher(TFMessage,'/tf',100); ts=n.create_publisher(TFMessage,'/tf_static',L); ip=n.create_publisher(PoseWithCovarianceStamped,'initialpose',1)
res=[]; 
def tfcb(m):
    for t in m.transforms:
        if t.header.frame_id=='map': res.append((now[0],t.transform))
n.create_subscription(TFMessage,'/tf',tfcb,100); now=[0]
y=yaml.safe_load(open(mapdir+'/ward_map.yaml')); f=open(mapdir+'/ward_map.pgm','rb'); f.readline(); w,h=map(int,f.readline().split()); f.readline(); g=np.frombuffer(f.read(),np.uint8).reshape(h,w)[::-1]
o=OccupancyGrid(); o.header.frame_id='map'; o.info.resolution=float(y['resolution']); o.info.width=w; o.info.height=h; o.info.origin.position.x,o.info.origin.position.y=y['origin'][:2]; o.info.origin.orientation.w=1.0; o.data=[int(v) for v in np.where(g==0,100,0).ravel()]; mp.publish(o)
def clock(t): c=Clock(); c.clock.sec=int(t); c.clock.nanosec=int((t%1)*1e9); clk.publish(c)
s=TransformStamped(); scan0=next(e[2] for e in ev if e[1]=='scan'); s.header.frame_id='base_footprint'; s.child_frame_id=scan0.header.frame_id; s.transform.translation.x=.12; s.transform.translation.z=.15; s.transform.rotation.w=1.0; ts.publish(TFMessage(transforms=[s]))
c=n.create_client(ChangeState,'/slam_toolbox/change_state' if SLAM else '/amcl/change_state'); c.wait_for_service(20)
def spin(t):
    e=time.time()+t
    while time.time()<e: rclpy.spin_once(n,timeout_sec=.005)
for i in (1,3): r=ChangeState.Request(); r.transition.id=i; f=c.call_async(r); rclpy.spin_until_future_complete(n,f,timeout_sec=10)
t0=ev[0][0]; W=time.time(); sent=False; odo=[]
for t,k,m in ev:
    while time.time()<W+(t-t0)/fast: rclpy.spin_once(n,timeout_sec=.001)
    now[0]=t; clock(t)
    if k=='odom': tp.publish(TFMessage(transforms=[m])); q=m.transform; odo.append((t,q.translation.x,q.translation.y,2*math.atan2(q.rotation.z,q.rotation.w)))
    elif k=='scan': sp.publish(m)
    if not sent and t-t0>1.5: a=PoseWithCovarianceStamped(); a.header.frame_id='map'; a.header.stamp=m.header.stamp; a.pose.pose.orientation.w=1.0; a.pose.covariance[0]=a.pose.covariance[7]=.05; ip.publish(a); sent=True
import os; os.killpg(p.pid,9)
tt=[v[0] for v in true]; E=[]; F=[]; rt=[r[0] for r in res]
for t,x,y_,a in odo:
    i=bisect.bisect(rt,t)-1
    if i<0 or t-t0<3: continue
    q=res[i][1]; th=2*math.atan2(q.rotation.z,q.rotation.w); X=q.translation.x+x*math.cos(th)-y_*math.sin(th); Y=q.translation.y+x*math.sin(th)+y_*math.cos(th); b=true[min(len(true)-1,bisect.bisect(tt,t))]
    if math.hypot(b[1],b[2])<.01 and abs(b[3])<.01: continue          # before it drives
    F.append((t-t0,b[1],b[2],(X-b[1])*100,(Y-b[2])*100,math.degrees((th+a-b[3]+math.pi)%(2*math.pi)-math.pi)))
    E.append((math.hypot(X-b[1],Y-b[2])*100,abs(math.degrees((th+a-b[3]+math.pi)%(2*math.pi)-math.pi))))
if SLAM and os.path.exists(SLAM+'.align'):  # the map may be turned or shifted a little as a whole; map_drive.py measured that from the map itself, not from this drive
    import json; tx,ty,ta=json.load(open(SLAM+'.align')); G=np.array(F); M=G[:,1:3]+G[:,3:5]/100; c_,s_=math.cos(ta),math.sin(ta); X=c_*M[:,0]-s_*M[:,1]+tx-G[:,1]; Y=s_*M[:,0]+c_*M[:,1]+ty-G[:,2]; E=list(zip(np.hypot(X,Y)*100,np.abs(G[:,5]+math.degrees(ta))))
E=np.array(E); print(f'{par.split("/")[-1][:-5]:28s} {rec.split("/")[-1][:-4]:4s} n {len(E):4d}  mean {E[:,0].mean():4.1f} cm  95% {np.percentile(E[:,0],95):4.1f}  max {E[:,0].max():4.1f}   heading mean {E[:,1].mean():.1f} max {E[:,1].max():.1f} deg',flush=True); os._exit(0)
if os.environ.get('SHOW'): print('\n'.join(f'   {q[0]:4.0f} s at ({q[1]:5.1f},{q[2]:5.1f}): off ({q[3]:+.0f}, {q[4]:+.0f}) cm, {q[5]:+.1f} deg' for q in F[::int(os.environ['SHOW'])]))
