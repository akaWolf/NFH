#!/usr/bin/env python3
"""flows.py <level> [tag] — each tricked flow of a Season 2 run on the original in the overlay's terms, in
ticks: the arrival A (the step's run that builds the SHOUT), the trick records' credits and the SHOUT's
call from it, the neighbour's animations after the call (the shout, the repair, the stand), the next
ICON — beside the item's PCUseSecondsTricked / PCCreditAt / PCLinkedPaysAt / PCShout / PCFixSeconds /
PCShoutTail / PCHitSeconds / PCFixIconAt of levels/pc, in ticks. A flow the lap model does not read, or
reads another branch of, is measured here for tools/pcref/measured_s2.json."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcref')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcoracle'))
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
import canon
n = int(sys.argv[1]); tag = sys.argv[2] if len(sys.argv) > 2 else 'armm1'
folder = canon.pc_level(n)['folder']
rows = [json.loads(l) for l in open('%s/wine/logs/oracle_%s_%s.jsonl' % (H, folder, tag))]
ptr = next((r['ptr'] for r in rows if r['ev'] == 'actor' and r['name'] == 'neighbor'), None)
ov = json.load(open('%s/levels/pc/Level%d.overlay.json' % (ROOT, n)))
keys = {}; obj_item = {}
for e in ov['patches']:
    s = e.get('set') or {}
    if e.get('object'):
        keys.setdefault(e['object'], {}).update({k: v for k, v in s.items() if k.startswith('PC') and k not in ('PCApproach', 'PCWoodySeconds', 'PCLaugh', 'PCRoom')})
        ap = (s.get('PCApproach') or {}).get('Rottweiler')
        if isinstance(ap, dict):
            for k in ('obj', 'objt'):
                if ap.get(k): obj_item.setdefault(ap[k], e['object'])
recs = {r['tick']: r['actors'].get('neighbor') for r in rows if r['ev'] == 'tick'}
shouts = [(r['tick'], r['args'][3]) for r in rows if r['ev'] == 'shout']
calls = [(r['tick'], r['args'][2]) for r in rows if r['ev'] == 'action' and r['args'][1] == 'neighbor' and str(r['args'][2]).startswith(('shout2', 'freakout'))]
credits = [r['tick'] for r in rows if r['ev'] == 'credit']
icons = []; cur = None
for r in rows:
    if r['ev'] == 'icon' and r['args'][0] == 'neighbor':
        ic = r['args'][1] if isinstance(r['args'][1], str) else ''
        if ic != cur: cur = ic; icons.append((r['tick'], ic))
gotos = [(r['tick'], r['args'][2]) for r in rows if r['ev'] == 'goto' and len(r['args']) > 2 and r['args'][1] == ptr and isinstance(r['args'][2], str)]
def T(v): return None if v is None else int(round(float(v) * 12))
for xs, clip in calls:
    A = max((t for t, _l in shouts if t <= xs), default=None)
    lvl = next((l for t, l in shouts if t == A), None)
    g = [x for x in gotos if x[0] <= (A or xs)]
    st = g[-1][1] if g else '?'
    item = obj_item.get(st)
    if item is None:
        # the station's family: the longest common prefix among the room's stations
        room = st.split('/')[0]; leaf = st.split('/')[-1]
        best = (0, None)
        for o, it in obj_item.items():
            if o.split('/')[0] != room: continue
            ol = o.split('/')[-1]
            k = 0
            while k < min(len(ol), len(leaf)) and ol[k] == leaf[k]: k += 1
            if k > best[0]: best = (k, it)
        item = best[1] if best[0] >= 4 else '?'
    nicon = next((i for i in icons if i[0] > xs), None)
    # the shout's anim and what follows
    seq = []; prev = None
    for t in range(xs, (nicon[0] if nicon else xs + 200) + 3):
        a = recs.get(t + 1)
        if a is None: break
        if a['anim'] != prev and prev is not None: seq.append((t - xs, a['anim']))
        prev = a['anim']
    cr = [c - A for c in credits if A is not None and A <= c <= (nicon[0] if nicon else xs + 300)]
    k = keys.get(item, {})
    print('%d %-16s %-26s A=%-6s level %s  credits +%s  stand(Xs-A) %s  %s  next ICON %s at Xs+%s (A+%s)' % (
        n, item, st[:26], A, lvl, cr, (xs - A) if A else None, ' '.join('%+d:%s' % x for x in seq)[:90],
        (nicon[1] or '-') if nicon else None, (nicon[0] - xs) if nicon else None, (nicon[0] - A) if nicon and A else None))
    print('      overlay ticks: tricked %s  credit %s  linkedpays %s  shout %s  fix %s  tail %s  hit %s  iconAt %s' % (
        T(k.get('PCUseSecondsTricked')), T(k.get('PCCreditAt')), T(k.get('PCLinkedPaysAt')), k.get('PCShout'), T(k.get('PCFixSeconds')), T(k.get('PCShoutTail')),
        {a: T(b) for a, b in (k.get('PCHitSeconds') or {}).items()}, T(k.get('PCFixIconAt'))))
