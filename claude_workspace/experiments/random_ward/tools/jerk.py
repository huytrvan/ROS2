# push and jerk from a recording: 1) what the wheels are told, 2) what the wheels really do (odometry), smoothed over 0.1 s
import pickle,sys,math,numpy as np
for f in sys.argv[1:]:
    ev,_=pickle.load(open(f,'rb')); n=f.split('/')[-2]
    for name,k in (('told','cmd'),('wheels','joints')):
        L=[]
        for t,c,m in ev:
            if c!=k or t<=0: continue
            s=(m.header.stamp.sec+m.header.stamp.nanosec/1e9) or t
            if k=='cmd': w=m.twist; L.append((s,w.linear.x,w.linear.y,w.angular.z)); continue
            d=dict(zip(m.name,m.velocity)); q=[d.get(x+'_wheel_joint') for x in ('front_left','front_right','rear_left','rear_right')]
            if None in q: continue
            fl,fr,rl,rr=[.0485*v/4 for v in q]; L.append((s,fl+fr+rl+rr,-fl+fr+rl-rr,(-fl+fr-rl+rr)/.2805))
        A=np.array(L)
        if len(A)<50: print(n,name,'too few',len(A)); continue
        A=A[np.concatenate([[True],np.diff(A[:,0])>1e-4])]; g=np.arange(A[0,0],A[-1,0],.02); x,y,w=[np.interp(g,A[:,0],A[:,i]) for i in (1,2,3)]
        h=2 if k=='cmd' else 5; box=lambda q:np.convolve(q,np.ones(h)/h,'same'); x,y=box(x),box(y)
        ax,ay=np.gradient(x,.02)-w*y,np.gradient(y,.02)+w*x; a=np.hypot(ax,ay); j=np.hypot(np.gradient(box(ax),.02),np.gradient(box(ay),.02)); a,j=a[20:-20],j[20:-20]
        print('%-6s %s: push max %.2f, over 0.5: %.1f%% of the driving time; jerk max %.0f, 99%% %.1f, 95%% %.1f m/s3'%(n,name,a.max(),100*(a[a>.02]>.505).mean(),j.max(),np.percentile(j,99),np.percentile(j,95)))
