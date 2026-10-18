#!/usr/bin/env python3
"""fires.py <level> <tag> — the original's fires (the fire step's shout call, ret 0x47bf82, and the queued
`shout` icon) against the port's (the trick count's change, the wut bubble), on the PC's ticks"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
import canon
n, tag = int(sys.argv[1]), sys.argv[2]
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
folder = canon.pc_level(n)['folder']
pc = []; tick = None; last_act = None; nb = None; nxt = []
for l in open('%s/wine/logs1/oracle_%s_%s.jsonl' % (H, folder, tag)):
    r = json.loads(l)
    if r['ev'] == 'tick':
        tick = r['tick']; continue
    if tick is None: continue
    a = r.get('args', [])
    if r['ev'] == 'action' and len(a) > 2 and a[1] != 'woody':
        if r.get('ret') == '0x47bf82':
            pc.append({'fire': tick, 'shout': a[2], 'before': last_act, 'icon': None, 'next': None})
        else:
            last_act = (tick, a[1], a[2])
    elif r['ev'] == 'icon':
        if r.get('ret') == '0x47964d' and pc and pc[-1]['icon'] is None:
            pc[-1]['icon'] = tick
        elif pc and pc[-1]['next'] is None and pc[-1]['icon'] is not None:
            pc[-1]['next'] = (tick, a[0])
po = []; ptr = None; pth = None; pst = None; use0 = None
for l in open('%s/runs/replay%d_%s/s1_Level%d/state.jsonl' % (H, n, tag, n)):
    r = json.loads(l)
    rt = next(x for x in r['routines'] if x['role'] == 'Rottweiler')
    f = int(round(r['t'] / 0.0166)); t = f / 5.0 + 1
    th = (r.get('hud') or {}).get('think')
    st = (rt['state'], rt['item'])
    if st != pst and rt['state'] == 'using': use0 = (t, rt['item'])
    tr = (r.get('game') or {}).get('tricks')
    if ptr is not None and tr != ptr:
        po.append({'fire': t, 'use': use0, 'icon': None, 'next': None})
    if th != pth and po:
        if th == 'bubble_wut' and po[-1]['icon'] is None: po[-1]['icon'] = t
        elif po[-1]['icon'] is not None and po[-1]['next'] is None and th != 'bubble_wut': po[-1]['next'] = (t, th)
    ptr = tr; pth = th; pst = st
print('== %d %s: %d PC fires with a shout, %d port fires' % (n, tag, len(pc), len(po)))
used = set()
for p in pc:
    # the port's fire nearest the original's (a silent fire of the port's a few ticks before pairs with nothing)
    c = [(abs(q['fire'] - p['fire']), k) for k, q in enumerate(po) if k not in used and abs(q['fire'] - p['fire']) <= 40]
    q = None
    if c:
        k = min(c)[1]; used.add(k); q = po[k]
    def d(a, b): return '%+5.1f' % (b - a) if a is not None and b is not None else '  -  '
    print('  PC fire %6d %-13s icon +%s next +%s %-12s | port fire %s (%s) icon +%s next +%s | fire %s icon %s next %s   after %s' % (
        p['fire'], p['shout'], (p['icon'] - p['fire']) if p['icon'] else '-', (p['next'][0] - p['fire']) if p['next'] else '-', p['next'][1] if p['next'] else '',
        ('%7.1f' % q['fire']) if q else '   -   ', q['use'][1] if q and q['use'] else '', ('%.1f' % (q['icon'] - q['fire'])) if q and q['icon'] else '-',
        ('%.1f' % (q['next'][0] - q['fire'])) if q and q['next'] else '-',
        d(p['fire'], q['fire'] if q else None), d(p['icon'], q['icon'] if q else None), d(p['next'][0] if p['next'] else None, q['next'][0] if q and q['next'] else None),
        '%s %s' % (p['before'][1], p['before'][2]) if p['before'] else ''))
