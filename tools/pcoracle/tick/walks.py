#!/usr/bin/env python3
"""walks.py <level> <tag> [Olga|Mother|Rottweiler|Woody] — an actor's walks on both sides, paired by time: the
original's runs of moved ticks (the first move, the arrival = the last move + 1, the places), the port's
`moving` -> `using` rows of a replay made with NFH_STATE_EVERY=1 — the start and the end, port minus PC.
For the actors with no bubble to pair (Olga)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcref')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcoracle'))
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
import canon
n, tag = int(sys.argv[1]), sys.argv[2]
ROLE = sys.argv[3] if len(sys.argv) > 3 else 'Olga'
ACTOR = {'Rottweiler': 'neighbor', 'Mother': 'mother', 'Olga': 'olga', 'Woody': 'woody'}[ROLE]
GAP = int(os.environ.get('GAP', '1'))
folder = canon.pc_level(n)['folder']
pcp = '%s/wine/logs/oracle_%s_%s.jsonl' % (H, folder, tag)
pod = '%s/runs/replay%d_%s/s2_Level%d' % (H, n, tag, n)
moved = []; ppos = None; pos_at = {}; seen = False
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick':
        a = r['actors'].get(ACTOR)
        pos = (a['x'], a['y']) if a else None
        if pos is not None and ppos is not None and pos != ppos and a.get('anim') != 'inv':
            moved.append(r['tick'] - 1)
        elif pos is not None and ppos is None and seen and a.get('flags', 0) & 0x80000:
            # (an actor the records first show under way — 201's neighbour from the bridge, its Woody after
            # the welcome box: the moving flag up, the tick before made its first move)
            moved.append(r['tick'] - 1)
        seen = True
        if pos: pos_at[r['tick']] = pos
        ppos = pos
pc = []
for m in moved:
    if pc and m - pc[-1][1] <= GAP: pc[-1][1] = m
    else: pc.append([m, m])
po = []; prev = None; start = None; item = None
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    if ROLE == 'Woody':
        # (Woody: his pawn's own state — a walk from `idle` to `idle`, the climb to an item with it; a
        # scene's pause cuts it as it cuts the original's moves)
        w = r['woody']
        held = 'Woody' in ((r.get('hud') or {}).get('frozen') or ())
        rt = {'state': 'paused' if held else ('moving' if w['state'] in ('walk', 'item_climb') else w['state']),
              'item': w.get('anim')}
    else:
        rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
    if rt is None: continue
    f = int(round(r['t'] / 0.0166)); t = f / 5.0 + 1
    st = rt['state']
    if st != prev:
        if st == 'moving': start = t
        elif prev == 'moving' and start is not None:
            # (Woody arrives in the last frame of his last move's tick: the original's arrival tick is the next)
            te = float(int(t) + 1) if (ROLE == 'Woody' and abs(t - int(t) - 0.8) < 0.01) else t
            po.append((start, te, rt['item'], st)); start = None
    prev = st
# (paired by time: the original's runs of moves inside one walk of the port's are that walk's legs — a door
# pass stands the actor between two of them, its clips inside one `moving` of the port's; a run the port
# plays as a clip's part — a co-actor's way to her fight — pairs with nothing)
used = set(); rows = []
for b in po:
    legs = [i for i, a in enumerate(pc) if a[1] + 1 > b[0] - 0.01 and a[0] < b[1] + 0.01 and i not in used]
    used.update(legs)
    rows.append((b[0], legs, b))
for i, a in enumerate(pc):
    if i not in used: rows.append((a[0], [i], None))
rows.sort(key=lambda x: x[0])
off = alone_pc = alone_po = 0
out = []
for _t, legs, b in rows:
    a0 = pc[legs[0]][0] if legs else None; a1 = (pc[legs[-1]][1] + 1) if legs else None
    place = ('%s->%s' % (pos_at.get(a0), pos_at.get(a1))) if legs else ''
    if b is None:
        alone_pc += 1
        out.append('  PC %6s..%-6s (%4s) %-28s | (the original alone)' % (a0, a1, a1 - a0, place))
        continue
    if not legs:
        alone_po += 1
        out.append('  PC %6s  %-6s  %4s  %-28s | port %8.1f..%-8.1f (%6.1f) %-18s %-6s | (the port alone)' % (
            '-', '-', '', '', b[0], b[1], b[1] - b[0], b[2] or '', b[3]))
        continue
    ds, de = b[0] - a0, b[1] - a1
    off += 1 if (abs(ds) > 0.01 or abs(de) > 0.01) else 0
    out.append('  PC %6s..%-6s (%4s) %-28s | port %8.1f..%-8.1f (%6.1f) %-18s %-6s | start %+.1f end %+.1f%s' % (
        a0, a1, a1 - a0, place, b[0], b[1], b[1] - b[0], b[2] or '', b[3], ds, de,
        ('  (%d legs: %s)' % (len(legs), ' '.join('%d..%d' % (pc[i][0], pc[i][1] + 1) for i in legs))) if len(legs) > 1 else ''))
print('\n'.join(out))
print('%d %s %s: %d walks paired, %d off their ticks; alone: PC %d, port %d' % (n, tag, ROLE, len(po) - alone_po, off, alone_pc, alone_po))
