"""Replays a recording through the real drive() of day.py, with a pretend clock. No ROS, no robot."""
import os,sys,csv,types,bisect,math,subprocess,ast,textwrap
S=os.path.dirname(os.path.abspath(__file__))+'/'; D=S+'../../experiments/robot_tests/'
sys.path.insert(0,D); from read_results import targets,WHEELS
old=subprocess.run(['git','-C',D,'show','a849e09:./day.py'],capture_output=True,text=True).stdout; new=open(D+'day.py').read()
def code(src): 
    for c in ast.parse(src).body:
        if isinstance(c,ast.ClassDef):
            for m in c.body:
                if isinstance(m,ast.FunctionDef) and m.name=='drive': return textwrap.dedent(ast.get_source_segment(src,m,padded=True))
f=lambda q,k: float(q[k] or 0)
def run(src,rows,freeze=None,ask=(.3,0)):
    t=[0.0]; ts=[f(q,'time_s') for q in rows]; on=next(f(q,'time_s') for q in rows if f(q,'asked_x')+f(q,'asked_y')>0); said=[]
    row=lambda: rows[min(len(rows)-1,bisect.bisect(ts,on+t[0]))]
    V=lambda: [0.0 if freeze==n else f(row(),n) for n in ('front_left','front_right','rear_left','rear_right')]
    clock=types.SimpleNamespace(monotonic=lambda:t[0],sleep=lambda s:t.__setitem__(0,t[0]+s))
    ns=dict(time=clock,running=lambda n:False,targets=targets,WHEELS=WHEELS,say=said.append,wait=lambda *a:None,math=math); exec(code(src),ns)
    tw=lambda:types.SimpleNamespace(twist=types.SimpleNamespace(linear=types.SimpleNamespace(x=f(row(),'sent_x'),y=f(row(),'sent_y')),angular=types.SimpleNamespace(z=0)))
    class L(dict):
        def __getitem__(s,k): return tw()
    me=types.SimpleNamespace(need=lambda *a,**k:None,wheels=V,send=lambda *a:None,fresh=lambda *a:True,last=L())
    stop=ts[-1]-on
    try: ns['drive'](me,*ask,0,lambda:t[0]>=stop,99); return 'goes on'
    except SystemExit as e: return f'stops at {t[0]-.5:.2f} s: {e}'
for name,d in (('run 1','0102_160647_drive.csv'),('run 2','0102_160715_drive.csv')):
    rows=list(csv.DictReader(open(S+d))); end=next(i for i,q in enumerate(rows) if f(q,'asked_x')>0); last=max(i for i,q in enumerate(rows) if f(q,'asked_x')>0)
    # run 1 was cut off by the stop: after it, keep the last asked command
    for which,src in (('old',old),('new',new)): print(name,which,'->',run(src,rows[:last+ (5 if name=='run 1' else 1)]))
rows=list(csv.DictReader(open(S+'0102_160715_drive.csv'))); last=max(i for i,q in enumerate(rows) if f(q,'asked_x')>0)
for w in ('front_left','rear_left'): print('wheel dead from the start,',w,': old',run(old,rows[:last+1],w),'| new',run(new,rows[:last+1],w))
rows=list(csv.DictReader(open(S+'0102_162209_drive.csv'))); last=max(i for i,q in enumerate(rows) if f(q,'asked_y')>0)
for which,src in (('old',old),('new',new)): print('sideways',which,'->',run(src,rows[:last+12],None,(0,.3)))
on=next(f(q,'time_s') for q in rows if f(q,'sent_y')/.0485>=1)
for w,sign in zip(('front_left','front_right','rear_left','rear_right'),(-1,1,1,-1)): print('sideways,',w,'has 30% after',round(next(f(q,'time_s') for q in rows if f(q,'time_s')>on and sign*f(q,w)>.3*f(q,'sent_y')/.0485>.3)-on,2),'s')
