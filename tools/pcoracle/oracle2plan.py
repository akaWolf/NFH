#!/usr/bin/env python3
"""The oracle run's inputs, as the game itself logged them, as a port plan replaying them at their ticks:
the GameLogicLog's player messages (UseObjectMsg name= / CombineMsg object= object2= / GoToPosMsg room=
position=) become `until <tick/12>` + the port's op on the mobile item, marked `!` (ungated, no dodging: the
PC's inputs at the PC's seconds and nothing else) (the overlay's PCApproach Woody
`obj` inverted; an inventory item x -> IT2_X by the level's TrickItem inventory names), so the port's run
takes the same inputs at the same level seconds and the two traces compare on one clock (cmp_run.py).

    NFH_PROFILE=pc python3 tools/pcoracle/oracle2plan.py <level number> <GameLogicLog00.xml> > plan.txt"""
import json, os, sys, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
n = int(sys.argv[1]); logp = sys.argv[2]
ov = json.load(open(os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)))
items = {}; families = {}
def family(name):
    room, _, base = name.rpartition('/')
    return room, base.split('_')[0]
for e in ov['patches']:
    ap = (e.get('set') or {}).get('PCApproach')
    if ap and 'Woody' in ap and 'obj' in ap['Woody']:
        items.setdefault(ap['Woody']['obj'], e['object'])
        # (the message names the variant the input went to — beachleft/crayfish for the container's
        # item, pond/rake for the rake_ground's: one family)
        families.setdefault(family(ap['Woody']['obj']), e['object'])
if n < 200:
    # Season 1: the items' PC objects by name (pcmap_s1.py — no PCApproach in those overlays)
    sys.path.insert(0, HERE)
    import pcmap_s1
    for it, obj in pcmap_s1.PCMap(n).objs.items():
        items.setdefault(obj, it); families.setdefault(family(obj), it)
def item_of(obj):
    return items.get(obj) or families.get(family(obj))
raw = json.load(open(os.path.join(ROOT, 'levels', 's1' if n < 200 else 's2', 'Level%d.json' % n)))
inv = set(); gives = {}; primes = {}; unlockers = {}; hides = set()
for o in raw['objects'].values():
    d = o.get('data') or {}
    name = (d.get('m_GameObject') or {}).get('name')
    if name and o.get('type') == 'HideItem': hides.add(name)      # the port's `hide` leg: he climbs in and stays
    for k in ('RequiredInventory', 'SecondRequiredInventory', 'PrimedInventoryType', 'DexterityUnlocker'):
        v = d.get(k)
        if isinstance(v, str) and v.startswith('IT'): inv.add(v)
    for e in d.get('InventoryItems') or []:
        inv.add(e['Type']); gives.setdefault(name, e['Type'])
    if d.get('PrimingItem') and gives.get(name):
        primes[d['PrimingItem']['name']] = gives[name]        # the priming station <- the held type it primes
    if isinstance(d.get('DexterityUnlocker'), str) and d['DexterityUnlocker'].startswith('IT2'):
        unlockers[name] = d['DexterityUnlocker']
def it_of(pc):
    cands = [v for v in inv if v.split('_', 1)[-1].lower() == pc.lower()]
    return cands[0] if cands else 'IT2_' + pc.capitalize()
import scene
lv = scene.Level(os.path.join(ROOT, 'levels', 's1' if n < 200 else 's2', 'Level%d.json' % n))
def _room_of(z):
    # Season 2's PCRoom, Season 1's PCWalkRoom: both {room, x1, x2, floor}
    return getattr(z, 'pc_room', None) or getattr(z, 'pc_walk_room', None)
rooms = {_room_of(z)['room']: z for z in lv.zones if _room_of(z)}
def world_x(room, x):
    z = rooms[room]; pr = _room_of(z)
    return z.left + (x - pr['x1']) * (z.right - z.left) / float(pr['x2'] - pr['x1']), z.name
