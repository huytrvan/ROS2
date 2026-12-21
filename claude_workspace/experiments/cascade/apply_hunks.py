#!/usr/bin/env python3
"""Apply a lesson 2 patch hunk by hunk to another workspace (21 Dec 2026 cascade).

Usage: apply_hunks.py PATCH TARGET_WS [--nolift] [--dry]
Each hunk is applied only if its old text (context + removed lines) occurs exactly once in the
target file; everything else is listed as SKIP/MISS so it can be done by hand. --nolift skips hunks
that add the Xbox lift node (the real-robot workspaces have no lift joint, CLAUDE.md 7.6).
Why not `git apply`: the workspaces differ around most hunks (lesson-specific sensors, launch lists).
"""
import re
import sys
from pathlib import Path

patch, target = sys.argv[1], sys.argv[2]
nolift = '--nolift' in sys.argv
dry = '--dry' in sys.argv
LIFT = re.compile(r'joy_lift|LB \+ Y|lift_ramp lift_|Lift buttons')

files = {}
cur = None
for line in Path(patch).read_text().splitlines(keepends=True):
    if line.startswith('+++ b/'):
        cur = line[6:].strip().split('/', 1)[1]          # drop "lesson2_ws/"
        files[cur] = []
    elif line.startswith('@@'):
        files[cur].append([])
    elif cur and files[cur] and line[:1] in ' +-' and not line.startswith(('---', '+++')):
        files[cur][-1].append(line)
    elif cur and files[cur] and line == '\n':
        files[cur][-1].append(' \n')

for rel, hunks in files.items():
    p = Path(target) / rel
    if not p.exists():
        print(f'NOFILE {rel}')
        continue
    s = p.read_text()
    for i, h in enumerate(hunks, 1):
        old = ''.join(l[1:] for l in h if l[0] in ' -')
        new = ''.join(l[1:] for l in h if l[0] in ' +')
        if nolift and LIFT.search(''.join(l for l in h if l[0] == '+')):
            print(f'SKIP   {rel} hunk {i} (lift)')
            continue
        n = s.count(old)
        if n == 1:
            s = s.replace(old, new)
            print(f'OK     {rel} hunk {i}')
        elif new in s:
            print(f'DONE   {rel} hunk {i} (already there)')
        else:
            print(f'MISS   {rel} hunk {i} ({n} matches)')
    if not dry:
        p.write_text(s)
