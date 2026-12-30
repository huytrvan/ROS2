# nose against driving direction, from the commands sent to the wheels, and what happens at the dock.   nose.py CSV...
import csv,math,sys
q=lambda a,p: sorted(a)[min(len(a)-1,int(p*len(a)))] if a else float('nan')
for f in sys.argv[1:]:
    R=[]
    for r in csv.DictReader(open(f)):
        try: R.append([float(r[k]) for k in ('time_s','sent_x','sent_y','sent_turn','odom_x','odom_y','odom_yaw')])
        except ValueError: pass
    fast=[abs(math.degrees(math.atan2(y,x))) for _,x,y,*_ in R if math.hypot(x,y)>.35]
    turn=[abs(b[3]-a[3]) for a,b in zip(R,R[1:]) if math.hypot(a[1],a[2])>.35]
    X,Y=R[-1][4:6]; last=[r for r in R if r[0]>R[-1][0]-60 and math.dist(r[4:6],(X,Y))<1.0]; k=next((i for i in range(len(last)) if all(math.dist(r[4:6],(X,Y))<1.0 for r in last[i:])),0); last=last[k:]
    swing=lambda A: sum(abs(math.degrees(math.remainder(b[6]-a[6],2*math.pi))) for a,b in zip(A,A[1:]))
    away=[r for r in last if math.dist(r[4:6],(X,Y))>.08]; there=[r for r in last if math.dist(r[4:6],(X,Y))<=.08]
    back=sum(math.hypot(b[4]-a[4],b[5]-a[5]) for a,b in zip(last,last[1:]) if a[1]<-.02 and abs(a[2])<abs(a[1]))
    end=[r[0] for r in last if abs(r[1])+abs(r[2])+abs(r[3])>.02]
    print(f"{f.split('/')[-4] if len(f.split('/'))>3 else ''} {f.split('/')[-2][12:]:7s} fast {len(fast)/max(1,len(R))*100:3.0f}% of time, nose off: middle {q(fast,.5):4.1f}, 90% {q(fast,.9):4.1f}, worst {q(fast,1):4.0f} deg; turn jitter {1000*sum(turn)/max(1,len(turn)):.1f} | last 1 m to the dock: turned {swing(away):.0f} deg on the way, {swing(there):.0f} on the spot, {100*back:.0f} cm backwards, {(end[-1]-last[0][0]) if end else 0:.0f} s")