out = []
if logp.endswith('.jsonl'):
    # the oracle's own injections from its trace (`injected`: the plan's leg at its tick; `sneak` legs from
    # their `leg` events) — the port's ops as the plan wrote them, no dependence on the game's log (NFH1
    # stops writing GameLogicLogNN.xml past 99 files: every copy after 02:51 was a stale session's)
    # each input carries the sneaking flag the oracle sent (the auto-sneak's per-input decision, or the
    # plan's on / off): the port's manual toggle before the leg makes its Woody walk as the PC's did —
    # the port's own auto-sneak decides per zone and 109's replay ran the kitchen while the PC's sneaked
    # it (its dog woke in the port alone); a re-issued walk (resneak) is the toggle alone, the port's
    # flag is read live
    # an input the original answered with Woody's `decline` did nothing there (112's skate sent as a
    # plain combination of the room, no click point: declined on the spot): the port must not take it
    # either — its leg's verdict in the runner's `leg` event
    recs = []
    for l in open(logp):
        try: recs.append(json.loads(l))
        except ValueError: continue
    declined = {r.get('leg') for r in recs if r.get('ev') == 'leg' and r.get('why') == 'declined'}
    # an input the original walked him to and never played is the walk alone here — the place its hotspot
    # is, no use: the runner's `timeout` on it AND the original's own `decline` of the item's next input
    # (202's `use` of pond/rake: he stands at its hotspot from 3763 to the run's end, the rake where it was
    # — the weed's combination with the laid rake declined at 5182). A `timeout` alone is the runner's
    # check, not the game's: 205's glasses and 214's cloth were taken (the legs that use them ran), 208's
    # rake and Fifi paid
    timed = {r.get('leg'): r['tick'] for r in recs if r.get('ev') == 'leg' and r.get('why') == 'timeout'}
    wx = {r['tick']: ((r.get('actors') or {}).get('woody') or {}).get('x') for r in recs if r.get('ev') == 'tick'}
    wy = {r['tick']: ((r.get('actors') or {}).get('woody') or {}).get('y') for r in recs if r.get('ev') == 'tick'}
    wa = {r['tick']: ((r.get('actors') or {}).get('woody') or {}).get('anim') for r in recs if r.get('ev') == 'tick'}
    def taken(tick):
        # the inventory types a `take` (or an unlock that takes) had brought him by `tick`: the legs'
        # verdicts, and the containers' `take` actions for the legs the runner timed out on
        got = set()
        for x in recs:
            if x['tick'] > tick:
                break
            if x.get('ev') == 'leg' and x.get('why') in ('ok', 'taken with the unlock'):
                w = (x.get('leg') or '').split()
                if w and w[0].rstrip('!') == 'take' and len(w) > 2:
                    got.add(w[2])
        for x in recs:
            # (a keeper's own `take` of the guarded variant is no pick-up of Woody's: 205's chef and his
            # glasses, shop/glasses_guarded every 152 ticks)
            if x.get('ev') == 'action' and x['tick'] <= tick and len(x.get('args') or []) > 2 \
                    and x['args'][2] == 'take' and not str(x['args'][1]).endswith('_guarded'):
                if item_of(x['args'][1]) in gives:
                    got.add(gives[item_of(x['args'][1])])
                # (a container named after what it holds: pond/lionhead)
                t2 = it_of(x['args'][1].rpartition('/')[2])
                if t2 in inv:
                    got.add(t2)
        return got
    def refused(tick):
        # the types whose `take` the original declined before `tick` — or never played: a leg the runner
        # timed out on whose object is a container (its pick-up is an action of its own, objects.xml's
        # content) and shows no `take` through the leg (never_taken: 205's glasses, sent nine times at
        # the guarded variant's moments)
        return {(x.get('leg') or '').split()[2] for x in recs
                if x.get('ev') == 'leg' and x['tick'] <= tick
                and (x.get('why') == 'declined' or (x.get('why') == 'timeout' and x.get('leg') in never_legs))
                and (x.get('leg') or '').split()[:1] and (x['leg'].split()[0].rstrip('!') == 'take')
                and len(x['leg'].split()) > 2}
    # the `take` legs the runner timed out on that the original never played: {leg: (the object, the
    # first input's tick, the leg's end)} — the object a container, no `take` of its family but a keeper's
    # between the two
    contents = {}
    if n >= 200:
        sys.path.insert(0, HERE)
        try:
            import pcmap
            contents = pcmap.PCMap(n).contents
        except Exception:
            contents = {}
    # (a plan may name one leg twice — 208's mouse, taken again for the second trick: each run of a leg,
    # its inputs up to its verdict, is read apart; {an input's tick: the run})
    runs = []; open_runs = {}
    for r in recs:
        if r.get('ev') == 'injected' and r['step'].get('leg'):
            leg = r['step']['leg']
            if leg not in open_runs:
                open_runs[leg] = {'leg': leg, 'ins': [], 'end': None, 'why': None}
                runs.append(open_runs[leg])
            open_runs[leg]['ins'].append(r)
        elif r.get('ev') == 'leg' and r.get('leg') in open_runs:
            run = open_runs.pop(r['leg'])
            run['end'] = r['tick']; run['why'] = r.get('why')
    run_of = {r['tick']: run for run in runs for r in run['ins']}
    never_taken = {}
    for run in runs:
        leg, end = run['leg'], run['end']
        w = (leg or '').split()
        if run['why'] != 'timeout' or not w or w[0].rstrip('!') != 'take' or len(w) < 3:
            continue
        first = run['ins'][0]
        if first['step'].get('kind') != 'use' or not contents.get(first['step']['args'][0]):
            continue
        obj = first['step']['args'][0]
        if any(r.get('ev') == 'action' and first['tick'] <= r['tick'] <= end and len(r.get('args') or []) > 2
               and r['args'][2] == 'take' and family(str(r['args'][1])) == family(obj)
               and not str(r['args'][1]).endswith('_guarded') for r in recs):
            continue
        never_taken[first['tick']] = (obj, first['tick'], end)
        for r in run['ins']:
            never_taken[r['tick']] = (obj, first['tick'], end)
    never_legs = {run_of[t]['leg'] for t in never_taken}

    # a pick-up sent more than once (the runner's window retries, an opening and the take after it): the
    # input the original played is the one before the family's `take` — the earlier ones are the walk the
    # first of them made, the later ones nothing (205's glasses: sent at 953 and 970 into the chef's
    # window too late to reach them, taken on the 1088 one; the tube box: the opening's click takes the
    # tube, a second click on the open box declined). {leg: {an input's tick: 'take' | 'walk' | None}}
    resent = {}
    for run in runs:
        leg, ins = run['leg'], run['ins']
        w = leg.split()
        if len(ins) < 2 or w[0].rstrip('!') != 'take' or len(w) < 3 or ins[0]['tick'] in never_taken \
                or run['why'] == 'declined':
            continue
        fam = family(ins[0]['step']['args'][0])
        if not any(c for o, c in contents.items() if family(o) == fam):
            continue
        tk = next((r['tick'] for r in recs if r.get('ev') == 'action' and r['tick'] >= ins[0]['tick']
                   and (run['end'] is None or r['tick'] <= run['end'] + 24)
                   and len(r.get('args') or []) > 2 and r['args'][2] == 'take'
                   and family(str(r['args'][1])) == fam and not str(r['args'][1]).endswith('_guarded')), None)
        if tk is None:
            continue
        chosen = max((r['tick'] for r in ins if r['tick'] <= tk), default=None)
        if chosen is None:
            continue
        # (... unless that one came while he was still on his way from the one before — the runner's
        # window retry into a walk under way: the walk and the take are the earlier input's. 210's bra:
        # sent in 581, the walk from 582, sent again in 598 with him 17 px short of the hotspot, the
        # container's `open` in 602 — replayed from 598 the walk set off 17 ticks late)
        order = sorted(r['tick'] for r in ins if r['tick'] <= tk)
        i = order.index(chosen)
        while i > 0 and not (wa.get(order[i]) or '').startswith('ms'):
            i -= 1
        chosen = order[i]
        marks = {}
        walked1 = False
        for r in ins:
            if r['tick'] == chosen:
                marks[r['tick']] = 'take'
            elif r['tick'] < chosen and not walked1 and wx.get(r['tick']) != wx.get(chosen) \
                    and (wa.get(chosen) or '').startswith('ms'):
                marks[r['tick']] = 'walk'; walked1 = True
            else:
                marks[r['tick']] = None
        for r in ins:
            resent[r['tick']] = (marks, chosen)

    def patch_room(e, default):
        # the PC room of the patch's zone — the object's place, not its name's prefix (202's pond/rake
        # lies on the beach: beachright, 1315 / 617)
        z = next((z for z in lv.zones if z.name == e.get('zone')), None)
        pr = _room_of(z) if z is not None else None
        return pr['room'] if pr else default
    def stand_y(tick, x):
        # where the walk an input at `tick` started left him: his y as he next stands on that x (the
        # walk step's check reads the actors' heights, 15 px across — a place off the floor line counts)
        for t in range(tick, tick + 900):
            if wx.get(t) == x and (wa.get(t) or '').startswith('ms'):
                return wy.get(t)
        return None
    def gopc(room, x, tick):
        y = stand_y(tick, int(x))
        return 'gopc %s %d' % (room, int(x)) + (' %d' % y if y is not None else '')
    def unplayed(st, tick):
        end = timed.get(st.get('leg'))
        if end is None or st.get('kind') not in ('use', 'combine') or not st.get('args') or not st.get('to'):
            return None
        obj = st['args'][0]
        words = st['leg'].split()
        item = words[1] if len(words) > 1 else None
        if any(r.get('ev') == 'action' and tick <= r['tick'] <= end and len(r.get('args') or []) > 1
               and r['args'][1] == obj for r in recs):
            return None
        # (... or, for a plain `use`, no action of its object through the leg and he at its hotspot at
        # the leg's end: 208's `use` of the rake and of Fifi — he walks to each, 886 and 1248, and the
        # original plays nothing, no credit of theirs in the run. A `take` shows no action of its own
        # where the pick-up has none — 214's cloth, in his pockets for the glass later — and keeps the
        # decline's test)
        stood = None
        for e in ov['patches']:
            ap = ((e.get('set') or {}).get('PCApproach') or {}).get('Woody')
            if ap and ap.get('obj') == obj and isinstance(ap.get('x'), (int, float)) \
                    and words[0].rstrip('!') == 'use':
                x1 = wx.get(end)
                stood = x1 is not None and abs(x1 - ap['x']) <= 2
        if not stood and not any(r.get('ev') == 'leg' and r.get('why') == 'declined' and r['tick'] >= end
                                 and len(r.get('leg', '').split()) > 1 and r['leg'].split()[1] == item
                                 for r in recs):
            return None
        for e in ov['patches']:
            ap = ((e.get('set') or {}).get('PCApproach') or {}).get('Woody')
            if ap and ap.get('obj') == obj and isinstance(ap.get('x'), (int, float)):
                return gopc(patch_room(e, st['to']), ap['x'], tick)
        return None
    # ... and a declined input he walked to all the same is that walk: the combination's click takes him
    # to the object's hotspot, where the original then declines it (214's code on the wheel with the
    # captain still at it: sent at 10917 with him at the grog, 975, declined at 10923 — and he stands at
    # the wheel's 1065 to the run's end, at the neighbour's place there, not in his way)
    lend = {r.get('leg'): r['tick'] for r in recs if r.get('ev') == 'leg' and r.get('why') == 'declined'}
    def walked(st, tick):
        end = lend.get(st.get('leg'))
        if end is None or st.get('kind') not in ('use', 'combine') or not st.get('args') or not st.get('to'):
            return None
        obj = st['args'][0]
        for e in ov['patches']:
            ap = ((e.get('set') or {}).get('PCApproach') or {}).get('Woody')
            if ap and ap.get('obj') == obj and isinstance(ap.get('x'), (int, float)):
                # (at the hotspot by the verdict, or within a second of it: 202's weed on the laid rake —
                # declined in 5182 with him at the sea's 1150, off again on the next leg from 5190)
                x0 = wx.get(tick)
                x1s = [wx.get(t) for t in range(end, end + 13)]
                if x0 is not None and abs(x0 - ap['x']) > 2 \
                        and any(x1 is not None and abs(x1 - ap['x']) <= 2 for x1 in x1s):
                    return gopc(patch_room(e, st['to']), ap['x'], tick)
        # (... to the hotspot of a variant the overlay has no approach of — the laid rake's, pond/
        # rake_ground: where the verdict finds him standing, off where the input found him. The room is
        # the one his place there lies in, by the overlay's rooms' spans)
        x0, x1, a1 = wx.get(tick), wx.get(end), wa.get(end)
        if x0 is not None and x1 is not None and abs(x1 - x0) > 2 and str(a1 or '').startswith('ms'):
            room = None
            for e in ov['patches']:
                pr = (e.get('set') or {}).get('PCRoom')
                if pr and pr.get('room') == st['to']:
                    room = pr['room']
            cand = [(e.get('set') or {}).get('PCRoom') for e in ov['patches'] if (e.get('set') or {}).get('PCRoom')]
            y1 = wy.get(end)
            near = [pr for pr in cand if pr['x1'] - 60 <= x1 <= pr['x2'] + 60
                    and y1 is not None and abs(y1 - pr['floor']) <= 120]
            if near:
                room = min(near, key=lambda pr: abs(y1 - pr['floor']))['room']
            if room is not None:
                return gopc(room, x1, tick)
        return None
    evs = []; flag = None
    for r in recs:
        if n < 200 and r.get('ev') == 'action' and len(r.get('args') or []) > 2 \
                and r['args'][1] == 'woody' and r['args'][2] == 'decline':
            # Season 1: his `decline` of an input is a job of his — the idle job starts anew behind it —
            # and the port is not given that input (above): the clip alone, in the update the original
            # builds the action in (its animation the update after: the leg runs a tick on, `until`)
            evs.append((r['tick'], 'decline'))
            continue
        if n >= 200 and r.get('ev') == 'action' and len(r.get('args') or []) > 2 \
                and r['args'][1] == 'woody' and r['args'][2] == 'decline':
            # Season 2: the same — the input is not given to the port (above), his walk to the object is
            # (`gopc` / `visit`) and the clip plays where the original played it: its animation is set
            # the update after the action's, the update of the walk's last move (a Season 2 row is the
            # record of its tick: the leg a tick on). The stand it ends in, ms2, is what his next walk
            # leaves (214: the grog's decline at 975, the walk to the wheel 17 px in its first tick)
            evs.append((r['tick'] + 1, 'decline'))
            continue
        if r.get('ev') == 'injected' and r['step'].get('leg'):
            if r['step']['leg'] in declined:
                walk = walked(r['step'], r['tick'])
                if walk is not None:
                    sn = bool(r['step'].get('sneak', False))
                    if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
                    evs.append((r['tick'], walk))
                continue
            st = r['step']; sn = bool(st.get('sneak', False))
            if r['tick'] in never_taken:
                # a pick-up the original never played: the walk its first input made, where it made
                # one (he stands on the object's hotspot at the leg's end), and nothing for the rest
                obj, t1, end = never_taken[r['tick']]
                if r['tick'] != t1:
                    continue
                for e in ov['patches']:
                    ap = ((e.get('set') or {}).get('PCApproach') or {}).get('Woody')
                    if ap and ap.get('obj') == obj and isinstance(ap.get('x'), (int, float)):
                        x0, x1 = wx.get(r['tick']), wx.get(end)
                        y0, y1 = wy.get(r['tick']), wy.get(end)
                        # (... along the floor, or straight up or down to an object over the one he stood
                        # at: 210's octopus from the pool valve, 299 / 564 to 299 / 534)
                        if x0 is not None and x1 is not None and abs(x1 - ap['x']) <= 2 \
                                and (abs(x0 - ap['x']) > 2 or (y0 is not None and y1 is not None and abs(y1 - y0) > 2)):
                            if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
                            # (the port's own walk to the item, no use: `visit` — he stands at the
                            # item's height and his next walk leaves from there, 214's cloth)
                            # (... the place of the leg's end: his height at the input is the object's
                            # he left where the two share an x)
                            evs.append((r['tick'], 'visit %s %s' % (st['leg'].split()[1], gopc(
                                patch_room(e, st['to']), ap['x'], end).split(' ', 1)[1])))
                        break
                continue
            if r['tick'] in resent:
                marks, chosen = resent[r['tick']]
                what = marks.get(r['tick'])
                if what is None:
                    continue
                if what == 'walk':
                    if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
                    evs.append((r['tick'], 'visit %s %s %d %d' % (st['leg'].split()[1], st['to'], wx[chosen], wy[chosen])))
                    continue
            if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
            walk = unplayed(st, r['tick'])
            if walk is not None:
                evs.append((r['tick'], walk)); continue
            # a floor walk is the place the oracle sent him to (GoToPos: room, x) — the plan's own leg
            # (`park Zone02`, `walk x y`) lets the port's harness pick its point, 29 px off on 104
            if st.get('kind') == 'goto' and len(st.get('args') or []) == 2 and not st.get('resneak'):
                evs.append((r['tick'], gopc(st['args'][0], st['args'][1], r['tick'])))
            elif not st.get('resneak'):
                # a combination the original played with an inventory item he never took: the injected
                # CombineMsg names the item and the game's handler does not ask for it (205's tube: the
                # box's take declined at 214, `shop/eelbasket tube` played at 2982) — the port's Woody
                # is handed it for the leg (`give <Type>`, tests/run_tricks.py)
                words = st['leg'].split()
                if st.get('kind') == 'combine' and len(words) > 2 and words[2].startswith('IT') \
                        and words[0].rstrip('!') in ('usewith', 'prime') and words[2] not in taken(r['tick']) \
                        and words[2] in refused(r['tick']) \
                        and any(x.get('ev') == 'action' and x['tick'] >= r['tick'] and len(x.get('args') or []) > 2
                                and x['args'][1] == st['args'][0] and x['args'][2] == st['args'][1]
                                for x in recs):
                    evs.append((r['tick'], 'give %s' % words[2]))
                evs.append((r['tick'], st['leg']))
    # a bare click on the valve that ships open (113's ValveMain, MainValveOpen) is one click on the
    # PC whatever it leaves — shut or open — where the port's `use` clicks on until the item is tricked
    toggles = {(o.get('data') or {}).get('m_GameObject', {}).get('name') for o in raw['objects'].values()
               if isinstance((o.get('data') or {}).get('m_GameObject'), dict) and (o.get('data') or {}).get('MainValveOpen')}
    if n >= 200:
        evs.sort(key=lambda e: e[0])      # (a decline's leg is a tick behind its record: stable, by tick)
    for tick, leg in evs:
        words = leg.split()
        if words[0].rstrip('!') == 'use' and len(words) > 1 and words[1] in toggles:
            words[0] = 'click!'
        out.append('until %.4f' % (tick / 12.0))
        out.append(' '.join([words[0] if words[0] == 'sneak' else words[0].rstrip('!') + '!'] + words[1:]))
    s = ''
