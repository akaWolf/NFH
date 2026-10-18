#!/usr/bin/env python3
"""walks.py <level> <tag> [Olga|Mother|Rottweiler] — an actor's walks on both sides in order: the
original's runs of moved ticks (the first move, the arrival = the last move + 1, the places), the port's
`moving` -> `using` rows of a replay made with NFH_STATE_EVERY=1 — the start and the length, port minus
PC. For the actors with no bubble to pair (Olga)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcref')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcoracle'))
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
import canon
n, tag = int(sys.argv[1]), sys.argv[2]
ROLE = sys.argv[3] if len(sys.argv) > 3 else 'Olga'
ACTOR = {'Rottweiler': 'neighbor', 'Mother': 'mother', 'Olga': 'olga'}[ROLE]
GAP = int(os.environ.get('GAP', '1'))
folder = canon.pc_level(n)['folder']
pcp = '%s/wine/logs/oracle_%s_%s.jsonl' % (H, folder, tag)
pod = '%s/runs/replay%d_%s/s2_Level%d' % (H, n, tag, n)
moved = []; ppos = None; pos_at = {}
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick':
        a = r['actors'].get(ACTOR)
        pos = (a['x'], a['y']) if a else None
        if pos is not None and ppos is not None and pos != ppos and a.get('anim') != 'inv':
            moved.append(r['tick'] - 1)
        if pos: pos_at[r['tick']] = pos
        ppos = pos
pc = []
for m in moved:
    if pc and m - pc[-1][1] <= GAP: pc[-1][1] = m
    else: pc.append([m, m])
po = []; prev = None; start = None; item = None
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
    if rt is None: continue
    f = int(round(r['t'] / 0.0166)); t = f / 5.0 + 1
    st = rt['state']
    if st != prev:
        if st == 'moving': start = t
        elif prev == 'moving' and start is not None:
            po.append((start, t, rt['item'], st)); start = None
    prev = st
print('%d %s %s: %d PC walks, %d port walks' % (n, tag, ROLE, len(pc), len(po)))
for k in range(max(len(pc), len(po))):
    a = pc[k] if k < len(pc) else None; b = po[k] if k < len(po) else None
    la = (a[1] - a[0] + 1) if a else None; lb = (b[1] - b[0]) if b else None
    print('%3d  PC %6s..%-6s (%4s) %-22s | port %8s..%-8s (%6s) %-16s %-6s | start %s len %s' % (
        k, a[0] if a else '-', (a[1] + 1) if a else '-', la if a else '-', ('%s->%s' % (pos_at.get(a[0]), pos_at.get(a[1] + 1))) if a else '',
        ('%.1f' % b[0]) if b else '-', ('%.1f' % b[1]) if b else '-', ('%.1f' % lb) if b else '-', (b[2] or '') if b else '', b[3] if b else '',
        ('%+.1f' % (b[0] - a[0])) if a and b else '-', ('%+.1f' % (lb - la)) if a and b else '-'))
