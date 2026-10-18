#!/usr/bin/env python3
"""The Season 2 neighbour's lap by code and data — GameLogic.dll's level scripts.

    python3 tools/pcref/lap_model_s2.py [201 ...]     # the untricked lap per step

A Season 2 level script is a chain of step functions (tools/pcref/
routine_order_s2.py); this walks the chain symbolically along the untricked
path and times the sequence each step builds from the level data, as
tools/pcref/lap_model.py does for Season 1:

- presence: level.xml's objects, actors and doors with visible="true"; the
  steps' own hides (fcn.10042b9e) and shows (fcn.10043d66) and the switch
  elements change it as the lap runs;
- the branches: IsVariant (fcn.1000fb6e) is the first present of its
  objects, fcn.1000ec67 isObjectPresent, fcn.100585c0 a name compare, a
  GoTo (fcn.1000e3e0) is not interrupted; the zero flag is followed across
  instructions; an event subscription (fcn.1000e7f2) hands over to the step
  it pushes, and a step that stores no next one is a poll (a trigger latch
  such as fcn.10013269, another actor's state), re-run as passed;
- the sequence elements (appended by fcn.1000ae19, or the builder API
  fcn.1000efcd ... fcn.1001000a of the later levels): DoAction
  (fcn.10002cd5) lasts its objects.xml `time`, or `auto` = the frames of the
  actor's animation, else the object's (an object's own action, actor = the
  object or another actor, the same way); fcn.10006bd4 is the object's
  `enter` and fcn.10006c2e its `leave` (the hideouts); the message elements
  — fcn.1000f499, fcn.1000f8cd (an object's animation), fcn.1000f41f, the
  switch fcn.1000f6c7 (hide the first, show the second), fcn.1000f82b (hide),
  fcn.1000f779 (show), fcn.1000f5c9 — run and return at once (their run
  methods return 1).

The bars: fcn.1000e7f2 walks to a `neighbor_hideout` object, enters it
(fcn.10006bd4) and makes fcn.1000b154's object (vtable 0x100ab710, update
0x1000b312), which counts its +0xc up to the pushed ticks +8 once a level
tick while the object is there (the progress bar, counter x 100 / ticks)
and then hands over to the pushed continuation: 212's bench `sleep` 60
ticks, 209's curtain and 208's platform `inactive` 120 and 60, 202's mat,
207's and 210's deck chairs `sleep` 120. `code_stays` pairs the parts with
the mobile routine items (PAIRS).

The walks (walk_ticks) are GameLogic's: the GoTo's route is the path finder
of fcn.1000a711 -> fcn.1000a421 / fcn.1000a12d, a Dijkstra over the rooms whose
hop costs the Manhattan distance to the near door's `<actor>` hotspot plus the
<neighbor> record's `costs` (500 on every record), the hop into the target room
the far door's distance to the target as well (Geometry.route); per hop the
actor walks to the near door's `<actor>_in` and passes the pair in one step
(vtable 0x100ab1b8: the doors' enter + leave where the near door has an enter
action for the actor, else a movement straight to the far `<actor>_out`,
Geometry.door_pass); a movement steps one axis a tick (fcn.10009215) at the
gait's records — mg0 / mg2 3 px up and down, mg1 / mg3 8 px along, nothing
writes the stair gait 7 for the neighbour — through the waypoints of
fcn.10009177: off the floor line and off the target's x to the floor first,
then along it, then straight to the target (Geometry.leg). The first
horizontal tick from the stand ms1 / ms3 adds the record's `start`
(0x10009332), at most a tick a walk, not counted: on the seven closed laps
no walk within a room starts on the floor line facing its way from ms1 /
ms3 (checked 2026-10-03: the stations end in ms0 or ms2, or their hotspots
lie off the floor line, the first move a vertical one).

Coverage (2026-09-23): the untricked lap closes on 203, 206, 208, 209, 211,
212, 213 and 214 (its hatch behind the step's own byte, its bouquet behind
IsVariant's null test — both read since the same evening); 201 (the
tutorial), 202, 204, 205, 207 and 210 stop at a step whose handover comes
from another actor's script — 204, 205, 207 and 210 are timed from a start
step round to that handover since 2026-09-24 (LAP_START; their handshakes
are the runtime's, docs/PC_FIDELITY.md "205's table", "207's board", "210's
call"; 204's is its own gong's message). Not modelled:
206's and 214's waits on the Mother, 213's polls on Olga's bull ride (its
picnic's `boat` latch is set before he arrives on the video's laps: his
tortilla step sends her to the boat, 0x100386ad), 209's fakir `spit`. With
the walks the laps come to 105 s (203), 85.5 (208), 106.7 (209: its coal walk
leaves him 190 px on, an action's <translation>, Data.translation), 85 (211),
124 (212), 123 (213) and 90.3 (214) against the PC video's 84-112, 86, 97, 85,
113, 136 and 91 (214's shower to shower, docs/PC_LAPS_DETAIL.md) —
the video's stays (pc_durations_s2.py) held the walk the port's geometry did
not have until the door passes and the station runs were carried
(tools/pcref/pc_walks_s2.py); code_stays hands the profile the code's.
206's since 2026-10-03: its lap after the pillow lesson (the waits on the
Mother are the lesson's, 0x1002f11d and 0x1002ecb5) is the mobile's loop
from its selected index, 118.5 s; a visit whose parts span steps takes the
walks between them (_visit_walks: the dynamite bag's take, then the
reling's step).
"""
import re, json, bisect, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from tools.pcref import canon
DUMP = os.path.expanduser('~/nfh-bench/pcref/r2/nfh2_gamelogic_text.txt')
G2 = json.load(open(os.path.join(HERE, 'exe', 'nfh2_gamelogic_globals.json')))
L = open(DUMP).read().split('\n')


def _ebp_operand(line):
    """radare2 names a function's stack slots where it analysed its frame
    (`[var_20h_4]`, and two names for one slot where the stack pointer moves
    between them): the walker keys its variables by the ebp displacement,
    which the instruction's own bytes give — a mod 01 / rm 101 ModRM byte
    after the opcode, [ebp + disp8] (208's platform step 0x1001ea59: the
    IsVariant's out `lea eax, [ebp - 0x14]` and the crash's object
    `mov ecx, [ebp - 0x14]`, named var_20h_5 and var_20h_4)"""
    m = re.match(r'(\s*0x[0-9a-f]{8}\s+)([0-9a-f]+)(\s+)(.*)$', line)
    if not m or '[var_' not in m.group(4):
        return line
    b = bytes.fromhex(m.group(2)) if len(m.group(2)) % 2 == 0 else b''
    for i in range(len(b) - 1):
        modrm = b[i + 1] if b[i] not in (0x0f,) else None
        if i >= 2:
            break
        if modrm is not None and modrm >> 6 == 1 and modrm & 7 == 5 and i + 2 < len(b):
            d = b[i + 2] - 256 if b[i + 2] > 127 else b[i + 2]
            opnd = '[ebp - 0x%x]' % -d if d < 0 else '[ebp + 0x%x]' % d
            return m.group(1) + m.group(2) + m.group(3) + re.sub(r'\[var_[0-9a-z_]+\]', opnd, m.group(4), count=1)
    return line


L = [_ebp_operand(l) for l in L]
addr = {}
for i, l in enumerate(L):
    m = re.match(r'(0x[0-9a-f]{8}) ', l)
    if m: addr[int(m.group(1), 16)] = i
keys = sorted(addr)
def at(a): return addr[keys[bisect.bisect_left(keys, a)]]
def ins(k):
    m = re.match(r'(0x[0-9a-f]{8})\s+[0-9a-f.]+\s+(.*)', L[k].strip())
    return (int(m.group(1), 16), m.group(2).strip()) if m else (None, None)
def gname(h): return G2.get(h, h)
ELEM = {'fcn.10002cd5': 'DO', 'fcn.1000f6c7': 'SWITCH', 'fcn.1000f977': 'SHOUT', 'fcn.10006c2e': 'E6c2e',
        'fcn.1000ebbf': 'Eebbf', 'fcn.1000f82b': 'Ef82b', 'fcn.1000f8cd': 'Ef8cd', 'fcn.1000f51a': 'Ef51a',
        'fcn.10006bd4': 'E6bd4', 'fcn.1000f779': 'Ef779', 'fcn.1000fac4': 'Efac4', 'fcn.10002f40': 'E2f40',
        'fcn.1000f5c9': 'SET', 'fcn.1000f41f': 'Ef41f', 'fcn.1000f499': 'Ef499', 'fcn.1000807f': 'E807f',
        'fcn.100080e1': 'RUNGO',
        # the builder API of the later scripts (213, 214, ...): each wraps one of the above
        # and appends it (fcn.1000ef28)
        'fcn.1000efcd': 'DO', 'fcn.1000f03c': 'Eebbf', 'fcn.1000f08e': 'E6bd4', 'fcn.1000f0f4': 'E6c2e',
        'fcn.1000fd91': 'Ef82b', 'fcn.1000fdee': 'Ef779', 'fcn.1000fe66': 'SWITCH', 'fcn.1000fede': 'SHOUT',
        'fcn.1000ffb8': 'Ef51a', 'fcn.1001000a': 'Ef8cd', 'fcn.1000ff47': 'SET',
        # a wait of so many ticks (vtable 0x100ab804: its run 0x1000c9de counts
        # the pushed ticks down; 205's mat step waits 72 after the `talk`)
        'fcn.1000ca24': 'WAIT'}
def _site_flags(k, fn, ebx0):
    """the flags argument of a scene element's call at listing line k: the
    pushes back to the call before it, last first — fcn.1000f5c9 (SET: out,
    the body's two slots, the flags) and its builder twin fcn.1000ff47 (the
    builder in ecx: the body, the flags) take it as the earliest of them;
    fcn.1000f51a / fcn.1000ebbf (out, the flags, the option byte) as the one
    before the last; their builder twins fcn.1000ffb8 / fcn.1000f03c (out,
    the flags) as the earliest. A zeroed ebx (the prologue's `xor ebx, ebx`,
    `ebx0`) is 0; None for a register the listing does not settle"""
    pushes = []
    j = k - 1
    while j > 0 and k - j < 40:
        _a, t = ins(j)
        j -= 1
        if t is None:
            continue
        if t.startswith('call'):
            break
        if t.startswith('push '):
            pushes.append(t[5:].strip())
    if fn in ('fcn.1000f51a', 'fcn.1000ebbf'):
        v = pushes[1] if len(pushes) > 1 else None
    else:
        v = pushes[-1] if pushes else None
    if v is None:
        return None
    if re.match(r'^(0x[0-9a-f]+|[0-9]+)$', v):
        return int(v, 0)
    if v == 'ebx' and ebx0:
        return 0
    return None


class Level:
    def __init__(self, n):
        self.n = n
        pc = canon.pc_level(n)
        lvx = canon.read('%s/nfh2/x/%s/level.xml' % (canon.ROOT, pc['folder']))
        self.present = set()
        for m in re.finditer(r'<(?:object|actor|door) ([^>]*)>', lvx):
            a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            if a.get('visible', 'true') == 'true':
                self.present.add(a['name'].replace('/', '_'))
    def is_present(self, name):
        return name.replace('/', '_') in self.present
def run_step(lv, start, bytevars, maxn=4000, trace=False, unknown=0, streq=0, latch=0, walking=0):
    """one step: returns (events, next); `unknown` takes a poll's awaited
    object as shown, `streq` a name compare the walker cannot resolve (an
    object's animation against a name, fcn.1004948f) as holding — the poll
    that waits for another actor's action —, `latch` the step's event
    latches (fcn.10013269: the byte fcn.10013319 sets when a behaviour of
    the latch's name reaches the script) as set, the scene's tests left to
    the scene (213's picnic waits for Olga's `boat`, then asks which
    picnic is shown); `walking` has the GoTo (fcn.1000e3e0, fcn.1000ea30)
    return 1, its walk under way — the branch a step takes on its first
    run, before the arrival (step_icons)"""
    k = at(start); seen = set(); ev = []; nxt = None
    slots = []; al = None; vars_ = {}; regs = {}; zf = None
    this_k = None         # the slot of an ecx load no argument took (the thiscall's this)
    edx_g = None; edx_names = []   # names stored into argument slots through edx
    first_push = None     # the first argument pushed since the last call (its last parameter)
    carry_push = None     # ... one pushed ahead of the call before, for the queue's push (fcn.10049246)
    consts = {}; pending_push = None
    pose = False          # the element E2f40 appends is a pose element (fcn.10014c5c / fcn.1000de51)
    stepv = None          # the local the prologue saves the step object (ecx) in
    stepr = set()         # the registers loaded from it: 213's limberwall step tests its
                          # own byte +0x28 through eax (0x10038ab1)
    entered = False       # past the prologue (its SEH call fcn.10059e30)
    gpush = []            # names pushed by their globals' addresses (fcn.10014cf7's)
    lea_ecx = None        # the local `lea ecx` points at: a string assignment's target
    pushed_lea = None     # the last such local pushed (an out argument)
    ecx_var = None        # the local ecx was loaded from (a thiscall's `this`)
    arg_vars = []         # locals stored into argument slots through ecx
    actor_vars = set()    # locals holding another actor (fcn.1004ba02's out)
    find_name = None      # the name pushed for an object's lookup (fcn.100409dd -> fcn.1004ba02)
    hot = None            # (that object, the hotspot's name) fcn.10049e01 read
    seq_vars = {}         # locals holding a sequence built for another queue
                          # (fcn.1000aeb8) -> the indices of the events appended
    last_elem = None      # the index of the last element event built
    other_builders = set()  # builder locals set up for another actor (fcn.1000ee93)
    icon_names = []       # the names in the slots when fcn.1003cc45 copied the level's
                          # string for the icon element: the icon's own global, pushed
                          # before it (209's shoe step 0x10020c8b: tadj_mahal)
    for _ in range(maxn):
        a, t = ins(k)
        if t is None: k += 1; continue
        if (k, al) in seen: break
        seen.add((k, al))
        if trace: print('   %x %s   al=%s' % (a, t, al))
        if t.startswith('ret'): return ev, nxt
        m = re.match(r'mov dword \[e[a-z]+ \+ 8\], (?:0x|fcn\.)(100[0-9a-f]{5})$', t)
        if m: nxt = int(m.group(1), 16)
        m = re.match(r'mov (e[a-z]x), (?:0x|fcn\.)(100[0-9a-f]{5})$', t)
        if m: regs[m.group(1)] = int(m.group(2), 16)
        m = re.match(r'mov dword \[e[a-z]+ \+ 8\], (e[a-z]x)$', t)
        if m and m.group(1) in regs: nxt = regs[m.group(1)]
        m = re.match(r'mov ecx, dword \[(0x100[de][0-9a-f]{4})\]$', t)
        if m: slots.append(('g', gname(m.group(1))))
        m = re.match(r'mov dword \[e[a-z]+ \+ 0x3c\], (\d+)$', t)
        if m and entered:
            # the actor's gait (+0x3c: 2 the run): a GoTo element of the
            # step moves him at it (211's rush, 0x10030e07: the run to the
            # wc and on to its `beat` hotspot after the puke)
            ev.append(('GAIT', [], [int(m.group(1))]))
        if (t == 'mov dword [eax], ebx' and regs.get('ebx0')) or t == 'and dword [eax], 0':
            # a null string put in its argument's slot (the zeroed ebx of the
            # prologue, or an `and` with 0): fcn.100422a5's icon cleared —
            # 212's bench on the arrival (0x10036504), 206's harpoon put
            # (0x1002d597), 210's deck chair step (0x100195bc)
            slots.append(('z', ''))
        m = re.match(r'mov edx, dword \[(0x100[de][0-9a-f]{4})\]$', t)
        if m:
            edx_g = gname(m.group(1))
        elif t == 'mov dword [eax], edx' and edx_g is not None:
            # a name put in its argument's slot through edx (205's put step,
            # 0x10024e62-0x10024e6d: beachleft_waterski_guarded) — the GoTo's
            edx_names.append(edx_g)
        m = re.match(r'mov ecx, dword \[ebp - (0x[0-9a-f]+)\]$', t)
        if m:
            slots.append(('v', vars_.get(m.group(1), '$' + m.group(1))))
            this_k = len(slots) - 1       # a thiscall's `this` unless ecx is stored or pushed
        elif this_k is not None and (re.match(r'mov dword \[e[a-z]x\], ecx$', t) or t == 'push ecx'
                                     or t.startswith('mov ecx,')):
            this_k = None
        if first_push is None and t.startswith('push '):
            m = re.match(r'push (0x[0-9a-f]+|[0-9]+)$', t)
            m2 = re.match(r'push (e[a-z][a-z])$', t)
            if m and not t.startswith('push 0x100'):
                first_push = int(m.group(1), 0)
            elif m2 and m2.group(1) in consts:
                first_push = consts[m2.group(1)]
            else:
                first_push = 'reg'        # a register or a slot written after it
        m = re.match(r'push (0x[0-9a-f]+|[0-9]+)$', t)
        if m and not t.startswith('push 0x100'): slots.append(('i', int(m.group(1), 0)))
        m = re.match(r'mov dword \[ebp - (0x[0-9a-f]+)\], ecx$', t)
        if m and not entered and stepv is None:
            stepv = m.group(1)
        m = re.match(r'mov (e[a-z]x), dword \[ebp - (0x[0-9a-f]+)\]$', t)
        if m:
            if m.group(2) == stepv:
                stepr.add(m.group(1))
            else:
                stepr.discard(m.group(1))
        elif re.match(r'(mov|lea|pop|xor|add|sub|and|or|inc|dec|imul|movzx|movsx) (e[a-z]x)\b', t):
            stepr.discard(re.match(r'\w+ (e[a-z]x)', t).group(1))
        m = re.match(r'push (0x100e[0-9a-f]{4})$', t)
        if m:
            gpush.append(gname(m.group(1)))
        m = re.match(r'lea ecx, \[ebp - (0x[0-9a-f]+)\]$', t)
        if m:
            lea_ecx = m.group(1)
        elif re.match(r'(mov|lea|pop|xor) ecx\b', t):
            lea_ecx = None
        if t == 'push ecx' and lea_ecx:
            pushed_lea = lea_ecx
        m = re.match(r'mov ecx, dword \[ebp - (0x[0-9a-f]+)\]$', t)
        if m:
            ecx_var = m.group(1)
        elif re.match(r'(mov|lea|pop|xor) ecx\b', t):
            ecx_var = None
        if t == 'mov dword [eax], ecx' and ecx_var:
            arg_vars.append(ecx_var)
        # the constants the general registers hold (a SHOUT's level is often
        # one: the zeroed ebx of the prologue, 212's bull's `xor edi, edi`,
        # 203's toilet's `push 2; pop eax` or `xor eax, eax` by its bytes)
        m = re.match(r'xor (e[a-z][a-z]), (e[a-z][a-z])$', t)
        m3 = re.match(r'(inc|dec) (e[a-z][a-z])$', t)
        if m and m.group(1) == m.group(2):
            consts[m.group(1)] = 0
        elif m3 and m3.group(2) in consts:
            # 201's buffet step: `xor ebx, ebx; inc ebx` — its SHOUT pushes 1
            consts[m3.group(2)] += 1 if m3.group(1) == 'inc' else -1
        elif re.match(r'(mov|lea|pop|add|sub|and|or|inc|dec|imul|movzx|movsx|sete|setne) (e[a-z][a-z])\b', t):
            r = re.match(r'\w+ (e[a-z][a-z])', t).group(1)
            m2 = re.match(r'mov e[a-z][a-z], (0x[0-9a-f]+|[0-9]+)$', t)
            if m2 and not t.startswith('mov e%s, 0x100' % r[1:]):
                consts[r] = int(m2.group(1), 0)
            elif t.startswith('pop ') and pending_push is not None:
                consts[r] = pending_push
            else:
                consts.pop(r, None)
        pending_push = None
        m = re.match(r'push (0x[0-9a-f]+|[0-9]+)$', t)
        if m and not t.startswith('push 0x100'):
            pending_push = int(m.group(1), 0)
        if t == 'xor ebx, ebx':
            regs['ebx0'] = True
        m = re.match(r'push (e[a-z][a-z])$', t)
        if m and m.group(1) in consts:
            # a register holding a constant pushed as an argument (the
            # steps zero ebx in their prologue: 208's shoe machine SHOUT,
            # 0x1001e762)
            slots.append(('i', consts[m.group(1)]))
        m = re.match(r'push (?:0x|fcn\.)(100[0-3][0-9a-f]{4})$', t)
        if m: slots.append(('f', int(m.group(1), 16)))
        m = re.match(r'lea eax, \[ebp - (0x[0-9a-f]+)\]$', t)
        if m: slots.append(('o', m.group(1)))
        m = re.match(r'mov byte \[ebp - (0x[0-9a-f]+)\], al$', t)
        if m: bytevars[m.group(1)] = al
        m = re.match(r'mov byte \[e(?:di|si|bx) \+ (0x[0-9a-f]+)\], (0x[0-9a-f]+|[0-9]+|bl)$', t)
        if m: bytevars['obj' + m.group(1)] = 0 if m.group(2) == 'bl' else int(m.group(2), 0)
        m = re.match(r'mov byte \[(e[a-z]x) \+ (0x[0-9a-f]+)\], (0x[0-9a-f]+|[0-9]+|bl)$', t)
        if m and m.group(1) in stepr:
            # the step object's byte through the register loaded from its
            # saved local (213: 0x10038c18 after the bull's charge)
            bytevars['obj' + m.group(2)] = 0 if m.group(3) == 'bl' else int(m.group(3), 0)
        if t.startswith('call '):
            for r in ('eax', 'ecx', 'edx'):
                consts.pop(r, None)
                stepr.discard(r)
            if not t.startswith('call fcn.10059e30'):
                entered = True
        m = re.match(r'call (fcn\.[0-9a-f]+)', t)
        if m:
            fn = m.group(1)
            outs = [s for s in slots if s[0] == 'o']
            names = [s[1] for s in slots if s[0] in ('g', 'v')]
            imms = [s[1] for s in slots if s[0] == 'i']
            plain = [x for x in names if not str(x).startswith('$')]
            if fn == 'fcn.100409dd' and plain:
                find_name = plain[-1]     # the name pushed for the fcn.1004ba02 after it
            elif fn == 'fcn.10049e01':
                hot = (find_name, plain[-1] if plain else None)
            elif fn == 'fcn.100418f6':
                # the step sets the actor's place itself: an object found by
                # its name (fcn.100409dd, fcn.1004ba02), its hotspot of the
                # actor's name (fcn.10049e01) and the position written at
                # once (fcn.100418f6) — 211's ladder step 0x1003059d: the
                # neighbour out of the fallen boat at bottomleft/ladder's
                # `neighbor` (0x100305b4-0x10030623), then its `climb`
                if hot is not None and hot[0] and hot[1] in ('neighbor', 'olga', 'mother'):
                    ev.append(('PLACE', [hot[0], hot[1]]))
                hot = None; find_name = None
            if fn == 'fcn.1000fb6e':
                # IsVariant(out, level, a, b, c...): the first present; the args pushed last-first
                cands = list(reversed(names))
                pick = next((c for c in cands if lv.is_present(c)), cands[-1] if cands else None)
                if outs: vars_[outs[-1][1]] = pick
                ev.append(('IFVAR', cands, pick))
                al = None
            elif fn in ('fcn.10007a10', 'fcn.10007950'):
                # a GoTo the step builds and appends to its sequence
                # (fcn.1000ef28): its object and hotspot name, the
                # arguments pushed last-first (213's picnic 0x10038516:
                # the water's `beat`; 211's toilet 0x1003102b: wcright's);
                # fcn.10007950 the same GoTo (vtable 0x100ab3b4, its job
                # fcn.10007718's) with the hotspot's name empty — the
                # actor's (208's tap step 0x1001d71b: elephant/tap)
                ev.append(('GOEL', list(reversed(names))))
                al = None
            elif fn == 'fcn.1000ec67':
                nm = names[-1] if names else None
                al = 1 if (nm and lv.is_present(nm)) else 0
                if not al and nm and unknown:
                    # a poll's re-run: the object it waits for has been shown
                    # by another actor's script (202's swim step waits for the
                    # `sub` Olga switches into the sea, 0x100224a8)
                    al = 1
                    lv.present.add(nm.replace('/', '_'))
                ev.append(('PRESENT', nm, al))
            elif fn == 'fcn.100585c0':
                al = 1 if len(names) >= 2 and names[-1].replace('/', '_') == names[-2].replace('/', '_') else 0
                if streq and len(names) < 2:
                    al = 1
                ev.append(('STREQ', names[-2:], al))
            elif fn == 'fcn.1000e3e0':
                # the object's name: the step's `this` loaded into ecx for
                # the call is none of its arguments (203's toilet step,
                # 0x10033e6e-0x10033e8e: groundleft_toilet, then ecx =
                # [ebp-0x20] and the call)
                gn = [s2[1] for i2, s2 in enumerate(slots) if s2[0] in ('g', 'v') and i2 != this_k]
                if not gn and edx_names:
                    gn = edx_names[-1:]
                ev.append(('GO', gn[-1] if gn else (names[-1] if names else None))); al = 1 if walking else 0
            elif fn == 'fcn.1000ea30':
                # the go-and-enter helper: its GoTo (fcn.1000e3e0), and on the
                # arrival the hideout's `enter` job (fcn.10006bd4, pushed by
                # fcn.10049216) unless the actor is in it already (fcn.10049190
                # and the name compare, 0x1000ea90-0x1000eac2); 0 once inside
                # (210's Olga into the shower, 0x1001bb5d)
                gn = [s2[1] for i2, s2 in enumerate(slots) if s2[0] in ('g', 'v') and i2 != this_k]
                if not gn and edx_names:
                    gn = edx_names[-1:]
                obj = gn[-1] if gn else (names[-1] if names else None)
                ev.append(('GO', obj)); ev.append(('EA30', [obj] if obj else [], [])); al = 1 if walking else 0
            elif fn == 'fcn.1000e7f2':
                # a timed stay (the bar): fcn.1000b154's object (vtable 0x100ab710,
                # update 0x1000b312) counts its +0xc up to the pushed ticks +8 a
                # level tick while the object is there, showing counter x 100 /
                # ticks, and at the end hands over to the continuation it pushes
                fs = [i for i, x in enumerate(slots) if x[0] == 'f']
                ticks = None
                if fs:
                    nxt = slots[fs[-1]][1]
                    after = [x[1] for x in slots[fs[-1] + 1:] if x[0] == 'i']
                    ticks = after[0] if after else None
                ev.append(('WAITEVENT', names, ticks)); al = None
            elif fn == 'fcn.100422a5':
                # fcn.100422a5(actor, icon): the actor's name at +8 of the
                # GUI message, the icon resolved (fcn.1004bc95) at +4 — the
                # icon pushed first; '' a null one (the bubble hidden)
                args = [s2[1] for s2 in slots if s2[0] in ('g', 'v', 'z')] or icon_names
                ev.append(('IC', args[:1])); al = None; icon_names = []
            elif fn == 'fcn.1003cc45':
                # the actor's name fcn.100422a5 takes after the icon's
                # (fcn.1003cc45 copies [ecx+4] into its out)
                icon_names = [s2[1] for s2 in slots if s2[0] in ('g', 'v', 'z')]; al = unknown
            elif fn == 'fcn.10042b9e':
                # the level hides an object (the shoe mat's empty variant, 209)
                nm = names[-1] if names else None
                if nm: lv.present.discard(nm.replace('/', '_'))
                ev.append(('HIDE', nm)); al = None
            elif fn == 'fcn.10043d66':
                # and shows one in a room (its first argument)
                nm = names[-1] if names else None
                if nm: lv.present.add(nm.replace('/', '_'))
                ev.append(('SHOW', nm)); al = None
            elif fn == 'fcn.10014cf7':
                # the show element (fcn.10014772: vtable 0x100ab978, Ef779's)
                # built by hand, its object and room pushed by their globals'
                # addresses (212's aux: the parrot's shit on the ledge, 0x10034f09)
                args = list(reversed(gpush))
                if args:
                    lv.present.add(args[0].replace('/', '_'))
                ev.append(('Ef779', args, [])); al = None
            elif fn in ('fcn.10014c5c', 'fcn.1000de51'):
                # 207's pose element (fcn.1000de51: vtable 0x100ab990, update
                # 0x1000cfaa sets the actor's animation and returns 1 at once)
                pose = True
            elif fn in ELEM:
                args = list(reversed(names))
                kind = ELEM[fn]
                if kind == 'DO' and not args and icon_names:
                    # an action of the actor's own, its object the actor's
                    # name copied from the actor itself (fcn.1003cc45 — as
                    # for an icon — where other steps push the global):
                    # 214's shower step, `lookaround` before the guarded
                    # shower's `use` and before its `crash` (0x1003b8d1-
                    # 0x1003b8fe, 0x1003b9af-0x1003b9dc)
                    args = ['$self', icon_names[0]]
                    icon_names = []
                # the switches take effect when the sequence runs, before the next step
                if kind == 'SWITCH' and len(args) >= 2:
                    lv.present.discard(args[0].replace('/', '_')); lv.present.add(args[1].replace('/', '_'))
                elif kind == 'Ef82b' and args:
                    lv.present.discard(args[0].replace('/', '_'))
                elif kind == 'Ef779' and args:
                    lv.present.add(args[0].replace('/', '_'))
                if kind == 'SHOUT':
                    # the level is the SHOUT's last parameter, its first push:
                    # a constant, or the step's own argument written into the
                    # reserved slot (201's buffet: [ebp+0xc], the actor)
                    imms = [first_push] if isinstance(first_push, int) else []
                if kind in ('SET', 'Ef51a', 'Eebbf'):
                    # a scene element's flags, read at the call itself
                    # (_site_flags): the slots since the last call mix them
                    # with the option byte and the out pointers
                    fl = _site_flags(k, fn, bool(regs.get('ebx0')))
                    imms = [fl] if fl is not None else []
                if kind == 'E2f40' and pose:
                    ev.append((kind, args, imms, 'instant')); pose = False
                elif kind == 'SET':
                    # the wrapper's list (fcn.1000f5c9 takes the sequence a
                    # local holds, fcn.1000aeb8's): its first element is
                    # where the scene's start goes — the event carries it
                    lst = next((seq_vars[a.lstrip('$')] for a in args
                                if isinstance(a, str) and seq_vars.get(a.lstrip('$'))), None)
                    first = ev[lst[0]] if lst and lst[0] < len(ev) else None
                    ev.append((kind, args, imms,
                               ('first', first[0], tuple(first[1])) if first is not None else None))
                else:
                    if kind == 'DO' and fn == 'fcn.10002cd5' and len(imms) == 3:
                        # (the first of three is the parameter of the queue's
                        # push after it, pushed ahead of the DoAction's own
                        # two — fcn.10049246's first-run flag: 201's slip
                        # steps, 0x1002a7de `push 1`, the DoAction at
                        # 0x1002a810, the push at 0x1002a827)
                        carry_push = imms[0]
                        imms = imms[1:]
                    ev.append((kind, args, imms))
                last_elem = len(ev) - 1
                if lea_ecx is not None and lea_ecx in other_builders:
                    # appended to a builder of another actor's (214's pistol
                    # step: the deck chair's `die` into the Mother's)
                    ev[-1] = ('O' + ev[-1][0],) + tuple(ev[-1][1:])
                al = None
            elif nxt is not None and fn == 'fcn.%x' % nxt:
                # the step runs its next one itself, in its own tick (208's
                # fakir step 0x1001eff3, 210's 0x100197ac)
                ev.append(('CALLNEXT',))
            elif fn == 'fcn.1000ee93' and lea_ecx:
                # a sequence builder set up for an actor (its argument): one
                # found by name (fcn.1004ba02's out) is another actor's, its
                # elements that actor's and pushed onto its queue
                # (fcn.1000eec6: 214's pistol step builds the Mother's the
                # deck chair's `die`, 0x1003ad04-0x1003ad3f)
                if arg_vars and arg_vars[-1] in actor_vars:
                    other_builders.add(lea_ecx)
                else:
                    other_builders.discard(lea_ecx)
            elif fn == 'fcn.1004ba02' and pushed_lea:
                # an actor found by its name (its out argument): a job pushed
                # onto its queue is that actor's (208's fakir, 202's kid)
                actor_vars.add(pushed_lea)
            elif fn == 'fcn.1000dada':
                # an element appended to a composite's own list (+4, where
                # the sequence's is +8, fcn.1000ae19): the composite is one
                # element of the sequence — E2f40's — and runs its children
                # in its one tick (207's shell step: the shell shown and the
                # pose after the mat's action, 0x10015dd2-0x10015f41: the
                # action done in 3660 on the original, `fear` set in it and
                # the next step in 3661)
                if ev and ev[-1][0] == 'Ef779' and len(ev[-1]) == 3:
                    ev[-1] = ev[-1] + ('child',)
            elif fn == 'fcn.1000aeb8' and outs:
                seq_vars[outs[-1][1]] = []
            elif fn == 'fcn.1000ae19' and ecx_var in seq_vars and last_elem is not None:
                seq_vars[ecx_var].append(last_elem)
            elif fn == 'fcn.10049216' and ecx_var in actor_vars:
                # a job pushed onto another actor's queue (fcn.10049216 on
                # the actor fcn.1004ba02 found): its elements are that
                # actor's — the step does not wait for them (208's step
                # 0x1001ee76 pushes the fakir's `play` onto the fakir,
                # 0x1001efba-0x1001efc4, and runs its next step at once;
                # 202's dive step the kid's sequence, 0x100221dd-0x100221e3)
                arg = arg_vars[-1] if arg_vars else None
                idx = seq_vars.get(arg, [last_elem] if last_elem is not None else [])
                for i in idx:
                    if i is not None and i < len(ev) and not ev[i][0].startswith('O'):
                        ev[i] = ('O' + ev[i][0],) + tuple(ev[i][1:])
            elif fn == 'fcn.10009b58' and lea_ecx and gpush:
                # a string assigned to a local from a global's address (211's
                # toilet step: the women's or the men's wc by the sign,
                # 0x10030e34-0x10030e45)
                vars_[lea_ecx] = gpush[-1]
            elif fn == 'fcn.10049246':
                # the queue's push with a first run (its last parameter, the
                # first pushed, nonzero: fcn.10049246 runs the job's update
                # at once, 0x1004926c-0x10049289): a step's own sequence
                # pushed this way has its first element in the step's tick,
                # not the next (205's rockets step, 0x100248e9: the rocket's
                # start_rocket in the arrival's tick on the original, where
                # the other stations' first action shows a tick later); a
                # sequence built for another actor's queue is that actor's
                if (first_push or carry_push) and not (ecx_var in actor_vars):
                    ev.append(('PUSHNOW',))
                carry_push = None
            elif fn in ('fcn.1000aeb8', 'fcn.1000ae19', 'fcn.100088be', 'fcn.10059e30', 'fcn.10009b58',
                        'fcn.1000ee93', 'fcn.1000eec6', 'fcn.1000ef28', 'fcn.10049216'):
                pass
            elif fn == 'fcn.10013269' and latch:
                al = 1
            else:
                al = unknown   # an unknown predicate (a trigger latch, another actor's
                               # state) reads false, or true on a poll's re-run
            slots = []; this_k = None; edx_g = None; edx_names = []
            gpush = []; lea_ecx = None; pushed_lea = None; ecx_var = None; arg_vars = []
            first_push = None
            k += 1; continue
        # the flags: ZF from the tests the scripts branch on; any other
        # flag-setting instruction leaves them unknown
        if t == 'test al, al' or re.match(r'cmp al, (bl|0)$', t):
            zf = None if al is None else (al == 0); k += 1; continue
        m = re.match(r'cmp byte \[ebp - (0x[0-9a-f]+)\], (bl|0)$', t)
        if m:
            v = bytevars.get(m.group(1)); zf = None if v is None else (v == 0); k += 1; continue
        m = re.match(r'cmp byte \[(e[a-z]x) \+ (0x[0-9a-f]+)\], (bl|0)$', t)
        if m and m.group(1) in stepr:
            zf = (bytevars.get('obj' + m.group(2)) or 0) == 0; k += 1; continue
        m = re.match(r'cmp byte \[e(?:di|si|bx|cx) \+ (0x[0-9a-f]+)\], (bl|0)$', t)
        if m:
            # the step object's own byte (ecx is the step at its entry: 214's
            # hatch test at 0x1003a513)
            zf = (bytevars.get('obj' + m.group(1)) or 0) == 0; k += 1; continue
        m = re.match(r'cmp dword \[ebp - (0x[0-9a-f]+)\], (ebx|0)$', t)
        if m and m.group(1) in vars_:
            # IsVariant's out against null: set when one of its objects is
            # present (214's bouquet at 0x1003b48f)
            zf = vars_[m.group(1)] is None or not lv.is_present(vars_[m.group(1)]); k += 1; continue
        if re.match(r'(cmp|test|add|sub|and|or|xor|inc|dec|neg|sbb|adc|shl|shr|sar) ', t):
            zf = None
        m = re.match(r'j(e|ne|z|nz) (0x[0-9a-f]+)$', t)
        if m:
            if zf is not None:
                take = zf if m.group(1) in ('e', 'z') else (not zf)
                if take: k = at(int(m.group(2), 16)); continue
            k += 1; continue
        m = re.match(r'jmp (0x[0-9a-f]+)$', t)
        if m: k = at(int(m.group(1), 16)); continue
        k += 1
    return ev, nxt
def walk(lv, start, maxsteps=80, trace=False, bytes0=None, snaps=None):
    """the steps from `start`: [(step, events, next)] and the index the lap
    loops back to (None when it stops); `snaps` collects the scene and the
    step bytes as the walk enters each step"""
    steps = []; cur = start; seenkeys = {}; bytevars = dict(bytes0 or {})
    for _ in range(maxsteps):
        key = (cur, tuple(sorted((k, v) for k, v in bytevars.items() if k.startswith('obj'))))
        if key in seenkeys: return steps, seenkeys[key]
        seenkeys[key] = len(steps)
        if snaps is not None:
            snaps.append((set(lv.present), dict(bytevars)))
        ev, nxt = run_step(lv, cur, dict(bytevars), trace=trace)
        if nxt is None or nxt == cur:
            b2 = dict(bytevars)
            run_step(lv, cur, b2)
            if any(k.startswith('obj') and b2.get(k) != bytevars.get(k) for k in b2):
                # a step in phases: its first pass writes its own byte and
                # returns, the next one goes on (205's mat: the `talk`, then —
                # the byte cleared — the 72-tick wait and the table)
                ev2, nxt2 = run_step(lv, cur, dict(b2), trace=trace)
                if nxt2 is not None and nxt2 != cur:
                    bytevars.update(b2)
                    run_step(lv, cur, bytevars)
                    steps.append((cur, ev + ev2, nxt2))
                    cur = nxt2
                    continue
            # a poll: the step re-runs each tick until its trigger holds (a latch
            # fcn.10013269, another actor's state) — the pass that hands over
            ev2, nxt2 = run_step(lv, cur, bytevars, trace=trace, unknown=1)
            if nxt2 is not None and nxt2 != cur:
                ev, nxt = [('POLL',)] + ev2, nxt2
            else:
                run_step(lv, cur, bytevars)
        else:
            run_step(lv, cur, bytevars)
        steps.append((cur, ev, nxt))
        if nxt is None: return steps, None
        cur = nxt
    return steps, None
def level_start(n):
    """the level's main routine step, found as routine_order_s2.py does: the function whose
    GoTo/DoAction names best match the level's objects"""
    import collections
    hdrs = []
    hdr = re.compile(r'^\s*(\d+): (fcn\.[0-9a-f]+)')
    for i, l in enumerate(L):
        h = hdr.match(l)
        if h: hdrs.append((i, h.group(2)))
    pc = canon.pc_level(n)
    objs = set(x.replace('/', '_') for x in re.findall(r'<object name="([^"]+)"', canon.read('%s/nfh2/x/%s/objects.xml' % (canon.ROOT, pc['folder']))))
    best = (0, None, None)
    for j, (i0, name) in enumerate(hdrs):
        i1 = hdrs[j + 1][0] if j + 1 < len(hdrs) else len(L)
        cnt = 0
        for k in range(i0, i1):
            if 'call fcn.1000e3e0' in L[k] or 'call fcn.10002cd5' in L[k]:
                for jj in range(k - 1, k - 40, -1):
                    ms = re.findall(r'0x100[de][0-9a-f]{4}', L[jj])
                    hit = [G2.get(x) for x in ms if G2.get(x) in objs]
                    if hit: cnt += 1; break
        if cnt > best[0]: best = (cnt, name, i0)
    k0 = best[2]
    while 'call fcn.1000e3e0' not in L[k0] and 'call fcn.10002cd5' not in L[k0]: k0 += 1
    while k0 > 0 and 'call fcn.10059e30' not in L[k0]: k0 -= 1
    return ins(k0)[0] - 5


# -- durations (the Season 1 rule of tools/pcref/lap_model.py) ----------------------
def _frames_of(text):
    """{(object, animation): frames} of an anims.xml, tag by tag: an empty
    `<object … />` or `<animation … />` holds nothing (the pairing of an
    open tag with the next close one had given 205's `putski` and 204's gong
    and jade dummy to their neighbours)"""
    out = {}; obj = None; anim = None
    for m in re.finditer(r'<(/?)(object|animation|frame)\b([^>]*?)(/?)>', text):
        close, tag, attrs, empty = m.groups()
        if tag == 'object':
            nm = re.search(r'name="([^"]+)"', attrs)
            obj = nm.group(1) if (nm and not close and not empty) else None
            anim = None
        elif tag == 'animation':
            nm = re.search(r'name="([^"]+)"', attrs)
            if close:
                anim = None
            elif obj is not None and nm:
                out[(obj, nm.group(1))] = 0
                anim = None if empty else nm.group(1)
        elif anim is not None:
            out[(obj, anim)] += 1
    return out


def _loops_of(text):
    """{(object, animation)} of an anims.xml's type="loop" animations"""
    out = set(); obj = None
    for m in re.finditer(r'<(/?)(object|animation)\b([^>]*?)(/?)>', text):
        close, tag, attrs, empty = m.groups()
        if tag == 'object':
            nm = re.search(r'name="([^"]+)"', attrs)
            obj = nm.group(1) if (nm and not close and not empty) else None
        elif not close and obj is not None and re.search(r'\btype="loop"', attrs):
            nm = re.search(r'name="([^"]+)"', attrs)
            if nm:
                out.add((obj, nm.group(1)))
    return out


def _actions_of(text):
    """{object or actor name: {'gfx': .., 'act': {(actor, name): attrs}}}"""
    out = {}
    for om in re.finditer(r'<(object|actor|door) name="([^"]+)"([^>]*?)(/?)>', text):
        if om.group(4):
            continue                     # a self-closing tag holds no actions
        end = text.find('</%s>' % om.group(1), om.end())
        body = text[om.end():end if end >= 0 else len(text)]
        gfx = dict(re.findall(r'(\w+)="([^"]*)"', om.group(3))).get('gfx')
        e = out.setdefault(om.group(2), {'gfx': gfx, 'act': {}, 'flags': set()})
        e['flags'] |= set(re.findall(r'<flag name="([^"]+)"', body))
        for a in re.finditer(r'<action ([^>]*)>', body):
            at = dict(re.findall(r'(\w+)="([^"]*)"', a.group(1)))
            if not a.group(1).rstrip().endswith('/'):
                # the action's <translation object="false">: the actor moved by
                # `destination` over the action (the object's own with "true")
                close = body.find('</action>', a.end())
                inner = body[a.end():close if close >= 0 else len(body)]
                tr = [tuple(int(v) for v in m.split('/')) for m in re.findall(
                    r'<translation object="false"[^>]*destination="(-?\d+/-?\d+)"', inner)]
                if tr:
                    at['_tr'] = (sum(x for x, _y in tr), sum(y for _x, y in tr))
                # its <trick> records, their attributes by name (Loader.dll
                # reads each by its atom, 0x10009b8f-0x10009c9f: 211's
                # phone_normal carries jingle before time): fcn.1000140b
                # credits each named one once, on the level tick its `time`
                # equals the action's elapsed count (the cmp at 0x10001455),
                # and plays jingle_joke on that tick for each with
                # jingle="true", named or not (0x10001528-0x1000153f)
                recs = [dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
                        for m in re.finditer(r'<trick\b([^>]*)>', inner)]
                at['_tricks'] = [(r['name'], int(r['time'])) for r in recs
                                 if r.get('name') and r.get('time', '').isdigit()]
                at['_jingles'] = [int(r['time']) for r in recs
                                  if r.get('jingle') == 'true' and r.get('time', '').isdigit()]
            e['act'][(at.get('actor'), at.get('name'))] = at
    return out


class Data:
    def __init__(self, n):
        folder = canon.pc_level(n)['folder']
        X = '%s/nfh2/x' % canon.ROOT
        self.objects = _actions_of(canon.read('%s/%s/objects.xml' % (X, folder)))
        self.generic = _actions_of(canon.read('%s/generic/objects.xml' % X))
        self.frames = _frames_of(canon.read('%s/%s/anims.xml' % (X, folder)))
        self.gframes = _frames_of(canon.read('%s/generic/anims.xml' % X))
        self.loops = _loops_of(canon.read('%s/%s/anims.xml' % (X, folder))) \
            | _loops_of(canon.read('%s/generic/anims.xml' % X))
        # the code's constants spell 'room/object' as 'room_object'; rooms have
        # underscores of their own (fire_fakir, tadj_mahal, coal_area)
        self.real = {k.replace('/', '_'): k for k in self.objects}
        self.n = n
        self._geom = None

    def geom(self):
        """the level's Geometry (the walks a flow's GoTo elements make)"""
        if self._geom is None:
            self._geom = Geometry(self.n)
        return self._geom

    def flags_of(self, obj):
        """the object's objects.xml flags"""
        e = self.objects.get(self.real.get(obj, obj)) or self.generic.get(obj) or {}
        return e.get('flags') or set()

    def translation(self, obj, name, actor='neighbor'):
        """the actor's net move over an action (its <translation object="false">
        destinations summed, px), (0, 0) without one — 205's skiing leaves the
        neighbour 400 px left of the skis, 209's coal walk 190 px right of the
        coal, 212's cliff enter 175 px left of the cliff"""
        e = self.objects.get(self.real.get(obj, obj)) or self.generic.get(obj) or {}
        a = (e.get('act') or {}).get((actor, name)) or {}
        return a.get('_tr', (0, 0))

    def _records(self, obj, name, actor, key):
        """an action's <trick> records of one kind ('_tricks' or '_jingles')
        — by the actor's record, else the object's own action of that name
        — each `time` clamped to the action's: Loader.dll's <trick> parser
        stores clamp(time, 0, the action's time) (0x10009bc9-0x10009c0a:
        the `time` attribute, 0x100080d8 the clamp, the action's time at
        [ebx+0x1c] from 0x10009866), so a record past its action's end pays
        on its last count — 202's shark 144 on the shark sea's `enter` of
        36, 207's divingboard_spring 20 on the dive's 17, 208's
        platform_crash 39 on the crash's 38, 213's bullride 43 on the
        manipulated controls' `use` of 27"""
        o = self.real.get(obj, obj)
        e = self.objects.get(o) or self.generic.get(obj) or {}
        acts = e.get('act') or {}
        a = acts.get((actor, name))
        if a is None:
            a = next((v for (ac, nm), v in acts.items() if nm == name), None)
        if a is None:
            return []
        cap = self._time(e, a, o)
        clamp = (lambda t: t) if cap is None else (lambda t: max(0, min(t, cap)))
        if key == '_tricks':
            return [(nm, clamp(t)) for nm, t in a.get('_tricks') or ()]
        return [clamp(t) for t in a.get('_jingles') or ()]

    def tricks(self, obj, name, actor='neighbor'):
        """the action's named trick records [(name, time)] (_records)"""
        return self._records(obj, name, actor, '_tricks')

    def jingles(self, obj, name, actor='neighbor'):
        """the action's jingle_joke ticks: the `time` of each of its <trick>
        records with jingle="true", named or not (fcn.1000140b,
        0x10001528-0x1000153f; _records)"""
        return self._records(obj, name, actor, '_jingles')

    def _record(self, obj, name, actor='neighbor'):
        """(the owner's entry, the action record, the owner's name) of an
        action: the actor's record in the object's (a level's own actor
        record adds to the generic one: 205's neighbor — crash, pant, talk —
        over lookaround, shout …), else the object's own action of that
        name (the fakir's `play`: actor = the object; else another actor's
        but Woody's); None if the data has none"""
        o = self.real.get(obj, obj)
        e = self.objects.get(o) or self.generic.get(obj)
        if e is None:
            return None
        g = self.generic.get(obj)
        if (actor, name) not in e['act'] and g is not None and (actor, name) in g['act']:
            e = g
        a = e['act'].get((actor, name))
        if a is None:
            own = [v for (ac, nm), v in e['act'].items() if nm == name and ac == o] \
                or [v for (ac, nm), v in e['act'].items() if nm == name and ac not in ('woody',)]
            if not own:
                return None
            a = own[0]
        return e, a, o

    def _auto_frames(self, e, a, o):
        """the longer of the action's actor's animation (the actor's set)
        and its object's (the gfx's set) as Loader.dll counts them for
        time="auto" (0x10009704-0x100097fc): a oneshot's frames, a loop or
        a missing animation -1 (0x10004781 with its flag 1: the anim's
        loop byte, 0x10004812-0x10004823), "inv" not asked (0x10009730);
        None when the data has neither animation at all"""
        seen = False

        def frames(owner, anim, *alts):
            nonlocal seen
            for k in (owner,) + alts:
                if (k, anim) in self.loops:
                    seen = True
                    return -1
                f = self.frames.get((k, anim))
                if f is None:
                    f = self.gframes.get((k, anim))
                if f is not None:
                    seen = True
                    return f
            return -1
        v = 0
        ac, aa = a.get('actor'), a.get('actoranim')
        if ac and aa and aa != 'inv':
            v = frames(ac, aa)
        oa = a.get('objanim')
        if oa and oa != 'inv':
            v = max(v, frames(e['gfx'] or o, oa, o))
        if not seen and ((aa and aa != 'inv') or (oa and oa != 'inv')):
            return None
        return v

    def action_ticks(self, obj, name, actor='neighbor'):
        """the ticks an action takes in its actor's queue: its DoActions
        job's (job_ticks, the Loader's time + 2 — an auto action its
        governing animation's frames and one, a time="N" one N + 2); None
        if unknown. Until 2026-09-25 an auto action counted its actor's
        animation's frames first, loops included, and a time="N" one N:
        202's sub `dive` was the kid's play_remote (62) where the sub's
        sub_dive (191) governs, 205's chef `cut_eel` the neighbour's `wait`
        loop (63) where the chef's `cut` (31) does"""
        return self.job_ticks(obj, name, actor)

    def loader_time(self, obj, name, actor='neighbor'):
        """the action record's time as Loader.dll stores it (+0x28 of its
        action record, 0x10009842): time="N" as N; auto the governing
        animation's frames (_auto_frames) less one, at least 0
        (0x1000982b-0x10009842); None if the action is not in the data or
        its animations are not"""
        r = self._record(obj, name, actor)
        if r is None:
            return None
        return self._time(*r)

    def _time(self, e, a, o):
        """an action record's time as the Loader stores it (loader_time)"""
        t = a.get('time', 'auto')
        if t.isdigit():
            return int(t)
        v = self._auto_frames(e, a, o)
        if v is None:
            return None
        return max(v - 1, 0)

    def job_ticks(self, obj, name, actor='neighbor'):
        """the ticks of the action's DoActions job from its first update to
        its last — the state 0 update, a count up to the record's time
        (fcn.100011f2: +0x28 past +0x24), the state 2 update that sets the
        next animations and posts the action's behavior (fcn.1004000a,
        0x10002708) and ends the job: the Loader's time + 2"""
        t = self.loader_time(obj, name, actor)
        return None if t is None else t + 2


# the elements done on their first update (the sequence's element returns 1 at
# once): Ef82b hides an object (vtable 0x100ab984, update 0x1000cf2a:
# fcn.10042b9e), Efac4 sets an actor's flag (vtable 0x100ab9a8, update
# 0x1000d037: fcn.100450bf with the element's two values)
INSTANT = {'Ef499', 'Ef8cd', 'Ef41f', 'SWITCH', 'SET', 'Ef82b', 'Efac4', 'Ef779'}


# the elements a sequence finishes on their first update: each takes its
# tick (the sequence, vtable 0x100ab6c0, update 0x1000ad52, pushes an
# element with a first run, fcn.10049246, and returns 0, so the queue's
# runner, fcn.100492a8, goes on no further that tick)
TICK_ELEMENTS = INSTANT | {'Eebbf', 'Ef51a'}


# a step's own ticks before its sequence's first element where it walks: the
# GoTo's done tick, in which the step runs again and pushes the sequence
# without a first run, and the sequence's first update (step_ticks) — one
# where it does not
WALK_STEP_TICKS = 2


def _go_target(ev, inside=None):
    """the object the step's GoTo walks to: its own (fcn.1000e3e0), or the
    bar helper's — fcn.1000e7f2 calls fcn.1000e3e0 with its hideout
    (0x1000e98d-0x1000e9b3) and returns while the GoTo walks, unless the
    actor is in the hideout already (its first branch, fcn.10049190 and the
    name compare, makes the bar at once: 209's curtain, entered from the shoe
    mat by the shoe step's own `enter` element, fcn.10006bd4, which walks
    nowhere); None where the step has neither"""
    go = next((e[1] for e in ev if e[0] == 'GO'), None)
    if go is None:
        we = next((e for e in ev if e[0] == 'WAITEVENT'), None)
        if we is not None:
            go = next((x for x in we[1] if isinstance(x, str) and '_' in x and not x.startswith('$')), None)
            if go is not None and inside is not None and go.replace('/', '_') == str(inside).replace('/', '_'):
                go = None
    return go


def _place(ctx, go):
    """the step's GoTo target as a place: the room and the `neighbor` hotspot
    where ctx carries the level's Geometry and Data (two objects at one
    hotspot are one place: the GoTo finds him there — 210's deck chair and
    the guarded one), else its name"""
    g, d = ctx.get('geom'), ctx.get('data')
    if go is None or g is None:
        return go
    obj = d.real.get(go, go) if d is not None else go
    p = g.point(obj)
    return (g.room_of(obj), tuple(p)) if p is not None else go


def step_ticks(ev, ctx):
    """the step's own ticks besides its parts: its instant elements' (a tick
    each) and the script's — the script's job (213's neighbour: update
    0x10037726 -> fcn.1000e131) runs the step and returns 0, the step's
    sequence pushed without a first run (fcn.10049216) starting on the
    tick after; a step that walks returns once its GoTo is pushed
    (fcn.1000e3e0 -> fcn.10007a10, the same way; 0x1001e0ce-0x1001e0d5),
    the walk's first step is the GoTo's first update's (walk_span), and
    after the arrival — the GoTo's +0x14 set in its tick (0x10007670) —
    the GoTo is done on its next update (0x10007409) and the step, run
    again there, pushes its sequence: 2 ticks besides the walk, 1 for a
    step at the place of the last (ctx['go']). Until 2026-09-27 a tick
    more, a first GoTo tick before the walk"""
    n = sum(1 for e in ev if _is_instant(e))
    go = _place(ctx, _go_target(ev, ctx.get('inside_before')))
    walks = go is not None and go != ctx.get('go')
    if go is not None:
        ctx['go'] = go
    ctx['walks'] = walks
    # a step that calls its next step itself (CALLNEXT) builds no sequence
    # of its own: the next one's starts in the tick it runs again in
    own = 1 if any(e[0] == 'CALLNEXT' for e in ev) else 0
    # (a sequence pushed with a first run starts in the step's own tick:
    # ('PUSHNOW',), fcn.10049246 — 205's rockets, the rocket's start_rocket
    # in the arrival's tick on the original)
    now = 1 if any(e[0] == 'PUSHNOW' for e in ev) else 0
    return n + (WALK_STEP_TICKS if walks else 1) - own - now


def station_ticks(d, ev, ctx=None):
    """the step's parts [(object, action, ticks)] — DoActions, the enter/leave of
    E6bd4/E6c2e, a bar's enter and ticks (action 'bar'); the message elements
    instant; the rest unknown (ticks None). `ctx` carries the last hideout
    across steps (a leave whose object is a local of an earlier step). The
    step's own ticks (step_ticks) go with its first timed part, or with the
    next step's where it has none (a walk-by: 202's rake)"""
    ctx = {} if ctx is None else ctx
    ctx['inside_before'] = ctx.get('inside')
    parts = _station_parts(d, ev, ctx)
    extra = step_ticks(ev, ctx) + ctx.pop('carry', 0)
    # (the other actor's instants he waits through, a tick each)
    extra += sum(1 for i in _waited(d, ev, ctx.get('actor', 'neighbor'))
                 if ev[i][0][1:] in TICK_ELEMENTS)
    hid = ctx['inside_before']
    if ctx.get('walks') and hid and not any(e[0] in ('E6bd4', 'E6c2e') for e in ev[:1]):
        # a walk from inside a hideout: the route's first update pushes the
        # hideout's leave (fcn.10049190 -> fcn.10006c2e, with a first run,
        # 0x1000a840-0x1000a87e) and paths from the next — the leave's job
        # before the walk, from its `<actor>_out` (lap_steps puts it on the
        # step before: 208's platform, left on the way to the shoe cleaner)
        ctx['route_leave'] = hid
        if ctx.get('inside') == hid:
            ctx['inside'] = None
    k = next((i for i, p in enumerate(parts) if p[2] is not None), None)
    if k is None:
        ctx['carry'] = extra
    else:
        o, a, t = parts[k]
        parts[k] = (o, a, t + extra)
    return parts


def _station_parts(d, ev, ctx):
    parts = []
    for e in ev:
        k = e[0]
        if k == 'DO':
            who = ctx.get('actor', 'neighbor')
            names = [x for x in [who if y == '$self' else y for y in e[1]] if not x.startswith('$')]
            rec = d._record(names[0], names[1], who) if len(names) >= 2 else None
            owner = rec[1].get('actor') if rec is not None else None
            if owner is not None and owner != who and owner.replace('/', '_') == names[0]:
                # an action of the object's own actor (209's fakir: `spit`,
                # actor="fire_fakir/fakir"): the job goes on its queue and his
                # steps go on without it (fcn.10049216 pushes it there)
                continue
            if len(names) >= 2:
                parts.append((names[0], names[1], d.action_ticks(names[0], names[1], who)))
                if ctx.get('pos'):
                    # the action's <translation> moves him (Data.translation)
                    tx, ty = d.translation(names[0], names[1], ctx.get('actor', 'neighbor'))
                    r, x, y = ctx['pos']
                    ctx['pos'] = (r, x + tx, y + ty)
            else:
                parts.append((names[0] if names else '?', '?', None))
                ctx['pos'] = None
        elif k == 'EA30':
            # fcn.1000ea30's enter: none when the actor is in the hideout
            # already (202's beer step on the mat he lies on)
            names = [x for x in e[1] if not x.startswith('$')]
            if names and ctx.get('inside') != names[0]:
                who = ctx.get('actor', 'neighbor')
                parts.append((names[0], 'enter', d.action_ticks(names[0], 'enter', who)))
                ctx['pos'] = None
            if names:
                ctx['hideout'] = names[0]; ctx['inside'] = names[0]
        elif k in ('E6bd4', 'E6c2e'):
            names = [x for x in e[1] if not x.startswith('$')]
            if not names and ctx.get('hideout'):
                names = [ctx['hideout']]
            act = 'enter' if k == 'E6bd4' else 'leave'
            if names: ctx['hideout'] = names[0]
            ctx['inside'] = names[0] if (names and act == 'enter') else None
            who = ctx.get('actor', 'neighbor')
            parts.append((names[0] if names else '?', act, d.action_ticks(names[0], act, who) if names else None))
            if act == 'leave' and names:
                # the leave places him at the hideout's `<actor>_out`
                # (_leave_place) — where a GoTo element after it walks from
                g = d.geom()
                q = _leave_place(g, d, names[0], who)
                tx, ty = d.translation(names[0], 'leave', who)
                ctx['pos'] = (g.room_of(d.real.get(names[0], names[0])), q[0] + tx, q[1] + ty) \
                    if q is not None else None
            elif act == 'enter':
                ctx['pos'] = None
        elif k == 'WAITEVENT' and isinstance(e[2], int):
            # fcn.1000e7f2: to the hideout, its `enter` (fcn.10006bd4), then the bar
            # the hideout the step has just shown, when it shows one (202's mat
            # step swaps beachright/mat_hn for mat_hn_guarded, 0x10022d86-
            # 0x10022db9, and the bar holds him in that one), else the named one
            shown = [x[1] for x in ev[:ev.index(e)] if x[0] == 'SHOW' and x[1]]
            obj = next((x for x in reversed(shown) if 'neighbor_hideout' in d.flags_of(x)), None) \
                or next((x for x in e[1] if d.real.get(x) or x in d.objects), None)
            # (already inside — 209's curtain entered by the step — no second enter:
            # the helper's first branch makes the bar at once)
            if obj and ctx.get('inside') != obj:
                t = d.action_ticks(obj, 'enter')
                if t is not None:
                    parts.append((obj, 'enter', t))
            if obj: ctx['hideout'] = obj; ctx['inside'] = obj
            # (the bar's object counts its ticks from the tick after it is
            # made — the null icon's — and the continuation it hands over to
            # runs the tick after the last: the originals' runs, 202's mat
            # 71 -> 192, 208's platform 66 -> 127, 209's curtain 251 -> 372)
            parts.append((obj or '?', 'bar', e[2] + 1))
        elif k == 'ODO':
            # another actor's job (run_step: pushed onto its queue): his
            # steps go on without it, but for one whose record posts him a
            # behaviour, which the step after it waits for (204's gong: the
            # Elvis's `use`, behavior="gong" behavioractor="neighbor", and
            # the idle step 0x10031b70's latch); the fakir's `play` and
            # `stop` (208) and the kid's dive (202) and sand lion (205) none
            who = ctx.get('actor', 'neighbor')
            names = [x for x in e[1] if not x.startswith('$')]
            if _waits_on(d, e, who):
                # (the behaviour is posted in the job's done tick, on its
                # actor's queue — run after his own in the tick —, and his
                # step's latch reads it the tick after: 204's gong on the
                # original, the Elvis's `use` from 4067, the post in 4128,
                # his leave step's run in 4129)
                t = d.action_ticks(names[0], names[1], who)
                parts.append((names[0], names[1], t + 1 if t is not None else None))
        elif k == 'WAIT':
            # (the wait counts its ticks down from the tick after it is
            # pushed and is done the tick after the last, as a bar is: 205's
            # mat on the original — the talk done in 27, the wait's 72, the
            # table's step in 100)
            parts.append(('-', 'wait', e[2][-1] + 1 if e[2] else None))
        elif k == 'GOEL':
            # a GoTo element: pushed with a first run (the sequence's
            # update 0x1000ad52, fcn.10049246), its walk from its first
            # update to the arrival (walk_span's ticks); done on its next
            # update, in the tick the sequence pushes the next element —
            # from where the flow's last hideout leave put him, else unknown
            names = [x for x in e[1] if not x.startswith('$')]
            obj = d.real.get(names[0], names[0]) if names else None
            hs = names[1] if len(names) > 1 else None
            t = None
            if obj and ctx.get('pos'):
                kw = {'gait': ctx['gait']} if ctx.get('gait') else {}
                t, pos = walk_span(d.geom(), ctx['pos'], obj, ctx.get('actor', 'neighbor'), d, hotspot=hs, **kw)
                ctx['pos'] = pos if t is not None else None
            parts.append((names[0] if names else '?', 'goto', t))
        elif k == 'PLACE':
            # the step puts him on an object's hotspot of his own (run_step:
            # fcn.10049e01 and fcn.100418f6 in the step's run, no element) —
            # where the parts after it play and his next walk leaves from
            # (211's boat: the ladder's `neighbor`, 58 / 793, the original's
            # run: there in the tick after the ladder step's, 3927)
            g = d.geom()
            obj = d.real.get(e[1][0], e[1][0])
            q = g.point(obj, e[1][1]) if obj else None
            ctx['pos'] = (g.room_of(obj), q[0], q[1]) if q is not None else None
        elif k == 'GAIT':
            # the step sets the actor's gait: 2 the run, else the walk
            ctx['gait'] = 'mr' if (e[2] and e[2][0] == 2) else None
        elif k == 'E2f40' and len(e) > 3 and e[3] == 'instant':
            continue
        elif k == 'Ef779':
            # an object shown in a room: vtable 0x100ab978, update 0x1000ce9c
            # (fcn.10043d66, then 1 at once)
            continue
        elif k == 'Eebbf':
            # the camera back (fcn.1000ebbf -> fcn.1000dc0c: vtable
            # 0x100ab954, the camera's update 0x1000d70b): its flags from
            # the builder's argument, bit 0 clear -> fcn.1000d559, whose one
            # return is `mov al, 1` (0x1000d6fd) — done on its first update
            # (206's being_hit after the SHOUT, 0x1002df34)
            continue
        elif k == 'Ef51a':
            # the camera on the neighbour, done on its first update: the
            # builder fcn.1000f51a sets the flag 8 for a nonzero last
            # argument, with which the update (0x1000d70b -> fcn.1000d31a,
            # 0x1000d33d-0x1000d354) waits while the level's slot 0x50 holds
            # — [level+0xc] set, Woody's mini-game running (the level update
            # runs the game object at +0xc, 0x10044816-0x1004482b); no
            # mini-game in the lap, no wait
            continue
        elif k in ('WAITEVENT', 'POLL', 'SHOUT', 'Eebbf', 'Ef51a', 'Ef779', 'E2f40', 'E807f', 'RUNGO'):
            parts.append(('-', k, None))
    return parts


# the step a lap starts from where it is not the level's first: 210's lap runs
# from the Mother's `order` (his handler 0x1001b4f6 -> 0x1001aecc: the walk to
# Fifi and her `tickle`, then the take 0x1001aac8, the level's first step)
LAP_START = {210: 0x1001aecc,
             # 205's from his play at the table (0x100254d5 -> 0x100251eb: the
             # skis), which waits for Olga, round to the table again
             205: 0x100251eb,
             # 207's from his dive (0x100169c5's continuation, the bar) round
             # to the board again, which waits for the Mother in her chair
             207: 0x100164ee,
             # 204's from the gong's `leave` (his handler's `gong`, 0x10033236)
             # round to the gong, where the idle step 0x10031b70 waits for it
             204: 0x10032f52,
             # 201's free lap (the tutorial's end, 0x1002947b -> 0x100291cf, joins it
             # at the puddle): the rail's look round to the puddle again
             201: 0x10028f86}
# the switches the co-actors' scripts keep over the lap, (hidden, shown)
# (207's Olga lies on her mat when he brings the shell: mat_guarded, whose
# `shell` he plays, in the plain mat's place)
LAP_PRESENT = {207: (('beachright_mat', 'beachright_mat_guarded'),),
               # 201's director has shown the trickable puddle in the closed
               # one's place (0x10027ac5) before the lap is free
               201: (('topright_waterpuddle_closed', 'topright_waterpuddle'),)}
# the step object's bytes at a lap's start (205's script arms its mat step's
# `talk` in its constructor, 0x10025a9f, and the table step re-arms it)
LAP_BYTES = {205: {'obj0xd': 1}}
# a step whose poll waits through another actor's own steps, which his job
# before it starts: {level: {step: (actor, his hotspot the actor is put at and
# comes back to, the object and hotspot it walks to, its job there)}} — 210's
# elephant: his `put1` shows Fifi (objnextanim ms3), her step 0x10018239 —
# once she is no longer `inv` — walks her to the elephant's `fifi` hotspot
# and plays `dogattack` (0x1001841f), her next 0x10017f4a walks her back to
# his `fifi_1` hotspot (the "1" at 0x100ac45c through fcn.1003cc45) and sets
# `help` (fcn.10043d66); his step 0x10019ddb polls her there and `help`
# (fcn.1000e172, fcn.1000ec67) before his `take1` (co_cycle_ticks)
CO_CYCLE = {210: {0x10019ddb: ('fifi', 'fifi_1', 'bar/elefant', 'fifi', 'dogattack')}}


def co_cycle_ticks(n, step, d=None, g=None):
    """the ticks CO_CYCLE's actor takes from his job's end to his poll's pass:
    her GoTo to the object (walk_span's moves and the tick its step runs
    again in), her job there from the tick after, her GoTo back to his
    hotspot the same and the tick his poll sees `help` on; None where a
    part is unknown"""
    spec = CO_CYCLE.get(n, {}).get(step)
    if spec is None:
        return None
    actor, his, obj, hot, job = spec
    d = d or Data(n); g = g or d.geom()
    me = g.point(obj, 'neighbor', exact=True)
    off = re.search(r'<actor name="neighbor"[^>]*>(?:(?!</actor>).)*?<hotspot name="%s" offset="(-?\d+)/(-?\d+)"' % his,
                    g.ob, re.S)
    if me is None or off is None:
        return None
    room = g.room_of(obj)
    put = (room, me[0] + int(off.group(1)), me[1] + int(off.group(2)))
    t1, at = walk_span(g, put, obj, actor, d, hotspot=hot)
    tj = d.action_ticks(d.real.get(obj.replace('/', '_'), obj), job, actor)
    t2, _p = walk_span(g, at, put, actor, d)
    if None in (t1, tj, t2):
        return None
    # her GoTo's step runs in the tick his put is done in (she is shown by
    # then: his queue runs first) and again the tick after her walk's last
    # move, where it builds her job — its first update a tick on —; the
    # job's done tick runs her next step's GoTo, back and done the tick
    # after its last move; his poll sees `help` the tick after that. The
    # original's 210: his put done in 997, her ten moves 998-1007, the
    # `dogattack` built in 1008 and 82 ticks from 1009, the goto back in
    # 1091, ten moves 1092-1101, `help` in 1102, his take1 built in 1103
    return (t1 + 1) + (1 + tj) + (t2 + 1) + 1


def lap_steps(n):
    """the untricked lap: [(index, step address, icon, objects, parts)] and the
    loop's first index (None when the walk stops)"""
    d = Data(n)
    st = LAP_START.get(n) or level_start(n); lv = Level(n)
    for hid, shown in LAP_PRESENT.get(n, ()):
        lv.present.discard(hid); lv.present.add(shown)
    snaps = []
    steps, loop = walk(lv, st, bytes0=LAP_BYTES.get(n), snaps=snaps)
    out = []; ctx = {'geom': Geometry(n), 'data': d}
    for i, (cur, ev, nxt) in enumerate(steps):
        ic = [e[1] for e in ev if e[0] == 'IC']
        stay = ic[-1][0] if ic and ic[-1] else None
        walk_ic = stay
        if any(e[0] == 'GO' for e in ev) and i < len(snaps):
            # the first run, the GoTo under way: the icon the walk shows
            keep = set(lv.present)
            lv.present = set(snaps[i][0])
            evw, _nw = run_step(lv, cur, dict(snaps[i][1]), walking=1)
            lv.present = keep
            icw = [e[1] for e in evw if e[0] == 'IC']
            walk_ic = icw[-1][0] if icw and icw[-1] else None
        LAP_ICONS.setdefault(n, {})[i] = (walk_ic, stay)
        objs = set()
        for e in ev:
            if len(e) < 2:
                continue
            for x in (e[1] if isinstance(e[1], list) else [e[1]]):
                if isinstance(x, str) and not x.startswith('$'):
                    objs.add(x)
        parts = station_ticks(d, ev, ctx)
        if cur in CO_CYCLE.get(n, {}):
            # the wait for the other actor's round (co_cycle_ticks)
            parts.insert(0, (CO_CYCLE[n][cur][0], 'cycle', co_cycle_ticks(n, cur, d, ctx['geom'])))
        hid = ctx.pop('route_leave', None)
        if hid and out:
            # the route's leave of the hideout the last step left him in
            # (station_ticks): its time and placement the last row's — after
            # this step's icon (fcn.100422a5 before its GoTo: ROUTE_LEAVES)
            out[-1][4].append((hid, 'leave', d.action_ticks(hid, 'leave')))
            LAP_LEAVES.setdefault(n, {})[out[-1][0]] = hid
            ROUTE_LEAVES.setdefault(n, {})[out[-1][0]] = hid
        out.append((i, cur, (ic[0][0] if ic and ic[0] else '-'), objs, parts))
        LAP_WALKS.setdefault(n, {})[i] = ctx.get('walks', False)
        LAP_GOS.setdefault(n, {})[i] = _lap_target(ev, ctx.get('inside_before'))
        if any(e[0] == 'E6c2e' for e in ev):
            LAP_LEAVES.setdefault(n, {})[i] = ctx.get('hideout')
    hid = ctx.get('inside')
    if loop is not None and out and hid and LAP_WALKS[n].get(loop):
        # (the lap's last step left him inside and the loop's first walks:
        # its route's leave, after its icon — 202's sea, left on the way
        # to the bridge under the bridge's icon, E02)
        out[-1][4].append((hid, 'leave', d.action_ticks(hid, 'leave')))
        LAP_LEAVES.setdefault(n, {})[out[-1][0]] = hid
        ROUTE_LEAVES.setdefault(n, {})[out[-1][0]] = hid
    return out, loop


def role_lap(n, start, actor):
    """another actor's lap by her script from `start` (212's Mother
    0x10035048, 213's 0x100372f0, 214's 0x1003a0b8): [(step, parts)] as
    lap_steps times the neighbour's — station_ticks with the actor's
    records (her DoActions' jobs, the step's own ticks), a walk from inside
    a hideout starting with the route's leave of it (the last step's part)"""
    d = Data(n)
    steps, loop = walk(Level(n), start)
    ctx = {'geom': Geometry(n), 'data': d, 'actor': actor}
    if loop is not None:
        # the lap is a cycle: a first round sets where the last step leaves
        # her (inside a hideout — 214's chair, entered by 0x10039e6c's
        # go-and-enter, so the bar step after it finds her in it) and the
        # ticks a step hands on; the second is the lap's
        steps = steps[loop:]
        for _cur, ev, _nxt in steps:
            station_ticks(d, ev, ctx)
            ctx.pop('route_leave', None)
    out = []; lead = None
    for cur, ev, _nxt in steps:
        parts = station_ticks(d, ev, ctx)
        hid = ctx.pop('route_leave', None)
        if hid:
            leave = (hid, 'leave', d.action_ticks(hid, 'leave', actor))
            if out:
                out[-1][1].append(leave)
            else:
                # the first step's walk leaves the hideout the lap's last
                # row left her in (209's dressing room, on the way to the
                # fakir's shop)
                lead = leave
        out.append((cur, parts))
    if lead is not None and out:
        out[-1][1].append(lead)
    return out


# {level: {lap row: whether its step walks}} (lap_steps, step_ticks): a tricked
# visit's stand starts as the row's own stay does (_flow)
LAP_WALKS = {}
# {level: {lap row: the hideout its step leaves}} (lap_steps): the leave places
# him at the hideout's `<actor>_out` (_leave_place, code_places)
LAP_LEAVES = {}
# {level: {lap row: the hideout the next step's route leaves}} (lap_steps):
# that leave plays after the next step's icon (PCIconLead)
ROUTE_LEAVES = {}
# {level: {lap row: the object its step walks to}} (lap_steps, _lap_target): a
# visit whose parts span steps walks between them (_visit_walks, code_places)
LAP_GOS = {}
# {level: {lap row: (walk icon, stay icon)}} (lap_steps): fcn.100422a5's icon
# on the step's first run, its GoTo under way (run_step walking=1), and on
# the run that goes on — the arrival's; '' a null icon (the bubble hidden:
# 212's bench on its arrival, 0x10036504; 206's harpoon put, 0x1002d597),
# None where the step sets none and the last one stays (code_icons)
LAP_ICONS = {}


def _lap_target(ev, inside=None):
    """the object the step walks to on the lap: its GoTo's (fcn.1000e3e0) —
    where the name is a local, the IsVariant's pick or the first DoAction's
    object —, else the bar helper's (_go_target)"""
    for e in ev:
        if e[0] == 'GO':
            target = e[1] if e[1] and not str(e[1]).startswith('$') else None
            if target is None:
                pick = [x[2] for x in ev if x[0] == 'IFVAR' and x[2] and not str(x[2]).startswith('$')]
                dos = [x[1][0] for x in ev if x[0] == 'DO' and x[1] and not x[1][0].startswith('$') and x[1][0] != 'neighbor']
                target = (pick or dos or [None])[0]
            return target
    return _go_target(ev, inside)


def _leave_place(g, d, obj, actor='neighbor'):
    """where a hideout leave (fcn.10006c2e: vtable 0x100ab334, update
    0x1000690a) puts the actor before its `leave` plays: the object's
    `<actor>_out` hotspot — the actor's name and "out" joined
    (fcn.10049057), looked up and set as his position (fcn.10049e01,
    fcn.100418f6; 0x1000699c-0x10006a3d) — 213's picnic 5 px left of its
    `neighbor` hotspot and 10 up, the tricked picnic 225 px right, 209's
    hot coal 293 px right; None where the object has none (the lookup,
    fcn.10049a08, gives (0, 0), the object's own position: not taken)"""
    o = d.real.get(obj, obj) if (d is not None and obj) else obj
    return g.point(o, actor + '_out', exact=True) if o else None


def short(obj):
    return obj.split('_', 1)[-1] if '_' in obj else obj


def report(n):
    rows, loop = lap_steps(n)
    print('== %d  loop at step %s' % (n, loop))
    lap = 0
    for i, cur, icon, objs, parts in rows:
        tot = sum(t for _o, _a, t in parts if t is not None)
        unk = [a for _o, a, t in parts if t is None]
        if loop is not None and i >= loop: lap += tot
        print('  %s %-12s %6.2f s  %s%s' % ('>>' if i == loop else '  ', icon, tot / 12.0,
              ', '.join('%s.%s %s' % (short(o), a, '?' if t is None else round(t / 12.0, 6)) for o, a, t in parts),
              '  [unknown: %s]' % ', '.join(unk) if unk else ''))
    print("  the lap's actions: %.1f s" % (lap / 12.0))


# -- the walks (GameLogic.dll) -------------------------------------------------------
class Geometry:
    """the level's rooms (level.xml <room>: the floor line path1-path2 at path1's y,
    its <neighbor> records — the far room, the door pair, the `costs`), the
    placements (an object's room is the <room> block it stands in; a hotspot is
    relative to its object's level.xml position) and the actors' speed records
    of generic/objects.xml"""
    def __init__(self, n):
        folder = canon.pc_level(n)['folder']
        X = '%s/nfh2/x' % canon.ROOT
        lvx = canon.read('%s/%s/level.xml' % (X, folder))
        self.ob = canon.read('%s/%s/objects.xml' % (X, folder))
        go = canon.read('%s/generic/objects.xml' % X)
        self.speed = {}
        # (a level's own actors' records after the generic ones: 210's Fifi)
        for src in (go, self.ob):
            for am in re.finditer(r'<actor name="(\w+)"[^>]*(?<!/)>(.*?)</actor>', src, re.S):
                recs = [dict(re.findall(r'(\w+)="([^"]*)"', t)) for t in re.findall(r'<speed\b[^>]*/>', am.group(2))]
                if recs and am.group(1) not in self.speed:
                    self.speed[am.group(1)] = {r['name']: (int(r['speed']), int(r['start'])) for r in recs}
        self.rooms = {}
        # an object's room is the level.xml <room> it is placed in — not its
        # name's prefix (203: 'wallleft/melons' stands in groundleft)
        self.room = {}
        for rm in re.finditer(r'<room name="(\w+)" offset="[^"]+" path1="([^"]+)" path2="([^"]+)">(.*?)</room>', lvx, re.S):
            x1, y1 = map(int, rm.group(2).split('/')); x2, _ = map(int, rm.group(3).split('/'))
            nb = [dict(re.findall(r'(\w+)="([^"]*)"', t)) for t in re.findall(r'<neighbor ([^>]*)/>', rm.group(4))]
            self.rooms[rm.group(1)] = {'x1': min(x1, x2), 'x2': max(x1, x2), 'y': y1, 'nb': nb}
            for on in re.findall(r'<(?:object|actor|door) name="([^"]+)"', rm.group(4)):
                self.room[on] = rm.group(1)
        self.pos = {}
        for m2 in re.finditer(r'<(?:object|door|actor) ([^>]*)>', lvx):
            at = dict(re.findall(r'(\w+)="([^"]*)"', m2.group(1)))
            if 'name' in at and 'position' in at:
                self.pos[at['name']] = tuple(map(int, at['position'].split('/')))
        self.hot = {}
        for om in re.finditer(r'<(object|door|actor) name="([^"]+)"[^>]*?(/?)>', self.ob):
            if om.group(3):
                continue
            end = self.ob.find('</%s>' % om.group(1), om.end())
            body = self.ob[om.end():end]
            self.hot[om.group(2)] = {h: tuple(map(int, o.split('/'))) for h, o in re.findall(r'<hotspot name="(\w+)" offset="([^"]+)"', body)}
        # the doors whose pass is the actor's enter + leave (fcn.10003647):
        # {door: {actor: True}}
        self.door_acts = {}
        for dm in re.finditer(r'<door name="([^"]+)"[^>]*>(.*?)</door>', self.ob, re.S):
            self.door_acts[dm.group(1)] = set(re.findall(r'<action name="enter" actor="(\w+)"', dm.group(2)))

    def room_of(self, obj):
        return self.room.get(obj) or (obj.split('/')[0] if '/' in obj else None)

    def floor(self, room):
        return self.rooms[room]['y']

    def point(self, obj, key='neighbor', exact=False):
        h = self.hot.get(obj) or {}
        p = h.get(key) if exact else (h.get(key) or h.get('neighbor') or h.get('woody'))
        if p is None:
            return None
        ox, oy = self.pos.get(obj, (0, 0))
        return p[0] + ox, p[1] + oy

    def route(self, room, pos, room2, target, actor='neighbor'):
        """the path finder (fcn.1000a421 over fcn.1000a12d, from the GoTo's
        fcn.1000a711): Dijkstra over the rooms. A hop out of a node costs the
        Manhattan distance from the node's point to the near door's `<actor>`
        hotspot (fcn.10049e01) plus the record's `costs`, and a hop into the
        target room the far door's hotspot's distance to the target as well
        (fcn.1000a5b7, the position mode); a room is entered at the far door's
        hotspot; the open list is kept sorted by cost, a new node going before
        the equal ones (fcn.1000a097), a known room re-parented only for a lower
        cost; the goal is tested as a node is popped. The GoTo then takes, per
        pair of rooms, the room's first <neighbor> record naming the next one
        (fcn.1004ca13). Returns [(near door, far door)] or None."""
        if room == room2:
            return []
        start = {'room': room, 'pos': pos, 'cost': 0, 'parent': None}
        nodes = {room: start}
        opn = [start]

        def insert(nd):
            k = 0
            while k < len(opn) and nd['cost'] > opn[k]['cost']:
                k += 1
            opn.insert(k, nd)
        while opn:
            nd = opn.pop(0)
            if nd['room'] == room2:
                rooms = []
                while nd is not None:
                    rooms.append(nd['room']); nd = nd['parent']
                rooms.reverse()
                out = []
                for ra, rb in zip(rooms, rooms[1:]):
                    rec = next(r for r in self.rooms[ra]['nb'] if r['name'] == rb)
                    out.append((rec['doorin'], rec['doorout']))
                return out
            for rec in self.rooms.get(nd['room'], {}).get('nb', []):
                far = rec['name']
                a = self.point(rec.get('doorin'), actor, exact=True)
                b = self.point(rec.get('doorout'), actor, exact=True)
                if a is None or b is None or far not in self.rooms:
                    continue
                c = abs(nd['pos'][1] - a[1]) + abs(nd['pos'][0] - a[0]) + int(rec.get('costs', 0))
                if far == room2 and target is not None:
                    c += abs(b[1] - target[1]) + abs(b[0] - target[0])
                ex = nodes.get(far)
                if ex is not None:
                    if ex['cost'] > nd['cost'] + c:
                        ex.update(cost=nd['cost'] + c, parent=nd, pos=b)
                        if ex in opn:
                            opn.remove(ex)
                        insert(ex)
                    continue
                new = {'room': far, 'pos': b, 'cost': nd['cost'] + c, 'parent': nd}
                nodes[far] = new
                insert(new)
        return None

    def run(self, d, s):
        """ticks of one axis run of d px at s px a tick: the walk step
        (fcn.10009215) moves one axis a tick, clamped at the waypoint. The
        first horizontal tick of a movement that starts from the stand
        ms1 / ms3 facing its way adds the record's `start` (0x10009332,
        the movement's +0x2c) — a movement after another's vertical run
        starts from that run's stand, so at most a tick a walk, not
        counted here"""
        d = abs(d)
        return -(-d // s) if d else 0

    def leg_direct(self, x, y, tx, ty, actor='neighbor', gait='mg'):
        """a movement made with +0x31 set (fcn.10008f6a's last argument, 1
        from the door pass: its walk to `<actor>_in`, fcn.10003130, and its
        run back to the far room's floor, fcn.10003454): fcn.10009177 takes
        x first at the current y, then y — no floor line"""
        sp = self.speed[actor]
        v = sp[gait + '0'][0]; vd = sp[gait + '2'][0]
        h = sp[gait + '1'][0]
        return self.run(tx - x, h) + self.run(ty - y, v if ty < y else vd)

    def leg(self, x, y, tx, ty, fy, actor='neighbor', gait='mg'):
        """a movement's ticks from (x, y) to (tx, ty) with floor line fy, by the
        waypoints of fcn.10009177 (+0x31 clear): off the floor and off the
        target's x, down or up to the floor first; along it to the target's x;
        then straight to the target"""
        sp = self.speed[actor]
        v = sp[gait + '0'][0]; vd = sp[gait + '2'][0]
        h = sp[gait + '1'][0]
        t = 0
        if y != fy and x != tx:
            t += self.run(fy - y, v if fy < y else vd); y = fy
        if x != tx:
            t += self.run(tx - x, h); x = tx
        t += self.run(ty - y, v if ty < y else vd)
        return t

    def leg_avoid(self, x, y, tx, ty, fy, other, room, actor='neighbor', gait='mg'):
        """leg's ticks with the step's check against another actor of the
        room (fcn.10009889: the step fcn.10009215 computes the next place,
        fcn.10009489 tests it): a step that heads at a standing actor within
        15 px across and 50 along it, the movement's target outside that box
        (0x10009676-0x1000969d), sets the movement a detour — a vertical one
        to 50 px beside that actor at the mover's own height, on the side the
        room's path allows and else the target's (0x1000975d-0x100097c9), and
        on the way up back over to the blocked place 0x100097a5-0x100097c6 —
        and takes the step it recomputes at once (fcn.10009215 at 0x10009807,
        the check returning 0); the waypoints of fcn.10009177 go on from
        there. A walking actor (flag 0x80000) stops the step instead — not
        met here. 207's Olga down from her mat onto his point stops 15 px
        above him and goes round him"""
        sp = self.speed[actor]
        v = sp[gait + '0'][0]; vd = sp[gait + '2'][0]
        h = sp[gait + '1'][0]
        ox, oy = other
        x1, x2 = self.rooms[room]['x1'], self.rooms[room]['x2']
        inside = abs(ox - tx) < 50 and abs(oy - ty) < 15
        t = 0
        detour = []

        def step(x, y):
            if detour:
                wx, wy = detour[0]
            elif y != fy and x != tx:
                wx, wy = x, fy
            elif x != tx:
                wx, wy = tx, fy
            else:
                wx, wy = tx, ty
            if wy != y:
                s = v if wy < y else vd
                return x, y + max(-s, min(s, wy - y))
            return x + max(-h, min(h, wx - x)), y

        for _ in range(4000):
            if not detour and (x, y) == (tx, ty):
                return t
            nx, ny = step(x, y)
            t += 1
            if not inside and abs(ox - nx) < 50 and abs(oy - ny) < 15 \
                    and ((ox - nx) * (nx - x) > 0 or (oy - ny) * (ny - y) > 0):
                if nx != x:
                    return None           # (a horizontal block: not modelled)
                left, right = ox - 50, ox + 50
                if x1 > left:
                    side = right
                elif x2 < right:
                    side = left
                else:
                    side = right if tx >= x else left
                detour[:] = [(side, y)] + ([(side, ny), (nx, ny)] if ny < y else [])
                nx, ny = step(x, y)
            x, y = nx, ny
            if detour and (x, y) == detour[0]:
                detour.pop(0)
        return None

    def door_pass(self, din, dout, actor='neighbor', gait='mg', data=None):
        """the door-pass step (vtable 0x100ab1b8, fcn.1000340b / 0x10003a19)
        after the walk to the near door's `<actor>_in`: the near door's `enter`
        and the far door's `leave` when the near door has an enter action for
        the actor (fcn.10003647, fcn.10003236: the actor placed at the far
        door's `<actor>_out` between them), else a movement straight from
        `<actor>_in` to the far door's `<actor>_out` whose floor line is the
        start's y (fcn.100037f8 -> fcn.100090bd). Returns (ticks, in, out)."""
        a = self.point(din, actor + '_in', exact=True)
        b = self.point(dout, actor + '_out', exact=True)
        if a is None or b is None:
            return None, a, b
        if actor in self.door_acts.get(din, ()):
            if data is None:
                return None, a, b
            t1 = data.action_ticks(din, 'enter', actor)
            t2 = data.action_ticks(dout, 'leave', actor)
            return (None if t1 is None or t2 is None else t1 + t2), a, b
        return self.leg(a[0], a[1], b[0], b[1], a[1], actor, gait), a, b


def walk_ticks(g, frm, to, actor='neighbor', data=None, detail=None):
    """(room, x, y) -> an object's `<actor>` hotspot: the GoTo's route
    (Geometry.route), per hop the walk to the near door's `<actor>_in` along
    the room's floor (Geometry.leg) and the door pass (Geometry.door_pass),
    then the walk to the target. `detail` collects (kind, ticks) parts:
    'room' the in-room legs, 'pass' the door passes."""
    room, x, y = frm
    r2 = g.room_of(to); p2 = g.point(to, actor)
    if p2 is None or r2 not in g.rooms or room not in g.rooms:
        return None, frm
    rt = g.route(room, (x, y), r2, p2, actor)
    if rt is None:
        return None, frm
    t = 0
    for din, dout in rt:
        a = g.point(din, actor + '_in', exact=True)
        if a is None:
            return None, frm
        t1 = g.leg(x, y, a[0], a[1], g.floor(room), actor)
        t2, _a, b = g.door_pass(din, dout, actor, data=data)
        if t2 is None:
            return None, frm
        if detail is not None:
            detail.append(('room', t1)); detail.append(('pass %s' % din, t2))
        t += t1 + t2
        x, y = b; room = g.room_of(dout)
    t3 = g.leg(x, y, p2[0], p2[1], g.floor(room), actor)
    if detail is not None:
        detail.append(('room', t3))
    return t + t3, (r2, p2[0], p2[1])


def walk_span(g, frm, to, actor='neighbor', data=None, detail=None, hotspot=None, gait='mg', avoid=None):
    """(room, x, y) -> an object's `<actor>` hotspot — or the one the GoTo
    names (`hotspot`: its +0xc, fcn.10049e01 at 0x1000744d; the actor's
    name where it has none, fcn.1003cc45 at 0x10007430) — as GameLogic.dll
    runs a GoTo: (the ticks from the step that pushes it to the arrival's,
    the position). The step returns once fcn.1000e3e0 has pushed the GoTo
    without a first run (0x1001e0ce-0x1001e0d5) and runs again when it is
    done. The GoTo's first update pushes the route (fcn.1000a4aa, vtable
    0x100ab688, update 0x1000a80c) with a first run (0x10007504 ->
    fcn.10049246), and the route pushes its jobs the same way, each in the
    tick the last is done (the runner, fcn.100492a8, goes on past a done
    job, 0x10049338-0x10049386): per hop a movement to the near door's
    `<actor>` hotspot (fcn.1000901b, 0x1000ab8d; the route tests the point
    first, 0x1000aac2) and the door pass (fcn.10003d50, 0x1000ab17), then
    the movement to the target (0x1000ac45). A movement (vtable
    0x100ab4f0, update 0x10009a90) steps on every update, its first
    included (fcn.10009889 -> fcn.10009215), and is done in the update of
    its last step (fcn.10007a96 after the step, 0x10009a55): s steps
    pushed with a first run end s - 1 ticks after the tick it starts in.
    The pass (update 0x10003a19) goes by states, each job it pushes with a
    first run — one with no step is done at once and the next state waits
    for the next update: 0 the walk to `<actor>_in` (fcn.10003130:
    fcn.10008f6a, +0x31 set — Geometry.leg_direct); 2 the near door's
    `enter` where it has one for the actor (fcn.10003647), else the
    movement straight to the far door's `<actor>_out` (fcn.100037f8 ->
    fcn.100090bd, the start's y the floor line); 3 the placement at
    `<actor>_out` and the far door's `leave` (fcn.10003236); 4 the far
    room and a movement back to its floor line, x kept within it
    (fcn.10003454, 0x10003544-0x100035ba: +0x31 set, pushed without a
    first run — from the next tick; its test against L"fro" matches no
    room); 5 done (0x10003b47), in the tick that movement is. The last
    movement's arrival makes the route done (0x1000acb5) and sets the
    GoTo's +0x14 (0x10007670) in its tick; the GoTo is done on its next
    update (0x10007409) and the step, run again, pushes its sequence
    without a first run: the step's own 2 ticks (step_ticks). `detail`
    collects (kind, ticks) parts"""
    room, x, y = frm
    if isinstance(to, tuple):
        # a point (room, x, y): the GoTo's position mode (fcn.1000e601's
        # walk to another actor)
        r2, p2 = to[0], (to[1], to[2])
    else:
        r2 = g.room_of(to); p2 = g.point(to, hotspot, exact=True) if hotspot else g.point(to, actor)
    if p2 is None or r2 not in g.rooms or room not in g.rooms:
        return None, frm
    if room == r2 and (x, y) == tuple(p2):
        return 0, frm             # there: fcn.1000e3e0 pushes no GoTo
    rt = g.route(room, (x, y), r2, p2, actor)
    if rt is None:
        return None, frm
    t = 1                         # the GoTo's first update: the route's, its first job's
    for din, dout in rt:
        nb = g.point(din, actor, exact=True)
        a = g.point(din, actor + '_in', exact=True)
        b = g.point(dout, actor + '_out', exact=True)
        if nb is None or a is None or b is None:
            return None, frm
        t0 = t
        s = g.leg(x, y, nb[0], nb[1], g.floor(room), actor, gait)
        if s:
            t += s - 1            # to the `<actor>` hotspot
        if detail is not None:
            detail.append(('room', t - t0)); t0 = t
        s = g.leg_direct(nb[0], nb[1], a[0], a[1], actor, gait)
        t += s - 1 if s else 1    # state 0: to `<actor>_in`
        if actor in g.door_acts.get(din, ()):
            je = data.action_ticks(din, 'enter', actor) if data is not None else None
            jl = data.action_ticks(dout, 'leave', actor) if data is not None else None
            if je is None or jl is None:
                return None, frm
            t += je + jl          # states 2 and 3: the enter, the leave
        else:
            s = g.leg(a[0], a[1], b[0], b[1], a[1], actor, gait)
            t += s - 1 if s else 1
        room = g.room_of(dout)
        if room not in g.rooms:
            return None, frm
        fr = g.rooms[room]
        cx, cy = min(max(b[0], fr['x1']), fr['x2']), fr['y']
        s = g.leg_direct(b[0], b[1], cx, cy, actor, gait)
        ahead = 0
        if b[1] == cy and b[0] != cx:
            # a far `<actor>_out` on the floor line beside the room's path
            # (201's bridge door: -50 for the upper deck's 200-600): the run
            # back is along the floor, from the stand his walk to
            # `<actor>_in` left him in facing its way — its first step the
            # gait's `start` px longer (Geometry.run), and so the walk on
            # from the path's end, pushed in that run's last tick (the
            # original: -50 to -34, and 198 to 216 over the path's end in
            # one tick, 2 px and 16)
            sp = g.speed[actor]
            rec = sp[gait + ('1' if cx > b[0] else '3')]
            s = g.run(abs(cx - b[0]) - rec[1], rec[0])
            ahead = rec[1] if cx > b[0] else -rec[1]
        t += s if s else 1        # state 4's movement, from the next tick
        x, y = cx, cy
        if ahead and y == fr['y'] and (p2[0] - x) * ahead > 0 and abs(p2[0] - x) > abs(ahead) \
                and (din, dout) == rt[-1]:
            x += ahead
        if detail is not None:
            detail.append(('pass %s' % din, t - t0))
    t0 = t
    if avoid is not None and avoid[0] == room:
        # the actor it walks to stands in the room (fcn.10009489's check:
        # leg_avoid)
        s = g.leg_avoid(x, y, p2[0], p2[1], g.floor(room), (avoid[1], avoid[2]), room, actor, gait)
    else:
        s = g.leg(x, y, p2[0], p2[1], g.floor(room), actor, gait)
    if s is None:
        return None, frm
    if s:
        t += s - 1
    if detail is not None:
        detail.append(('room', t - t0))
    return t, (r2, p2[0], p2[1])


def lap_estimate(n, verbose=False):
    """the lap's seconds: the stays of lap_steps plus the walks between the steps'
    targets (walk_span; walk_ticks' sum of the legs until 2026-09-27); None
    parts counted as 0 and reported"""
    d = Data(n); g = Geometry(n)
    st = level_start(n); lv = Level(n)
    steps, loop = walk(lv, st)
    if loop is None:
        return None
    ctx = {'geom': g, 'data': d}
    pos = None; total = 0; walks = 0; stays = 0; unknown = []
    # the lap, closed on its first step: the steps from the loop's (the walk
    # up to it — 213's tub repair, 206's reling — is the level's start, not
    # the lap's; rotated in until 2026-10-03)
    order = steps[loop:] + steps[loop:loop + 1]
    for k, (cur, ev, nxt) in enumerate(order):
        parts = station_ticks(d, ev, ctx)
        rl = ctx.pop('route_leave', None)
        if rl and pos is not None:
            # the route leaves the hideout first (station_ticks): its leave's
            # job, the walk from its `<actor>_out`
            q = _leave_place(g, d, rl)
            if q is not None:
                tx, ty = d.translation(rl, 'leave')
                pos = (g.room_of(d.real.get(rl, rl)), q[0] + tx, q[1] + ty)
            lt = d.action_ticks(rl, 'leave')
            if lt is None:
                unknown.append('%s.leave' % short(rl))
            elif k > 0:
                stays += lt
            if verbose: print('   stay %-30s %5.1f s' % ('%s.leave' % short(rl), (lt or 0) / 12.0))
        target = _lap_target(ev, ctx.get('inside_before'))
        if target:
            real = d.real.get(target, target)
            if pos is None:
                p = g.point(real)
                pos = (g.room_of(real), p[0], p[1]) if p else None
            else:
                t, pos2 = walk_span(g, pos, real, data=d)
                if t is None:
                    unknown.append('walk to %s' % real)
                else:
                    if k > 0: walks += t
                    pos = pos2
                if verbose: print('   walk -> %-30s %5.1f s' % (real, (t or 0) / 12.0))
        if k == len(order) - 1:
            break            # the closing step: its walk ends the lap
        hid = ctx.get('hideout') if any(e[0] == 'E6c2e' for e in ev) else None
        place = _leave_place(g, d, hid) if hid else None
        kl = next((k for k in range(len(parts) - 1, -1, -1)
                   if parts[k][1] == 'leave' and parts[k][0] == hid), None) if place else None
        if pos is not None and kl is not None:
            # a hideout's leave places him at its `<actor>_out` (_leave_place:
            # 212's water exit after the ledge), the leave's and the later
            # parts' translations from there
            pos = (g.room_of(d.real.get(hid, hid)), place[0], place[1])
            for o, a, _t in parts[kl:]:
                tx, ty = d.translation(o, a)
                pos = (pos[0], pos[1] + tx, pos[2] + ty)
        elif pos is not None and not any(a == 'leave' for _o, a, _t in parts):
            # the actions' translations move the actor off the hotspot: the
            # next walk leaves from there
            for o, a, _t in parts:
                tx, ty = d.translation(o, a)
                pos = (pos[0], pos[1] + tx, pos[2] + ty)
        s = sum(t for _o, _a, t in parts if t is not None)
        unknown += ['%s.%s' % (short(o), a) for o, a, t in parts if t is None]
        stays += s
        if verbose: print('   stay %-30s %5.1f s' % ('+'.join('%s.%s' % (short(o), a) for o, a, _t in parts), s / 12.0))
    return (walks + stays) / 12.0, walks / 12.0, stays / 12.0, unknown


def video_laps():
    out = {}
    for line in open(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'docs', 'PC_LAPS.md')):
        m = re.match(r'\| (2\d\d) [^|]*\|[^|]*\| ([^|]*) \|', line)
        if m:
            v = re.findall(r'\d+', m.group(2))
            if v: out[int(m.group(1))] = v
    return out


# the mobile stations against the code's parts, for the levels whose lap closes:
# item -> [(step selector, object suffix, action)]; a selector is a substring of
# one of the step's objects (None: any step)
PAIRS = {
    # the free lap after the tutorial: the rail looked at, the puddle's left
    # slip, the captain's hat, the flirt at the buffet, the puddle's slip (the
    # mobile's two WaterPuddle visits: the use rightwards, the prime leftwards)
    201: {'CaptainHat': [('captncap', 'neighbor', 'lookaround'), (None, 'captncap', 'use')],
          'Buffet': [(None, 'buffet', 'flirt')],
          'WaterPuddle': [[(None, 'waterpuddle', 'slip')], [(None, 'waterpuddle', 'slipleft')]],
          'DeckRail': [(None, 'reling', 'look')]},
    203: {'Microphone': [(None, 'stage', 'enter'), (None, 'stage', 'use'), (None, 'stage', 'leave')],
          'ToiletPaper': [(None, 'toilet', 'shit')], 'ToiletFlush': [(None, 'toilet', 'flush')],
          'Watermelon': [(None, 'melons', 'use')], 'Bicycle': [(None, 'bike', 'use')]},
    208: {'ArmsBowl': [('statue', 'neighbor', 'lookaround'), (None, 'statue', 'take')],
          # (the fakir's `play` and `stop` his own queue's: pushed onto the
          # fakir, 0x1001efba-0x1001efc4, not waited for; the platform left by
          # the walk to the shoe cleaner, the route's first job)
          'IndianPlatform': [(None, 'platform', 'enter'), (None, 'platform', 'bar'),
                             (None, 'platform', 'leave')],
          'ShoeMachine': [(None, 'shoe_cleaner', 'use')],
          'AngryElephant': [('elephant', 'neighbor', 'lookaround'), (None, 'elephant', 'fool')]},
    # the fakir's step: his `burn` at the groove, the fakir's `spit` its own
    # actor's job (fire_fakir/fakir's queue)
    209: {'FireFakir': [(None, 'groove', 'burn')],
          'Cow': [('cow', 'neighbor', 'lookaround'), (None, 'cow', 'ride')],
          # the shoe step puts the shoes on the mat and enters the curtain
          # (0x10020c72) — the mobile's first HotShoe visit, ShoeOff and
          # TadjMahalEnter —, the curtain's bar and its leave are the Taj's,
          # the take the second shoe visit's (0x10020806)
          'TadjMahal': [(None, 'curtain', 'bar'), (None, 'curtain', 'leave')],
          'HotShoe': [[(None, 'shoe_mat', 'put'), (None, 'curtain', 'enter')],
                      [(None, 'shoe_mat_empty', 'take')]],
          'Coal': [(None, 'coal', 'walk')], 'IceCream': [(None, 'icecream_machine', 'take')]},
    211: {'Sweets': [(None, 'dish', 'use')], 'FishingRod': [(None, 'rod', 'use')],
          'LifeBoat': [('boat', 'neighbor', 'lookaround'), (None, 'boat', 'use')],
          'LifeJacket': [(None, 'lifevest', 'use')], 'DivingGear': [(None, 'diving', 'use')]},
    212: {'PreAztecThrone': [('hands', 'neighbor', 'lookaround')], 'AztecThrone': [(None, 'hands', 'sit')],
          'Whip': [(None, 'whip', 'use')], 'CigarBox': [(None, 'cigars', 'use')],
          'SleepBench': [(None, 'bank', 'enter'), (None, 'bank', 'bar'), (None, 'bank', 'leave')],
          'MechanicalBull': [(None, 'bullride', 'use')],
          'PreParrotLedge': [(None, 'cliff', 'enter')],
          'ParrotLedge': [(None, 'cliff', 'use'), (None, 'water', 'use'), (None, 'water_exit', 'enter'),
                          (None, 'water_exit', 'leave')]},
    213: {'LiveBull': [(None, 'limberwall', 'use')],
          'PlantCarnivore': [('carnivore', 'neighbor', 'lookaround'), (None, 'carnivore', 'use')],
          'Tortilla': [(None, 'tortilla', 'use')], 'Pinata': [(None, 'pinata', 'use')],
          # the picnic: its step waits for Olga's `boat` (the latch +0x18,
          # 0x100383f6 — her `enter` of the picnic posts it, sent there by
          # his tortilla step's `boat` as he arrives, 0x100386ad), then his
          # `enter` and `leave`
          'BoatPicnic': [(None, 'picnic', 'enter'), (None, 'picnic', 'leave')],
          'CementBath': [('washingtub', 'neighbor', 'lookaround'), (None, 'washingtub', 'use')]},
    # the untricked lap: the hatch looked into open (the step's byte +0xe is
    # set only once the fish round has written it off), the shower, the
    # bouquet shown to Olga, the captain's door tried, the pistol played
    214: {'Hatch': [(None, 'hatch_open', 'use')], 'Shower': [(None, 'shipshower', 'use')],
          'Bouquet': [(None, 'bouquet', 'use')], 'CaptainDoor': [(None, 'door_closed', 'use')],
          'Pistol': [(None, 'pistol', 'use')]},
    # per visit (a list of part lists): the mobile's two BeerMat visits are his
    # lay-down (the prime) and the rest of the mat and the beer (the profile
    # times the mat and the swim per clip: pc_durations_s2.py CLIPS)
    202: {'BeerMat': [[(None, 'mat_hn_guarded', 'enter')],
                      [(None, 'mat_hn_guarded', 'bar'), (None, 'mat_hn_guarded', 'use'),
                       (None, 'mat_hn_guarded', 'leave')]],
          'BridgeRail': [('bridge', 'neighbor', 'lookaround'), (None, 'bridge', 'look')]},
    # his Fifi errands (the tickle and the take at her basket, the turban
    # shop, the elephant, the put back); the chair is timed per clip and waits
    # for the Mother's call (pc_durations_s2.py CLIPS, MotherWakeSleepBehavior)
    210: {'DogBasket': [(None, 'pool_fifi_sleep', 'tickle'), (None, 'pool_fifi_sleep', 'take')],
          'TurbanShop': [(None, 'fifi', 'put3'), (None, 'turbanshop', 'try_turban'), (None, 'fifi', 'take3')],
          'Elephant': [(None, 'fifi', 'put1'), (None, 'fifi', 'cycle'), (None, 'fifi', 'take1')],
          'DogBasketPut': [(None, 'pool_fifi_sleep', 'put')]},
    # his lap after the table (the skis ridden, walked back and put — the
    # mobile's two WaterSkiis visits —, the chef's eel, the rocket, the sand
    # lion's look and kick, whose `dirt` and `build` are the kid's own
    # sequences) and the mat: the `talk` that calls Olga to the table and the
    # 72-tick wait; the table's play waits for her (pc_durations_s2.py CLIPS)
    205: {'WaterSkiis': [[(None, 'waterski_guarded', 'skiing')], [(None, 'waterski_guarded', 'putski')]],
          'Chef': [(None, 'chef', 'cut_eel'), (None, 'chef', 'eat_eel')],
          'Rockets': [(None, 'rocket', 'ignite')],
          'SandSculpture': [('sandlion', 'neighbor', 'lookaround'), (None, 'sandlion', 'kick')],
          'OlgaMatBeach': [(None, 'neighbor', 'talk'), (None, '-', 'wait')]},
    # his lap after the pillow lesson (0x1002e926 -> 0x1002e63c; the mobile's
    # loop from its selected index, DogFifi to the dynamite): Fifi taken off
    # her used blanket and put on the ramp, loaded; the harpoon taken, the
    # bear shot, the harpoon put back, Fifi taken; put down at the dumbbell,
    # Olga's marvel at his workout, taken again; put back on her blanket;
    # the dynamite bag's take, and the next step's reling (its GoTo walks
    # him on, _visit_walks): the lookaround and the fishing. Per visit: the
    # mobile's two DogFifi visits (the take, the put), three LaunchPad (the
    # load, the shot, Fifi taken at the ramp), two Harpoon (the take, the
    # put)
    206: {'DogFifi': [[(None, 'topleft_usedblanket', 'empty'), (None, 'topleft_fifi', 'take')],
                      [(None, 'topleft_fifi', 'put'), (None, 'topleft_usedblanket', 'ms')]],
          'LaunchPad': [[(None, 'bottomleft_fifi', 'put'), (None, 'bottomleft_ramp', 'load')],
                        [(None, 'bottomleft_ramp', 'shootbear')],
                        [(None, 'bottomleft_fifi', 'take')]],
          'Harpoon': [[(None, 'bottomleft_harpoon', 'take')], [(None, 'bottomleft_harpoon', 'put')]],
          'FifiWeightsDrop': [(None, 'bottomright_fifi', 'put')],
          'Weights': [(None, 'olga', 'marvel'), (None, 'bottomright_dumbbell', 'use'), (None, 'olga', 'ms')],
          'FifiWeightsGrab': [(None, 'bottomright_fifi', 'take')],
          'DynamiteBox': [(None, 'topright_dynamitebag', 'take'), (None, 'neighbor', 'lookaround'),
                          (None, 'topright_reling', 'fish')]},
    # his lap after the dive (the bar's drink, the elephant, the shell on
    # Olga's mat, the kid's castle, his towel's bar); the board waits for
    # the Mother in her deck chair and is timed per clip (pc_durations_s2.py
    # CLIPS, Level207MotherBehavior)
    # his lap from the gong's `leave` (the hot dogs, the jade, the rickshaw
    # Olga sits in, the headbanger, the gong the elvis figure strikes — its
    # behavior="gong" on him, posted as the strike's job ends, sends him out
    # of it)
    204: {'HotDog': [('hotdogshop', 'neighbor', 'lookaround'), (None, 'hotdogshop', 'use')],
          'JadeNecklace': [(None, 'jadedummy', 'look')],
          'PullKart': [(None, 'rickshaw', 'use')],
          'Karate': [(None, 'headbanging', 'use')],
          # the gong step goes to it and enters it (fcn.1000ea30: the
          # `enter`, time 0, before the strike's `use`)
          'GongDrumstick': [(None, 'gong', 'enter'), (None, 'gong', 'use')]},
    207: {'Bartender': [(None, 'keeper', 'order_drink')],
          'Elephant': [('elefant', 'neighbor', 'lookaround'), (None, 'elefant', 'spit_at_elefant')],
          'Shell': [(None, 'beachright_mat_guarded', 'shell')],
          'SandCastle': [('kid', 'neighbor', 'lookaround'), (None, 'kid', 'splash')],
          'BeachTowel': [(None, 'beachleft_mat_guarded', 'enter'), (None, 'beachleft_mat_guarded', 'bar'),
                         (None, 'beachleft_mat_guarded', 'leave')]},
}


# the levels whose unclosed walk still covers every station (code_stays)
OPEN_LAPS = (204, 205, 207, 210)


# {level: {(row index in the lap, part index): [the lap rows of the passing
# steps whose own tick the part ends with]}} (_walk_shares)
PASS_TICKS = {}


def _walk_shares(n, lap):
    """{(row index in `lap`, part index): ticks} — the steps' own ticks put
    where the originals' runs have them. A step runs, sets its ICON and
    pushes its GoTo in one tick, and the GoTo's mover makes its first move
    in the next: that tick ends the stay BEFORE the walk — the stay lasts
    to the first move — and of a walking step's own two (step_ticks) only
    one, its sequence's start, is the walked-to visit's. So each walking
    row gives a tick from the part its own ticks went with (station_ticks:
    its first timed part, or through `carry` the next row's) to the last
    timed part before it. And a step with no part of its own — one that
    only sets an icon or posts another actor a job, run in the tick the
    sequence before it is done, the next step the tick after — ends the
    stay before it the same way: its tick, carried forward by
    station_ticks, goes back to the last timed part before it (205's sand
    lion: the kick done and the kid's rebuild step in 88 ticks, ICON
    pingpong in 89, the first move in 90; 208's platform: the bar's end and
    the fakir's stop in 127, ICON shoecleaner in 128). One station's visit
    has both ends of a walk and nets nothing; where a row's parts or a
    place's rows are several mobile visits the walked-to one is a tick
    shorter and the walked-from one a tick longer (209's shoe mat: the
    put's stay 34 to the curtain's null icon, the take's 36 to the coals'
    first move; 203's toilet: the flush starts 136 after the arrival). A
    walk from a row with no timed part of its own — a station the model
    does not time — gives nothing back"""
    walks = LAP_WALKS.get(n, {})
    rl = ROUTE_LEAVES.get(n, {})
    m = len(lap)
    timed = [[k for k, q in enumerate(r[4]) if q[2] is not None] for r in lap]
    # the parts the step itself timed: a route's leave lap_steps put on the
    # row afterwards (ROUTE_LEAVES) had none of its own ticks
    real = []
    for r, ts in zip(lap, timed):
        hid = rl.get(r[0])
        if hid and ts and r[4][ts[-1]][0] == hid and r[4][ts[-1]][1] == 'leave':
            ts = ts[:-1]
        real.append(ts)
    adj = {}
    passing = {}

    def recv(i):
        # (the rows are a walk from the lap's start: a step's ticks are
        # carried forward, not round to the first row)
        for k in range(i, m):
            if real[k]:
                return (k, real[k][0])
        return None

    def before(i):
        # the last timed part before row i, back over the passing steps (the
        # lap goes round: the first row's walk leaves the last row's stay)
        for d in range(1, m):
            k = (i - d) % m
            if timed[k]:
                return (k, timed[k][-1])
            if walks.get(lap[k][0]):
                return None
        return None

    for i, r in enumerate(lap):
        own = walks.get(r[0]) or not real[i]      # a walk's first-move tick, a passing step's own
        if not own:
            continue
        key = recv(i if walks.get(r[0]) else i + 1)
        tgt = (i, timed[i][-1]) if (not walks.get(r[0]) and timed[i]) else before(i)
        if not walks.get(r[0]) and timed[i]:
            # (a passing step with a route's leave on its row: its tick
            # before that leave, the stay's before it — the last timed part
            # before the row)
            tgt = before(i) or tgt
        if key is not None:
            adj[key] = adj.get(key, 0) - 1
        if tgt is not None and (key is not None or walks.get(r[0])):
            adj[tgt] = adj.get(tgt, 0) + 1
            if not walks.get(r[0]):
                # (the passing step's own icon shows for its tick, the
                # last of the part its tick went to: code_icons)
                passing.setdefault(tgt, []).append(r[0])
    PASS_TICKS[n] = passing
    return adj


# a visit that ends in the step a co-actor's post sends him to, where the lap
# is walked from that step (LAP_START): its parts and its own tick are the
# visit's end — 204's gong: the strike's `gong` behaviour, then the leave step
# 0x10032f52's `leave` before the hot dog's ICON (the original's run: the post
# in 501, the step in 502, the leave from 503, ICON hotdog in 505)
VISIT_END_STEP = {204: {'GongDrumstick': 0x10032f52}}


def code_stays(n):
    """{mobile item: seconds, or a list of seconds per visit} from the lap's parts
    by PAIRS[n] and the walks between a visit's steps (_visit_walks); an item
    whose part is missing or untimed is left out. A lap the walk does not close
    (210's: his chair waits for the Mother's call, a message the walk does not
    follow) is the walk from its start (LAP_START), each of its stations once"""
    out = {}
    lap, pairs = _paired_parts(n)
    d, g = Data(n), Geometry(n)
    for item, (many, visits) in pairs.items():
        if all(v is not None and None not in [t for _i, _j, (_o, _a, t) in v] for v in visits):
            walks = [_visit_walks(n, d, g, lap, v) for v in visits]
            if None in walks:
                continue
            secs = [round((sum(t for _i, _j, (_o, _a, t) in v) + w) / 12.0, 6) for v, w in zip(visits, walks)]
            out[item] = secs if many else secs[0]
    for item, step in VISIT_END_STEP.get(n, {}).items():
        if item not in out or isinstance(out[item], list):
            continue
        # the step's row of the lap: its parts with its own tick, and the
        # tick of the walk after it (_walk_shares)
        k = next((k for k, r in enumerate(lap) if r[1] == step), None)
        if k is None or any(t is None for _o, _a, t in lap[k][4]):
            continue
        extra = sum(t for _o, _a, t in lap[k][4])
        out[item] = round(out[item] + extra / 12.0, 6)
    return out


# a station's other arm while a priming of Woody's stands in the scene: {level:
# {mobile item: (the primed mobile item, the presence the priming leaves
# ((hidden, shown), ...), {the lap pair's action: the arm's})}} — 207's bar once
# the keeper has the whiskey: the bar step asks isObjectPresent(bar/bar_whiskey)
# (0x10016588-0x100165af; the combination bar/bar_whiskey removes bar/bar for
# good, nothing switches it back) and plays the keeper's order_drink_drunken
# (0x100165b1; makedrink_drunk, 110 frames) where the lap plays order_drink
# (makedrink, 94)
PRIMED_ARMS = {207: {'Bartender': ('Bartender', (('bar_bar', 'bar_bar_whiskey'),),
                                   {'order_drink': 'order_drink_drunken'})}}


# a station's other arm once its own trick has played: {level: {mobile item:
# (the presence the played trick leaves ((hidden, shown), ...), the lap
# pair's parts in that state)}} — 214's hatch: the carpet's flow ends in the
# hatch's `close` and the switch to bottomright/hatch_closed (the tricked
# step's SWITCH), and the hatch step's IsVariant picks the closed hatch from
# then on: its `use`, 41 ticks' job — on the original the arrival in 2248,
# the shower's ICON in 2290
# 213's bull at the limber wall: the tricked flow (horseshoe, bull_manip,
# `crash`) sets the class's byte +0x28 and from then on the step, with
# bull_manip still in the scene, plays the wall's `look` where the lap plays
# its `use` (0x10038ab4: `cmp byte [this + 0x28]`; a third entry: the class
# bytes the played trick leaves) — on the original the arrival in 5357 and
# ICON carnivore in 5407, 50 ticks for the lap's 44
FIRED_ARMS = {214: {'Hatch': ((('bottomright_hatch_open', 'bottomright_hatch_closed'),),
                              [(None, 'hatch_closed', 'use')])},
              213: {'LiveBull': ((('midleft_bull', 'midleft_bull_manip'),),
                                 [(None, 'limberwall', 'look')], {'obj0x28': 1})}}


def code_stays_fired(n):
    """{mobile item: the stay's seconds} of FIRED_ARMS: code_stays with the
    played trick's presence (and class bytes) in the lap and the arm's parts
    paired"""
    out = {}
    for item, arm in FIRED_ARMS.get(n, {}).items():
        present, pairs = arm[0], arm[1]
        by = arm[2] if len(arm) > 2 else None
        lp, pr, lb = LAP_PRESENT.get(n), PAIRS[n][item], LAP_BYTES.get(n)
        LAP_PRESENT[n] = tuple(lp or ()) + tuple(present)
        PAIRS[n][item] = list(pairs)
        if by:
            LAP_BYTES[n] = dict(lb or {}, **by)
        try:
            v = code_stays(n).get(item)
        finally:
            PAIRS[n][item] = pr
            if lp is None:
                del LAP_PRESENT[n]
            else:
                LAP_PRESENT[n] = lp
            if by:
                if lb is None:
                    del LAP_BYTES[n]
                else:
                    LAP_BYTES[n] = lb
        if v is not None:
            out[item] = v
    return out


# a station's arm once another item's trick has played: {level: {mobile item:
# (the other item, the presence it leaves ((hidden, shown), ...))}} — 214's
# shower after the bouquet's: Olga's script takes her from the fight to the
# shower for good (her step's GoTo to bottomleft/shipshower and its `enter`,
# the guarded shower shown), and his shower step's IsVariant picks the
# guarded one — `lookaround`, the bucket hidden, its `use`, the bucket back:
# 158 ticks from the arrival to the next step on the original (7216 -> 7374)
WHEN_FIRED_ARMS = {214: {'Shower': ('Bouquet', (('bottomleft_shipshower', 'bottomleft_shipshower_guarded'),))}}


# stations of a step the lap does not reach as it starts: {level: {mobile
# item: (the step, the presence ((hidden, shown), ...))}} — 214's bridge once
# Woody's key has opened the captain's door (topright/bridge in the closed
# door's place): the steering step walks him to the door and hands over to
# the wheel's step, 0x1003af18, whose IsVariant picks the captain at the
# wheel (the mobile's CaptainControls: his `use`, 42 frames) or, the captain
# asleep over the grog, the wheel itself (CaptainWheel: 107 — the arrival in
# 11604 and ICON pistol in 11714 on the original)
STEP_ARMS = {214: {'CaptainControls': (0x1003af18, (('topright_door_closed', 'topright_bridge'),)),
                   'CaptainWheel': (0x1003af18, (('topright_door_closed', 'topright_bridge'),
                                                 ('bridge_steering_captain', 'bridge_steering')))}}


def code_stays_arms(n):
    """{mobile item: the stay's seconds} of STEP_ARMS: the step run with the
    presence, its flow's ticks to the next step's run and the tick to the
    walk's first move"""
    out = {}
    d = Data(n)
    for item, (step, present) in STEP_ARMS.get(n, {}).items():
        lv = Level(n)
        for hidden, shown in present:
            lv.present.discard(hidden); lv.present.add(shown)
        ev, _nx = run_step(lv, step, dict(LAP_BYTES.get(n) or {}))
        fl = _flow(d, ev)
        if any(kind == 'unknown' for _t, kind, _x in fl) or not any(kind == 'part' for _t, kind, _x in fl):
            continue
        out[item] = round((fl[-1][0] + 1) / 12.0, 6)
    return out


def code_stays_when_fired(n):
    """{mobile item: (the other item, the stay's seconds)} of
    WHEN_FIRED_ARMS: the station's step run with that presence, its flow's
    ticks to the next step's run and the tick to the walk's first move"""
    out = {}
    lap, pairs = _paired_parts(n)
    d = Data(n)
    for item, (other, present) in WHEN_FIRED_ARMS.get(n, {}).items():
        if item not in pairs or not pairs[item][1] or not pairs[item][1][0]:
            continue
        step = lap[pairs[item][1][0][0][0]][1]
        lv = Level(n)
        for hidden, shown in present:
            lv.present.discard(hidden); lv.present.add(shown)
        ev, _nx = run_step(lv, step, dict(LAP_BYTES.get(n) or {}))
        fl = _flow(d, ev)
        if any(kind == 'unknown' for _t, kind, _x in fl):
            continue
        out[item] = (other, round((fl[-1][0] + 1) / 12.0, 6))
    return out


# the scene a trick's whole flow leaves where the walker does not follow it
# there — another actor's sequence makes the last switch: {level: {mobile
# item: (shown, hidden)}}. 207's sand castle: the kid's cry over the fallen
# castle leaves beachleft/sandcastle_destroyed, and the castle's step names
# the mat's as its IsVariant picks it (0x100153d3: no icon, no GoTo)
PASS_PRESENT = {207: {'SandCastle': ({'beachleft_sandcastle_destroyed'},
                                     {'beachleft_sandcastle', 'beachleft_sandcastle_crayfish'})}}


def runs_before(n, a, b):
    """actor `a`'s queue runs before `b`'s in a tick: level.xml's order of
    the actors (the level's update walks them in it — 212 on the original,
    both ways: a door pair freed in 450 taken in 450, one freed in 2033
    taken in 2034)"""
    lvx = canon.read('%s/nfh2/x/%s/level.xml' % (canon.ROOT, canon.pc_level(n)['folder']))
    seen = []
    for m in re.finditer(r'<(?:actor|object) name="([^"/]+)"', lvx):
        if m.group(1) not in seen:
            seen.append(m.group(1))
    return a in seen and b in seen and seen.index(a) < seen.index(b)


def rush_stands(n):
    """{wc object: ticks}: the rush step's stand at each wc it runs him to
    (TRICKED_CONT's first step of a TRICKED_RUSH item, run with and without
    the scene that picks the wc — 211's swapped sign), from his arrival to
    the step's SHOUT or, where another step shouts, to its end"""
    out = {}
    d = Data(n)
    trick = tricked_presence(n)
    for item in TRICKED_RUSH.get(n, {}):
        cont = TRICKED_CONT.get(n, {}).get(item)
        if not cont or cont[0] != 'steps' or not cont[2]:
            continue
        scenes = [()] + [CONT_SCENE.get(n, {}).get(item, ())]
        for others in scenes:
            lv = Level(n)
            for other in others:
                if other in trick:
                    lv.present = (lv.present - trick[other][1]) | trick[other][0]
            ev, _nx = run_step(lv, cont[2][0], {}, latch=1)
            fl = _flow(d, ev)
            go = next((e[1] for e in ev if e[0] == 'GO' and e[1]), None)
            if go is None or any(kind == 'unknown' for _t, kind, _x in fl):
                continue
            t = next((t for t, kind, _x in fl if kind == 'shout'), fl[-1][0])
            out[go] = t
    return out


def code_passes(n):
    """{mobile item: {'icon': whether the step sets its icon first}} — the
    stations whose step, once the item's trick (tricked_presence; its second,
    SECOND_PRESENT) has played and its flow has run its steps off the lap,
    builds nothing and goes straight on to the next: a tick of the script
    where the mobile takes the action out of his list. 214's hatch: the
    shards' flow sets the class byte +0xe and the step, 0x1003a4fe, names
    the shower step before its icon (0x1003a513-0x1003a526); 214's bouquet:
    the flow switches to bouquet_empty, the step sets its icon and its
    IsVariant finds neither bouquet (0x1003b48f-0x1003b49f)"""
    out = {}
    rows, _loop = lap_steps(n)
    lap, pairs = _paired_parts(n)
    stepset = {r[1] for r in rows} | {r[1] for r in lap}
    cands = list(tricked_presence(n).items()) + list(SECOND_PRESENT.get(n, {}).items())
    # (... and the tricks whose whole visit is read from the script's own
    # steps, TRICKED_SCENE: 211's boat — its flow switches boat_manip to
    # boat_gone, and the step tests that first and names the life jacket's,
    # 0x100306eb: `fishing` to 4800 and ICON lifevest in 4801 on the
    # original, where the rod's stays before it end on ICON boat)
    cands += [(item, (SCENE_STEPS[n][item][1], SCENE_STEPS[n][item][2])) for item in TRICKED_SCENE.get(n, ())
              if item in SCENE_STEPS.get(n, {}) and SCENE_STEPS[n][item][1] and SCENE_STEPS[n][item][2]
              and item not in dict(cands)]
    for item, (shown, hidden) in cands:
        if item not in pairs or not pairs[item][1] or not pairs[item][1][0]:
            continue
        step = lap[pairs[item][1][0][0][0]][1]
        lv = Level(n)
        lv.present = (set(lv.present) - set(hidden)) | set(shown)
        by = dict(LAP_BYTES.get(n) or {})
        # (a step that waits on a behaviour before it builds its list —
        # 213's picnic, on Olga's `boat` — is taken with it there)
        _ev, nx = run_step(lv, step, by, latch=1)
        k = 0
        while nx and nx not in stepset and k < 6:
            _e, nx = run_step(lv, nx, by, unknown=1, streq=1)
            k += 1
        ev2, _nx2 = run_step(lv, step, by)
        if not any(e[0] in ('GO', 'DO', 'ODO', 'WAITEVENT', 'SHOUT') for e in ev2):
            out[item] = {'icon': any(e[0] == 'IC' for e in ev2)}
    for item, (shown, hidden) in PASS_PRESENT.get(n, {}).items():
        if item not in pairs or not pairs[item][1] or not pairs[item][1][0]:
            continue
        step = lap[pairs[item][1][0][0][0]][1]
        lv = Level(n)
        lv.present = (set(lv.present) - set(hidden)) | set(shown)
        ev2, _nx2 = run_step(lv, step, dict(LAP_BYTES.get(n) or {}))
        if not any(e[0] in ('GO', 'DO', 'ODO', 'WAITEVENT', 'SHOUT') for e in ev2):
            out[item] = {'icon': any(e[0] == 'IC' for e in ev2)}
    return out


def code_stays_primed(n):
    """{mobile item: (the primed item, the stay's seconds)} of PRIMED_ARMS:
    code_stays with the priming's presence in the lap and the arm's actions
    paired"""
    out = {}
    for item, (primed, present, acts) in PRIMED_ARMS.get(n, {}).items():
        lp, pr = LAP_PRESENT.get(n), PAIRS[n][item]
        LAP_PRESENT[n] = tuple(lp or ()) + tuple(present)
        PAIRS[n][item] = [(sel, o, acts.get(a, a)) for sel, o, a in pr]
        try:
            v = code_stays(n).get(item)
        finally:
            PAIRS[n][item] = pr
            if lp is None:
                del LAP_PRESENT[n]
            else:
                LAP_PRESENT[n] = lp
        if v is not None:
            out[item] = (primed, v)
    return out


def _end_of(d, g, go, parts, hid=None):
    """(room, x, y) where a step leaves him (lap_estimate's position): a
    hideout's leave at its `<actor>_out` (_leave_place) and the translations
    of the parts from the leave on, else the GoTo object's hotspot and the
    parts' translations (none where a part is a leave); None where it is not
    known"""
    place = _leave_place(g, d, hid) if hid else None
    kl = next((k for k in range(len(parts) - 1, -1, -1)
               if parts[k][1] == 'leave' and parts[k][0] == hid), None) if place else None
    if kl is not None:
        room, x, y = g.room_of(d.real.get(hid, hid)), place[0], place[1]
        rest = parts[kl:]
    else:
        real = d.real.get(go, go) if go else None
        p = g.point(real) if real else None
        if p is None:
            return None
        room, x, y = g.room_of(real), p[0], p[1]
        rest = [] if any(a == 'leave' for _o, a, _t in parts) else parts
    for o, a, _t in rest:
        tx, ty = d.translation(o, a)
        x, y = x + tx, y + ty
    return (room, x, y)


def _visit_walks(n, d, g, lap, v):
    """the ticks of the walks inside a visit whose parts span steps: from
    where one step leaves him (_end_of) to the next one's GoTo object
    (LAP_GOS, walk_span) — 206's dynamite: the bag's `take` (0x1002caa1),
    then 0x1002c674 walks him to the reling, 12 ticks, before its lookaround
    and the fishing; 0 for a visit of one step or of steps at one object,
    None where a walk has no known end"""
    rows = sorted(set(i for i, _j, _p in v))
    gos = LAP_GOS.get(n, {})
    total = 0
    for a, b in zip(rows, rows[1:]):
        ta, tb = gos.get(lap[a][0]), gos.get(lap[b][0])
        if tb is None or (ta is not None and d.real.get(ta, ta) == d.real.get(tb, tb)):
            continue
        pos = _end_of(d, g, ta, lap[a][4], LAP_LEAVES.get(n, {}).get(lap[a][0]))
        t, _pos = walk_span(g, pos, d.real.get(tb, tb), data=d) if pos is not None else (None, None)
        if t is None:
            return None
        total += t
    return total


def code_moves(n):
    """{mobile item: px, or a list per visit}: where the next walk leaves from
    along the floor, off the station's hotspot — the neighbour's net move
    over the step whose last part is the item's (its actions' <translation>s,
    Data.translation; 205's skiing -400, 209's coal walk +190). An item whose
    parts do not end their step has none (212's cliff `enter`: its `use`
    follows in the same step, no GoTo between them), nor a step with a
    `leave` (the placement at another object: 212's water exit); items
    without a move left out"""
    d = Data(n)
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        dx = []
        for v in visits:
            i, j = max((i, j) for i, j, _p in v)
            parts = lap[i][4]
            if j != len(parts) - 1 or any(a == 'leave' for _o, a, _t in parts):
                dx.append(0)
            else:
                dx.append(sum(d.translation(o, a)[0] for o, a, _t in parts))
        if any(dx):
            out[item] = dx if many else dx[0]
    return out


def _scene_first_part(ev, own):
    """(object, action) of the first part of the list the flow's wrapper
    closes (run_step's SET event carries the list's first element) where
    that part is another station's — `own` says no —, else None: the scene's
    start sits before it, in that station's visit (212's throne: the list
    is the look around, the miss and the SHOUT, 0x10036caa-0x10036dcd; 206's
    weights wrap a list of their own after Fifi's put, 0x1002d181)"""
    if own is None:
        return None
    se = next((e for e in ev if e[0].lstrip('O') == 'SET' and len(e) > 3 and e[3]), None)
    if se is None:
        return None
    k = next((i for i, e in enumerate(ev) if e[0].lstrip('O') == se[3][1] and tuple(e[1]) == se[3][2]), None)
    if k is None:
        return None
    for e in ev[k:]:
        part = None
        if e[0] == 'DO' and len(e[1]) >= 2:
            part = (e[1][0], e[1][1])
        elif e[0] in ('E6bd4', 'E6c2e') and e[1]:
            # (a hideout's enter and leave elements: 209's curtain, left
            # before the shoes are taken)
            part = (e[1][0], 'enter' if e[0] == 'E6bd4' else 'leave')
        if part is not None:
            return None if own(*part) else part
        if e[0].lstrip('O') == 'SET':
            break
    return None


def scene_pre(n):
    """{mobile item: [the station whose visit opens its tricked flow's
    scene, the seconds into that visit]}: a step the mobile's routine splits
    into two stations whose wrapper's list begins in the first one's part
    (code_stays_tricked `scene_first`) — 212's throne after its look around,
    its ledge's dive after the walk out, 203's flush after the sit: the
    scene's start sits before that part, so far into the first station's
    visit as its parts before it last and the scene rises on the step's own
    clock (the flow with every station's part: a step that walks runs its
    first element the tick after its GoTo's done tick)"""
    lap, pairs = _paired_parts(n)
    out = {}
    for item, tr in code_stays_tricked(n).items():
        fp = tr.get('scene_first')
        if not fp:
            continue
        for other, (many, visits) in pairs.items():
            if other == item:
                continue
            for v in visits:
                parts = sorted(v or [])
                k = next((k for k, (_i, _j, (o, a, _t)) in enumerate(parts)
                          if a == fp[1] and (fp[0] == o or fp[0].startswith(o + '_'))), None)
                if k is not None and item not in out:
                    whole = tr.get('scene_whole') or tr.get('scene') or [0.0]
                    # (a list that opens the visit rises on the walked
                    # step's clock; one after the visit's earlier parts the
                    # tick after its step's run, which is those parts' last
                    # — 209's curtain: the bar from 2837, the leave step's
                    # run in 2958, the flag set in 2959)
                    rise = (whole[0] or 0.0) if k == 0 else 1.0 / 12.0
                    out[item] = [other, round(sum(p[2][2] or 0 for p in parts[:k]) / 12.0 + rise, 6)]
    return out


def code_stands(n):
    """{mobile item: 1 | 3, or a list per visit (None where neither)}: the
    stand the visit's last action leaves him in where it faces along the
    floor — its record's actornextanim, ms1 right / ms3 left. A walk whose
    first movement goes that way from the floor line starts with the gait
    record's `start` px (pcprofile.S2_START_PX; 211's diving gear, ms3,
    and the walk left to the sweets); items with none left out"""
    d = Data(n)
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        ms = []
        for v in visits:
            i, j, p = max(v, key=lambda x: (x[0], x[1]))
            rec = d._record(p[0], p[1], 'neighbor') if p[1] not in ('bar', 'wait', 'cycle', 'goto', '-', '?') else None
            a = (rec[1].get('actornextanim') or '') if rec else ''
            ms.append(int(a[2]) if a in ('ms1', 'ms3') else None)
        if any(x is not None for x in ms):
            out[item] = ms if many else ms[0]
    return out


def code_moves_y(n):
    """{mobile item: px, or a list per visit}: code_moves' other axis — the
    net move up or down of the step's actions, off the station's hotspot's
    height: the next walk comes down to the floor from there (209's coal
    walk: +190 along and 25 down, the walk on from 1262/467 on the
    original, 8 px above the floor where the hotspot is 33)"""
    d = Data(n)
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        dy = []
        for v in visits:
            i, j = max((i, j) for i, j, _p in v)
            parts = lap[i][4]
            if j != len(parts) - 1 or any(a == 'leave' for _o, a, _t in parts):
                dy.append(0)
            else:
                dy.append(sum(d.translation(o, a)[1] for o, a, _t in parts))
        if any(dy):
            out[item] = dy if many else dy[0]
    return out


# a station whose step ends with him inside a hideout, past a poll the walk
# does not follow: the next step's GoTo leaves it — the route's `leave` and
# the placement at its `<actor>_out` (_leave_place) — 207's board: 0x100169c5
# waits for the Mother in her chair, then the dive puts him in the pool
# (pool/pool: neighbor_hideout, `enter` of time 0), whose `leave` (n_leave,
# 17 ticks) the bar step's route plays before the walk from its
# neighbor_out, 432/286 (the board's hotspot 649/236)
HIDEOUT_AFTER = {207: {'PoolBoard': 'pool_pool'}}


def code_icon_leads(n):
    """{mobile item: [seconds per visit]}: the route leave that ends a visit
    (ROUTE_LEAVES: the next step's GoTo leaves the hideout, after that step's
    icon — fcn.100422a5 comes before its fcn.1000e3e0) — the next station's
    icon is up that far before the stay's end (PCIconLead); items with none
    left out"""
    lap, pairs = _paired_parts(n)
    d = Data(n)
    rl = ROUTE_LEAVES.get(n, {})
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        per = []
        for v in visits:
            i = max(i for i, _j, _p in v)
            row = lap[i]
            parts = row[4]
            hid = rl.get(row[0])
            last = parts[-1] if parts else None
            per.append(round(last[2] / 12.0, 6) if hid and last and last[0] == hid
                       and last[1] == 'leave' and last[2] else _step_lead(n, lap, i))
        if any(per):
            out[item] = per if many else per[0]
    return out


def code_step_leads(n):
    """code_icon_leads' passing-step part alone (_step_lead) — the lead of a
    station timed per clip, whose route leave is a clip of its own"""
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        per = [_step_lead(n, lap, max(i for i, _j, _p in v)) for v in visits]
        if any(per):
            out[item] = per if many else per[0]
    return out


def _step_lead(n, lap, i):
    """the seconds the next station's icon is up before the first move of
    the walk after row `i` where a passing step — one with no part of its
    own, run the tick before the walking step — sets it: its tick and the
    walking step's (202's mat: the rake's step sets `goswim` in 265, the
    swim's step runs in 266, the first move in 267); 0.0 where the walking
    step sets it itself, a tick before the move (the runtime's own)"""
    walks = LAP_WALKS.get(n, {})
    icons = LAP_ICONS.get(n, {})
    m = len(lap)
    k = (i + 1) % m
    cnt = 0
    while k != i and not walks.get(lap[k][0]) and not any(q[2] is not None for q in lap[k][4]):
        cnt += 1
        k = (k + 1) % m
    if not cnt or not walks.get(lap[k][0]):
        return 0.0
    # the passing steps from the first that sets the walking step's icon
    tgt = (icons.get(lap[k][0]) or (None, None))[0]
    first = None
    for d in range(cnt):
        kk = (i + 1 + d) % m
        ic = (icons.get(lap[kk][0]) or (None, None))[1]
        if ic is not None and ic == tgt:
            first = d
            break
    return round((cnt - first + 1) / 12.0, 6) if first is not None else 0.0


def _icon_parts(n, lap):
    """({lap row: the icon in effect on its walk}, {(lap row, part index): the
    icon in effect while the part plays}): the last icon set (LAP_ICONS) —
    '' from a bar on (fcn.1000e7f2's stay hides the bubble, and it stays
    hidden until a step sets an icon again: E10's awake wait after the deck
    chair's bar, E02's sea leave after the swim's, up to the next step's) —
    and a route's leave (ROUTE_LEAVES) under the next step's icon, which that
    step sets before its GoTo; the lap's start carrying its end's"""
    icons = LAP_ICONS.get(n, {})
    walks = LAP_WALKS.get(n, {})
    rl = ROUTE_LEAVES.get(n, {})
    cur = None; at_walk = {}; part = {}
    for _lap in (0, 1):
        for k, r in enumerate(lap):
            i = r[0]
            w, st = icons.get(i, (None, None))
            if walks.get(i) and w is not None:
                cur = w
            at_walk[i] = cur
            if st is not None:
                cur = st
            parts = r[4]
            route = 1 if (rl.get(i) and parts and parts[-1][1] == 'leave'
                          and parts[-1][0] == rl[i]) else 0
            for j, (o, a, _t) in enumerate(parts):
                if j >= len(parts) - route:
                    nx = lap[(k + 1) % len(lap)][0]
                    nw = icons.get(nx, (None, None))[0]
                    part[(i, j)] = cur if nw is None else nw
                    continue
                if a == 'bar':
                    cur = ''
                part[(i, j)] = cur
    return at_walk, part


def step_icon(n, step, walking=0):
    """the icon a step sets (fcn.100422a5's last on its run; walking: on its
    first, the GoTo under way) — None where it sets none"""
    ev, _nxt = run_step(Level(n), step, {}, walking=walking)
    ic = [e[1] for e in ev if e[0] == 'IC']
    return ic[-1][0] if ic and ic[-1] else None


def part_icons(n):
    """{(object, action): the icon in effect while the lap plays that part
    (_icon_parts; '' from a bar on)} — for the clips of a stay timed per clip
    (pc_durations_s2.py CLIPS -> PCIconClips)"""
    lap, _pairs = _paired_parts(n)
    if not lap:
        rows, loop = lap_steps(n)
        lap = rows if loop is None else rows[loop:]
    _w, part = _icon_parts(n, lap)
    out = {}
    for r in lap:
        for j, (o, a, _t) in enumerate(r[4]):
            out.setdefault((o, a), part[(r[0], j)])
    return out


def tricked_part_icons(n):
    """{(object, action): the icon in effect while a tricked step of the lap
    plays that part} — the lap's steps run with a trick in the scene, and
    with its linked trick's too: the icon of the row's walk, then the step's
    own ICONs — for the clips of a stay timed per clip whose part the plain
    lap does not play (pc_durations_s2.py _clip_icons: 210's hedgehog chair —
    its enter, electrify and leave under the deck chair step's `deckchair`,
    0x1001964b; the null icon is the chair step's, 0x100195a4, once the
    repair has switched the chair back: 5742 and 5859 on the original)"""
    d = Data(n)
    lap, _pairs = _paired_parts(n)
    if not lap:
        rows, loop = lap_steps(n)
        lap = rows if loop is None else rows[loop:]
    snaps = lap_state(n)
    trick = tricked_presence(n)
    linked = mobile_linked(n)
    at_walk, _part = _icon_parts(n, lap)
    out = {}
    for item in sorted(trick):
        sets = [(trick[item],)]
        if linked.get(item) in trick:
            sets.append((trick[item], trick[linked[item]]))
        for row in lap:
            lvi, byi = _row_level(n, snaps, row[0])
            for ts in sets:
                lv = Level(n)
                lv.present = set(lvi.present)
                for shown, hidden in ts:
                    lv.present = (lv.present - hidden) | shown
                ev, _nx = run_step(lv, row[1], dict(byi))
                cur = at_walk.get(row[0])
                ctx = {}
                for e in ev:
                    if e[0] == 'IC':
                        cur = e[1][0] if e[1] else cur
                        continue
                    for o, a, _t in _station_parts(d, [e], ctx):
                        if a not in ('-', '?'):
                            out.setdefault((o, a), cur)
    return out


def code_icons(n):
    """{mobile item: {'icon': [per visit], 'at': [per visit [(seconds into the
    stay, icon)]]}}: the bubble along each paired visit by the steps' icons
    (_icon_parts; fcn.100422a5 sets the icon, '' a null one — the bubble
    hidden —, a step without one keeps the last, a bar hides it until the
    next) — the icon from the visit's start (the walk of its first row's
    step, or its first part's where the visit does not start with that
    step's walk) and its changes along the stay's parts (208's platform
    bar, then the shoe cleaner's icon over the platform's leave its route
    plays; 210's Fifi round in 0x10019ddb — fifi)"""
    lap, pairs = _paired_parts(n)
    walks = LAP_WALKS.get(n, {})
    at_walk, part = _icon_parts(n, lap)
    out = {}
    for item, (many, visits) in pairs.items():
        per = {'icon': [], 'at': []}
        for v in visits:
            if not v:
                for k in per: per[k].append(None)
                continue
            li0, j0, _p0 = v[0]
            first = lap[li0][0]
            start = at_walk[first] if walks.get(first) and j0 == 0 else part[(first, j0)]
            cur = start; t = 0; at = []
            for li, j, p in v:
                ic = part[(lap[li][0], j)]
                if ic != cur:
                    at.append((round(t / 12.0, 6), ic)); cur = ic
                if p[2] is None:
                    break
                t += p[2]
                # a passing step's own icon over its tick, the part's last
                # (208's platform: the fakir's stop step sets `platform`
                # again for the tick before the shoe cleaner's)
                ps = PASS_TICKS.get(n, {}).get((li, j), [])
                for q, row in enumerate(ps):
                    pic = (LAP_ICONS.get(n, {}).get(row) or (None, None))[1]
                    if pic is not None and pic != cur:
                        at.append((round((t - (len(ps) - q)) / 12.0, 6), pic)); cur = pic
            per['icon'].append(start)
            per['at'].append(at)
        out[item] = per if many else {k: vv[0] for k, vv in per.items()}
    return out


# the fights after a trick the flows above do not read as TRICKED_CONT's:
# {level: {item: (the step he waits in, his SHOUT's, his repair's)}} — 213's
# bull controls (0x10037d3b: o_hurt_n, its latch on olga_fight, no SHOUT),
# 207's board over the closed awning (0x100148d5: m_hurt_n until the
# Mother's fight, 0x100171ee: m_hurt_n and SHOUT 1), 207's castle over the
# towel (0x1001513f: o_hurt_n until Olga's n_lift), 201's damaged buffet
# (0x10029a6c: o_hurt_n until Olga's fight, SHOUT 1 and the repair in the
# same step), 206's rabbit shot
# (0x1002de6a: being_hit — ship2's own icon — and SHOUT 1 after the
# Mother's hit, 0x1002dbc4 the ramp's repair under it)
HURT_STEPS = {201: {'Buffet': (0x10029a6c, 0x10029a6c, 0x10029a6c)},
              213: {'MechanicalBullControls': (0x10037d3b, 0x10037d3b, None)},
              207: {'PoolBoard': (0x100148d5, 0x100171ee, None),
                    'SandCastle': (0x1001513f, 0x1001513f, None)},
              206: {'LaunchPad': (None, 0x1002de6a, 0x1002dbc4)}}


def code_hurt_icons(n):
    """{item: {'wait': icon, 'shout': icon, 'fix': icon}}: the bubble through
    a 'fight' flow (TRICKED_CONT) — the step his tricked station hands over to sets
    the icon he waits for the co-actor's fight under (204's 0x10031b2c,
    207's 0x10014937, 213's 0x10038221, 214's 0x1003a413 / 0x1003a49c:
    o_hurt_n; 210's 0x100192b0: m_hurt_n), and the fight's handler the one
    of his SHOUT (its own,
    or the wait's where it sets none: 207's 0x1001596a; 204's 0x10032b6f
    the rickshaw's again)"""
    out = {}
    for item, (w, sh, fx) in HURT_STEPS.get(n, {}).items():
        wait = step_icon(n, w) if w else None
        shout = step_icon(n, sh) if sh else None
        fix = (step_icon(n, fx) or shout) if fx else None
        out[item] = {'wait': wait, 'shout': shout, 'fix': fix}
    lap, pairs = _paired_parts(n)
    if not lap:
        return out
    trick = tricked_presence(n)
    for item, (by, more, less) in TRICKED_BY.get(n, {}).items():
        # (the tricked variant's own scene: 214's shower with Olga in it —
        # its bucket branch hands over to the hurt step, 0x1003a413, not to
        # the bouquet's as the plain shower's does)
        if by in trick:
            trick[item] = (set(trick[by][0]) | more, set(trick[by][1]) | less)
    for item, spec in TRICKED_CONT.get(n, {}).items():
        if spec[0] == 'steps' and spec[2]:
            # a continuation whose steps hold the fight's handler (211's
            # sweets: the women's wc, Olga's fight after the puke —
            # 0x10030d0f's o_hurt_n and SHOUT): he waits under the first
            # step's icon, SHOUTs under the handler's
            ics = [step_icon(n, a) for a in spec[2]]
            k = next((k for k, ic in enumerate(ics) if ic in ('o_hurt_n', 'm_hurt_n')), None)
            if k is not None:
                # (a rush's first step is the wc's own stand, under its
                # icon: the wait for her fight starts with the hurt step —
                # 211's ICON o_hurt_n in 3323 on the original, the fight's
                # first update in 3379)
                out[item] = {'wait': ics[k] if item in TRICKED_RUSH.get(n, {}) else ics[0], 'shout': ics[k],
                             'fix': _repair_icon(n, spec[2][k + 1] if k + 1 < len(spec[2]) else None),
                             'fix_at': _after_shout(n, spec[2][k])}
            continue
        if spec[0] != 'fight' or item not in pairs:
            continue
        visits = pairs[item][1]
        v = next((v for v in visits if v), None)
        if not v:
            continue
        row = lap[v[0][0]]
        shown, hidden = trick.get(item, (set(), set()))
        lv = Level(n)
        lv.present = (set(lv.present) - hidden) | shown
        _ev, nxt = run_step(lv, row[1], {}, latch=1)
        wait = step_icon(n, nxt) if nxt else None
        handler = spec[2][0] if spec[2] else None
        shout = step_icon(n, handler) if handler else None
        hnxt = run_step(Level(n), handler, {})[1] if handler else None
        out[item] = {'wait': wait, 'shout': shout if shout is not None else wait,
                     'fix': _repair_icon(n, hnxt), 'fix_at': _after_shout(n, handler)}
    return out


def _after_shout(n, step):
    """the ticks between a step's SHOUT and the next step's run: the
    elements its sequence still has after the SHOUT, each done on its first
    update (TICK_ELEMENTS) — the repair's step, when it is the next, sets
    its icon that much after the SHOUT's end (211's hurt step 0x10030d0f:
    the camera's element, fcn.1000ebbf — the shout2 over in 3452 on the
    original, ICON toilet and the sign's GoTo in 3453); None for a step
    with no SHOUT or a longer element after it"""
    if not step:
        return None
    ev, _nx = run_step(Level(n), step, {}, unknown=1, streq=1, latch=1)
    k = next((i for i, e in enumerate(ev) if e[0] == 'SHOUT'), None)
    if k is None:
        return None
    rest = [e for e in ev[k + 1:] if e[0] not in ('STEP', 'IC', 'PRESENT', 'STREQ', 'IFVAR', 'GAIT', 'PLACE')]
    if any(not _is_instant(e) for e in rest):
        return None
    return len(rest)


def _repair_icon(n, step):
    """the icon of a step that plays a repair (a DoAction `repair`: 204's
    0x1003250a, 211's sign 0x10030b9d, 214's pistol 0x1003b0b5), None for
    another step or none"""
    if not step:
        return None
    ev, _nx = run_step(Level(n), step, {})
    if not any(e[0] == 'DO' and len(e[1]) > 1 and e[1][1] == 'repair' for e in ev):
        return None
    return step_icon(n, step)


def code_places(n):
    """{mobile item: [(x, y) or None per visit]}: where the next walk leaves
    from after a visit whose step leaves a hideout (_leave_place) — the
    placement at the hideout's `<actor>_out`, then the translations of the
    leave and the parts after it —, or whose last step walks him on to
    another object (_visit_walks: 206's dynamite, fished at the reling 86 px
    right of the bag); items with no such visit left out"""
    d = Data(n); g = Geometry(n)
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        per = []
        for v in visits:
            i, j = max((i, j) for i, j, _p in v)
            parts = lap[i][4]
            hid = LAP_LEAVES.get(n, {}).get(lap[i][0])
            place = _leave_place(g, d, hid) if hid else None
            k = next((k for k in range(len(parts) - 1, -1, -1)
                      if parts[k][1] == 'leave' and parts[k][0] == hid), None)
            if place is not None and k is not None and j == len(parts) - 1:
                dx = sum(d.translation(o, a)[0] for o, a, _t in parts[k:])
                dy = sum(d.translation(o, a)[1] for o, a, _t in parts[k:])
                per.append((place[0] + dx, place[1] + dy))
                continue
            i0 = min(i2 for i2, _j, _p in v)
            g0, g1 = LAP_GOS.get(n, {}).get(lap[i0][0]), LAP_GOS.get(n, {}).get(lap[i][0])
            if i0 != i and j == len(parts) - 1 and g0 and g1 \
                    and d.real.get(g0, g0) != d.real.get(g1, g1):
                # the visit's last step walks him on to another object
                # (_visit_walks): his next walk leaves from there
                q = _end_of(d, g, g1, parts)
                per.append((q[1], q[2]) if q else None)
                continue
            per.append(None)
        if any(x is not None for x in per):
            out[item] = per
    for item, hid in HIDEOUT_AFTER.get(n, {}).items():
        place = _leave_place(g, d, hid)
        if place is not None:
            out[item] = [tuple(place)]
    return out


# a station's tricked-with-its-linked-item variant where it is another step of
# the script than the lap's: 201's puddle by the open rail (the combo,
# 0x100297c5: crash_long; the lap's puddle step 0x1002847f plays crash_short)
LINKED_STEP = {201: {'WaterPuddle': 0x100297c5}}
# a linked variant whose step hands over to a poll step before its SHOUT:
# {level: {item: (the poll step, the object, its animation, the co-actor)}} —
# 207's sand castle over the hedgehog's towel ends with the castle's fall
# (its behavior kid_cry on Olga), and 0x1001513f re-runs until the destroyed
# castle shows Olga's `n_lift` (fcn.1004948f, the object's animation, against
# the global n_lift, 0x100151dd-0x10015229), then plays the neighbour's
# `enter` of beachleft/bill (the billboard, record `bill` at 30), its
# `leave`, SHOUT 2, the flag 0x40000 and the camera off, and goes back to
# the lap's next step 0x10014d46
LINKED_CONT = {207: {'SandCastle': (0x1001513f, 'beachleft_sandcastle_destroyed', 'n_lift', 'olga')}}
# a tricked visit whose reaction is not in the station's step: {level: {item:
# (kind, co-actor, steps)}} — 'steps': the steps the tricked flow goes on to,
# in order (204's gong: the elvis hits him, the action's behavior `gong` on
# him sends his script to 0x10032f52 — its tricked branch the leave, SHOUT
# 3, the camera off and the repair, 0x10033046-0x10033140; 205's nailed
# skis: the run back, pant, SHOUT 1 and the repair, 0x10024fc2); 'fight':
# the co-actor's run to him and the generic `fight` (fcn.1000eb19; the
# action's behavior olga_fight / mother_fight on him), then the neighbour's
# step his behaviour handler picks for it (204's rickshaw: olga_fight ->
# 0x10032b6f, 0x100331e4-0x1003322d; 207's shell: 0x1001596a, 0x1001736a;
# 210's elephant: the Mother, mother_fight -> 0x1001a379, 0x1001b597-
# 0x1001b5ba; 214's shower 0x1003ba90 and bouquet 0x1003b677 on
# olga_fight, the pistol 0x1003b328 on mother_fight, 0x1003bb9a-0x1003bbff)
# — 'stand' fourth: the continuation's parts before its SHOUT go on the
# tricked stand where the port has no mechanism of its own for them (204's
# gong: the gong's `leave` in 0x10032f52 before SHOUT 3; 205's skis run back
# with PCTrickReturn, 211's rush with RUSH)
TRICKED_CONT = {204: {'GongDrumstick': ('steps', None, (0x10032f52,), 'stand'),
                      'PullKart': ('fight', 'olga', (0x10032b6f,))},
                205: {'WaterSkiis': ('steps', None, (0x10024fc2,))},
                207: {'Shell': ('fight', 'olga', (0x1001596a,))},
                210: {'Elephant': ('fight', 'mother', (0x1001a379,))},
                211: {'Sweets': ('steps', None, (0x10030dc2, 0x10030d0f, 0x10030b9d))},
                214: {'CaptainDoor': ('steps', None, (0x1003af18,)),
                      'Shower': ('fight', 'olga', (0x1003ba90,)),
                      'Bouquet': ('fight', 'olga', (0x1003b677,)),
                      'Pistol': ('fight', 'mother', (0x1003b328,))},
                # 213's termites: the crash and the `leave` of the tricked
                # picnic, the jump into the water and out, to its `beat`
                # (the GoTo element 0x10038516) in `fear` — his `leave`
                # sends Olga (`leave`) out of the boat into the water and on
                # to him (0x100391cc, 0x1003917e: fcn.1000eb19), whose fight
                # the step 0x10038221 waits for (its latch +0x10), SHOUT 1
                213: {'BoatPicnic': ('fight', 'olga', (0x10038221,))}}
# the co-actor's own steps between the behaviour his tricked flow posts her
# and her walk to him: {level: {item: (her step, the actor, his part that
# posts it)}} — 213's termites: his `leave` of the tricked picnic carries
# behavior="leave" for Olga (me_c2 objects.xml); her step 0x100391cc (its
# latch +0x14) leaves the boat, jumps into the water and climbs out
# (bottomright/water2), and 0x1003917e sends her to him (fcn.1000eb19 ->
# fcn.1000e601: a GoTo to his x less or plus FIGHT_GAP on her side) and on to
# the fight
FIGHT_BEFORE = {213: {'BoatPicnic': (0x100391cc, 'olga', ('bottomright_picnic_manip', 'leave'))}}
# the co-actor's way to him from the hideout she sits in: {level: {item:
# (her hideout, her gait)}} — her fight step's fcn.1000eb19 pushes a GoTo
# whose route leaves the hideout first (0x1000a840: fcn.10006c2e, its
# `leave` to its `<actor>_out`) and runs her to the point beside him. 204's
# kart: his crash's `use` carries behavior="hurt_neighbor" for Olga (cn_c1
# objects.xml), her step 0x1003340b takes the manipulated rickshaw for her
# hideout (fcn.10049168) and sets her gait to 2 (0x10033486) — the
# rickshaw_manip's olga_out 38 px, 170 left of her seat; 210's elephant:
# the Mother in her deck chair, her step 0x10018d76 sets gait 2 (0x10018dd9)
# — the chair's `leave`, 17 ticks, to its mother_out
HIT_FROM = {204: {'PullKart': ('groundleft_rickshaw_manip', 'mr')},
            210: {'Elephant': ('pool_deckchair', 'mr')},
            # 214's pistol: the Mother in her deck chair, her step
            # 0x1003a21c sets gait 2 (0x1003a27f) — the chair's `leave`, 17
            # ticks (and first its `die` his step has put on her queue:
            # _busy_until); 214's shower: Olga in the guarded shower, her
            # step 0x1003bf93 sets gait 2 (0x1003c035) — its `leave`, 39
            # ticks
            214: {'Pistol': ('topright_deckchair', 'mr'),
                  'Shower': ('bottomleft_shipshower_guarded', 'mr')},
            # 207's shell: Olga on her guarded mat, her step 0x100176b2
            # leaves it (9 ticks, to its olga_out right above his point)
            # and runs fcn.1000eb19 at her walk (no gait written) — down
            # onto him until his box stops her, round him to his left
            # (leg_avoid)
            # (her step's own list, pushed while she is in the mat: the
            # `leave` and the switch back to the plain mat, then the step
            # again for the GoTo — the leave from 3662, her first move in
            # 3673 on the original)
            207: {'Shell': ('beachright_mat_guarded', 'mg', 0x100176b2)}}
# ... and from a station she stands at, with no hideout to leave: {level:
# {item: (the object whose `<actor>` hotspot she stands on, her gait)}} — her
# GoTo's movement is pushed in the tick her step runs, the tick after his
# part's post, and her first move is the next. 214's bouquet: Olga at the
# bouquet's `olga` hotspot (her wait for his flowers), the same step and
# gait as from the shower — on the original the post in 6247, her eleven
# moves 6249-6259, the fight's first update in 6261
HIT_AT = {214: {'Bouquet': ('topleft_bouquet', 'mr')}}
# ... and her own steps before her GoTo to the object her action is on:
# {level: {item: (the actor, her steps, her gait, the object, his part that
# posts her behaviour)}} — 207's castle over the hedgehog's towel: the
# destroyed castle's `fall` carries behavior="kid_cry" for Olga (in_b1
# objects.xml), her handler (0x10017b44) runs 0x10017960 — asleep on her
# mat: its `wakeup` (35 ticks) and `leave` (9, to its olga_out) —, then
# 0x100175f0 sets her gait to 2 (0x10017606) and runs her to the castle for
# its n_lift, which the neighbour's poll step waits for
HIT_STEPS = {207: {'SandCastle': ('olga', (0x10017960,), 'mr', 'beachleft_sandcastle_destroyed',
                                  ('beachleft_sandcastle_destroyed', 'fall'))}}
# a tricked visit that pays in another actor's job her own script starts on
# his part: {level: {item: ((his object, action), the actor, (her object,
# action))}} — 210's elephant: Fifi's step 0x10018239 waits while she is
# `inv` (0x1001826c, her animation against `inv`) — his `put1` shows her —
# and then builds her sequence, the bat's `disappear` set at once
# (fcn.100419a3), bar/elefant's `dogattack_bat` (its record at 5 ticks),
# the bat hidden and her `fall` (0x10018337-0x100183fc): the attack's first
# update the tick after her step's (the sequence pushed without a first
# run), the record its `time` into it. Her step runs in the tick his part
# is done in — the part's next animations are set there and her script
# runs after his — and walks her first (its GoTo, 0x100182d3): his step
# has put her on his own hotspot, the last name of the entry
# (0x1001a163-0x1001a1ab: fcn.100490d4 joins her name and "1",
# fcn.10049e01 reads the point off the ACTOR — objects.xml's `fifi_1`,
# 60/0 off his stand —, fcn.100418f6 places her), 60 px from the
# elephant's `fifi` point: ten ticks, the step run again the tick after
# (the original, 210's arm run: `put1` done in 5166, her GoTo there, the
# moves 5167-5176, the list built in 5177, the record paid in 5184, the
# `crash` posted in 5274)
CREDIT_BY = {210: {'Elephant': (('fifi', 'put1'), 'fifi', ('bar_elefant', 'dogattack_bat'), 'fifi_1')}}
# ... and the job of hers whose record posts the fighter her behaviour, where
# his flow's own parts post none: {level: {item: her step}} — 210's
# elephant: Fifi's sequence (0x10018239: the attack, the bat hidden, her
# `fall`, whose record posts `crash` to the Mother as its job ends)
POST_BY = {210: {'Elephant': 0x10018239}}


def _by_first(n, d, item, fl, ev2, lvf, bytes0):
    """the co-actor's sequence his part starts (CREDIT_BY, POST_BY) on his
    flow's clock: (the tick of its first update, her flow, her flow's first
    part's tick) — her step in the tick his part is done in, her GoTo's walk
    from the hotspot of his he has put her on (walk_span: the ticks to the
    arrival's, the step run again the tick after), the list's first element
    the tick after the step that builds it; None where a part is unknown"""
    (po, pa), who, _h, hot = CREDIT_BY[n][item]
    end = next((t + x[2] for t, kind, x in fl
                if kind == 'part' and x[0] == po and x[1] == pa and x[2] is not None), None)
    if end is None:
        return None
    evf, _nf = run_step(lvf, POST_BY[n][item], dict(bytes0), latch=1)
    flf = _flow(d, evf, walked=False, actor=who)
    first = next((t for t, kind, _x in flf if kind == 'part'), None)
    if first is None:
        return None
    g = d.geom()
    his = next((x[1] for x in ev2 if x[0] == 'GO' and len(x) > 1 and x[1]), None)
    her = next((x[1] for x in evf if x[0] == 'GO' and len(x) > 1 and x[1]), None)
    off = (g.hot.get('neighbor') or {}).get(hot)
    wk = 0
    if his and her and off is not None:
        ho = d.real.get(his, his)
        q = g.point(ho, 'neighbor')
        if q is None:
            return None
        wk, _pos = walk_span(g, (g.room_of(ho), q[0] + off[0], q[1] + off[1]), d.real.get(her, her), who, d)
        if wk is None:
            return None
    return end + (wk + 1 if wk else 0) + 1, flf, first


# the gap fcn.1000e601 leaves between a fighter and the actor she walks to:
# [0x100cc814] = 50 px, taken off his x from her side (0x1000e706/0x1000e70e)
FIGHT_GAP = 50


def _hit_after(n, d, lv, bytes0, ev, own, walked, spec):
    """the ticks from the end of his tricked flow to the first update of the
    co-actor's fight (FIGHT_BEFORE): his part posts her behaviour as its job
    ends (the DoActions' state 2); her step reads its latch on the tick after
    (the offer's tick, as the call of 210), builds its sequence (its own
    tick) and plays it (_flow for her records); the step after it pushes her
    GoTo to him without a first run (fcn.1000e601, fcn.10049216) — walk_span
    from where her flow's last leave put her to his place less FIGHT_GAP —
    and, run again once she is there, the fight without one: its first
    update two ticks after her arrival's. None where a part is unknown"""
    stp, actor, (po, pa) = spec
    fl = _flow(d, ev, own, walked)
    post = next((t + x[2] for t, kind, x in fl
                 if kind == 'part' and x[0] == po and x[1] == pa and x[2] is not None), None)
    if post is None or any(kind == 'unknown' for _t, kind, _x in fl):
        return None
    end = fl[-1][0]
    evh, _nx = run_step(lv, stp, dict(bytes0), latch=1)
    flh = _flow(d, evh, walked=False, actor=actor)
    if any(kind == 'unknown' for _t, kind, _x in flh):
        return None
    her_end = post + 1 + flh[-1][0]
    ctxh = {'actor': actor}
    _station_parts(d, evh, ctxh)
    ctx = {}
    _station_parts(d, ev, ctx)
    frm, his = ctxh.get('pos'), ctx.get('pos')
    if frm is None or his is None:
        return None
    # (fcn.1000e601: his x plus the gap where he stands left of her, else
    # less it — an equal x takes the left side, 0x1000e6fe-0x1000e714)
    x = his[1] + FIGHT_GAP if his[1] < frm[1] else his[1] - FIGHT_GAP
    t, _p = walk_span(d.geom(), frm, (his[0], x, his[2]), actor, d, avoid=his)
    if t is None:
        return None
    return her_end + t + 2 - end


# a tricked step whose co-actor answers a behaviour of its first parts with
# an action of her own and runs to him while his flow is still on: {level:
# {item: (her step, the actor, (his object, action) that posts it, (the
# object she stands at, her gait))}} — 201's damaged buffet: his `flirt`
# carries behavior="buffet_crash" for Olga (ship1 objects.xml); her step
# 0x1002ae7b plays the buffet's `crash` (hers, 31) and runs her — the gait 2
# — from the buffet's `olga` hotspot to the gap beside him (fcn.1000eb19);
# his own crash lasts 45: on the original her crash from 1808 for his
# arrival of 1803, her first move in 1840, his hurt step in 1851, the fight
# built in 1859 and done in 1903
FIGHT_OWN = {201: {'Buffet': (0x1002ae7b, 'olga', ('topleft_buffet_damaged', 'flirt'),
                              ('topleft_buffet_damaged', 'mr'))}}


def _fight_own(n, d, ev, spec):
    """FIGHT_OWN's seconds on his tricked flow `ev`: {'hit': her fight,
    'hit_after': from his stand's end to her run's first move (negative: she
    is on her way before it), 'hit_run': her run, first move to the fight's
    first update, 'affect_at': her own action's first update into his
    stand}. His part posts her behaviour as its job ends, her step takes it
    on the offer's tick and builds her action (its first update a tick on);
    her GoTo's first move the tick after that action is done, the fight two
    ticks after her arrival's (walk_span); None where a part is unknown"""
    stp, actor, (po, pa), (station, gait) = spec
    fl = _flow(d, ev)
    post = next((t + x[2] for t, kind, x in fl
                 if kind == 'part' and x[0] == po and x[1] == pa and x[2] is not None), None)
    end = next((t for t, kind, _x in fl if kind == 'shout'), None)
    evh, _nx = run_step(Level(n), stp, {}, latch=1, unknown=1, streq=1)
    flh = _flow(d, evh, walked=False, actor=actor)
    if post is None or end is None or any(kind == 'unknown' for _t, kind, _x in fl + flh):
        return None
    g = d.geom()
    st = d.real.get(station, station)
    q = g.point(st, actor)
    go = next((x[1] for x in ev if x[0] == 'GO' and len(x) > 1 and x[1]), None)
    ho = d.real.get(go, go) if go else None
    hp = g.point(ho, 'neighbor') if ho else None
    ft = d.action_ticks('neighbor', 'fight', actor=actor)
    if q is None or hp is None or ft is None:
        return None
    his = (g.room_of(ho), hp[0], hp[1])
    x = his[1] + FIGHT_GAP if his[1] < q[0] else his[1] - FIGHT_GAP
    t, _p = walk_span(g, (g.room_of(st), q[0], q[1]), (his[0], x, his[2]), actor, d, gait=gait, avoid=his)
    if t is None:
        return None
    her_end = post + 1 + flh[-1][0]
    return {'hit': {actor: _secs(ft)}, 'hit_after': {actor: _secs(her_end + 1 - end)},
            'hit_run': {actor: _secs(t + 1)}, 'affect_at': _secs(post + 2)}


def _hit_place(d, obj, actor):
    """{actor: [x, the height against the room's floor line]} of the object's
    `<actor>` hotspot — where a co-actor's own action stands her (207's
    n_lift at beachleft/sandcastle_destroyed: 578, 27 above the floor)"""
    g = d.geom()
    ob = d.real.get(obj, obj)
    q = g.point(ob, actor, exact=True)
    r = g.room_of(ob)
    if q is None or r not in g.rooms:
        return None
    return {actor: [q[0], q[1] - g.floor(r)]}


def _restore(n, d, lv, nx, bytes0, ev, evc):
    """(ticks from the SHOUT of the reaction `evc` to the end of the steps
    it hands on to before the lap resumes, where they leave him — (x, px)
    or None at his station) — the steps off the lap (lap_steps' and the
    paired lap's rows), each on the flow's clock with the walk of its GoTo
    from where the one before left him (walk_span; his tricked flow `ev`
    places him first); None without such a step or a SHOUT"""
    lap, _pairs = _paired_parts(n)
    rows, _loop = lap_steps(n)
    lapset = {r[1] for r in lap} | {r[1] for r in rows}
    evr, k = [], 0
    while nx and nx not in lapset and k < 4:
        evs, nx = run_step(lv, nx, dict(bytes0), unknown=1, streq=1)
        evr += [('STEP',)] + evs
        k += 1
    if not evr:
        return None
    fl = _flow(d, evc + evr)
    shout = next((t for t, kind, _x in fl if kind == 'shout'), None)
    if shout is None or any(kind == 'unknown' for _t, kind, _x in fl):
        return None
    g = d.geom()
    ctx = {'actor': 'neighbor'}
    # (his place at the SHOUT: the tricked step's, then the reaction's own
    # steps before it — 211's rush leaves him at the wc's `beat` hotspot,
    # where the walk to the sign starts: 31 moves on the original, 3454-3484)
    for e in list(ev or []) + list(evc or []):
        if e[0] in ('GO', 'AT'):
            obj = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
            p = g.point(obj, 'neighbor') if obj else None
            ctx['pos'] = (g.room_of(obj), p[0], p[1]) if p is not None else None
        else:
            _station_parts(d, [e], ctx)
    start = ctx.get('pos')
    walks = 0
    for e in evr:
        if e[0] == 'GO' and len(e) > 1 and e[1]:
            obj = d.real.get(e[1], e[1])
            if ctx.get('pos') is None:
                return None
            t, pos = walk_span(g, ctx['pos'], obj, data=d)
            if t is None:
                return None
            walks += t
            ctx['pos'] = pos
        else:
            _station_parts(d, [e], ctx)
    end = ctx.get('pos')
    dep = None
    if end is not None and start is not None and (end[1], end[2]) != (start[1], start[2]):
        dep = (end[1], end[2] - g.floor(end[0]))
    return fl[-1][0] - shout + walks, dep


def _busy_until(d, ev, actor, own=None, walked=True):
    """the tick of his flow's clock the co-actor's queue is busy until
    with a job his step has put on it (an `O` element of hers: 214's pistol
    step builds the Mother's deck chair `die`, 125 ticks, with his own
    sequence and pushes both as it ends — its first update the step's
    first element's tick), None without one"""
    fl = _flow(d, ev, own, walked)
    start = next((t for t, kind, _x in fl if kind in ('part', 'instant')), None)
    out = None
    for e in ev or []:
        if e[0] != 'ODO':
            continue
        names = [x for x in e[1] if not str(x).startswith('$')]
        if len(names) < 2:
            continue
        r = d._record(names[0], names[1], actor)
        if r is None or r[1].get('actor') != actor:
            continue
        t = d.action_ticks(names[0], names[1], actor)
        if t is not None and start is not None:
            out = max(out or 0, start + t)
    return out


def _hit_run(n, d, ev, actor, spec, at=False):
    """(ticks of her hideout's `leave`, ticks of her GoTo's movement and the
    two to the fight's first update) for HIT_FROM: her GoTo's route leaves
    the hideout first (fcn.10006c2e with a first run: its `leave` job) and
    moves her at her gait from the leave's place to his x less or plus
    FIGHT_GAP on her side (walk_span); the fight runs two ticks after her
    arrival's. `at` (HIT_AT): she stands on the object's hotspot, no leave —
    the movement is the route's first job, a tick sooner than after one (-1).
    None where a part is unknown"""
    hideout, gait = spec[:2]
    g = d.geom()
    if at:
        lv = -1
        q = g.point(d.real.get(hideout, hideout), actor)
    elif len(spec) > 2:
        # the leave is her step's own list, the GoTo the step's next run:
        # the list's ticks from the step's run to its end, less the tick
        # a route's first job starts after
        lvh = Level(n)
        lvh.present.add(hideout)
        evh, _nx = run_step(lvh, spec[2], {}, latch=1, streq=1)
        flh = _flow(d, evh, walked=False, actor=actor)
        lv = None if any(kind == 'unknown' for _t, kind, _x in flh) else flh[-1][0] - 1
        q = _leave_place(g, d, hideout, actor)
    else:
        lv = d.action_ticks(hideout, 'leave', actor)
        q = _leave_place(g, d, hideout, actor)
    # where his flow leaves him: its GoTo's hotspot and the translations
    # after it (_flow's tracking; a DoAction the walker could not name
    # taken as moving him nowhere: 214's shower step)
    ctx = {'actor': 'neighbor'}
    for e in ev or []:
        if e[0] in ('GO', 'AT'):
            obj = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
            p = g.point(obj, 'neighbor') if obj else None
            ctx['pos'] = (g.room_of(obj), p[0], p[1]) if p is not None else None
        elif e[0] == 'DO' and len([x for x in e[1] if not str(x).startswith('$')]) < 2:
            continue
        else:
            _station_parts(d, [e], ctx)
    his = ctx.get('pos')
    if lv is None or q is None or his is None:
        return None
    frm = (g.room_of(d.real.get(hideout, hideout)), q[0], q[1])
    # (fcn.1000e601's side: an equal x takes the left, 0x1000e6fe-0x1000e714;
    # the walk goes round him where it heads at him, walk_span's avoid)
    x = his[1] + FIGHT_GAP if his[1] < frm[1] else his[1] - FIGHT_GAP
    t, _p = walk_span(g, frm, (his[0], x, his[2]), actor, d, gait=gait, avoid=his)
    if t is None:
        return None
    if frm[0] == his[0]:
        # in his room already, the fight's GoTo is the one to the place
        # beside him (fcn.1000e601's second arm, fcn.10007d78): its movement
        # is pushed without a first run — her first move a tick after the
        # leave's done tick, or after the step's — and the fight is built in
        # the tick after her last move's. 214's shower on the original: the
        # leave built in 9767, 39 ticks, her 19 moves 9807-9825, the fight's
        # first update in 9827; its bouquet: the post in 6247, eleven moves
        # 6249-6259, the fight in 6261; 207's shell: the step in 3672, 26
        # moves 3673-3698, the fight in 3700
        return lv + 1, t + 1
    # from another room the GoTo is to his room first (fcn.1000807f, moving
    # in the leave's done tick) and the step runs again there for the place:
    # the tick between the two movements is the run's (210's Mother: her
    # first move in 5293, a stand in 5335, the fight in 5353)
    return lv, t + 2


def _hit_steps_run(n, d, ev, own, walked, spec):
    """(ticks from the end of his flow to the first update of her GoTo's
    movement, ticks of that movement and the two to her action's first
    update) for HIT_STEPS: his part posts her behaviour as its job ends, her
    step reads it the tick after and plays her own parts (_flow for her
    records: 207's `wakeup` and the mat's `leave`), the next step pushes her
    GoTo at her gait from where her leave put her to the object's
    `<actor>` hotspot (walk_span), and her action's first update comes two
    ticks after her arrival's. None where a part is unknown"""
    actor, steps, gait, obj, (po, pa) = spec
    fl = _flow(d, ev, own, walked)
    post = next((t + x[2] for t, kind, x in fl
                 if kind == 'part' and x[0] == po and x[1] == pa and x[2] is not None), None)
    if post is None or any(kind == 'unknown' for _t, kind, _x in fl):
        return None
    end = fl[-1][0]
    lvh = Level(n)
    evh = []
    for stp in steps:
        evs, _nx = run_step(lvh, stp, dict(LAP_BYTES.get(n) or {}), unknown=1, streq=1, latch=1)
        evh += ([('STEP',)] if evh else []) + evs
    flh = _flow(d, evh, walked=False, actor=actor)
    if any(kind == 'unknown' for _t, kind, _x in flh):
        return None
    her_end = post + 1 + flh[-1][0]
    ctxh = {'actor': actor}
    _station_parts(d, evh, ctxh)
    frm = ctxh.get('pos')
    if frm is None:
        return None
    t, _p = walk_span(d.geom(), frm, d.real.get(obj, obj), actor, d, gait=gait)
    if t is None:
        return None
    # (her GoTo is the next step's, pushed the tick after her list's end and
    # moving her the tick after that: 207's castle on the original, her
    # first move in 4106, 65 moves, her action built in 4171)
    return her_end + 1 - end, t + 1


# the scene a tricked continuation needs besides the item's own trick: 211's
# sweets with the toilet sign tricked (the mobile's LinkedTrickRushToilet)
# run to the women's toilet (0x10030dc2: wcright's puke, the beat, then SHOUT
# 1 in 0x10030d0f and the sign's repair in 0x10030b9d)
CONT_SCENE = {211: {'Sweets': ('ToiletSign',)},
              # 214's door opened: up to the bridge, the steering with the
              # drugged captain (no SHOUT), then the pistol
              214: {'CaptainDoor': ('CaptainMug',)}}
# a mobile station the lap reaches only through another's tricked flow:
# {level: {item: (the step, the tricks in the scene)}} — 214's wheel, up on
# the bridge from the opened captain's door (0x1003af18: the steering's
# variant, the manipulated one first; the captain drugged by the mug)
TRICKED_VIA = {214: {'CaptainWheel': (0x1003af18, ('CaptainDoor', 'CaptainMug', 'CaptainWheel'))}}
# a tricked visit read from one lap row's step apart from its pairing, whose
# flow hands over to a step off the lap: {level: {item: (the walk's row,
# the objects of its parts that are the item's)}} — the row's step run
# with the item's trick in the scene, then the step it hands over to, up
# to its SHOUT, after that step's walk (206's dynamite bag, the adhesive's:
# taken, then 0x1002c550 walks him to the reling, the lookaround and the
# explode, SHOUT 1; the untricked visit's second step, 0x1002c674, is the
# lap's own)
TRICKED_ROWS = {206: {'DynamiteBox': (9, ('dynamitebag',))}}
# the item whose trick puts a station's tricked variant in the scene where
# the mobile station takes no inventory of its own, with what else the
# variant needs shown: 214's shower, tricked by the fish in the wash bucket
# (ActivateItemTrick; bottomleft/washbucket_manip) while Olga showers — the
# step's bucket branch is the guarded shower's (0x1003b87b; the mobile's
# trigger is her shower pose, WashbucketBehavior)
TRICKED_BY = {214: {'Shower': ('Washbucket', {'bottomleft_shipshower_guarded'}, {'bottomleft_shipshower'})},
              # 203's stage: the PC breaks it through the generator's tights
              # alone (cn_c2 combine.xml has no microphone trick; the stage
              # step asks for generator_manip, 0x1003450b); the mobile's
              # DieselGenerator activates the Microphone's trick
              # (ActivateItemTrick)
              203: {'Microphone': ('DieselGenerator', set(), set())}}
# the level's aux script, whose update runs each level tick (the `aux` entry
# of the scripts' factory table: me_c1's factory 0x10034dba, registered at
# 0x1001265b, builds the handler of vtable 0x100af928, whose update 0x10034fec
# calls these two): what it does to a trick's scene belongs to the trick —
# 212's fed parrot eats (parrot_manip's `use`, actor aux) and leaves its shit
# on the ledge (fcn.10034e05: the show element at 0x10034f09) before his
# ledge visit finds it (0x10035577); the throne's halves turn the wheel
# (fcn.10034c0f)
AUX_UPDATE = {212: (0x10034c0f, 0x10034e05)}
# a trick one step arms and a later step fires: 206's rabbit on the ramp.
# The load step 0x1002e3df asks IfVariant ramp / ramp_manip: with the rabbit
# on, the manipulated ramp's `load` and the hand-over to the harpoon step
# 0x1002e27f (its IfVariant harpoon / harpoon_manip decides the shot: the
# plain take -> 0x1002df9b's shootrabbit, the rubber's -> 0x1002e0fd's
# rubberrabbit), whose shot's behavior fifi_crash sends the Mother to him;
# 0x1002de6a waits for her hit (the latch at [step+0x24], fcn.10013269) and
# plays SHOUT 1, 0x1002dbc4 the ramp's repair. The shoot step of the lap
# (0x1002d948) asks nothing: a rabbit put on after the load waits for the
# next load. Without the rabbit the take step 0x1002dd0a's rubber branch
# shoots the rubber bear at once (0x1002da29: the ramp's rubberbear, SHOUT
# 1) and goes on to the put (0x1002d578), past the lap's shoot step; the put
# step switches a manipulated harpoon back (a rubber put on after the take
# is gone). The mobile's pad visits (RottweilerActionManager: LaunchPad,
# Harpoon, LaunchPad, Harpoon, LaunchPad) are the rows 2-6: the load, the
# take, the shoot, the put, Fifi's take. (item: the arming row, the shot's
# step in the flow from it, the co-actor, the arming and the firing visit
# of the item among its lap visits; the linked item: the visit whose
# variant decides it (the take), the visit that drops a late one (the put),
# the take's row)
TRICKED_ARM = {206: {'LaunchPad': (2, 2, 'mother', 1, 2)}}
TRICKED_ARM_LINKED = {206: {'Harpoon': (1, 2, 3)}}
# a tricked flow's toilet rush and what the co-actor does on it: 211's
# sweets — the run's puke at the women's wc (0x10030dc2) carries the
# wcright record and the behavior `puke` on Olga, whose handler (0x100318ce)
# queues her wc `mad` and makes her fight step 0x1003183a (fcn.1000eb19's
# approach, the generic `fight`) her next; the fight's olga_fight sets his
# step's latch +0xd (0x100301fb), on which 0x10030d0f plays SHOUT 1. The
# puke's job posts `puke` as it ends (state 2, fcn.1004000a at 0x10002708),
# Olga's mad starts on the offer and her fight follows it at the same
# hotspot, so his SHOUT comes mad + fight after the puke's end: the port's
# hit after the toilet. (item: the wc object, its action, the co-actor, her
# action at it)
TRICKED_RUSH = {211: {'Sweets': ('topleft_wcright', 'puke', 'olga', 'mad')}}
# a station's tricked variant where the lap's step has none and other steps of
# the script play it, their events in order: 201's damaged buffet in the
# tutorial (0x10029c4a: the flirt that sends Olga's buffet_crash, his crash;
# 0x10029a6c after her fight: the SHOUT that takes the actor for its level,
# the repair; the knife is spent by then)
TRICKED_STEP = {201: {'Buffet': (0x10029c4a, 0x10029a6c)}}
# the tricked flows of stations code_stays_tricked does not reach, read for
# their scene alone (scene_steps): the steps in order and the objects shown
# and hidden for the trick — 205's egg on the table (0x100254d5: Ef51a before
# the `play`; 0x1002577a: SHOUT 0, Eebbf), 208's rake (0x1001d828: crash,
# SHOUT, the wrapper), 211's cabin phone (0x1002fcbe: `use`, SHOUT 0 — with
# the kid's tank on `crash`, SHOUT 1 —, the wrapper), 213's bull controls
# (0x10037de6: Ef51a, the `use`; 0x10037d3b: the hurt icon, Eebbf — no
# SHOUT)
SCENE_STEPS = {202: {'BeerMat': ((0x1002299f,), None, None),
                     # the weeded rake on his walk-by (0x10022589: the rake's
                     # `crash`, SHOUT 0, the repair; combine.xml: the weed on
                     # the laid rake, pond/rake_ground_weed, is the trick — the
                     # laid rake alone, trick="false", his `use` and repair)
                     'Rake': ((0x10022589,), {'pond_rake_ground_weed'},
                              {'pond_rake', 'pond_rake_ground'}, 0),
                     # the shark's sea: the swim step (0x10022410) finds the
                     # shark in the sea and raises the scene (its Ef51a), the
                     # dive step (0x10022046) shows the shark sea and pushes
                     # the kid's dive, the sea step (0x10021fb9) its `enter`
                     # and 119-tick bar, 0x10021df5 its `leave`, SHOUT 1, the
                     # camera back and the switch to the plain sea — the swim
                     # timed per clip (pc_durations_s2 CLIPS)
                     'Swimming': ((0x10022410, 0x10022046, 0x10021fb9, 0x10021df5),
                                  {'beachleft_shark', 'shark'}, {'beachleft_sub', 'sub'}, 0)},
               205: {'TabbleTennis': ((0x100254d5, 0x1002577a), {'beachright_pingpong_egg_guarded'},
                                      {'beachright_pingpong', 'beachright_pingpong_guarded'}),
                     # the blind chef's shop (0x10024929: the tube in the eel
                     # basket — combine.xml shop/tube — his `cut_tyre`, the
                     # neighbour's `eat_tyre`, SHOUT 2; the glasses gone to the
                     # lion's head); the mobile's fuel is no PC ingredient
                     'Chef': ((0x10024929,), {'shop_chef_blind', 'shop_tube'},
                              {'shop_chef', 'shop_eelbasket'}, 0)},
               # 207's spring board (0x100169c5: the Mother in her deck chair
               # asked — the poll the step waits in, taken as passed —, the
               # spring's `dive`, then the awning's variant: the plain one or
               # the pole his dive breaks it to, its `crash` and the pool, SHOUT
               # 1; the closed awning, the Mother's deck chair's `enter` —
               # crash_mother, her `crash` behaviour —, the m_hurt_n icon)
               207: {'PoolBoard': ((0x100169c5,), {'pool_divingboard_spring'}, {'pool_divingboard'}, 0, 1)},
               # 208's elephant line (0x1001e000: the lookaround and the line's
               # `fool`, SHOUT 1, the repair); the variants' objects named
               # (the cable's combinations give the tap's)
               # 208's rake on the Mother's call (the `call` behaviour's
               # handler 0x1001e50f runs 0x1001d828: the laid rake tested —
               # combine.xml bazar/rake_ground, the trick —, the walk to it,
               # its `crash`, SHOUT 0, the repair, the switch back)
               208: {'Rake': ((0x1001d828,), {'bazar_rake_ground'},
                              {'bazar_rake_primary', 'bazar_rake_secondary'}, 0),
                     'AngryElephant': ((0x1001e000,), {'elephant_elephant_line'},
                                       {'elephant_elephant', 'elephant_elephant_gone'}, 0),
                     # the electrified tap (trigger.xml: his `electrify`
                     # behaviour near elephant/tap_electricity; the handler
                     # 0x1001e50f runs 0x1001d608 in his step's place — the
                     # tap's `electrify`, SHOUT 0, the repair, the switch back)
                     'ElectricTap': ((0x1001d608,), {'elephant_tap_electricity'}, {'elephant_tap'}, 0)},
               209: {'FireFakir': ((0x10020e3e,), {'fire_fakir_groove_fuel'}, {'fire_fakir_groove'})},
               # 210's hedgehog in his beach chair (0x1001964b: its `enter` and
               # `leave`, SHOUT 0, the repair)
               210: {'DeckChair': ((0x1001964b,), {'beachleft_deckchair_hedgehog'},
                                   {'beachleft_deckchair'}, 0)},
               # 211's cork-less boat (0x100306eb: the lookaround and the boat's
               # `use`, then the ladder step 0x1003059d: `climb`, SHOUT 1)
               # 211's cabin phone (0x1002fcbe, the `phone` behaviour's: the
               # walk to it, then kid_manip tested — the kid's tank on, the
               # phone's `crash`, SHOUT 1; else its `use`, SHOUT 0 —, the
               # manipulated phone switched back); no poll rule: the kid's
               # scene is the linked variant's
               211: {'CabinPhone': ((0x1002fcbe,), set(), set(), 0),
                     'LifeBoat': ((0x100306eb, 0x1003059d), {'bottomleft_boat_manip'},
                                  {'bottomleft_boat'}, 0)},
               212: {'BoatCoinSlot': ((0x10035388,), None, None),
                     # the second ruby fills the throne (combine.xml: throne_half
                     # or throne_half_2 with the other ruby -> throne_full), and
                     # the step checks half, half_2 and full (0x10036c42-
                     # 0x10036c9d, half_right's result dropped): full plays the
                     # hands' `hit` (0x10036d42), half or half_2 `miss`, none
                     # `sit`; no poll, so absent objects stay absent (unknown 0)
                     'AztecThrone2': ((0x10036bb2,), {'topright_throne_full'},
                                      {'topright_throne_empty', 'topright_throne_half',
                                       'topright_throne_half_2', 'topright_throne_half_right'}, 0)},
               # 213's manipulated bull controls (0x10037de6: the poll for
               # Olga on the bull passed, the camera's tick and the
               # controls' `use`, bullride on its count 27 — the record's 43
               # clamped —; then the hurt step 0x10037d3b, SCENE_CONT: the
               # o_hurt_n icon, its olga_fight latch, the camera back, no
               # SHOUT)
               213: {'MechanicalBullControls': ((0x10037de6,), {'bottomleft_bullride_controls_manip'},
                                                {'bottomleft_bullride_controls'}),
                     # (the beehive's combination: tricked_presence pairs no inventory)
                     'Pinata': ((0x1003809b,), {'bottomleft_pinata_manip'}, {'bottomleft_pinata'})}}


# the SCENE_STEPS flows that are the item's whole tricked visit — the
# station's own tricked step, its stand, SHOUT, repair and records — read as
# code_stays_tricked reads a lap's (209's fire fakir: the fuelled groove's
# `burn`, SHOUT 0, the repair; 213's pinata: the beehive's `use`, SHOUT 1)
TRICKED_SCENE = {202: ('Rake',), 205: ('Chef',), 208: ('AngryElephant', 'ElectricTap', 'Rake'),
                 209: ('FireFakir',), 211: ('LifeBoat', 'CabinPhone'),
                 213: ('Pinata', 'MechanicalBullControls')}
# the scene of a linked variant whose combination is not the union of the
# two items' (the linked loops of code_stays_tricked): 212's two rubies fill
# the throne — throne_full, the halves gone (combine.xml) — where each ruby's
# own combinations show a half and the full throne both; 207's pedal closes
# the pole the first dive has broken the awning to (combine.xml
# pool/awning_closed from pool/awning_pole), the plain awning gone
LINKED_PRESENT = {207: {'PoolBoard': ({'pool_divingboard_spring', 'pool_awning_closed'},
                                     {'pool_divingboard', 'pool_awning', 'pool_awning_pole'})},
                  # 212's whip over the opened spikes: the mobile's linked
                  # WhipStonePlate is the crowbar's game (combine.xml
                  # midright/spikes_open, trick="false"), no trick of its own
                  # to name the scene — the dagger's whip_manip with the
                  # spikes open, whose step plays the `crash` (swing_spikes)
                  212: {'Whip': ({'midright_whip_manip', 'midright_spikes_open'},
                                 {'midright_whip', 'midright_spikes'}),
                        'AztecThrone': ({'topright_throne_full'},
                                        {'topright_throne_empty', 'topright_throne_half',
                                         'topright_throne_half_2', 'topright_throne_half_right'})}}
# the flow a mobile tricked state plays that is no PC trick: {level: {item:
# ((steps), shown, hidden, remaster clip of its first part)}} — 202's laid
# rake without the weed (combine.xml pond/rake_ground, trick="false"): his
# walk-by step 0x10022589 plays the laid rake's `use` (the neighbour's
# `search`, the remaster's SearchNFH2 on the same N_Search sheet) and its
# repair, switches it back to the plain rake, no SHOUT and no record
SCENE_PLAIN = {202: {'Rake': ((0x10022589,), {'pond_rake_ground'}, {'pond_rake', 'pond_rake_ground_weed'},
                              'SearchNFH2')}}
# two mobile stations one PC step plays in one visit, no LinkedItemTrick of
# the mobile's between them: {level: {the item whose visit ends the step
# (partner, step)}} — 203's toilet (0x10033e20): the chili paper's
# `shit_chili` and the rice chute's `flush_rice` in one step, SHOUT 2, where
# each alone ends on SHOUT 0
PAIRED_STEP = {203: {'ToiletFlush': ('ToiletPaper', 0x10033e20)}}
# the reaction a TRICKED_SCENE item's linked flow hands to: {level: {item:
# (kind, co-actor, steps)}}, TRICKED_CONT's 'fight' — 207's board over the
# closed awning: his crash into the Mother's deck chair posts her `crash`
# (behavior= on the chair's `enter`), her `fight` posts mother_fight, and
# his handler (0x10017321) picks 0x100171ee: SHOUT 1, the camera back
SCENE_LINKED_CONT = {207: {'PoolBoard': ('fight', 'mother', (0x100171ee,))}}
# ... and a TRICKED_SCENE item's own flow's (213's bull controls: the hurt
# step 0x10037d3b shows the o_hurt_n icon and waits on its olga_fight latch
# — Olga thrown off the bull runs to him and fights — then the camera back,
# no SHOUT: the stand is the controls' step, the scene held to the fight's
# reaction)
SCENE_CONT = {213: {'MechanicalBullControls': ('fight', 'olga', (0x10037d3b,))}}
# where a SCENE_STEPS flow starts when no GoTo of its own places him: {level:
# {item: the object at whose `<actor>` hotspot he stands}} — 208's tap is a
# nearobj trigger (trigger.xml: `electrify` within 15 px of the electrified
# tap's hotspot, 179 px, on the floor; the handler 0x1001e50f saves his step
# and runs 0x1001d608), which only his walk to the statue passes: from the
# elephant door it fires at 188 px, a step short of the statue's 186, and
# the flow's GoTo element to the plain tap (0x1001d71b: elephant/tap's
# hotspot, 249 px and 59 above the floor) takes the same 8 ticks along the
# floor from either
SCENE_AT = {208: {'ElectricTap': 'altar_statue'}}
# the compound-tricked scene of a station the mobile pays a second coin on
# (Item.ExtraCoinCompound, Item.cs:2398-2409: the Tortilla and the
# carnivorous plant): {level: {item: (shown, hidden)}} — combine.xml's second
# combination, which takes the first's result: 213's carnivore_bigmanip from
# carnivore_big (its `use`: carnivore_big on tick 13, carnivore_bigmanip on
# 17), tortilla_sharp_tequila from either half (tortilla_sharp on 20,
# tortilla_tequila on 30 — the tequila alone names no record)
COMPOUND_PRESENT = {213: {'PlantCarnivore': ({'topright_carnivore_bigmanip'},
                                             {'topright_carnivore', 'topright_carnivore_big'}),
                          'Tortilla': ({'bottomright_tortilla_sharp_tequila'},
                                       {'bottomright_tortilla', 'bottomright_tortilla_sharp',
                                        'bottomright_tortilla_tequila'})}}


# a station whose step plays the linked item's trick with its own not laid:
# {level: {item: the linked item}} — 212's cliff, 0x10035388: no shit on the
# ledge and the boat under it (the coin's bottomright/boat shown), so the
# cliff's `use` — the plain jump — and then the boat's `crash` (its record
# `boat` on its first tick), the water's exit, SHOUT 0 and the boat switched
# back to the rental; the mobile plays a linked flow only with both tricks
# laid (TrickItem.PlayAnimation, TrickItem.cs:804-817) and the plain visit
# here. The original's run: the arrival in 10811, the credit in 10895, the
# shout2_light from 10978, ICON throne in 11009
LINKED_ALONE = {212: {'ParrotLedge': 'BoatCoinSlot'}}


# the second trick of a station that takes two in turn — the mobile's
# SecondRequiredInventory, whose tricked set DoubleRequiredItemsBehavior swaps
# in: {level: {item: (shown, hidden)}}. 214's hatch: the carpet's flow closes
# it, the shards on the closed hatch show bottomright/hatch_closed_manip, and
# the step's IsVariant picks it — the fish shown, its `use`, `leave`, SHOUT 2
SECOND_PRESENT = {214: {'Hatch': ({'bottomright_hatch_closed_manip'},
                                  {'bottomright_hatch_open', 'bottomright_hatch_open_manip',
                                   'bottomright_hatch_closed'})}}


def _scene_step_events(n, item, linked=None, with_next=False):
    """the events of an item's SCENE_STEPS steps, run with its trick in the
    scene (tricked_presence, else the table's) — and the linked trick's,
    `linked` (shown, hidden), for the linked variant, or LINKED_PRESENT's
    scene where the level names it; an entry's fifth element 1 takes a name
    compare the walker cannot resolve as holding (run_step's `streq`: 207's
    board step asks whether the Mother is in her deck chair, the poll the
    step waits in)"""
    spec = SCENE_STEPS[n][item]
    steps, shown, hidden = spec[:3]
    unknown = spec[3] if len(spec) > 3 else 1
    streq = spec[4] if len(spec) > 4 else 0
    if shown is None:
        shown, hidden = tricked_presence(n).get(item, (set(), set()))
    if linked is not None:
        shown, hidden = set(shown) | set(linked[0]), set(hidden) | set(linked[1])
        if item in LINKED_PRESENT.get(n, {}):
            shown, hidden = LINKED_PRESENT[n][item]
    lv = Level(n)
    lv.present = (set(lv.present) - set(hidden)) | set(shown)
    ev = []
    nx = None
    for st in steps:
        evs, nx = run_step(lv, st, dict(LAP_BYTES.get(n) or {}), unknown=unknown, latch=1,
                           streq=streq)
        ev += ([('STEP',)] if ev else []) + evs
    at = SCENE_AT.get(n, {}).get(item)
    if at is not None:
        # where he stands as the flow starts (a GoTo element's walk leaves
        # from there)
        ev = [('AT', at)] + ev
    if with_next:
        # (and the scene it leaves, the step its last one hands over to)
        return ev, lv, nx
    return ev


def scene_steps(n):
    """{mobile item: PCScene} of SCENE_STEPS (_scene_span over the steps'
    events with the trick in the scene: tricked_presence, else the table's;
    a flow handing its reaction on, SCENE_CONT, holds it to that reaction)"""
    d = Data(n)
    out = {}
    for item in SCENE_STEPS.get(n, {}):
        sc = _scene_secs(_scene_span(d, _scene_step_events(n, item)))
        if sc and item in SCENE_CONT.get(n, {}):
            sc = [sc[0], 'shout'] + sc[2:]
        out[item] = sc
    return out


def _scene_plain_next(n, item):
    """the step an item's SCENE_STEPS flow hands over to with no trick in the
    scene (207's board: the dive's continuation, the bar's 0x100164ee)"""
    spec = SCENE_STEPS[n][item]
    unknown = spec[3] if len(spec) > 3 else 1
    streq = spec[4] if len(spec) > 4 else 0
    lv = Level(n)
    nx = None
    for st in spec[0]:
        _e, nx = run_step(lv, st, dict(LAP_BYTES.get(n) or {}), unknown=unknown, latch=1, streq=streq)
    return nx


def _scene_handover(n, d, item, ev, lv, nx, level, repair):
    """_handover_repair of a SCENE_STEPS flow whose SHOUT has no repair of its
    own and whose last step hands over to another than the untricked flow's
    (207's board: the spring's repair step), else None"""
    if level is None or level < 0 or repair is not None or nx is None or nx == _scene_plain_next(n, item):
        return None
    return _handover_repair(n, d, ev, lv, nx, LAP_BYTES.get(n) or {})


def scene_step_reactions(n):
    """{mobile item: (SHOUT level, repair s or None, tail s, depart, icon)} of
    the SCENE_STEPS flows that are not TRICKED_SCENE's: the reaction the flow
    plays after its tricked part (fcn.1000f977's level, -1 none; the repair
    after it, _step_parts_split; the rest before the next step, _shout_tail)
    — the SHOUT the stand-in's record laugh (PCLaugh) had stood in for; the
    repair in the step the flow hands over to where its own has none
    (_scene_handover: 207's board, the spring's), with where its walk leaves
    him and the icon over it (else None, None)"""
    d = Data(n)
    out = {}
    # (a linked partner no station visits alone: 212's second ruby, played in
    # its throne's linked variant, LINKED_PRESENT)
    partners = {mobile_linked(n).get(it) for it in LINKED_PRESENT.get(n, {})}
    for item in SCENE_STEPS.get(n, {}):
        if item in TRICKED_SCENE.get(n, ()) or item in partners:
            continue
        ev, lv, nx = _scene_step_events(n, item, with_next=True)
        _stand, level, repair, _credit = _step_parts_split(d, ev)
        if level is None:
            continue
        h = _scene_handover(n, d, item, ev, lv, nx, level, repair)
        if h is not None:
            out[item] = _Handover((level,) + h)
            out[item].icon_at = h.icon_at
            continue
        out[item] = (level, _secs(repair), _secs(_shout_tail(d, ev)), None, None)
    return out


def scene_step_fix_walks(n):
    """{mobile item: {'from', 'to', 'ticks', 'lead'}} of the SCENE_STEPS
    flows whose reaction opens with a GoTo element (_goel_walk): the walk
    its repair's seconds start with — 208's tap (from the altar's 186 px
    on the floor line up to the plain tap's 249 / 59 above, 28 ticks),
    210's hedgehog chair (back to it from where its `leave` put him, 15
    ticks); the linked variant's flow, where the linked trick's scene
    changes the DoActions, walks the same way or the item is left out"""
    d = Data(n)
    out = {}
    trick = tricked_presence(n)
    dos = lambda ev: [tuple(e[1]) for e in ev if e[0] in ('DO', 'ODO')]
    for item in SCENE_STEPS.get(n, {}):
        ev = _scene_step_events(n, item)
        w = _goel_walk(n, d, ev)
        if w is None:
            continue
        lnk = mobile_linked(n).get(item)
        if lnk in trick:
            ev2 = _scene_step_events(n, item, trick[lnk])
            if dos(ev2) != dos(ev) and _goel_walk(n, d, ev2) != w:
                continue
        out[item] = w
    return out


def nearobj_points(n):
    """{mobile item: x}: the level's nearobj triggers (trigger.xml: an
    actor's behaviour posted while he is in the object's room, on its floor
    line and less than 15 px across from the object — GameLogic.dll
    fcn.1003f573 at 0x1003f77f-0x1003f7d3, the object's position plus its
    hotspot of the actor's name, fcn.10049e01) as the PC x the test reads,
    for the SCENE_STEPS flow whose scene shows the object: 208's
    elephant/tap_electricity, `neighbor` 430 px from its -251 — 179. On the
    original he comes along the altar's floor from the elephant door at 8
    px a tick, 196 in the record of 3979 and 188 in 3980's: the trigger in
    the update of that move, 3979, the walk cut there"""
    d = Data(n)
    g = d.geom()
    out = {}
    try:
        s = canon.read('%s/nfh2/x/%s/trigger.xml' % (canon.ROOT, canon.pc_level(n)['folder']))
    except OSError:
        return out
    for am in re.finditer(r'<actor name="(\w+)">(.*?)</actor>', s, re.S):
        for tm in re.finditer(r'<trigger object="([^"]+)" position="nearobj"', am.group(2)):
            pt = g.point(tm.group(1), am.group(1), exact=True)
            if pt is None:
                continue
            for item, row in SCENE_STEPS.get(n, {}).items():
                if tm.group(1).replace('/', '_') in row[1]:
                    out[item] = pt[0]
    return out


def scene_step_stands(n):
    """{mobile item: 1 | 3}: the stand a SCENE_STEPS flow leaves him in
    where it faces along the floor — its last action's record's
    actornextanim, as code_stands reads the plain visit's (ms1 right, ms3
    left; a SHOUT or a GoTo element after that action makes the stand
    theirs: left out). A walk that way from the floor line starts with the
    gait's `start` px: 202's weeded rake, whose `repair` (uselow0, ms1) is
    the flow's last action — on the original he leaves the rake's 1170 for
    the sea with 16 px in the first tick, 4190, and is there in 20"""
    d = Data(n)
    out = {}
    for item in SCENE_STEPS.get(n, {}):
        try:
            ev = _scene_step_events(n, item)
        except Exception:
            continue
        a = None
        for e in ev:
            if e[0] == 'DO' and len(e[1]) >= 2 and not str(e[1][0]).startswith('$'):
                rec = d._record(d.real.get(e[1][0], e[1][0]), e[1][1], 'neighbor')
                a = (rec[1].get('actornextanim') or '') if rec else ''
            elif e[0] in ('SHOUT', 'GOEL', 'GO', 'ODO', 'WAITEVENT', 'PLACE'):
                a = None
        if a in ('ms1', 'ms3'):
            out[item] = int(a[2])
    return out


def scene_step_leads(n):
    """{mobile item: ticks}: from the next icon to the first move after a
    SCENE_STEPS flow whose next steps pass under that icon — a step that
    sets the icon the walking step sets again and builds nothing is a tick
    of its own before that step's (202's mat with the crab: the rake's
    step, ICON goswim and no rake laid, then the swim step's — the repair
    done in 4076, ICON goswim in 4076 and 4077, the first move in 4078;
    the plain visit's PCIconLead counts the same two). A flow of a trick's
    own step (TRICKED_SCENE) that names no next step runs that step again,
    its trick switched back, and the step then passes the same way (202's
    weeded rake on the original: the repair done in 4188, ICON goswim there
    by the rake's step and in 4189 by the swim's, the first move in 4190).
    Flows with no such step are left out"""
    out = {}
    stepset = {r[1] for r in lap_steps(n)[0]}
    for item in SCENE_STEPS.get(n, {}):
        try:
            _ev, _lv, nx = _scene_step_events(n, item, with_next=True)
        except Exception:
            continue
        if item in TRICKED_SCENE.get(n, ()):
            if nx is not None:
                continue
            nx = SCENE_STEPS[n][item][0][0]
        # (the steps after it in the lap's own state: nothing else laid)
        lv = Level(n)
        for hid, shown in LAP_PRESENT.get(n, ()):
            lv.present.discard(hid); lv.present.add(shown)
        icons, k = [], 0
        while nx and k < 4:
            ev2, nx2 = run_step(lv, nx, dict(LAP_BYTES.get(n) or {}))
            ic = [e[1][0] for e in ev2 if e[0] == 'IC' and e[1]]
            if any(e[0] in ('GO', 'DO', 'ODO', 'WAITEVENT', 'SHOUT', 'GOEL') for e in ev2):
                if icons and ic and all(i == ic[-1] for i in icons):
                    out[item] = len(icons) + 1
                break
            if not ic:
                break
            icons.append(ic[-1])
            nx = nx2; k += 1
    return out


def scene_step_linked_reactions(n):
    """{mobile item: (SHOUT level, repair s or None, tail s, scene, hit,
    depart, icon)} of the SCENE_STEPS flows scene_step_reactions reads, run
    with the mobile linked trick's scene too where that changes their
    DoActions (210's hedgehog chair over the damaged pole: the chair's
    `electrify` between its `enter` and `leave`, SHOUT 1, 0x1001964b's
    PRESENT pole_damaged); where the flow hands its reaction on
    (SCENE_LINKED_CONT: 207's board over the closed awning) the co-actor's
    `fight` — hit {actor: seconds} — and the SHOUT of the step his handler
    picks for it; the repair in the step it hands over to after that
    (_scene_handover: 207's spring, 0x1001683b)"""
    d = Data(n)
    out = {}
    trick = tricked_presence(n)
    dos = lambda ev: [tuple(e[1]) for e in ev if e[0] in ('DO', 'ODO')]
    for item in scene_step_reactions(n):
        lnk = mobile_linked(n).get(item)
        if lnk not in trick:
            continue
        ev1 = _scene_step_events(n, item)
        ev2, lv2, nx = _scene_step_events(n, item, trick[lnk], with_next=True)
        if dos(ev2) == dos(ev1):
            continue
        hit = None
        cont = SCENE_LINKED_CONT.get(n, {}).get(item)
        if cont is not None:
            kind, actor, steps = cont
            lvc = Level(n)
            for stp in steps:
                evs, nx = run_step(lvc, stp, dict(LAP_BYTES.get(n) or {}), unknown=1, streq=1)
                ev2 = ev2 + [('STEP',)] + evs
            if kind == 'fight':
                ft = d.action_ticks('neighbor', 'fight', actor=actor)
                hit = {actor: _secs(ft)}
        _stand, level, repair, _credit = _step_parts_split(d, ev2)
        if level is None:
            continue
        h = _scene_handover(n, d, item, ev2, lv2, nx, level, repair)
        rep, tail, dep, icon = h if h is not None else (_secs(repair), _secs(_shout_tail(d, ev2)), None, None)
        out[item] = (level, rep, tail, _scene_secs(_scene_span(d, ev2)), hit, dep, icon)
    return out


def paired_reactions(n):
    """{mobile item: {partner: {shout, repair, tail[, tricked, credit,
    jingles]}}} of PAIRED_STEP: the step run with both stations' tricks in
    the scene (tricked_presence) — the reaction that ends the partnered
    visit, and the item's own share of the step there: its stand from the
    partner's stand's end to the SHOUT and its record's and jingles' seconds
    into it (the item's own tricked flow counts the step's start and the
    elements before its action again — 203's toilet with the chili paper
    and the rice: the flush's flush_rice starts a tick after the chili's
    stand, its record 20 ticks into it, the SHOUT 66; alone 5, 24 and 70)"""
    d = Data(n)
    out = {}
    trick = tricked_presence(n)
    alone = code_stays_tricked(n) if PAIRED_STEP.get(n) else {}
    for item, (partner, step) in PAIRED_STEP.get(n, {}).items():
        lv = Level(n)
        for it in (item, partner):
            sh, hd = trick.get(it, (set(), set()))
            lv.present = (set(lv.present) - set(hd)) | set(sh)
        ev, _nx = run_step(lv, step, dict(LAP_BYTES.get(n) or {}), unknown=1, latch=1)
        stand, level, repair, _c = _step_parts_split(d, ev)
        if level is None:
            continue
        out[item] = {partner: {'shout': level, 'repair': _secs(repair), 'tail': _secs(_shout_tail(d, ev))}}
        before = (alone.get(partner) or {}).get('tricked')
        recs = _step_records(d, ev)
        jing = _step_jingles(d, ev)
        if before is not None and stand is not None and len(recs) >= 2:
            b = int(round(before * 12))
            out[item][partner].update({'tricked': _secs(stand - b), 'credit': _secs(recs[1][1] - b),
                                       'jingles': [_secs(t - b) for t in jing if t > b]})
    return out


# a trick the PC plays only once another thing of the scene is in Woody's
# pockets: {level: {mobile item: (the mobile item to be taken, the station's
# steps, the scene with the trick laid and that item still in its place —
# shown, hidden)}} — 205's chef: his step 0x10024929 takes the chef that is in
# the scene, shop/chef or shop/chef_blind (0x10024979-0x100249a0), and the
# chef's own script makes him blind when his count ends on glasses that are
# gone (0x10023902: shop/glasses not present -> shop/chef hidden, shop/
# chef_blind shown, `search`); with the tube in the basket the seeing chef
# takes it out — `take_tyre`, the tube's hide (Ef82b shop/tube), `cut_eel`,
# `eat_eel`: no SHOUT, no record, the basket free for another tube. The
# original's run with the tube alone (armnoglass): the eel's stay 111 ticks
# to ICON rockets, no credit
KEPT_ARMS = {205: {'Chef': ('Glasses', (0x10024929,), {'shop_chef', 'shop_tube'},
                            {'shop_chef_blind', 'shop_eelbasket'})}}


# a station's other arm once Woody has taken something out of its scene for
# good: {level: {mobile item: (the mobile item taken, shown, hidden)}} —
# 206's Fifi: her take step, 0x1002e63c, takes the object in the scene,
# topleft/fifi (the basket with its used blanket: the blanket's `empty`,
# then the `take`, 17 ticks) or topleft/fifialone (the `take`, 14), and her
# put step, 0x1002cc8f, asks whether the blanket is still there
# (isObjectPresent topleft/fleablanket: the put and the blanket's `ms`, or
# fifialone's `put`, 15). The original's run with the blanket taken in the
# first lap (1428): the first take 17 ticks to ICON shoot_teddy, the puts 15
# to ICON dynamitefish, the later takes 14
TAKEN_ARMS = {206: {'DogFifi': ('FleaBlanket', {'topleft_fifialone'},
                                {'topleft_fifi', 'topleft_usedblanket', 'topleft_fleablanket'})}}


def code_stays_taken(n):
    """{mobile item: (the item taken, seconds or a list per visit)} of
    TAKEN_ARMS: each of the station's lap visits' steps run in the arm's
    scene — its flow's ticks and the walk's after it, as a lap stay's
    (code_stays); an arm with a part of unknown length is left out"""
    d, g = Data(n), Geometry(n)
    lap, pairs = _paired_parts(n)
    out = {}
    for item, (taken, shown, hidden) in TAKEN_ARMS.get(n, {}).items():
        if item not in pairs:
            continue
        many, visits = pairs[item]
        secs = []
        for v in visits:
            if v is None:
                secs = None
                break
            t = 0
            for i in sorted(set(i for i, _j, _p in v)):
                lv = Level(n)
                lv.present = (set(lv.present) - set(hidden)) | set(shown)
                ev, _nx = run_step(lv, lap[i][1], dict(LAP_BYTES.get(n) or {}))
                fl = _flow(d, ev)
                if any(kind == 'unknown' for _t, kind, _x in fl):
                    t = None
                    break
                t += fl[-1][0]
            w = _visit_walks(n, d, g, lap, v) if t is not None else None
            if t is None or w is None:
                secs = None
                break
            # (the flow ends on the tick the next step runs in; the stay
            # lasts to that step's walk's first move, a tick on)
            secs.append(_secs(t + w + 1))
        if secs:
            out[item] = (taken, secs if many else secs[0])
    return out


# a station's visits while its own trick is still in the scene — laid, or
# played by another station's flow and not yet put right: {level: (mobile
# items)} — 206's harpoon: the pad's shot plays the rubber's flow, and the put
# step after it, 0x1002d578, takes the manipulated harpoon, switches the
# plain one back in and puts — the switch's tick over the put's (the
# original's lap with the rubber: 7 ticks to ICON fifi for the lap's 6)
LAID_ARMS = {206: ('Harpoon',)}


def code_stays_laid(n):
    """{mobile item: seconds per visit, None where the visit is the lap's
    own} of LAID_ARMS: each lap visit's steps run with the item's trick in
    the scene (tricked_presence), as code_stays_taken; a visit whose step
    shouts is the trick's own flow and stays the lap's"""
    d, g = Data(n), Geometry(n)
    lap, pairs = _paired_parts(n)
    trick = tricked_presence(n)
    plain = code_stays(n)
    out = {}
    for item in LAID_ARMS.get(n, ()):
        if item not in pairs or item not in trick:
            continue
        shown, hidden = trick[item]
        many, visits = pairs[item]
        base = plain.get(item)
        secs = []
        for k, v in enumerate(visits):
            t = 0
            for i in sorted(set(i for i, _j, _p in v or [])):
                lv = Level(n)
                lv.present = (set(lv.present) - set(hidden)) | set(shown)
                ev, _nx = run_step(lv, lap[i][1], dict(LAP_BYTES.get(n) or {}))
                fl = _flow(d, ev)
                if any(kind in ('unknown', 'shout') for _t, kind, _x in fl):
                    t = None
                    break
                t += fl[-1][0]
            w = _visit_walks(n, d, g, lap, v) if (v and t is not None) else None
            sv = _secs(t + w + 1) if (t is not None and w is not None) else None
            b = (base[k] if isinstance(base, list) else base) if base is not None else None
            secs.append(sv if (sv is not None and sv != b) else None)
        if any(x is not None for x in secs):
            out[item] = secs if many else secs[0]
    return out


# a tricked station's linked flow in its other arm while another item of
# Woody's stands primed: {level: {mobile item: (the primed mobile item, the
# scene of the arm — shown, hidden —, the station's step)}} — 210's basket
# with the pool drained: the step 0x1001aecc picks pool/pool_empty beside the
# oiled board and the bone's basket (its three IsVariants) and plays the
# board's `fall_empty` — its records fifi_bone, fall_water and fall_empty —,
# the empty pool's enter and leave, SHOUT 2; then 0x1001ad44 walks him back
# to the basket for `take_bone` and the switch, and the lap's take step
# follows. The original's run: the arrival in 4341, the credits in 4387,
# 4405 and 4410, the SHOUT in 4499, the way back from 4588, `take_bone`
# from 4634, the take from 4653, ICON turban in 4666
PRIMED_FLOWS = {210: {'DogBasket': ('Pool', {'pool_fifi_bone', 'pool_divingboard_oil', 'pool_pool_empty'},
                                     {'pool_fifi_sleep', 'pool_divingboard', 'pool_pool'}, 0x1001aecc)}}


def primed_flows(n):
    """{mobile item: (the primed item, {'linked': the stand to the SHOUT,
    'shout': its level, 'records': [(name, seconds)], 'tail': the rest of
    the SHOUT's step, the walk back and the tick its step runs again in,
    'tail_walk': that walk — {'from': [x, px], 'to': [x, px], 'ticks'} in
    its room, None without one —,
    'prime': the steps from there to the next station's — their flows'
    ticks and the walk's tick})} of PRIMED_FLOWS; an arm with a part of
    unknown length is left out"""
    d = Data(n)
    g = d.geom()
    lap, _pairs = _paired_parts(n)
    stepset = {r[1] for r in lap}
    out = {}
    for item, (primed, shown, hidden, step) in PRIMED_FLOWS.get(n, {}).items():
        lv = Level(n)
        lv.present = (set(lv.present) - set(hidden)) | set(shown)
        by = dict(LAP_BYTES.get(n) or {})
        ev, nx = run_step(lv, step, by, unknown=0, latch=1)
        fl = _flow(d, ev)
        sh = next(((t, x) for t, kind, x in fl if kind == 'shout'), None)
        if sh is None or any(kind == 'unknown' for _t, kind, _x in fl):
            continue
        # where the flow leaves him: the last hideout's leave place, else
        # the station's hotspot
        left = [e[1][0] for e in ev if e[0] == 'E6c2e' and e[1] and not str(e[1][0]).startswith('$')]
        pos = None
        if left:
            obj = d.real.get(left[-1], left[-1])
            q = _leave_place(g, d, obj) or g.point(obj, 'neighbor')
            pos = (g.room_of(obj), q[0], q[1]) if q is not None else None
        tail = fl[-1][0] - sh[0]
        prime = 0
        k = 0
        first = True
        tail_walk = None
        while nx and k < 4:
            ev2, nx2 = run_step(lv, nx, by, unknown=0, latch=1)
            fl2 = _flow(d, ev2)
            if any(kind in ('unknown', 'shout') for _t, kind, _x in fl2):
                prime = None
                break
            tgt = _lap_target(ev2)
            wk = walk_span(g, pos, d.real.get(tgt, tgt), data=d) if (pos is not None and tgt) else (0, pos)
            if first:
                # (the walk back comes after the SHOUT's step: its moves and
                # the tick the step runs again in — `tail_walk`, from where
                # the flow left him to the step's target, both against
                # their room's floor line)
                tail += (wk[0] + 1) if wk[0] else 0
                if wk[0] and wk[1] is not None and wk[1][0] == pos[0]:
                    fy = g.floor(pos[0])
                    tail_walk = {'from': [pos[1], pos[2] - fy], 'to': [wk[1][1], wk[1][2] - fy],
                                 'ticks': wk[0]}
                first = False
            elif wk[0]:
                prime += wk[0] + 1
            pos = wk[1] if wk[1] is not None else pos
            prime += fl2[-1][0]
            k += 1
            if nx in stepset:
                break                     # (the lap's own step: the visit's last)
            nx = nx2
        if prime is None:
            continue
        out[item] = (primed, {'linked': _secs(sh[0]), 'shout': sh[1],
                              'records': [(nm, _secs(t)) for nm, t in _step_records(d, ev)],
                              'tail': _secs(tail), 'prime': _secs(prime + 1), 'tail_walk': tail_walk})
    return out


def code_stays_kept(n):
    """{mobile item: {'item': the item to be taken first, 'PCUseSeconds': the
    stay, 'PCScene': its scene}} of KEPT_ARMS: the station's steps run in
    the arm's scene, their flow's ticks and the tick of the walk after it as
    a lap stay's (code_stays); an arm with a SHOUT or a part of unknown
    length is left out. The arm's list is a wrapped one as the trick's is
    (_scene_span: 205's seeing chef — the camera from the list's first
    element to the stand's end, flags 6; on the original Woody stands
    paused from 3550 to 3658, the chef reached in 3548 and left in 3659)"""
    d = Data(n)
    out = {}
    for item, (needs, steps, shown, hidden) in KEPT_ARMS.get(n, {}).items():
        lv = Level(n)
        lv.present = (set(lv.present) - set(hidden)) | set(shown)
        ev = []
        for st in steps:
            evs, _nx = run_step(lv, st, dict(LAP_BYTES.get(n) or {}), unknown=0, latch=1)
            ev += ([('STEP',)] if ev else []) + evs
        fl = _flow(d, ev)
        if any(kind in ('shout', 'unknown') for _t, kind, _x in fl):
            continue
        out[item] = {'item': needs, 'PCUseSeconds': _secs(fl[-1][0] + 1)}
        sp = _scene_span(d, ev)
        if sp is not None and sp[1] == 'use':
            # (the stay is a lap's, its seconds the flow's and the walk's
            # tick after it: the wrapper's end is its own tick of them, not
            # the stand's)
            off = [t for t, k, x in fl if k == 'instant' and x.lstrip('O') in SCENE_OFF]
            if off:
                fl0 = sp.flags
                sp = _Span((sp[0], off[-1]))
                sp.flags = fl0
        sc = _scene_secs(sp)
        if sc:
            out[item]['PCScene'] = sc
    return out


def scene_plain(n):
    """{mobile item: {stand, clip, repair, tail}} of SCENE_PLAIN: the plain
    flow's stand up to its repair (the step's own ticks and the first part,
    at the clip's pace), the repair and what follows it (the switch back)"""
    d = Data(n)
    out = {}
    for item, (steps, shown, hidden, clip) in SCENE_PLAIN.get(n, {}).items():
        lv = Level(n)
        lv.present = (set(lv.present) - set(hidden)) | set(shown)
        ev = []
        for st in steps:
            evs, _nx = run_step(lv, st, dict(LAP_BYTES.get(n) or {}), unknown=0, latch=1)
            ev += ([('STEP',)] if ev else []) + evs
        fl = _flow(d, ev)
        parts = [(t, x) for t, kind, x in fl if kind == 'part']
        rep = next(((t, x) for t, x in parts if x[1] == 'repair'), None)
        if not parts or rep is None:
            continue
        end = fl[-1][0]
        out[item] = {'stand': _secs(rep[0]), 'clip': clip,
                     'repair': _secs(rep[1][2]) if rep[1][2] is not None else None,
                     'tail': _secs(end - rep[0] - (rep[1][2] or 0))}
    return out


def _repair_walk(n, d, ev):
    """(ticks, (x, px) | None): the walk a tricked flow makes to its repair —
    from the station its last GoTo before the repair's took him to (the
    object of the first action after that GoTo), or from where a hideout's
    `leave` after it put him (_station_parts: its `<actor>_out`, the
    translations of the actions after it), to the repaired object's
    `neighbor` hotspot (walk_span), and where it leaves him (the hotspot's x
    and height against the room's floor); (0, None) when the repair is where
    he stands or neither placed him before it (211's sign after the women's
    wc, from its `beat` hotspot: 30 ticks; 203's generator after the stage; 212's bench: out of it at
    643 px, 64 above the floor, and back to its 568 — down to the floor, 75
    px along it and up, 54 ticks)"""
    pos, go, target = None, False, None
    ctx, left = {'actor': 'neighbor'}, None
    for e in ev or []:
        if e[0] == 'GO':
            go = True
            continue
        if e[0] == 'DO' and e[1]:
            names = [x for x in e[1] if not str(x).startswith('$')]
            if len(names) >= 2 and names[1] == 'repair':
                target = names[0]
                break
            if go and names and names[0] != 'neighbor':
                pos, go, left = names[0], False, None
        if e[0] == 'GOEL' and pos is not None and left is None and not ctx.get('pos'):
            # (a GoTo element moves him from the station the step's GoTo
            # took him to: 211's rush, from the wc out to its `beat`
            # hotspot — the walk to the sign starts there)
            g0 = d.geom()
            a0 = d.real.get(pos, pos)
            p0 = g0.point(a0)
            ctx['pos'] = (g0.room_of(a0), p0[0], p0[1]) if p0 is not None else None
        _station_parts(d, [e], ctx)
        if e[0] == 'E6c2e':
            # the leave places him (the GoTo before it took him to the
            # hideout it leaves)
            left, go = ctx.get('pos'), False
        elif e[0] == 'GOEL' and ctx.get('pos'):
            left, go = ctx.get('pos'), False
        elif left is not None and e[0] == 'DO':
            left = ctx.get('pos')
    if target is None or (pos is None and left is None):
        return 0, None
    g = Geometry(n)
    b = d.real.get(target, target)
    q = g.point(b)
    if left is not None:
        frm = left
    else:
        a = d.real.get(pos, pos)
        p = g.point(a)
        if a == b or p is None:
            return 0, None
        frm = (g.room_of(a), p[0], p[1])
    if q is None:
        return 0, None
    t, _pos = walk_span(g, frm, b, data=d)
    if not t:
        return 0, None
    return t, (q[0], q[1] - g.floor(g.room_of(b)))


class _Handover(tuple):
    """a _handover_repair with the second into the repair its step runs at
    (`icon_at`: the step's icon from there — the SHOUT's step's own elements
    after it come first, 203's stage: the wrapper's end and the image's
    hide, the generator step's null icon two ticks after the shout)"""
    icon_at = None


def _handover_repair(n, d, ev, lv, nx, by):
    """(repair s, tail s, depart, icon) | None: the repair in the step a
    tricked flow `ev` hands over to off the lap, `nx` (run on `lv`, the
    scene the flow left) — its walk to the repaired object and the `repair`
    on the flow's clock from the SHOUT (the SHOUT's step's own elements
    after it, the next step's start, the repair and the instants after it),
    the tail after it (_shout_tail), where the walk leaves him
    (_repair_walk) and the icon the step sets on its first run, over its
    walk and repair (fcn.100422a5; '' a null one, the bubble hidden) — 203's
    generator after the stage's crash, 0x100343a5 (E03 127.0-132.0 s: no
    bubble); 207's spring board after the dive, 0x1001665a, and after the
    Mother's fight, 0x1001683b (E07 130.5-136.3 s: the board's icon over the
    walk back to it and the spring's `repair`); None where that step has no
    repair"""
    evr, _nr = run_step(lv, nx, dict(by))
    _s, _l, crep, _c = _step_parts_split(d, ev + [('STEP',)] + evr)
    if crep is None or not any(e2[0] == 'DO' and len(e2[1]) > 1 and e2[1][1] == 'repair' for e2 in evr):
        return None
    if _nr is None:
        # the step pushed its list and set no next one: it runs again when
        # the list is through, on the scene the list left — and where that
        # run plays nothing and names the next step, it is a tick of its
        # own before that step's (212's bench, 0x10035fdf: the repair and
        # the switch back, then the variant test fails and the bull's step
        # is set, 0x10036112 — on the original the repair's stand from
        # 10293, the bull's ICON in 10294)
        ev3, nr3 = run_step(lv, nx, dict(by))
        if nr3 is not None and not any(e3[0].lstrip('O') in ('DO', 'GO', 'SHOUT', 'SET', 'WAITEVENT')
                                       for e3 in ev3):
            crep += 1
    wk, dep = _repair_walk(n, d, ev + evr)
    ics = [x[1] for x in evr if x[0] == 'IC']
    icon = (ics[0][0] if ics[0] else '') if ics else None
    out = _Handover((round((crep + wk) / 12.0, 6), _secs(_shout_tail(d, ev + [('STEP',)] + evr)), dep, icon))
    # the tick the handed-over step runs at, from the SHOUT: the first
    # 'step' row after it on the flow's clock
    fl = _flow(d, ev + [('STEP',)] + evr)
    ks = next((i for i, r in enumerate(fl) if r[1] == 'shout'), None)
    if ks is not None:
        st = next((r[0] for r in fl[ks + 1:] if r[1] == 'step'), None)
        if st is not None:
            out.icon_at = _secs(st - fl[ks][0])
    return out


def _goel_depart(n, d, ev):
    """(x, px) | None: where a GoTo element before a flow's repair leaves
    him — the element's object's hotspot (its named one, else the actor's)
    and its height against the room's floor — whose walk the flow's repair
    has on its clock (_flow; 208's tap: back up to the plain tap, 249 px and
    59 above the floor; 210's chair: back into it after its `leave`), his
    next walk from there; None without one"""
    goel = None
    for e in ev or []:
        if e[0] == 'GOEL':
            names = [x for x in e[1] if not str(x).startswith('$')]
            goel = names or None
        elif e[0] == 'DO' and e[1]:
            names = [x for x in e[1] if not str(x).startswith('$')]
            if len(names) >= 2 and names[1] == 'repair':
                break
    else:
        return None
    if goel is None:
        return None
    g = Geometry(n)
    obj = d.real.get(goel[0], goel[0])
    q = g.point(obj, goel[1], exact=True) if len(goel) > 1 else g.point(obj)
    if q is None or g.room_of(obj) not in g.rooms:
        return None
    return (q[0], q[1] - g.floor(g.room_of(obj)))


def _goel_walk(n, d, ev, actor='neighbor'):
    """{'from': [x, px], 'to': [x, px], 'ticks', 'lead'} | None: the GoTo
    element a flow's reaction plays between its SHOUT and its repair — the
    walk from where the flow left him (its last hideout leave's place, a
    step's placement, the GoTo's station: _station_parts' position) to the
    element's object's hotspot, both against their room's floor line, the
    movement's ticks (walk_span) and the ticks from the SHOUT's end to its
    first move: the list's elements between the two, a tick each
    (TICK_ELEMENTS), and none for the GoTo itself — the element is pushed
    with a first run (the sequence's update 0x1000ad52, fcn.10049246) and
    steps in it. 210's hedgehog chair: out of it at 162 px, 15 above the
    floor, and back to its 209 / 10 above — 15 ticks, the original's
    5829-5843 right behind the shout's 5803-5829, the `repair`'s uselow from
    5845. 208's tap has its SET between the SHOUT and the GoTo: the shout's
    3998-4024, ms2 in 4025 and the walk in 4025-4052, 28 ticks. None without
    one, or where its start is not placed or in another room"""
    g = d.geom()
    ctx = {'actor': actor}
    shout = False
    lead = 0
    for e in ev or []:
        if e[0] == 'SHOUT':
            shout = True
            lead = 0
            continue
        if shout and e[0].lstrip('O') in TICK_ELEMENTS:
            lead += 1
        if e[0] in ('GO', 'AT'):
            # (as _flow places him: the step's GoTo leaves him at the
            # object's hotspot)
            obj = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
            q = g.point(obj, actor) if obj else None
            ctx['pos'] = (g.room_of(obj), q[0], q[1]) if q is not None else None
            continue
        if e[0] == 'DO' and shout:
            return None                   # (an action first: no walk opens the reaction)
        frm = ctx.get('pos')
        parts = _station_parts(d, [e], ctx)
        if e[0] == 'GOEL' and shout:
            to = ctx.get('pos')
            t = parts[0][2] if parts else None
            if not frm or not to or not t or frm[0] != to[0] or frm[0] not in g.rooms:
                return None
            fy = g.floor(frm[0])
            return {'from': [frm[1], frm[2] - fy], 'to': [to[1], to[2] - fy], 'ticks': t, 'lead': lead}
    return None


def _place_depart(n, d, ev):
    """(x, px) | None: where a flow leaves him whose step sets his place
    itself (PLACE: 211's boat — the ladder's `neighbor` hotspot, 58 px and
    63 under the floor line, the `climb` after it with no translation), his
    next walk from there; None without one"""
    if not any(e[0] == 'PLACE' for e in ev or []):
        return None
    ctx = {}
    _station_parts(d, ev, ctx)
    pos = ctx.get('pos')
    g = Geometry(n)
    if not pos or pos[0] not in g.rooms:
        return None
    return (pos[1], pos[2] - g.floor(pos[0]))


def _waits_on(d, e, who='neighbor'):
    """another actor's job (ODO) whose record posts `who` a behaviour — the
    step after it waits for it (204's gong: the Elvis's `use`)"""
    if e[0] != 'ODO':
        return False
    names = [x for x in e[1] if not str(x).startswith('$')]
    r = d._record(names[0], names[1], who) if len(names) >= 2 else None
    return bool(r is not None and r[1].get('behavior') and r[1].get('behavioractor') == who)


def _waited(d, ev, who='neighbor'):
    """the indices of the other actor's elements the flow's actor waits
    through: those of a step (up to a STEP mark or a GO) up to a job of
    that actor's he waits for (_waits_on) — 204's Elvis's camera before
    his `use`, a tick of the wait"""
    out, run = set(), []
    for i, e in enumerate(ev or []):
        if e[0] in ('STEP', 'GO'):
            run = []
            continue
        if e[0].startswith('O'):
            run.append(i)
            if _waits_on(d, e, who):
                out.update(run)
                run = []
    return out


def _is_instant(e):
    """an element the sequence finishes on its first update: a tick
    (step_ticks) — a composite's child none of its own (run_step's
    'child')"""
    if len(e) > 3 and e[3] == 'child':
        return False
    return e[0] in TICK_ELEMENTS or (e[0] == 'E2f40' and len(e) > 3 and e[3] == 'instant')


def _flow(d, ev, own=None, walked=True, actor='neighbor'):
    """a flow's events on the actor's own clock: [(tick, kind, payload)] —
    'part' (object, action, ticks) at the tick it starts, 'shout' its level
    at its tick, 'step' at each step's run after the first — counted from
    the tick the flow's first step runs in (the arrival's, where the visit
    walked to it). The queue's runner (fcn.100492a8) and the sequence
    (vtable 0x100ab6c0, update 0x1000ad52) as the originals' runs show them
    tick for tick (2026-10-18, the thirteen levels' arm runs):

    - a step pushes its sequence without a first run (fcn.10049216): its
      first element in the tick after the step's — in the step's own where
      it is pushed with one (fcn.10049246, ('PUSHNOW',): 205's rockets);
      a step that walks runs again in its GoTo's done tick, the tick after
      the last move, and its first element is the tick after that (2 with
      the step's own run, the walk between them the caller's);
    - the wrapper fcn.1000f5c9 (SET) puts a start before the list built so
      far and an end after it: the start is the list's first element, a
      tick (Woody's pause flag in the tick after the arrival's, the first
      action's animation the tick after that — 203's stage, 205's sand
      lion, 209's fakir); the end is the instant at the wrapper's place;
    - the sequence's update pushes its next element with a first run and
      returns 0 — one element a tick: an instant element takes its tick; a
      part's job is done the Loader's time + 2 ticks after its first update
      (the tick its next animations are set in) and the runner, going on
      past the done job, has the sequence push the next element in that
      tick — a part is its ticks, the element after it starts where it ends
      (207's elephant: lookaround 2, spit_1 46, the bucket's hide 131,
      spit_2 132);
    - with no element left the sequence is done on that update and the
      runner goes on to the script's job, which runs the next step in the
      same tick: the tick after an instant's, the done tick of a part (203's
      melons: the `use` from 784, its ms0 and ICON bike in 828; 205's
      rockets: the SHOUT's ms2 and the wrapper's end in 3956, the sand
      lion's ICON in 3957).

    A step starts at a ('STEP',) mark or at a GO after the step's first
    element (fcn.1000e3e0 runs before the step builds its sequence).
    `own(object, action)` keeps a station's own parts where the step is
    shared with another mobile station (212's cliff: the ledge's `enter` is
    the pre-ledge's); `actor` whose records time the parts (213's Olga out
    of the tricked boat). Until 2026-10-18 a walked first step took 2 and
    the wrapper's start none — the same ticks for a wrapped step, one late
    for a step with the camera element of its own (fcn.1000f51a: 211's
    sweets, 214's bouquet)"""
    out = []
    t = 0
    first, started, go, elems = True, False, False, 0
    k0 = 0                    # the first row of the step under way
    wrapped = False           # the step under way has its wrapper's start
    lead = False              # the flow's first step opens with another station's part
    ctx = {'actor': actor}
    waited = _waited(d, ev, actor)

    def shift(n):
        for i in range(k0, len(out)):
            out[i] = (out[i][0] + n,) + tuple(out[i][1:])

    for ie, e in enumerate(ev or []):
        if e[0] == 'STEP' or (e[0] == 'GO' and elems):
            if elems:
                first = False
            started, go, elems = False, False, 0
            if e[0] == 'STEP':
                continue
        if e[0] in ('GO', 'AT'):
            # the step's GoTo leaves him at the object's `<actor>` hotspot
            # (fcn.1000e3e0): where a GoTo element of the flow walks from —
            # and a flow that starts where he stands (SCENE_AT) there
            g = d.geom()
            obj = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
            q = g.point(obj, actor) if obj else None
            new = (g.room_of(obj), q[0], q[1]) if q is not None else None
            if e[0] == 'GO':
                # (a GoTo that finds him on the hotspot pushes nothing and
                # the step builds its list in that run: 213's cement tub —
                # the repair's step in 3174 on the original, its `repair`
                # from 3175; 210's take of the fallen Fifi, 5424 and 5425)
                go = not (new is not None and ctx.get('pos') == new)
            ctx['pos'] = new
            continue
        if e[0] == 'PUSHNOW':
            if started:
                shift(-1); t -= 1
            continue
        instant = _is_instant(e) or (ie in waited and e[0][1:] in TICK_ELEMENTS)
        parts = [] if (instant or e[0] == 'SHOUT') else _station_parts(d, [e], ctx)
        if not (instant or e[0] == 'SHOUT' or parts):
            continue
        if not started:
            if not first:
                out.append((t, 'step', go))
            t += 2 if (go and not first) else 1
            started, wrapped = True, False
            k0 = len(out)
        elems += 1
        if e[0] == 'SET' and not wrapped:
            # the wrapper's start, before the list built so far
            wrapped = True
            shift(1); t += 1
        if e[0] == 'SHOUT':
            imms = e[2] if len(e) > 2 else []
            # the level is the SHOUT's last parameter (fcn.1000f977's
            # arg_14h, its first push: a constant or the zeroed ebx — 201's
            # buffet pushes ebx, 0); a register the walker does not follow
            # leaves it unknown (None)
            out.append((t, 'shout', imms[0] if imms else None))
            continue
        if instant:
            out.append((t, 'instant', e[0]))
            t += 1
            continue
        for o, a, jt in parts:
            if a in ('-', '?') and jt is None:
                continue
            if own is not None and a not in ('-', '?') and not own(o, a):
                if first and not out and not lead:
                    # the step opens with another station's part: its start
                    # tick is that station's (209's shoe take: the curtain's
                    # leave first, the Taj Mahal's clip with the step's tick —
                    # the burn a tick after it on the wrapped flow, the
                    # original's credit 31 ticks after the step's run: the
                    # leave's 12, the wrapper's start, the burn's 17 + 1)
                    lead = True
                    t -= 1
                elif not lead and getattr(own, 'over', None) is not None:
                    # ... and one that comes after the flow's first elements
                    # is still that station's whole stay on the port, the
                    # lap's share of the step's ticks with it: those are off
                    # this flow's clock (212's cliff — the pre-ledge stays
                    # 33 ticks for the `enter`'s 25, the wrapper's start and
                    # the parrot's instants before it: the boat's crash is
                    # credited 84 ticks after the arrival on the original,
                    # 51 into the ledge's own stand)
                    lead = True
                    t -= own.over(o, a)
                continue
            out.append((t, 'part', (o, a, jt)))
            if jt is None:
                out.append((t, 'unknown', (o, a)))   # the clock stops being known
                continue
            t += jt
    return out + [(t, 'end', None)]


# a trick record pays — and its jingle plays — on the tick its `time` equals
# the action's count as fcn.1000140b reads it, before the tick's increment:
# the tick after the part's start plus the time (the thirteen arm runs: 203's
# stage, crash from 79 with time 8, the credit in 88; 204's vase, from 2,
# 12 and 50, in 15 and 53; 205's rope, from 1, 28, in 30)
RECORD_LAG = 1


def _step_parts_split(d, ev, own=None, walked=True):
    """a tricked flow cut at its SHOUT (fcn.1000f977 / fcn.1000fede): (the
    ticks before it — the tricked stand, from the arrival —, the SHOUT's
    level, -1 when the flow has no SHOUT, None when its level is no
    constant the walker follows, the repair's ticks after it — from the
    SHOUT's end to the repair's and the instant elements right after it
    (what the step plays after that is _shout_tail's) — or None, the tick of
    the stand its first named trick record pays at — its action's start
    plus the record's `time` — or None); a part of unknown length leaves
    the stand None. On the lap's clock (_flow) since 2026-09-27: until then
    each part took a step's tick of its own and the instant elements and
    the steps' starts none (station_ticks run on each event alone)"""
    fl = _flow(d, ev, own, walked)
    level, shout_t, repair, credit = None, None, None, None
    unknown = False                       # before the SHOUT: no stand
    after_repair = False
    for t, kind, x in fl:
        if shout_t is None:
            if kind == 'unknown':
                unknown = True
            elif kind == 'shout':
                shout_t, level = t, x
            elif kind == 'part' and credit is None and not unknown \
                    and x[1] not in ('-', '?', 'bar') and x[2] is not None:
                recs = d.tricks(x[0], x[1])
                if recs:
                    credit = t + RECORD_LAG + recs[0][1]
            continue
        if kind == 'part' and x[1] == 'repair':
            repair = t + (x[2] or 0) - shout_t
            after_repair = True
        elif kind == 'instant' and after_repair:
            repair = t + 1 - shout_t
        elif kind != 'unknown':
            after_repair = False
    if shout_t is None:
        return (None if unknown else fl[-1][0]), -1, None, credit
    return (None if unknown else shout_t), level, repair, credit


# the elements that raise and drop the level's scene flag +0x6e, which the
# completion check fcn.10041086 reads (done == reachable counts only while it
# is clear): the camera callback's update 0x1000d70b runs fcn.1000d31a for a
# start (its flags' bit 0) and fcn.1000d559 for an end, and both store the
# flag first (fcn.10040137(1) at 0x1000d338, fcn.10040137(0) at 0x1000d57a)
# whatever the camera does after — fcn.1000f51a (Ef51a) builds a start,
# fcn.1000ebbf (Eebbf) an end, and the wrapper fcn.1000f5c9 (SET) puts a start
# before the list built so far and an end after it
SCENE_ON, SCENE_OFF = ('Ef51a',), ('SET', 'Eebbf')
# the flags most scenes are built with (41 of the 71 call sites of
# fcn.1000f5c9 / fcn.1000f51a and their builder twins fcn.1000ff47 /
# fcn.1000ffb8): the Mother paused with Woody, the camera on the actor's room
SCENE_FLAGS = 6
# (an element appended to another actor's sequence — 'O' before its kind —
# stores the same flag: 204's gong step raises it in the Elvis's, before his
# `use`, 0x10031f72)


class _Span(tuple):
    """a _scene_span with the flags its scene elements were built with"""
    flags = None


def _scene_flags(ev):
    """the flags argument of the flow's first scene element: fcn.1000f5c9's
    (SET: its third parameter, passed on to both its callbacks) or
    fcn.1000f51a's (Ef51a: the second) — the camera callback's +4 before the
    builders OR in bit 0 (a start) and bit 3 (the level's `autoscroll` option,
    [level+0x28]->+4). With that option the start (fcn.1000d31a) pauses Woody
    (the actor named `woody`: flag 0x100000 unless his 0x10000 is up,
    0x1000d4e6-0x1000d4fe) and, on bit 1 (value 2), the actor named `mother`
    the same way (0x1000d423-0x1000d489); bit 2 (value 4) has the camera take
    the actor's room where it is known (0x1000d36a). None where the walker
    read no constant"""
    for e in ev or []:
        k = e[0].lstrip('O') if isinstance(e[0], str) else None
        if k in ('SET', 'Ef51a') and len(e) > 2 and e[2] and isinstance(e[2][0], int):
            return e[2][0]
    return None


def _scene_span(d, ev, own=None, walked=True, first=False):
    """_scene_span2 with the scene's flags (_scene_flags) on the tuple"""
    sp = _scene_span2(d, ev, own, walked, first)
    if sp is None:
        return None
    out = _Span(sp)
    out.flags = _scene_flags(ev)
    return out


def _scene_span2(d, ev, own=None, walked=True, first=False):
    """the scene of a tricked flow — the level's flag +0x6e (SCENE_ON /
    SCENE_OFF) on the flow's clock (_flow): a step whose list the wrapper
    closes (a SET in it) raises it at its first element, Ef51a raises it, the
    first SET or Eebbf after drops it. (the tick it rises at, where it drops:
    'shout' right after the flow's SHOUT — the read flows' own: fcn.1000f5c9
    or fcn.1000ebbf follows fcn.1000f977 —, 'use' where no SHOUT comes first
    and no part after (the stand's end: 213's bull controls, the `use` then
    the hurt step's Eebbf), else the tick it drops at, None past another
    part or the flow's end); None: no scene"""
    fl = _flow(d, ev, own, walked)
    segs, cur = [], []
    for row in fl:
        if row[1] == 'step':               # a step's start after the first
            segs.append(cur)
            cur = []
        cur.append(row)
    segs.append(cur)
    rise, shout, part_after = None, None, False
    # (the part each wrapper's own list opens with, where the walker names it)
    firsts = [tuple(e[3][2]) for e in (ev or []) if e[0] == 'SET' and len(e) > 3 and e[3]]
    for seg in segs:
        if rise is None and any(k == 'instant' and x.lstrip('O') == 'SET' for _t, k, x in seg):
            # the wrapper's start: the list's first element (a later step's
            # row marks its own run, a tick before its first element —
            # 204's gong after the hideout's enter: the flag set in 4066,
            # the step's run in 4066 with the list pushed in it)
            rise = next((r for r in seg if r[1] != 'step'), seg[0])[0]
            # ... the wrapped list's own first, where the step's sequence
            # opens with parts outside it: the start sits before that part,
            # in the tick the part has here (206's dumbbell: Fifi's put and
            # Olga's `marvel` first, the wrapper's list from the manipulated
            # dumbbell's `use` — the pause from 3298 on the original, three
            # ticks after the put's last). `first`: asked for by the lap
            # stations' flows; a stay timed per clip takes the scene with
            # the clip itself (pc_durations_s2 `@scene_clip`: 202's mat)
            for r in seg if first else ():
                if r[1] == 'part' and firsts and tuple(r[2][:2]) == firsts[0]:
                    rise = max(rise, r[0])
                    break
        for t, kind, x in seg:
            if kind == 'shout':
                shout, part_after = t, False
            elif kind == 'part' and shout is not None:
                part_after = True
            elif kind == 'instant' and x.lstrip('O') in SCENE_ON and rise is None:
                # (the camera element's own tick stores the flag: the tick
                # after it is the rise's — the tick the wrapper's start
                # gives as the list's first element, the one an actor whose
                # queue ran before the element's is paused from; one whose
                # queue runs after it is paused in the flag's own tick
                # (World._pc_scene_early). 204's gong on the original, the
                # element in Elvis's sequence: the flag set in 4066, Woody
                # — after both in level.xml — passed over from 4066)
                rise = t + 1
            elif kind == 'instant' and x.lstrip('O') in SCENE_OFF and rise is not None:
                if shout is None:
                    # before any SHOUT: its tick, or the stand's end where no
                    # part follows
                    later = any(k == 'part' and tt >= t for tt, k, _x in fl)
                    return rise, (t if later else 'use')
                # (the SHOUT's tick is where its job starts; an instant
                # between it and the end is a tick after the SHOUT's end —
                # 207's castle over the towel: the SHOUT's job done in 4320
                # on the original, the scene's flag cleared in 4321)
                return rise, (None if part_after else 'shout' if t <= shout else 'shout+%d' % (t - shout))
    return (rise, None) if rise is not None else None


# the scene of a trick whose mobile inventory the PC's combinations do not
# name, or name for another object too (tricked_presence pairs by it): 208's
# platform (the mobile's chips, the PC's balloon on the fakir who holds it
# up: amusement/fakir_balloon), 209's hot coals (the mobile's tongs, the PC's
# air pump: coal_area/hot_coal) and its trough (the fuel is the fakir's
# groove's ingredient as well)
PRESENT = {208: {'IndianPlatform': ({'amusement_fakir_balloon'}, {'amusement_fakir'})},
           209: {'Coal': ({'coal_area_hot_coal'}, {'coal_area_coal'}),
                 'Trough': ({'coal_area_trough_fuel'}, {'coal_area_trough'})}}


def tricked_presence(n):
    """{mobile item: (shown, hidden)}: what the item's trick leaves in the
    PC scene — the combine.xml combinations that take the inventory the
    mobile TrickItem requires (RequiredInventory, SecondRequiredInventory;
    canon.norm pairs the names), none `wrong`: each combination's object is
    shown, its object ingredients with remove="true" hidden (201's soap on
    the puddle: soappuddle shown, waterpuddle hidden; 214's shower trick is
    the wash bucket's, washbucket_manip)"""
    folder = canon.pc_level(n)['folder']
    cb = canon.read('%s/nfh2/x/%s/combine.xml' % (canon.ROOT, folder))
    combos = []
    for m in re.finditer(r'<combination name="([^"]+)"([^>]*)>(.*?)</combination>', cb, re.S):
        if 'wrong="true"' in m.group(2):
            continue
        ings = re.findall(r'<ingredient name="([^"]+)"([^>]*)/?>', m.group(3))
        combos.append((m.group(1), [(i, 'remove="true"' in a) for i, a in ings]))
    raw = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'levels', 's2', 'Level%d.json' % n)))
    out = {}
    for o in raw['objects'].values():
        if o.get('type') != 'TrickItem':
            continue
        d = o.get('data') or {}
        name = (d.get('m_GameObject') or {}).get('name')
        req = [canon.norm(x) for x in (d.get('RequiredInventory'), d.get('SecondRequiredInventory'))
               if x and x != 'IT_NONE']
        shown, hidden = set(), set()
        for cname, ings in combos:
            if any(canon.norm(i) in req for i, _r in ings):
                shown.add(cname.replace('/', '_'))
                hidden |= {i.replace('/', '_') for i, r in ings if r and '/' in i}
        if shown:
            out.setdefault(name, (set(), set()))
            out[name][0].update(shown); out[name][1].update(hidden)
    for name, pair in PRESENT.get(n, {}).items():
        out[name] = (set(pair[0]), set(pair[1]))
    for name, (shown, hidden) in out.items():
        # the aux update's doing on the tricked scene (AUX_UPDATE)
        for fn in AUX_UPDATE.get(n, ()):
            lv = Level(n)
            lv.present = (lv.present - hidden) | shown
            before = set(lv.present)
            run_step(lv, fn, {})
            shown |= lv.present - before
            hidden |= before - lv.present
    return out


def lap_state(n):
    """[(the scene, the step bytes)] as the untricked lap's walk enters each
    of its steps (lap_steps' indices): a station's tricked run starts from
    the scene the lap has there — 209's shoe mat holds his shoes when he
    comes out of the curtain, which the level's opening scene does not"""
    st = LAP_START.get(n) or level_start(n)
    lv = Level(n)
    for hid, shown in LAP_PRESENT.get(n, ()):
        lv.present.discard(hid); lv.present.add(shown)
    snaps = []
    walk(lv, st, bytes0=LAP_BYTES.get(n), snaps=snaps)
    return snaps


def _row_level(n, snaps, row):
    """(a Level with the lap's scene at the walk's step `row`, its bytes)"""
    pres, by = snaps[row]
    lv = Level(n)
    lv.present = set(pres)
    return lv, by


def _tricked_events(n, lv, item, cur, trick, bytes0=None, latch=0):
    """the step `cur` run with the item's trick in the scene (tricked_presence),
    whatever the trick changes of it — its GoTo may take the trick's object
    alone (208's elephant_line: the elephant's `fool`, the same DoActions,
    from a hotspot 15 px left of the elephant's, 0x1001e000's IsVariant);
    None for an item without a trick. `latch`: the step polls its event
    latch on the lap (a POLL row: 213's picnic waits for Olga's `boat`),
    taken as set as the lap's walk does"""
    shown, hidden = trick.get(item, (set(), set()))
    if not shown:
        return None
    by = bytes0 if bytes0 is not None else (LAP_BYTES.get(n) or {})
    lv2 = Level(n)
    lv2.present = (set(lv.present) - hidden) | shown
    ev2, _nx = run_step(lv2, cur, dict(by), latch=latch)
    return ev2


def _tricked_run(n, lv, item, cur, trick, bytes0=None, latch=0):
    """_tricked_events, None as well when the trick changes none of the
    step's DoActions or hideout elements"""
    ev2 = _tricked_events(n, lv, item, cur, trick, bytes0, latch)
    if ev2 is None:
        return None
    by = bytes0 if bytes0 is not None else (LAP_BYTES.get(n) or {})
    lv1 = Level(n)
    lv1.present = set(lv.present)
    ev1, _nx = run_step(lv1, cur, dict(by), latch=latch)
    dos = lambda ev: [(e[0],) + tuple(e[1]) for e in ev
                      if e[0] in ('DO', 'ODO') or (latch and e[0] in ('E6bd4', 'E6c2e'))]
    if dos(ev2) == dos(ev1):
        return None
    return ev2


def trick_rage(n):
    """{record: rage in the port's units} — tricks.xml's rage / 1000"""
    folder = canon.pc_level(n)['folder']
    tr = canon.read('%s/nfh2/x/%s/tricks.xml' % (canon.ROOT, folder))
    return {m.group(1): int(m.group(2)) // 1000
            for m in re.finditer(r'<trick name="([^"]+)"[^>]*rage="(\d+)"', tr)}


def mobile_linked(n):
    """{mobile item: the item its LinkedItemTrick names}: the mobile's linked
    pairs (TrickItem.LinkedItemTrick, the ladder's linked arm
    Rottweiler.cs:640-654), DoNothingLinkedTrick ones left out"""
    raw = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), 'levels', 's2', 'Level%d.json' % n)))
    out = {}
    for o in raw['objects'].values():
        if o.get('type') != 'TrickItem':
            continue
        d = o.get('data') or {}
        li = d.get('LinkedItemTrick') or {}
        if li.get('name') and not d.get('DoNothingLinkedTrick'):
            out[(d.get('m_GameObject') or {}).get('name')] = li['name']
    return out


def _secs(t):
    return round(t / 12.0, 6) if t is not None else None


def _scene_secs(span):
    """a _scene_span for the overlay (PCScene): [the second it rises at, the
    second it drops at or 'shout'] into the flow, [] for none"""
    if span is None:
        return []
    rise, drop = span
    out = [_secs(rise), _secs(drop) if isinstance(drop, int) else drop]
    fl = getattr(span, 'flags', None)
    if fl is not None and fl != SCENE_FLAGS:
        # the scene elements' flags where they are not the usual 6
        # (_scene_flags): 207's crash on the Mother and 210's elephant 4 — she
        # is in the scene, not paused —, 213's 2
        out.append(fl)
    return out


def _shout_tail(d, ev, own=None, walked=True):
    """the ticks the SHOUT's step plays after its repair and the instant
    elements right after it (_step_parts_split's `repair`) — or after the
    SHOUT where it has no repair — to the end of its sequence: the SET and
    SWITCH of a SHOUT with no repair (203's melons, 204's hot dog), the
    take after it (210's turban shop: its take3, 15 ticks with the SET,
    SWITCH and the hide after) — before the step's next one takes over (a
    ('STEP',) mark or a GO); None where the flow has no SHOUT or a part of
    unknown length follows it. (205's sand lion's kid laughs on his own
    queue, 0x10024426-0x1002443e, as the neighbour shouts and repairs: no
    tail since 2026-10-03)"""
    fl = _flow(d, ev, own, walked)
    k = next((i for i, (_t, kind, _x) in enumerate(fl) if kind == 'shout'), None)
    if k is None:
        return None
    # (a repair in a later step — its walk's — has the SHOUT's step's tail
    # in `repair` already: the tail is the repair's step's)
    start, end = fl[k][0], None
    after_repair = False
    for t, kind, x in fl[k + 1:]:
        if kind == 'unknown':
            return None
        if kind == 'part' and x[1] == 'repair':
            start, end = t + (x[2] or 0), None
            after_repair = True
            continue
        if kind == 'instant' and after_repair:
            start = t + 1
            continue
        after_repair = False
        if kind in ('step', 'end') and end is None:
            end = t
    return max(0, (end if end is not None else start) - start)


def _step_records(d, ev, own=None, walked=True):
    """the flow's named trick records before its SHOUT, in order: [(name,
    tick)], its action's start on the lap's clock (_flow) plus the record's
    `time` (fcn.1000140b credits each at its own); up to a part of unknown
    length"""
    out = []
    for t, kind, x in _flow(d, ev, own, walked):
        if kind == 'shout':
            break
        if kind == 'part' and x[1] not in ('-', '?', 'bar'):
            out += [(nm, t + RECORD_LAG + tm) for nm, tm in d.tricks(x[0], x[1])]
        if kind == 'unknown':
            break
    return out


def _step_jingles(d, ev, own=None, walked=True):
    """the flow's jingle_joke ticks before its SHOUT, in order: each
    jingle="true" record's action start on the lap's clock (_flow) plus its
    `time` (fcn.1000140b plays it on that tick, named record or not,
    0x10001528-0x1000153f); up to a part of unknown length"""
    out = []
    for t, kind, x in _flow(d, ev, own, walked):
        if kind == 'shout':
            break
        if kind == 'part' and x[1] not in ('-', '?', 'bar'):
            out += [t + RECORD_LAG + tm for tm in d.jingles(x[0], x[1])]
        if kind == 'unknown':
            break
    return sorted(out)


def code_stays_tricked(n):
    """{mobile item: {'tricked': s[, 'linked': s], 'shout': level,
    'repair': s|None, 'credit': s|None}}: a TRICKED visit of the lap's
    station — its step run again with the item's trick in the scene
    (tricked_presence: the combination's object shown, its removed
    ingredients hidden), where that changes the step's DoActions: the stand
    is the DoActions before its SHOUT (the tricked action and whatever the
    step plays before the shout), the SHOUT's level (fcn.1000f977's clip
    table: 0 shout2_light, 1 shout2 / shout2_hard, 2 shout2_hard and the
    shout2 set, 3 the freakouts; -1: the step has no SHOUT; None: a level
    the walker does not follow), the repair after it, the
    second its first named trick record pays (fcn.1000140b: the record's
    `time` into its action); 'linked' the variant the linked trick plays:
    the same step run with both tricks in the scene where that changes its
    DoActions (202's damaged rail over the eels' pond: crash, electrify and
    leave, SHOUT 2; the ladder's linked arm, Rottweiler.cs:640-654), or
    another step of the script (LINKED_STEP) — its stand, 'linked_shout',
    'linked_repair', 'linked_credit' (the item's own record) and
    'linked_pays' (the first record the item-only variant does not play:
    the linked trick's, bridge_electrify); TRICKED_STEP a tricked variant
    only another step plays. Items the trick leaves the lap's steps
    unchanged in are left out"""
    d = Data(n)
    lap, pairs = _paired_parts(n)
    if not lap:
        return {}
    st = LAP_START.get(n) or level_start(n)
    lv = Level(n)
    for hid, shown in LAP_PRESENT.get(n, ()):
        lv.present.discard(hid); lv.present.add(shown)
    trick = tricked_presence(n)
    for item, (by, more, less) in TRICKED_BY.get(n, {}).items():
        if by in trick:
            trick[item] = (set(trick[by][0]) | more, set(trick[by][1]) | less)

    def entry(ev2, own=None, walked=True):
        stand, level, repair, credit = _step_parts_split(d, ev2, own, walked)
        return {'tricked': round(stand / 12.0, 6) if stand is not None else None, 'shout': level,
                'repair': round(repair / 12.0, 6) if repair is not None else None,
                'credit': round(credit / 12.0, 6) if credit is not None else None,
                'jingles': [_secs(t) for t in _step_jingles(d, ev2, own, walked)],
                'tail': _secs(_shout_tail(d, ev2, own, walked)),
                'scene': _scene_secs(_scene_span(d, ev2, own, walked, first=True)),
                'scene_first': _scene_first_part(ev2, own),
                # (the scene on the whole step's clock, every station's part
                # in it: scene_pre's rise)
                'scene_whole': _scene_secs(_scene_span(d, ev2, None, walked))}
    # the parts of each lap row the stations pair with: a tricked part is
    # another station's where its action and object (the variant's name
    # starts with the object's: altar_statue_snake) are one of that
    # station's; the parts no station pairs with — the trick's own actions —
    # are the station's that is tricked
    owner = {}
    share = {}
    for other, (_m, ovs) in pairs.items():
        for v in ovs:
            for i, _j, (o, a, t) in v or []:
                owner.setdefault(i, []).append((other, o, a))
                jt = d.action_ticks(o, a)
                if t is not None and jt is not None:
                    share[(i, other, o, a)] = t - jt

    def own_of(item, i):
        def own(o, a):
            for other, oo, aa in owner.get(i, ()):
                if aa == a and (o == oo or o.startswith(oo + '_')) and other != item:
                    return False
            return True

        def over(o, a):
            # the ticks another station's stay has over its part's job (the
            # lap's share of the step's own ticks and instants: 212's
            # pre-ledge 33 for the cliff's `enter` of 25) — off a flow's
            # clock where that part is not its first (_flow)
            for other, oo, aa in owner.get(i, ()):
                if aa == a and (o == oo or o.startswith(oo + '_')) and other != item:
                    return share.get((i, other, oo, aa), 0)
            return 0
        own.over = over
        return own
    out = {}
    where = {}
    snaps = lap_state(n)
    # (the visits read apart: TRICKED_ROWS, TRICKED_ARM, TRICKED_ARM_LINKED)
    apart = set(TRICKED_ROWS.get(n, {})) | set(TRICKED_ARM.get(n, {})) | set(TRICKED_ARM_LINKED.get(n, {}))
    for item, (many, visits) in pairs.items():
        for v in visits:
            if v is None or item in out or item in apart:
                continue
            rows_v = sorted(set(i for i, _j, _p in v))
            prefix = []
            for i in rows_v:
                lvi, byi = _row_level(n, snaps, lap[i][0])
                # a row the lap's walk passes as a poll: its latch set
                lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
                ev2 = _tricked_run(n, lvi, item, lap[i][1], trick, byi, latch=lat)
                if ev2 is None:
                    # a row of the visit the trick leaves as it is leads its
                    # flow (212's bench: the manipulated bench entered and
                    # slept on — the bar step — before the leave step's crash)
                    if item in trick:
                        lvp = Level(n)
                        lvp.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
                        prefix += run_step(lvp, lap[i][1], dict(byi), latch=lat)[0] + [('STEP',)]
                    continue
                if prefix:
                    ev2 = prefix + ev2
                own_i = own_of(item, i) if not prefix else \
                    (lambda o, a, ks=rows_v: all(own_of(item, k)(o, a) for k in ks))
                e = entry(ev2, own_i, LAP_WALKS.get(n, {}).get(lap[rows_v[0] if prefix else i][0], True)) \
                    if ev2 is not None else None
                if e is not None and e['tail'] is not None and item in trick:
                    # the lap's passing steps after the station's (PASS_TICKS: a
                    # tick of the script each, no icon of their own) follow its
                    # tricked step as they follow the plain one where it names
                    # the same next step: 205's sand lion — the kid's rebuild
                    # step 0x10023dee between the repair's switch and the
                    # mat's step (the repair done in 2696 on the original,
                    # ICON pingpong in 2697; the skis' repair's done tick is
                    # the eel's own, 3391)
                    passes = sorted(set(r for (pi, _pj), rs in (PASS_TICKS.get(n) or {}).items()
                                        if pi == i for r in rs))
                    if passes and not set(passes) & set(rows_v) and all(lap[r][2] == '-' for r in passes):
                        lvt = Level(n)
                        lvt.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
                        _evt, nxt = run_step(lvt, lap[i][1], dict(byi), latch=lat)
                        if nxt == lap[passes[0]][1]:
                            e['tail'] = round(e['tail'] + len(passes) / 12.0, 6)
                if e is not None and e['credit'] is None and item in CREDIT_BY.get(n, {}):
                    _p, who, (ho, ha), _hot = CREDIT_BY[n][item]
                    fl = _flow(d, ev2, own_i, LAP_WALKS.get(n, {}).get(lap[rows_v[0] if prefix else i][0], True))
                    lvf = Level(n)
                    lvf.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
                    by = _by_first(n, d, item, fl, ev2, lvf, byi)
                    recs = d.tricks(ho, ha, who)
                    at = next((t for t, kind, x in by[1] if kind == 'part' and x[0] == ho and x[1] == ha), None) \
                        if by is not None else None
                    if at is not None and recs:
                        t0 = by[0] + at - by[2]
                        e['credit'] = _secs(t0 + RECORD_LAG + recs[0][1])
                        # (and the co-actor's action's jingles on its clock)
                        e['jingles'] = sorted(e['jingles'] + [
                            _secs(t0 + RECORD_LAG + jt) for jt in d.jingles(ho, ha, who)])
                if e is not None:
                    cont = TRICKED_CONT.get(n, {}).get(item)
                    if cont is not None and e['shout'] == -1:
                        # the reaction's steps: the scene the tricked step
                        # leaves, each step's events in turn (polls passed)
                        kind, actor, steps = cont[:3]
                        s1, h1 = trick[item]
                        lvc = Level(n)
                        lvc.present = (set(lvi.present) - h1) | s1
                        for other in CONT_SCENE.get(n, {}).get(item, ()):
                            if other in trick:
                                lvc.present = (lvc.present - trick[other][1]) | trick[other][0]
                        run_step(lvc, lap[i][1], dict(byi), latch=lat)
                        evc = []
                        nxc = None
                        for stp in steps:
                            evs, nxc = run_step(lvc, stp, dict(byi), unknown=1, streq=1)
                            evc += [('STEP',)] + evs
                        cstand, clevel, crepair, _c = _step_parts_split(d, evc)
                        wk, dep = _repair_walk(n, d, evc) if crepair is not None else (0, None)
                        e.update({'shout': clevel,
                                  'tail': _secs(_shout_tail(d, evc)),
                                  'repair': round((crepair + wk) / 12.0, 6) if crepair is not None else None,
                                  'cont': round(cstand / 12.0, 6) if cstand is not None else None})
                        if clevel is not None and clevel >= 0 and crepair is None and nxc is not None:
                            # the steps the reaction hands on to before the
                            # lap resumes restore the station (_restore):
                            # 204's rickshaw (0x10032b6f's SHOUT, then
                            # 0x1003250a: the GoTo to the manipulated
                            # rickshaw, its `repair` and the switch back),
                            # 214's pistol (0x1003b328's SHOUT, then
                            # 0x1003b0b5: the walk to the pistol on the
                            # ground and its `use`, and 0x1003adf2: back to
                            # the stand, its `give` and the switch back)
                            rs = _restore(n, d, lvc, nxc, dict(byi), ev2, evc)
                            if rs is not None:
                                e['repair'], e['tail'] = _secs(rs[0]), 0.0
                                if rs[1] is not None:
                                    e['fix_depart'] = rs[1]
                        # the scene across the tricked step and its reaction's
                        e['scene'] = _scene_secs(_scene_span(
                            d, ev2 + [('STEP',)] + evc, own_i,
                            LAP_WALKS.get(n, {}).get(lap[rows_v[0] if prefix else i][0], True)))
                        if cont[3:] == ('stand',) and cstand is not None and e['tricked'] is not None:
                            e['tricked'] = round(e['tricked'] + cstand / 12.0, 6)
                        if dep is not None:
                            # the repair's walk leaves him at the repaired
                            # object (211's sign)
                            e['fix_depart'] = dep
                        if kind == 'fight':
                            ft = d.action_ticks('neighbor', 'fight', actor=actor)
                            e['hit'] = {actor: round(ft / 12.0, 6) if ft is not None else None}
                            spec = FIGHT_BEFORE.get(n, {}).get(item)
                            if spec is not None:
                                # her own steps and her walk before the fight
                                lvh = Level(n)
                                lvh.present = (set(lvi.present) - h1) | s1
                                ha = _hit_after(n, d, lvh, byi, ev2, own_of(item, i),
                                                LAP_WALKS.get(n, {}).get(lap[i][0], True), spec)
                                e['hit_after'] = {spec[1]: _secs(ha)}
                            else:
                                # her step reads his part's behaviour on the
                                # tick after its post and pushes her GoTo
                                # without a first run: her first move two
                                # ticks after the post, where the port starts
                                # her run at his stand's end
                                fl = _flow(d, ev2, own_i, LAP_WALKS.get(n, {}).get(
                                    lap[rows_v[0] if prefix else i][0], True))
                                post = next((t + x[2] for t, kind, x in fl if kind == 'part'
                                             and x[2] is not None
                                             and (d._record(x[0], x[1]) or (0, {}))[1].get('behavioractor') == actor),
                                            None)
                                if post is None and item in POST_BY.get(n, {}) \
                                        and item in CREDIT_BY.get(n, {}):
                                    # posted by the co-actor's own job his part
                                    # starts (POST_BY): her sequence's part
                                    # with the behaviour, as its job ends
                                    who = CREDIT_BY[n][item][1]
                                    lvf = Level(n)
                                    lvf.present = (set(lvi.present) - h1) | s1
                                    by = _by_first(n, d, item, fl, ev2, lvf, byi)
                                    pend = next((t + x[2] for t, kind, x in by[1] if kind == 'part'
                                                 and x[2] is not None
                                                 and (d._record(x[0], x[1], who) or (0, {}))[1].get('behavioractor') == actor),
                                                None) if by is not None else None
                                    if pend is not None:
                                        post = by[0] + (pend - by[2])
                                hr = HIT_FROM.get(n, {}).get(item)
                                hat = HIT_AT.get(n, {}).get(item)
                                hrun = _hit_run(n, d, ev2, actor, hr) if hr is not None else \
                                    _hit_run(n, d, ev2, actor, hat, at=True) if hat is not None else None
                                busy = _busy_until(d, ev2, actor, own_i, LAP_WALKS.get(n, {}).get(
                                    lap[rows_v[0] if prefix else i][0], True))
                                if post is not None and busy is not None and busy + 1 > post + 2:
                                    # her queue busy with his step's job for
                                    # her: her GoTo after it
                                    post = busy - 1
                                if post is not None and hrun is not None:
                                    # her way out of her hideout, then her
                                    # run to him (PCHitAfter, then PCHitRun)
                                    if post + 2 - fl[-1][0] + hrun[0] > 0:
                                        e['hit_after'] = {actor: _secs(post + 2 - fl[-1][0] + hrun[0])}
                                    e['hit_run'] = {actor: _secs(hrun[1])}
                                    if hrun[0] > 0:
                                        # her fight step sets its icon as it
                                        # takes the behaviour, the tick after
                                        # the post: her hideout's leave and
                                        # the GoTo's tick before her first
                                        # move (210's Mother: `crash` posted
                                        # in 5274, ICON m_hurt_n in 5275, the
                                        # chair's leave 17, the first move in
                                        # 5293)
                                        e['hit_icon'] = {actor: _secs(hrun[0] + 1)}
                                elif post is not None and post + 2 - fl[-1][0] > 0:
                                    e['hit_after'] = {actor: _secs(post + 2 - fl[-1][0])}
                    # a tricked step with no SHOUT whose flow goes on to the
                    # lap's next step plays no reaction at all
                    lvj = Level(n); lvj.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
                    _e, nx2 = run_step(lvj, lap[i][1], dict(byi), latch=lat)
                    lvk = Level(n); lvk.present = set(lvi.present)
                    _e, nx1 = run_step(lvk, lap[i][1], dict(byi), latch=lat)
                    e['rejoins'] = nx2 == nx1
                    if e['shout'] is not None and e['shout'] >= 0 and e['repair'] is None \
                            and nx2 is not None and nx2 != nx1:
                        # the repair in the step the tricked flow hands over
                        # to off the lap (203's generator after the stage's
                        # crash, 0x100343a5: its walk, `repair` and switch
                        # back; station_ticks of the repair's step alone
                        # until 2026-10-04, a tick or two short)
                        h = _handover_repair(n, d, ev2, lvj, nx2, byi)
                        if h is not None:
                            e['repair'], e['tail'], dep, icon = h
                            if dep is not None:
                                e['fix_depart'] = dep
                            if icon is not None:
                                e['fix_icon'] = icon
                                if h.icon_at:
                                    e['fix_icon_at'] = h.icon_at
                    if e['shout'] is not None and e['shout'] >= 0:
                        # the visit's rows after the tricked one that build
                        # nothing in the scene its flow leaves — a tick each
                        # before the next station's step, with the SHOUT's
                        # step's tail (208's platform: its leave step,
                        # 0x1001e8d5, finds him out of the hideout — the
                        # repair done in 2257 on the original, ICON platform
                        # in 2258, ICON shoecleaner in 2259)
                        lvq = Level(n)
                        lvq.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
                        byq = dict(byi)
                        run_step(lvq, lap[i][1], byq, latch=lat)
                        extra = 0
                        for i2 in rows_v[rows_v.index(i) + 1:]:
                            evq, _nq = run_step(lvq, lap[i2][1], byq)
                            if any(x[0] in ('GO', 'DO', 'WAITEVENT', 'SHOUT', 'E6bd4', 'E6c2e', 'EA30')
                                   for x in evq):
                                if not extra and i2 == rows_v[-1] and not LAP_WALKS.get(n, {}).get(lap[i2][0], True):
                                    # ... and a last row that plays where he
                                    # stands, under the icon the next
                                    # station's step keeps: its ticks and
                                    # that step's own before the first move
                                    # (210's elephant: the take step
                                    # 0x10019ddb finds Fifi fallen and plays
                                    # `take1` alone — ICON fifi in 5424 on
                                    # the original, the take and the two
                                    # hides, the diving board's step in
                                    # 5439, the first move in 5440)
                                    flq = _flow(d, evq, walked=False)
                                    k2 = (i2 + 1) % len(lap)
                                    ic_q = (LAP_ICONS.get(n, {}).get(lap[i2][0]) or (None, None))[1]
                                    ic_n = (LAP_ICONS.get(n, {}).get(lap[k2][0]) or (None, None))[0]
                                    if ic_q is not None and ic_q == ic_n \
                                            and not any(kind == 'unknown' for _t, kind, _x in flq):
                                        e['lead_after'] = flq[-1][0] + 1
                                        e['lead_parts'] = [(x[0], x[1], x[2]) for _t, kind, x in flq if kind == 'part']
                                extra = 0
                                break
                            extra += 1
                        if extra:
                            e['pass_after'] = extra
                            e['tail'] = _secs(round((e.get('tail') or 0) * 12) + extra)
                    out[item] = e
                    where[item] = (i, ev2)
                    break
    if TRICKED_ROWS.get(n):
        rows, _loop = lap_steps(n)
        for item, (row, owns) in TRICKED_ROWS[n].items():
            if item in out or item not in trick:
                continue
            cur = rows[row][1]
            lvi, byi = _row_level(n, snaps, row)
            own = lambda o, a, owns=owns: any(x in o for x in owns)
            ev2 = _tricked_run(n, lvi, item, cur, trick, byi)
            if ev2 is None:
                continue
            e = entry(ev2, own, LAP_WALKS.get(n, {}).get(rows[row][0], True))
            s1, h1 = trick[item]
            lvc = Level(n); lvc.present = (set(lvi.present) - h1) | s1
            _e, nx2 = run_step(lvc, cur, dict(byi))
            lvk = Level(n); lvk.present = set(lvi.present)
            _e, nx1 = run_step(lvk, cur, dict(byi))
            if e['shout'] == -1 and nx2 != nx1 and nx2 is not None:
                # the tricked flow's own step off the lap: its parts up to
                # its SHOUT go on the stand, its records after the item's
                evc, _nx = run_step(lvc, nx2, dict(byi), unknown=1, streq=1)
                cstand, clevel, crepair, ccredit = _step_parts_split(d, evc)
                base = round(e['tricked'] * 12) if e['tricked'] is not None else None
                # ... after its GoTo's walk from where the row's step left
                # him (206's dynamite: 0x1002c550 walks him from the bag to
                # the reling, 12 ticks, before the lookaround and the explode)
                gt = Geometry(n)
                pos = _end_of(d, gt, _lap_target(ev2), station_ticks(d, ev2, {}))
                tgt = _lap_target(evc)
                wk = walk_span(gt, pos, d.real.get(tgt, tgt), data=d)[0] \
                    if (pos is not None and tgt) else 0
                if base is not None and wk:
                    # (the step runs again in the tick after the walk's last
                    # move and builds its list there: the walk's moves and
                    # that tick — the take's switch in 2334 on the original,
                    # the goto in 2335, twelve moves, the list built in 2348)
                    base += wk + 1
                if cstand is not None and base is not None:
                    e['tricked'] = round((base + cstand) / 12.0, 6)
                    if e['credit'] is None and ccredit is not None:
                        e['credit'] = round((base + ccredit) / 12.0, 6)
                    e['jingles'] = sorted(e['jingles'] + [
                        _secs(base + t) for t in _step_jingles(d, evc)])
                e['shout'] = clevel
                e['repair'] = round(crepair / 12.0, 6) if crepair is not None else None
                e['tail'] = _secs(_shout_tail(d, evc))
                e['cont'] = 0.0
                # the scene across the row's step and the flow's own — after
                # the walk between them, which the flow's clock leaves to
                # its caller (206's dynamite: the take's 19 ticks, the twelve
                # moves to the reling, the list built the tick after and its
                # start — the pause from 2350 on the original, 34 ticks after
                # the bag's 2316)
                e['scene'] = _scene_secs(_scene_span(d, ev2 + [('STEP',)] + evc, own,
                                                     LAP_WALKS.get(n, {}).get(rows[row][0], True)))
                if e['scene'] and wk:
                    e['scene'][0] = round(e['scene'][0] + wk / 12.0, 6)
                    if isinstance(e['scene'][1], (int, float)):
                        e['scene'][1] = round(e['scene'][1] + wk / 12.0, 6)
            e['rejoins'] = nx2 == nx1
            out[item] = e
    for item, (row, k_shot, actor, arm, fire) in TRICKED_ARM.get(n, {}).items():
        if item in out or item not in trick:
            continue
        rows, _loop = lap_steps(n)
        lvi, byi = _row_level(n, snaps, row)
        lnk = mobile_linked(n).get(item)

        def flow(items):
            # the armed flow from the arming step to the shot, then the step
            # that waits for the co-actor's hit (its latch taken as set) and
            # the one after it (the repair)
            lv2 = Level(n)
            lv2.present = set(lvi.present)
            for x in items:
                lv2.present = (lv2.present - trick[x][1]) | trick[x][0]
            by = dict(byi)
            cur, shot = rows[row][1], None
            for _k in range(k_shot + 1):
                if cur is None:
                    return None
                shot, cur = run_step(lv2, cur, by)
            if cur is None:
                return None
            ev_s, nx_s = run_step(lv2, cur, by, unknown=1)
            ev_r = run_step(lv2, nx_s, by)[0] if nx_s else []
            return shot, shot + [('STEP',)] + ev_s + [('STEP',)] + ev_r

        f1 = flow((item,))
        if f1 is None:
            continue
        shot1, all1 = f1
        stand, level, repair, credit = _step_parts_split(d, all1)
        ft = d.action_ticks('neighbor', 'fight', actor=actor)
        e = {'tricked': round(stand / 12.0, 6) if stand is not None else None, 'shout': level,
             'repair': round(repair / 12.0, 6) if repair is not None else None,
             'credit': round(credit / 12.0, 6) if credit is not None else None,
             'jingles': [_secs(t) for t in _step_jingles(d, all1)],
             'hit': {actor: round(ft / 12.0, 6) if ft is not None else None},
             'tail': _secs(_shout_tail(d, all1)),
             'scene': _scene_secs(_scene_span(d, all1)),
             'arm': [arm, fire], 'rejoins': True}
        f2 = flow((item, lnk)) if lnk in trick else None
        if f2 is not None:
            shot2, all2 = f2
            stand2, level2, repair2, _c = _step_parts_split(d, all2)
            mine = set(nm for nm, _t in _step_records(d, shot1))
            recs = _step_records(d, all2)
            credit2 = next((t for nm, t in recs if nm in mine), None)
            others = [(nm, t) for nm, t in recs if nm not in mine]
            e.update({'linked': round(stand2 / 12.0, 6) if stand2 is not None else None,
                      'linked_shout': level2,
                      'linked_repair': round(repair2 / 12.0, 6) if repair2 is not None else None,
                      'linked_tail': _secs(_shout_tail(d, all2)),
                      'linked_scene': _scene_secs(_scene_span(d, all2)),
                      'linked_credit': round(credit2 / 12.0, 6) if credit2 is not None else None,
                      'linked_jingles': [_secs(t) for t in _step_jingles(d, all2)],
                      'linked_pays': round(others[0][1] / 12.0, 6) if others else None})
            if len(others) > 1:
                # the third record of the linked shot (206's rubberrabbit: the
                # mobile's ExtraCoin206)
                e.update({'linked_extra': others[1][0], 'linked_extra_at': round(others[1][1] / 12.0, 6)})
        out[item] = e
    for item, (fire_v, drop_v, trow) in TRICKED_ARM_LINKED.get(n, {}).items():
        if item in out or item not in trick:
            continue
        # the linked item's own shot where the other is not armed: the take
        # step's tricked branch hands over to the shot at the other object
        # (0x1002da29: the GoTo there, the rubber bear, SHOUT) and on to the
        # put step. The mobile plays that shot at the pad's shoot through the
        # pad's DependsOn (the harpoon's UseAtOtherPlace): the walks there and
        # back are the port's own between the stations, the stand the shot
        rows, _loop = lap_steps(n)
        lvi, byi = _row_level(n, snaps, trow)
        lv2 = Level(n)
        lv2.present = (set(lvi.present) - trick[item][1]) | trick[item][0]
        by = dict(byi)
        _ev1, nx = run_step(lv2, rows[trow][1], by)
        ev2 = run_step(lv2, nx, by)[0] if nx else []
        stand, level, repair, credit = _step_parts_split(d, ev2)
        out[item] = {'tricked': round(stand / 12.0, 6) if stand is not None else None, 'shout': level,
                     'repair': round(repair / 12.0, 6) if repair is not None else None,
                     'credit': round(credit / 12.0, 6) if credit is not None else None,
                     'jingles': [_secs(t) for t in _step_jingles(d, ev2)],
                     'tail': _secs(_shout_tail(d, ev2)),
                     'scene': _scene_secs(_scene_span(d, ev2)),
                     'arm': [fire_v, drop_v], 'rejoins': True}
    for item, (obj, act, actor, her) in TRICKED_RUSH.get(n, {}).items():
        if item not in out:
            continue
        puke = d.action_ticks(obj, act)
        mad = d.action_ticks(obj, her, actor=actor)
        ft = d.action_ticks('neighbor', 'fight', actor=actor)
        recs = d.tricks(obj, act)
        # the rush step's own flow at the wc, from his arrival: the puke,
        # the GoTo element out to the wc's `beat` hotspot at the run the
        # step sets and the pose, then the hurt step (211 on the original:
        # the arrival in 3274, the record paid in 3303, the post in 3316,
        # ICON o_hurt_n in 3323)
        cont = TRICKED_CONT.get(n, {}).get(item)
        step = cont[2][0] if cont and cont[0] == 'steps' and cont[2] else None
        flr, his = None, None
        g = d.geom()
        if step is not None:
            lvr = Level(n)
            for other in CONT_SCENE.get(n, {}).get(item, ()):
                if other in trick:
                    lvr.present = (lvr.present - trick[other][1]) | trick[other][0]
            evr, _nx = run_step(lvr, step, {}, latch=1)
            flr = _flow(d, evr)
            if any(kind == 'unknown' for _t, kind, _x in flr):
                flr = None
            ctx = {'actor': 'neighbor'}
            for e in evr:
                if e[0] in ('GO', 'AT'):
                    o2 = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
                    q0 = g.point(o2, 'neighbor') if o2 else None
                    ctx['pos'] = (g.room_of(o2), q0[0], q0[1]) if q0 is not None else None
                else:
                    _station_parts(d, [e], ctx)
            his = ctx.get('pos')
        start = next((t for t, kind, x in flr or () if kind == 'part' and x[0] == obj and x[1] == act), None)
        if start is not None and puke is not None:
            end, post = flr[-1][0], start + puke
            out[item]['toilet_stand'] = _secs(end)
            if his is not None and his[0] in g.rooms:
                # where the rush step's GoTo element leaves him: the wc's
                # `beat`, 495 px and 19 under the floor line on 211 — the
                # place he waits for the fight at, hers beside it, the
                # repair's walk from it
                out[item]['toilet_place'] = (his[1], his[2] - g.floor(his[0]))
            if recs:
                out[item]['toilet_pays_at'] = _secs(start + recs[0][1] + RECORD_LAG)
            if None not in (mad, ft):
                # her handler builds the `mad` as his job posts; its first
                # update is her queue's next run — the tick after where it
                # runs before his —, her fight step's GoTo after it: she
                # walks from the wc's hotspot to his place less the gap (the
                # `mad` from 3317, her 25 moves 3353-3377, the fight's first
                # update in 3379)
                seen = 1 if runs_before(n, actor, 'neighbor') else 0
                out[item]['hit'] = {actor: round(ft / 12.0, 6)}
                # (in his room, the fight's GoTo moves her the tick after its
                # step's — _hit_run's rule: her first move a tick on, the
                # fight built the tick after her last)
                out[item]['hit_after'] = {actor: _secs(post + seen + mad - end + 1)}
                # the `mad` before her run, where she waits: its job and the
                # two ticks to her first move
                out[item]['hit_mad'] = {actor: _secs(mad + 2)}
                # ... built as his action posts her the behaviour: so far into
                # the wc's action (the `puke` built in 3274 on the original,
                # its post and her `mad` in 3316)
                out[item]['toilet_post_at'] = {actor: _secs(puke + seen)}
                frm = g.point(d.real.get(obj, obj), actor)
                if frm is not None and his is not None:
                    hx = his[1] + FIGHT_GAP if his[1] < frm[0] else his[1] - FIGHT_GAP
                    t, _p = walk_span(g, (his[0], frm[0], frm[1]), (his[0], hx, his[2]), actor, d, avoid=his)
                    if t is not None:
                        out[item]['hit_run'] = {actor: _secs(t + 1)}
        else:
            if puke is not None and recs:
                out[item]['toilet_pays_at'] = round(recs[0][1] / 12.0, 6)
            if None not in (mad, ft):
                out[item]['hit'] = {actor: round((mad + ft) / 12.0, 6)}
    for item, (stp, tricks) in TRICKED_VIA.get(n, {}).items():
        lv2 = Level(n)
        lv2.present = set(lv.present)
        for it in tricks:
            if it in trick:
                lv2.present = (lv2.present - trick[it][1]) | trick[it][0]
        e = entry(run_step(lv2, stp, dict(LAP_BYTES.get(n) or {}), unknown=1)[0])
        if e is not None and item not in out:
            out[item] = e
    for item, stps in TRICKED_STEP.get(n, {}).items():
        lv2 = Level(n)
        lv2.present = set(lv.present)
        ev = []
        for step in stps:
            # a step that waits on its latch is taken as passed (unknown=1)
            ev += run_step(lv2, step, dict(LAP_BYTES.get(n) or {}), unknown=1)[0]
        e = entry(ev)
        if e is not None and item in FIGHT_OWN.get(n, {}):
            fo = _fight_own(n, d, ev, FIGHT_OWN[n][item])
            if fo is not None:
                e.update(fo)
        if e is not None and item not in out:
            out[item] = e
    for item in TRICKED_SCENE.get(n, ()):
        ev = _scene_step_events(n, item)
        e = entry(ev)
        if e is not None and item not in out:
            e['rejoins'] = True
            dep = _goel_depart(n, d, ev) or _place_depart(n, d, ev)
            if dep is not None:
                # the repair's GoTo element leaves him at its object (208's
                # tap), a step's own placement where it puts him (211's
                # boat: the ladder): his next walk from there (PCFixDepart)
                e['fix_depart'] = dep
            cont = SCENE_CONT.get(n, {}).get(item)
            if cont is not None:
                # the reaction the flow hands on: the co-actor's fight, then
                # the step his handler (or latch) picks for it — its SHOUT
                # (-1 none) and tail; the scene held to that reaction
                kind, actor, steps = cont
                lvc = Level(n)
                evc = []
                for stp in steps:
                    evc += [('STEP',)] + run_step(lvc, stp, dict(LAP_BYTES.get(n) or {}),
                                                  unknown=1, streq=1, latch=1)[0]
                _cs, clevel, crepair, _c = _step_parts_split(d, evc)
                e.update({'shout': clevel,
                          'repair': round(crepair / 12.0, 6) if crepair is not None else None,
                          'tail': _secs(_shout_tail(d, evc)),
                          'cont': 0.0})
                if e.get('scene'):
                    e['scene'] = [e['scene'][0], 'shout'] + e['scene'][2:]
                if kind == 'fight':
                    ft = d.action_ticks('neighbor', 'fight', actor=actor)
                    e['hit'] = {actor: _secs(ft)}
            out[item] = e
    for item, step in LINKED_STEP.get(n, {}).items():
        lv2 = Level(n)
        lv2.present = set(lv.present)
        evl = run_step(lv2, step, dict(LAP_BYTES.get(n) or {}))[0]
        stand, _level, _repair, credit = _step_parts_split(d, evl)
        if stand is not None and item in out:
            out[item]['linked'] = round(stand / 12.0, 6)
            out[item]['linked_credit'] = round(credit / 12.0, 6) if credit is not None else None
            out[item]['linked_jingles'] = [_secs(t) for t in _step_jingles(d, evl)]
            out[item]['linked_scene'] = _scene_secs(_scene_span(d, evl))
            # (the linked trick's own record, the first the item's own step
            # does not name: crash_long's `owe` after the `auweh` crash_short
            # pays too — the original's credits in 2403 and 2408 for the
            # crash_long of 2397)
            mine = set(nm for nm, _t in _step_records(d, where[item][1], own_of(item, where[item][0]),
                                                     LAP_WALKS.get(n, {}).get(lap[where[item][0]][0], True))) \
                if item in where else set()
            pays = next((t for nm, t in _step_records(d, evl) if nm not in mine), None)
            out[item]['linked_pays'] = _secs(pays) if (pays is not None and mine) else None
    # the compound-tricked visit (COMPOUND_PRESENT): the station's step run
    # with the second combination shown — its stand, SHOUT and records, the
    # first named one PCCreditAtCompound, the second the mobile's extra coin
    # at its own tick (fcn.1000140b credits each on its `time`)
    # ... and the second trick of a station that takes two in turn
    # (SECOND_PRESENT): the same run with the second's scene, the keys
    # `second…`
    for table, pre in ((COMPOUND_PRESENT, 'compound'), (SECOND_PRESENT, 'second')):
        for item, (cs, ch) in table.get(n, {}).items():
            if item not in where:
                continue
            i, _ev1 = where[item]
            lvi, byi = _row_level(n, snaps, lap[i][0])
            lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
            lvc = Level(n)
            lvc.present = (set(lvi.present) - set(ch)) | set(cs)
            evc, _nx = run_step(lvc, lap[i][1], dict(byi), latch=lat)
            own = own_of(item, i)
            wk_i = LAP_WALKS.get(n, {}).get(lap[i][0], True)
            ec = entry(evc, own, wk_i)
            recs = _step_records(d, evc, own, wk_i)
            out[item].update({pre: ec['tricked'], pre + '_shout': ec['shout'],
                              pre + '_repair': ec['repair'], pre + '_tail': ec['tail'],
                              pre + '_scene': ec['scene'], pre + '_credit': ec['credit'],
                              pre + '_jingles': ec['jingles'],
                              pre + '_extra': _secs(recs[1][1]) if len(recs) > 1 else None})
    # the linked trick alone (LINKED_ALONE): the station's step run with the
    # linked item's scene and its own trick not laid — the stand to its
    # SHOUT, the linked trick's record (the flow's first named one), the
    # tail and the scene, the keys `alone…`
    for item, lnk in LINKED_ALONE.get(n, {}).items():
        if item not in where or lnk not in trick:
            continue
        i, _ev1 = where[item]
        lvi, byi = _row_level(n, snaps, lap[i][0])
        lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
        lva = Level(n)
        lva.present = (set(lvi.present) - set(trick[lnk][1])) | set(trick[lnk][0])
        eva, _nx = run_step(lva, lap[i][1], dict(byi), latch=lat)
        own = own_of(item, i)
        wk_i = LAP_WALKS.get(n, {}).get(lap[i][0], True)
        ea = entry(eva, own, wk_i)
        if ea['tricked'] is None or ea['shout'] is None:
            continue
        out[item].update({'alone': ea['tricked'], 'alone_shout': ea['shout'],
                          'alone_repair': ea['repair'], 'alone_tail': ea['tail'],
                          'alone_scene': ea['scene'], 'alone_pays': ea['credit'],
                          'alone_jingles': ea['jingles']})
    # the linked trick in the same step: the station's step run with both
    # tricks in the scene
    dos = lambda ev: [tuple(e[1]) for e in ev if e[0] in ('DO', 'ODO')]
    for item, lnk in sorted(mobile_linked(n).items()):
        named = item in LINKED_PRESENT.get(n, {})
        if item not in where or 'linked' in out[item] or (lnk not in trick and not named):
            continue
        i, ev1 = where[item]
        (s1, h1), (s2, h2) = trick[item], trick.get(lnk, (set(), set()))
        lvi, byi = _row_level(n, snaps, lap[i][0])
        lv2 = Level(n)
        lv2.present = (set(lvi.present) - h1 - h2) | s1 | s2
        if item in LINKED_PRESENT.get(n, {}):
            shown, hidden = LINKED_PRESENT[n][item]
            lv2.present = (set(lvi.present) - set(hidden)) | set(shown)
        ev2, _nx = run_step(lv2, lap[i][1], dict(byi))
        if dos(ev2) == dos(ev1):
            continue
        own = own_of(item, i)
        wk_i = LAP_WALKS.get(n, {}).get(lap[i][0], True)
        e = _linked_entry(d, ev1, ev2, own, wk_i)
        if e is None:
            continue
        if out[item].get('pass_after') and e.get('linked_shout') is not None and e['linked_shout'] >= 0:
            # (the visit's rows after it pass the same way: pass_after)
            e['linked_tail'] = _secs(round((e.get('linked_tail') or 0) * 12) + out[item]['pass_after'])
        level = e['linked_shout']
        cont = LINKED_CONT.get(n, {}).get(item)
        if cont is not None and level == -1:
            # the poll step after it: the co-actor's action the poll waits
            # for (its start ends the poll), then the step's parts up to its
            # SHOUT — the part the co-actor's action covers, the rest after
            # it, the record they pay and its second from the action's start
            step, obj, anim, actor = cont
            evc, _nx = run_step(lv2, step, dict(byi), unknown=1, streq=1)
            lift = d.action_ticks(obj, anim, actor=actor)
            cstand, clevel, crepair, _c = _step_parts_split(d, evc)
            crecs = _step_records(d, evc)
            if lift is not None and cstand is not None and crecs:
                # (the lift's own jingle records, on the co-actor's action
                # from its start: 207's n_lift, jingle on its tick 0)
                e['linked_hit_jingles'] = {actor: [_secs(t) for t in d.jingles(obj, anim, actor)]}
                # (his poll reads her animation in its own turn of the tick:
                # the tick after her action's first update where his queue
                # runs before hers — 207's lift from 4172 on the original,
                # his list built in 4173, the billboard's `enter` from 4174
                # and its record's 30 paid in 4205, the SHOUT's job in 4233)
                seen = 1 if runs_before(n, 'neighbor', actor) else 0
                # (the record's tick past her action's end is where his
                # parked reaction resumes; the rest of his parts from there)
                pays = max(0, crecs[0][1] + seen - lift)
                e.update({'linked_shout': clevel,
                          'linked_repair': round(crepair / 12.0, 6) if crepair is not None else None,
                          'linked_tail': _secs(_shout_tail(d, evc)),
                          'linked_hit': round(lift / 12.0, 6),
                          # (where it stands her: the object's `<actor>`
                          # hotspot her step's GoTo names, against the floor)
                          'linked_hit_place': _hit_place(d, obj, actor),
                          'linked_after_hit': round(max(0, cstand + seen - lift - pays) / 12.0, 6),
                          'linked_extra': crecs[0][0],
                          'linked_extra_at': round(crecs[0][1] / 12.0, 6),
                          'linked_extra_after_hit': round(pays / 12.0, 6),
                          'linked_scene': _scene_secs(_scene_span(d, ev2 + [('STEP',)] + evc, own, wk_i))})
            hs = HIT_STEPS.get(n, {}).get(item)
            if hs is not None:
                # her own steps and her run to the object of her action
                # (PCHitAfter, then PCHitRun)
                hrun = _hit_steps_run(n, d, ev2, own, wk_i, hs)
                if hrun is not None:
                    e['hit_after'] = {hs[0]: _secs(hrun[0])}
                    e['hit_run'] = {hs[0]: _secs(hrun[1])}
        out[item].update(e)
    # a TRICKED_SCENE item's linked variant: its steps run with the mobile
    # linked trick's scene too (211's cabin phone: the step tests kid_manip,
    # 0x1002fcbe — with the kid's tank on the phone's `crash`, SHOUT 1,
    # phone_loud after phone_normal; alone its `use`, SHOUT 0)
    for item in TRICKED_SCENE.get(n, ()):
        lnk = mobile_linked(n).get(item)
        if item not in out or 'linked' in out[item] or lnk not in trick:
            continue
        ev1 = _scene_step_events(n, item)
        ev2 = _scene_step_events(n, item, trick[lnk])
        if dos(ev2) == dos(ev1):
            continue
        e = _linked_entry(d, ev1, ev2)
        if e is not None:
            out[item].update(e)
    return out


def _linked_entry(d, ev1, ev2, own=None, walked=True):
    """the linked variant's keys from its flow `ev2` against the item's own
    `ev1`: its stand, SHOUT, repair, tail, scene and jingles, the item's own
    record (a record the item's variant alone plays) and the linked trick's
    (the first it does not: _step_records); None without a stand"""
    stand, level, repair, _first = _step_parts_split(d, ev2, own, walked)
    if stand is None:
        return None
    mine = set(nm for nm, _t in _step_records(d, ev1, own, walked))
    recs = _step_records(d, ev2, own, walked)
    credit = next((t for nm, t in recs if nm in mine), None)
    pays = next((t for nm, t in recs if nm not in mine), None)
    return {'linked': round(stand / 12.0, 6), 'linked_shout': level,
            'linked_repair': round(repair / 12.0, 6) if repair is not None else None,
            'linked_tail': _secs(_shout_tail(d, ev2, own, walked)),
            'linked_scene': _scene_secs(_scene_span(d, ev2, own, walked)),
            'linked_credit': round(credit / 12.0, 6) if credit is not None else None,
            'linked_jingles': [_secs(t) for t in _step_jingles(d, ev2, own, walked)],
            'linked_pays': round(pays / 12.0, 6) if pays is not None else None}


def code_moves_tricked(n):
    """{mobile item: px}: the same move after a TRICKED visit — the station's
    step run again with the tricked variants of its IsVariant pairs shown in
    the normal ones' place (the level scripts pick the first present: 207's
    sand castle with the crayfish has him splash the kid, -154; 214's
    manipulated pistol +95; 209's hot coal walks +110, then enters and
    leaves it — a placement, 0), for the items where it differs from
    code_moves; items without a tricked variant left out"""
    d = Data(n)
    lap, pairs = _paired_parts(n)
    moves = code_moves(n)
    st = LAP_START.get(n) or level_start(n)
    lv = Level(n)
    for hid, shown in LAP_PRESENT.get(n, ()):
        lv.present.discard(hid); lv.present.add(shown)
    snaps = []
    steps, _loop = walk(lv, st, bytes0=LAP_BYTES.get(n), snaps=snaps)
    events = {cur: ev for cur, ev, _nxt in steps}
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        if many:
            # a two-way station: each visit's step run with its variants
            # (201's puddle: the slip's crash_short and the left slip's)
            base = moves.get(item) or [0] * len(visits)
            per = []
            for k, v in enumerate(visits):
                i = max(i for i, _j, _p in v)
                per.append(_tricked_move(n, d, lap, events, snaps, i, base[k]))
            if per != base:
                out[item] = per
            continue
        i = max(i for i, _j, _p in visits[0])
        dx = _tricked_move(n, d, lap, events, snaps, i, moves.get(item, 0))
        if dx != moves.get(item, 0):
            out[item] = dx
    return out


def code_places_tricked(n):
    """{mobile item: (x, y), or a list per visit}: code_places after a TRICKED
    visit — the station's step run with the tricked variants of its
    IsVariant pairs shown (_tricked_move's), where it leaves a hideout
    (209's hot coal: out at 1365 px, 293 right of the coal; 213's tricked
    picnic out of the water at its `beat`, 1175 px; 212's tricked bench 75
    right — its repair's step walks him back, PCFixDepart —; 210's hedgehog
    chair back at its hotspot: 47 left out of it, and the GoTo element
    before its repair takes him back in); items without such a variant left
    out"""
    d = Data(n); g = Geometry(n)
    lap, pairs = _paired_parts(n)
    st = LAP_START.get(n) or level_start(n)
    lv = Level(n)
    for hid, shown in LAP_PRESENT.get(n, ()):
        lv.present.discard(hid); lv.present.add(shown)
    snaps = []
    steps, _loop = walk(lv, st, bytes0=LAP_BYTES.get(n), snaps=snaps)
    events = {cur: ev for cur, ev, _nxt in steps}
    trick = tricked_presence(n)
    out = {}
    for item, (many, visits) in pairs.items():
        if any(v is None for v in visits):
            continue
        per = []
        for v in (visits if many else visits[:1]):
            i = max(i for i, _j, _p in v)
            q = _tricked_place(n, d, g, lap, events, snaps, i)
            if q is None and item in trick:
                # a trick whose own objects the step tests (the tricked
                # presence, _tricked_run): 209's hot shoe — the coal in the
                # shoes, the PRESENT test's other branch out of the curtain,
                # the `burn` 70 px on and the gully's `jump`
                q = _presence_place(n, d, g, lap, snaps, i, (item,), trick)
            if q is None and item in trick:
                # ... and where the flow's later step sets his place itself
                # (PLACE: 211's boat — the ladder's `neighbor`, 351 px left
                # of the boat's and 63 under the floor line)
                lvi, byi = _row_level(n, snaps, lap[i][0])
                lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
                evf = _tricked_run(n, lvi, item, lap[i][1], trick, byi, latch=lat)
                if evf and any(e[0] == 'PLACE' for e in evf):
                    q = _place_of(d, g, evf)
            per.append(q)
        if any(x is not None for x in per):
            out[item] = per if many else per[0]
    for item, (by, more, less) in TRICKED_BY.get(n, {}).items():
        # a tricked variant another item's trick shows (214's shower with
        # the fish in the bucket): the step's GoTo hotspot and its parts'
        # translations — the `crash` leaves him 43 px left and 20 down
        if item in out or by not in trick or item not in pairs or not pairs[item][1] or not pairs[item][1][0]:
            continue
        i = max(i for i, _j, _p in pairs[item][1][0])
        lvi, byi = _row_level(n, snaps, lap[i][0])
        lv2 = Level(n)
        lv2.present = (set(lvi.present) - set(trick[by][1]) - set(less)) | set(trick[by][0]) | set(more)
        ev2, _nx = run_step(lv2, lap[i][1], dict(byi))
        ctx = {'actor': 'neighbor'}
        at = None
        for e in ev2:
            if e[0] in ('GO', 'AT'):
                obj = d.real.get(e[1], e[1]) if len(e) > 1 and e[1] else None
                q0 = g.point(obj, 'neighbor') if obj else None
                ctx['pos'] = (g.room_of(obj), q0[0], q0[1]) if q0 is not None else None
                at = ctx['pos']
            else:
                _station_parts(d, [e], ctx)
        pos = ctx.get('pos')
        if pos is not None and at is not None and pos != at:
            out[item] = (pos[1], pos[2])
    for item, (stp, shown, hidden) in TRICKED_PLACES.get(n, {}).items():
        lv2 = Level(n)
        for hid, sh in LAP_PRESENT.get(n, ()):
            lv2.present.discard(hid); lv2.present.add(sh)
        lv2.present.discard(hidden); lv2.present.add(shown)
        ev2, _nx = run_step(lv2, stp, dict(LAP_BYTES.get(n) or {}))
        if stp == 0x1003613a:
            # the leave step names no hideout: the one the bench's bar step
            # entered with the variant shown (its IsVariant's pick)
            ev2 = [('E6bd4', [shown], [])] + ev2
        q = _place_of(d, g, ev2)
        if q is not None:
            out[item] = q
    return out


# the tricked visits whose hideout leave is in a step the IsVariant swap of
# the visit's last row does not reach: {level: {mobile item: (the step, the
# variant shown, the one hidden)}} — 212's bench: its leave step 0x1003613a
# with bank_manip present leaves it (then the bull's crash and SHOUT 1);
# 210's chair: 0x1001964b with the hedgehog's picks it, enters and leaves it
# (SHOUT 0, then its GoTo element back to the chair and the repair). (213's
# tricked picnic is the lap row's own step,
# its latch set: out of the water at its `neighbor_out` and on to its `beat`)
TRICKED_PLACES = {212: {'SleepBench': (0x1003613a, 'midleft_bank_manip', 'midleft_bank')},
                  210: {'DeckChair': (0x1001964b, 'beachleft_deckchair_hedgehog', 'beachleft_deckchair')}}


def _place_of(d, g, ev):
    """the placement of the flow's last hideout leave and the translations of
    the parts from it on (code_places) — and a GoTo element's walk after it
    (213's tricked picnic: out of the water to its `beat`) —, None without
    one (_station_parts' position)"""
    if not any(e[0] in ('E6c2e', 'PLACE') for e in ev):
        return None
    ctx = {}
    _station_parts(d, ev, ctx)
    pos = ctx.get('pos')
    return (pos[1], pos[2]) if pos else None


def code_targets_tricked(n):
    """{mobile item: (x, y), or a list per visit}: the hotspot a TRICKED
    visit's GoTo walks to where the step's IsVariant picks the trick's
    object and its `neighbor` hotspot is another than the untricked one's
    (214's bouquet_manip 8 px right and 5 down, the hatch_open_manip 5 up,
    the bridge behind the opened captain door 20 up); None for the visits
    where it is the same"""
    d = Data(n); g = Geometry(n)
    lap, pairs = _paired_parts(n)
    snaps = lap_state(n)
    trick = tricked_presence(n)
    # (a scene-driven trick's objects are its SCENE_STEPS entry's: 208's
    # elephant line, whose combination tricked_presence pairs with the tap's)
    for item, spec in SCENE_STEPS.get(n, {}).items():
        if spec[1]:
            trick[item] = (set(spec[1]), set(spec[2] or ()))
    go = lambda ev: next((e[1] for e in ev if e[0] == 'GO'), None)
    out = {}
    for item, (many, visits) in pairs.items():
        if item not in trick or any(v is None for v in visits):
            continue
        per = []
        for v in (visits if many else visits[:1]):
            i = min(i for i, _j, _p in v)
            lvi, byi = _row_level(n, snaps, lap[i][0])
            lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
            # (the trick's run whatever it changes: 208's elephant_line keeps
            # the elephant's DoActions and moves its hotspot)
            ev2 = _tricked_events(n, lvi, item, lap[i][1], trick, byi, latch=lat)
            ev1, _nx = run_step(lvi, lap[i][1], dict(byi), latch=lat)
            g1, g2 = go(ev1), (go(ev2) if ev2 else None)
            p1 = g.point(d.real.get(g1, g1), 'neighbor', exact=True) if g1 else None
            p2 = g.point(d.real.get(g2, g2), 'neighbor', exact=True) if g2 else None
            per.append(p2 if (p1 is not None and p2 is not None and p2 != p1) else None)
        if any(x is not None for x in per):
            out[item] = per if many else per[0]
    return out


def code_places_linked(n):
    """{mobile item: (x, y), or a list per visit}: code_places_tricked for
    the linked variant — the visit's step run with the mobile linked trick's
    objects in the scene too (as code_stays_tricked's linked stand), where it
    leaves the actor elsewhere than the item's trick alone: 209's hot shoe
    with the gully open, its `jump` 30 px down into it (0x10020806's IsVariant
    gully / gully_open); None for the visits where it does not"""
    d = Data(n); g = Geometry(n)
    lap, pairs = _paired_parts(n)
    snaps = lap_state(n)
    trick = tricked_presence(n)
    alone = code_places_tricked(n)
    out = {}
    for item, lnk in sorted(mobile_linked(n).items()):
        if item not in pairs or item not in alone or lnk not in trick or item not in trick:
            continue
        many, visits = pairs[item]
        mine = alone[item] if many else [alone[item]]
        per = []
        for k, v in enumerate(visits if many else visits[:1]):
            i = max(i for i, _j, _p in v)
            q = _presence_place(n, d, g, lap, snaps, i, (item, lnk), trick)
            per.append(q if q != mine[k] else None)
        if any(x is not None for x in per):
            out[item] = per if many else per[0]
    # a linked flow that hands over to another step (LINKED_CONT) leaves him
    # where that step's last hideout leave does: 207's sand castle over the
    # hedgehog's towel ends at the billboard — its `enter` and `leave`
    # (0x1001513f), out at beachleft/bill's neighbor_out, 324 px left of the
    # castle's hotspot and 11 above the floor line (the oracle's run: 190 / 589
    # from the SHOUT to the mat's GoTo)
    for item, cont in sorted(LINKED_CONT.get(n, {}).items()):
        if item in out or item not in pairs:
            continue
        lv2 = Level(n)
        for hid, shown in LAP_PRESENT.get(n, ()):
            lv2.present.discard(hid); lv2.present.add(shown)
        for it in (item, mobile_linked(n).get(item)):
            if it in trick:
                shown, hidden = trick[it]
                lv2.present = (lv2.present - hidden) | shown
        evc, _nx = run_step(lv2, cont[0], {}, unknown=1, streq=1)
        q = _place_of(d, g, evc)
        if q is not None:
            many, visits = pairs[item]
            out[item] = [q] * len(visits) if many else q
    return out


def _presence_place(n, d, g, lap, snaps, i, items, trick):
    """the placement after the lap row i's step run with the tricks of
    `items` in the scene (tricked_presence: the objects each shows and
    hides), where it leaves a hideout; None where the first's trick changes
    none of the step's actions (_tricked_run) or it leaves none"""
    lv, byi = _row_level(n, snaps, lap[i][0])
    lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
    if _tricked_run(n, lv, items[0], lap[i][1], trick, byi, latch=lat) is None:
        return None
    lv2 = Level(n)
    lv2.present = set(lv.present)
    for it in items:
        shown, hidden = trick[it]
        lv2.present = (lv2.present - hidden) | shown
    ev2, _nx = run_step(lv2, lap[i][1], dict(byi), latch=lat)
    return _place_of(d, g, ev2)


def _tricked_place(n, d, g, lap, events, snaps, i):
    """the placement after the lap row i's step run with its tricked
    variants (_tricked_move), where it leaves a hideout; else None"""
    cur = lap[i][1]
    lv, byi = _row_level(n, snaps, lap[i][0])
    alts = []
    for e in events.get(cur) or []:
        if e[0] != 'IFVAR':
            continue
        cands = [c for c in e[1] if not str(c).startswith('$')]
        if len(cands) > 1 and e[2] == cands[0]:
            alts.append((cands[0], cands[1]))
    if not alts:
        return None
    lv2 = Level(n)
    lv2.present = set(lv.present)
    for pick, alt in alts:
        lv2.present.discard(pick); lv2.present.add(alt)
    # (a row the lap's walk passes as a poll: its latch set)
    lat = int(any(a == 'POLL' for _o, a, _t in lap[i][4]))
    ev2, _nx = run_step(lv2, cur, dict(byi), latch=lat)
    return _place_of(d, g, ev2)


def _tricked_move(n, d, lap, events, snaps, i, untricked):
    """the move after the lap row i's step run with the tricked variants of
    its IsVariant pairs shown (the untricked move where it has none)"""
    if True:
        cur = lap[i][1]
        lv, byi = _row_level(n, snaps, lap[i][0])
        alts = []
        for e in events.get(cur) or []:
            if e[0] != 'IFVAR':
                continue
            cands = [c for c in e[1] if not str(c).startswith('$')]
            # the untricked lap picks the first; the second is the tricked one
            if len(cands) > 1 and e[2] == cands[0]:
                alts.append((cands[0], cands[1]))
        if not alts:
            return untricked
        lv2 = Level(n)
        lv2.present = set(lv.present)
        for pick, alt in alts:
            lv2.present.discard(pick); lv2.present.add(alt)
        ev2, _nx = run_step(lv2, cur, dict(byi))
        parts = station_ticks(d, ev2, {})
        if any(a == 'leave' for _o, a, _t in parts):
            return 0
        return sum(d.translation(o, a)[0] for o, a, _t in parts)


def _paired_parts(n):
    """(the lap's rows, {mobile item: (per visit, [its parts [(row, part
    index, (object, action, ticks))] per visit, None where a pair is
    missing])}) by PAIRS[n] over the lap's parts (each part paired once, in
    the lap's order)"""
    rows, loop = lap_steps(n)
    if loop is None and n not in OPEN_LAPS:
        return [], {}
    lap = rows if loop is None else rows[loop:]
    # the steps' own ticks where the originals' runs have them (_walk_shares)
    adj = _walk_shares(n, lap)
    lap = [(r[0], r[1], r[2], r[3],
            [(o, a, (t + adj.get((k, j), 0)) if t is not None else None) for j, (o, a, t) in enumerate(r[4])])
           for k, r in enumerate(lap)]
    used = set(); out = {}

    def match(sels):
        got = []
        for sel, osuf, act in sels:
            hit = None
            for i, cur, icon, objs, parts in lap:
                if sel and not any(sel in o for o in objs):
                    continue
                for j, (o, a, t) in enumerate(parts):
                    if (i, j) in used or a != act:
                        continue
                    if o == osuf or o.endswith('_' + osuf):
                        hit = (i, j, (o, a, t)); break
                if hit: break
            if hit is None:
                return None
            used.add(hit[:2]); got.append((lap.index(next(r for r in lap if r[0] == hit[0])), hit[1], hit[2]))
        return got

    for item, sels in PAIRS.get(n, {}).items():
        if sels and isinstance(sels[0], list):
            out[item] = (True, [match(v) for v in sels])
        else:
            out[item] = (False, [match(sels)])
    return lap, out


if __name__ == '__main__':
    for n in [int(x) for x in sys.argv[1:]] or range(201, 215):
        report(n)