else:
    s = open(logp, 'rb').read().decode('utf-16')
t = None; t0 = None
for l in s.split('\n'):
    l = l.strip()
    if l.startswith('<time value='): t = int(l.split('"')[1])
    elif '<StartLevelMsg' in l and t0 is None: t0 = t
    elif l.startswith('<UseObjectMsg') or l.startswith('<CombineMsg') or l.startswith('<GoToPosMsg'):
        a = dict(re.findall(r'(\w+)="([^"]*)"', l)); tick = t - (t0 or 0)
        out.append('until %.4f' % (tick / 12.0))
        if l.startswith('<UseObjectMsg'):
            it = item_of(a['name'])
            if not it: out.append('# no item for %s' % a['name'])
            elif gives.get(it): out.append('take! %s %s' % (it, gives[it]))
            elif it in hides: out.append('hide! %s' % it)
            else: out.append('use! %s' % it)
        elif l.startswith('<CombineMsg'):
            it = item_of(a['object']); held = it_of(a['object2']) if a.get('object2') else None
            if not it: out.append('# no item for %s' % a['object'])
            elif held is None:
                # no second object: the GUI's click on a single-object combination — a tool-less dexterity
                # unlock (203's handbag, 205's duck cage) or a bare trick (101's TV, lir/twistedantenna <- lir/tv)
                if it in unlockers:
                    out.append('unlock! %s' % it)
                    if gives.get(it): out.append('take! %s %s' % (it, gives[it]))
                else: out.append('use! %s' % it)
            elif primes.get(it) == held: out.append('prime! %s %s' % (it, held))
            elif unlockers.get(it) == held:
                # (the PC's combination takes the item as its game is won; the port's SearchItem wants
                # the take click after its unlock — right after, no clock)
                out.append('unlock! %s %s' % (it, held))
                if gives.get(it): out.append('take! %s %s' % (it, gives[it]))
            else: out.append('usewith! %s %s' % (it, held))
        else:
            wx, zone = world_x(a['room'], int(a['position'].split('/')[0]))
            out.append('park! %s   # x %.3f' % (zone, wx))
