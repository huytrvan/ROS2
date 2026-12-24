import cv2,sys,numpy as np
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k=sys.argv[1]; c=cv2.VideoCapture(S+k+'/film.mp4'); n=int(c.get(7)); N=12; L=[]
for i in range(N):
    c.set(1,int((i+.5)*n/N)); ok,f=c.read(); L.append(cv2.resize(f,None,fx=.33,fy=.33))
cv2.imwrite(S+'sheet.png',np.vstack([np.hstack(L[j:j+3]) for j in range(0,N,3)])); print(n,c.get(5),f.shape)
