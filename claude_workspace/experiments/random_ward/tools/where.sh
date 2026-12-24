# NAME [N]: true places of robot and near people
S=/tmp/claude-1520596519/s/805450292252/scratchpad; k=$1; G=~/ros2_env/envs/jazzy/bin/gz; P=$(pgrep -f "gz sim.*$S/$k/ward.sdf" | tail -1); export GZ_PARTITION=$(tr '\0' '\n' < /proc/$P/environ | sed -n 's/^GZ_PARTITION=//p')
for i in $(seq ${2:-1}); do timeout 8 $G topic -e -n 1 -t /world/ward/pose/info | python3 -c "
import sys,re,math
d=[]
for b in sys.stdin.read().split('pose {')[1:]:
    n=re.search(r'name: \"([^\"]+)\"',b); p=b.split('orientation')[0]; o=b.split('orientation')[1] if 'orientation' in b else ''
    g=lambda t,k: float((re.search(k+r': (\S+)',t) or [0,0])[1])
    if n and (n[1]=='rmitbot' or n[1].startswith(('person','drop','chair','bed','trolley','stretcher'))): d.append((n[1],g(p,'x'),g(p,'y'),math.degrees(2*math.atan2(g(o,'z'),g(o,'w')))))
r=[q for q in d if q[0]=='rmitbot'][0]; print('$k', '%s x %.2f y %.2f h %.0f'%r, '| near:', *['%s (%.2f,%.2f) %.2f m'%(q[0],q[1],q[2],math.hypot(q[1]-r[1],q[2]-r[2])) for q in d if q is not r and math.hypot(q[1]-r[1],q[2]-r[2])<1.8])"; sleep 2; done
