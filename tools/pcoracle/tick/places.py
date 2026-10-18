#!/usr/bin/env python3
"""places.py <level> <tag> <tick0> <tick1> [role] [--all] [--dir=] — the original's actor place and
animation per tick beside the port's pawn at the tick's first frame (--all: every frame): its x in the
level's px by the zone's PCRoom, the mobile y, the clip, the routine's state and item, the bubble. The
mobile scene's geometry is not the PC's: the places differ along a walk, the ticks are what is compared."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcref')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcoracle'))
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
import canon, cmp_pairs
args = [a for a in sys.argv[1:] if not a.startswith('--')]
n, tag, t0, t1 = int(args[0]), args[1], float(args[2]), float(args[3])
ROLE = args[4] if len(args) > 4 else 'Rottweiler'
ALL = '--all' in sys.argv
ACTOR = {'Rottweiler': 'neighbor', 'Mother': 'mother', 'Olga': 'olga', 'Woody': 'woody'}.get(ROLE, ROLE.lower())
S2 = n >= 200
folder = canon.pc_level(n)['folder']
pcp = '%s/wine/%s/oracle_%s_%s.jsonl' % (H, 'logs' if S2 else 'logs1', folder, tag)
pod = '%s/runs/replay%d_%s/%s_Level%d' % (H, n, tag, 's2' if S2 else 's1', n)
for a in sys.argv:
    if a.startswith('--dir='): pod = a[6:]
to_px = cmp_pairs.px_mapper(n)
pc = {}
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick' and t0 <= r['tick'] <= t1:
        a = r['actors'].get(ACTOR)
        if a: pc[r['tick']] = (a['x'], a['y'], a.get('anim'))
po = {}
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    f = int(round(r['t'] / 0.0166)); tk = f / 5.0 + 1
    if t0 <= tk <= t1 + 1:
        if ROLE == 'Woody':
            w = r['woody']; rt = {'x': w['x'], 'y': w['y'], 'zone': w['zone'], 'anim': w['anim'], 'state': w['state'], 'item': ''}
        else:
            rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
        if rt is None: continue
        px = to_px(rt['x'], rt['y'], rt['zone']) if to_px else (rt['x'], rt['y'])
        po[f] = (px, rt, (r.get('hud') or {}).get('think'))
ticks = sorted(set(list(pc) + [int(f / 5.0 + 1) for f in po]))
for tk in ticks:
    if tk in pc:
        x, y, an = pc[tk]; left = 'PC %6d  %6.0f,%-5.0f %-9s' % (tk, x, y, an)
    else: left = 'PC %6d  %-22s' % (tk, '-')
    fs = [f for f in sorted(po) if int(f / 5.0 + 1) == tk]
    if not ALL: fs = fs[:1]
    for i, f in enumerate(fs):
        px, rt, th = po[f]
        print('%s | f%-5d %6.1f  %6s,%-5s y=%-7.3f %-18s %-7s %-14s %-7s %s' % (left if i == 0 else ' ' * len(left), f, f / 5.0 + 1, px[0], px[1], rt['y'], rt['anim'], rt.get('state'), rt.get('item'), rt['zone'], th))
    if not fs: print(left)
