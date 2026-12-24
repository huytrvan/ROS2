"""Compare a SLAM map with the true tutorial_room map after lining them up (for a map that starts elsewhere).  python3 compare_aligned.py /full/path/room_map.yaml   24 Dec 2026"""
import os,sys,yaml,numpy as np
from PIL import Image
from scipy.spatial import cKDTree
def cells(p):
    m=yaml.safe_load(open(p)); im=np.array(Image.open(p.rsplit('/',1)[0]+'/'+m['image'])) if '/' in p else np.array(Image.open(m['image']))
    r=m['resolution']; j,i=np.where((255-im.astype(float))/255>.65); return np.c_[m['origin'][0]+(i+.5)*r, m['origin'][1]+(im.shape[0]-j-.5)*r]
os.chdir(os.path.dirname(os.path.abspath(__file__))); T=cells('tutorial_room_map.yaml'); S=cells(sys.argv[1]); kt=cKDTree(T); best=None
for k in range(4):
  for dx in (-.6,0,.6):
    for dy in (-.6,0,.6):
      a=k*np.pi/2; R=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]); P=S@R.T; t=(T.max(0)+T.min(0))/2-(P.max(0)+P.min(0))/2+[dx,dy]; P=P+t; A=R
      for _ in range(60):
        d,i=kt.query(P); w=d<=max(np.quantile(d,.85),.05); p,q=P[w],T[i[w]]; U,_,V=np.linalg.svd((p-p.mean(0)).T@(q-q.mean(0))); Q=(U@V).T
        if np.linalg.det(Q)<0: V[-1]*=-1; Q=(U@V).T
        P=(P-p.mean(0))@Q.T+q.mean(0); A=Q@A
      d,_=kt.query(P); s=np.mean(np.minimum(d,1))
      if best is None or s<best[0]: best=(s,d,P,A)
s,d,P,A=best; c,_=cKDTree(P).query(T)
print('turned %.1f deg; wall error median %.1f cm, 95%% %.1f cm, max %.1f cm; true wall found within 10 cm: %.0f%%'%(np.degrees(np.arctan2(A[1,0],A[0,0])),np.median(d)*100,np.quantile(d,.95)*100,d.max()*100,(c<=.1).mean()*100))
