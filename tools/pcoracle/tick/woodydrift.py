#!/usr/bin/env python3
"""woodydrift.py <level> <tag> [--all] — Woody's door passes on one clock: each of the original's passes
(he is absent from the tick records from update H, back in update A) against the port's (state door_anim
from frame D, over at frame E; tick = f / 5 + 1). Exact is D = H and E = A + 1 (the port's pass covers
the door step's last tick). Prints the passes that are off, or all with --all."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
n, tag = int(args[0]), args[1]
import canon
folder = canon.pc_level(n)['folder']
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
pcp = '%s/wine/logs1/oracle_%s_%s.jsonl' % (H, folder, tag)
pod = '%s/runs/replay%d_%s/s1_Level%d' % (H, n, tag, n)
pc = []          # (hidden update, appear update, room from, room to)
prev = None; last_room = None; h = None
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] != 'tick':
        continue
    a = r['actors'].get('woody')
    if a is None and prev is not None:
        h = (r['tick'] - 1, prev.get('room'))
    elif a is not None and prev is None and h is not None:
        if a.get('room') != h[1]:
            pc.append((h[0], r['tick'] - 1, h[1], a.get('room')))
        h = None
    prev = a
port = []        # (door_anim tick, end tick, zone to)
d = None; pz = None; ps = None
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    w = r['woody']
    f = int(round(r['t'] / 0.0166))
    if w['state'] == 'door_anim' and ps != 'door_anim':
        d = f / 5.0 + 1
    elif w['state'] != 'door_anim' and ps == 'door_anim' and d is not None:
        port.append((d, f / 5.0 + 1, w['zone']))
        d = None
    ps = w['state']
off = 0
print('== %d %s: %d PC passes, %d port passes' % (n, tag, len(pc), len(port)))
for i, p in enumerate(pc):
    q = min(port, key=lambda q: abs(q[0] - p[0])) if port else None
    if q is None:
        print('  PC pass %d-%d %s->%s: no port pass' % p); continue
    ds, de = q[0] - p[0], q[1] - (p[1] + 1)
    bad = abs(ds) > 0.05 or abs(de) > 0.05
    off += bad
    if bad or '--all' in sys.argv:
        print('  PC %5d-%5d %s->%s | port %7.1f-%7.1f %s | start %+.1f end %+.1f' % (p[0], p[1], p[2], p[3], q[0], q[1], q[2], ds, de))
print('   %d of %d passes off' % (off, len(pc)))
