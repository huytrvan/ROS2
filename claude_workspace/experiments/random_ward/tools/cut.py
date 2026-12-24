import cv2,csv,sys,numpy as np
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k=sys.argv[1]; ts=[float(a) for a in sys.argv[2:]]
T=[float(r['t']) for r in csv.DictReader(open(S+k+'/track.csv'))][-1]; c=cv2.VideoCapture(S+k+'/film.mp4'); n=int(c.get(7)); L=[]
for t in ts:
    c.set(1,int(max(0,min(n-1,n-1-(T-t)*5)))); ok,f=c.read(); cv2.putText(f,'%d'%t,(20,120),0,2.5,(255,255,255),5); L.append(cv2.resize(f,None,fx=.34,fy=.34))
cv2.imwrite(S+'fr.png',np.vstack([np.hstack(L[i:i+3]) for i in range(0,len(L),3)]))
