# Beams without an answer, and an error only along the corridor. Uses the room and the lidar of through.py. Needs numpy, about 30 s
import re,sys,numpy as np,math,time
src=open(__file__.replace('drops.py', 'through.py'),encoding='utf8').read().split("row('nothing changed',0,0)")[0]; exec(src)
def share(R,x,y,a,ignore):
    u=((x+np.outer(np.cos(A+a),Q))/r).astype(int).clip(0,W-1); v=((y+np.outer(np.sin(A+a),Q))/r).astype(int).clip(0,H-1); b=g[v,u]; E=np.where(b.any(1),Q[b.argmax(1)],np.inf); k=np.isfinite(R)
    return (R[k]>E[k]+.3).mean() if ignore else (np.where(k,R,12.)>E+.3).mean()
def run(name,n,drop,dx,ignore,N=200):
    F=[]
    while len(F)<N:
        if len(F)%10==0: w=world(n)
        x,y,a=rng.uniform(2,23),rng.uniform(6.2,7.6),rng.uniform(-3,3)
        if w[int(y/r)-6:int(y/r)+7,int(x/r)-6:int(x/r)+7].any(): w=world(n); continue
        R=scan(w,x,y,a); R[rng.random(360)<drop]=np.inf; F.append(share(R,x+dx*rng.choice([-1,1]),y,a,ignore))
    F=np.array(F); print(f'{name:58s} middle {np.median(F):.2f}  5% {np.quantile(F,.05):.2f}  95% {np.quantile(F,.95):.2f}  over 0.15: {np.mean(F>.15):.0%}')
run('right place, 8% of beams lost, lost = 12 m',30,.08,0,False); run('right place, 8% lost, lost beams left out',30,.08,0,True); run('right place, 20% lost, lost = 12 m',30,.2,0,False)
for d in (.3,1,2,4): run(f'{d} m along the corridor, lost beams left out',30,.08,d,True)
