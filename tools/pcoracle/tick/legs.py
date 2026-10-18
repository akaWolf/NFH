#!/usr/bin/env python3
"""legs.py <level> [tag] — visits.py's rows by station: per walk (the station left -> the station
reached, START the level's first) the port minus the original in ticks from the ICON to the arrival, per
station and icon the same for the stay (the arrival to the next ICON), each as {difference: visits}. A
station off by the same ticks on every untricked visit is a rule or a key; a single visit is a tricked
flow's (flows.py)."""
import subprocess, sys, json, collections, os
HERE = os.path.dirname(os.path.abspath(__file__))
n = int(sys.argv[1]); tag = sys.argv[2] if len(sys.argv) > 2 else 'armm1'
out = subprocess.run([sys.executable, os.path.join(HERE, 'visits.py'), str(n), tag], capture_output=True, text=True).stdout
walks = collections.defaultdict(list); stays = collections.defaultdict(list)
prev = 'START'
for l in out.split('\n')[1:]:
    p = l.split('|')
    if len(p) < 6 or 'alone' in l: 
        if 'alone' in l: prev = None
        continue
    item = p[5].strip(); icon = p[0].split()[0]
    legs = p[4].split()
    # to PC / port, stay PC / port
    try:
        to_pc, to_po, st_pc, st_po = legs[0], legs[2], legs[3], legs[5]
    except IndexError:
        prev = item; continue
    if to_pc != '-' and to_po != '-' and prev is not None:
        walks[(prev, item)].append(float(to_po) - float(to_pc))
    if st_pc != '-' and st_po != '-':
        stays[(item, icon)].append(float(st_po) - float(st_pc))
    prev = item
print('== %d %s' % (n, tag))
for (a, b), v in walks.items():
    c = collections.Counter(round(x, 1) for x in v)
    print('  walk %-18s -> %-18s %s' % (a, b, dict(c)))
for (a, ic), v in stays.items():
    c = collections.Counter(round(x, 1) for x in v)
    print('  stay %-18s %-14s %s' % (a, ic, dict(c)))
