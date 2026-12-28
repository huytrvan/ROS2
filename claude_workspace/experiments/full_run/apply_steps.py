# Types part A of the Thursday steps into a copy, exactly as they are written. Use: apply_steps.py STEPS.md REPO_COPY    Every find text must fit exactly once.
import re, shutil, sys
from pathlib import Path
md, repo = Path(sys.argv[1]).read_text(encoding='utf8'), Path(sys.argv[2]); src = repo / 'rmit_ros2_ws/src'
part = md[md.index('# A. Code'):]; X = repo / 'claude_workspace/experiments'; N = src / 'rmitbot_navigation'
(N / 'scripts').mkdir(exist_ok=True)
for a, b in ((X/'delivery/deliver.py', N/'scripts/deliver.py'), (X/'delivery/decide.py', N/'scripts/decide.py'), (X/'random_ward/nav_to_pose.xml', N/'config/nav_to_pose.xml'), (X/'random_ward/nav2_hospital.yaml', N/'config/nav2_params.yaml')): shutil.copy(a, b)
file, find, new, n = None, None, None, 0
for m in re.finditer(r'(?P<new>\*\*New file\*\* `(?P<nf>[^`]+)`)|(?P<path>`(?P<p>rmitbot_\w+/[\w./]+)`)|(?P<w>Find:|Replace with:)|```\w*\n(?P<code>.*?)```', part, re.S):
    if m['new']: new = src / m['nf']
    elif m['path']: file = src / m['p']
    elif m['w']: word = m['w']
    elif m['code'] is not None:
        if new: new.write_text(m['code'], encoding='utf8', newline='\n'); print('new ', new.name); new = None; continue
        if not file or 'word' not in globals(): continue
        if word == 'Find:': find = m['code']
        elif word == 'Replace with:' and find:
            s = file.read_text(encoding='utf8'); c = s.count(find)
            if c != 1 and s.count(find.rstrip('\n')) == 1: find, code, c = find.rstrip('\n'), m['code'].rstrip('\n'), 1
            else: code = m['code']
            if c != 1: sys.exit(f'{file.name}: found {c} times:\n{find}')
            file.write_text(s.replace(find, code), encoding='utf8', newline='\n'); n += 1; find = None
print(n, 'changes typed')
