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
                x0, x1 = wx.get(tick), wx.get(end + 12)
                if x0 is not None and x1 is not None and abs(x1 - ap['x']) <= 2 and abs(x0 - ap['x']) > 2:
                    return gopc(patch_room(e, st['to']), ap['x'], tick)
        return None
    evs = []; flag = None
    for r in recs:
        if r.get('ev') == 'injected' and r['step'].get('leg'):
            if r['step']['leg'] in declined:
                walk = walked(r['step'], r['tick'])
                if walk is not None:
                    sn = bool(r['step'].get('sneak', False))
                    if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
                    evs.append((r['tick'], walk))
                continue
            st = r['step']; sn = bool(st.get('sneak', False))
            if sn != flag: evs.append((r['tick'], 'sneak on' if sn else 'sneak off')); flag = sn
            walk = unplayed(st, r['tick'])
            if walk is not None:
                evs.append((r['tick'], walk)); continue
            # a floor walk is the place the oracle sent him to (GoToPos: room, x) — the plan's own leg
            # (`park Zone02`, `walk x y`) lets the port's harness pick its point, 29 px off on 104
            if st.get('kind') == 'goto' and len(st.get('args') or []) == 2 and not st.get('resneak'):
                evs.append((r['tick'], gopc(st['args'][0], st['args'][1], r['tick'])))
            elif not st.get('resneak'): evs.append((r['tick'], st['leg']))
    # a bare click on the valve that ships open (113's ValveMain, MainValveOpen) is one click on the
    # PC whatever it leaves — shut or open — where the port's `use` clicks on until the item is tricked
    toggles = {(o.get('data') or {}).get('m_GameObject', {}).get('name') for o in raw['objects'].values()
               if isinstance((o.get('data') or {}).get('m_GameObject'), dict) and (o.get('data') or {}).get('MainValveOpen')}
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
print('\n'.join(out))
until = next((a[len('--until='):] for a in sys.argv if a.startswith('--until=')), None)
if until:
    print('until %s' % until)          # the run goes on to the clock: an idle lap's record after the park
