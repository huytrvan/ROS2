# Has everything of part A been typed? Changes nothing.   python check_part_a.py
# "ok" = the whole file means the same as what the guide gives: Python and XML are read as the computer reads them, in YAML every space at the start and after a colon counts. Comments do not matter.
import ast, re, subprocess, sys
import xml.etree.ElementTree as X
from pathlib import Path
sys.stdout.reconfigure(encoding='utf8')
W = Path(__file__).resolve().parents[2]; src = Path(sys.argv[1]) if len(sys.argv) > 1 else W.parent / 'rmit_ros2_ws/src'; EXP = W / 'experiments'
flat = lambda s: '\n'.join(l.rstrip() for l in s.replace('\r\n', '\n').strip('\n').split('\n'))
md = (W / 'instructions/tonight_30dec_edits_for_huy.md').read_text(encoding='utf8'); part = md[md.index('# A. Code'):md.index('# B. On the Pi')]
bad = 0
def line(ok, step, text):
    global bad
    bad += not ok; print(('  ok       ' if ok else '  MISSING  ') + f'{step:4s} {text}')
def read(f): return flat(f.read_text(encoding='utf8')) if f.exists() else None

# What part A should give: the last commit before it, plus every edit of the guide in its order. Compared without comments, empty lines and spaces inside a line.
BASE = 'cb34d2c'
def before(path):
    p = subprocess.run(['git', '-C', str(W.parent), 'show', f'{BASE}:rmit_ros2_ws/src/{path}'], capture_output=True)
    return flat(p.stdout.decode('utf8')) if p.returncode == 0 else None
def code(s, xml):
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S) if xml else re.sub(r'(?m)(^|\s)(#|//).*$', '', s)
    out = []
    for l in s.split('\n'):
        l = l.expandtabs(4)
        if l.strip(): out.append(re.match(' *', l)[0] + re.sub(r'\s+', '', l).replace('"', "'"))      # the indent counts, spaces inside do not
    return out
def means(s, name):           # what the computer reads. An error in the file is an answer too
    try:
        if name.endswith('.py'):          # two names in one import line or in two lines: the same
            t = ast.parse(s); ins = sorted({(q.module, n.name, n.asname or '') for q in t.body if isinstance(q, ast.ImportFrom) for n in q.names}); t.body = [q for q in t.body if not isinstance(q, ast.ImportFrom)]
            return str(ins) + ast.dump(t)
        if name.endswith('.yaml'):
            s = re.sub(r'(?m)(^|\s)#.*$', '', s)
            if re.search(r'[^\S \n]', s): return 'cannot be read: a tab or a special space. YAML allows only normal spaces'
            return '\n'.join(re.match(' *', l)[0] + ' '.join(l.split()) for l in s.split('\n') if l.strip())
        if name.endswith(('.xml', '.xacro')): return X.canonicalize(s, strip_text=True)
    except (SyntaxError, X.ParseError) as e: return f'cannot be read: {" ".join(str(e).split())}'
    return ' '.join(re.sub(r'(?m)#.*$', '', s).replace('(', ' ( ').replace(')', ' ) ').split())
want, steps = {}, {}          # file: its text after part A, and [step, edit, first line, new text]
for a, b in (('delivery/deliver.py', 'scripts/deliver.py'), ('delivery/decide.py', 'scripts/decide.py'), ('random_ward/nav_to_pose.xml', 'config/nav_to_pose.xml'), ('random_ward/nav2_hospital.yaml', 'config/nav2_params.yaml')):
    want[f'rmitbot_navigation/{b}'] = read(EXP / a); steps[f'rmitbot_navigation/{b}'] = [('A1', 0, f'copy of {a}', None)]
for sec in re.split(r'\n(?=## A\d+\.)', part)[1:]:
    step = re.match(r'## (A\d+)\.', sec)[1]; file = find = word = new = None
    for m in re.finditer(r'\*\*New file\*\* `(?P<nf>[^`]+)`|`(?P<p>rmitbot_\w+/[\w./]+)`|(?P<w>Find:|Replace with:)|```\w*\n(?P<c>.*?)```', sec, re.S):
        if m['nf']: new = m['nf']
        elif m['p']: file = m['p']
        elif m['w']: word = m['w']
        elif m['c'] is not None:
            c = flat(m['c'])
            if new: want[new] = c; steps[new] = [(step, 0, 'new file', None)]; new = None
            elif word == 'Find:': find = c; word = None
            elif word == 'Replace with:' and find:
                want.setdefault(file, before(file)); s = want[file] or ''
                if s.count(find) != 1: line(False, step, f'{file}: the guide itself does not fit ({s.count(find)} times "{find.splitlines()[0].strip()}"). Tell Claude'); continue
                want[file] = s.replace(find, c); steps.setdefault(file, []).append((step, len([q for q in steps.get(file, []) if q[0] == step]) + 1, find.split('\n')[0].strip()[:60], c)); find = word = None
for file, text in want.items():
    is_, xml = read(src / file), file.endswith(('.xml', '.xacro')); names = ' '.join(dict.fromkeys(q[0] for q in steps[file]))
    if is_ is None: line(False, names, f'{file} is not there'); continue
    a, b = code(text, xml), code(is_, xml)
    x, y = means(text, file), means(is_, file)
    if x == y: line(True, names, file); continue
    line(False, names, f'{file} is not as in the guide')
    if y.startswith('cannot be read'): print('             ' + y)
    if a == b: print('             A space, a tab or a quote is wrong. Copy this step again.'); continue
    for step, n, first, c in steps[file]:
        if c and not all(q in b for q in code(c, xml)): print(f'             {step} edit {n} is missing or different: {first}')
    k = next((k for k, (p, q) in enumerate(zip(a + [''], b + [''])) if p != q), min(len(a), len(b)))
    raw = next((l.strip() for l in is_.split('\n') if k < len(b) and code(l, xml) == [b[k]]), 'end of the file'); w = next((l.strip() for l in text.split('\n') if k < len(a) and code(l, xml) == [a[k]]), 'end of the file')
    print(f'             first difference. Wanted: {w}\n                               yours:  {raw}')
print()
for f in sorted({*src.rglob('*.launch.py'), *src.glob('*/scripts/*.py'), *src.glob('*/package.xml')}):       # a forgotten bracket
    try: ast.parse(f.read_text(encoding='utf8')) if f.suffix == '.py' else X.parse(f)
    except (SyntaxError, X.ParseError) as e: line(False, '', f'{f.name} cannot be read: {e}')
print('Part A is complete. Tell Claude: "part A is typed".' if not bad else f'{bad} files not finished. Do these steps again, or ask Claude about the line.'); sys.exit(bool(bad))
