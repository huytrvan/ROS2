# Does "share of lidar beams that end within 15 cm of a mapped wall" tell a changed ward from a lost robot? Pure calculation, ideal lidar.
import numpy as np, math
rng=np.random.default_rng(3); r=.05; W,H=int(26/r),int(17/r)
def walls():
    g=np.zeros((H,W),bool)
    def box(x1,y1,x2,y2): g[int(y1/r):int(y2/r)+1,int(x1/r):int(x2/r)+1]=1
    for b in ((0,0,25.9,.1),(0,16.8,25.9,16.9),(0,0,.1,16.9),(25.8,0,25.9,16.9)): box(*b)
    for y in (5.5,8.2):                                  # corridor 2.6 m, doors every 4 m
        x=0
        while x<25: box(x,y,min(x+2.9,25.9),y+.1); x+=4
    for x in range(4,25,4): box(x,0,x+.1,5.5); box(x,8.2,x+.1,16.9)
    return g,box
g,_=walls()
def dist(g):                                             # is a wall within 15 cm
    d=np.zeros_like(g); k=3
    for i in range(-k,k+1):
        for j in range(-k,k+1):
            if i*i+j*j<=k*k: d|=np.roll(np.roll(g,i,0),j,1)
    return d
near=dist(g); Q=np.arange(.15,12,.025); A=np.linspace(-math.pi,math.pi,360,endpoint=False)
def scan(w,x,y,a):
    u=((x+np.outer(np.cos(A+a),Q))/r).astype(int).clip(0,W-1); v=((y+np.outer(np.sin(A+a),Q))/r).astype(int).clip(0,H-1); b=w[v,u]; i=b.argmax(1); return np.where(b.any(1),Q[i]+rng.normal(0,.01,360),np.inf)
def fit(R,x,y,a):      # share of beams that go more than 30 cm THROUGH a mapped wall
    u=((x+np.outer(np.cos(A+a),Q))/r).astype(int).clip(0,W-1); v=((y+np.outer(np.sin(A+a),Q))/r).astype(int).clip(0,H-1); b=g[v,u]; E=np.where(b.any(1),Q[b.argmax(1)],np.inf); R=np.where(np.isfinite(R),R,12.)
    return (R>E+.3).mean()
def world(n):                                            # n new things in the corridor and rooms, 0.4 to 2 m
    w=g.copy()
    for _ in range(n):
        s,t=rng.uniform(.4,1.0),rng.uniform(.4,2.0); x,y=rng.uniform(.3,23),rng.choice([rng.uniform(5.7,7.4),rng.uniform(.3,14)]); w[int(y/r):int((y+s)/r),int(x/r):int((x+t)/r)]=1
    return w
def row(name,n,off,turn=0):
    F=[]
    while len(F)<300:
        w=world(n) if len(F)%10==0 else w
        x,y,a=rng.uniform(1,24),rng.uniform(6.2,7.6),rng.uniform(-3,3)
        if w[int(y/r)-6:int(y/r)+7,int(x/r)-6:int(x/r)+7].any(): continue
        b=rng.uniform(-3,3); F.append(fit(scan(w,x,y,a),x+off*math.cos(b),y+off*math.sin(b),a+math.radians(turn)*rng.choice([-1,1])))
    F=np.array(F); print(f'{name:46s} middle {np.median(F):.2f}   lowest 5% {np.quantile(F,.05):.2f}   highest 5% {np.quantile(F,.95):.2f}')
row('nothing changed',0,0); row('10 new things',10,0); row('30 new things',30,0); row('60 new things',60,0)
row('nothing changed, 0.3 m lost',0,.3); row('30 things, 0.3 m lost',30,.3); row('nothing changed, 1 m lost',0,1); row('30 things, 1 m lost',30,1); row('nothing changed, 10 deg turned',0,0,10)

g0=g.copy()
def rebuilt(name,cut):
    global g
    F=[]
    for _ in range(300):
        w=g0.copy(); cut(w); x,y,a=rng.uniform(6,16),rng.uniform(6.2,7.6),0.; F.append(fit(scan(w,x,y,a),x,y,a))
    F=np.array(F); print(f'{name:46s} middle {np.median(F):.2f}   lowest 5% {np.quantile(F,.05):.2f}   highest 5% {np.quantile(F,.95):.2f}')
def c1(w): w[int(5.4/r):int(5.7/r),int(8/r):int(14/r)]=0
rebuilt('6 m of corridor wall gone, robot right',c1)
def c2(w): w[int(5.4/r):int(5.7/r),int(8.1/r):int(9.1/r)]=0
rebuilt('one mapped door-size piece open, robot right',c2)
