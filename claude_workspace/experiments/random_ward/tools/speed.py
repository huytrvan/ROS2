# how fast, how much sideways, and at which angle to the walls does it drive? From a recording: true places, only while it moves
import pickle,sys,math,numpy as np
for f in sys.argv[1:]:
    ev,tr=pickle.load(open(f,'rb')); T=np.array(tr); T=T[np.concatenate([[True],np.diff(T[:,0])>0])]; g=np.arange(T[0,0],T[-1,0],.5); x,y=[np.interp(g,T[:,0],T[:,i]) for i in (1,2)]; a=np.interp(g,T[:,0],np.unwrap(T[:,3]))
    dx,dy=np.diff(x),np.diff(y); v=np.hypot(dx,dy)/.5; h=a[:-1]; m=v>.03; crab=np.degrees(np.abs((np.arctan2(dy,dx)-h+np.pi)%(2*np.pi)-np.pi)); wall=np.degrees(np.abs((h+np.pi/4)%(np.pi/2)-np.pi/4)); far=m&((y[:-1]>3.3))
    print(f.split('/')[-1],'corridors: %.0f m in %.0f s = %.2f m/s, median %.2f, faster than 0.4: %.0f%% of the time; angle between nose and movement: median %.0f deg; nose against the walls: median %.0f deg'%(v[far].sum()*.5,far.sum()*.5,v[far].mean(),np.median(v[far]),100*(v[far]>.4).mean(),np.median(crab[far]),np.median(wall[far])))
