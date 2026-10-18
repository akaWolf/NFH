#!/usr/bin/env python3
"""woodycmp.py <level> <tag> [tick0 tick1] [--dir=<run dir>] — Woody on one clock: the original's trace rows
where his visibility, room or animation changes (state before the tick's update, shown at tick - 0.5) and
the port's frame-level state rows where his zone / state / hidden change (frame f = tick f / 5 + 1)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
n, tag = int(args[0]), args[1]
t0 = float(args[2]) if len(args) > 2 else 0; t1 = float(args[3]) if len(args) > 3 else 1e9
import canon
folder = canon.pc_level(n)['folder']
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
pcp = '%s/wine/logs1/oracle_%s_%s.jsonl' % (H, folder, tag)
pod = '%s/runs/replay%d_%s/s1_Level%d' % (H, n, tag, n)
for a in sys.argv:
    if a.startswith('--dir='): pod = a[6:]
ev = []
prev = None; ppos = None; moving = False
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick':
        tick = r['tick']
        a = r['actors'].get('woody')
        key = ((a or {}).get('anim'), (a or {}).get('room'))
        pos = (a['x'], a['y']) if a else None
        mv = a is not None and ppos is not None and pos != ppos
        if key != prev or mv != moving:
            ev.append((tick - 0.5, 0, 'PC', ('%-6s %4d,%-4d %s%s' % (a['anim'], a['x'], a['y'], a.get('room', ''), '  (moved)' if mv else '')) if a else '(hidden)'))
        prev = key; ppos = pos; moving = mv
    elif r['ev'] == 'action' and len(r.get('args', [])) > 2 and r['args'][1] == 'woody':
        ev.append((r['tick'], 1, 'PC', 'call woody %s (%s)' % (r['args'][2], r.get('ret', ''))))
    elif r['ev'] == 'injected':
        ev.append((r['tick'], 1, 'PC', 'injected %s' % json.dumps(r.get('args', r.get('what', '')))[:60]))
prev = None
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    w = r['woody']
    key = (w['zone'], w['state'], w['hidden'])
    f = int(round(r['t'] / 0.0166))
    if key != prev:
        ev.append((f / 5.0 + 1, 2, 'port', '%s %s%s   [f%d %s (%.3f, %.3f)]' % (w['zone'], w['state'], ' hidden' if w['hidden'] else '', f, w['anim'], w['x'], w['y'])))
    prev = key
ev.sort(key=lambda e: (e[0], e[1]))
for t, _, side, text in ev:
    if t0 <= t <= t1:
        print('%8.1f  %-58s | %s' % (t, text if side == 'PC' else '', text if side == 'port' else ''))
