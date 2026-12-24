# replay.py RUN GIVE_WAY_DIR T0 T1: what stays in /scan_things between the robot and 6 m ahead of (x,y), track time
import sys,pickle,math,csv,bisect
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k,d,a,b=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]); sys.path.insert(0,d)
import rclpy, give_way
from nav_msgs.msg import Odometry
ev,true=pickle.load(open(S+k+'/rec.pkl','rb'))
R=[(float(r['t']),float(r['x']),float(r['y'])) for r in csv.DictReader(open(S+k+'/track.csv'))]
# offset track time -> sim time: same path
best=min((sum(math.dist(R[i][1:],true[min(len(true)-1,bisect.bisect(true,(R[i][0]+o,)))][1:3]) for i in range(0,len(R),40)),o) for o in [x*.5 for x in range(-60,200)]); o=best[1]; print('offset',best)
rclpy.init(); n=give_way.GiveWay(); t=[0.]; n.now=lambda: t[0]; out=[]
n.things.publish=lambda m: out.append(m) if hasattr(n.things,'x') else None
class P: 
    def publish(self,m): out.append(m)
n.things=P(); last=-9
i0=bisect.bisect_left([e[0] for e in ev],a+o-15)
for e in ev[i0:]:
    if e[0]>b+o: break
    t[0]=e[0]
    if e[1]=='wheels': n.odom(e[2])
    if e[1]=='scan':
        raw=[r for r in e[2].ranges]; pts=None; n.scan(e[2]); m=out[-1]
        if e[0]-last>.5 and e[0]>a+o:
            last=e[0]; tr=true[min(len(true)-1,bisect.bisect(true,(e[0],)))]
            def w(r,i):
                q=m.angle_min+i*m.angle_increment; u,v=.12+r*math.cos(q),r*math.sin(q); return tr[1]+u*math.cos(tr[3])-v*math.sin(tr[3]),tr[2]+u*math.sin(tr[3])+v*math.cos(tr[3])
            T=[(round(math.dist(q.at(),(n.x,n.y)),1),round(math.hypot(*q.speed()),1),q.person,round(q.stands(),1)) for q in n.tracks if math.dist(q.at(),(n.x,n.y))<7]
            raws=[w(r,i) for i,r in enumerate(raw) if r<7]; left=[w(r,i) for i,r in enumerate(m.ranges) if r==r and r<7]
            f=lambda L: sorted({(round(x,1),round(y,1)) for x,y in L if 8.2<x<11.2 and 8.5<y<9.95})
            print('%.1f robot (%.1f %.1f %.0f) tracks %s | raw %s | LEFT %s'%(e[0]-o,tr[1],tr[2],tr[3]*57.3,T,f(raws),f(left)))
