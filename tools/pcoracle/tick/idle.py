#!/usr/bin/env python3
"""idle.py [--all] [<level>:<tag> ...] — Woody's idle clips of Season 1 on one clock (runs/s1_all_runs.txt by default):
the original's runs of records in idle1 / idle2 (game.exe's idle job, fcn.00479040 — the update the animation is set
in = the first record's tick - 1, the animation before it, the records since his last other change) paired with the
port's rows whose Woody animation is an idle clip (replay<n>_<tag>/s1_Level<n>/state.jsonl made with
NFH_STATE_EVERY=1: tick = row / 5 + 1 shows the state after that update) — the start and the length, port minus PC. A
length is compared where the original's clip ran whole and the port drew the same one (a replay made by
tools/pcoracle/oracle2plan.py draws the run's own: `option idles`); a port clip after the original's trace ended is
none of its. Prints the pairs that are off (all with --all) and a line a run; the last line the totals and the start
differences by the animation before."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'pcref'))
import canon
H = os.environ.get('NFH_BENCH') or os.path.expanduser('~/nfh-bench')
ALL = '--all' in sys.argv
runs = [a for a in sys.argv[1:] if not a.startswith('--')] or open(H + '/runs/s1_all_runs.txt').read().split()
tot = off = alone_pc = alone_po = 0
kinds = {}
for spec in runs:
    n, tag = spec.split(':'); n = int(n)
    folder = canon.pc_level(n)['folder']
    pcp = '%s/wine/logs1/oracle_%s_%s.jsonl' % (H, folder, tag)
    pod = '%s/runs/replay%d_%s/s1_Level%d/state.jsonl' % (H, n, tag, n)
    if not os.path.exists(pcp) or not os.path.exists(pod):
        print(spec, 'missing'); continue
    pc = []; prev = None; since = None; end_tick = 0
    for l in open(pcp):
        r = json.loads(l)
        if r['ev'] != 'tick': continue
        end_tick = r['tick']
        a = r['actors'].get('woody')
        if not a: continue
        an = a.get('anim')
        if an != prev:
            if an in ('idle1', 'idle2'):
                pc.append([r['tick'] - 1, None, an, prev, since])
            elif prev in ('idle1', 'idle2') and pc:
                pc[-1][1] = r['tick'] - 1
            if an not in ('idle1', 'idle2'):
                since = r['tick'] - 1
            prev = an
    po = []; prev = None
    for i, l in enumerate(open(pod)):
        r = json.loads(l)
        an = r['woody'].get('anim') or ''
        t = i / 5.0 + 1
        idle = an.startswith('Idle')
        if an != prev:
            if idle: po.append([t, None, an, prev])
            elif prev is not None and po and po[-1][1] is None: po[-1][1] = t
            prev = an
    used = set(); bad = 0; lines = []
    for a in pc:
        q = None
        for j, b in enumerate(po):
            if j not in used and abs(b[0] - a[0]) <= 60 and (q is None or abs(b[0] - a[0]) < abs(po[q][0] - a[0])):
                q = j
        tot += 1
        if q is None:
            alone_pc += 1; bad += 1
            lines.append('   PC %6d..%-6s %-5s after %-6s (+%s): no port clip' % (a[0], a[1], a[2], a[3], a[0] - a[4] if a[4] is not None else '?'))
            continue
        used.add(q); b = po[q]
        ds = b[0] - a[0]
        dl = ((b[1] - b[0]) - (a[1] - a[0])) if (a[1] is not None and b[1] is not None) else 0.0
        same = (a[2] == 'idle1') == (b[2] == 'IdleClock')
        full = a[1] is not None and (a[1] - a[0]) == (31 if a[2] == 'idle1' else 22)
        if not full or not same:
            dl = 0.0                       # (cut by a job or the run's end, or the other clip of the draw)
        k = kinds.setdefault(a[3], {}); k[round(ds, 1)] = k.get(round(ds, 1), 0) + 1
        isbad = abs(ds) > 0.01 or abs(dl) > 0.01
        bad += isbad
        if isbad or ALL:
            lines.append('   PC %6d..%-6s %-5s after %-6s (+%s) | port %8.1f..%-8s %-9s | start %+.1f length %+.1f' % (
                a[0], a[1], a[2], a[3], a[0] - a[4] if a[4] is not None else '?', b[0], '%.1f' % b[1] if b[1] else '-', b[2], ds, dl))
    for j, b in enumerate(po):
        if j not in used and b[0] <= end_tick - 1:      # (a clip after the original's trace ended is none of its)
            alone_po += 1; bad += 1
            lines.append('   port %8.1f..%-8s %-9s after %s: no PC clip' % (b[0], '%.1f' % b[1] if b[1] else '-', b[2], b[3]))
    off += bad
    print('%s: %d clips of the original, %d of the port, %d off' % (spec, len(pc), len(po), bad))
    for ln in lines: print(ln)
print('idle clips: %d of the original, %d off or alone (PC alone %d, port alone %d); start differences by the animation before: %s' % (
    tot, off, alone_pc, alone_po, {k: dict(sorted(v.items())) for k, v in sorted(kinds.items(), key=lambda x: str(x[0]))}))
