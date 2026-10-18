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
moved = []; ppos = None; pos_at = {}; seen = False; pflags = 0; last_tick = 0; first_tick = None
ALLMOVES = bool(os.environ.get('ALLMOVES'))
for l in open(pcp):
    r = json.loads(l)
    if r['ev'] == 'tick':
        last_tick = r['tick']
        a = r['actors'].get(ACTOR)
        if a is not None and first_tick is None: first_tick = r['tick']
        pos = (a['x'], a['y']) if a else None
        if pos is not None and ppos is not None and pos != ppos and a.get('anim') != 'inv' \
                and (ALLMOVES or (a.get('flags', 0) | pflags) & 0x80000):
            # (a walk's move: the mover's flag 0x80000 up on one side of it — an action's translation
            # moves the actor with the flag down: 205's ski ride, a slip's slide)
            moved.append(r['tick'] - 1)
        elif pos is not None and ppos is None and seen and a.get('flags', 0) & 0x80000:
            # (an actor the records first show under way — 201's neighbour from the bridge, its Woody after
            # the welcome box: the moving flag up, the tick before made its first move)
            moved.append(r['tick'] - 1)
        seen = True
        if pos: pos_at[r['tick']] = pos
        ppos = pos
        pflags = a.get('flags', 0) if a else 0
pc = []
for m in moved:
    if pc and m - pc[-1][1] <= GAP: pc[-1][1] = m
    else: pc.append([m, m])
po = []; prev = None; start = None; item = None; pheld = False
for l in open(os.path.join(pod, 'state.jsonl')):
    r = json.loads(l)
    if ROLE == 'Woody':
        # (Woody: his pawn's own state — a walk from `idle` to `idle`, the climb to an item with it, and a
        # back door's: the walk up to its hotspot before the door's clips and the run down to the far floor
        # after them are the movement's own steps on the original; a scene's pause cuts it as it cuts the
        # original's moves, and so does a tick the walk step's check stops — the recorder's `pc_stop`)
        w = r['woody']
        held = 'Woody' in ((r.get('hud') or {}).get('frozen') or ())
        rt = {'state': 'paused' if held else ('stood' if w.get('pc_stop') else
                                             'moving' if w['state'] in ('walk', 'item_climb', 'door_climb', 'descend')
                                             else w['state']),
              'item': w.get('anim')}
    else:
        rt = next((x for x in r['routines'] if x['role'] == ROLE), None)
        if rt is not None and rt.get('pc_stop') and rt.get('pstate') == 'walk':
            # (a tick the walk step's check stops — the mover's flag down, no move on the original: a first
            # step held at its station is no walk yet, a held one inside a walk parts it as it parts the
            # original's moves)
            rt = dict(rt, state='stood', held=True)
        elif rt is not None and rt['state'] == 'moving' and rt.get('pstate') == 'idle' and not rt.get('pc_run'):
            # (a walk is over where the pawn has stopped: a co-actor's run to her fight stands its step's
            # last tick out beside him, the routine's move with it)
            rt = dict(rt, state='stood')
        elif rt is not None and rt['state'] in ('idle', 'using') and rt.get('pstate') in ('walk', 'door_climb', 'door_anim', 'descend', 'item_climb'):
            # (a walk a lesson's script moves the pawn by, its routine not started: 206's Mother to her chair
            # and to her fight; a walk inside a station's flow — a tricked visit's repair, to the repaired
            # object, the way back to the station after a SHOUT. `own`: the pawn's own state, which its
            # first frame of the walk sets — the second of the tick it moves in, where a walk the routine
            # sets off shows from the tick's first)
            rt = dict(rt, state='moving', own=True)
    if rt is None: continue
    f = int(round(r['t'] / 0.0166)); t = f / 5.0 + 1
    st = rt['state']
    if st != prev:
        if st == 'moving':
            # (a state Woody's own frame sets in the last frame of a tick — the run down from a back door
            # as its strip ends — moves from the next tick's first)
            start = float(int(t) + 1) if (ROLE == 'Woody' and abs(t - int(t) - 0.8) < 0.01) else t
            if (rt.get('own') or pheld) and abs(t - int(t) - 0.2) < 0.01:
                # (... and a step the check held goes on in the pawn's own turn, the second frame of its tick)
                start = float(int(t))
        elif prev == 'moving' and start is not None:
            # (Woody arrives in the last frame of his last move's tick: the original's arrival tick is the next)
            te = float(int(t) + 1) if (ROLE == 'Woody' and abs(t - int(t) - 0.8) < 0.01) else t
            if rt.get('held') and abs(t - int(t) - 0.2) < 0.01:
                te = float(int(t))        # (held in the pawn's own turn of the tick after its last move's)
            po.append((start, te, rt['item'], st)); start = None
    prev = st; pheld = bool(rt.get('held'))
if prev == 'moving' and start is not None:
    # (a walk the replay's end cut: the original's run ends there too — the starts alone are compared)
    po.append((start, None, rt['item'] if rt else '', 'cut'))
# (paired by time: the original's runs of moves inside one walk of the port's are that walk's legs — a door
# pass stands the actor between two of them, its clips inside one `moving` of the port's; a run the port
# plays as a clip's part — a co-actor's way to her fight — pairs with nothing)
used = set(); rows = []
for b in po:
    hi = b[1] if b[1] is not None else 1e9
    legs = [i for i, a in enumerate(pc) if a[1] + 1 > b[0] - 0.01 and a[0] < hi + 0.01 and i not in used]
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
        if b[1] is None:
            continue                      # (begun after the original's trace ended)
        if first_tick is not None and b[1] <= first_tick + 0.01:
            continue                      # (over before the original's first record of the actor)
        alone_po += 1
        out.append('  PC %6s  %-6s  %4s  %-28s | port %8.1f..%-8.1f (%6.1f) %-18s %-6s | (the port alone)' % (
            '-', '-', '', '', b[0], b[1], b[1] - b[0], b[2] or '', b[3]))
        continue
    if b[1] is None:
        ds = b[0] - a0
        off += 1 if abs(ds) > 0.01 else 0
        out.append('  PC %6s..%-6s (%4s) %-28s | port %8.1f..(the run\'s end)          %-18s %-6s | start %+.1f' % (
            a0, a1, a1 - a0, place, b[0], b[2] or '', b[3], ds))
        continue
    ds, de = b[0] - a0, b[1] - a1
    if a1 >= last_tick:
        de = 0.0                          # (the original's trace ends on the way: the start alone)
    off += 1 if (abs(ds) > 0.01 or abs(de) > 0.01) else 0
    out.append('  PC %6s..%-6s (%4s) %-28s | port %8.1f..%-8.1f (%6.1f) %-18s %-6s | start %+.1f end %+.1f%s' % (
        a0, a1, a1 - a0, place, b[0], b[1], b[1] - b[0], b[2] or '', b[3], ds, de,
        ('  (%d legs: %s)' % (len(legs), ' '.join('%d..%d' % (pc[i][0], pc[i][1] + 1) for i in legs))) if len(legs) > 1 else ''))
print('\n'.join(out))
print('%d %s %s: %d walks paired, %d off their ticks; alone: PC %d, port %d' % (n, tag, ROLE, len(po) - alone_po, off, alone_pc, alone_po))
