#!/usr/bin/env python3
"""scenes.py <level> <tag> [--dir=] — the ticks Woody (and the Mother) stand paused by a tricked flow's scene
under the Trick Camera: the original's flag 0x100000 on the actor (a tick record shows the state before its
tick's update: the flag in the record of T was set in T - 1; an actor whose queue runs before the neighbour's
in a tick is passed over a tick later, at both ends) beside the port's `frozen` rows (frame f = tick f / 5 + 1). A line an interval: the first tick paused, the first tick free again, the length; port minus PC.
Reads a replay made with NFH_STATE_EVERY=1."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
import canon
args = [a for a in sys.argv[1:] if not a.startswith('--')]
n, tag = int(args[0]), args[1]
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
folder = canon.pc_level(n)['folder']
pcp = '%s/wine/logs/oracle_%s_%s.jsonl' % (H, folder, tag)
pod = '%s/runs/replay%d_%s/s2_Level%d' % (H, n, tag, n)
for a in sys.argv:
    if a.startswith('--dir='): pod = a[6:]
def spans(seq):
    out = []; start = None; last = None
    for t, on in seq:
        if on and start is None: start = t
        if not on and start is not None: out.append((start, t)); start = None
        last = t
    if start is not None: out.append((start, last))
    return out
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ov = json.load(open(os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)))
order = {e['component']: e['set']['PCOrder'] for e in ov['patches'] if 'PCOrder' in (e.get('set') or {})}
off = 0; total = 0
for actor, role in (('woody', 'Woody'), ('mother', 'Mother')):
    # the flag is set and cleared in the neighbour's sequence: an actor whose queue runs before his in a tick
    # (level.xml's order, PCOrder) is passed over from the tick after the flag's and to the tick after its end
    lag = 1 if order.get(role, 99) < order.get('Rottweiler', -1) else 0
    pc = []
    for l in open(pcp):
        r = json.loads(l)
        if r['ev'] == 'tick' and actor in r['actors']:
            pc.append((r['tick'] - 1 + lag, bool(r['actors'][actor].get('flags', 0) & 0x100000)))
    po = []
    for l in open(os.path.join(pod, 'state.jsonl')):
        r = json.loads(l)
        f = int(round(r['t'] / 0.0166))
        po.append((f / 5.0 + 1, role in ((r.get('hud') or {}).get('frozen') or ())))
    a, b = spans(pc), spans(po)
    # (the trace knows an actor from its first hook on: the port's pauses before that tick have no record
    # to stand beside — 206's Woody through the lesson's first round, seen from 318)
    if pc:
        b = [y for y in b if y[1] > pc[0][0]]
    if not a and not b: continue
    print('%s: %d PC intervals, %d port' % (role, len(a), len(b)))
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else None; y = b[i] if i < len(b) else None
        total += 1
        d = ''
        if x and y:
            d = 'start %+.1f end %+.1f' % (y[0] - x[0], y[1] - x[1])
            if abs(y[0] - x[0]) > 1e-6 or abs(y[1] - x[1]) > 1e-6: off += 1
        else: off += 1
        print('  PC %s | port %s | %s' % ('%6d..%-6d (%4d)' % (x[0], x[1], x[1] - x[0]) if x else ' ' * 22,
                                         '%8.1f..%-8.1f (%6.1f)' % (y[0], y[1], y[1] - y[0]) if y else '-', d))
print('%d %s: %d intervals, %d off' % (n, tag, total, off))
