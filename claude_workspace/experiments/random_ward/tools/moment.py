# moment.py RUN T0 T1 STEP: what give_way.py saw around a moment
import pickle,bisect,math,csv,rclpy,sys; sys.path.insert(0,'.'); import give_way
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k,a,b,st=sys.argv[1],*map(float,sys.argv[2:5])
ev,true=pickle.load(open(S+k+'/rec.pkl','rb')); R=[(float(r['t']),float(r['x']),float(r['y']),float(r['to_person'])) for r in csv.DictReader(open(S+k+'/track.csv'))]
o=min((sum(math.dist(R[i][1:3],true[min(len(true)-1,bisect.bisect(true,(R[i][0]+q,)))][1:3]) for i in range(0,len(R),40)),q) for q in [x*.25 for x in range(-120,400)])[1]
rclpy.init(); n=give_way.GiveWay(); t=[0.]; n.now=lambda: t[0]; last=0; cmd=None
class Pb:
    def publish(self,m): pass
n.things=Pb()
for e in ev:
    s=e[0]-o
    if s<a-15 or s>b: continue
    t[0]=e[0]
    if e[1]=='wheels': n.odom(e[2])
    if e[1]=='cmd': cmd=e[2].twist
    if e[1]=='scan':
        n.scan(e[2])
        if s>a and s-last>st:
            last=s; c,q=math.cos(n.a),math.sin(n.a); u=math.atan2(cmd.linear.y,cmd.linear.x)
            tr=[('%.2f m %+.0f deg'%(math.dist(z.at(),(n.x,n.y)),math.degrees(give_way.angle(math.atan2(z.at()[1]-n.y,z.at()[0]-n.x)-n.a))),'P' if z.person else 'thing','%.1f m/s'%math.hypot(*z.speed()),'stands %.1f'%z.stands()) for z in n.tracks if math.dist(z.at(),(n.x,n.y))<1.5]
            near=min(((math.hypot(max(abs(c*(x-n.x)+q*(y-n.y))-.195,0),max(abs(-q*(x-n.x)+c*(y-n.y))-.205,0)),math.degrees(math.atan2(-q*(x-n.x)+c*(y-n.y),c*(x-n.x)+q*(y-n.y)))) for x,y in n.points))
            print('%.1f true person %.2f | lidar nearest %.2f m at %+.0f deg | cmd %.2f %.2f %.2f allowed %.2f | %s'%(s,min(R,key=lambda r:abs(r[0]-s))[3],*near,cmd.linear.x,cmd.linear.y,cmd.angular.z,n.allowed(math.cos(u),math.sin(u)),tr))
