# makes the map slam_toolbox needs (OUT.posegraph + OUT.data) without Gazebo: a robot drives once round the ward, its lidar picture is worked out from the drawn map.   map_drive.py MAP_DIR OUT SLAM.yaml
# On the real robot this is: drive the route once with the Xbox pad, then save the map in RViz (SlamToolboxPlugin, "Serialize Map").
import rclpy,sys,math,time,subprocess,yaml,numpy as np
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data, QoSProfile, DurabilityPolicy
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage
from nav_msgs.msg import OccupancyGrid
from geometry_msgs.msg import TransformStamped
from lifecycle_msgs.srv import ChangeState
from slam_toolbox.srv import SerializePoseGraph
from rclpy.time import Time
d,out,par=sys.argv[1:4]; import os; STEP=float(os.environ.get('STEP','.1'))      # rad between two pictures while turning
WAY=[(0,0),(-1,1.4),(-1,4.4),(5.2,4.4),(5.2,9.7),(17.9,9.7),(17.9,4.4),(5.2,4.4),(-4.1,4.4),(-4.1,9.7),(5.2,9.7),(5.2,4.4),(-1,4.4),(-1,1.4),(0,0)]
y=yaml.safe_load(open(d+'/ward_map.yaml')); f=open(d+'/ward_map.pgm','rb'); f.readline(); w,h=map(int,f.readline().split()); f.readline(); g=np.frombuffer(f.read(),np.uint8).reshape(h,w)[::-1]<100; r=float(y['resolution']); ox,oy=y['origin'][:2]
A=np.linspace(-2.618,2.618,301); Q=np.arange(.15,12,.02); rng=np.random.default_rng(1)
def look(x,yy,a):                          # ranges: the first black cell along every beam
    px=x+.12*math.cos(a)+np.outer(np.cos(A+a),Q); py=yy+.12*math.sin(a)+np.outer(np.sin(A+a),Q); u=((px-ox)/r).astype(int); v=((py-oy)/r).astype(int); q=(u>=0)&(u<w)&(v>=0)&(v<h); b=np.zeros_like(q); b[q]=g[v[q],u[q]]
    i=b.argmax(1); R=np.where(b.any(1),Q[i]+rng.normal(0,.01,len(A)),np.inf); return R.astype(np.float32)
for x_ in ('.posegraph','.data'): os.path.exists(out+x_) and os.remove(out+x_)      # a map saved over an old one could not be loaded again (F49)
p=subprocess.Popen(['ros2','run','slam_toolbox','async_slam_toolbox_node','--ros-args','--params-file',par],stdout=open(out+'.log','w'),stderr=subprocess.STDOUT,start_new_session=True)
rclpy.init(); n=Node('map_drive'); clk=n.create_publisher(Clock,'/clock',10); sp=n.create_publisher(LaserScan,'scan',qos_profile_sensor_data); tp=n.create_publisher(TFMessage,'/tf',100); ts=n.create_publisher(TFMessage,'/tf_static',QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
s=TransformStamped(); s.header.frame_id='base_footprint'; s.child_frame_id='laser_link'; s.transform.translation.x=.12; s.transform.translation.z=.15; s.transform.rotation.w=1.0; ts.publish(TFMessage(transforms=[s]))
c=n.create_client(ChangeState,'/slam_toolbox/change_state'); print('slam node:',c.wait_for_service(20),flush=True)
for i in (1,3): q=ChangeState.Request(); q.transition.id=i; f=c.call_async(q); rclpy.spin_until_future_complete(n,f,timeout_sec=10)
t=100.; x,yy=WAY[0]; a=math.atan2(WAY[1][1],WAY[1][0]); _=0      # it starts facing the first way: a turn on the spot at the very start bends the whole map by 2 deg
corr=[None]      # corr: what slam_toolbox adds to the perfect wheels = how bent the map gets
grid=[None]; n.create_subscription(OccupancyGrid,'map',lambda m: grid.__setitem__(0,m),QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL))
n.create_subscription(TFMessage,'/tf',lambda m:[corr.__setitem__(0,q.transform) for q in m.transforms if q.header.frame_id=='map'],100)
W=bool(os.environ.get('WORSE')); O=[x,yy,a]; was=[x,yy,a]      # O: what the wheels and the gyro say. WORSE=1: 3% too long, 5% slip sideways, 4% wrong turns, gyro drift 0.002 rad/s
def wheels():
    dx,dy,da=x-was[0],yy-was[1],(a-was[2]+math.pi)%(2*math.pi)-math.pi; f_,l_=dx*math.cos(was[2])+dy*math.sin(was[2]),-dx*math.sin(was[2])+dy*math.cos(was[2]); was[:]=[x,yy,a]
    if W: f_*=1.03; l_*=1.05; da=1.04*da+.002*.4
    O[0]+=f_*math.cos(O[2])-l_*math.sin(O[2]); O[1]+=f_*math.sin(O[2])+l_*math.cos(O[2]); O[2]+=da
