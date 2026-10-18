#!/usr/bin/env python3
"""visits.py <level> <tag> [--role=Mother] [--sum] [--off] — a Season 2 actor's visits on one clock, a line an icon
change: the original's ICON tick, its step's first move and its arrival (the tick the step runs again past its
GoTo: the same call site's second `goto`, the tick after the last move — the icon's tick where the GoTo found
him on the hotspot and no move came between); the port's bubble, `moving` and
`using` rows (frame f = tick f / 5 + 1); then port minus PC for the three, and the two legs' lengths — icon to
arrival and arrival to the next icon. The two icon lists are aligned by name (the port's bubble names differ
in places: ALIAS), a row without a partner printed alone. Below it the credits: the original's CREDIT ticks
beside the ticks the port's trick count rose. --sum prints the totals alone, --off leaves out the rows whose
two legs match. Reads a replay made with
NFH_STATE_EVERY=1 (the Mother's bubble is the state's think_m)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
import canon
args = [a for a in sys.argv[1:] if not a.startswith('--')]
n, tag = int(args[0]), args[1]
S2 = n >= 200
ROLE = next((a[7:] for a in sys.argv if a.startswith('--role=')), 'Rottweiler')
ACTOR = {'Rottweiler': 'neighbor', 'Mother': 'mother', 'Olga': 'olga'}.get(ROLE, ROLE.lower())
SUM = '--sum' in sys.argv
OFF = '--off' in sys.argv            # the paired rows whose two legs both match left out
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
folder = canon.pc_level(n)['folder']
pcp = '%s/wine/%s/oracle_%s_%s.jsonl' % (H, 'logs' if S2 else 'logs1', folder, tag)
pod = '%s/runs/replay%d_%s/%s_Level%d' % (H, n, tag, 's2' if S2 else 's1', n)
for a in sys.argv:
    if a.startswith('--dir='): pod = a[6:]
# the port's bubble names that are not the original's icon names (the mobile's textures)
ALIAS = {'splitmelons': 'melons', 'olgafight': 'o_hurt_n', 'being_hit': 'm_hurt_n'}

rows = [json.loads(l) for l in open(pcp)]
ptr = next((r['ptr'] for r in rows if r['ev'] == 'actor' and r['name'] == ACTOR), None)
# the original: icon changes, the actor's GoTo calls, the ticks whose update moved it (a record shows the
# state before its tick's update: a place that differs from the record before it was moved in the tick before)
icons = []; moved = []; gotos = []; credits = []; cur = None; ppos = None; end = 0; seen = False; paid = set()
for r in rows:
    end = max(end, r.get('tick') or 0)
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
        ppos = pos
    elif r['ev'] == 'icon':
        a = r['args']
        if S2:
            if a[0] != ACTOR: continue
            ic = a[1] if isinstance(a[1], str) else ''
        else:
            ic = a[0]
        if ic != cur:
            cur = ic; icons.append((r['tick'], ic))
    elif r['ev'] == 'goto':
        a = r['args']
        if len(a) > 2 and a[1] == ptr and isinstance(a[2], str):
            gotos.append((r['tick'], r.get('ret'), a[2]))
    elif r['ev'] == 'credit':
        # (a record pays once: its second call of a level — 201's `auweh` again in the combo's crash_long,
        # 2403 — adds no rage, 38420 at 2400 and 88180 at 2408 with `owe`'s 50000)
        rec = (r.get('args') or [None])[0] if S2 else None
        if rec is None or rec not in paid:
            credits.append(r['tick'])
        if rec is not None: paid.add(rec)
if S2:
    # (several ICON calls of one tick leave the last one's — what that tick shows: 210's Mother re-checking
    # from her chair, the chair step's icon and the bar's null icon in one tick, 844: no change at all)
    merged = []
    for t, ic in icons:
        if merged and merged[-1][0] == t: merged[-1] = (t, ic)
        else: merged.append((t, ic))
    icons = []
    for t, ic in merged:
        if not icons or icons[-1][1] != ic: icons.append((t, ic))
    # (a null icon first is no change either: the bubble is empty until a step sets one — 211's Mother, whose
    # two steps set none, her chair's bar the null icon in 12)
    if icons and icons[0][1] == '': icons = icons[1:]
pc = []
for i, (t, ic) in enumerate(icons):
    t1 = icons[i + 1][0] if i + 1 < len(icons) else 1e9
    mv = [m for m in moved if t <= m < t1]
    gs = [g for g in gotos if t <= g[0] < t1]
    arr = None
    if gs:
        # (the step's GoTo called again with the walk still under way is the GoTo issued again, not the
        # arrival: 213's picnic step on Olga's `boat` — he moves on within two ticks of it)
        # (the same call site, whatever variant of the object it names by then: the picnic step re-picks
        # picnic_manip once Woody's termites are in)
        reps = [g[0] for g in gs[1:] if g[1] == gs[0][1] and g[0] > gs[0][0]]
        arr = next((t0 for t0 in reps if not [m for m in mv if t0 <= m <= t0 + 2]), reps[0] if reps else None)
        if arr is not None and not [m for m in mv if m < arr]:
            # a GoTo that found him on the hotspot (no move before the step's second run): the stay began
            # with the icon — the step's own actions run between its two GoTo calls (212's bench: `enter`)
            arr = t
    pc.append((t, ic, mv[0] if mv else None, arr, gs[0][2] if gs else ''))
# the port: think changes, the first `moving` and `using` rows after each; the ticks the trick count rose
prows = []; prev = None; fires = []; ptr_n = None; pend = 0
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
    if rt is None: continue
    hud = r.get('hud') or {}
    th = hud.get('think') if ROLE == 'Rottweiler' else hud.get('think_m')
    f = int(round(r['t'] / 0.0166)); pend = f / 5.0 + 1
    key = (th, rt['state'], rt['item'])
    if key != prev:
        prows.append((f / 5.0 + 1, th, rt['state'], rt['item']))
    prev = key
    tr = (r.get('game') or {}).get('tricks')
    if ptr_n is not None and tr != ptr_n:
        # (a tick that pays two records — 212's whip over the spikes — counts twice)
        fires += [f / 5.0 + 1] * max(int(tr or 0) - int(ptr_n or 0), 1)
    ptr_n = tr
po = []; last = None
for i, (t, th, st, item) in enumerate(prows):
    if th != last:
        last = th
        nxt = next((k for k in range(i + 1, len(prows)) if prows[k][1] != th), len(prows))
        mv = next((prows[k][0] for k in range(i, nxt) if prows[k][2] == 'moving'), None)
        us = next((prows[k] for k in range(i, nxt) if prows[k][2] == 'using' and (mv is None or prows[k][0] >= mv)), None)
        po.append((t, th or '', mv, us[0] if us else None, (us[3] if us else item) or ''))
# (no bubble from the start is no change where the original's first ICON is a station's — 201's at 130)
if po and po[0][1] == '' and (S2 or not pc or pc[0][1] != ''):
    po = po[1:]
def f(v, w=7):
    return ('%*.1f' % (w, v)) if v is not None else ' ' * (w - 1) + '-'
def d(a, b):
    return ('%+6.1f' % (a - b)) if a is not None and b is not None else '     -'
def norm(x):
    return ALIAS.get(x, x)
# the alignment: the most pairs of one name in order, and of those the ones nearest in time — the laps repeat
# their names, and the longest common run alone (difflib) pairs a lap with the next one once a visit differs
# (213: the port's first lap left alone, every tick a lap off)
A = [x[1] for x in pc]; B = [norm(x[1]) for x in po]
best = [[(0, 0.0)] * (len(B) + 1) for _ in range(len(A) + 1)]
for i in range(len(A) - 1, -1, -1):
    for j in range(len(B) - 1, -1, -1):
        c = max(best[i + 1][j], best[i][j + 1])
        if A[i] == B[j]:
            m = best[i + 1][j + 1]
            c = max(c, (m[0] + 1, m[1] - abs(pc[i][0] - po[j][0])))
        best[i][j] = c
pairs = []; i = j = 0
while i < len(A) or j < len(B):
    if i < len(A) and j < len(B) and A[i] == B[j]:
        m = best[i + 1][j + 1]
        if best[i][j] == (m[0] + 1, m[1] - abs(pc[i][0] - po[j][0])):
            pairs.append((i, j)); i += 1; j += 1
            continue
    if i < len(A) and (j >= len(B) or best[i][j] == best[i + 1][j]):
        pairs.append((i, None)); i += 1
    else:
        pairs.append((None, j)); j += 1
off = 0; paired = 0; alone_pc = 0; alone_po = 0; legs_off = 0
out = ['%-14s %-22s| PC  icon   move arrive | port  icon   move  using | d icon   move arrive | to PC/port     stay PC/port  | the port\'s item' % ('icon', 'goto')]
for i, j in pairs:
    if i is not None and j is not None:
        t, ic, m0, arr, tg = pc[i]; pt, pth, pmv, pus, pit = po[j]
        tn = pc[i + 1][0] if i + 1 < len(pc) else None
        pn = po[j + 1][0] if j + 1 < len(po) else None
        if t > pend - 1 or pt > end - 1: continue          # past the other side's end
        paired += 1
        if abs(pt - t) > 0.05: off += 1
        a_pc = (arr - t) if arr is not None else None; a_po = (pus - pt) if pus is not None else None
        s_pc = (tn - arr) if tn is not None and arr is not None else None
        s_po = (pn - pus) if pn is not None and pus is not None else None
        if tn is not None and pn is not None and abs((pn - pt) - (tn - t)) > 0.05: legs_off += 1
        if OFF and (a_pc is None or a_po is None or abs(a_pc - a_po) < 0.05) and (s_pc is None or s_po is None or abs(s_pc - s_po) < 0.05):
            continue
        out.append('%-14s %-22s| %7d %6s %6s | %s %s %s | %s %s %s | %5s / %-6s %5s / %-6s | %s' % (
            (ic or '-')[:14], tg[:22], t, m0 if m0 is not None else '-', arr if arr is not None else '-', f(pt), f(pmv), f(pus),
            d(pt, t), d(pmv, m0), d(pus, arr), a_pc if a_pc is not None else '-', ('%.1f' % a_po) if a_po is not None else '-',
            s_pc if s_pc is not None else '-', ('%.1f' % s_po) if s_po is not None else '-', pit))
    elif i is not None:
        t, ic, m0, arr, tg = pc[i]
        if t > pend - 1: continue
        alone_pc += 1
        out.append('%-14s %-22s| %7d %6s %6s |   (the original alone)' % ((ic or '-')[:14], tg[:22], t, m0 if m0 is not None else '-', arr if arr is not None else '-'))
    else:
        pt, pth, pmv, pus, pit = po[j]
        if pt > end - 1: continue
        alone_po += 1
        out.append('%-14s %-22s| %21s | %s %s %s |   (the port alone)  %s' % ((pth or '-')[:14], '', '', f(pt), f(pmv), f(pus), pit))
# the credits, in order
cr = []
for k in range(max(len(credits), len(fires))):
    a = credits[k] if k < len(credits) else None; b = fires[k] if k < len(fires) else None
    if (a is not None and a > pend - 1) or (b is not None and b > end - 1): continue
    cr.append((a, b))
cr_off = sum(1 for a, b in cr if a is None or b is None or abs(b - a) > 0.05)
if not SUM:
    print('\n'.join(out))
    print('credits (PC tick | port tick | port - PC): ' + '  '.join('%s|%s|%s' % (a if a is not None else '-', ('%.1f' % b) if b is not None else '-', d(b, a).strip()) for a, b in cr))
print('%d %s %s: %d icons paired, %d off their tick, %d spans off; alone: PC %d, port %d; credits %d, %d off' % (
    n, tag, ROLE, paired, off, legs_off, alone_pc, alone_po, len(cr), cr_off))
