# Lens of a webcam when the printed sheet was not flat: the shape of the sheet is calculated too. Needs pictures of one sheet that lay still while the camera moved. 2 Jan 2027, python3 calib_real_shape.py FOLDER [numbers of pictures that show another sheet]
import cv2,glob,numpy as np,os,math,sys
D=sys.argv[1]+'/'; O=np.zeros((48,3),np.float32); O[:,:2]=np.mgrid[0:8,0:6].T.reshape(-1,2)*.025; Q={}; FL=cv2.CALIB_FIX_K3; S=(640,480)
for f in sorted(glob.glob(D+'*.png')):
    ok,c=cv2.findChessboardCornersSB(cv2.imread(f,0),(8,6),flags=cv2.CALIB_CB_NORMALIZE_IMAGE|cv2.CALIB_CB_EXHAUSTIVE|cv2.CALIB_CB_ACCURACY)
    if ok: Q[int(f[-6:-4])]=c.reshape(-1,1,2).astype(np.float32)
table=[n for n in Q if str(n) not in sys.argv[2:]]
def flat(ns): return cv2.calibrateCamera([O]*len(ns),[Q[n] for n in ns],S,None,None,flags=FL)
def ro(q,K0=None,d0=None):
    r=cv2.calibrateCameraRO([O]*len(q),q,S,7,K0,d0,flags=FL|(cv2.CALIB_USE_INTRINSIC_GUESS if K0 is not None else 0)); return r[0],r[1],r[2],r[5].reshape(-1,3).astype(np.float32)
def err(q,B,K,d):
    _,r,t=cv2.solvePnP(O,q,K,d); r,t=cv2.solvePnPRefineLM(B,q,K,d,r,t); return float(np.sqrt(((cv2.projectPoints(B,r,t,K,d)[0]-q)**2).sum(2).mean()))
e,K,d,_,_=flat(table); print(f'flat sheet assumed: {len(table)} pictures, error {e:.2f}, fx {K[0,0]:.1f} fy {K[1,1]:.1f} cx {K[0,2]:.1f} cy {K[1,2]:.1f}')
q={n:Q[n] for n in table}; use=list(table)
for it in range(8):                       # which way round was the sheet counted? then the shape again
    e,K,d,B=ro([q[n] for n in use],K,d); ch=0
    for n in table:
        a,b=err(q[n],B,K,d),err(q[n][::-1].copy(),B,K,d)
        if b<a-.01: q[n]=q[n][::-1].copy(); ch+=1
    E={n:err(q[n],B,K,d) for n in table}; new=[n for n in table if E[n]<max(.3,2.5*np.median(list(E.values())))]
    if not ch and new==use: break
    use=new
z=B[:,2]-np.c_[B[:,:2],np.ones(48)]@np.linalg.lstsq(np.c_[B[:,:2],np.ones(48)],B[:,2],rcond=None)[0]
print(f'real shape of the sheet: {len(use)} pictures, left out {sorted(set(table)-set(use))}, error {e:.2f}, fx {K[0,0]:.1f} fy {K[1,1]:.1f} cx {K[0,2]:.1f} cy {K[1,2]:.1f}, d {np.round(d.ravel()[:4],3)}'); print('height of the sheet in mm (not flat by):\n',np.round(z.reshape(6,8)*1000,1))
rng=np.random.default_rng(2); b=[]; idx=rng.permutation(use)
for k in range(5):
    tr=[n for i,n in enumerate(idx) if i%5!=k]; e2,K2,d2,B2=ro([q[n] for n in tr],K.copy(),d.copy()); b.append((K2[0,0],K2[1,1],K2[0,2],K2[1,2],np.mean([err(q[n],B2,K2,d2) for n in idx[k::5]])))
b=np.array(b); print('without a fifth each time: fx fy cx cy, error on unseen\n',np.round(b,2)); print('uncertainty (x2, like the script):',np.round(b.std(0)[:4]*2,1)); np.savez(D+'../lens.npz',K=K,d=d,B=B)
