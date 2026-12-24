# contact sheet of every meeting with a person closer than 1 m while on the way. meet.py RUN [more seconds...]
import csv,cv2,sys,re,numpy as np
S='/tmp/claude-1520596519/s/805450292252/scratchpad/'; k=sys.argv[1]
R=[{a:float(v) for a,v in r.items()} for r in csv.DictReader(open(S+k+'/track.csv'))]; T=R[-1]['t']; txt=open(S+k+'.txt').read(); st=dict((b,float(a)) for a,b in re.findall(r'(\d+) (Drive to ward|Raise tray|Return|Delivered)',txt))
c=cv2.VideoCapture(S+k+'/film.mp4'); n=int(c.get(7)); ev=[]
for r in R:
    if r['to_person']<1 and (st['Drive to ward']+3<r['t']<st['Raise tray'] or st['Return']+6<r['t']<st['Delivered']):
        if not ev or r['t']-ev[-1][1]>4: ev.append([r['t'],r['t'],9,0])
        e=ev[-1]; e[1]=r['t']
        if r['to_person']<e[2]: e[2],e[3]=r['to_person'],r['t']
ev+=[[0,0,0,float(a)] for a in sys.argv[2:]]; print([(round(e[3]),round(e[2],2)) for e in ev]); rows=[]
for e in ev[:8]:
    L=[]
    for q in (-6,-4,-3,-2,-1,0,1.5,3):
        c.set(1,int(min(n-1,max(0,n-1-(T-e[3]-q)*5)))); ok,f=c.read(); g=f[200:700,200:800]; cv2.putText(g,'%d %+.1f'%(e[3],q),(8,36),0,1.1,(255,255,255),2); L.append(cv2.resize(g,None,fx=.4,fy=.4))
    rows.append(np.hstack(L))
cv2.imwrite(S+'fr.png',np.vstack(rows))
