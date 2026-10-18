#!/usr/bin/env python3
"""Woody's trick actions from the PC data into the Season 1 overlays.

    python3 tools/pcref/pc_woody.py            # write PCWoodySeconds
    python3 tools/pcref/pc_woody.py --show     # print them only

A Season 1 trick is a combination of combine.xml — the object and the
inventory item it takes (`<ingredient>`s), the tricked object its name — and
Woody plays it as the object's action of his named after the inventory item
(lir/sofa's `fartbag`, kit/binoculars' `superglue`), or `use` where the trick
takes no item (lir/tv's twisted antenna); the action lasts the ACTION step's
step (lap_model.Level.job_ticks: the record's time as Loader.dll stores it —
time="N", or the longer oneshot animation less one — plus the step's start and
the timer's last update). The mobile item of each trick is
tools/pcref/pc_reactions.py's TABLE (its PC tricked object); the overlay entry
PCWoodySeconds maps the mobile inventory type Woody holds (RequiredInventory,
SecondRequiredInventory) — or `use` — to the seconds, and World.woody_use
plays the remaster's use clip at the pace that lasts them. A trick laid on a
room's floor (the combination of the room and the banana or the marbles:
kit/groundbanana <- kit + banana) is Woody's own `laydown` (generic/objects.xml,
the ACTION step game.exe builds at 0x44b109-0x44b141), the remaster's
TakeGround items. Season 2 (GameLogic.dll) plays the same records as a
DoActions job on Woody's queue, the Loader's time + 2 ticks
(lap_model_s2.Data.job_ticks); its tricks are paired by the inventory the
mobile item takes (the trick combination holding it, as tools/pcref/coins.py
does), a combination with a mini-game left to the game (PCMinigameTicks).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon         # noqa: E402
import lap_model     # noqa: E402
import pc_reactions  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))


def combinations(L):
    text = canon.read(os.path.join(lap_model.X, L.folder, 'combine.xml'))
    out = {}
    for m in re.finditer(r'<combination name="([^"]+)"[^>]*>(.*?)</combination>', text, re.S):
        out[m.group(1)] = re.findall(r'<ingredient name="([^"]+)"', m.group(2))
    return out


def mobile_items(n):
    """{item name: (component, [required inventory types], Woody's use clip)} of the
    mobile level"""
    d = json.load(open('%s/levels/s1/Level%d.json' % (ROOT, n)))['objects']
    out = {}
    for o in d.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        if o.get('type') in ('TrickItem', 'Drawing', 'Rake', 'Toilet', 'Television') and nm:
            # (the compound trick's second item too: 114's gun takes the
            # cork on its own `cork` action — bas/gun's, time 23)
            out[nm] = (o['type'], [x for x in (dd.get('RequiredInventory'), dd.get('SecondRequiredInventory'),
                                               dd.get('CompoundRequiredInventory') if dd.get('Compound') else None)
                                   if x and x != 'IT_NONE'], dd.get('Animation'))
    return out


# the whistles' pets by level and item (woody_seconds): PCWhistlePet
WHISTLE = {}
# Woody's animation after each of those actions, {level: {item: {key: anim}}}
# (woody_seconds): the record's actornextanim — `smile` after a trick, the
# object's own standing one after a take (ms0, ms3, ms1), ms2 out of a hideout
# — PCWoodyNext. Season 1's mover takes its first move's `start` px from ms1
# or ms3 alone (game.exe 0x47ccce, 0x47cd88; runtime/pcprofile.py
# s1_start_ok): where he stands after his action decides the walk's ticks
NEXT = {}


# the container step's update that puts the content into Woody's inventory
# (_container)
PICK = 1
# the inventory a container takes by the remaster's own rule, no field of the
# item naming it: Level108's locked first aid opens with the key from the
# bedroom's drawer (Item.cs:1407-1413) — the PC's toi/firstaid <-
# toi/firstaid_locked + key
UNLOCKS = {108: {'FirstAid': 'IT_Key'}}


def _container(L, objs, take):
    """a container's seconds for Woody: his GOTO's follow-up is the `open`
    (an ACTION step of its own, two ticks at time 0), then the `take` — and
    with nothing left in it his `surprise` (generic/objects.xml: `lose`, time
    auto) in the take's place. The step is game.exe's 0x47ee40, a state a
    visit of its update: 0 the `open`, 1 the `take` or the `surprise`, 2 —
    after a take alone — the content into his inventory (fcn.0047e720 /
    fcn.0047ec60 at 0x47f107-0x47f139), answering "not done", 4 its end; the
    `surprise` goes from 1 to 4. So a take holds his queue an update longer
    than its actions (PICK). The originals' runs: open in the arrival's
    tick, take0 two ticks on for its 20; a click made during a take walked
    two records after his standing animation came back on all 16 of them
    (111: take0's last record 1793, ms3 from 1794, the move in 1796's), one
    record after it on the 5 made during the `lose` (106: ms2 from 790, the
    move in 791's; the emptied drawer's open at 755, `surprise` called at
    757, a click made at 770 walked from 772)"""
    op = {L.job_ticks(o, 'open', actor='woody') for o in objs}
    op.discard(None)
    o = op.pop() if len(op) == 1 else 0
    vals = {'use': round((o + take + PICK) / lap_model.TICK, 3)}
    notes = ['use <- %s open %d + take %d + the pick %d ticks' % ('/'.join(objs), o, take, PICK)]
    sur = L.job_ticks('woody', 'surprise', actor='woody')
    if sur is not None:
        vals['empty'] = round((o + sur) / lap_model.TICK, 3)
        notes.append('empty <- open %d + woody surprise %d ticks' % (o, sur))
    return vals, notes


def _next(L, obj, action):
    r = L._record(obj, action, 'woody') if obj else None
    if r is None:
        return None
    return r[0].get('actornextanim') or r[0].get('actoranim')


def woody_seconds(n):
    """{item: ({key: seconds}, notes)}: the PC action Woody plays for each mobile
    inventory type the item takes (or `use`)"""
    L = lap_model.Level(n)
    combos = combinations(L)
    items = mobile_items(n)
    out = {}
    for item, spec in sorted(pc_reactions.TABLE.get(n, {}).items()):
        if item not in items:
            continue
        ing = combos.get(spec['pc'])
        if not ing:
            continue
        base = next((i for i in ing if '/' in i), None)
        invs = [i for i in ing if '/' not in i]
        if base is None:
            continue
        vals = {}
        notes = []
        kind, req, _clip = items[item]
        for t in req:
            name = canon.norm(t)
            cands = [name] + [i for i in invs if i != name]
            for nm in cands:
                v = L.job_ticks(base, nm, actor='woody')
                if v is not None:
                    vals[t] = round(v / lap_model.TICK, 3)
                    notes.append('%s <- %s %s %d ticks' % (t, base, nm, v))
                    nx = _next(L, base, nm)
                    if nx:
                        NEXT.setdefault(n, {}).setdefault(item, {})[t] = nx
                    break
        if not req:
            used = 'use'
            v = L.job_ticks(base, 'use', actor='woody')
            if v is None and invs:
                used = invs[0]
                v = L.job_ticks(base, invs[0], actor='woody')
            if v is not None:
                vals['use'] = round(v / lap_model.TICK, 3)
                notes.append('use <- %s %d ticks' % (base, v))
                nx = _next(L, base, used)
                if nx:
                    NEXT.setdefault(n, {}).setdefault(item, {})['use'] = nx
        if vals:
            out[item] = (kind, vals, notes)
    # the containers: Woody's `take` from the PC object whose `<content>`s are the
    # remaster's SearchItem's inventory (open and close are 0 ticks for him: a
    # one-frame oneshot of his and none of the object's) — take0/1/3 18 ticks,
    # take_low0 11, take_high 14
    d = json.load(open('%s/levels/s1/Level%d.json' % (ROOT, n)))['objects']
    ob = canon.read(os.path.join(lap_model.X, L.folder, 'objects.xml'))
    contents = {}
    for om in re.finditer(r'<object name="([^"]+)"[^>]*>(.*?)</object>', ob, re.S):
        cs = {canon.norm(c) for c in re.findall(r'<content name="([^"]+)"', om.group(2))}
        if cs:
            contents[om.group(1)] = cs
    for o in d.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        if o.get('type') != 'SearchItem' or not nm or nm in out:
            continue
        invs = {canon.norm(i.get('Type')) for i in (dd.get('InventoryItems') or [])
                if isinstance(i, dict) and i.get('Type')}
        if not invs:
            continue
        cands = [obj for obj, cs in contents.items() if invs & cs]
        ticks = {L.job_ticks(obj, 'take', actor='woody') for obj in cands}
        ticks.discard(None)
        if len(ticks) != 1:
            continue
        t = ticks.pop()
        vals, notes = _container(L, sorted(cands), t)
        out[nm] = ('SearchItem', vals, notes)
        nxs = {_next(L, obj, 'take') for obj in cands}
        nxs.discard(None)
        if len(nxs) == 1:
            NEXT.setdefault(n, {}).setdefault(nm, {})['use'] = nxs.pop()
        if 'empty' in vals:
            NEXT.setdefault(n, {}).setdefault(nm, {})['empty'] = _next(L, 'woody', 'surprise') or 'ms2'
    # the dog whistle: the remaster's SearchItem with DirectUse and
    # WakeAlerter (114's DeskDrawer — the PC's wor/ark, the whistle with the
    # gunpowder) gives the item Woody blows wherever he stands; the PC
    # combination of that item alone names the actor it addresses (`dog` <-
    # dogwhistle) and Woody's action of that actor named after the item is
    # the step he plays (`dogwhistle`: the whistle clip, time auto 20) — its
    # noise located at the actor, its behaviour posted to the behavioractor
    # as the step ends (World._pc_whistle): PCWoodySeconds by the item's
    # type, PCWhistlePet the remaster's Alerter of that actor
    alerters = {((o.get('data') or {}).get('m_GameObject') or {}).get('name')
                for o in d.values() if o.get('type') == 'Alerter'}
    for o in d.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        if o.get('type') != 'SearchItem' or not nm or not (dd.get('DirectUse') and dd.get('WakeAlerter')):
            continue
        for i in dd.get('InventoryItems') or []:
            t = i.get('Type') if isinstance(i, dict) else None
            inv = canon.norm(t) if t else None
            for actor, ing in sorted(combos.items()):
                rec = (L.actors.get(actor) or {}).get('act', {}).get(('woody', inv)) if ing == [inv] else None
                v = L.job_ticks(actor, inv, actor='woody') if rec else None
                pet = next((a for a in alerters if a and rec and a.lower() == rec.get('behavioractor')), None)
                if v is None or pet is None:
                    continue
                kind, vals, notes = out.get(nm, ('SearchItem', {}, []))
                vals[t] = round(v / lap_model.TICK, 3)
                notes.append('%s <- %s %s %d ticks (noise %s at the %s, `%s` to it)'
                             % (t, actor, inv, v, rec.get('noise'), actor, rec.get('behavior')))
                out[nm] = (kind, vals, notes)
                nx = rec.get('actornextanim') or rec.get('actoranim')
                if nx:
                    NEXT.setdefault(n, {}).setdefault(nm, {})[t] = nx
                WHISTLE.setdefault(n, {})[nm] = pet
    # the hideouts: Woody's `enter` and `leave` of the PC object carrying the
    # hideout flag and the HideItem's name (the wardrobe 19 and 19 ticks, the
    # bed 4 and 4) — the remaster's hide clip and its leave clip paced to them
    for o in d.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        if o.get('type') != 'HideItem' or not nm or nm in out:
            continue
        cands = [obj for obj in L.objects if obj.split('/')[-1] == nm.lower()
                 and re.search(r'<object name="%s"[^>]*>(?:(?!</object>).)*<flag name="hideout"' % re.escape(obj),
                               ob, re.S)]
        vals = {}
        for act in ('enter', 'leave'):
            ts = {L.job_ticks(obj, act, actor='woody') for obj in cands}
            ts.discard(None)
            if len(ts) == 1:
                vals[act] = round(ts.pop() / lap_model.TICK, 3)
            nxs = {_next(L, obj, act) for obj in cands}
            nxs.discard(None)
            if len(nxs) == 1:
                NEXT.setdefault(n, {}).setdefault(nm, {})[act] = nxs.pop()
        if vals:
            out[nm] = ('HideItem', vals, ['%s <- %s %s' % (k, '/'.join(sorted(cands)), v) for k, v in vals.items()])
    # Woody's other actions (pc_walks_s1.woody_targets' own pairs: a
    # combination that is no trick of the neighbour's, a container the
    # remaster ships empty): the object's action named after the inventory
    # the mobile item takes — or its `use`, a container's `take` — on the
    # object or the one a combination turns into it (108's first aid: the key
    # on toi/firstaid_locked, 2 ticks, give3 and ms3)
    import pc_walks_s1
    from runtime.scene import Level as MLevel
    M = MLevel(os.path.join(ROOT, 'levels', 's1', 'Level%d.json' % n))
    by_name = {it.name: it for it in M.items.values()}
    types = {((o.get('data') or {}).get('m_GameObject') or {}).get('name'): o.get('type') for o in d.values()}
    # the inventory a priming station takes: the type the item naming it
    # as its PrimingItem gives (108's key from the bedroom's drawer primes
    # the first aid)
    primes = {}
    for o in d.values():
        dd = o.get('data') or {}
        pi = dd.get('PrimingItem')
        gv = [i.get('Type') for i in (dd.get('InventoryItems') or []) if isinstance(i, dict) and i.get('Type')]
        if isinstance(pi, dict) and pi.get('name') and gv:
            primes.setdefault(pi['name'], []).append(gv[0])
    for item, obj in sorted(pc_walks_s1.woody_targets(n).items()):
        it = by_name.get(item)
        if item in out or it is None or types.get(item) is None:
            continue
        objs = [obj] + sorted(b for name, ing in combos.items() if name == obj for b in ing if '/' in b)
        held = sorted({i for name, ing in combos.items() if name in objs or any(b in ing for b in objs)
                       for i in ing if '/' not in i})
        vals, notes = {}, []
        req = [t for t in [it.required_inventory, getattr(it, 'second_required', None),
                           getattr(it, 'prime_with_inventory', None)] + primes.get(item, [])
               if t and t not in ('IT_NONE', 'IT2_NONE')]
        todo = [(t, [canon.norm(t)] + held) for t in req]
        if types[item] == 'SearchItem':
            tk = L.job_ticks(obj, 'take', actor='woody')
            if tk is not None:
                vals, notes = _container(L, [obj], tk)
                nx = _next(L, obj, 'take')
                if nx:
                    NEXT.setdefault(n, {}).setdefault(item, {})['use'] = nx
                if 'empty' in vals:
                    NEXT.setdefault(n, {}).setdefault(item, {})['empty'] = _next(L, 'woody', 'surprise') or 'ms2'
        elif not req:
            todo.append(('use', ['use']))
        for key, names in todo:
            hit = next(((o, nm) for nm in names for o in objs
                        if L.job_ticks(o, nm, actor='woody') is not None), None)
            if hit is None or key in vals:
                continue
            v = L.job_ticks(hit[0], hit[1], actor='woody')
            note = '%s <- %s %s %d ticks' % (key, hit[0], hit[1], v)
            nx = _next(L, hit[0], hit[1])
            # a combination that opens a container: Woody takes what is in
            # it at once, the result's `open` and `take` behind the action
            # with no click of the player's (the originals' runs: 108's key
            # on the first aid, give3 at 863, open 865, take_high3 from 867
            # to 882; 111's shovel on the flower, use_mid from 1747, open
            # 1772, take0 from 1774 — a click made at 1779 walked in 1795's
            # update, 48 ticks from the action's first)
            res = next((name for name, ing in sorted(combos.items())
                        if hit[0] in ing and hit[1] in ing and '/' in name), None)
            if res and contents.get(res) and L.job_ticks(res, 'take', actor='woody') is not None:
                cv, cn = _container(L, [res], L.job_ticks(res, 'take', actor='woody'))
                v += int(round(cv['use'] * lap_model.TICK))
                note += ', then ' + cn[0][len('use <- '):]
                nx = _next(L, res, 'take') or nx
            vals[key] = round(v / lap_model.TICK, 3)
            notes.append(note)
            if nx:
                NEXT.setdefault(n, {}).setdefault(item, {})[key] = nx
        if vals:
            out[item] = (types[item], vals, notes)
    # a container the remaster unlocks by a rule of its own (UNLOCKS): the
    # PC's combination of the locked object and the item, his action of the
    # item's name on it, then — the result a container — its open, take and
    # pick by itself, as the combination above. 108 on the original: give3 at
    # 863, open 865, take_high3 from 867, ms3 from 882
    for item, t in sorted(UNLOCKS.get(n, {}).items()):
        res = pc_walks_s1.woody_targets(n).get(item)
        kind, vals, notes = out.get(item, (types.get(item), {}, []))
        if res is None or kind is None or t in vals:
            continue
        nm = canon.norm(t)
        base = next((b for name, ing in sorted(combos.items()) if name == res and nm in ing
                     for b in ing if '/' in b and L.job_ticks(b, nm, actor='woody') is not None), None)
        if base is None or not contents.get(res) or L.job_ticks(res, 'take', actor='woody') is None:
            continue
        v = L.job_ticks(base, nm, actor='woody')
        cv, cn = _container(L, [res], L.job_ticks(res, 'take', actor='woody'))
        vals[t] = round((v + int(round(cv['use'] * lap_model.TICK))) / lap_model.TICK, 3)
        notes.append('%s <- %s %s %d ticks, then %s' % (t, base, nm, v, cn[0][len('use <- '):]))
        out[item] = (kind, vals, notes)
        nx = _next(L, res, 'take') or _next(L, base, nm)
        if nx:
            NEXT.setdefault(n, {}).setdefault(item, {})[t] = nx
    # the floor drops: Woody's `laydown` for every item the remaster lays with TakeGround
    lay = L.job_ticks('woody', 'laydown', actor='woody')
    for item, (kind, req, clip) in sorted(items.items()):
        if item in out or clip != 'TakeGround' or lay is None or not req:
            continue
        out[item] = (kind, {t: round(lay / lap_model.TICK, 3) for t in req},
                     ['%s <- woody laydown %d ticks' % (t, lay) for t in req])
        nx = _next(L, 'woody', 'laydown')
        if nx:
            NEXT.setdefault(n, {})[item] = {t: nx for t in req}
    return out


def woody_seconds_s2(n):
    """Season 2: {item: (component, {type: seconds}, notes)} — the trick
    combination holding the inventory type the item takes, the base object's
    action of Woody named after it, the job's ticks"""
    import lap_model_s2
    d = os.path.join(canon.ROOT, 'nfh2', 'x', canon.S2[n])
    cb = canon.read(os.path.join(d, 'combine.xml'))
    combos = []
    for m in re.finditer(r'<combination name="([^"]+)"([^>]*)>(.*?)</combination>', cb, re.S):
        if 'trick="true"' in m.group(2) and 'game=' not in m.group(2):
            combos.append(re.findall(r'<ingredient name="([^"]+)"', m.group(3)))
    D = lap_model_s2.Data(n)
    mob = json.load(open('%s/levels/s2/Level%d.json' % (ROOT, n)))['objects']
    # the level's mini-game item (PCMinigameTicks, tools/pcref/pc_minigames.py)
    # is left to the game
    ovp = '%s/levels/pc/Level%d.overlay.json' % (ROOT, n)
    games = {e.get('object') for e in json.load(open(ovp)).get('patches', [])
             if 'PCMinigameTicks' in (e.get('set') or {})} if os.path.exists(ovp) else set()
    out = {}
    for o in mob.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        if o.get('type') != 'TrickItem' or not nm or nm in games:
            continue
        req = [x for x in (dd.get('RequiredInventory'), dd.get('SecondRequiredInventory'))
               if x and x not in ('IT_NONE', 'IT2_NONE')]
        vals = {}
        notes = []
        for t in req:
            inv = canon.norm(t)
            for ing in combos:
                base = next((i for i in ing if '/' in i), None)
                if inv not in ing or base is None:
                    continue
                jt = D.job_ticks(base, inv, actor='woody')
                if jt is not None:
                    vals[t] = round(jt / lap_model.TICK, 3)
                    notes.append('%s <- %s %s, the job %d ticks' % (t, base, inv, jt))
                    break
        if vals:
            out[nm] = (o['type'], vals, notes)
    # the containers: Woody's `take` of the PC object whose contents are the
    # SearchItem's inventory, as a job (16 ticks on most)
    ob = canon.read(os.path.join(d, 'objects.xml'))
    contents = {}
    for om in re.finditer(r'<object name="([^"]+)"[^>]*>(.*?)</object>', ob, re.S):
        cs = set(re.findall(r'<content name="([^"]+)"', om.group(2)))
        # a container that is a mini-game (flag `game`) is left to the game
        if cs and '<flag name="game"' not in om.group(2):
            contents[om.group(1)] = cs
    for o in mob.values():
        dd = o.get('data') or {}
        nm = (dd.get('m_GameObject') or {}).get('name')
        # (a mini-game's container too: the game won, its handler goes on
        # with the opened twin's `open` and `take` — 201's toolbox on the
        # original: the game's count full in 1278, `open` built in 1280,
        # `take` in 1283, ms0 in 1299)
        if o.get('type') != 'SearchItem' or not nm or nm in out:
            continue
        invs = {canon.norm(i.get('Type')) for i in (dd.get('InventoryItems') or [])
                if isinstance(i, dict) and i.get('Type')}
        cands = [obj for obj, cs in contents.items() if invs & cs]
        ticks = {D.job_ticks(obj, 'take', actor='woody') for obj in cands}
        ticks.discard(None)
        if len(ticks) != 1:
            continue
        t = ticks.pop()
        out[nm] = ('SearchItem', {'use': round(t / lap_model.TICK, 3)},
                   ['use <- %s take, the job %d ticks' % ('/'.join(sorted(cands)), t)])
    # the hideouts: the PC objects with the hideout flag and Woody's enter and
    # leave, each paired with the level's HideItem — the one of each, else the
    # one whose name shares a word with the object's (lorry, statue)
    hides = []
    for om in re.finditer(r'<object name="([^"]+)"[^>]*>(.*?)</object>', ob, re.S):
        if '<flag name="hideout"' in om.group(2):
            e = D.job_ticks(om.group(1), 'enter', actor='woody')
            l = D.job_ticks(om.group(1), 'leave', actor='woody')
            if e is not None and l is not None:
                hides.append((om.group(1), e, l))
    items = [((o.get('data') or {}).get('m_GameObject') or {}).get('name') for o in mob.values()
             if o.get('type') == 'HideItem']
    items = [i for i in items if i]
    for nm in sorted(set(items)):
        if nm in out:
            continue
        low = nm.lower()
        match = [h for h in hides if len(hides) == 1 and len(set(items)) == 1
                 or any(w in h[0].split('/')[-1] for w in re.findall(r'[a-z]{4,}', re.sub(r'([A-Z])', r' \1', nm).lower()))]
        if len(match) != 1:
            continue
        obj, e, l = match[0]
        out[nm] = ('HideItem', {'enter': round(e / lap_model.TICK, 3), 'leave': round(l / lap_model.TICK, 3)},
                   ['enter <- %s the job %d ticks' % (obj, e), 'leave <- %s the job %d ticks' % (obj, l)])
    return out


def main(argv):
    show = '--show' in argv
    for n in list(range(101, 115)) + list(range(201, 215)):
        res = woody_seconds(n) if n < 200 else woody_seconds_s2(n)
        print('%d: %s' % (n, '; '.join('%s %s' % (it, v[1]) for it, v in res.items())))
        if '--next' in argv:
            print('   next: %s' % '; '.join('%s %s' % (it, v) for it, v in sorted(NEXT.get(n, {}).items())))
        if show:
            continue
        p = '%s/levels/pc/Level%d.overlay.json' % (ROOT, n)
        ov = json.load(open(p))
        # the key set in place: the first patch of the item's component that
        # holds it takes the new value and source (tools/pcref/pc_reactions.py
        # merges its keys into that patch), a second one loses it, a patch
        # left empty goes, a new item gets its own patch
        seen = set()
        for e in ov['patches']:
            st = e.get('set') or {}
            if 'PCWoodySeconds' not in st:
                continue
            key = (e.get('object'), e.get('component'))
            if key in seen or e.get('object') not in res or res[e['object']][0] != e.get('component'):
                st.pop('PCWoodySeconds')
            seen.add(key)
        ov['patches'] = [e for e in ov['patches'] if e.get('set') != {}]
        for item, (kind, vals, notes) in res.items():
            where = ("level_%s's objects.xml, the Loader's time" % canon.pc_level(n)['folder'][6:]) if n < 200 \
                else ("%s's objects.xml, the DoActions job: the Loader's time + 2" % canon.S2[n])
            src = ("Woody's trick action (%s at 12 a second, tools/pcref/pc_woody.py): %s"
                   % (where, '; '.join(notes)))
            e = next((e for e in ov['patches'] if e.get('object') == item and e.get('component') == kind
                      and 'PCWoodySeconds' in (e.get('set') or {})), None)
            if e is None:
                e = {'object': item, 'component': kind, 'set': {'PCWoodySeconds': vals}, 'source': src}
                ov['patches'].append(e)
            else:
                e['set']['PCWoodySeconds'] = vals
                e['source'] = src
            pet = WHISTLE.get(n, {}).get(item)
            if pet:
                e['set']['PCWhistlePet'] = pet
            nx = NEXT.get(n, {}).get(item)
            if nx:
                e['set']['PCWoodyNext'] = nx
            else:
                e['set'].pop('PCWoodyNext', None)
        json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1)
        open(p, 'a').write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