def send():
    global t
    wheels()
    for k in range(4):
        t+=.1; m=TransformStamped(); m.header.stamp=Time(seconds=t).to_msg(); m.header.frame_id='odom'; m.child_frame_id='base_footprint'; m.transform.translation.x,m.transform.translation.y=O[0],O[1]; m.transform.rotation.z,m.transform.rotation.w=math.sin(O[2]/2),math.cos(O[2]/2)
        clk.publish(Clock(clock=m.header.stamp)); tp.publish(TFMessage(transforms=[m]))
        if k==2: l=LaserScan(); l.header.stamp=m.header.stamp; l.header.frame_id='laser_link'; l.angle_min,l.angle_max,l.angle_increment=-2.618,2.618,5.236/300; l.range_min,l.range_max=.15,12.; l.ranges=look(x,yy,a).tolist(); sp.publish(l)
        rclpy.spin_once(n,timeout_sec=.012)
for _ in range(5): send()
for q in WAY[1:]:
    b=math.atan2(q[1]-yy,q[0]-x); e=(b-a+math.pi)%(2*math.pi)-math.pi
    for _ in range(int(abs(e)/STEP)): a+=STEP*(1 if e>0 else -1); send()
    a=b
    while math.hypot(q[0]-x,q[1]-yy)>.2: x+=.2*math.cos(a); yy+=.2*math.sin(a); send()
    x,yy=q; k=corr[0]; print(f'   at ({x:5.1f},{yy:5.1f}) map bent by ({k.translation.x*100:+.0f}, {k.translation.y*100:+.0f}) cm, {math.degrees(2*math.atan2(k.rotation.z,k.rotation.w)):+.2f} deg' if k else '   no correction yet',flush=True)
b=0.
for _ in range(int(abs(a)/STEP)): a+=-STEP if a>0 else STEP; send()
send(); time.sleep(2); z=n.create_client(SerializePoseGraph,'/slam_toolbox/serialize_map'); z.wait_for_service(10); q=SerializePoseGraph.Request(); q.filename=out; f=z.call_async(q); rclpy.spin_until_future_complete(n,f,timeout_sec=30); print('saved:',f.result(),flush=True)
# Load what was just saved and take the picture (.pgm for Nav2) from THAT. It proves that the file can be loaded, and the picture taken while mapping was turned by 2 deg against the loaded map (F49)
import os,signal; os.killpg(p.pid,9); time.sleep(1); grid[0]=None
p=subprocess.Popen(['ros2','run','slam_toolbox','localization_slam_toolbox_node','--ros-args','--params-file',par,'-p','mode:=localization','-p','map_file_name:='+out,'-p','map_start_pose:=[0.0, 0.0, 0.0]'],stdout=open(out+'.log','a'),stderr=subprocess.STDOUT,start_new_session=True)
time.sleep(2); c.wait_for_service(20)
for i in (1,3): q=ChangeState.Request(); q.transition.id=i; f=c.call_async(q); rclpy.spin_until_future_complete(n,f,timeout_sec=20); print('load' if i==1 else 'start','again:',f.result() and f.result().success,flush=True)
e=time.time()+25
while time.time()<e and grid[0] is None: send()
m=grid[0]; W,H=m.info.width,m.info.height; M=np.array(m.data,np.int8).reshape(H,W); rr=m.info.resolution; mx,my=m.info.origin.position.x,m.info.origin.position.y
img=np.full((H,W),205,np.uint8); img[M==0]=254; img[M>=65]=0; open(out+'.pgm','wb').write(f'P5\n{W} {H}\n255\n'.encode()+img[::-1].tobytes()); open(out+'.yaml','w').write(f'image: {out}.pgm\nmode: trinary\nresolution: {rr}\norigin: [{mx}, {my}, 0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n')
# how is this map turned and shifted against the true ward? (the goals of the test are true places, the robot needs them on its own map)
import cv2, json
D=cv2.distanceTransform((~g).astype(np.uint8),cv2.DIST_L2,5)*r; v,u=np.nonzero(M>=65); px,py=mx+(u+.5)*rr,my+(v+.5)*rr
def cost(q):                               # map -> true
    c_,s_=math.cos(q[2]),math.sin(q[2]); X,Y=c_*px-s_*py+q[0],s_*px+c_*py+q[1]; uu=((X-ox)/r).astype(int); vv=((Y-oy)/r).astype(int); k=(uu>=0)&(uu<w)&(vv>=0)&(vv<h); d_=np.full(len(px),.3); d_[k]=np.minimum(.3,D[vv[k],uu[k]]); return d_.mean()
q=[0.,0.,0.]; fun=cost(q)                   # step by step to the best fit: big steps first, then smaller ones
for z in (.1,.05,.02,.01,.005,.002):
    better=True
    while better:
        better=False
        for k,z_ in ((0,z),(0,-z),(1,z),(1,-z),(2,z/5),(2,-z/5)):
            q_=list(q); q_[k]+=z_; f_=cost(q_)
            if f_<fun: q,fun,better=q_,f_,True
json.dump(q,open(out+'.align','w')); print(f'map -> true: ({q[0]*100:+.0f}, {q[1]*100:+.0f}) cm, {math.degrees(q[2]):+.1f} deg, walls on average {fun*100:.1f} cm off',flush=True)
import os; os.killpg(p.pid,9)
