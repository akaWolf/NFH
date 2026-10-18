#!/usr/bin/env python3
"""drift.py <pairs.txt> ... — the bubble pairs' offsets in ticks, the changes of a tick or more between consecutive pairs"""
import re, sys
thr = 0.5
ALL = '--all' in sys.argv
sys.argv = [a for a in sys.argv if a != '--all']
for p in sys.argv[1:]:
    rows = []; on = False
    for l in open(p):
        if l.startswith('== bubble'): on = True; continue
        if on and (l.startswith('==') or '->' in l): break
        m = re.match(r'\s*([\d.]+) PC (\S+)\s+([\d.]+) port (\S+)\s+([+-][\d.]+)', l)
        if on and m: rows.append((float(m.group(1)), m.group(2), float(m.group(3)), m.group(4), (float(m.group(3)) - float(m.group(1))) * 12 + 1.0))
    print('== %s: %d pairs, offsets %+.1f .. %+.1f ticks' % (p.split('/')[-2], len(rows), min(r[4] for r in rows), max(r[4] for r in rows)))
    prev = None
    if ALL:
        for r in rows: print('   %7.2f %-16s %-22s %+5.1f' % (r[0], r[1], r[3], r[4]))
        continue
    for r in rows:
        if prev is not None and abs(r[4] - prev[4]) >= thr:
            print('   %+5.1f ticks  %7.2f %-16s -> %7.2f %-16s (%+.1f -> %+.1f)' % (r[4] - prev[4], prev[0], prev[1], r[0], r[1], prev[4], r[4]))
        prev = r
