#!/usr/bin/env python3
"""tickcmp.py <level> <tag> [tick0 tick1] [--anim] [--moves] [--role=Mother|Olga] [--dir=<run dir>] — the
original's trace and the port's frame-level replay (NFH_STATE_EVERY=1) on one clock, the PC's ticks: a port
frame f is tick f / 5 + 1 (the PC's first update is tick 1, the port's frames 0-4). PC rows: the actor's
snapshot changes (the state before the tick's update) and the tick's events; port rows: the routine's state /
item / pawn state / zone / think changes. Season 2 (a level from 201 on): the trace of wine/logs — SetIcon
carries its actor, the walks are `goto` events, the SHOUT, the credits, the posts and the bars are logged —
and `--role` reads a co-actor's side (the Mother, Olga) in the neighbour's place."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
ANIM = '--anim' in sys.argv
n, tag = int(args[0]), args[1]
t0 = float(args[2]) if len(args) > 2 else 0; t1 = float(args[3]) if len(args) > 3 else 1e9
import canon
folder = canon.pc_level(n)['folder']
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
S2 = n >= 200
ROLE = next((a[7:] for a in sys.argv if a.startswith('--role=')), 'Rottweiler')
ACTOR = {'Rottweiler': 'neighbor', 'Mother': 'mother', 'Olga': 'olga'}.get(ROLE, ROLE.lower())
pcp = '%s/wine/%s/oracle_%s_%s.jsonl' % (H, 'logs' if S2 else 'logs1', folder, tag)
pod = '%s/runs/replay%d_%s/%s_Level%d' % (H, n, tag, 's2' if S2 else 's1', n)
for a in sys.argv:
    if a.startswith('--dir='): pod = a[6:]
ev = []
tick = None; prev = None; ppos = None; moving = False
icons = {}
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick':
        tick = r['tick']
        a = r['actors'].get(ACTOR)
        key = ((a or {}).get('anim'), (a or {}).get('room'))
        pos = (a['x'], a['y']) if a else None
        mv = a is not None and ppos is not None and pos != ppos
        if key != prev or (mv != moving and '--moves' in sys.argv):
            ev.append((tick - 0.5, 0, 'PC', ('%-6s %4d,%-4d %s%s' % (a['anim'], a['x'], a['y'], a.get('room', ''), '  (moved)' if mv else '')) if a else '(hidden)'))
        prev = key; ppos = pos; moving = mv
        continue
    if tick is None or r['ev'] in ('injected', 'leg', 'dummy', 'actor'): continue
    a = r.get('args', [])
    if r['ev'] == 'action':
        if len(a) > 1 and a[1] == 'woody': continue
        ev.append((tick, 1, 'PC', 'call %s %s (%s)' % (a[1], a[2], r.get('ret', ''))))
    elif r['ev'] == 'icon' and S2:
        # SetIcon(actor, icon): logged on every call — the changes alone, the actor's own as ICON
        who, ic = a[0], (a[1] if isinstance(a[1], str) else '')
        if icons.get(who) != ic:
            icons[who] = ic
            ev.append((tick, 1, 'PC', ('ICON %s (%s)' % (ic or '-', r.get('ret', ''))) if who == ACTOR
                       else 'icon of %s: %s' % (who, ic or '-')))
    elif r['ev'] == 'icon':
        ev.append((tick, 1, 'PC', 'ICON %s (%s)' % (a[0], r.get('ret', ''))))
    elif r['ev'] == 'goto':
        ev.append((tick, 1, 'PC', 'goto %s (%s)' % (a[2] if len(a) > 2 else a, r.get('ret', ''))))
    elif r['ev'] == 'shout':
        ev.append((tick, 1, 'PC', 'SHOUT %s (%s)' % (a[3] if len(a) > 3 else a, r.get('ret', ''))))
    elif r['ev'] == 'credit':
        ev.append((tick, 1, 'PC', 'CREDIT'))
    elif r['ev'] == 'rage':
        if '--rage' in sys.argv: ev.append((tick, 1, 'PC', 'rage %s' % r.get('cur')))
    elif r['ev'] == 'bar':
        if r.get('count') in (0, r.get('of')) or '--bars' in sys.argv:
            ev.append((tick, 1, 'PC', 'bar %s %s/%s' % (r.get('on'), r.get('count'), r.get('of'))))
    elif r['ev'] in ('wouldcatch', 'minigame'):
        ev.append((tick, 1, 'PC', r['ev']))
    else:
        ev.append((tick, 1, 'PC', '%s %s' % (r['ev'], json.dumps(a)[:70])))
prev = None; pa = None; ptr = None
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
    if rt is None: continue
    th = (r.get('hud') or {}).get('think')
    key = (rt['state'], rt['item'], rt['pstate'], rt['zone'], th)
    f = int(round(r['t'] / 0.0166))
    if key != prev:
        what = []
        if prev is None or key[4] != prev[4]: what.append('BUBBLE %s' % th)
        if prev is None or key[:4] != prev[:4]: what.append('%s %s %s %s' % key[:4])
        ev.append((f / 5.0 + 1, 2, 'port', '; '.join(what) + '   [f%d %s]' % (f, rt['anim'])))
    elif ANIM and rt['anim'] != pa:
        ev.append((f / 5.0 + 1, 2, 'port', '    anim %s   [f%d]' % (rt['anim'], f)))
    tr = (r.get('game') or {}).get('tricks')
    if ptr is not None and tr != ptr:
        ev.append((f / 5.0 + 1, 2, 'port', 'FIRE (tricks %s, meter %s)   [f%d %s]' % (tr, rt.get('meter'), f, rt['anim'])))
    ptr = tr
    prev = key; pa = rt['anim']
ev.sort(key=lambda e: (e[0], e[1]))
for t, _, side, txt in ev:
    if t0 <= t <= t1:
        if side == 'PC':
            print('%8.1f  %-58s |' % (t, txt[:58]))
        else:
            print('%8.1f  %-58s | %s' % (t, '', txt))
