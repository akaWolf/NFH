#!/usr/bin/env python3
"""The arms of the Season 1 level classes, timed: every test of every case in
levels/pc/scripts/LevelNNN.json (tools/pcref/pc_scripts.py) with the steps of
both answers and their ticks (the Loader's action times through
trick_branches.Level: an ACTION / ENTER / LEAVE is its time + 2, a message
step a tick), next to the PC keys of the port item the case's objects stand
for (levels/pc/LevelNNN.overlay.json). The profile carries an arm as a key of
its own — PCUseSeconds per visit, PCUseSecondsTricked for the tricked variant,
PCWhenTricked / PCWhenFired / PCWhenPrimed for another item's state,
PCUseSecondsFired, PCVisitNeedsHeld, PCRedoSeconds — so a test whose two
answers last differently and whose item shows one value is a place to read.

    python3 tools/pcref/pc_arms.py 105            # every case with a test
    python3 tools/pcref/pc_arms.py 105 --all      # the plain cases too
    python3 tools/pcref/pc_arms.py --summary      # per level: tests, arms that differ in length
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import trick_branches as T

FPS = 12.0
KEYS = ('PCUseSeconds', 'PCUseSecondsTricked', 'PCUseSecondsFired', 'PCRedoSeconds', 'PCFixSeconds',
        'PCWhenTricked', 'PCWhenFired', 'PCWhenPrimed', 'PCVisitNeedsHeld', 'PCSurpriseSeconds',
        'PCPrimeSecondsTricked', 'PCNextCaseSeconds', 'PCAfterShout', 'PCFireAt', 'PCCaseHandler')


def overlay_keys(n):
    """{port item: {key: value}} of the level's overlay (the keys an arm lives in)"""
    ov = json.load(open(os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)))
    out = {}
    for e in ov['patches']:
        for k, v in (e.get('set') or {}).items():
            if k in KEYS:
                out.setdefault(e.get('object'), {})[k] = v
    return out


def step_ticks(lv, s):
    """(ticks, label) of a step; ticks None where the object or its action is not the level's"""
    k = s['kind']
    if k == 'ACTION':
        v, label = T.seconds(lv, s.get('obj'), s.get('act'))
        return (None if v is None else int(round(v * FPS))), label
    if k in ('ENTER', 'LEAVE'):
        v, label = T.seconds(lv, s.get('obj'), k.lower())
        return (None if v is None else int(round(v * FPS))), label
    if k in ('MSG', 'STOPMSG', 'SUBSEQ'):
        return 1, k.lower()
    if k in ('GOTO', 'GOTOENTER', 'GOTO2'):
        return 0, '%s %s' % (k.lower(), s.get('obj'))
    if k in ('OBJ2', 'FIRE5', 'FIRE4'):
        named = [a for a in s.get('args', []) if isinstance(a, str) and '/' in a]
        return 0, 'FIRE %s' % (named[0] if named else '?')
    if k == 'SWITCH':
        return 0, 'switch %s' % '>'.join(str(a) for a in s.get('args', []))
    if k == 'ICON':
        return 0, 'icon %s' % (s.get('args') or ['?'])[0]
    if k == 'REPAIR':
        named = [a for a in s.get('args', []) if isinstance(a, str) and '/' in a]
        nm, v = lv.fix(named[-1]) if named else (None, None)
        return (None if v is None else int(round(v * FPS))), 'REPAIR %s' % (named[-1] if named else '?')
    return 0, k.lower()


def arms(node, path=()):
    """[(the answers down to the leaf, its steps along the way, its next case)]"""
    if node is None:
        return [(path, [], None)]
    if 'test' in node:
        t = node['test']
        name = '%s %s' % ({'fcn.0047a130': 'IsVariant', 'fcn.00413780': 'IsTricked', 'fcn.00479ff0': 'isPresent',
                           'fcn.00448bf0': 'LOOKUP', 'fcn.00446020': 'INV', 'flag': 'byte'}.get(t.get('fn'), t.get('fn')),
                          t.get('variant'))
        out = []
        for ans in ('true', 'false'):
            for p, st, nx in arms(node.get(ans), path + ((name, ans),)):
                out.append((p, list(node.get('steps', [])) + st, nx))
        return out
    return [(path, list(node.get('steps', [])), node.get('next'))]


def case_rows(lv, c):
    rows = []
    for path, steps, nx in arms(c.get('tree')):
        total, unknown, parts, fire = 0, False, [], False
        for s in steps:
            t, label = step_ticks(lv, s)
            if s['kind'] in ('OBJ2', 'FIRE5', 'FIRE4'):
                fire = True
            if t is None:
                unknown = True; parts.append(label + ' ?')
            else:
                total += t
                if t or s['kind'] in ('OBJ2', 'FIRE5', 'FIRE4', 'GOTO', 'GOTOENTER', 'REPAIR', 'SWITCH'):
                    parts.append('%s%s' % (label, ' %d' % t if t else ''))
        rows.append((path, total, unknown, fire, parts, nx))
    return rows


def objects_of(c):
    out = []
    def walk(node):
        if node is None: return
        for s in node.get('steps', []):
            for v in [s.get('obj')] + list(s.get('args') or []):
                if isinstance(v, str) and '/' in v and v not in out:
                    out.append(v)
        if 'test' in node:
            v = node['test'].get('variant')
            if isinstance(v, str) and '/' in v and v not in out:
                out.append(v)
            walk(node.get('true')); walk(node.get('false'))
    walk(c.get('tree'))
    return out


def report(n, every=False, summary=False):
    sys.path.insert(0, os.path.join(ROOT, 'runtime'))
    import pcscript
    sc = pcscript.Script(n)
    lv = T.Level(n)
    keys = overlay_keys(n)
    tests = differ = 0
    for ci, cls in enumerate(sc.data['classes']):
        for c in cls['cases']:
            rows = case_rows(lv, c)
            if len(rows) < 2 and not every:
                continue
            tests += len(rows) - 1
            lens = {r[1] for r in rows}
            if len(lens) > 1:
                differ += 1
            if summary:
                continue
            items = []
            for o in objects_of(c):
                it = sc.item(o)
                if it and it not in items:
                    items.append(it)
            print('== %d case %s (%#x)%s' % (n, '/'.join(str(i) for i in c['index']), pcscript._addr(c['start']),
                                             '   items: ' + ', '.join(items) if items else ''))
            for path, total, unknown, fire, parts, nx in rows:
                cond = ' & '.join('%s=%s' % (nm, 'T' if a == 'true' else 'F') for nm, a in path) or '-'
                print('   [%s]' % cond)
                print('      %3d ticks %5.2f s%s%s -> %s   %s' % (total, total / FPS, ' ?' if unknown else '',
                                                               ' FIRE' if fire else '', nx, '; '.join(parts)))
            for it in items:
                if it in keys:
                    print('   %s: %s' % (it, json.dumps(keys[it])[:300]))
    if summary:
        print('%d: %d tests, %d cases whose arms differ in length' % (n, tests, differ))


if __name__ == '__main__':
    argv = sys.argv[1:]
    levels = [int(a) for a in argv if a.isdigit()] or list(range(101, 115))
    for n in levels:
        report(n, every='--all' in argv, summary='--summary' in argv)
