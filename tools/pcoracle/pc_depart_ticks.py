#!/usr/bin/env python3
"""The ticks a Season 2 actor stands after a station's last animation before its next walk's first move,
read off an oracle trace — a listing. They are the stay's own last ticks: the sequence's last element's done
tick, the passing steps after it, the tick of the step that sets the next ICON and pushes its GoTo; the walk
itself starts with no stand (the mover's first move the tick after the GoTo — tools/pcref/lap_model_s2.py
_flow, _walk_shares). Until 2026-10-18 the tool wrote them into the overlays as PCDepartTicks and PCStart
`depart`, stood out before the walk on top of the stays that already carried them; those keys are withdrawn
(the frame-level replays of the arm runs: every untricked walk of the thirteen levels on its ticks without
them).

    python3 tools/pcoracle/pc_depart_ticks.py 202 ~/nfh-bench/wine/logs/oracle_cn_b1_idle.jsonl

Per actor (the trace's neighbor / olga / mother / kid names, the port's roles) and station (the PC object
the actor's previous GoTo walked to, the mobile item whose PCApproach for the role names that object's
family): the stand ticks of each exit seen and the most frequent one."""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pcref')); sys.path.insert(0, HERE)
import pcmap

STANDS = ('ms0', 'ms1', 'ms2', 'ms3')
WALKS = ('mg0', 'mg1', 'mg2', 'mg3', 'mr0', 'mr1', 'mr2', 'mr3')   # the walk and run gaits
ROLES = {'neighbor': 'Rottweiler', 'olga': 'Olga', 'mother': 'Mother', 'kid': 'Kid', 'fifi': 'Fifi'}

def family(name):
    room, _, base = name.rpartition('/')
    return room, base.split('_')[0]


def actor_gotos(rows, role_ticks, gotos, role='neighbor', rooms=None):
    """the actor's walks' targets as (tick, target): the `goto` records of the actor's object — the trace's
    `actor` record names it (the path finder's registration), else the pointer whose targets' rooms agree
    most with the rooms the actor's walks end in (`rooms`: {zone: PCRoom} of the level — the room of a
    target is its name's prefix, the room of a position the PCRoom whose x range and floor hold it), else
    (Season 1: no GoTo hook) the first DoAction on a room/object within four ticks after an arrival"""
    WALKS_ = ('mg0', 'mg1', 'mg2', 'mg3', 'mr0', 'mr1', 'mr2', 'mr3')
    firsts = []; last = None
    for t, ptr, target in gotos:
        if (ptr, target) != last: firsts.append((t, ptr, target)); last = (ptr, target)
    named = [r for r in rows if r.get('ev') == 'actor' and r.get('name') == role and r.get('ptr')]
    mine = named[0]['ptr'] if named else None
    if mine is None and firsts:
        # the walks' ends: the last walk tick before a stand or another animation
        ends = []
        for i in range(1, len(role_ticks)):
            if role_ticks[i - 1][1] in WALKS_ and role_ticks[i][1] not in WALKS_:
                ends.append(role_ticks[i - 1])
        def room_of(x, y):
            for z, pr in (rooms or {}).items():
                if pr['x1'] - 150 <= x <= pr['x2'] + 150 and abs(y - pr['floor']) <= 200: return pr['room']
            return None
        score = {}
        for t, ptr, target in firsts:
            e = next((e for e in ends if e[0] >= t), None)
            if e is None: continue
            if room_of(e[2], e[3]) == target.split('/')[0]: score[ptr] = score.get(ptr, 0) + 1
        if score: mine = max(score, key=score.get)
    if mine is not None:
        return [(t, target) for t, ptr, target in firsts if ptr == mine]
    # the fallback: arrivals and the actions right after them
    actions = [(r['tick'], r['args'][1]) for r in rows if r['ev'] == 'action' and isinstance(r['args'][1], str) and '/' in r['args'][1]]
    out = []; walking = False; start = None
    for t, anim, x, y in role_ticks:
        if anim in WALKS_:
            if not walking: start = t
            walking = True
        elif walking:
            walking = False
            a = next((obj for at, obj in actions if t <= at <= t + 4), None)
            if a: out.append((start if start is not None else t, a))
    return out

ROOMS = {}        # the level's {zone: PCRoom}, set by main for the attribution of the walks' targets
def exits(rows, role):
    """(station object left, after-anim, stand ticks) per walk start of the actor"""
    ticks = []; gotos = []
    for r in rows:
        if r['ev'] == 'tick':
            a = r['actors'].get(role)
            if a: ticks.append((r['tick'], a['anim'], a['x'], a['y']))
        elif r['ev'] == 'goto' and isinstance(r['args'][2], str):
            gotos.append((r['tick'], r['args'][1], r['args'][2]))
    firsts = [(t, None, target) for t, target in actor_gotos(rows, ticks, gotos, role, ROOMS.get('rooms'))]
    out = []; i = 0; station = None
    while i < len(ticks):
        t, anim, x, y = ticks[i]
        if anim in WALKS:
            j = i
            while j < len(ticks) and ticks[j][1] in WALKS and (ticks[j][2], ticks[j][3]) == (x, y): j += 1
            move = ticks[j][0] if j < len(ticks) else None
            k = i - 1
            while k >= 0 and ticks[k][1] in STANDS: k -= 1
            after = ticks[k][1] if k >= 0 else '-'
            end = ticks[k + 1][0] if k + 1 < len(ticks) else t
            if after not in WALKS and after != '-' and move is not None and station is not None \
                    and not after.startswith(('fight', 'shout', 'fear', 'respawn')):
                # (a catch's fight is no station exit: the run's Woody stood in the lap's way)
                out.append((station, after, move - end))
            elif station is None and move is not None and not out and i == 0 or (station is None and move is not None and not out and after == '-'):
                # the level start: the first GoTo's dispatch, the stand before the first move
                out.append(('(start)', '-', move - 1))          # from the level's first tick
            # the walk's GoTo: the actor's last GoTo record up to the first move (a hideout's leave runs
            # under a GoTo given before it) — its target is the station left at the next exit
            g = [gt for gt in firsts if gt[0] <= (move if move is not None else t) + 2]
            station = g[-1][2] if g else station
            while i < len(ticks) and ticks[i][1] in WALKS: i += 1
            continue
        i += 1
    return out

def main(argv):
    n = int(argv[1]); rows = [json.loads(l) for l in open(os.path.expanduser(argv[2]))]
    m = pcmap.PCMap(n)
    ov_path = os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)
    ov = json.load(open(ov_path))
    ROOMS['rooms'] = {e['object']: e['set']['PCRoom'] for e in ov['patches'] if (e.get('set') or {}).get('PCRoom')}
    # the stations by role: the item whose PCApproach for the role names the object's family
    stations = {}
    for e in ov['patches']:
        ap = (e.get('set') or {}).get('PCApproach') or {}
        for role, d in ap.items():
            if isinstance(d, dict) and d.get('obj'):
                stations.setdefault(role, {})[family(d['obj'])] = e['object']
    for pc_role, role in ROLES.items():
        ex = exits(rows, pc_role)
        if not ex: continue
        by = collections.defaultdict(list)
        for station, after, stand in ex:
            by[station].append((after, stand))
        for station, lst in sorted(by.items()):
            stands = collections.Counter(s for a, s in lst)
            val = stands.most_common(1)[0][0]
            item = '(the level start)' if station == '(start)' else stations.get(role, {}).get(family(station))
            print('%-10s %-34s %-26s stands %s -> %d' % (role, station, item or '(no item)', dict(stands), val))

if __name__ == '__main__':
    main(sys.argv)
