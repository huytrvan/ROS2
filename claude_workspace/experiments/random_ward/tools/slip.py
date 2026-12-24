import pickle,csv,math,sys,numpy as np
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k=sys.argv[1]
ev,_=pickle.load(open(S+k+'/rec.pkl','rb'))
R=np.array([[float(r[q]) for q in('t','x','y','heading')] for r in csv.DictReader(open(S+k+'/track.csv'))]); R[:,3]=np.unwrap(R[:,3])
W=np.array([(e[0],e[2].twist.twist.linear.x,e[2].twist.twist.linear.y,e[2].twist.twist.angular.z) for e in ev if e[1]=='wheels'])
E=np.array([(e[0],2*math.atan2(e[2].transform.rotation.z,e[2].transform.rotation.w)) for e in ev if e[1]=='odom']); E[:,1]=np.unwrap(E[:,1])
o=min((np.std(np.interp(R[::20,0]+q,E[:,0],E[:,1])-R[::20,3]),q) for q in np.arange(-10,60,.1))[1]
f=lambda A,t,c: np.interp(t,A[:,0],A[:,c]); L=[]
for a in np.arange(R[0,0],R[-1,0]-2,1.0):
    h=f(R,a,3); dx,dy=f(R,a+2,1)-f(R,a,1),f(R,a+2,2)-f(R,a,2); T=np.arange(a,a+2,.02)+o; w=f(W,T,3); th=np.cumsum(w)*.02+h; vx,vy=f(W,T,1),f(W,T,2)
    L.append((math.hypot(dx-(np.cos(th)*vx-np.sin(th)*vy).sum()*.02,dy-(np.sin(th)*vx+np.cos(th)*vy).sum()*.02),a,f(R,a+1,1),f(R,a+1,2),math.hypot(dx,dy)))
L=np.array(L); m=(abs(L[:,2]-2.5)<1)&(abs(L[:,3]-4.2)<1.1)&(L[:,4]>.05); d=(L[:,4]>.05)&~m
print(k,'on the patch area: %d windows, wheels wrong mean %.1f max %.1f cm; elsewhere mean %.1f max %.1f cm'%(m.sum(),100*L[m,0].mean(),100*L[m,0].max(),100*L[d,0].mean(),100*L[d,0].max()))