print('# replayed from %s (tools/pcoracle/oracle2plan.py)' % os.path.basename(logp))
if n < 200 and logp.endswith('.jsonl'):
    # Season 1: Woody's idle clips as the run drew them (game.exe's idle job, fcn.00479040: one of two by
    # the level's generator) — the port's draws are then the run's own (`option idles`)
    names = {'idle1': 'IdleClock', 'idle2': 'IdleKnock'}
    idles = []
    for l in open(logp):
        if '"action"' not in l or '"woody"' not in l:
            continue
        try: r = json.loads(l)
        except ValueError: continue
        a = r.get('args') or []
        if r.get('ev') == 'action' and len(a) > 2 and a[1] == 'woody' and a[2] in names:
            idles.append(names[a[2]])
    if idles:
        print('option idles %s' % ','.join(idles))
# the run's seed of the level's generator, from the gamelog the original wrote beside the trace (Season 2:
# `<level value= seed=>`, GameLogic's level constructor) — the port's reactions are then the run's own picks
glog = os.path.join(os.path.dirname(logp), os.path.basename(logp).replace('oracle_', 'gamelog_', 1).replace('.jsonl', '.xml'))
if n >= 200 and os.path.exists(glog):
    import re
    m = re.search(rb'<level [^>]*seed="(\d+)"', open(glog, 'rb').read(4096).replace(b'\x00', b''))
    if m:
        print('option seed %s' % m.group(1).decode())
print('\n'.join(out))
until = next((a[len('--until='):] for a in sys.argv if a.startswith('--until=')), None)
if until:
    print('until %s' % until)          # the run goes on to the clock: an idle lap's record after the park
