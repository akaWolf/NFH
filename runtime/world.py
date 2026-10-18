"""Gameplay simulation, following the decompiled source method by method.

The references in comments are to src/Assembly-CSharp: AnimationControllerBase
(frame stepping), AnimationInstance (frame model), Pawn (movement, doors),
Item (use range), ActionManager / RoutineAction* (the routine), Door, Zone.
"""

# `this is TrickItem` in C# is true for the subclasses too
TRICK_KINDS = ('TrickItem', 'Drawing', 'Rake', 'Toilet', 'Television')

# the fresh rat both L208 priming rounds hand back to the Mouse — the
# `new Inventory(IT2_Rat, "MOUSE_NAME", "RAT2_DESC", "SNAKE_INV_NAME",
# "SNAKE_INV_DESC", "", false, true)` of Item.cs:1559 / 1582 (Inventory.cs:
# 71-81), in the port's entry shape
_RAT_ENTRY_208 = {'type': 'IT2_Rat', 'use_count': 0, 'name': 'MOUSE_NAME',
                  'desc': 'RAT2_DESC', 'wrong_zone': '', 'long': False}


import struct as _struct
import os, sys
import random
import pcprofile

# the PC's Season 1 music draws its set on a generator of its own
# (World._pc_music_set): the world's random stream stays the harness's
_PC_MUSIC_RNG = random.Random()
_f32_pack, _f32_unpack = _struct.Struct('<f').pack, _struct.Struct('<f').unpack


WAIT_EPS = 1e-6      # a WaitForSeconds / timer ends on the first frame at or past its seconds


def _f32(x):
    """round to the nearest C# float — the runtime's single-precision
    arithmetic, where it decides a tick"""
    return _f32_unpack(_f32_pack(x))[0]


def pc_room_x(zone, x):
    """a mobile x of `zone` on its PC room's floor line (Zone.pc_room: the
    zone's walking limits against the room's path1-path2)"""
    pr = zone.pc_room
    w = (zone.right - zone.left) or 1.0
    return pr['x1'] + (x - zone.left) * (pr['x2'] - pr['x1']) / w


def pc_route(level, role, zone, pos, dest, target):
    """the PC's GoTo route (GameLogic.dll fcn.1000a711 -> fcn.1000a421 /
    fcn.1000a12d; tools/pcref/lap_model_s2.Geometry.route): a Dijkstra over
    the rooms whose hop costs the Manhattan distance from the node's point to
    the near door's `<actor>` hotspot (fcn.10049e01) plus the record's
    `costs`, a hop into the target room the far door's distance to the
    target as well (fcn.1000a5b7); a room is entered at the far door's
    hotspot, the open list is kept sorted with a new node before the equal
    ones (fcn.1000a097), a known room re-parented only for a lower cost, the
    goal tested as a node is popped; the records are level.xml's in order
    (Zone.pc_room `nb`). `pos` and `target` are PC points (target None: no
    last leg). Returns the mobile hops [(zone pid, door)] — a locked or
    disabled door is no record — or None"""
    if getattr(zone, 'pc_room', None) is None or getattr(dest, 'pc_room', None) is None:
        return None
    by_name = {z.name: z for z in level.zones}
    start = {'zone': zone, 'pos': pos, 'cost': 0, 'parent': None}
    nodes = {zone.name: start}
    opn = [start]

    def insert(nd):
        k = 0
        while k < len(opn) and nd['cost'] > opn[k]['cost']:
            k += 1
        opn.insert(k, nd)
    while opn:
        nd = opn.pop(0)
        if nd['zone'] is dest:
            zs = []
            while nd is not None:
                zs.append(nd['zone'])
                nd = nd['parent']
            zs.reverse()
            hops = []
            for z1, z2 in zip(zs, zs[1:]):
                d = next((d for nb, d in level.graph.get(z1.pid, ()) if nb == z2.pid), None)
                if d is None:
                    return None
                hops.append((z2.pid, d))
            return hops
        for rec in nd['zone'].pc_room.get('nb', ()):
            fz = by_name.get(rec['zone'])
            a = rec['near'].get(role)
            b = rec['far'].get(role)
            if fz is None or a is None or b is None or getattr(fz, 'pc_room', None) is None:
                continue
            d = next((d for nb, d in level.graph.get(nd['zone'].pid, ()) if nb == fz.pid), None)
            if d is None or d.disabled or d.locked:
                continue
            c = abs(nd['pos'][1] - a[1]) + abs(nd['pos'][0] - a[0]) + rec['costs']
            if fz is dest and target is not None:
                c += abs(b[1] - target[1]) + abs(b[0] - target[0])
            ex = nodes.get(fz.name)
            if ex is not None:
                if ex['cost'] > nd['cost'] + c:
                    ex.update(cost=nd['cost'] + c, parent=nd, pos=(b[0], b[1]))
                    if ex in opn:
                        opn.remove(ex)
                    insert(ex)
                continue
            new = {'zone': fz, 'pos': (b[0], b[1]), 'cost': nd['cost'] + c, 'parent': nd}
            nodes[fz.name] = new
            insert(new)
    return None


def pc_pass_piece(p, key):
    """the part of a PCPass entry (Door.pc_pass) that times one piece of a
    Season 2 hop — 'in' (split at `nb`), 'out' (after its run along x,
    `ox`), 'straight' (`dx`, `dy`) — with the job boundaries' ticks (`jt`;
    pcprofile.s2_pass_ticks)"""
    keys = {'in': ('in', 'nb'), 'out': ('out', 'ox'), 'straight': ('dx', 'dy')}[key]
    q = {k: p[k] for k in keys if k in p}
    if key != 'straight':
        q.setdefault(key, 0)
    if key == 'out' and p.get('ox') and p.get('dx') and (p['ox'] > 0) == (p['dx'] > 0) \
            and 'enter' not in p:
        # the run along x goes on the way the straight movement came: from
        # the stand it ended in (pcprofile.s2_pass_ticks `oxs`)
        q['oxs'] = True
    jt = p.get('jt')
    if jt:
        if 'enter' in p:
            # a back door's strips last their clips: the tick the pass waits
            # after the leave (jt[1]) goes with the run back to the floor
            jt = [jt[0], 0, jt[2] + jt[1]]
        else:
            # a straight pass: the movement's first step comes in the tick of
            # the walk up's last (jt[1]) — that tick goes with the walk up,
            # and the straight movement lasts its own steps: the far room is
            # set, and the pair let go, in the tick of its last (212's stairs
            # on the original: the Mother's last step up to 748 and her first
            # along, 832, in 421; her last, 600, in 450 — and the neighbour,
            # who stood at the door behind her, off in that tick)
            jt = [jt[0] + jt[1], 0, jt[2]]
        q['jt'] = jt
    return q


class _PCStartPoint:
    """the PC start a pawn's first walk departs from (World._pc_place_start),
    or a place a flow's own steps left it at (the rush's, the fight's):
    the station-like source _pc_departure_step reads — its zone, no
    approach of its own unless given one"""
    __slots__ = ('zone', 'pc_approach')

    def __init__(self, zone, approach=None):
        self.zone = zone
        # ({role: {'x', 'px'}} where the actor stands in sight there: the
        # place the walk step's check finds it at, Pawn._pc_place)
        self.pc_approach = approach or {}


def pc_ap_tricked(ap, it):
    """the station's tricked target applies (Item.pc_approach `xt`/`pxt`):
    the step's IsVariant picks the trick's object for its GoTo while the
    trick is in the scene (214's bouquet_manip, 8 px right of the bouquet
    and 5 down; the hatch_open_manip 5 up)"""
    return 'xt' in ap and it is not None and it.tricked and not it.pc_masked


def pc_branch_of(items, it):
    """(the other item's name, the overlay keys) of the item's PC case arm
    while that item has been tricked (Item.pc_when_tricked: 107's painting
    with the dove cut loose), (None, None) where no such item has; an arm
    the class plays once after the other's trick (PCOnce: 105's window
    after the bowling ball's kick, the cases 10 and 11) is spent by the
    visit that played it (Item.pc_branch_done)"""
    # the arm once that item's trick has FIRED on him (Item.pc_when_fired:
    # 105's piano after the bowling ball's kick — Level_Piano sets its byte
    # +0x18 in the kick's branch, 0x46e203, and the piano's case 4 reads it,
    # 0x46da58: play_piano_noangry from then on), ahead of the arm of a trick
    # merely laid (the ball in the football's place: no look, case 5's lookup)
    if getattr(it, 'pc_alone_on', False) and getattr(it, 'pc_linked_alone', None):
        # the visit plays the linked item's trick alone (PCLinkedAlone: the
        # linked flow's keys for it — Routine._pc_alone_start)
        return '', it.pc_linked_alone
    for name, keys in (getattr(it, 'pc_when_fired', None) or {}).items():
        o = next((x for x in items.values() if x.name == name), None) \
            if items is not None else None
        if o is not None and (o.got_tricked or o.already_tricked):
            return name, keys
    for name, keys in (getattr(it, 'pc_when_tricked', None) or {}).items():
        if keys.get('PCOnce') and name in it.pc_branch_done:
            continue
        # (the overlay names the item; the level keys them by pid)
        o = next((x for x in items.values() if x.name == name), None) \
            if items is not None else None
        if keys.get('PCWhile') and not (o is not None and o.tricked):
            # (an arm of the trick laid, not of the trick fired: 103's candle
            # box while the cracker is in it — its take switches the box
            # back)
            continue
        if o is not None and (o.tricked or o.got_tricked or o.already_tricked):
            return name, keys
    # the arm while another item stands primed (Item.pc_when_primed: 210's
    # basket with the pool drained — the pool's Primed swaps the linked
    # flow's clips, Item.ChangeAnimation210 / TrickItem.cs:918-929, and
    # GameLogic's basket step 0x1001adcc picks pool_pool_empty's
    # `fall_empty` and SHOUT 2 by the same state)
    for name, keys in (getattr(it, 'pc_when_primed', None) or {}).items():
        o = next((x for x in items.values() if x.name == name), None) \
            if items is not None else None
        if o is not None and o.primed:
            return name, keys
    # the arm once Woody has taken another item out of the station's scene
    # (Item.pc_when_taken: 206's Fifi with her basket's blanket gone — the
    # steps take topleft/fifialone, its `take` 14 ticks for the basket's 17,
    # its `put` 15 for 18)
    for name, keys in (getattr(it, 'pc_when_taken', None) or {}).items():
        o = next((x for x in items.values() if x.name == name), None) \
            if items is not None else None
        if o is not None and (o.item_removed or not o.inventory_items):
            return name, dict(keys, PCPerVisit=True)
    return None, None


def pc_branch_key(items, it, key, default):
    """the overlay key of the item's PC case arm that plays (pc_branch), else
    `default` — the item's own value (the linked flow's keys through a
    PCWhenPrimed arm: 210's basket)"""
    br = pc_branch(items, it)
    return br[key] if br is not None and key in br else default


def pc_branch(items, it):
    """the overlay keys of the item's PC case arm (pc_branch_of), None
    where none plays"""
    return pc_branch_of(items, it)[1]


def pc_visit_ix(it, n, visit=None):
    """the entry of a per-visit list of `n` the item's visit takes (its count,
    or `visit`): round the list, and from its end back to its PCVisitFrom
    entry (Item.pc_visit_from — 107's painting: the first lap's picture, then
    paint2, paint3 and the clean with paint1 round)"""
    v = it.pc_use_visit if visit is None else visit
    f = getattr(it, 'pc_visit_from', 0) or 0
    if v < n or not 0 < f < n:
        return v % n
    return f + (v - f) % (n - f)


def pc_ap_x(ap, it):
    """a station's PC hotspot x (Item.pc_approach `x`): one value, or one
    per visit where the GoTo takes another hotspot of the object each visit
    (201's puddle: its `neighbor` hotspot for the slip, `neighborleft` for
    the left slip — GameLogic 0x1002847f, 0x10028ea6) — the visit about to
    play, the item's PCUseSeconds slot; the tricked target's (`xt`) while
    the trick is in the scene (pc_ap_tricked)"""
    tr = getattr(it, 'pc_trick_return', None)
    if tr and it.pc_return_on and tr.get('x') is not None and ap is it.pc_approach.get('Rottweiler'):
        # the run back to the tricked station and the visit it makes there
        # (PCTrickReturn `x`, `px`: the step's own GoTo — 205's nailed skis,
        # 0x10024fc2, to the guarded nailed skis' hotspot)
        return tr['x']
    x = ap.get('xt') if pc_ap_tricked(ap, it) else ap.get('x')
    if isinstance(x, list):
        return x[pc_visit_ix(it, len(x))] if x else None
    return x


def pc_ap_px(ap, it):
    """a station's PC hotspot height against its room's floor (Item.pc_approach
    `px`): one value, or one per visit where the visits' GoTos take other
    objects (205's skis: the ride's step walks to beachleft/waterski, the put
    step to the guarded skis, 5 px higher — pc_walks_s2.VISIT_OBJECTS), the
    visit about to play, the item's PCUseSeconds slot; the tricked target's
    (`pxt`) while the trick is in the scene (pc_ap_tricked)"""
    tr = getattr(it, 'pc_trick_return', None)
    if tr and it.pc_return_on and tr.get('px') is not None and ap is it.pc_approach.get('Rottweiler'):
        return tr['px']                   # (the run back's place: pc_ap_x)
    px = ap.get('pxt') if pc_ap_tricked(ap, it) else ap.get('px')
    if isinstance(px, list):
        return px[pc_visit_ix(it, len(px))] if px else 0
    return px


def pc_target(role, zone, step):
    """the PC point a path's last step walks to: a station's hotspot
    (Item.pc_approach), else the item's or the point's x on the room's floor
    line; None where the step names neither"""
    pr = getattr(zone, 'pc_room', None)
    if pr is None or not isinstance(step, dict):
        return None
    it = step.get('item') if step.get('kind') == 'item' else None
    ap = it.pc_approach.get(role) if it is not None else None
    if ap:
        return (pc_ap_x(ap, it), pr['floor'] + pc_ap_px(ap, it))
    if it is not None:
        return (pc_room_x(zone, it.x), pr['floor'])
    if step.get('x') is not None:
        return (pc_room_x(zone, step['x']), pr['floor'])
    return None


class AnimPlayer:
    """AnimationControllerBase.Refresh, one animation controller.

    Time is an accumulator: each tick subtracts dt, and crossing zero advances
    exactly one frame, then adds 1/FrameRate back (times SlowAnimationsFactor
    when the owner is slowed). An animation only loops when its InfiniteLoop
    flag is set or it was started as Looping; PlaySingleAnimation forces the
    type to Single, so inside a sequence only InfiniteLoop still loops.
    HoldOnLastFrame parks on the end frame and never finishes.
    """

    def __init__(self, sprite, sound_sink=None):
        # sprite.current None = CurrentAnimation null (AnimationControllerBase
        # .cs:13): a controller before its first SetAnimation — nothing to
        # draw or refresh (OnGUI, cs:177-188), anim is None until _set
        self.sprite = sprite
        self.by_name = {a.name: i for i, a in enumerate(sprite.anims)}
        self.mode = 'looping'            # how the current animation was started
        self.seq = []                    # AnimationSequence (state names)
        self.seq_index = 0               # SequenceIndex
        self.seq_override = None         # SetSequenceOverride, consumed at the
                                         # next PlayNextSequenceAnimation
        self.as_sequence = False         # a real PlayAnimationSequence runs —
                                         # PlaySingleAnimation-with-callback
                                         # wrappers pass as_sequence=False
        self.on_end = None
        self.acc = 0.0
        self.pat_idx = 0
        self.frame = 0
        self.slow_factor = None          # Owner.ShouldSlowAnimations hook
        self._refreshing = False         # inside a Refresh's advance (its tail resets the time)
        self._tick_frame = None          # the frame (pcprofile.FRAME) of the last update
        self.time_scale = 1.0            # the PC profile's station pace (RoutineAction._pc_use_seconds)
        self.clip_pace = None            # the profile's per-clip seconds of a use (PCClipSeconds)
        self.skip_clip = False           # the profile's clip of 0 seconds: ended on the next tick
        self.hold_clip = None            # the profile's held clip (PCWaitFor): it loops until released
        self.pc_paused = False           # the clock of a pawn the Trick Camera's scene pauses (World._pc_freeze)
        self.ignore_infinite = False     # SetIgnoreInfiniteLoop
        self.ignore_infinite_once = False
        self.sound_sink = sound_sink
        # a PlayAnimationSequence whose owner has no ActionManager ends its
        # last element twice (see _stop_single): Woody's controller
        self.double_end = False
        self._second_end = False
        self.stand_hook = None           # PawnAnimationController falls back to
                                         # a stand pose; item controllers don't
        self.busy_hook = None            # the owner is moving (a delegate that
                                         # started a move returns true)
        self._play_serial = 0            # counts _set calls: "a delegate
                                         # started an animation"
        # behavior dispatch (Actor.BehaviorPlayAnimation / OnAdvanceFrame from
        # InitializeCurrentAnimation and Refresh; the sequence-end hook is
        # Rottweiler.OnAnimationSequenceEnded's BehaviorOnAnimationSequenceEnded)
        self.on_play = []
        self.on_advance = []
        self.seq_end_hook = None
        self.last_element_hook = None    # OnLastSequenceElementPlaying
        self.show_child_hook = None      # ShowChildRenderersOnEnd (Rottweiler)
        self.seq_step_hook = None        # PlayNextSequenceAnimation's name-hacks
        self.single_end_hook = None      # the OnAnimationEnded delegate
        self._set_start()

    # -- state -------------------------------------------------------------
    @property
    def paced(self):
        """the profile paces the clips to a PC action's ticks: a time_scale
        set as a pace (pcprofile.Paced) — a pace of 1 too, a clip the
        remaster made as long as the PC's action (102's beer: TakeInventory
        1.5 s for `take`'s 18 ticks). Read as no pace, it played as the
        mobile's own — its first frame an app frame — and the stay ended 6
        frames short of its ticks"""
        return self.time_scale != 1.0 or isinstance(self.time_scale, pcprofile.Paced)

    @property
    def anim(self):
        """CurrentAnimation — None before the first SetAnimation
        (AnimationControllerBase.cs:13, 350-371)"""
        if self.sprite.current is None:
            return None
        return self.sprite.anims[self.sprite.current]

    def has(self, name):
        return name in self.by_name

    def _set_start(self):
        """AnimationInstance.SetStartFrame (AnimationInstance.cs:217-226).
        UsePattern with an empty Pattern (Anim.empty_pattern): the index
        resets and UpdateCurrentFrame writes nothing (cs:228-234), so
        CurrentFrame stays the instance default 0 — sheet frame 0"""
        a = self.anim
        if a is None:                    # no CurrentAnimation yet
            self.sprite.cur_frame = None
            return
        self.pat_idx = 0
        if a.empty_pattern:
            self.frame = 0
        else:
            self.frame = a.pattern[0] if a.pattern else a.start
        if pcprofile.is_pc() and self._refreshing and self.paced and self.acc < 0.0:
            # a paced sequence's next clip (the profile's time_scale): the
            # last frame's overrun carries into its first frame — the PC
            # stay is one count of ticks, where dropping it at each clip
            # had rounded every clip up to the app's frame (109's sleep,
            # BedIn and thirty BedSleeps: 27.45 s for 27.0)
            pass
        else:
            self.acc = 0.0
        if pcprofile.is_pc() and not self._refreshing:
            # a clip the profile paces to a PC action's ticks (time_scale, or a
            # door strip at clip_fps), started outside a Refresh: its first
            # frame lasts a frame's time as the others do, so the clip lasts
            # the action — the next Refresh would advance on its first call,
            # leaving the clip an app frame and N - 1 frame times long. A clip
            # a Refresh starts (the sequence's next) gets its frame time from
            # that Refresh's tail (ResetAnimationTime) already.
            fps = a.fps or 10.0
            frames = len(a.pattern) if a.pattern else (a.end - a.start + 1)
            eff = pcprofile.clip_fps(a.name, fps, frames)
            if self.paced:
                self.acc = 1.0 / eff             # (in doubles, tick)
                if self._tick_frame != pcprofile.FRAME:
                    # started before the controller's update of the frame (a
                    # timer's callback, a click between frames): that update
                    # is not the clip's — a clip started in a pawn's or a
                    # routine's update gets its first a frame on, and both
                    # last their ticks from the same frame (104's shout
                    # after the fire's stand: 134 frames for its 27 ticks)
                    self.acc += pcprofile.FRAME_DT * self.time_scale
            elif eff != fps:
                self.acc = _f32(1.0 / _f32(eff))
        self.sprite.cur_frame = self.frame

    def current_index(self):
        """AnimationInstance.CurrentIndex (cs:66-76) — the sound key and the
        OnAdvanceFrame argument: the pattern index under UsePattern (the
        empty pattern included), else CurrentFrame - StartFrame"""
        a = self.anim
        if a is None:
            return 0
        return self.pat_idx if (a.pattern or a.empty_pattern) \
            else self.frame - a.start

    # -- starting animations ----------------------------------------------
    def _set(self, name, mode, index=None):
        i = self.by_name.get(name) if index is None else index
        if i is None:
            raise RuntimeError('No animation found !!! State: %s, Owner: %s'
                               % (name, self.sprite.name))
        self.sprite.current = i
        self.mode = mode
        self._play_serial += 1
        self.clip_frame = pcprofile.FRAME   # the frame this clip began in (Routine.tick's records in a clip)
        self._second_end = False         # a new play ends the extra period
        if self.clip_pace is not None:
            # the PC profile's use timed per clip (PCClipSeconds): each clip at
            # the pace that lasts its PC seconds, the others at their own; a
            # clip of 0 the PC does not play — it ends on the next tick
            secs = self.clip_pace.get(name)
            mobile = self.sequence_seconds([name]) if secs else 0.0
            self.time_scale = pcprofile.Paced(mobile / secs) if (secs and mobile > 0.0) else 1.0
            self.skip_clip = secs is not None and secs <= 0.0
        self._set_start()
        # InitializeCurrentAnimation -> Owner.BehaviorPlayAnimation(name)
        for h in self.on_play:
            h(name)
        return True

    def play_single(self, name):
        """PlaySingleAnimation: type forced to Single. The pending sequence is
        left alone, exactly as SetAnimation never touches AnimationSequence —
        an interjected single resumes the sequence when it ends."""
        return self._set(name, 'single')

    def play_directly(self, name):
        """PlayAnimationDirectly -> SetAnimation(state): the animation keeps
        its own serialized type instead of being forced Single. GetAnimation
        (state) returns the FIRST entry of that name (ItemAnimationController
        .cs:41-51): L205's SandSculpture ships N2TrickItemPrimedNormal twice
        (a Looping 1 fps `castle`, then a Single 0.75 fps copy) — the first
        one is what its UseAnimationType plays."""
        i = next((k for k, a in enumerate(self.sprite.anims) if a.name == name),
                 None)
        if i is None:
            raise RuntimeError('No direct animation found !!! State: %s, '
                               'Owner: %s' % (name, self.sprite.name))
        a = self.sprite.anims[i]
        return self._set(name, 'looping' if a.type_looping else 'single', i)

    def play_looping(self, name, abort_if_playing=True):
        # PlayLoopingAnimation(state, abortIfPlaying) reads CurrentAnimation
        # only when it exists (AnimationControllerBase.cs:336-342)
        a = self.anim
        if abort_if_playing and a is not None and a.name == name \
                and self.mode == 'looping':
            return True
        self.seq = []                     # PlayLoopingAnimation: sequence = null
        self.as_sequence = False
        self.on_end = None
        return self._set(name, 'looping')

    def sequence_seconds(self, names):
        """the seconds a sequence of this sprite's animations lasts at their own rates"""
        t = 0.0
        for nm in names:
            i = self.by_name.get(nm)
            if i is None:
                continue
            a = self.sprite.anims[i]
            # an empty pattern ends on its first Refresh (AnimationInstance.
            # ReachedEndFrame, cs:197-204: Anim.empty_pattern) — one frame
            # (L101's SitSurprise, between the sofa's SitDown and SitFart)
            n = 1 if a.empty_pattern else len(a.pattern) if a.pattern else (a.end - a.start + 1)
            t += max(1, n) / float(a.fps or 10.0)
        return t

    def play_sequence(self, names, on_end=None, as_sequence=True):
        """PlayAnimationSequence: each element via PlaySingleAnimation; the
        sequence draining is what ends the owning action. as_sequence=False
        marks the PlaySingleAnimation-plus-delegate wrappers, which must not
        fire the sequence-end behavior hook."""
        names = list(names)
        if not names:
            if on_end:
                on_end()
            return False
        self.seq = names
        self.seq_index = 0
        self.on_end = on_end
        self.as_sequence = as_sequence
        self._next_seq_anim()
        return True

    def _next_seq_anim(self):
        """PlayNextSequenceAnimation (AnimationControllerBase.cs:254-299):
        consume a SequenceOverride, pull the element, advance the index, and
        null the sequence past the end — the last element's completion is what
        fires the sequence-end path."""
        if self.seq_override is not None:
            self.seq_index = max(0, min(self.seq_override, len(self.seq) - 1))
            self.seq_override = None
        if self.seq_step_hook is not None:
            self.seq_step_hook(self, self.seq_index)
        name = self.seq[self.seq_index]
        self.seq_index += 1
        if self.seq_index >= len(self.seq):
            self.seq = []                 # AnimationSequence = null
            if self.last_element_hook is not None:
                self.last_element_hook()  # OnLastSequenceElementPlaying
        self.play_single(name)

    def set_sequence_override(self, index):
        """AnimationControllerBase.SetSequenceOverride: redirects the next
        PlayNextSequenceAnimation pull; persists until consumed."""
        self.seq_override = index

    @property
    def blocking(self):
        """AnimationControllerBase.IsPlayingBlockingAnimation (cs:398-401);
        an item controller with no CurrentAnimation blocks nothing"""
        a = self.anim
        return a is not None and a.blocking

    def waiting(self):
        """diagnostic only: parked on something that cannot finish"""
        a = self.anim
        return a is not None and (a.infinite or self.mode == 'looping') \
            and not self.seq

    # -- stepping ----------------------------------------------------------
    def _reached_end(self):
        """AnimationInstance.ReachedEndFrame (cs:197-204): under UsePattern
        the index against the pattern length — an empty pattern is at its
        end at once (0 >= 0), so a single ends on its first step and a
        looping one holds sheet frame 0"""
        a = self.anim
        if a.pattern or a.empty_pattern:
            return self.pat_idx >= len(a.pattern or ())
        return self.frame > a.end

    def _advance(self):
        """AnimationInstance.AdvanceFrame (cs:206-215): a pattern animation
        takes Pattern[index] as is — UpdateCurrentFrame (cs:228-234) never
        clamps to EndFrame (4557 of the 6260 pattern animations serialize an
        EndFrame below their pattern entries: L209 FireFakir's 127-entry
        idle ships EndFrame 0), and past the last entry it leaves the last
        entry standing. A range animation steps CurrentFrame past EndFrame
        by one; Refresh (AnimationControllerBase.cs:102-142) advances and
        settles the end — loop, next element, hold, stand — in the same call,
        so that frame is drawn only when nothing switches, exactly as the
        original draws it (DrawAnimation, cs:153-170)."""
        a = self.anim
        if a.pattern or a.empty_pattern:
            self.pat_idx += 1
            if a.pattern and self.pat_idx < len(a.pattern):
                self.frame = a.pattern[self.pat_idx]
        else:
            self.frame += 1
        self.sprite.cur_frame = self.frame

    def _loop_to_start(self):
        """AnimationInstance.LoopToStartFrame (cs:186-195)"""
        a = self.anim
        self.pat_idx = 0
        if a.empty_pattern:
            self.frame = 0
        else:
            self.frame = a.pattern[0] if a.pattern else a.start
        self.sprite.cur_frame = self.frame

    def _stop_single(self):
        """StopSingleAnimation: pull the next sequence element, fire the
        sequence-end behavior hook and the callback, else
        SwitchToStandAnimation (a no-op on item controllers, the
        facing-matched stand on pawns)."""
        if self.seq:
            self._next_seq_anim()
            return
        # the end-flags run only once the queue is drained
        # (AnimationControllerBase.cs:226-233): Hide_In/BedIn/LorryEnter...
        # hide their owner, CarnivorPlantSprayTricked re-shows the acting
        # item's child renderers
        if self.anim.hide_owner_on_end:
            self.sprite.hidden = True
        if self.anim.show_child_on_end and self.show_child_hook is not None:
            self.show_child_hook()
        was_seq, self.as_sequence = self.as_sequence, False
        if was_seq and self.seq_end_hook is not None:
            # Rottweiler.OnAnimationSequenceEnded opens with
            # BehaviorOnAnimationSequenceEnded (Rottweiler.cs:448), before
            # the ActionManager.StopCurrentAction the callback stands for
            self.seq_end_hook()
        if was_seq and self.double_end and not self._second_end:
            # the last element of a PlayAnimationSequence on a controller
            # whose owner has no ActionManager — Woody's — ends twice: the
            # first end is the sequence path (StopSingleAnimation cs:239-
            # 246: ShouldStopAction, OnAnimationSequenceEnded — Pawn's
            # returns false, Woody overrides nothing — then ActionManager.
            # StopCurrentAction on a null field, the exception Unity logs)
            # which starts no animation, so the element runs one more
            # period past its end, the last pattern entry standing, and the
            # second end is the single path (cs:234-238): OnAnimationEnded
            # (Woody.OnSingleAnimationEnded: the take's InternalUse) and the
            # stand. Bench, Level214's Carpet take: TakeLow's pattern index
            # 0..5 six ticks each, then index 6 for six more, InternalUse
            # and Stand_Down at the seventh — 90 frames from TryUseItem
            # where the single-ended port took 84.
            self._second_end = True
            return
        self._second_end = False
        cb, self.on_end = self.on_end, None
        serial = self._play_serial
        if self.single_end_hook is not None:
            # OnAnimationEnded delegates: Item.OnItemAnimationCompleted and
            # Woody.OnSingleAnimationEnded's show-after restore ride here
            self.single_end_hook(self.anim.name)
        if cb:
            cb()
        # StopSingleAnimation's two tails (AnimationControllerBase.cs:234-246):
        # a real PlayAnimationSequence (ShouldStopAction, set when the last
        # element was pulled, cs:292) ends in OnAnimationSequenceEnded /
        # StopCurrentAction and never stands; a single ends in
        # SwitchToStandAnimation unless one of its delegates returned true —
        # the arms that return true all start something (an animation, the
        # stored-click replay's move, the finish, the FearShort→FearRepeat
        # loop, Woody.cs:330-353), so "handled" is: a play happened during
        # the delegates or the owner is on the move
        if not was_seq and self.stand_hook is not None \
                and self._play_serial == serial \
                and not (self.busy_hook is not None and self.busy_hook()):
            name = self.stand_hook()
            if name and self.has(name):
                self.play_looping(name)

    def tick(self, dt):
        """AnimationControllerBase.OnGUI (cs:172-189): Refresh — the whole
        time/frame step — runs only for a controller that is not Hidden
        (`!Hidden && Event.current.type == Repaint`, cs:177). A hidden pawn
        or item stands still on its frame: Olga under HideOwnerDuringUse
        never finishes her own use sequence, and Level205/210's mat use
        ends only through the item's sequence delegate
        (Olga.OnItemAnimationSequenceEnded); a pawn hidden by a door pass or
        PawnToHideDuringUse resumes where it stopped. A controller with no
        CurrentAnimation refreshes nothing either (cs:179-185: both Refresh
        arms need `CurrentAnimation != null`)."""
        self._tick_frame = pcprofile.FRAME
        if self.sprite.hidden or self.sprite.current is None:
            return
        if self.pc_paused:
            # the held clock of an actor the PC's scene pauses (flag
            # 0x100000: its queue runner fcn.100492a8 runs no job, so a
            # timed stay's bar, fcn.1000b154's object, counts no tick —
            # 214's Mother asleep in her chair through his hatch fall,
            # 13.6 s) and of the item whose clips time that actor's stay
            # (World._pc_freeze)
            return
        if self.skip_clip:
            # a clip the PC does not play (clip_pace 0): the sequence goes on
            # — in this frame, the clip after it has it for its first (a
            # skipped clip is none of the stay's time: 210's Mother sat down
            # a frame late into her bar, MotherSleepPillow before its sleeps)
            self.skip_clip = False
            serial = self._play_serial
            self._stop_single()
            if self._play_serial == serial or self.skip_clip or self.sprite.hidden \
                    or self.sprite.current is None or self.pc_paused:
                return
        # animationTime is a C# float (AnimationControllerBase.cs:17), and
        # so is Time.deltaTime: 0.5f - 30 * 0.016666668f lands below zero on
        # the 30th tick, where the same sums in doubles leave +1e-17 and
        # cost a 31st — one frame per sheet frame, 61 ticks for a 60-tick
        # BedSleep, 49 for a 48-tick use element (tools/livediff/README.md)
        if self.paced:
            # the profile only; the mobile path keeps its floats. A paced
            # clip counts in doubles: the stay is whole PC ticks, and the
            # floats' rounding of each step — one way all along, 6e-8 of
            # the stay — passed TIMER_EPS on a long one (101's sofa, 14 s:
            # 841 frames for its 840)
            self.acc = self.acc - dt * self.time_scale
        else:
            self.acc = _f32(self.acc - _f32(dt))
        eps = pcprofile.TIMER_EPS if pcprofile.is_pc() else 0.0
        if self.acc > eps:
            # (the PC profile: a frame paced to whole PC ticks ends on the
            # frame they are reached, not a float residue later)
            return
        a0 = self.anim
        while True:
            self._refresh_frame()
            # a clip paced past a frame an update (the profile's time_scale:
            # a PC stand shorter than the mobile clip's frames at 60 a second
            # — 107's drawing, 50 frames in 2 ticks) takes the frames its
            # time covers in the same update, where Refresh's one frame an
            # update had stretched it (0.83 s for 0.17)
            if not (pcprofile.is_pc() and self.paced) or self.acc > eps \
                    or self.anim is not a0 or self.sprite.hidden or self.sprite.current is None \
                    or self.skip_clip:
                return

    def _refresh_frame(self):
        """one Refresh: the frame's sounds, AdvanceFrame, the advance hooks,
        the end check and the next frame's time (AnimationControllerBase.cs)"""
        a = self.anim
        if self.sound_sink:
            idx = self.current_index()
            for frame, name in a.sounds:
                if frame == idx:
                    self.sound_sink(name)
        self._refreshing = True
        self._advance()
        # Refresh: Owner.BehaviorOnAdvanceFrame(CurrentAnimation.CurrentIndex),
        # right after AdvanceFrame and before the end check
        if self.on_advance:
            idx = self.current_index()
            for h in self.on_advance:
                h(idx)
        if self._reached_end():
            looping = ((a.infinite and not self.ignore_infinite)
                       or self.mode == 'looping'
                       or (self.hold_clip is not None and a.name == self.hold_clip))
            if looping:
                self._loop_to_start()
            else:
                if a.infinite and self.ignore_infinite_once:
                    self.ignore_infinite_once = self.ignore_infinite = False
                    if os.environ.get('NFH_LOOP_LOG'):
                        print('LOOP once consumed by clip %s' % a.name, flush=True)
                elif a.infinite and self.ignore_infinite and os.environ.get('NFH_LOOP_LOG'):
                    print('LOOP clip %s ends under ignore_infinite' % a.name, flush=True)
                if a.hold:
                    if not (a.pattern or a.empty_pattern):   # !UsePattern
                        self.frame = a.end
                        self.sprite.cur_frame = a.end
                    # held: never advances the sequence (Refresh does the same)
                else:
                    self._stop_single()
        fps = self.anim.fps or 10.0
        if pcprofile.is_pc():
            # the pawns' door clips at the rate that lasts the PC door action's
            # ticks (pcprofile.clip_fps: Season 1), a frame a tick otherwise
            frames = len(a.pattern) if a.pattern else (a.end - a.start + 1)
            fps = pcprofile.clip_fps(a.name, fps, frames)
        # ResetAnimationTime (cs:144-150): `1f / FrameRate` in single
        # precision, the slow factor likewise
        if pcprofile.is_pc() and self.paced:
            self.acc = self.acc + 1.0 / fps      # (a paced clip: in doubles, tick)
        else:
            self.acc = _f32(self.acc + _f32(1.0 / _f32(fps)))
        if self.slow_factor:
            self.acc = _f32(self.acc * _f32(self.slow_factor))
        self._refreshing = False


class Pawn:
    """Pawn movement: 2D dominant-axis walking along the floor line, portal
    climbs for walk-up doors and items."""

    IDLE, WALK = 'idle', 'walk'
    DOOR_CLIMB, DOOR_ANIM, DESCEND, ITEM_CLIMB = \
        'door_climb', 'door_anim', 'descend', 'item_climb'
    MOVING = (WALK, DOOR_CLIMB, DESCEND, ITEM_CLIMB)   # the states that integrate

    def __init__(self, level, sprite, zone, spec=None, player=None, role='Woody'):
        self.level = level
        self.sprite = sprite
        self.anim = player or AnimPlayer(sprite)
        self.zone = zone
        self.role = role
        spec = spec or {}
        self.speed = spec.get('speed') or 0.0
        self.speed_sneaking = spec.get('speed_sneaking') or 0.0
        self.force = spec.get('force') or 0.0
        self.door_force = spec.get('door_force') or 0.0
        self.door_delta = spec.get('door_delta') or (0.0, 0.0)
        self.height_delta = spec.get('player_height_delta') or 0.0
        self.zone_threshold = spec.get('zone_level_threshold') or 0.0
        self.item_threshold = spec.get('item_use_height_threshold') or 0.0
        self.extra_delta_height = spec.get('extra_delta_height') or 0.0
        self.portal_up = spec.get('portal_up')
        self.portal_down = spec.get('portal_down')
        self.portal_run_up = spec.get('portal_run_up')
        self.portal_run_down = spec.get('portal_run_down')
        # Rottweiler's anger meter (fields on the pawn, Rottweiler.cs:50-56)
        self.angry_meter = 0.0
        self.angry_decay = spec.get('angry_decay') or 0.0
        self.angry_max = spec.get('angry_max') or 100.0
        self.can_decrease_angry = True
        self.angry_count_ticks = 0
        # the PC profile's Season 1 rage (game.exe's level state, +0x70
        # current / +0x78 hold / +0x84 the level's angrytime, in 1/12 s
        # ticks — pcprofile.s1_rage_*); rage_max 0 means the mobile meter
        self.rage_max = spec.get('rage_max') or 0
        self.rage_decay_tick = spec.get('rage_decay_tick') or 0   # the PC Season 2 decay per tick
        # the PC Season 2 level status's byte +0x28: set by the credit that
        # overflows the gauge (fcn.1000140b, 0x10001500), never cleared —
        # every SHOUT after it plays the freakout (pcprofile.s2_reaction_seconds)
        self.pc_rage_full = False
        self.pc_hit_secs = None          # the PC's seconds for this pawn's hit on him (the trick item's PCHitSeconds)
        self.pc_hit_place = None         # ... and where it stands her: 'beside' him or the PC [x, px] (PCHitPlaceLinked)
        self._pc_hit_early = None        # the trick item her run to him has started for ahead of his flow's end
        self.pc_hit_tail = 0.0           # the PC's ticks from the hit's end to his shout (S2_HIT_TAIL_TICKS)
        self.rage_current = 0
        self.rage_hold = 0
        self.rage_bonus = False          # the flag of the last trick (+0x7c)
        self.rage_acc = 0.0              # seconds toward the next 1/12 s tick
        # the Season 1 rage from the last fire (pcprofile.s1_rage_at): its
        # amount right after it and its world time — the ticks since counted
        # from it, the PC's fire falling on a tick
        self.rage_amount = 0
        self.rage_fire_t = None
        self.tricked_aux = False         # Rottweiler.TrickedAux: set at cs:652,
                                         # cleared by every Item.Fix (Item.cs:2065)
        self.sneaking = False
        self.sneak_toggle = False        # Woody.MbSneakToggle
        self.in_urgent = False           # Pawn.InUrgentMove
        self.pc_run = False              # the PC case's run gait (Routine._pc_runs)
        self.pc_run_hit = False          # the next hit-pawn run is the PC script's run
        self.pc_hit_run_secs = None      # ... lasting the PC's seconds (the trick item's PCHitRun)
        self.movement_paused = False     # Pawn.MovementPaused
        self.exit_confirmation_shown = False   # Pawn.ExitConfirmationShown
        self.waiting_for_exit_confirmation = False  # WaitingforExitConfirmation
        self.hiding = False              # Woody.Hiding (SetHidden override)
        self.min_door_distance = spec.get('min_door_distance') or 0.0
        self.hiding_item = None
        self.is_warping = False          # Pawn.IsWarping, set by door transit
        self._warped = False             # the far door's placement done (PC: at its clip's start)
        self._warp_old = None
        self._warp_hooked = False
        # the PC profile's Season 2 door pass (Door.pc_pass): (near door,
        # pace u/s) of the transition being walked, and the pace of a back
        # door's climb or descent
        self._pc_pass = None
        self._pc_climb_pace = None
        # (start y, climb u to the `<actor>` hotspot) of a back door's climb
        # whose pair is taken up it (_pc_claim_marks' `pc_claim_up`)
        self._pc_climb_claim = None
        # (stretch, pace u/s or None for a snap) of the floor stretch being
        # walked (_pc_floor_marks), and the PC-timed pace of the frame's movement
        self._pc_floor = None
        self.pc_pace = None
        # the door pair the pawn's PC door-pass step holds (_pc_claim_pair)
        self._pc_claimed = None
        # the PC profile's Season 2 stations (Item.pc_approach): the station
        # the pawn stands at (its PC hotspot x, height, and where the pawn
        # stood), the PC x a path leaves from when it goes to the same PC
        # point, and the seconds spent on a timed step (`pc_secs`)
        self._pc_depart = None
        self._pc_from_ms = None          # Season 2: the stand the walk's first step leaves, on the floor line
        self._pc_at = None               # Season 2: the PC x of the floor point his last walk ended on (_next_step)
        self._pc_freeze_gen = 0          # the scene pauses taken so far (World._pc_freeze)
        self.pc_order = spec.get('pc_order')   # Season 2: his place among the level's actors, the order of a tick (PCOrder)
        self.pc_start_tick = None        # Season 2: the tick of the actor's script's first GoTo (PCStart `tick`)
        self._pc_from_x = None
        self._pc_step_t = 0.0
        self._pc_hold_t = 0.0
        # the PC profile's Season 1 walk (Pawn._pc1_marks): the PC point the
        # pawn stands at with where it stood when it got there (zone pid, x, y)
        self._pc1_at = None
        # ... and the last door pass's far point, kept when its path goes on:
        # a path cut there (an urgent's run arriving in the room) leaves him
        # on it
        self._pc1_door_at = None
        # the PC profile's Season 2 catch (World._pc_s2_sees): the catcher's
        # flag 4 (Item.pc_hideout) with the use it belongs to, whether it
        # outlives that use, the clip last read; Woody's hideout leave clip
        self.pc_flag4 = False
        # the PC profile's Season 1 neighbour in 109's bed, its one
        # neighbor_hideout (level_pig's objects.xml): flag 4 from the enter
        # (fcn.004737a0, 0x473965) to the leave (fcn.00473a60), and the
        # noise wake's leave running (RoutineState.pc_wake_from_bed)
        self.pc_bed = False
        self.pc_bed_waking = False
        self.pc_bed_noise = False        # a noise's `wakeup` is on its way (World._pc_bed_noise)
        self._pc_use = None
        self._pc_keep = False
        self._pc_clip = None
        self._pc_flag4_frame = None      # the frame the flag last changed in (World._pc_flag4_seen_clear)
        self._pc_use_frame = 0           # the frame the hideout's use began in (World._pc_inside_seen)
        self._pc_clear_at = None         # the frame a hideout's timed clear falls in (PCHideout `clear_after`)
        self._pc_leave_anim = None
        self.velocity = (0.0, 0.0)       # Pawn.Velocity — a field that
                                         # outlives the frame (cs:855-880)
        self._pc_point_x = None          # the PC x of the floor point the next walk ends at (_pc_floor_marks)
        self._pc_path_secs = None        # the PC seconds of the next walk as a whole (pc_time_path), set by a level script
        self._item_snap = None           # MoveToItem's head, deferred one
                                         # frame past TryUseItem (cs:1735)
        self.pos_snap = False            # marks the frame of a legal position
                                         # snap (tests/invariants.py reads it)
        # the NFH2 walk-through pathing state (Pawn.cs:150-183)
        self.nfh2 = spec.get('nfh2') or False
        # the PC profile's Season 1 neighbour's animation by name, game.exe's
        # actor +0x3c (Pawn.pc1_pose): `ms` as the actor is made (fcn.0043ab40,
        # 0x43ae7d), `mg` while a mover walks him, the standing one of its
        # last move's facing as it arrives, a door pass's or an action's next
        # — a mover's first move takes its `start` px from ms1 / ms3 alone
        # (pcprofile.s1_start_ok); None where the profile does not know it.
        # Woody's too: `start` as the level opens (his entrance's action,
        # 0x471503), then his actions' next animations (Item.pc_woody_next:
        # `smile` after a trick, the object's own ms0 / ms3 / ms1 after a
        # take, `inv` in a hideout and ms2 out of it) and ms2 after an idle
        # clip — the originals' runs: his first move from ms3 leftwards 29
        # px (the walk's 17 and the 12), from ms0, ms2, smile, inv, start
        # and against the facing 17
        self._pc1_posed = pcprofile.is_pc() and not self.nfh2 and not pcprofile.SEASON2 \
            and role in ('Rottweiler', 'Woody')
        self.pc1_anim = ('ms' if role == 'Rottweiler' else 'start') if self._pc1_posed else None
        self._move_frame = None          # the frame (pcprofile.FRAME) whose movement step has run
        self.pc_replay = False           # the route being laid is a held-back click's replay (the frame loops)
        self.pc_acting = None            # Woody's action under way: its clips' names (World._woody_try_use)
        self._pc_take_until = None       # Season 2: the frame his pick-up's lock lasts to (pcprofile.S2_WOODY_TAKE_TAIL_TICKS)
        self._pc_unlock = None           # the unlock a use follows in one click (World.woody_prime)
        # the walk under way is a Season 1 reaction's GOTO step (goto_item)
        self._pc1_reaction_goto = False
        self.adjacent_zones = spec.get('adjacent_zones') or False
        self.passing_complex = False     # Pawn.PassingComplexMove
        self.done_passing = False        # Pawn.DonePassingToOtherZone
        self.go_zone = None              # Pawn.GoZone
        self.door_clicked = None         # Pawn.DoorClicked
        self.item_aux = None             # Pawn.ItemAux
        self.flag_aux = False            # Pawn.FlagAux
        self.y_neg = 0.0                 # NewWoodyPositionYNegative
        self.y_pos = 0.0                 # NewWoodyPositionYPositive
        self.transition_enter = None     # Pawn.TransitionEnter
        self.check_for_neighbour = False  # Pawn.CheckForNeighbour
        self._last_zone2 = zone          # Pawn.lastZone2
        self._move_index = -1            # Pawn.MoveIndex (per-route step count)
        # BuildPathToTarget's door-at-once pre-arm (Pawn.cs:744-780): PortalMove
        # armed before any walk, and UseDoorAtOnce (Pawn.cs:139, 752, 771,
        # consumed 1391-1396 / 1412-1416); the pass states stand in for the
        # rest of PortalMove's life
        self.portal_move = False         # Pawn.PortalMove (the pre-arm only)
        self.use_door_at_once = False    # Pawn.UseDoorAtOnce
        self.wrong_zone_tooltip = False  # Pawn.WrongZoneDescritionTooltip
        # MovePath.Steps[MoveIndex].Target of an item step: what TryUseItem
        # and the dexterity retry use (Woody.cs:214-222, 515)
        self.use_target = None
        # the neighbour's walking props (Rottweiler.cs:75-107): each swaps the
        # walking animation set in UpdateWalkingAnimation
        self.feel_sick = False           # Pawn.FeelSick
        self.holding_cake = False        # Rottweiler.HoldingCake
        self.has_fifi = False            # Rottweiler.HasFifi
        self.has_bowling = False         # Rottweiler.HasBowlingBall
        self.has_skates = False          # Rottweiler.HasSkates
        self.alarm_postponed = False     # Rottweiler.AlarmPostponed
        self.is_using_toilet = False     # Rottweiler.IsUsingToilet
        self.normal_pos_aux = False      # Rottweiler.NormalPosAux
        self.item_to_ignore_next_time = None  # Rottweiler.ItemToIgnoreNextTime
        self.show_coins = False          # Rottweiler.ShowCoins
        # Olga's shared animation-instance stores (Olga.cs:12-18) and the
        # L211 toilet delay (Olga.cs:10)
        self.olga_aux_anim = None        # animationAuxOlga
        self.olga_workout_anim = None    # animationWorkoutOlga
        self.olga_wait_picnic_anim = None  # animationWaitPicnicOlga
        self.olga_workout2_anim = None   # animationWorkoutOlga2
        self.delay_toilet_211 = 0.0      # DelayToiletBehavior211
        self.toilet_action = spec.get('toilet_action') or {}
        # the alerter/notice run and the phone answer templates
        # (Rottweiler.SurpriseActionFar cs:26, AlarmAction cs:62)
        self.surprise_far_action = spec.get('surprise_far_action') or {}
        self.alarm_action = spec.get('alarm_action') or {}
        self.wait_in_fear_anim = spec.get('wait_in_fear_anim') or 'WaitInFear'
        self.hit_pawn_action = spec.get('hit_pawn_action') or {}
        self.behaviors = []              # Actor.Behavior + SecondaryBehaviors
        self.routine_behavior = None     # Pawn.RoutineBehavior
        self.walk_hook = None            # Rottweiler.UpdateWalking's notice run
        self.notice_near_distance = spec.get('notice_near_distance') or 0.03
        # the Kid pawn's flags (Kid.cs:19-23)
        self.kid_start_crying = False
        self.kid_using_remote = False
        self.kid_remote = False
        self.is_sleeping = spec.get('is_sleeping') or False
        self.hud_blind = False           # ProgressBar.PlayPawnBlindAnimation
        self.hud_disable_think = False   # HUD.Disable*ThinkBubble
        # the dexterity minigame's Woody flags (Woody.cs:158-178)
        self.in_dexterity = False        # Woody.InDexterity
        self.dexterity_done = False      # Woody.DexterityDone
        self._pc_dex_retry = None        # the frame the PC game's won use goes on in (DexterityState._win)
        self._pc_dex_arming = False      # the PC's game is made in the next frame (World._dexterity_gate)
        self.dexterity_aux = False       # Woody.DexterityAux (the retry one-shot)
        self.mouse_click_after_dexterity = False
        self.frozen = False              # Woody.Frozen
        self.ignore_woody = spec.get('ignore_woody') or False
        self.fear_left = spec.get('fear_left') or 'FearLeft'
        self.fear_right = spec.get('fear_right') or 'FearRight'
        self.win_animation = spec.get('win_animation')
        self.lose_animation = spec.get('lose_animation')
        self.hello_animation = spec.get('hello_animation')
        self.hello_animation_nfh2 = spec.get('hello_animation_nfh2')
        self.exit_confirm_message = spec.get('exit_confirm_message') or ''
        self.idle_animations = spec.get('idle_animations') or []
        self.idle_threshold = spec.get('idle_threshold') or 30.0
        self.animations_in_progress = False  # Pawn.AnimationsInProgress
        self.postponed_alerter = None        # Woody.PostponeAlert + Alerter
        self.stored_input = None             # Woody.StoreBlockedInput
        # Pawn.FinishedEntrance is serialized (Pawn.cs:119): the S1 levels
        # ship Woody's FALSE and the entrance's blocking end flips it
        # (Woody.cs:304-312); every S2 level ships TRUE — no walk-in, no
        # Hello (Woody.cs:191, 223-231; Pawn.cs:1064-1067). Everyone else
        # starts finished (the field never gates them).
        self.finished_entrance = bool(spec.get('finished_entrance', False)) \
            if role == 'Woody' else True
        self.was_hiding = False              # Woody.WasHiding (Unhide sets)
        self.last_hiding_item = None         # Woody.LastHidingItem
        self.at_door_location = False        # Pawn.AtDoorLocation
        self.last_exit_door = None           # Pawn.LastExitDoor
        self.rott_last_door = None           # Pawn.RottLastDoor (cs:153): the
                                             # Rottweiler's copy of the last
                                             # entered door, never cleared
                                             # (AdvanceToNextMove clears only
                                             # LastExitDoor, cs:1059-1062)
        self.medium_laughs = spec.get('medium_laughs') or []
        self.big_laughs = spec.get('big_laughs') or []
        self.run_force = spec.get('run_force') or 0.0
        self.run_door_force = spec.get('run_door_force') or 0.0
        self.hit_action = spec.get('hit_action') or {}
        self.animal_tutorial = bool(spec.get('animal_tutorial'))
        self.nfh2 = bool(spec.get('nfh2'))       # Woody.NFH2Path
        self.grab_action = spec.get('grab_action') or {}
        self.use_fixing_action = spec.get('use_fixing_action') or {}
        self.fixing_item = None          # Rottweiler.FixingItem (the carried tool)
        self.stand = spec.get('stand') or {}
        self.default_anim = spec.get('default')
        self.state = self.IDLE
        self.facing = 'Left'
        self.hidden = False
        self.input_locked = False        # Woody.InputLocked (the entrance)
        self.pc_frozen = False           # paused by a scene under the PC's Trick Camera (World._pc_freeze)
        self.pc_wait = None              # the paused walker's `wait` loop and the frame it stands in for (World._pc_wait)
        self.steps = []
        self.on_arrive = None
        self._step = None
        self._step_sign = None
        self._step_sign_y = None
        self._exit_door = None
        self._pc1_pass_end = None        # the PC profile's Season 1 pass: World.time of its end
        self._pc1_pass_after = []        # strips of the pass begun in its last tick (_transit_animations)
        self.world = None                # set by World, for zone reactions
        self.anim.stand_hook = self._switch_to_stand
        self.anim.busy_hook = lambda: self.state != self.IDLE
        start = self.default_anim if self.default_anim and \
            self.anim.has(self.default_anim) else self._stand_name()
        if start:
            self.anim.play_looping(start)

    def _stand_name(self):
        """PawnAnimationController.SwitchToStandAnimation's pose pick
        (PawnAnimationController.cs:99-134): a Looping current animation
        resolves through AnimState — the Walk/Stand/Run/RunWC families by
        their facing, WaitWatch and WaitInFear stay themselves; a Single
        current animation (a bare single that just ended, an idle pose, a
        sequence element) resolves through PrevAnimState — whose only write
        (cs:165-172) sits behind a `Type == Looping` test that the strict
        Single lookup of PlaySingleAnimation (cs:137-151) can never satisfy,
        so it stays the enum default Walk_Down and every such switch plays
        StandDownAnimation. (A Looping animation outside those families
        throws "Stand with nothing before" in the original; the port keeps
        the last facing's stand there.)"""
        if self.anim.mode == 'single':
            name = self.stand.get('Down', 'Stand_Down')
            return name if self.anim.has(name) else None
        cur = self.anim.anim.name
        if cur in ('WaitWatch', 'WaitInFear'):
            return cur
        # the switch reads the direction off the current looping name —
        # Walk_/Stand_/Run_/RunWC + Down/Left/Right/Up (cs:102-125)
        facing = self.facing
        for fam in ('Walk_', 'Stand_', 'Run_', 'RunWC'):
            if cur.startswith(fam) and cur[len(fam):] in ('Down', 'Left',
                                                          'Right', 'Up'):
                facing = cur[len(fam):]
                break
        name = self.stand.get(facing, 'Stand_' + facing)
        if self.anim.has(name):
            return name
        if self.default_anim and self.anim.has(self.default_anim):
            return self.default_anim
        return None

    def _switch_to_stand(self):
        """PawnAnimationController.SwitchToStandAnimation's Woody head
        (PawnAnimationController.cs:86-95): every stand switch while
        DonePassingToOtherZone && NFH2Path drops GoZone, DoorClicked and the
        flag itself — what disarms the y-tracker after a path, a held
        transition wait or an interposed use. Returns the stand pose name
        (the base's facing switch, cs:98-134)."""
        if self.role == 'Woody' and self.done_passing and self.nfh2:
            self.go_zone = None
            self.door_clicked = None
            self.done_passing = False
        return self._stand_name()

    def _stand(self):
        """SwitchToStandAnimation as a call: the clears plus the pose"""
        st = self._switch_to_stand()
        if st:
            self.anim.play_looping(st)

    def set_hidden(self, hidden):
        """Pawn.SetHidden sets AnimController.Hidden (Pawn.cs:1464-1467);
        Woody's override flips Hiding instead (Woody.cs:1086-1089)."""
        self.hidden = hidden
        if self.role == 'Woody':
            self.hiding = hidden
        else:
            self.sprite.hidden = hidden

    def _walk_anim(self, direction):
        """the walking animation per prop state: Rottweiler.
        UpdateWalkingAnimation picks WC / Run / Pie / Bowling / Fifi / Ski
        sets (Rottweiler.cs:939-1030); Woody runs unless sneaking
        (Woody.cs:886-937); Mother and Olga run in an urgent move
        (Mother.cs:183-234, Olga.cs:41-92); the base pawn walks
        (Pawn.cs:1161-1190)."""
        if self.role == 'Rottweiler':
            if self.feel_sick:
                return 'RunWC' + direction
            if self._pc_gait() == 'run' or \
                    (self.in_urgent and not self._pc_walking_urgent()):
                return 'Run_' + direction
            if self.holding_cake:
                return 'WalkPie_' + direction
            if self.has_bowling:
                return 'WalkBowling'
            if self.has_fifi:
                return 'FifiWalk' + direction
            if self.has_skates:
                return 'SkiWalk1' if direction == 'Right' else 'SkiWalk2'
            return 'Walk_' + direction
        if self.role == 'Woody':
            return ('Walk_' if self.sneaking else 'Run_') + direction
        if self.role in ('Mother', 'Olga') and (
                self._pc_gait() == 'run'
                or (self.in_urgent and not self._pc_walking_urgent())):
            return 'Run_' + direction
        return 'Walk_' + direction

    def _pc_gait(self):
        """the Season 1 neighbour's gait under the profile (pcprofile.
        GAIT_PX_PER_TICK): the run on an urgent the PC case runs
        (Routine._pc_runs), the bowling ball's carry (105's case 11 sets
        gait 4 before the GoTo to the window, game.exe 0x46e4d3; the
        mobile's HasBowling), else the walk"""
        if self.role not in ('Rottweiler', 'Mother', 'Olga') or not pcprofile.is_pc():
            return 'walk'
        if self.in_urgent and self.pc_run:
            return 'run'
        if self.has_bowling and not pcprofile.SEASON2:
            return 'bowling'
        return 'walk'

    def _pc_walking_urgent(self):
        """an urgent the PC walks (its gait left at mg: 111's vacuum and
        carpet; Season 2's hits of Olga and the Mother) shows the walk set
        under the profile, as it moves at the walk records (Routine._pc_runs)"""
        return pcprofile.is_pc() and not self.pc_run

    def _portal_up_anim(self):
        """Rottweiler.GetPortalUpAnimation (Rottweiler.cs:398-413); Woody
        climbs with PortalSneakUpAnimation while sneaking (Woody.cs:961-968)
        — the private field's initializer Walk_Up (Woody.cs:64)"""
        if self.role == 'Rottweiler':
            if self.feel_sick:
                return 'RunWCUp'
            if self._pc_gait() == 'run' or \
                    (self.in_urgent and not self._pc_walking_urgent()):
                return self.portal_run_up or 'Run_Up'
            if self.has_fifi:
                return 'FifiWalkUp'
        if self.role == 'Woody' and self.sneaking:
            return 'Walk_Up'
        return self.portal_up

    def _portal_down_anim(self):
        """Rottweiler.GetPortalDownAnimation (Rottweiler.cs:415-434); Woody
        descends with PortalSneakDownAnimation while sneaking (Woody.cs:952-
        959) — the private field's default, AnimationState 0 = Walk_Down
        (Woody.cs:66, AnimationState.cs:3)"""
        if self.role == 'Rottweiler':
            if self.feel_sick:
                return 'RunWCDown'
            if self._pc_gait() == 'run' or \
                    (self.in_urgent and not self._pc_walking_urgent()):
                return self.portal_run_down or 'Run_Down'
            if self.has_fifi:
                return 'FifiWalkDown'
            if self.has_skates:
                return 'SkiWalk2'
        if self.role == 'Woody' and self.sneaking:
            return 'Walk_Down'
        return self.portal_down

    # -- geometry ----------------------------------------------------------
    def floor_y(self, zone=None):
        """Helpers.GetDefaultZoneY: zone y + HeightDelta + PlayerHeightDelta"""
        z = zone or self.zone
        return z.ty + z.height_delta + self.height_delta

    def at_zone_y(self):
        """Pawn.IsPawnAtZoneY"""
        return abs(self.sprite.y - self.floor_y()) < 0.1

    def freeze(self):
        """Woody.Freeze (Woody.cs:993-997): Frozen — CheckMouseClick drops
        the clicks (cs:637) — and PauseMovement, so a walk in progress
        stops where it is (L201's second tutorial freeze caught Woody at
        the foot of the stairs, 5.12, on the original; the port walked on
        to the click's 4.02)"""
        self.frozen = True
        self.movement_paused = True

    def unfreeze(self):
        """Woody.UnFreeze (Woody.cs:999-1003): Frozen off, UnPauseMovement"""
        self.frozen = False
        self.movement_paused = False

    def door_target(self, door):
        """Item.GetTargetLocation (Item.cs:2010-2050): transform +
        DeltaLocation + the per-pawn door delta"""
        pd = door.pawn_deltas.get(self.role, (0.0, 0.0))
        return door.x + door.dx + pd[0], door.y + door.dy + pd[1]

    def pc_room(self):
        """the PC's room pointer the Season 2 catch compares (fcn.1003f573 ->
        fcn.10040a7d): none from a pass's `<actor>_in` to its `<actor>_out` —
        the straight movement or the enter and leave clips set it to none
        (fcn.100037f8, fcn.10003647) and the far room is set at `_out`
        (fcn.10003454) — i.e. on a hop's steps up to the transfer
        (_pc_hop_steps) less the `out` run stood before one, and inside a back
        door's clips (is_warping); else the zone. The pass's movement sets
        it in its first update: a hop's step made the current one in the
        last frame of the tick before is not under way yet (201 on the
        original: Woody at the door's `woody_in` in 2718, the director's
        poll of his room passing in 2719)"""
        if self.is_warping:
            return None
        s = self._step
        if s is not None and s.get('pc_hop') is not None and s.get('pc_hop_on') and self.state == self.WALK \
                and not (s.get('pc_prehold', 0.0) > 0.0 and self._pc_hold_t < s['pc_prehold'] - 1e-9):
            return None
        return self.zone

    def moving_to_adjacent_zone(self):
        """Pawn.IsMovingToAdjacentZone = TransitionMove: the current path
        step heads through a Transition door (Pawn.cs:1281-1283, 1712)."""
        s = self._step
        return (s is not None and s.get('kind') == 'door'
                and s['door'].is_transition
                and not s['door'].complex_move)

    def at_use_range(self, it):
        """Item.IsAtUseRange (Item.cs:2270-2293) — the walk-phase check, with
        the x term; the walk-up y-arm is skipped for the DontUseOn pawn and
        widens by Woody.ExtraDeltaHeight when the item asks (cs:2286-2288)"""
        if self.zone is None or self.zone.pid != it.zone:
            return False
        mx = it.move_x(self.role)
        my = it.y + it.dy
        dont_on_me = (it.dont_use_on is not None       # Item.DontUseOn
                      and self.world is not None
                      and self.world.pawn_by_pid(it.dont_use_on) is self)
        if it.should_walk_up and not dont_on_me:
            thr = self.item_threshold + it.delta_use_height
            if it.use_woody_extra and self.role == 'Woody':
                thr += self.extra_delta_height
            return (abs(self.sprite.y - my) < thr
                    and abs(self.sprite.x - mx) < it.use_distance)
        return abs(self.sprite.x - mx) < it.use_distance

    def at_use_location(self, obj):
        """Pawn.IsAtUseLocation (Pawn.cs:1690-1705) — the climb-phase check:
        y only, against the object's own transform. Woody's window widens by
        the item's WoodyDeltaUseHeight, or by his own ExtraDeltaHeight when
        UseWoodyExtraDeltaHeight (the Woody.cs:744-755 override). Both Item
        and Door carry the three fields (Door : Item; the door step reads
        them at Pawn.cs:1330, 1412)."""
        return abs(self.sprite.y - obj.y) < self._use_thr(obj)

    def _use_thr(self, obj):
        """IsAtUseLocation's y window for this pawn (at_use_location)"""
        thr = self.item_threshold + obj.delta_use_height
        if self.role == 'Woody':
            if obj.use_woody_extra:
                thr = self.item_threshold + obj.delta_use_height \
                    + self.extra_delta_height
            else:
                thr += obj.woody_delta_use_height
        return thr

    # -- commands ----------------------------------------------------------
    def start_move_flags(self):
        """Woody.StartMoveToLocation (Woody.cs:714-735): sneak comes from
        the toggle — never on the NFH2 path (cs:717-720; the S2 sheets have
        no Walk_* strips) — a plain click is an urgent (running) move, and
        moving leaves a hiding spot."""
        self.sneaking = self.sneak_toggle
        if self.nfh2:
            self.sneaking = False
        self.in_urgent = not self.sneaking
        if self.hiding:
            self.unhide()

    def toggle_sneak(self):
        """Woody.ToggleSneak (Woody.cs:1151-1168): the button flips
        MbSneakToggle; Sneaking follows it only off the NFH2 path. The
        walking-animation refresh (cs:1164-1167) is the per-tick
        UpdateWalkingAnimation of the walk loop."""
        self.sneak_toggle = not self.sneak_toggle
        self.sneaking = self.sneak_toggle and not self.nfh2

    def hide(self, item):
        """Woody.Hide (Woody.cs:1080-1084) + HideItem.InternalUse's own
        part (HideItem.cs:35-43): Hiding/HidingItem, HideWoody and the hide
        pose. The base InternalUse it opens with (cs:34 — HideDuringWoodyAnim's
        layer swap and object hide, Item.cs:1929-1938) is the caller's
        World._item_internal_use, run just before."""
        self.hiding = True
        self.hiding_item = item
        self.last_hiding_item = item     # LastHidingItem = HidingItem
        self._pc_leave_anim = None
        self.pc1_pose((getattr(item, 'pc_woody_next', None) or {}).get('enter') or 'inv')
        if item.hide_woody:
            self.sprite.hidden = True
        p = self.world.players.get(id(item.sprite)) \
            if self.world and item.sprite else None
        if p is not None and item.hide_anim and p.has(item.hide_anim):
            # PlayAnimationDirectly (HideItem.cs:42): the strip keeps its
            # own serialized Type — not forced Single
            p.play_directly(item.hide_anim)

    def unhide(self):
        """Woody.Unhide (Woody.cs:1091-1102) + HideItem.Leave
        (HideItem.cs:64-81)"""
        self.hiding = False
        self.sprite.hidden = False
        self.was_hiding = True           # Woody.cs:1101
        item, self.hiding_item = self.hiding_item, None
        self.last_hiding_item = item     # LastHidingItem = HidingItem
        # (the hideout's `leave` leaves him in its next animation, ms2)
        self.pc1_pose((getattr(item, 'pc_woody_next', None) or {}).get('leave') or 'ms2')
        if item is None or self.world is None:
            return
        if item.hide_during_woody_anim:
            # Leave repeats InternalUse's HideDuringWoodyAnim pair — the
            # show-after and the object hide (HideItem.cs:66-70; no layer
            # swap here: Item.cs:1931-1935 is InternalUse-only)
            self.world.hide_during_woody_anim(item, layer=False)
        p = self.world.players.get(id(item.sprite)) if item.sprite else None
        if p is not None and item.hide_idle and p.has(item.hide_idle):
            # PlayAnimationDirectly (HideItem.cs:75-78): the idle keeps its
            # serialized Type — Looping for L207's beach_chair (1x1, 1 fps),
            # which a forced Single would run past its sheet after a second
            p.play_directly(item.hide_idle)
        if item.leave_animation and self.anim.has(item.leave_animation):
            # the PC hideout's `leave` of Woody's (PCWoodySeconds `leave`); its
            # LEAVE step clears flag 4 once the clip has played (game.exe: the
            # step's second update, 0x473ccc — Pawn.pc_leaving_hideout)
            pcw = getattr(item, 'pc_woody_secs', None) \
                if pcprofile.is_pc() and pcprofile.rule('durations') else None
            lv = pcw.get('leave') if pcw else None
            if lv and not self.nfh2 and not pcprofile.SEASON2:
                # Season 1: the LEAVE is the walk job's of the click that
                # takes him out (game.exe 0x475ce6), its last tick the first
                # move's — 108's bed on the original: the click at 1562, the
                # `leave` called at 1563 (6 ticks), the first move in 1568
                lv = max(lv - 1.0 / pcprofile.TICKS_PER_SECOND, 1.0 / pcprofile.TICKS_PER_SECOND)
            self.anim.clip_pace = {item.leave_animation: lv} if lv else None
            self.anim.time_scale = 1.0
            self.anim.play_single(item.leave_animation)
            # the PC's leave step clears flag 4 once its `leave` has played
            # (GameLogic.dll 0x10006ab7): hidden to the Season 2 catch for
            # the clip (World._pc_s2_sees)
            self._pc_leave_anim = item.leave_animation

    def pc_acts(self):
        """Woody is in an action of his under the PC profile's Season 1 — one
        of its clips plays: a click made now is kept and walks him as the
        action ends (game.exe queues the click's GOTO behind the action's
        job: 111 on the original, the flower's take from 1774, a click at
        1779, the walk from 1795)"""
        a = self.pc_acting
        return bool(a) and self.anim.anim is not None and self.anim.anim.name in a

    def pc_leaving_hideout(self):
        """Woody in his hideout's `leave` clip, still flag 4 to the PC's catch:
        game.exe's LEAVE step (vtable 0x4e5334, update 0x473ae0) frees the
        object, pushes the `leave` ACTION and clears flag 4 on its next update,
        the tick that ACTION ends (the not-occupied branch 0x473b2b ->
        0x473ccc); GameLogic.dll's likewise once the `leave` has played
        (0x10006ab7)"""
        la = self._pc_leave_anim
        return la is not None and self.anim.anim is not None and self.anim.anim.name == la

    def _capture_click(self, dest):
        """GetMoveDestination's GoZone / y-threshold bookkeeping, common to
        the item, door and zone branches (Pawn.cs:604-612, 645-653, 700-708)"""
        if dest is not None and (self.go_zone is None
                                 or self.go_zone.pid != dest.pid) \
                and not self.done_passing:
            self.go_zone = dest
        self.y_neg = self.sprite.y - 0.15          # Interval (Pawn.cs:220)
        if not self.done_passing:
            self.y_pos = self.sprite.y + 0.15

    def goto(self, x, y, on_arrive=None):
        """Pawn.MoveToLocation (Pawn.cs:394-421): the click ray (zone_at
        stands in for Physics.Raycast, cs:403-404) -> MoveToGoal
        (cs:428-441) -> InternalMoveToGoal (cs:475-486); the x clamp is
        FindPath's AdjustEndMoveInZoneArea (Helpers.cs:125-136)"""
        dest = self.level.zone_at(x, y)
        if dest is None:
            return False
        self.item_aux = None                        # ItemAux = targetItem
        self._capture_click(dest)
        return self._route(dest, {'kind': 'point',
                                  'x': min(max(x, dest.left), dest.right)},
                           on_arrive)

    def goto_zone(self, dest, x, on_arrive=None, pc1_to=None):
        """Pawn.MoveToGoal(Pawn/Item, Zone, Vector3) with a bare zone target
        (Pawn.cs:428-454) -> InternalMoveToGoal (cs:475-486) ->
        ConstructLocationPath (cs:545-552) -> BuildPathToTarget (cs:729).
        `pc1_to`: the PC point the walk is a Season 1 list's GoTo to ([x, y,
        room]: Pawn._pc1_marks ends its last leg there, a GOTO's)"""
        if dest is None:
            return False
        self._capture_click(dest)
        final = {'kind': 'point', 'x': x}
        if pc1_to:
            final['pc1_to'] = tuple(pc1_to[:2])
        return self._route(dest, final, on_arrive)

    def goto_item(self, it, on_arrive=None, pc1_goto=False):
        """BuildPathToItem (Pawn.cs:811-825): route to the zone, then a
        plain floor step at the item's TargetLocation.x before the item
        step — but only for an elevated item the pawn is not already
        standing under (IsAtItemLocation, cs:827-830: within 0.1 of the
        item's own x). The floor step takes TargetLocation.x itself, where
        the item step takes GetMoveLocation, which offsets Olga and the
        Mother (Item.cs:2245-2262). `pc1_goto`: the walk is a Season 1
        reaction's GOTO step (Pawn._pc1_kind)."""
        self._pc1_reaction_goto = bool(pc1_goto)
        dest = self.level.zone_by_pid(it.zone)
        if dest is None:
            return False
        self.item_aux = it                          # Pawn.cs:595
        self._capture_click(dest)
        final = {'kind': 'item', 'item': it, 'x': it.move_x(self.role)}
        if self.role == 'Woody' and getattr(it, 'pc_drop_x', None) is not None:
            final['x'] = it.pc_drop_x     # the PC's floor trick: the clicked point
        if it.should_walk_up and abs(self.sprite.x - it.x) >= 0.1:
            final = [{'kind': 'point', 'x': it.target_x}, final]
        vias = self._pc1_vias(it, dest)
        if vias and self._pc1_broken(it):
            # the broken station's visit ends on its case's own GOTO: 107's
            # statue point, where case 11 finds lir/statue_broken and plays
            # its `sigh` — no GOTO to the footstool (_pc1_item_point)
            final['x'] = vias[-1]['x']
            vias = vias[:-1]
        if vias:
            # the PC's GOTOs to the points the station's walk passes through
            # first (PCWalkVia: 107's statue case before the footstool's)
            final = vias + (final if isinstance(final, list) else [final])
        return self._route(dest, final, on_arrive)

    def _pc1_broken(self, it):
        """the neighbour's visit to a station its trick has left broken, where
        the PC's case has an arm of its own for it (PCUseSecondsBroken)"""
        return pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
            and it is not None and it.fucked_up and it.pc_use_secs_broken is not None

    def _pc1_vias(self, it, dest):
        """the point steps of a Season 1 station's PCWalkVia in its zone's PC
        room, each at its PC x mapped into the zone (PCWalkRoom), the leg's
        end (`pc1_via`, Pawn._pc1_marks)"""
        if not pcprofile.is_pc() or pcprofile.SEASON2 or self.role == 'Woody':
            return None
        vias = (getattr(it, 'pc_walk_via', None) or {}).get(self.role)
        r = getattr(dest, 'pc_walk_room', None)
        if not vias or r is None:
            return None
        span = dest.play_right - dest.play_left
        w = (r['x2'] - r['x1']) or 1
        out = []
        for v in vias:
            if len(v) > 2 and v[2] != r['room']:
                return None
            x = dest.play_left + (v[0] - r['x1']) * span / w
            out.append({'kind': 'point', 'x': x, 'pc1_via': (v[0], v[1])})
        return out

    def _helpers(self):
        """the Helpers statics the NFH2 pathing consumes
        (Helpers.cs:9-19)"""
        w = self.world
        if w is None:
            return {'done_helper': False, 'step_index': 0,
                    'first_step_index': 0, 'original_start_zone': None}
        if not hasattr(w, 'helpers'):
            w.helpers = {'done_helper': False, 'step_index': 0,
                         'first_step_index': 0, 'original_start_zone': None}
        return w.helpers

    def _door_between(self, z1_pid, z2_pid):
        """Helpers.GetDoorBetweenZones: a door in z1 linking into z2 returns
        its LinkTo — the z2-side door (Helpers.cs:194-205)"""
        for d in self.level.doors:
            if d.locked or d.zone != z1_pid or d.link_to is None:
                continue
            other = self.level.door_by_pid(d.link_to)
            if other is not None and other.zone == z2_pid:
                return other
        return None

    def _route(self, dest, final_step, on_arrive):
        # a new path aborts the one walked: its door-pass step lets its pair
        # go (the step's cleanup, GameLogic 0x10004169 -> 0x100033d4)
        self._pc_release()
        H = self._helpers()
        woody = self.world.woody if self.world else None
        # FindPath's head (Helpers.cs:81-85): the helper flag latches only
        # when a door links Woody's zone to the destination
        if woody is not None and woody.zone is not None \
                and self._door_between(woody.zone.pid, dest.pid) is not None:
            H['done_helper'] = self.done_passing
        H['original_start_zone'] = self.zone.pid if self.zone else None
        # Woody.MoveToGoal drops the description bubble (Woody.cs:770-775)
        if self.role == 'Woody' and self.world is not None \
                and self.world.hud is not None:
            self.world.hud.show_description = False
        self.on_arrive = on_arrive
        # InitializePath (Pawn.cs:491-498) drops PortalMove; UseDoorAtOnce
        # is only ever consumed in the original (cs:1393, 1414) — a pre-arm
        # abandoned mid-wait would ride into the next path there (and
        # double-play a flat door, cs:1384-1385 + 1391-1396); not reproduced
        self.portal_move = False
        self.use_door_at_once = False
        self.use_target = None
        steps = []
        hops = None
        # FindPath: mid-stairs Woody logically paths from GoZone
        # (Helpers.cs:86-106)
        if dest.pid == self.zone.pid and self.done_passing \
                and self.go_zone is not None \
                and self.go_zone.pid != dest.pid:
            hops = self.level.find_path(self.go_zone.pid, dest.pid)
        if hops is None and dest.pid != self.zone.pid and pcprofile.is_pc():
            hops = self._pc_station_route(dest, final_step)
        if hops is None and dest.pid != self.zone.pid and pcprofile.is_pc() \
                and pcprofile.s2_routes(self.nfh2):
            hops = self._pc_room_route(dest, final_step)
        if hops is None and dest.pid != self.zone.pid:
            hops = self.level.find_path(self.zone.pid, dest.pid)
            if hops is None and pcprofile.is_pc() and not self.nfh2:
                # game.exe's path finder skips a room link whose door or far
                # door is not present (fcn.004471a0: flag 0x20 of the doorin
                # and doorout objects, 0x4472a7-0x4472cc — a closed door's
                # dummy shown in its place, the tutorials' fcn.00438c80): the
                # walk goes round it (tutorial_3's lir/kit, closed as the
                # neighbour sets out for kit_sign2 through anc); the mobile
                # refuses the shortest hops across a locked door outright
                hops = self.level.find_path_open(self.zone.pid, dest.pid)
            if hops is None:
                self.on_arrive = None
                return False
        for zone_pid, door in (hops or ()):
            steps.extend(self._link_steps(door, H))
        # BuildPathToTarget (Pawn.cs:744-780): a path whose first step is a
        # portal door pre-arms PortalMove when Woody stands on that door —
        # ShouldExitDoorNow, Woody.cs:777-780: AtDoorLocation and it is his
        # LastExitDoor — (UseDoorAtOnce, MovingUp = ShouldWalkUp; cs:768-779)
        # or when the pawn is off the floor at the door's x — ShouldWalk
        # DirectlyUpToDoor, cs:785-788, IsAtDoorLocation cs:802-809: MovingUp
        # = ShouldWalkUp, UseDoorAtOnce = !MovingUp (cs:748-753). Otherwise
        # an off-floor start inserts the floor step: every non-Woody pawn,
        # Woody only with FlagAux (cs:755-765)
        d0 = steps[0]['door'] if steps and steps[0].get('kind') == 'door' \
            else None
        exit_now = d0 is not None and self.role == 'Woody' \
            and self.at_door_location and self.last_exit_door is d0
        direct_up = d0 is not None and not exit_now and not self.at_zone_y() \
            and abs(self.sprite.x - d0.x) < 0.1
        if exit_now or direct_up:
            self.portal_move = True
            self.use_door_at_once = exit_now or not d0.should_walk_up
        elif not self.at_zone_y() and (self.role != 'Woody' or self.flag_aux):
            steps.insert(0, {'kind': 'point', 'x': self.sprite.x,
                             'y': self.floor_y()})
        if isinstance(final_step, list):
            steps.extend(final_step)
        else:
            steps.append(final_step)
        if not steps:                    # a cut-tail door path with no hops
            self.on_arrive = None
            return False
        # AdjustEndMoveInZoneArea (Helpers.cs:125-136)
        last = steps[-1]
        if last.get('kind') == 'point' and 'x' in last:
            last['x'] = min(max(last['x'], dest.left), dest.right)
        if pcprofile.is_pc():
            self._pc_floor_marks(steps, self._pc_departure_step(steps))
            if not self.nfh2 and self.role in ('Rottweiler', 'Woody'):
                self._pc1_marks(steps)
            self._pc_claim_marks(steps)
        H['step_index'] = len(steps)                # FindPath's StepIndex stamp
        self._move_index = -1
        self.steps = steps
        if self._pc_path_secs and pcprofile.is_pc():
            # a walk whose PC ticks its script's data gives as a whole (201's
            # neighbour from the bridge, a room the mobile scene has no zone
            # of: PCTutorial `entry_walk`): the path's steps timed to it
            # (less the climb to the station's hotspot after them: the
            # item's own run, at the gait's record)
            secs, self._pc_path_secs = self._pc_path_secs, None
            it = last.get('item') if last.get('kind') == 'item' else None
            ap = it.pc_approach.get(self.role) if it is not None else None
            climb = pcprofile.s2_pass_ticks(self.role, self._pc_gait(), {'in': pc_ap_px(ap, it)},
                                            self.sneaking) if ap else 0
            # (... and a frame: the step machine reads the path's end on the
            # frame after its last step's)
            self.pc_time_path(float(secs) - (climb or 0) / pcprofile.TICKS_PER_SECOND - pcprofile.FRAME_DT)
        if self._warped and self.is_warping and self._step is not None \
                and self._step.get('kind') == 'door':
            # the PC profile's pass put him in the far room as its clips
            # started (the door step's placement, game.exe 0x474590 — the
            # port's _warp_through at the clip's start): a path built now
            # starts there, and the pass in flight completes first — its
            # enter clip's end (_enter_played) walks it; replacing the door
            # step left him hidden and passing for good. The mobile keeps
            # him in the near room until the clip ends, its path takes the
            # door again
            return True
        self._next_step()
        return True

    def _link_steps(self, door, H):
        """Helpers.LinkNodes for one hop (_link_steps_mobile); under the PC
        profile a Season 2 transition's hop takes the PC pass's timing
        (_pc_hop_steps)"""
        steps = self._link_steps_mobile(door, H)
        if pcprofile.is_pc() and door.pc_pass.get(self.role) \
                and any(st.get('kind') == 'cpoint' for st in steps):
            steps = self._pc_hop_steps(door, steps)
        return steps

    def _link_steps_mobile(self, door, H):
        """Helpers.LinkNodes for one hop (Helpers.cs:225-357). `door` is the
        near-side door; the complex Transitions expand into walk steps —
        the walk-through stairs — instead of a warp."""
        if not (door.is_transition and door.complex_move):
            return [{'kind': 'door', 'door': door}]
        other = self.level.door_by_pid(door.link_to)
        if other is None:
            return [{'kind': 'door', 'door': door}]
        far_pid = other.zone
        # zone1 is the hop's destination, zone2 its origin (BuildPath walks
        # the chain backwards)
        zone1_pid = far_pid
        gtl_near = self.door_target(door)
        gtl_far = self.door_target(other)
        tl_near = (door.x + door.dx, door.y + door.dy)
        tl_far = (other.x + other.dx, other.y + other.dy)

        def plain(loc):
            return {'kind': 'point', 'x': loc[0]}
        def complex_step(loc, d):
            return {'kind': 'cpoint', 'x': loc[0], 'y': loc[1], 'door': d}
        def transfer(loc, complex_move):
            s = {'kind': 'cpoint' if complex_move else 'point',
                 'x': loc[0], 'transfer': far_pid, 'door': other}
            if complex_move:
                s['y'] = loc[1]
            return s

        if H['done_helper']:
            if door.nfh2_stairs:
                # the mid-stairs reroute shapes (Helpers.cs:253-304)
                aux = H['step_index'] - H['first_step_index']
                if aux in (2, 3, 4):
                    if H['original_start_zone'] != zone1_pid:
                        return [complex_step(gtl_far, other),
                                transfer(gtl_far, True)]
                    return [plain(gtl_near)]
                if aux == 1:
                    if H['original_start_zone'] != zone1_pid:
                        return [plain(gtl_near),
                                complex_step(gtl_far, other),
                                transfer(gtl_far, True)]
                    return [plain(gtl_near)]
                return []
            # the flat walk-through reroutes (Helpers.cs:307-335)
            si = H['step_index'] - H['first_step_index']
            H['step_index'] = si                    # StepIndex -= FirstStepIndex
            if si == 2:
                H['first_step_index'] = 2
                return [complex_step(tl_near, door),
                        complex_step(tl_far, other),
                        transfer(tl_far, False)]
            if si == 3:
                H['first_step_index'] = 3
                return [complex_step(tl_far, other),
                        transfer(tl_far, False)]
            if si == 4:
                if H['original_start_zone'] == door.zone:
                    H['first_step_index'] = 4
                    return [complex_step(tl_near, door),
                            complex_step(tl_far, other),
                            transfer(tl_far, False)]
                H['first_step_index'] = 1
                return [transfer(tl_far, False)]
            return []
        if door.nfh2_stairs:
            # the fresh stair shape (Helpers.cs:338-343)
            return [plain(gtl_near),
                    complex_step(gtl_far, other),
                    transfer(gtl_far, True)]
        # the fresh flat walk-through (Helpers.cs:344-350)
        return [plain(tl_near),
                complex_step(tl_near, door),
                complex_step(tl_far, other),
                transfer(tl_far, False)]

    # -- step machinery ----------------------------------------------------
    def _next_step(self):
        self.velocity = (0.0, 0.0)       # TakeNextStep (cs:1052), TryUseItem
                                         # (cs:1795) for an item's arrival
        prev, self._step = self._step, None
        if not self.steps:
            if self._pc1_posed and prev is not None:
                # the walk's last mover leaves him standing in its last
                # move's facing (a walk ending at a door: the pass's), a
                # visit inside a case as he was (_pc1_leg_end)
                leg = prev.get('pc1_out') if prev.get('kind') == 'door' else prev.get('pc1')
                if leg is not None and 'to' in leg:
                    self.pc1_pose(self._pc1_leg_end(leg))
                    if prev.get('kind') == 'point' and self.zone is not None:
                        # a walk to a floor point: the mover's own target is
                        # where he stands — the step machine stops within its
                        # arrival test, 0.03 u short, which maps 3 px off
                        # (109: Woody on 137/420 after `walk -2.6`, mapped
                        # back as 140 — the next leg a move short)
                        self._pc1_at = (tuple(leg['to']), self.zone.pid, self.sprite.x, self.sprite.y)
            if pcprofile.is_pc() and pcprofile.SEASON2 and prev is not None and prev.get('kind') == 'point' \
                    and prev.get('x') is not None and getattr(self.zone, 'pc_room', None) is not None:
                # Season 2: a walk to a floor point leaves the PC's actor on
                # the movement's target (fcn.10009889: the place is the
                # target's, 0x10009a55) — the step machine stops within its
                # arrival test, 0.03 u short (_pc_place)
                self._pc_at = (int(round(pc_room_x(self.zone, prev['x']))), self.zone.pid,
                               self.sprite.x, self.sprite.y)
            self.state = self.IDLE
            # OnPathFinished: the stand switch (Woody.cs:366; the base
            # TakeNextStep's, Pawn.cs:1070) with its Woody clears
            self._stand()
            cb, self.on_arrive = self.on_arrive, None
            if cb is None and self.role == 'Woody' and self.world is not None:
                # Woody.OnPathFinished (Woody.cs:361-362): a finished walk
                # drops the used inventory and the latched tooltip. An item
                # path keeps them for its use chain — the original's path
                # only finishes after UseCompleted (Woody.cs:443,
                # Pawn.cs:1752-1788), so that half belongs to the use tail
                self.world.inventory.used = None
                if self.world.hud is not None:
                    self.world.hud.colored_tooltip = False
            if cb:
                cb()
            return
        # AdvanceToNextMove's bookkeeping (Pawn.cs:1093-1106): MoveIndex,
        # the FlagAux clear at step 1, the DonePassing reset at the last
        # step, and the global FirstStepIndex stamp
        self._move_index += 1
        if self._move_index >= 1:
            # AdvanceToNextMove's reset (Pawn.cs:1059-1062)
            self.at_door_location = False
            self.last_exit_door = None
        if self._move_index == 1 and self.flag_aux:
            self.flag_aux = False
        if len(self.steps) == 1 and self.role == 'Woody':
            # entering the last step (MoveIndex == Steps.Count - 1,
            # Pawn.cs:1100-1104): the y-thresholds restamp and the flag drops
            self.y_neg = self.sprite.y - 0.15
            self.y_pos = self.sprite.y + 0.15
            self.done_passing = False
        self._helpers()['first_step_index'] = self._move_index
        # the step just walked: a hop's transfer hands its `out` run on
        after = prev.get('pc_after_run') if prev is not None else None
        self._step = self.steps.pop(0)
        if self._step.get('pc_hop') is None:
            self._pc_pass = None          # the PC pass pace ends with the hop
        self._pc_hold_t = 0.0
        if after is not None:
            # the `out` run of the hop just passed: a stand before this step
            self._step['pc_prehold'] = self._step.get('pc_prehold', 0.0) + self._pc_run_secs(after)
        if 'pc_secs' in self._step:
            tx, ty = self._step_target()
            self._step['pc_len'] = ((tx - self.sprite.x) ** 2 + (ty - self.sprite.y) ** 2) ** 0.5
            self._pc_step_t = 0.0
        if os.environ.get('NFH_WALK_LOG') == self.role:
            # the walk's diagnostics (tests/run_tricks.py: NFH_WALK_LOG=<role>)
            st = self._step
            print('walk %s t=%.2f zone=%s at=(%.2f,%.2f) step=%s target=%s %s' % (
                self.role, getattr(self.world, 'time', 0.0), getattr(self.zone, 'name', None),
                self.sprite.x, self.sprite.y, st.get('kind'), self._step_target(),
                {k: (v if not hasattr(v, 'name') else v.name) for k, v in st.items()
                 if k.startswith('pc_') or k in ('transfer',)}), file=sys.stderr)
        self._step_sign = None
        self._step_sign_y = None
        self.state = self.WALK

    def _step_target(self, s=None):
        """MoveLocation for the current step (or `s`). CheckMoveLocationY
        forces y to the floor for door and item steps — climbs are separate
        states."""
        if s is None:
            s = self._step
        if s['kind'] == 'point':
            return s['x'], s.get('y', self.floor_y())
        if s['kind'] == 'cpoint':
            # ComplexMove keeps the step's own y (CheckMoveLocationY skips it,
            # Pawn.cs:1135-1148), plus the transition's per-pawn walk delta
            # (Woody.cs:939-950 and the Mother/Olga overrides; 61 transitions
            # carry a Woody delta)
            x, y = s['x'], s.get('y', self.floor_y())
            d = s.get('door')
            if d is not None and getattr(d, 'walk_deltas', None):
                dx, dy = d.walk_deltas.get(self.role, (0.0, 0.0))
                x += dx
                y += dy
            return x, y
        if s['kind'] == 'door':
            d = s['door']
            zone = self.level.zone_by_pid(d.zone)
            return d.x + d.dx, self.floor_y(zone) if zone else self.sprite.y
        it = s['item']
        zone = self.level.zone_by_pid(it.zone)
        return s['x'], self.floor_y(zone) if zone else self.sprite.y

    def _min_dist(self, s=None):
        """MinDistToNextMove per step kind (the current step, or `s`)"""
        if s is None:
            s = self._step
        if s['kind'] == 'door':
            d = s['door']
            return d.item_use_height if d.should_walk_up else d.use_distance
        if s['kind'] == 'item':
            it = s['item']
            return it.item_use_height if it.should_walk_up else it.use_distance
        return 0.03

    def _face_towards(self, dx):
        """the facing the walk sets: Walk_Right for a positive movement x,
        Walk_Left otherwise (Pawn.UpdateWalkingAnimation, Pawn.cs:1175-1179;
        WasMovingLeft = target.x < position.x, cs:1109)"""
        self.facing = 'Right' if dx > 0 else 'Left'

    def walk_speed_scale(self):
        """Pawn.ProcessMovement (Pawn.cs:871-879): position += Velocity * dt
        * Speed, or * SpeedSneaking while SneakFlag. Under the PC profile the
        pace is the PC's speed record along the current direction
        (pcprofile.walk_speed: 8 px a tick along the floor for the neighbour,
        17 for Woody, 5 sneaking, 3/6/2 up and down the room, 12 ticks a
        second at 96 px a unit; the neighbour's other gaits of the PC case,
        _pc_gait)."""
        if pcprofile.is_pc():
            vx, vy = self.velocity
            pace = self._pc_pass_pace()
            self.pc_pace = pace          # the PC-timed pace of this frame (tests/invariants.py)
            if pace is not None:
                n = (vx * vx + vy * vy) ** 0.5
                if n > 0.0:
                    return pace / n
            s = pcprofile.walk_speed(self.role, self.sneaking, vx, vy,
                                     climbing=self.state in (self.DOOR_CLIMB, self.DESCEND),
                                     stairs=bool(self.nfh2), gait=self._pc_gait())
            if s is not None:
                leg = self._pc1_leg()
                if leg is not None:
                    if leg.get('scale') is None:
                        # no move of the PC's in this leg: a snap (_pc_floor_pace's)
                        # — the state's own move in a frame (a climb's, not
                        # the WALK step's target)
                        self.pos_snap = True
                        n = (vx * vx + vy * vy) ** 0.5
                        d = max(self._pc1_snap_dist(), 1e-6)
                        return d * 60.0 / n if n > 0.0 else s
                    # the leg's PC-timed pace (tests/invariants.py)
                    k = self._pc1_pace(leg)
                    self.pc_pace = (vx * vx + vy * vy) ** 0.5 * s * k
                    return s * k
                return s
        return self.speed_sneaking if self.sneaking else self.speed

    def _pc_pass_pace(self):
        """the pace (u/s) of a Season 2 door pass or station run under the
        profile, None off one: the mobile scene's path over the PC's ticks,
        whatever its length (a door's complex steps dip to the corridor and
        back — 208's Zone02 door 3.8 u for the PC's 230 px straight, 29
        ticks). GameLogic.dll walks a door pair as one step (vtable 0x100ab1b8,
        0x10003a19): up to the near door's `<actor>_in` in the near room
        (fcn.10003130), then out of every room (fcn.100037f8: fcn.10049467
        and fcn.10041ad0 with no room) straight on to the far door's
        `<actor>_out` — or the doors' enter and leave clips (fcn.10003647,
        fcn.10003236) — and into the far room there (fcn.10003454:
        fcn.10041ad0), whose floor the step's last movement comes down to.
        A transition's hop under the profile (_pc_hop_steps): its complex
        steps through the transfer last the straight movement's ticks, a
        stand before them the `in` run and one after the transfer the `out`
        run (pcprofile.s2_pass_ticks over Door.pc_pass); a back door's climb
        and descent last its `in` and `out` runs and its strips the clips, a
        station's climb its run up or down to the hotspot (_pc_climb_pace,
        set as they start), a timed step its `pc_secs`. A hop's straight
        part, a floor stretch and a timed step walk the mobile path still
        left to their end's arrival test over their PC seconds still to run
        (_pc_aim): they last their ticks whatever the step machine's frames
        with no move, as Season 1's legs do (_pc1_pace)."""
        if self.state in (self.DOOR_CLIMB, self.DESCEND, self.ITEM_CLIMB):
            return self._pc_climb_pace
        st = self._step
        if st is None or self.state != self.WALK:
            return None
        if 'pc_secs' in st:
            ln = st.get('pc_len', 0.0)
            if ln <= 1e-6 or st['pc_secs'] <= 0.0:
                return None
            if st.get('pc_path'):
                # a path timed by its length's shares (pc_time_path): the
                # watch that stops it reads its place
                return ln / st['pc_secs']
            return self._pc_aim(self._pc_rest([st]), st['pc_secs'] - self._pc_step_t, 1)
        near = st.get('pc_hop')
        if near is None:
            fl = st.get('pc_floor')
            return self._pc_floor_pace(st, fl) if fl is not None else None
        # the hop's straight part: the complex path left of it, through its
        # transfer, against the PC movement's ticks
        secs = self._pc_piece_secs(st)
        if os.environ.get('NFH_PASS_LOG') and self.role == 'Rottweiler' and 't0' not in st['pc_piece']:
            st['pc_piece']['t0'] = round(getattr(getattr(self, 'world', None), 'time', 0.0), 2)
            print('PASS t=%.2f piece starts: secs=%s steps=%d rest=%.3f kind=%s' % (st['pc_piece']['t0'], secs, len(self._pc_piece_steps(st['pc_piece'])), self._pc_rest(self._pc_piece_steps(st['pc_piece'])), st.get('kind')), flush=True)
        if not secs:
            self._pc_pass = None
            return None
        steps = self._pc_piece_steps(st['pc_piece'])
        pace = self._pc_aim(self._pc_rest(steps), secs - st['pc_piece'].get('el', 0.0), len(steps))
        self._pc_pass = (near, pace)
        return pace

    def _pc_piece_steps(self, piece):
        """the steps of a PC-timed piece (a floor stretch, a hop through its
        transfer: `pc_piece`) from the current one on"""
        out = []
        for stp in [self._step] + list(self.steps):
            if stp is None or stp.get('pc_piece') is not piece:
                break
            out.append(stp)
            if 'transfer' in stp:
                break
        return out

    def _pc_rest(self, steps):
        """the mobile path still to walk from the pawn's place through `steps`
        (the current one first): each step straight at its target from where
        the last one's arrival test let the pawn go — the WALK state's `mag <=
        _min_dist`, a hair inside it, as _pc1_left reads a Season 1 leg's —
        and one already inside its test none"""
        x, y = self.sprite.x, self.sprite.y
        rest = 0.0
        for stp in steps:
            tx, ty = self._step_target(stp)
            d = ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
            md = self._min_dist(stp)
            if d > md:
                rest += d - md
                x, y = tx - (tx - x) * md / d, ty - (ty - y) * md / d
        return rest + 1e-4

    @staticmethod
    def _pc_aim(rest, left, frames):
        """the pace (u/s) that walks `rest` in the seconds `left` less
        `frames` frames — each step's arrival test takes a frame with no
        move (TakeNextStep zeroes the velocity) — so a PC-timed piece comes
        to its end inside its time, and stands out the rest of it at its end
        (_walk_on_path)"""
        step = pcprofile.GameClock.STEP
        return rest / max(left - frames * step, step)

    def _pc_piece_secs(self, st):
        """the PC seconds of the piece `st` walks in (`pc_piece`), taken as it
        starts: a hop's straight movement at the gait (Door.pc_pass), a floor
        stretch's px (_pc_floor_marks); None where the mobile scene has next
        to no length for a stretch the PC walks — stood out on its step
        (`pc_secs`) —, 0 where the PC has no move"""
        piece = st['pc_piece']
        if 'secs' in piece:
            return piece['secs']
        near = st.get('pc_hop')
        if near is not None:
            p = near.pc_pass.get(self.role) or {}
            ticks = pcprofile.s2_pass_ticks(self.role, self._pc_gait(), pc_pass_piece(p, 'straight'),
                                            self.sneaking)
        else:
            ticks = pcprofile.s2_pass_ticks(self.role, self._pc_gait(),
                                            {'dx': piece['px'], 'dxs': piece.get('start')}, self.sneaking)
            x, y = self.sprite.x, self.sprite.y
            length = 0.0
            for stp in self._pc_piece_steps(piece):
                tx, ty = self._step_target(stp)
                length += ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
                x, y = tx, ty
            if ticks and length < 2 * self._min_dist(st) and 'pc_secs' not in st:
                # a stretch the mobile scene has next to no length for, which
                # the PC walks its px of: stood out for its ticks — the
                # arrival test would end it at once (207's start: the level.xml
                # place 78 px left of the stairs' hotspot, 0.04 u in the scene)
                st['pc_secs'] = ticks / pcprofile.TICKS_PER_SECOND
                # (the frame that finds the step timed is its first: a timed
                # step's clock runs from the frame after the one it became
                # current in, Pawn.update — 207's start: the six ticks down
                # in 3-8, the 78 px along the floor in 9-18, the stairs'
                # walk up from 19 on the original; a frame late here, and
                # the whole lap with it)
                self._pc_step_t = pcprofile.GameClock.STEP
                piece['secs'] = None
                return None
        piece['secs'] = (ticks or 0) / pcprofile.TICKS_PER_SECOND
        return piece['secs']

    def pc_time_path(self, secs, short=0.0):
        """the path the pawn is about to walk timed to `secs` in all — up to
        `short` before its end, where a watch stops the walk (the hit's
        MaximumPawnDistanceToAction) —: each step its share of the path's
        length (`pc_secs`, _pc_pace)"""
        steps = ([self._step] if self._step is not None else []) + list(self.steps)
        x, y = self.sprite.x, self.sprite.y
        lens = []
        for st in steps:
            tx, ty = self._step_target(st)
            lens.append(((tx - x) ** 2 + (ty - y) ** 2) ** 0.5)
            x, y = tx, ty
        total = sum(lens)
        if total <= 1e-6 or total - short <= 1e-6:
            return
        secs = secs * total / (total - short)
        for st, ln in zip(steps, lens):
            st['pc_secs'] = secs * ln / total
            st['pc_path'] = True
            # (the stands the PC walk would add — the run down from her
            # station, a hop's `in` and `out` runs — are in `secs` already)
            for k in ('pc_prehold', 'pc_hold_run', 'pc_after_run'):
                st.pop(k, None)
        if self._step is not None and 'pc_secs' in self._step:
            # (the step under way takes its length from here)
            tx, ty = self._step_target()
            self._step['pc_len'] = ((tx - self.sprite.x) ** 2 + (ty - self.sprite.y) ** 2) ** 0.5
            self._pc_step_t = 0.0

    def _pc_claim_marks(self, steps):
        """the PC profile's Season 2 door claim: GameLogic.dll's door-pass
        step (vtable 0x100ab1b8) waits in its first state while its door
        carries flag 8 (0x10003c54: fcn.100450dc), sets it on both doors of
        the pair as it starts (0x1000339d) — before the walk to the near
        door's `<actor>_in` — and clears it when the far room is set at
        `<actor>_out` (fcn.10003454 -> 0x100033d4). The route pushes the
        pass once its movement to the near door's `<actor>` hotspot is done
        (fcn.1000901b, then fcn.10003d50 at 0x1000ab17): the step that brings
        the pawn to a door with a PC pass carries its door (`pc_claim`),
        taken or waited for at its arrival (_walk_on_path) — a pawn behind
        another stands at the door (E12: behind the Mother at midright's
        door, 180.5-185.25; E13: after Olga from the picnic)"""
        for st in steps:
            hold = st.get('pc_hold_run')
            door = None
            if hold is not None and hold[0] == 'in':
                door = hold[1]
            elif st.get('kind') == 'door' and st['door'].pc_pass.get(self.role):
                door = st['door']
                if door.should_walk_up and door.pc_pass[self.role].get('nb'):
                    # a back door whose `<actor>` hotspot sits up the
                    # climb: the pair is taken there (_pc_climb_claim)
                    st['pc_claim_up'] = True
            if door is not None:
                st['pc_claim'] = door

    def _pc_claim_pair(self, door):
        """the door-pass step's first state: the pair taken, or False while
        another pawn holds it (the pawn stands at the near door)"""
        other = self.level.door_by_pid(door.link_to)
        pair = [d for d in (door, other) if d is not None]
        for d in pair:
            holder = d.pc_claim
            if holder is not None and holder is not self:
                if holder._pc_holds(d) and not holder._pc_lets_go(self):
                    if os.environ.get('NFH_CLAIM_LOG') and getattr(self, '_pc_claim_logged', None) != (d.pid, holder.role):
                        # (a harness trace of a pawn held at a door: who holds the pair and by which step — once per wait)
                        self._pc_claim_logged = (d.pid, holder.role)
                        why = [(st.get('kind'), st.get('pc_hop') is not None, st.get('pc_hold_run') is not None, st.get('door') is not None, st.get('pc_claim') is not None)
                               for st in ([holder._step] if holder._step is not None else []) + list(holder.steps)
                               if st.get('pc_hop') in pair or (st.get('pc_hold_run') is not None and st['pc_hold_run'][1] in pair) or st.get('door') in pair or st.get('pc_claim') in pair]
                        wt = getattr(getattr(self, 'world', None), 'time', None)
                        print('CLAIM t=%.2f %s waits at door %s: held by %s (warping=%s exit_in_pair=%s steps=%s zone=%s)' % (
                            wt if wt is not None else -1, self.role, d.pid, holder.role, holder.is_warping,
                            getattr(holder, '_exit_door', None) in pair, why[:3], holder.zone.pid if holder.zone else None), flush=True)
                    return False
                holder._pc_release()      # a path it has dropped (a stale hold)
        self._pc_release()
        for d in pair:
            d.pc_claim = self
        self._pc_claimed = pair
        return True

    def _pc_lets_go(self, waiter):
        """the pair this pawn holds is free for `waiter` this frame: the
        pass step clears the doors' flag 8 where it sets the far room
        (fcn.10003454 -> 0x100033d4) — in the tick of the straight
        movement's last step, the queue runner going on past the done
        movement — and a pawn waiting at the door finds it clear in that
        tick when its queue runs after the holder's, in the next when
        before (the level's actors in level.xml's order, Pawn.pc_order).
        212 on the original: the Mother's last step along the stairs in 450
        and the neighbour, listed after her, down from the door in 450; his
        last in 2033 and she off in 2034"""
        st = self._step
        pc = st.get('pc_piece') if (st is not None and st.get('pc_hop') is not None
                                    and self.state == self.WALK) else None
        if pc is None or not pc.get('secs') or 'pc_secs' in st:
            return False
        el = pc.get('el', 0.0)
        if self._move_frame != pcprofile.FRAME:
            el += pcprofile.GameClock.STEP        # (its frame comes after the waiter's)
        after = self.pc_order is not None and waiter.pc_order is not None \
            and waiter.pc_order > self.pc_order
        left = pc['secs'] - el
        return left <= (1.0 / pcprofile.TICKS_PER_SECOND if after else 0.0) + 1e-9

    def _pc_holds(self, door):
        """the pawn still walks to or through the pair it holds: a step of its
        path names a door of it, or it is inside the pair's transit — the
        paths the port drops without a new route (a surprise, a catch) let
        the pair go this way"""
        pair = self._pc_claimed
        if not pair or door not in pair:
            return False
        for st in ([self._step] if self._step is not None else []) + list(self.steps):
            hold = st.get('pc_hold_run')
            if st.get('pc_hop') in pair or (hold is not None and hold[1] in pair) \
                    or st.get('door') in pair or st.get('pc_claim') in pair:
                return True
        return self.is_warping and getattr(self, '_exit_door', None) in pair

    def _pc_release(self):
        """the pair let go: the far room reached, or the path aborted"""
        pair, self._pc_claimed = self._pc_claimed, None
        for d in pair or ():
            if d.pc_claim is self:
                d.pc_claim = None

    def _pc_floor_pace(self, st, fl):
        """the pace (u/s) of a floor stretch (_pc_floor_marks): its mobile
        path still to walk over the PC seconds still to run of its px at the
        gait (_pc_piece_secs, _pc_aim)"""
        secs = self._pc_piece_secs(st)
        if not secs:
            # no dx on the PC (two spots of the mobile scene at one PC x), or
            # stood out: the movement has no horizontal tick — each step puts
            # the pawn at its target in a frame (the port's 60 Hz), a snap
            self._pc_floor = (fl, None)
            self.pos_snap = True
            tx, ty = self._step_target(st)
            return max(((tx - self.sprite.x) ** 2 + (ty - self.sprite.y) ** 2) ** 0.5, 1e-6) * 60.0
        steps = self._pc_piece_steps(fl)
        pace = self._pc_aim(self._pc_rest(steps), secs - fl.get('el', 0.0), len(steps))
        self._pc_floor = (fl, pace)
        return pace

    def _pc_hop_steps(self, door, steps):
        """a transition's hop under the profile's Season 2 pass (Door.pc_pass):
        its complex steps and transfer marked for the straight movement's
        pace (_pc_pass_pace); the plain step that brings the pawn to the
        near door holds at its end for the `in` run, and the step after the
        transfer holds at its start for the `out` run — the pawn in the near
        zone, then the far one, as the PC's room pointer (fcn.10003454 sets
        the far room at `<actor>_out`, before the run down). No step is added:
        the step counts the mid-stairs reroutes read stay the mobile's."""
        first = True
        piece = {}                        # its PC seconds' run (_pc_pass_pace)
        for k, st in enumerate(steps):
            hop = st.get('kind') == 'cpoint' or 'transfer' in st
            if hop and first and k > 0 and steps[k - 1].get('kind') == 'point' \
                    and 'transfer' not in steps[k - 1]:
                steps[k - 1]['pc_hold_run'] = ('in', door)
            if hop:
                first = False
                st['pc_hop'] = door
                st['pc_piece'] = piece
            if 'transfer' in st:
                st['pc_after_run'] = ('out', door)
        return steps

    def _pc_run_secs(self, run, nb_only=False):
        """seconds of a hop's `in` or `out` run at the pawn's gait; `nb_only`:
        the `in` run's part to the near door's `<actor>` hotspot (`nb`), the
        route's own movement before the pass (fcn.1000901b at 0x1000ab8d)"""
        p = run[1].pc_pass.get(self.role) or {}
        piece = pc_pass_piece(p, run[0])
        if nb_only:
            piece = {'in': piece.get('nb', 0)}
        ticks = pcprofile.s2_pass_ticks(self.role, self._pc_gait(), piece, self.sneaking)
        return (ticks or 0) / pcprofile.TICKS_PER_SECOND

    def _pc_station_ticks(self, it):
        """the ticks of the PC run between a station's hotspot and its room's
        floor at the pawn's gait (Item.pc_approach, the walk step fcn.10009215
        at the vertical record), None without one or when the pawn comes from
        a station at the same PC x (fcn.10009177 goes straight there)"""
        ap = it.pc_approach.get(self.role) if (it is not None and pcprofile.is_pc()) else None
        if not ap or pc_ap_x(ap, it) == self._pc_from_x:
            return None
        return pcprofile.s2_pass_ticks(self.role, self._pc_gait(), {'in': pc_ap_px(ap, it)}, self.sneaking) or None

    def _pc_arrived(self, it):
        """a station reached: the next walk leaves from its PC hotspot, or
        where the station's actions move the actor to along the floor
        (PCApproach `tx`, per visit: 205's skiing leaves him 400 px left of
        the skis — the visit about to play is the item's PCUseSeconds slot;
        `txt` for a tricked visit)"""
        ap = it.pc_approach.get(self.role) if (it is not None and pcprofile.is_pc()) else None
        if ap:
            def visit(v):
                return (v[pc_visit_ix(it, len(v))] if v else None) if isinstance(v, list) else v
            tx = visit(ap.get('tx', 0)) or 0
            # the height he leaves from: the station's hotspot's, or where a
            # hideout's leave put him (PCApproach `dpx`: its `<actor>_out`,
            # lap_model_s2._leave_place — 212's water exit after the ledge)
            dpx = visit(ap.get('dpx'))
            if 'txt' in ap and self.level is not None and it.is_tricked(self.level.items):
                # the tricked visit's own move (PCApproach `txt`, per visit on a
                # two-way station: the step's tricked variants — 207's sand
                # castle with the crayfish has him splash the kid 154 px on,
                # 214's manipulated pistol 95, 209's hot coal's leave puts him
                # 293 px on, 201's soaped puddle's crash_short 200 on the
                # slip's side)
                tx = visit(ap['txt']) or 0
                dpx = visit(ap.get('dpxt'))
                linked = self.level.items.get(it.linked_item_trick) if it.linked_item_trick else None
                if 'txtl' in ap and linked is not None and linked.tricked and it.tricked \
                        and it.use_tricked_linked:
                    # the linked variant's (PCApproach `txtl`: the visit plays
                    # RottweilerUseLinkedTricked, TrickItem.cs:804-817 —
                    # 209's hot shoe with the gully open, its `jump` 30 px
                    # down into it, lap_model_s2.code_places_linked)
                    tx = visit(ap['txtl']) or 0
                    dpx = visit(ap.get('dpxtl'))
            # (the tricked move resolved now, with this visit's slot, for a
            # trick that lands during the visit: 213's termites on the picnic
            # as he steps aboard — the step re-picks the manip variant on the
            # `boat` post, 0x100393ee, and its exit is the water's)
            late = None
            if 'txt' in ap and not it.is_tricked(self.level.items):
                late = (pc_ap_x(ap, it) + (visit(ap['txt']) or 0), visit(ap.get('dpxt')))
            # (the stand the visit's last action leaves him in, 1 right / 3
            # left: PCApproach `ms`, the untricked visit's — _pc_floor_marks)
            ms = None if it.is_tricked(self.level.items) else visit(ap.get('ms'))
            self._pc_depart = (pc_ap_x(ap, it) + tx, dpx if dpx is not None else pc_ap_px(ap, it),
                               self.sprite.x, self.sprite.y, it, late, ms)
            if os.environ.get('NFH_DEPART_LOG') and self.role == 'Rottweiler':
                import traceback
                print('DEPART t=%.2f arrived %s tricked=%s tx=%s dpx=%s late=%s visit=%s from %s' % (
                    getattr(self.world, 'time', -1), it.name, it.is_tricked(self.level.items), tx, dpx, late, it.pc_use_visit,
                    ' <- '.join('%s:%d' % (f.name, f.lineno) for f in traceback.extract_stack(limit=4)[:-1])), flush=True)
        else:
            self._pc_depart = None
        self._pc_from_x = None

    def _pc_station_route(self, dest, final_step):
        """the PC profile's Season 2 route from the station the pawn stands
        at to another station (Item.pc_approach `routes`: the rooms of the
        GoTo's path finder, fcn.1000a711 -> fcn.1000a421, a Dijkstra on the
        Manhattan distances between the stations' and the doors' hotspots
        and 500 a door) as the mobile zone hops; None elsewhere, where the
        mobile's Helpers.GetShortestPath stays"""
        dep = self._pc_depart
        if dep is None or self.zone is None:
            return None
        pcx, px, x0, y0, src = dep[:5]
        if abs(self.sprite.x - x0) > 0.1 or abs(self.sprite.y - y0) > 0.1:
            return None
        last = final_step[-1] if isinstance(final_step, list) and final_step else final_step
        it = last.get('item') if isinstance(last, dict) and last.get('kind') == 'item' else None
        ap = src.pc_approach.get(self.role) if (src is not None and it is not None) else None
        zones = ((ap or {}).get('routes') or {}).get(it.name) if it is not None else None
        if not zones or zones[0] != self.zone.name or zones[-1] != dest.name:
            return None
        by_name = {z.name: z.pid for z in self.level.zones}
        hops = []
        for z1, z2 in zip(zones, zones[1:]):
            p1, p2 = by_name.get(z1), by_name.get(z2)
            d = next((d for nb, d in self.level.graph.get(p1, ()) if nb == p2), None)
            if d is None or d.disabled or d.locked:
                return None
            hops.append((p2, d))
        return hops

    def _pc_room_route(self, dest, final_step):
        """the PC profile's Season 2 route of a walk from anywhere (pc_route:
        the GoTo's Dijkstra, fcn.1000a711 -> fcn.1000a421) — from the station
        the pawn stands at (its hotspot, _pc_depart) or its x on the room's
        floor line, to the last step's PC point (pc_target)"""
        z = self.zone
        if z is None or getattr(z, 'pc_room', None) is None:
            return None
        dep = self._pc_depart
        if dep is not None and abs(self.sprite.x - dep[2]) <= 0.1 \
                and abs(self.sprite.y - dep[3]) <= 0.1:
            pos = (dep[0], z.pc_room['floor'] + dep[1])
        else:
            pos = (pc_room_x(z, self.sprite.x), z.pc_room['floor'])
        if os.environ.get('NFH_DEPART_LOG') and self.role == 'Rottweiler':
            print('DEPART t=%.2f route from %s: dep=%s sprite=(%.3f, %.3f) -> pos %s' % (
                getattr(self.world, 'time', -1), dest.name if dest is not None else None,
                None if dep is None else (dep[0], dep[1], round(dep[2], 3), round(dep[3], 3), dep[4].name if dep[4] is not None else None),
                self.sprite.x, self.sprite.y, pos), flush=True)
        last = final_step[-1] if isinstance(final_step, list) and final_step else final_step
        return pc_route(self.level, self.role, z, pos, dest, pc_target(self.role, dest, last))

    def _pc_departure_step(self, steps):
        """the PC profile's Season 2 departure: a path that leaves a station
        comes down from the PC object's hotspot to the room's floor first
        (fcn.10009177's first waypoint) — the floor step BuildPathToTarget
        inserts for an off-floor start lasts that run, and a pawn the mobile
        scene keeps on the floor stands it out before its first step; a path
        to a station at the same PC x has no run (straight on), and a level
        script's actor bound for a station of the same PC object walks none
        at all: its GoTo finds the actor at the object's hotspot and returns
        at once (fcn.1000e3e0) — the mobile scene's two use spots (210's
        Mother between her chair and her call, 206's weights, 213's Olga at
        the picnic) are one on the PC, the pawn is put on the next. Woody's
        walks are the player's clicks, not a script's GoTo"""
        dep, self._pc_depart = self._pc_depart, None
        self._pc_from_x = None
        self._pc_from_ms = None
        if dep is None and steps and not self.portal_move:
            # a walk from the floor point the last one ended on: the PC's
            # actor stands on that movement's target (_next_step), on the
            # floor line — the stretch from it is placed (214: Woody's run
            # from 375 to the hatchway's 650, 17 ticks on the original, 3594
            # to 3610)
            at = self._pc_at
            if at is not None and self.zone is not None and at[1] == self.zone.pid \
                    and abs(self.sprite.x - at[2]) <= 1e-6 and abs(self.sprite.y - at[3]) <= 1e-6:
                if self.role == 'Woody' and self.anim.anim is not None:
                    # (his stand after that walk faces its way, ms1 or ms3:
                    # a walk on the same way takes the gait's `start` px
                    # with its first step — 201's Woody off waypoint1 on the
                    # original, 450 to 475 in the first tick; _pc_floor_marks)
                    nm = self.anim.anim.name
                    self._pc_from_ms = 1 if nm == self.stand.get('Right', 'Stand_Right') \
                        else 3 if nm == self.stand.get('Left', 'Stand_Left') else None
                return at[0]
        if dep is None or not steps or self.portal_move:
            return None
        # (the mobile clip may have moved the pawn off its use spot — the
        # remaster's offsets, 212's bench, 205's ski ride — while the PC actor
        # stands at the hotspot, or where the actions' translations left it:
        # nothing but the use has run since the station was reached)
        pcx, px, _x0, _y0, src = dep[:5]
        if src is None or self.zone is None or src.zone != self.zone.pid:
            return None                   # put in another room since (a use's warp)
        last = steps[-1]
        it = last.get('item') if last.get('kind') == 'item' else None
        ap = it.pc_approach.get(self.role) if it is not None else None
        if ap is not None and pc_ap_x(ap, it) == pcx:
            self._pc_from_x = pcx
            sap = src.pc_approach.get(self.role) \
                if (src is not None and self.role != 'Woody') else None
            if sap is not None and sap.get('obj') == ap.get('obj') \
                    and all(st.get('kind') in ('point', 'item') for st in steps):
                tx, ty = self._step_target(last)
                if it.should_walk_up or it.should_walk_down:
                    ty = it.y             # at its use location, climbed
                self.sprite.x, self.sprite.y = tx, ty
                self._arm_item_snap(it, tx)
                self._pc_arrived(it)
                del steps[:]              # arrived: the path finishes at once
            return pcx
        ticks = pcprofile.s2_pass_ticks(self.role, self._pc_gait(), {'in': px}, self.sneaking)
        # (the run starts the walk: a level script's step sets its icon and
        # calls its GoTo in one tick, and the GoTo's mover makes its first
        # move in the next — fcn.10009177 / fcn.10009215; no stand between
        # the station's last action and the walk on any of the 13 levels'
        # runs of the original, the neighbour's, the Mother's and Olga's
        # walks alike. The stands of a few ticks once written here per
        # station were the earlier accounting's)
        if not ticks:
            # on the floor line: the walk's first step leaves the stand the
            # stay left him in (_pc_floor_marks)
            self._pc_from_ms = dep[6] if len(dep) > 6 else None
            return pcx
        secs = ticks / pcprofile.TICKS_PER_SECOND
        first = steps[0]
        if first.get('kind') == 'point' and first.get('y') is not None \
                and abs(first['x'] - self.sprite.x) < 1e-9:
            first['pc_secs'] = secs       # the floor step down from the station
            first['pc_run0'] = (pcx, px)  # (the run's place for the walk step's check)
        else:
            if not first.get('pc_prehold'):
                first['pc_run0'] = (pcx, px)
            first['pc_prehold'] = first.get('pc_prehold', 0.0) + secs
        return pcx

    def _pc_floor_marks(self, steps, x_pc):
        """the PC profile's Season 2 floor: a movement runs along the room's
        floor line from x to x (fcn.10009177's middle waypoint) one axis a
        tick at the gait's record (fcn.10009215), so a walk's stretch of floor
        between two points the PC data places — the station it leaves or
        goes to (Item.pc_approach `x`: its `<actor>` hotspot), a door's
        `<actor>_in` it walks to or the far door's `<actor>_out` it comes
        from (Door.pc_pass `xi` / `xo`) — lasts |dx| of the PC scene at the
        record, whatever the mobile scene's length between the same two
        points: its plain steps carry the stretch (`pc_floor`, the PC px;
        _pc_pass_pace). `x_pc`: the PC x the path leaves from (the station,
        _pc_departure_step), None off one — a stretch with an end the data
        does not place keeps the floor record over the mobile length (the
        data is Season 2's alone)"""
        run = []
        for st in steps:
            hop = st.get('pc_hop')
            if hop is not None:
                # the hop's straight movement has its own pace; the far room's
                # floor starts at the far door's `<actor>_out`
                self._pc_from_ms = None       # (the stand is the walk's first movement's alone)
                run = []
                x_pc = (hop.pc_pass.get(self.role) or {}).get('xo') \
                    if 'transfer' in st else None
                continue
            kind = st.get('kind')
            if kind not in ('point', 'item', 'door'):
                run = []
                x_pc = None
                continue
            if 'pc_secs' in st:
                continue                  # the run down from a station: no dx
            run.append(st)
            end = None
            ty = 0
            hold = st.get('pc_hold_run')
            if kind == 'door':
                # a back door's walk: to the near door's `<actor>_in`, the far
                # room's floor from its `<actor>_out`
                p = st['door'].pc_pass.get(self.role) or {}
                end, after = p.get('xi'), p.get('xo')
                ty = p.get('nb', 0)
            elif hold is not None:
                p = hold[1].pc_pass.get(self.role) or {}
                end = p.get('xi')
                ty = p.get('nb', 0)
                after = None              # the hop's steps set it
            elif kind == 'item':
                ap = st['item'].pc_approach.get(self.role)
                end = after = pc_ap_x(ap, st['item']) if ap else None
                ty = (pc_ap_px(ap, st['item']) or 0) if ap else 0
            elif st is steps[-1] and self._pc_point_x is not None:
                # a walk to a place on the floor line a level script names
                # in the PC room's own px (206's lesson: the Mother to 50 px
                # beside him for the fight, fcn.1000e601) — the stretch ends
                # there
                end = after = self._pc_point_x
                self._pc_point_x = None
            else:
                continue                  # a waypoint: the stretch goes on
            if x_pc is not None and end is not None:
                # (its ends and the height of the movement's target against
                # the floor — the station's hotspot, the near door's
                # `<actor>` — for the walk step's check, _pc_walk_check)
                mark = {'px': abs(end - x_pc), 'x0': x_pc, 'x1': end, 'ty': ty}
                ms, self._pc_from_ms = self._pc_from_ms, None
                if ms in (1, 3) and end != x_pc and (end > x_pc) == (ms == 1):
                    # the walk's first movement goes the way he stands
                    # facing (ms1 right, ms3 left): its first step is the
                    # gait record's `start` px longer (GameLogic 0x10009332;
                    # 211's diving gear to the sweets on the original: ms3
                    # at 1238, 1220 after the first tick)
                    mark['start'] = 1 if ms == 1 else -1
                for s2 in run:
                    s2['pc_floor'] = mark
                    s2['pc_piece'] = mark     # its PC seconds' run (_pc_floor_pace)
            run = []
            x_pc = after

    def _pc1_marks(self, steps):
        """the PC profile's Season 1 walk (tools/pcref/pc_walks_s1.py): game.exe's
        GOTO walks legs between the points its walk job gives its movers — the
        near door's standing point, the far door's after the door step, the
        station's hotspot (PCWalkDoor, PCWalkPoint) — each a mover's ticks
        (pcprofile.s1_leg_ticks: one axis a tick, off the target's x down or up to
        the room's floor line first, along it, then to the target's height), and
        the mobile scene's steps of a leg — its floor, a
        back door's climb and the descent after it, an item's climb — run at one
        pace that lasts the leg (`pc1` on a step, `pc1_out` on a door step for
        the descent). A leg after a door starts in the far door's `leave`'s last
        tick (the walk job pushes the next mover with the run-now flag 1,
        0x4760ad), a door's pass in the last move's tick of the leg before it
        (the door step and its ACTION pushed with the run-now flag 1,
        0x476004-0x476070, 0x474480-0x474496). The neighbour's legs count to
        the update that reads their arrival — the last move's, a tick on for a
        mover of one move — and his walk's job adds its own ticks after it
        (pcprofile.s1_arrive, s1_goto_ticks: a GOTO done on the update after
        the arrival and its case's next job a tick later, three ticks with no
        move; a GOTOENTER's ENTER in the arrival's tick); Woody's the same,
        his click's follow-up in the arrival's tick (_pc1_kind). A visit
        inside a case keeps the earlier count — the GOTO done in the tick of
        its last move, two ticks with no move (_pc1_close). Each leg's mover
        starts from the neighbour's animation (`anim`, Pawn.pc1_anim): the
        walk's first from his own — after a reaction the one its list left
        him in —, a leg after a via from the via's arrival, after a door
        from the pass's (PCWalkDoor `next`)"""
        pre = self.pc1_anim
        # a walk whose legs the profile cannot lay walks at the mobile's pace:
        # where it leaves him standing is not known
        self.pc1_pose(None)
        z = self.zone
        if z is None:
            return
        start = self._pc1_here()
        if start is None:
            return
        # a room with no PC room to map a place into (the porch — tools/pcref/
        # pc_walks_s1.py) walks by the PC only from a point stood on: Woody's
        # level.xml start, on the street's floor line (PCStart)
        wr0 = getattr(z, 'pc_walk_room', None)
        floor0 = wr0['floor'] if wr0 is not None else start[1]
        gait = self._pc_gait()
        v_floor = pcprofile.walk_speed(self.role, self.sneaking, 1.0, 0.0, gait=gait)
        v_vert = pcprofile.walk_speed(self.role, self.sneaking, 0.0, 1.0, climbing=True, gait=gait)
        if not v_floor or not v_vert:
            return
        x, y = self.sprite.x, self.sprite.y
        zone = z
        speeds = (v_floor, v_vert)
        # (a walk after a walk-by's or a slip's handler is the class's case
        # run again — its ICON, a new GOTO and a new mover: from the
        # animation the handler's list left, the `start` px with it. 106 on
        # the original: the soap's slip and shout2_extra's ms3, ICON bath at
        # 3136, the first move 525 -> 507 — 18 px; taken as the stopped
        # walk's own mover going on, with none, the walk was a move long)
        leg = {'from': start, 'nat': 0.0, 'after': False, 'floor': floor0, 'v': speeds,
               'anim': pre}
        legs = [leg]
        n = len(steps)
        # the station's room GoTo (PCCaseRoom): its case ends as the pass into
        # the station's room does (the GoTo done under its walk job, 0x476335
        # -> 0x476407), the station's case's GOTO walks on from the far door a
        # tick later — that leg its walk's first, not a leg after a pass
        fin = steps[-1] if steps else None
        room_zone = None
        if fin is not None and fin.get('kind') == 'item' and self.role != 'Woody':
            fit = fin['item']
            cr = fit.pc_case_room
            if (cr[pc_visit_ix(fit, len(cr))] if cr else False) if isinstance(cr, list) else bool(cr):
                room_zone = fit.zone

        def reach(st, x, y, tx, ty):
            # a step's walk, straight at its target (the WALK velocity), ends
            # within its MinDistToNextMove (_min_dist, the arrival test):
            # where the pawn stops, and the path the leg's pace spreads over
            # (103's mailbox 0.39 u short of its x — the leg ran 0.5 s fast)
            dist = ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
            near = self._min_dist(st)
            st['pc1_d'] = [0.0, 0.0]         # the step's floor and climb run (_pc1_left)
            if dist <= near:
                return x, y
            leg['nat'] += (dist - near) / v_floor
            st['pc1_d'][0] = dist - near
            k = near / dist
            return tx - (tx - x) * k, ty - (ty - y) * k

        for i, st in enumerate(steps):
            kind = st.get('kind')
            last = i == n - 1
            if kind == 'point':
                tx, ty = st['x'], st.get('y', self.floor_y(zone))
                x, y = reach(st, x, y, tx, ty)
                st['pc1'] = leg
                if st.get('pc1_via') is not None and not last:
                    # a GOTO of its own ends there (PCWalkVia), in its last
                    # move's tick; the next one walks from it
                    via = tuple(st['pc1_via'])
                    self._pc1_close(leg, via, gait, True, self._pc1_kind('goto'))
                    leg = {'from': via, 'nat': 0.0, 'after': False, 'floor': zone.pc_walk_room['floor'],
                           'v': speeds, 'anim': self._pc1_leg_end(leg)}
                    legs.append(leg)
                    continue
                if last:
                    # (a list's GoTo to an object of the PC scene — the skate
                    # list's anc/inside, fcn.0044ac80 at 0x4633c1: its point
                    # and a GOTO's ticks after the arrival)
                    to = st.get('pc1_to')
                    end = tuple(to) if to else self._pc1_map(zone, tx, ty)
                    if end is None:
                        self._pc1_unmark(steps)
                        return
                    self._pc1_close(leg, end, gait, True, self._pc1_kind('goto' if to else 'room', 'walk'))
            elif kind == 'door':
                d = st['door']
                other = self.level.door_by_pid(d.link_to)
                floor = self.floor_y(zone)
                tx = d.x + d.dx
                sign = (tx > x) - (tx < x)       # the step's _step_sign
                x, y = reach(st, x, y, tx, floor)
                if d.should_walk_up:
                    st['pc1_d'][1] = max(0.0, abs(d.y - floor) - self._use_thr(d))
                    leg['nat'] += st['pc1_d'][1] / v_vert
                pw = d.pc_walk.get(self.role)
                if not pw or other is None:
                    # a pass the PC data has no standing points for (the front
                    # door: the neighbour's `neighbor` hotspots are missing on
                    # anc/fro and fro/anc): the path keeps the mobile pace
                    self._pc1_unmark(steps)
                    return
                st['pc1'] = leg
                near = pw['near']
                self._pc1_close(leg, near, gait, False, self._pc1_kind('room', 'walk'))
                zone = self.level.zone_by_pid(other.zone) or zone
                far = pw['far']
                wr = getattr(zone, 'pc_walk_room', None)
                if wr is None:
                    # the far room has no PC room (the porch): the mobile pace
                    self._pc1_unmark(steps)
                    return
                # the pass's ACTIONs leave his animation: the far door's
                # `leave`'s next (PCWalkDoor `next`), else the near leg's
                nx = pw.get('next') if self._pc1_posed else None
                leg = {'from': far, 'nat': 0.0, 'after': room_zone is None or other.zone != room_zone,
                       'floor': wr['floor'], 'v': speeds, 'anim': nx or self._pc1_leg_end(leg)}
                legs.append(leg)
                # the far door's placement (_warp_through: Woody's the door's
                # own exit offset)
                if self.role == 'Woody':
                    x, y = other.x + other.delta_exit[0], other.y + other.delta_exit[1]
                else:
                    x, y = other.x + self.door_delta[0], other.y + self.door_delta[1]
                if d.should_walk_up:
                    # the descent comes down at the near door's x when the
                    # placement lies past it (the DESCEND state's snap,
                    # MoveToItem's head, Pawn.cs:1735-1738 — 103's back door
                    # 0.17 u right of the placement)
                    back = (tx > x) - (tx < x)
                    if getattr(d, 'passable', True) and sign != 0 and back != 0 and back != sign:
                        x = tx
                    ffloor = self.floor_y(zone)
                    leg['nat'] += max(0.0, (y - ffloor) - self.zone_threshold) / v_vert
                    y = ffloor
                st['pc1_out'] = leg
                if last:
                    self._pc1_close(leg, far, gait, True, self._pc1_kind('room', 'walk'))
            elif kind == 'item':
                it = st['item']
                floor = self.floor_y(zone)
                x, y = reach(st, x, y, st['x'], floor)
                if it.should_walk_up:
                    # the climb at the floor record (walk_speed: ITEM_CLIMB
                    # is not a door's climb)
                    climb = max(0.0, abs(it.y - floor) - self._use_thr(it))
                    st['pc1_d'][0] += climb
                    st['pc1_c'] = climb
                    leg['nat'] += climb / v_floor
                st['pc1'] = leg
                end = self._pc1_item_point(it)
                if end is None:
                    end = self._pc1_map(zone, st['x'], floor)
                if end is None:
                    self._pc1_unmark(steps)
                    return
                self._pc1_close(leg, end, gait, last, self._pc1_kind(self._pc1_case(it), 'enter'),
                                empty=self._pc1_empty(it))
            else:
                self._pc1_unmark(steps)
                return
        # his movers walk him (their walking animation, mg0-mg3); a walk with
        # none — a visit inside a case, no move — leaves it as it was
        moves = any('to' in lg and not lg.get('list') and tuple(lg['from']) != tuple(lg['to'])
                    for lg in legs)
        self.pc1_pose('mg' if moves else pre)
        # a walk laid once the pawn's movement of the frame has run (a
        # routine's update after the pawns', the pawn's own arrival): its
        # first move comes a frame on — that frame is the leg's first. The
        # PC's job runs in the tick it is pushed in or the next, never a
        # frame of the port's on: each such walk ran a frame over its ticks,
        # 101's lap 3 frames in 2445 — 489.6 ticks for the original's 489
        if self._move_frame == pcprofile.FRAME or self.pc_replay:
            # (and a click held back while a blocking clip ran — the
            # entrance's `start`, a hideout's leave — replayed after the
            # frame that ended it: the PC had queued its GOTO behind that
            # job, its first update the tick the job ends in)
            legs[0]['el'] = pcprofile.FRAME_DT

    def pc1_pose(self, anim):
        """the Season 1 neighbour's animation is now `anim` (pc1_anim; None:
        not known) — Woody's is not kept"""
        if self._pc1_posed:
            self.pc1_anim = anim

    def _pc1_leg_end(self, leg):
        """the animation a leg leaves him in: its mover's arrival's
        (pcprofile.s1_arrival_anim), the one it started from where it has no
        mover (a visit inside a case); None for a pawn whose animation is
        not kept"""
        if not self._pc1_posed:
            return None
        a = leg.get('anim')
        if leg.get('list') or 'to' not in leg:
            return a
        fx, fy = leg['from']
        tx, ty = leg['to']
        return pcprofile.s1_arrival_anim(fx, fy, tx, ty, leg['floor'], a)

    @staticmethod
    def _pc1_unmark(steps):
        for st in steps:
            for k in ('pc1', 'pc1_out', 'pc1_d', 'pc1_c'):
                st.pop(k, None)

    def _pc1_pace(self, leg):
        """the leg's pace factor this frame: the natural seconds of its path
        still to walk over its PC seconds still to run (`el`, counted in
        Pawn.tick) — the step machine's frames with no move (a step's
        arrival, the last frame's share of each step's walk) come out of the
        pace, and the leg lasts its ticks (at one fixed pace 103's legs ran
        2-4 frames over them). A gait changed on the way (Woody's sneak
        toggled) stretches the time still to run as the fixed pace did: the
        leg's pace factor is its mobile path over the PC's"""
        gait = self._pc_gait()
        v = (pcprofile.walk_speed(self.role, self.sneaking, 1.0, 0.0, gait=gait),
             pcprofile.walk_speed(self.role, self.sneaking, 0.0, 1.0, climbing=True, gait=gait))
        if not v[0] or not v[1]:
            return leg['scale']
        nat = self._pc1_left(leg, v)
        if nat is None:
            return leg['scale']
        end = leg.setdefault('end', leg['secs'])
        el = leg.get('el', 0.0)
        if v != leg['v']:
            was = self._pc1_left(leg, leg['v'])
            if was:
                leg['end'] = end = el + (end - el) * nat / was
            leg['v'] = v
        return nat / max(end - el, 1.0 / 60.0)

    def _pc1_place_at(self, it):
        """a Season 1 visit inside a PC case (_pc1_case 'list': PCCaseGoto
        false): no GOTO and no move on the PC — the case's list goes on, its
        next element the tick after the last — so the pawn is put on the
        mobile item's use spot (a climbed one's height), the PC point he
        stands on the item's where it has one. False where the item is in
        another zone (its walk goes, as a snap: _pc1_close)"""
        if self.zone is None or it.zone != self.zone.pid:
            return False
        self.sprite.x = it.move_x(self.role)
        if it.should_walk_up or it.should_walk_down:
            # where a climb from his height would stop: the edge of the use
            # height's band, a hair inside (104's shelf, the deodorant then
            # the aftershave)
            my = it.y + it.dy
            thr = self.item_threshold + it.delta_use_height - 1e-4
            self.sprite.y = min(max(self.sprite.y, my - thr), my + thr)
        else:
            self.sprite.y = self.floor_y()
        self.pos_snap = True
        pt = self._pc1_item_point(it)
        if pt is not None:
            self.pc1_stand_at(pt)
        return True

    def _pc1_snap_dist(self):
        """the move a snap of a leg with no PC move makes this frame: the WALK
        step's target, or a climb's or descent's rest to its arrival test (a
        hair inside it, as _pc1_left reads it)"""
        x, y = self.sprite.x, self.sprite.y
        eps = 1e-4
        if self.state == self.DOOR_CLIMB:
            d = self._step['door']
            return max(0.0, abs(d.y - y) - self._use_thr(d) + eps)
        if self.state == self.ITEM_CLIMB:
            it = self._step['item']
            return max(0.0, abs(it.y - y) - self._use_thr(it) + eps)
        if self.state == self.DESCEND:
            return max(0.0, (y - self.floor_y()) - self.zone_threshold + eps)
        tx, ty = self._step_target()
        return ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5

    def _pc1_left(self, leg, v):
        """the natural seconds of the leg's path still to walk at the floor
        and climbing records `v`: the current step's rest from where the pawn
        is (the arrival tests of the WALK, DOOR_CLIMB, ITEM_CLIMB and DESCEND
        states, a hair inside them), the later steps' runs as _pc1_marks laid
        them out"""
        v_floor, v_vert = v
        st = self._step
        x, y = self.sprite.x, self.sprite.y
        eps = 1e-4
        if self.state == self.WALK:
            tx, ty = self._step_target()
            dist = ((tx - x) ** 2 + (ty - y) ** 2) ** 0.5
            nat = max(0.0, dist - self._min_dist() + eps) / v_floor
            d = st.get('pc1_d')
            if d is not None:
                # the climb after the walk: a walk-up door's at the climbing
                # record, a walk-up item's at the floor's
                nat += d[1] / v_vert + st.get('pc1_c', 0.0) / v_floor
        elif self.state == self.DOOR_CLIMB:
            d = st['door']
            nat = max(0.0, abs(d.y - y) - self._use_thr(d) + eps) / v_vert
        elif self.state == self.ITEM_CLIMB:
            it = st['item']
            nat = max(0.0, abs(it.y - y) - self._use_thr(it) + eps) / v_floor
        elif self.state == self.DESCEND:
            nat = max(0.0, (y - self.floor_y()) - self.zone_threshold + eps) / v_vert
        else:
            return None
        for s in self.steps:
            if s.get('pc1') is not leg:
                break
            d = s.get('pc1_d')
            if d is not None:
                nat += d[0] / v_floor + d[1] / v_vert
        return nat

    def _pc1_kind(self, kind, woody=None):
        """the job a Season 1 walk of the pawn ends in (pcprofile.S1_GOTO_TAIL):
        the neighbour's `kind`, Woody's `woody` (his click's: the GOTO with his
        action, the door step or the hideout's ENTER as its follow-up, a walk
        job alone on the floor); None where the walk's ticks keep the mover's
        count alone — a visit inside a PC case (no GOTO of the PC's: a split
        case's later visits, another item's share of it). A reaction's walk
        to an object with no PC case of its own (goto_item's `pc1_goto`: the
        level class's or the reaction list's GOTO — the pet after the
        alarm's search, fcn.0044ac80 at 0x47a82f; a fixing tool and its
        give back; the antenna's run) ends in a GOTO's"""
        if self.role == 'Woody':
            return woody
        if kind is None and self._pc1_reaction_goto:
            return 'goto'
        return kind

    def _pc1_case(self, it):
        """the job the neighbour's PC case for the coming visit to `it` walks
        in: 'goto' (the case's GOTO, PCCaseGoto), 'enter' (a GOTOENTER,
        PCCaseEnter), 'list' (a visit inside a case: PCCaseGoto false — a
        split case's later visits, another item's share of it, a case with
        no GOTO), None where the item has no PC case (a reaction's walk)"""
        def visit(v):
            return (v[pc_visit_ix(it, len(v))] if v else False) if isinstance(v, list) else bool(v)
        if it is None or it.pc_case_goto is None:
            return None
        if not visit(it.pc_case_goto):
            return 'list'
        return 'enter' if visit(it.pc_case_enter) else 'goto'

    def _pc1_empty(self, it):
        """the ticks of the job-less cases before the neighbour's PC case for
        the coming visit to `it` (PCCaseEmpty, per visit)"""
        v = getattr(it, 'pc_case_empty', None) if (it is not None and self.role != 'Woody') else None
        if v is not None and getattr(it, 'pc_case_empty_tricked', None) is not None \
                and it.is_tricked(self.level.items):
            v = it.pc_case_empty_tricked  # (the tricked arm's list sits in a case the plain visit passes)
        if self._pc1_broken(it):
            v = 0                         # (the broken arm is the GOTO's own next case)
        if it is not None and self.zone is not None and it.zone == self.zone.pid:
            # a station whose case follows its room's GoTo (PCCaseRoom),
            # walked to inside that room: the class is in the station's own
            # case — the level's first (101's sofa: case 0 the sofa's ICON
            # and GOTOENTER, 0x4708df, the ENTER 25 ticks after the ICON at
            # 38, as 102's), or after a reaction there (the antenna's
            # repair, then the sofa's case: the oracle's 101, the first move
            # at 1854 and the ENTER on its 21st at 1874) — the room's GoTo
            # is the window's case's, and the case between them with it
            cr = it.pc_case_room
            if (cr[pc_visit_ix(it, len(cr))] if cr else False) if isinstance(cr, list) else bool(cr):
                v = 0
        if isinstance(v, list):
            v = v[pc_visit_ix(it, len(v))] if v else 0
        return int(v or 0)

    def _pc1_close(self, leg, end, gait, last, kind=None, empty=0):
        """a leg's PC seconds and the pace factor of its mobile steps: the
        ticks up to the update that reads its arrival (pcprofile.s1_arrive)
        and, on the walk's last, its job's (`kind`: pcprofile.s1_goto_ticks)"""
        fx, fy = leg['from']
        t = pcprofile.s1_leg_ticks(self.role, gait, fx, fy, end[0], end[1], leg['floor'],
                                   sneaking=self.sneaking, anim=leg.get('anim')) or 0
        leg['list'] = kind == 'list'
        if kind == 'list':
            # a visit inside a PC case: no GOTO and no mover — the case's list
            # goes on, its next element starting the tick after the last ends
            # (the stays'): the mobile steps are a snap
            t = 0
        elif kind is not None:
            # with no move and no door the walk job ends inside the GOTO's
            # first update (own)
            t = pcprofile.s1_goto_ticks(kind, t, leg['after'], own=t == 0 and not leg['after']) \
                if last else pcprofile.s1_arrive(t, leg['after'])
            t = max(t, 0)
            if last:
                # the job-less cases before the visit's case, a tick each
                # (PCCaseEmpty), on the walk's last leg
                t += empty
        elif leg['after'] and t > 0:
            t -= 1                        # its first move in the leave's last tick
        if kind is None and not last and t > 0:
            # the walk job pushes the door step with the run-now flag 1 in the
            # update its mover arrives in (0x476004-0x476070), the step its
            # ACTION the same way (0x474480-0x474496): the pass starts in the
            # leg's last move's tick
            t -= 1
        if kind is None and last and t == 0 and not leg['after']:
            # no move and no door: the walk job ends inside the GOTO's first
            # update, the GOTO on its second — the next step two ticks on
            t = 2
        leg['to'] = tuple(end)
        leg['last'] = bool(last)
        leg['secs'] = t / pcprofile.TICKS_PER_SECOND
        leg['scale'] = leg['nat'] / leg['secs'] if leg['secs'] > 0.0 and leg['nat'] > 0.0 \
            else (None if leg['nat'] > 0.0 else 1.0)

    def _pc1_leg(self):
        """the Season 1 leg the pawn's movement belongs to (Pawn._pc1_marks)"""
        st = self._step
        if st is None or not pcprofile.is_pc():
            return None
        if self.state == self.DESCEND:
            return st.get('pc1_out')
        return st.get('pc1')

    def pc1_point_now(self):
        """the PC point the Season 1 pawn is on at this frame: on a leg the
        mover's after the ticks the leg has run (pcprofile.s1_leg_point — its
        first move in the leg's opening tick, an `after` leg's in the pass's
        last tick before it; game.exe's nearobj test reads the actor's x
        before the tick's actors' pass, fcn.00472390), else the point it
        stands on (_pc1_here); and its PC room"""
        z = self.zone
        r = getattr(z, 'pc_walk_room', None) if z is not None else None
        if r is None:
            return None, None
        leg = self._pc1_leg() if self.state in self.MOVING else None
        if leg is not None and 'to' in leg:
            n = int(leg.get('el', 0.0) * pcprofile.TICKS_PER_SECOND + 1e-6) + (1 if leg['after'] else 0)
            fx, fy = leg['from']
            return pcprofile.s1_leg_point(self.role, self._pc_gait(), fx, fy, leg['to'][0], leg['to'][1],
                                          leg['floor'], n, sneaking=self.sneaking,
                                          anim=leg.get('anim')), r['room']
        return self._pc1_here(), r['room']

    def _pc1_here(self):
        """the PC point the pawn stands at: the station it came to, as long as
        it stands where it got there, else its place mapped into the PC room"""
        for at in (self._pc1_at, self._pc1_door_at):
            if at is not None and self.zone is not None and at[1] == self.zone.pid \
                    and abs(self.sprite.x - at[2]) < 0.15 and abs(self.sprite.y - at[3]) < 0.4:
                # (the door's far point where the path that went on from it
                # was cut before a move: 114's alarm run, the search in the
                # bedroom's door and the GoTo to the dog from there)
                return at[0]
        return self._pc1_map(self.zone, self.sprite.x, self.sprite.y)

    def _pc1_map(self, zone, x, y):
        """a place of the mobile scene in its PC room (PCWalkRoom): the zone's
        walking span onto the room's path, the height above the floor at 96 px a
        unit"""
        r = getattr(zone, 'pc_walk_room', None) if zone is not None else None
        if r is None:
            return None
        span = zone.play_right - zone.play_left
        fx = (x - zone.play_left) / span if span > 0 else 0.5
        px = r['x1'] + fx * (r['x2'] - r['x1'])
        up = max(0.0, y - self.floor_y(zone)) * pcprofile.PX_PER_UNIT
        return (int(round(px)), int(round(r['floor'] - up)))

    def _pc1_item_point(self, it):
        """the station's PC point for the coming visit (PCWalkPoint), None where
        the PC's station lies in another room than the item's zone (the leg is
        then the mobile's own, mapped into its room)"""
        p = it.pc_walk.get(self.role) if it is not None else None
        if self._pc1_broken(it):
            # (the broken station: its case's GOTO point, the walk's last via)
            vias = (it.pc_walk_via or {}).get(self.role)
            if vias:
                p = vias[-1]
        if it is not None and it.tricked and it.pc_walk_tricked.get(self.role):
            # the case's IsVariant walks to the tricked object's own hotspot
            # (PCWalkPointTricked: 109's case 17, GoTo anc/pigout, 0x46a4fc)
            p = it.pc_walk_tricked[self.role]
        tool = self.fixing_item
        if it is not None and tool is not None and tool.pc_tool_point and it is not tool:
            # carrying the tool: its case walks him with it to its own point
            # before the use there (PCToolPoint: 110's extinguisher to
            # bal/barbecue_burn, 20 px below the barbecue's hotspot — case
            # 9's GOTO, 0x4602f6; the mobile's walk goes to the item it
            # fixes, 110's fuel beer); the walk back to give it is the
            # tool's own (111's vacuum)
            p = tool.pc_tool_point
        if not p:
            return None
        if isinstance(p[0], list):
            p = p[pc_visit_ix(it, len(p))]
        z = self.level.zone_by_pid(it.zone)
        r = getattr(z, 'pc_walk_room', None) if z is not None else None
        if r is None or (len(p) > 2 and p[2] != r['room']):
            return None
        return (p[0], p[1])

    def pc1_goto_ticks(self, point, x_only=False, kind='goto'):
        """a Season 1 GOTO from where the pawn stands to `point` ([x, y, room] of
        its PC room): (ticks to the next job's first update, the PC point
        reached, the animation its mover leaves him in — pcprofile.
        s1_arrival_anim, for pc1_pose) — the mover's (pcprofile.s1_leg_ticks,
        from his animation now) to the arrival and the
        job's after it (pcprofile.s1_goto_ticks, `kind`); x_only is
        CreateGoToObjXJob's (fcn.0047a4a0: the hotspot's x at the actor's own
        y), which reads the point before it walks — two ticks where he stands;
        the repair's GOTO (fcn.0047ae70) is skipped on the point
        (isActorAtObject, fcn.0047aa90): 0 ticks. None outside the point's
        room"""
        z = self.zone
        r = getattr(z, 'pc_walk_room', None) if z is not None else None
        if not point or r is None or (len(point) > 2 and point[2] != r['room']):
            return None
        here = self._pc1_here()
        if here is None:
            return None
        to = (point[0], here[1]) if x_only else (point[0], point[1])
        if not x_only and tuple(here) == to:
            return 0, to, self.pc1_anim
        t = pcprofile.s1_leg_ticks(self.role, self._pc_gait(), here[0], here[1], to[0], to[1],
                                   r['floor'], sneaking=self.sneaking, anim=self.pc1_anim) or 0
        end = pcprofile.s1_arrival_anim(here[0], here[1], to[0], to[1], r['floor'], self.pc1_anim)
        return pcprofile.s1_goto_ticks('x' if x_only else kind, t, own=t == 0), to, end

    def pc1_at_point(self, point):
        """isActorAtObject (fcn.0047aa90): the pawn in the point's PC room on
        the very point ([x, y, room])"""
        z = self.zone
        r = getattr(z, 'pc_walk_room', None) if z is not None else None
        if not point or r is None or (len(point) > 2 and point[2] != r['room']):
            return False
        here = self._pc1_here()
        return here is not None and tuple(here) == (point[0], point[1])

    def pc1_stand_at(self, point):
        """the pawn stands on a PC point: the next walk leaves from it"""
        if self.zone is not None and point is not None:
            self._pc1_at = (tuple(point), self.zone.pid, self.sprite.x, self.sprite.y)

    def _pc1_arrived(self, st):
        """the station reached: the next walk leaves from its PC point"""
        leg = st.get('pc1')
        if leg is not None and 'to' in leg and self.zone is not None:
            self._pc1_at = (leg['to'], self.zone.pid, self.sprite.x, self.sprite.y)

    def _pc_back_door_pace(self, door, key, dist):
        """a back door's climb (`in`) or descent (`out`) pace under the
        profile: `dist` u over the PC run's ticks at the gait's vertical
        record (Door.pc_pass); None without the pass"""
        p = door.pc_pass.get(self.role) if (door is not None and pcprofile.is_pc()) else None
        if not p:
            return None
        ticks = pcprofile.s2_pass_ticks(self.role, self._pc_gait(), pc_pass_piece(p, key), self.sneaking)
        if not ticks or dist <= 0.0:
            return None
        frames = int(round(ticks * 60.0 / pcprofile.TICKS_PER_SECOND))
        if frames > 1:
            # the run lasts its ticks from the frame its state begins to the
            # frame the next thing starts in. The climb's first move is the
            # next frame's (MoveToDoor's first call returns) and the strips
            # start in the frame after its last: one frame less of moves, a
            # hair past the use test's edge. The descent moves from its first
            # frame and its arrival test (strictly inside the zone's
            # threshold) wants the hair too — at the bare pace it took a
            # frame more. 212's throne to the whip on the original: the last
            # move up in 217 and the `enter` from 218, the descent's last px
            # and the first step along the floor in 264 — the stand 0.4
            # ticks late over those frames
            return (dist + 1e-6) * 60.0 / (frames - 1 if key == 'in' else frames)
        return dist * pcprofile.TICKS_PER_SECOND / ticks

    # -- door transit -------------------------------------------------------
    def _door_anims(self, door):
        """the (Leave, Enter) door strips per pawn class: each override of
        PlayDoorLeave/EnterAnimation plays its own Door pair — Woody
        (Woody.cs:452-463), the Rottweiler (Rottweiler.cs:363-373), the
        Mother (Mother.cs:63-73), Olga (Olga.cs:94-104; her fields ship
        NONE on every door) — through Door.Play<Role>Enter/LeaveAnimation
        (Door.cs:85-139). The base Pawn plays no door strip at all
        (Pawn.cs:1615-1635); no other pawn class ever paths through a door
        (the Kid has no routine), so it falls to the same null branch."""
        if self.role == 'Woody':
            return door.leave, door.enter
        if self.role == 'Rottweiler':
            return door.rott_leave, door.rott_enter
        if self.role == 'Mother':
            return door.mother_leave, door.mother_enter
        if self.role == 'Olga':
            return door.olga_leave, door.olga_enter
        return None, None

    def _wait_for_passing(self, door, other):
        """MoveToDoor's head (Pawn.cs:1359-1364, MoveToAdjacentZone's
        1271-1276): a pair held by another pawn parks this one standing —
        every frame, so the retry rides the state that called"""
        holder = next((p for p in (door.passing, other.passing) if p is not None and p is not self), None)
        if holder is not None and not self._pc1_pair_free(holder):
            self.velocity = (0.0, 0.0)   # Velocity = zero, then the stand
            self._stand()
            return True
        return False

    def _pc1_doors(self):
        """the PC profile's Season 1 door step (pcprofile.doors_concurrent)"""
        return pcprofile.is_pc() and pcprofile.doors_concurrent() and not self.nfh2

    def _pc1_pair_free(self, holder):
        """game.exe's door step (update 0x474590) waits on its door's
        standing point while the door's flag 8 is up (fcn.0043c2b0 at
        0x474723) — raised on both doors of the pair by the pass that holds
        them (fcn.004741e0: fcn.0043c280 at 0x474212 and 0x474221) and
        dropped in that door step's last update (0x4749d7, 0x4749e4), the
        tick its ACTION is done in: the pass's last tick here. Woody's jobs
        run before the neighbour's in a tick — the neighbour's step finds
        the pair free in that very tick, Woody's the tick after the
        neighbour's pass (the original's runs: 108, Woody out of the
        bedroom's back door in update 1233 and the neighbour, on 572/370
        since 1229, into it in 1233; 109's 1734 and 1818, 107's 3408 the
        same; 113's 4508 — the neighbour out, Woody in at 4509 — 110's 2226,
        112's 1108 and 1731, 114's 1736)"""
        end = holder._pc1_pass_end
        w = self.world
        return self._pc1_doors() and self.role == 'Rottweiler' and holder.role == 'Woody' \
            and end is not None and w is not None \
            and w.time >= end - 1.0 / pcprofile.TICKS_PER_SECOND - pcprofile.TIMER_EPS

    def _pc1_strip_ticks(self, door, name, key):
        """the ticks a Season 1 door strip of this pawn's lasts: the door's
        own record (Door.pc_door_ticks), else its type's (pcprofile.DOOR_TICKS
        — the near door's `enter` for a Leave strip, the far door's `leave`
        for an Enter one); 0 when not known"""
        t = door.pc_door_ticks.get(self.role, {}).get(key)
        if t:
            return t
        m = pcprofile.DOOR_CLIP.match(name or '')
        tt = pcprofile.door_ticks(m.group(1), m.group(2), self.nfh2) if m else None
        return tt[0 if m.group(3) == 'Leave' else 1] if tt else 0

    def _begin_transit(self, door):
        """MoveToDoor's portal branch. A flat door fires both sides at once; a
        walk-up door climbs first and then runs Leave -> Enter sequentially
        (OnDoorLeaveAnimationFinished chains the far side). A pre-armed
        PortalMove (BuildPathToTarget, see _route) lands here without the
        walk and stays armed through a wait."""
        other = self.level.door_by_pid(door.link_to)
        if other is None:
            self.state = self.IDLE
            return
        if not (pcprofile.is_pc() and door.pc_pass.get(self.role)) \
                and not (self._pc1_doors() and door.should_walk_up) \
                and self._wait_for_passing(door, other):
            return                        # IsOtherPawnPassing: wait standing
                                          # (the PC's claim otherwise, _pc_claim_marks;
                                          # Season 1's door step waits on the door's
                                          # standing point, up the climb: _pc1_pair_free)
        self.portal_move = False          # the pre-arm is consumed
        if door.should_walk_up:
            # MoveToDoor's first call raises PortalMove and MovingUp and
            # returns (cs:1367-1371): the climb strip and its velocity start
            # next frame, and the walk's Velocity integrates once more now
            self.state = self.DOOR_CLIMB
            # the PC profile: the climb lasts the Season 2 pass's `in` run
            # (the walk up to the near door's `<actor>_in`)
            thr = self.item_threshold + door.delta_use_height
            dist = abs(door.y - self.sprite.y) - thr
            self._pc_climb_pace = self._pc_back_door_pace(door, 'in', dist)
            if self._step is not None and self._step.get('pc_claim_up'):
                # the climb's part to the `<actor>` hotspot (`nb`): the
                # route's movement, the pass pushed once it is done
                p = door.pc_pass.get(self.role) or {}
                gait = self._pc_gait()
                whole = pcprofile.s2_pass_ticks(self.role, gait, pc_pass_piece(p, 'in'), self.sneaking)
                part = pcprofile.s2_pass_ticks(self.role, gait, {'in': p.get('nb', 0)}, self.sneaking)
                self._pc_climb_claim = (self.sprite.y, max(dist, 0.0) * part / whole
                                        if whole and part else 0.0)
            return
        # a finished-entrance pass through an ExitDoor asks first
        # (Pawn.cs:1378-1383; ExitConfirmationShown latches for the retry):
        # Woody.ShowExitConfirmation raises the dialog (Woody.cs:552-556)
        # over the base's park (cs:1445-1450); the application hangs the
        # dialog on World.show_exit_confirmation — the bare viewer has none
        # and passes straight through
        if door.exit_door and not self.exit_confirmation_shown \
                and self.finished_entrance and self.role == 'Woody' \
                and self.world is not None \
                and self.world.show_exit_confirmation is not None:
            self.exit_confirmation_shown = True
            self.waiting_for_exit_confirmation = True
            self.movement_paused = True   # PauseMovement, Velocity = 0
            self.velocity = (0.0, 0.0)
            self.world.show_exit_confirmation(self)
            return
        self.use_door_at_once = False     # Pawn.cs:1393
        # a flat door fires both strips at once, the PC's door step its two
        # ACTION entries (pcprofile.doors_concurrent)
        self._transit_animations(door, other, sequential=False)

    def continue_exit(self):
        """Pawn.ContinueExit (Pawn.cs:1510-1515): ContinueMovement, the
        portal flag and the wait dropped — the next arrival re-enters
        MoveToDoor past the latched ExitConfirmationShown"""
        self.movement_paused = False
        self.portal_move = False
        self.waiting_for_exit_confirmation = False

    def abort_exit(self):
        """Pawn.AbortExit (Pawn.cs:1500-1508): EndPortalMove(abort) drops
        the portal flags without TakeNextStep, StopMovement + ContinueMovement
        leave the move inert (MoveLocationChanged false: the path no longer
        drives, as the alerter's RestartMovement models it), the latch
        clears, SwitchToStandAnimation"""
        self.portal_move = False
        self.steps = []
        self._step = None
        self._pc_release()
        self.state = self.IDLE
        self.movement_paused = False
        self.exit_confirmation_shown = False
        self.waiting_for_exit_confirmation = False
        self._stand()

    def _transit_animations(self, door, other, sequential):
        self.state = self.DOOR_ANIM
        # PlayDoorLeaveAnimation: SetHidden(true) hides the controller for
        # every pawn, and the `is Woody` branch hides Woody's own too
        # (Pawn.cs:1615-1635) — the door sheets contain the walking figure
        self.hidden = True
        self.sprite.hidden = True
        self.is_warping = True            # PlayDoorLeaveAnimation: IsWarping
        if self.role == 'Woody':
            # Woody's override locks the input for the span of the pass
            # (Woody.cs:459-463); without this a click landing mid-transit
            # builds a second route through the same door and the pass
            # animation plays twice
            self.input_locked = True
        # (a pass begun in the last tick of Woody's — _pc1_pair_free: the
        # door his far strip still runs on takes this pawn's own once it ends)
        held = next((p for p in (door.passing, other.passing)
                     if p is not None and p is not self and p._exit_door is not None), None) \
            if self._pc1_doors() else None
        held_door = held._exit_door if held is not None else None
        self._exit_door = other
        door.passing = other.passing = self
        if self.world:
            self.world.zone_reaction(door.zone, 'leave')
            if not sequential:
                self.world.zone_reaction(other.zone, 'enter')
        leave_anim, _ = self._door_anims(door)
        _, enter_anim = self._door_anims(other)
        self._pc1_pass_end = None
        t0 = self.world.time if self.world is not None else 0.0
        if self._pc1_doors() and self.world is not None:
            # the pass lasts its ACTION step, the longer of its two entries
            # (pcprofile.DOOR_TICKS)
            n = max(self._pc1_strip_ticks(door, leave_anim, 'enter'),
                    self._pc1_strip_ticks(other, enter_anim, 'leave'))
            if n:
                self._pc1_pass_end = t0 + n / pcprofile.TICKS_PER_SECOND

        def late(d, name, key, play):
            # the strip on a door whose sprite the pass before still holds:
            # from that pass's end, at the pace that ends it on its tick
            def go():
                left = self._pc1_strip_ticks(d, name, key) \
                    - (self.world.time - t0) * pcprofile.TICKS_PER_SECOND
                if left > 0.5:
                    self._pc_clip_pace(d.sprite, name, left)
                play()
            held._pc1_pass_after.append(go)
        # the PC profile: a Season 2 back door's strips last the near door's
        # `enter` and the far door's `leave` (Door.pc_pass)
        pcp = door.pc_pass.get(self.role) if pcprofile.is_pc() else None
        if pcp and 'enter' in pcp:
            self._pc_clip_pace(door.sprite, leave_anim, pcp['enter'])
            self._pc_clip_pace(other.sprite, enter_anim, pcp['leave'])
        if pcprofile.is_pc() and pcprofile.rule('doors'):
            # Season 1: the near door's `enter` and the far door's `leave` of
            # the pair's own objects.xml records where they differ from the
            # type's the strips run at (pcprofile.clip_fps) — Woody's way out
            # through the front door: anc/fro's `enter` 18 and fro/anc's
            # `leave` 23 or 25 (Door.pc_door_ticks)
            t = door.pc_door_ticks.get(self.role, {}).get('enter')
            if t:
                self._pc_clip_pace(door.sprite, leave_anim, t)
            t = other.pc_door_ticks.get(self.role, {}).get('leave')
            if t:
                self._pc_clip_pace(other.sprite, enter_anim, t)
        if sequential:
            # walk-up: Leave first; its end starts the far Enter
            def leave_done():
                door.passing = None
                if door.sprite is not None:
                    door.sprite.time_scale = 1.0
                self._door_idle(door)
                if self.world:
                    self.world.zone_reaction(other.zone, 'enter')
                if pcprofile.is_pc() and pcprofile.door_warp_early(self.nfh2):
                    # the PC places the pawn at the far door for its `leave`
                    # action and the room pointer follows the placement: the
                    # zone flips at the far clip's start (pcprofile.door_warp_early)
                    # — the catch predicates read it from here; the zone-change
                    # hooks (the routine's notices, the alerters, the item
                    # reactions) still run at the clip's end, in _enter_played
                    self._warp_through(other)
                self._play_enter(other, enter_anim)
            if door.sprite is not None and leave_anim:
                # Door.PlayAnimation is a PlaySingleAnimation behind
                # EnableAnimationController (Door.cs:141-153)
                if door.ignore_idle:
                    door.sprite.sprite.hidden = False
                door.sprite.play_sequence([leave_anim], on_end=leave_done,
                                          as_sequence=False)
            else:
                leave_done()              # Door.PlayAnimation's null branch
        else:
            def play_leave():
                if door.sprite is not None and leave_anim:
                    if door.ignore_idle:
                        door.sprite.sprite.hidden = False
                    door.sprite.play_sequence(
                        [leave_anim], on_end=lambda: self._leave_played(door),
                        as_sequence=False)
                elif door.passing is self:
                    door.passing = None
            if held_door is door and door.sprite is not None and leave_anim:
                late(door, leave_anim, 'enter', play_leave)
            else:
                play_leave()
            if pcprofile.is_pc() and pcprofile.doors_concurrent():
                # the PC's door step places the pawn at the far door before
                # its ACTION step and the room pointer follows the placement:
                # the zone flips as the pass starts (pcprofile.door_warp_early);
                # the zone-change hooks still run at its end, in _enter_played
                self._warp_through(other)
            if held_door is other and other.sprite is not None and enter_anim:
                late(other, enter_anim, 'leave', lambda: self._play_enter(other, enter_anim))
            else:
                self._play_enter(other, enter_anim)

    def _pc_clip_pace(self, player, name, ticks):
        """a door strip at the rate that lasts `ticks` of the 12 Hz tick (the
        PC profile's Season 2 back doors); the door's player keeps the scale
        until the strip ends"""
        if player is None or not name or not ticks or name not in player.by_name:
            return
        a = player.sprite.anims[player.by_name[name]]
        frames = len(a.pattern) if a.pattern else (a.end - a.start + 1)
        fps = pcprofile.clip_fps(a.name, a.fps or 10.0, frames)
        player.time_scale = pcprofile.Paced((frames / fps) * pcprofile.TICKS_PER_SECOND / ticks)

    def _door_idle(self, door):
        """Door.OnAnimationEnded ends every pass animation with
        ReturnToIdleAnimation (Door.cs:155-197, 209-224): the unlocked door
        rests on its alternate idle, and an IgnoreIdleAnimation door leaves
        its controller disabled — the sprite disappears between passes."""
        if door.sprite is None:
            return
        if door.ignore_idle:
            door.sprite.sprite.hidden = True
            return
        name = door.alternate_idle if door.use_alternate_idle else door.idle
        if name and door.sprite.has(name):
            door.sprite.play_looping(name)

    def _play_enter(self, other, enter_anim):
        if other.sprite is not None and enter_anim:
            if other.ignore_idle:         # EnableAnimationController
                other.sprite.sprite.hidden = False
            other.sprite.play_sequence([enter_anim], on_end=self._enter_played,
                                       as_sequence=False)
        else:
            self._enter_played()

    def _leave_played(self, door):
        """Door.OnAnimationEnded's *Leave cases (Door.cs:180-195):
        PassingPawn.OnDoorLeaveAnimationFinished (Pawn.cs:1682-1688 — only
        a ShouldWalkUp door does anything there, handled by leave_done
        above), ReturnToIdleAnimation, PassingPawn = null"""
        if door.passing is self or not self._pc1_doors():
            door.passing = None
        if door.sprite is not None:
            door.sprite.time_scale = 1.0  # the PC pass's strip pace (_pc_clip_pace)
        self._door_idle(door)

    def _warp_through(self, d):
        """WarpThroughDoor (Pawn.cs:1522-1528, 1560-1566): the placement at the
        far door and the zone change — at the far clip's end on the mobile,
        at its start under the PC profile (pcprofile.door_warp_early).
        Returns the zone left."""
        old_zone = self.zone.pid if self.zone else None
        self.sprite.x = d.x + self.door_delta[0]
        self.sprite.y = d.y + self.door_delta[1]
        # Woody and the Mother override the base warp with the door's own
        # exit offset (Woody.cs:476, Mother.cs:60)
        if self.role == 'Woody':
            self.sprite.x = d.x + d.delta_exit[0]
            self.sprite.y = d.y + d.delta_exit[1]
        elif self.role == 'Mother':
            self.sprite.x = d.x + d.delta_mother_exit[0]
            self.sprite.y = d.y + d.delta_mother_exit[1]
        self.zone = self.level.zone_by_pid(d.zone) or self.zone
        if self.role in ('Woody', 'Rottweiler'):
            # WarpThroughDoor -> PassDoor -> ChangeZone -> CrabAnimations
            # drops DonePassingToOtherZone on this zone change too
            # (Pawn.cs:1522-1528, 1560-1566, 1598-1602)
            self.done_passing = False
        # Rottweiler.OnDoorEnterAnimationFinished: a flat-door exit snaps the
        # neighbour back onto the floor line (Rottweiler.cs:168-172)
        if self.role == 'Rottweiler' and not d.should_walk_up:
            self.sprite.y = self.floor_y()
        self._warped = True
        self._warp_old = old_zone
        if self._pc_claimed and d in self._pc_claimed:
            self._pc_release()            # the PC placement at the far door
        return old_zone

    def _enter_played(self):
        """OnDoorEnterAnimationFinished: warp, unhide, loop ExitAnimation;
        a walk-up far door means climbing back down to the floor."""
        d = self._exit_door
        if d is None:
            return
        if d.passing is self or not self._pc1_doors():
            d.passing = None
        if d.sprite is not None:
            d.sprite.time_scale = 1.0     # the PC pass's strip pace (_pc_clip_pace)
        self._door_idle(d)
        self._pc1_pass_end = None
        after, self._pc1_pass_after = self._pc1_pass_after, []
        for go in after:
            go()                          # (the next pass's strip on this door: _transit_animations)
        if self._warped:
            old_zone = self._warp_old      # placed at the far clip's start (PC)
        else:
            old_zone = self._warp_through(d)
        hooked = self._warp_hooked
        self._warped = False
        self._warp_hooked = False
        if self.role == 'Woody':
            # the transit lock lifts on arrival (Woody.cs:471-474, 481-483):
            # a finished entrance unlocks outright, an unfinished one only
            # through a non-exit door
            if self.finished_entrance or not d.exit_door:
                self.input_locked = False
        self.hidden = False
        self.sprite.hidden = False        # SetHidden(false), Pawn.cs:1661
        self.is_warping = False           # OnDoorEnterAnimationFinished
        # the door-at-once bookkeeping (base OnDoorEnterAnimationFinished):
        # AtDoorLocation = ShouldWalkUp, LastExitDoor = the far door
        self.at_door_location = d.should_walk_up
        self.last_exit_door = d
        if self.role == 'Rottweiler':
            self.rott_last_door = d       # Pawn.cs:1645-1648
        far_at = None
        if pcprofile.is_pc() and not self.nfh2 and self.zone is not None:
            # game.exe's door step placed him at the far door's standing
            # point (0x474590): a walk the pass does not go on with — a room
            # trigger's case taking him there, 111's carpet, or a path that
            # ends at the door — leaves from it (PCWalkDoor `far` of the
            # pair's near door; Pawn._pc1_here)
            near = self.level.door_by_pid(d.link_to)
            pw = near.pc_walk.get(self.role) if near is not None else None
            if pw and pw.get('far'):
                far_at = (tuple(pw['far']), self.zone.pid, self.sprite.x, self.sprite.y)
                self._pc1_at = far_at
                self._pc1_door_at = far_at
        if not hooked and self.world is not None \
                and old_zone != (self.zone.pid if self.zone else None):
            if self.world.on_pawn_zone_changed(self, old_zone):
                # OnChangeZone returned true: taken over — the catch check
                # still closes OnDoorEnterAnimationFinished (Pawn.cs:1666)
                if self.world is not None:
                    self.world.door_exit_catch()
                return
        if self.role == 'Woody' and not self.finished_entrance and far_at is not None \
                and self.world is not None and self.world._pc_s1_entrance is not None:
            # the PC's entrance is the front door's pass alone — his `start`
            # ACTION in the tick it ends (game.exe 0x471503: the call at 46,
            # the animation from 47, the first click's move at 57 in 101's
            # run) — where the remaster walks on to its EntranceLocation, a
            # step of 0.07 u and a frame
            self.steps = []
        if far_at is not None and self.steps and self._pc1_at is far_at:
            # the pass goes on with its path, whose legs leave the far point
            # already: a walk begun later (after a slip on the way) is
            # mapped from where the pawn is by then
            self._pc1_at = None
        if d.exit_anim and self.anim.has(d.exit_anim):
            self.anim.play_looping(d.exit_anim)
        if d.should_walk_up and self.steps:
            self.state = self.DESCEND
            # the PC profile: the descent lasts the Season 2 pass's `out` run
            # (from the far door's `<actor>_out` down to the room's floor)
            self._pc_climb_pace = self._pc_back_door_pace(
                self.level.door_by_pid(d.link_to), 'out',
                (self.sprite.y - self.floor_y()) - self.zone_threshold)
            down = self._portal_down_anim()
            if down and self.anim.has(down):
                self.anim.play_looping(down)
        else:
            self._next_step()
        if self.role == 'Woody' and self.world is not None:
            # the tutorial's door signal (Woody.OnDoorEnterAnimationFinished,
            # Woody.cs:477-480: the far door is compared)
            if self.world.level_script is not None:
                self.world.level_script.on_woody_door_entered(d)
            # a finished-entrance pass through an ExitDoor ends the level —
            # after the ExitAnimation loop and EndPortalMove, so the win /
            # lose pose is what stays on screen (Pawn.cs:1652-1665)
            if d.exit_door and self.finished_entrance:
                self.world.finish_game_on_hud_click()
            # a finish that arrived mid-pass plays at the arrival
            # (Woody.OnDoorEnterAnimationFinished, Woody.cs:490-493) and
            # returns before the catch check
            if self.world.should_play_finish:
                self.world._play_finish_animation()
                return
        # the arrival catch check closes the handler, after EndPortalMove
        # has taken the next step and the routine may have started its
        # use (Pawn.cs:1666-1670 for the other pawns, Woody.cs:495-496):
        # HitWoody's StopCurrentAction then cuts that use short, and the
        # hit sequence is what stays on the sheet
        if self.world is not None:
            self.world.door_exit_catch()

    # -- tick ---------------------------------------------------------------
    def _zone_watch(self):
        """Pawn.Update's lastZone2 watch (Pawn.cs:291-313): crossing into a
        new zone drops the complex-move state, releases the transition claim
        and — for Woody — runs one catch check"""
        if self._last_zone2 is not self.zone:
            if self.role == 'Woody' and self.passing_complex:
                self.check_for_neighbour = True
            self.passing_complex = False
            te = self.transition_enter
            if te is not None:
                link = self.level.door_by_pid(te.link_to)
                if link is not None and link.passing_nfh2 is self:
                    link.passing_nfh2 = None
                if te.passing_nfh2 is self:
                    te.passing_nfh2 = None
            self.transition_enter = None
        if self.check_for_neighbour:
            self.check_for_neighbour = False
            w = self.world
            if w is not None:
                # the crossing check is the door-exit predicate — no
                # sneaking escape (Pawn.cs:310-311, 366-388)
                w.door_exit_catch()
        # ItemAux arms FlagAux for walk-up items in the same zone
        # (Pawn.cs:314-317)
        ia = self.item_aux
        if ia is not None and ia.should_walk_up and self.role == 'Woody' \
                and self.zone is not None and ia.zone == self.zone.pid:
            self.flag_aux = True
        self._last_zone2 = self.zone
        # the DonePassingToOtherZone tracker (Pawn.cs:319-342)
        if (self.go_zone is not None or self.door_clicked is not None) \
                and self.nfh2 and self.role == 'Woody' \
                and not self.done_passing and not self.flag_aux:
            y = self.sprite.y
            if y > 0.0:
                if y < self.y_neg and self.y_neg > 0.0:
                    self.done_passing = True
            elif y < 0.0:
                if y < self.y_neg and self.y_neg < 0.0:
                    self.done_passing = True
                elif y > self.y_pos and not self.done_passing:
                    self.done_passing = True

    def _complex_arrival(self):
        """MoveToAdjacentZone's complex-step head (Pawn.cs:1220-1270): claim
        the transition pair, stand while another pawn holds it, and set
        PassingComplexMove — with Woody's entry catch check (cs:1228-1233).
        Returns True when the pawn must stand and wait."""
        s = self._step
        nxt = self.steps[0] if self.steps else None
        active = ((nxt is not None and nxt.get('kind') == 'cpoint')
                  or (s is not None and s.get('kind') == 'cpoint'))
        if not active:
            te = self.transition_enter
            if te is not None:
                link = self.level.door_by_pid(te.link_to)
                if link is not None and link.passing_nfh2 is self:
                    link.passing_nfh2 = None
                if te.passing_nfh2 is self:
                    te.passing_nfh2 = None
            self.transition_enter = None
            self.passing_complex = False
            return False
        # MoveTransitionNFH2 (Pawn.cs:996-1030)
        cd = None
        if nxt is not None and nxt.get('kind') == 'cpoint' \
                and nxt.get('door') is not None:
            cd = nxt['door']
        elif s is not None and s.get('kind') == 'cpoint' \
                and s.get('door') is not None:
            cd = s['door']
        if cd is not None:
            # TransitionEnter is assigned before the claim test (Pawn.cs:1004,
            # 1014), so a pair already held by another pawn parks this one
            # standing on the first approach (cs:1022-1027)
            self.transition_enter = cd
            link = self.level.door_by_pid(cd.link_to)
            if link is not None and (cd.passing_nfh2 is None
                                     or link.passing_nfh2 is None):
                cd.passing_nfh2 = self
                link.passing_nfh2 = self
            elif cd.passing_nfh2 is not None and cd.passing_nfh2 is not self \
                    and not (pcprofile.is_pc() and cd.pc_pass.get(self.role)):
                # (under the PC profile a pair with a PC pass is the PC's
                # door-pass step's to hold, from its start at the near door:
                # _pc_claim_marks)
                self.velocity = (0.0, 0.0)
                self._stand()
                return True
        w = self.world
        if self.role == 'Woody' and w is not None:
            if w.can_rottweiler_see_woody() and not w.game.got_caught \
                    and not w._pc_catch_barred():
                w._catch()
                if not os.environ.get('NFH_NO_CATCH'):
                    return True
                # (the harness switch records the catch and plays nothing: the
                # walk goes on — parked here, Woody held the PC door pair for
                # the rest of 203's replay and the neighbour waited behind it)
        self.passing_complex = True
        return False

    def _transfer_zone(self, zone_pid):
        """TakeNextStep's TransferToZone -> ChangeZone (Pawn.cs:1054-1057,
        1526-1534): the zone swap, the crab/search zone reactions and the
        DonePassing reset"""
        old = self.zone
        new = self.level.zone_by_pid(zone_pid)
        if new is None:
            return
        self.zone = new
        if self.role in ('Woody', 'Rottweiler'):
            self.done_passing = False        # CrabAnimations, Pawn.cs:1566
        if self.world is not None:
            if old is not None:
                self.world.zone_reaction(old.pid, 'leave')
            self.world.zone_reaction(new.pid, 'enter')
            old_pid = old.pid if old is not None else None
            self.world.on_pawn_zone_changed(self, old_pid)

    def tick(self, dt):
        self.anim.tick(dt)
        if pcprofile.is_pc() and self.rage_max > 0:
            # the PC level state's tick (game.exe fcn.00438a80, 12 Hz): the
            # hold counts down first, then the current; the mobile meter
            # mirrors the mercury, current * 100 / the level's angrytime. The
            # ticks count from the last fire (the PC's falls on a tick, the
            # port's on a frame: pcprofile.s1_ticks)
            if self.rage_fire_t is not None and self.world is not None:
                k = pcprofile.s1_ticks(self.world.time - self.rage_fire_t)
                self.rage_current, self.rage_hold = \
                    pcprofile.s1_rage_at(self.rage_amount, k)
                if self.rage_current == 0:
                    self.rage_bonus = False
            self.angry_meter = float(
                pcprofile.s1_rage_percent(self.rage_current, self.rage_max))
        elif pcprofile.is_pc() and self.rage_decay_tick > 0:
            # the PC Season 2 gauge (GameLogic.dll's level update 0x100442b3,
            # 0x100447c4, 12 Hz): the
            # rage falls by the level's `time` every tick, no latch
            self.rage_acc += dt
            period = 1.0 / pcprofile.S2_TICK_HZ
            while self.rage_acc >= period - 1e-9:
                self.rage_acc -= period
                if self.angry_meter > 0.0:
                    self.angry_meter = pcprofile.s2_rage_tick(
                        self.angry_meter, self.rage_decay_tick)
        elif self.can_decrease_angry and self.angry_meter > 0.0:
            # Rottweiler.Update: the meter decays while allowed
            self.angry_meter = max(0.0, self.angry_meter - self.angry_decay * dt)
        self._zone_watch()
        if self.movement_paused:          # ProcessMovement's outer gate
            return
        # ProcessMovement (Pawn.cs:855-880): WalkOnPath settles this frame's
        # Velocity — snapping and switching moves on the way — and only then
        # does the position integrate it. Velocity outlives the frame:
        # TakeNextStep (cs:1052) and TryUseItem (cs:1795) zero it, the
        # entries of MoveToItem and MoveToDoor do not, so the walk's last
        # velocity lands once more on the frame a climb begins — the
        # SoapChest trace in tools/livediff/README.md is the reference
        if self._step is not None and self.state == self.WALK:
            if pcprofile.SEASON2 and pcprofile.is_pc():
                self._pc_walk_check()
            # the PC profile's timed steps and holds (_pc_departure_step,
            # _pc_hop_steps, the station approach)
            # (a tick the walk step's check holds counts on neither: _pc_run_check)
            if 'pc_secs' in self._step and not self._step.get('pc_wait'):
                self._pc_step_t += dt
            if ('pc_prehold' in self._step or self._step.get('pc_holding')) and not self._step.get('pc_wait'):
                self._pc_hold_t += dt
            # a PC-timed piece's seconds (_pc_pass_pace) run while its steps
            # walk, not while one of them stands a run of its own out (an
            # `out` run before it, an `in` run after it) or is timed itself
            pc = self._step.get('pc_piece')
            if pc is not None and 'pc_secs' not in self._step \
                    and 'pc_prehold' not in self._step and not self._step.get('pc_holding') \
                    and not self._step.get('pc_wait'):
                pc['el'] = pc.get('el', 0.0) + dt
        # the PC profile's Season 1 leg the frame runs in (Pawn._pc1_pace)
        leg = self._pc1_leg() if self.state in self.MOVING else None
        self._move_frame = pcprofile.FRAME
        key0 = (id(self._step), self.state)
        self._walk_on_path()
        if leg is not None and pcprofile.is_pc() and not self.nfh2:
            # a leg's steps with nothing left to move — a waypoint and the
            # item on it, a climb of no height — are taken in the frame the
            # step before them ends: the PC's mover stands on the point
            # already, and each such step cost the leg a frame its pace had
            # no path left to make up (105's flower: the floor point under
            # it, the item, its climb of nothing — the stay two frames late).
            # And a step of the leg begun in this frame — the one before it
            # just reached, or the item's climb after its floor walk — moves
            # in it: the PC's mover has no frame without a move, and where
            # the leg's path ends in such steps the pace had nothing left to
            # make their frames up with (109's baby bottle: 0.03 u of floor
            # and 0.01 u of climb after the waypoint under it, the take two
            # frames late)
            for _ in range(4):
                st = self._step
                if st is None or self.state not in (self.WALK, self.ITEM_CLIMB) \
                        or self._pc1_leg() is not leg:
                    break
                key = (id(st), self.state)
                if key == key0:
                    if not self._pc1_step_done():
                        break
                elif self.state == self.WALK and (
                        'pc_secs' in st or 'pc_prehold' in st or st.get('pc_holding')
                        or st.get('pc_claim') is not None or st.get('pc_hold_run') is not None):
                    break
                key0 = key
                self._walk_on_path()
            # a leg that begins as the one before it ends here (a via's
            # arrival: the next GOTO's mover) has this frame for its first,
            # as a walk laid after the movement has (_pc1_marks)
            nxt = self._pc1_leg() if self.state in self.MOVING else None
            if nxt is not None and nxt is not leg and 'el' not in nxt:
                nxt['el'] = dt
        elif pcprofile.is_pc() and pcprofile.SEASON2:
            # Season 2: the steps of a stretch with no PC move, taken in the
            # frame the step before them ends (_pc_no_move)
            for _ in range(4):
                st = self._step
                if st is None or self.state != self.WALK or id(st) == key0[0] \
                        or not (self._pc_no_move(st) or self._pc_no_move_run(st)):
                    break
                key0 = (id(st), self.state)
                self._walk_on_path()
        vx, vy = self.velocity
        if self.state in self.MOVING and (vx or vy):
            # MinimumVelocitySquared is 0 on all 84 shipped pawns
            scale = self.walk_speed_scale() * dt
            self.sprite.x += vx * scale
            self.sprite.y += vy * scale
        if leg is not None:
            leg['el'] = leg.get('el', 0.0) + dt

    def _pc_mark_x(self, fl, k, rec):
        """the PC x of a floor stretch (_pc_floor_marks) after `k` ticks of
        its walk: the gait's record a tick, the first step the `start` px
        longer from the stand facing its way (pcprofile.s2_pass_ticks)"""
        x0, x1 = fl['x0'], fl['x1']
        if k <= 0 or x0 == x1:
            return x0
        sg = 1 if x1 > x0 else -1
        st = rec[2][0 if sg > 0 else 1] if fl.get('start') else 0
        return x0 + sg * min(abs(x1 - x0), st + rec[0] * k)

    def _pc_place(self):
        """the pawn as the walk step's check finds it (GameLogic.dll
        fcn.10009489 over the room's actors): (x, y, walking) in px of its
        PC room, None where the check passes it over — no room pointer (a
        pass's transit, Pawn.pc_room), paused by a scene (flag 0x100000,
        fcn.1000885f at 0x10009557), or playing `inv` (0x100e1b90): Woody
        in a hideout, an actor at a station whose actions show him by the
        object's own animation (Item.pc_approach `inv`,
        tools/pcref/pc_walks_s2.py). The place: on a floor stretch its PC x
        at the tick (_pc_mark_x), at a station the hotspot's or where its
        actions left him (_pc_arrived), else the mobile x on the room's
        floor line (pc_room_x). `walking`: the flag 0x80000 the step sets on
        a move and clears on a stop and at the arrival"""
        z = self.pc_room()
        room = getattr(z, 'pc_room', None) if z is not None else None
        if room is None or self.pc_frozen:
            return None
        if self.hiding or self.pc_leaving_hideout():
            return None
        fy = room['floor']
        st = self._step
        if self.state in self.MOVING and st is not None:
            walking = not st.get('pc_wait') and not (st.get('pc_waited') and not st.get('pc_claimed'))
            fl = st.get('pc_floor') if self.state == self.WALK else None
            if fl is not None and 'x0' in fl and 'pc_secs' not in st and 'pc_prehold' not in st:
                rec = pcprofile.s2_walk_rec(self.role, self._pc_gait(), self.sneaking)
                if rec is not None:
                    k = int(fl.get('el', 0.0) * pcprofile.TICKS_PER_SECOND + 1e-6)
                    return self._pc_mark_x(fl, k, rec), fy, walking
            it = st.get('item') if st.get('kind') == 'item' else None
            ap = it.pc_approach.get(self.role) if it is not None else None
            if ap and (self.state == self.ITEM_CLIMB or 'pc_secs' in st):
                # the run up or down to the station's hotspot: there, for the
                # check's box (15 px across)
                return pc_ap_x(ap, it), fy + (pc_ap_px(ap, it) or 0), walking
            d = st.get('door') if self.state == self.DOOR_CLIMB else None
            p = d.pc_pass.get(self.role) if d is not None else None
            if p and p.get('xi') is not None:
                # the walk up to a back door's `<actor>_in`: at the door's x,
                # as far up the run as the climb has come
                top = abs(d.y - self.floor_y()) - (self.item_threshold + d.delta_use_height)
                frac = min(max(abs(self.sprite.y - self.floor_y()) / top, 0.0), 1.0) if top > 1e-6 else 1.0
                return p['xi'], fy + int(round(p.get('in', 0) * frac)), walking
            # (a walk the PC data places no point of, a run stood out, a
            # descent: no place to test — the room's linear map of the mobile
            # x is tens of px off at a door)
            return None
        dep = self._pc_depart
        at_station = dep is not None and abs(self.sprite.x - dep[2]) <= 0.1 and abs(self.sprite.y - dep[3]) <= 0.1
        if self.role != 'Woody':
            # a level script's actor between two walks: at its station, where
            # the station's actions neither show it by the object (`inv`) nor
            # move it (`tx`, `dpx` and the tricked visits': its place through
            # the stay is the actions' own) — else passed over
            it = dep[4] if at_station else None
            ap = it.pc_approach.get(self.role) if it is not None else None
            if not ap or ap.get('inv') or any(k in ap for k in ('tx', 'txt', 'txtl', 'dpx', 'dpxt', 'dpxtl', 'xt')):
                return None
            return dep[0], fy + dep[1], False
        if at_station:
            return dep[0], fy + dep[1], False
        at = self._pc_at
        if at is not None and at[1] == z.pid and abs(self.sprite.x - at[2]) <= 1e-6 \
                and abs(self.sprite.y - at[3]) <= 1e-6:
            gy = getattr(self, '_pc_goto_y', None)
            if gy is not None and gy[0] == z.pid and abs(self.sprite.x - gy[3]) <= 0.05:
                # (the place a replayed GoToPos left him at, the harness's
                # `gopc <room> <x> <y>`: the oracle's x where the click fell
                # short of it, and its height — the mobile scene has no
                # depth; his walk ends within a step of the click, 0.024 short
                # on 214's cloth)
                return gy[1], (gy[2] if gy[2] is not None else fy), False
            return at[0], fy, False       # where his last walk to a floor point went
        return int(round(pc_room_x(z, self.sprite.x))), fy, False

    def _pc_check_others(self, z, passed=()):
        """the room's other actors as the walk step's check passes over them
        (fcn.10009489: the same room pointer, not paused, not playing
        `inv` — Pawn._pc_place), less those walked round already:
        [(x, y, walking, pawn)]"""
        world = self.world
        others = []
        seen = []
        if world is None:
            return others
        for p in list(world.pawns.values()) + [world.woody]:
            # (the level's actors: the kids are objects of the PC scene)
            if p is None or p is self or p in seen or p in passed or p.pc_room() is not z \
                    or p.role not in ('Woody', 'Rottweiler', 'Mother', 'Olga'):
                continue
            seen.append(p)
            pl = p._pc_place()
            if pl is not None:
                others.append((pl[0], pl[1], pl[2], p))
        return others

    def _pc_run_check(self, st, run0, t):
        """the walk step's check (_pc_walk_check) over the run a walk leaves
        its station by — down or up from the PC object's hotspot to the
        room's floor line, the movement's first waypoint (fcn.10009177),
        which the mobile scene stands out or paces (_pc_departure_step):
        its place `t` seconds into the run against the room's actors, a
        tick with no move for a walking one in the box ahead, the detour's
        ticks for a standing one. 211 on the original: Olga's way down from
        the wc (495 / 349) held at 364 for eight ticks, 96-103, by the
        neighbour's walk along the floor under her; his way down from the
        repaired sign (410 / 344) walked round her at the kid's (367 / 367)
        from 350 — along there to 317 and down, 47 moves for the path's 46,
        3513-3559"""
        f = int(round(t * 60.0))
        if f % 5:
            return
        k = f // 5
        if st.get('pc_run_chk') == k:
            return
        z = self.pc_room()
        room = getattr(z, 'pc_room', None) if z is not None else None
        rec = pcprofile.s2_walk_rec(self.role, self._pc_gait(), self.sneaking)
        fl = next((s2['pc_floor'] for s2 in [st] + list(self.steps)
                   if isinstance(s2.get('pc_floor'), dict) and 'x0' in s2['pc_floor']), None)
        if room is None or rec is None or fl is None:
            st['pc_run_chk'] = k
            return
        fy = room['floor']
        x0, px0 = int(round(run0[0])), int(round(run0[1]))
        gone = min(abs(px0), rec[1] * k)
        cur = (x0, fy + px0 + (gone if px0 < 0 else -gone))
        if cur[1] == fy:
            st['pc_run_chk'] = k          # on the floor line: the stretch's own check
            return
        target = (fl['x1'], fy + (fl.get('ty') or 0))
        wps = []
        nxt = pcprofile.s2_walk_next(cur, wps, target, fy, rec, None)
        passed = fl.setdefault('passed', [])
        others = self._pc_check_others(z, passed)
        if not others:
            st['pc_run_chk'] = k
            return
        bounds = (room['x1'], room['x2'])
        got, by = pcprofile.s2_walk_check(cur, nxt, wps, target, fy, bounds, rec, others)
        if got is None:
            st['pc_wait'] = 5             # a tick with no move
            return
        st['pc_run_chk'] = k
        if by is None:
            return
        block = [o for o in others if not o[2]]
        t1 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, block, None)
        t0 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, (), None)
        passed.extend(o[3] for o in block)
        if os.environ.get('NFH_DETOUR_LOG'):
            print('DETOUR t=%.2f %s at %s -> %s round %s: %d ticks for %d (the run)' % (
                getattr(self.world, 'time', -1), self.role, cur, target,
                [(o[3].role, o[0], o[1]) for o in block], t1, t0), flush=True)
        if t1 > t0:
            st['pc_wait'] = 5 * (t1 - t0)

    def _pc_walk_check(self):
        """the PC profile's Season 2 walk step, the check of its next place
        against the room's actors (GameLogic.dll fcn.10009889 ->
        fcn.10009489; pcprofile.s2_walk_check) on a floor stretch
        (_pc_floor_marks), once a tick of the stretch's own clock: a walking
        actor in the box ahead stops the step — a tick with no move, and
        the same step is tried again the next; a standing one is walked
        round — the ticks the detour adds to the movement (pcprofile.
        s2_walk_ticks with him and without) are stood out where the step was
        blocked, the mobile scene having no depth to step aside in, and he
        is passed for the rest of the movement. The original's run of 211:
        Woody at the handbag (1050 / 370) costs the neighbour's walk
        through the room 4 ticks, on the floor line under the life jacket
        10; 212's Mother at her statue (910 / 679) 10"""
        st = self._step
        w = st.get('pc_wait')
        if w:
            if w > 1:
                st['pc_wait'] = w - 1
                return
            del st['pc_wait']
        run0 = st.get('pc_run0')
        if run0 is not None and ('pc_secs' in st or 'pc_prehold' in st):
            # the run off the station first (_pc_run_check)
            self._pc_run_check(st, run0, self._pc_step_t if 'pc_secs' in st else self._pc_hold_t)
            return
        fl = st.get('pc_floor')
        if fl is None or 'x0' not in fl or fl['x0'] == fl['x1'] or 'pc_secs' in st \
                or 'pc_prehold' in st or st.get('pc_holding') or st.get('pc_hop') is not None:
            return
        z = self.pc_room()
        room = getattr(z, 'pc_room', None) if z is not None else None
        rec = pcprofile.s2_walk_rec(self.role, self._pc_gait(), self.sneaking)
        world = self.world
        if room is None or rec is None or world is None:
            return
        f = int(round(fl.get('el', 0.0) * 60.0))
        if f % 5:
            return
        k = f // 5
        if fl.get('chk') == k:
            return
        fy = room['floor']
        cur = (self._pc_mark_x(fl, k, rec), fy)
        nxt = (self._pc_mark_x(fl, k + 1, rec), fy)
        if nxt == cur:
            return
        passed = fl.setdefault('passed', [])
        others = self._pc_check_others(z, passed)
        if not others:
            fl['chk'] = k
            return
        target = (fl['x1'], fy + (fl.get('ty') or 0))
        bounds = (room['x1'], room['x2'])
        wps = [(fl['x1'], fy)]
        got, by = pcprofile.s2_walk_check(cur, nxt, wps, target, fy, bounds, rec, others)
        if got is None:
            st['pc_wait'] = 5             # a tick with no move
            return
        fl['chk'] = k
        if by is None:
            return
        # walked round: the movement's ticks from here with the actors in
        # its way and without
        stand = (1 if fl['x1'] > fl['x0'] else 3) if (fl.get('start') and k == 0) else None
        block = [o for o in others if not o[2]]
        t1 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, block, stand)
        t0 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, (), stand)
        passed.extend(o[3] for o in block)
        if os.environ.get('NFH_DETOUR_LOG'):
            print('DETOUR t=%.2f %s at %s -> %s round %s: %d ticks for %d' % (
                getattr(world, 'time', -1), self.role, cur, target,
                [(o[3].role, o[0], o[1]) for o in block], t1, t0), flush=True)
        if t1 > t0:
            st['pc_wait'] = 5 * (t1 - t0)

    def _pc_no_move(self, st):
        """the Season 2 step walks a floor stretch the PC has no move for
        (_pc_floor_marks: both its ends at one PC x) and stands no run out"""
        if st is None or not pcprofile.is_pc() or not pcprofile.SEASON2:
            return False
        pc = st.get('pc_piece')
        if pc is None or pc.get('px') != 0 or st.get('pc_hop') is not None:
            return False
        if 'pc_secs' in st or 'pc_prehold' in st or st.get('pc_holding') \
                or st.get('pc_claim') is not None or st.get('pc_hold_run') is not None:
            return False
        return self._pc_piece_secs(st) == 0.0

    def _pc_no_move_door(self, st):
        """the Season 2 step walks to a back door on the PC x the pawn stands
        on (_pc_floor_marks: the stretch's ends at one x — the far door of
        the stairs it came by right under it) and stands no run out: no
        movement on the PC, whose route goes on with the walk up to the
        door — the pawn is on the step's end at once, and the climb starts
        in this frame (212's way up from the cliff on the original: off the
        stairs at 1030 / 780 in 1481 and up without a stop to the back
        door's 640, the `enter` in 1528 — the mobile scene's two doors
        0.004 u apart cost the walk a frame and the climb another)"""
        if st is None or not pcprofile.is_pc() or not pcprofile.SEASON2 or st.get('kind') != 'door':
            return False
        pc = st.get('pc_piece')
        if pc is None or pc.get('px') != 0 or st.get('pc_hop') is not None:
            return False
        return not ('pc_secs' in st or 'pc_prehold' in st or st.get('pc_holding')
                    or st.get('pc_hold_run') is not None)

    def _pc_no_move_run(self, st):
        """the Season 2 step walks to the floor point under a door on the PC
        x the pawn stands on and stands the run to that door out there
        (`pc_hold_run`: the route's movement up or down to the near door's
        `<actor>` hotspot): no movement along the floor on the PC — the
        pawn is on the step's end at once and the run's ticks start in this
        frame (206's way up from the dumbbell with Fifi on the original: off
        the workout at 1200 / 730 in 1911, ten moves up to the stairs' 700;
        the mobile scene's two spots 0.1 u apart cost the walk two frames,
        and every lap after them)"""
        if st is None or not pcprofile.is_pc() or not pcprofile.SEASON2 or st.get('kind') != 'point':
            return False
        pc = st.get('pc_piece')
        if pc is None or pc.get('px') != 0 or st.get('pc_hop') is not None \
                or st.get('pc_hold_run') is None:
            return False
        return not ('pc_secs' in st or 'pc_prehold' in st or st.get('pc_holding')
                    or st.get('pc_claim_up'))

    def _pc1_step_done(self):
        """the Season 1 leg's step under way has no move left: its walk is
        within the arrival test (and it holds for no timed run), its climb at
        the use height"""
        st = self._step
        if self.state == self.WALK:
            if 'pc_secs' in st or 'pc_prehold' in st or st.get('pc_holding') or st.get('pc_claim') is not None \
                    or st.get('pc_hold_run') is not None:
                return False
            tx, ty = self._step_target()
            return ((tx - self.sprite.x) ** 2 + (ty - self.sprite.y) ** 2) ** 0.5 <= self._min_dist()
        if self.state == self.ITEM_CLIMB:
            return self.at_use_location(st['item'])
        return False

    def _walk_on_path(self):
        """WalkOnPath with MoveToItem and MoveToDoor as the port's states:
        every branch leaves the frame's Velocity behind instead of moving"""
        snap = self._item_snap
        if snap is not None:
            # MoveToItem's head on the frame after TryUseItem (cs:1735-1738):
            # MovingUp is clear, so a target the walk crossed (HasPassedTarget
            # against the current x, cs:1037-1040) and can pass snaps the x.
            # The original repeats this every frame of the use; nothing
            # moves the x meanwhile here, so once is the same
            tx, was_left, passable = snap
            self._item_snap = None
            if passable and ((tx < self.sprite.x) != was_left):
                self.sprite.x = tx
                self.pos_snap = True
        if self.state == self.WALK:
            if self.portal_move and self._step.get('kind') == 'door':
                # a pre-armed PortalMove skips the walk (WalkOnPath's guard,
                # Pawn.cs:957) — MoveToDoor runs from where the pawn stands
                # (cs:983, 1389-1417)
                self._begin_transit(self._step['door'])
                return
            st0 = self._step
            if st0.get('pc_prehold', 0.0) > 0.0 and self._pc_hold_t < st0['pc_prehold'] - 1e-9:
                # the PC profile: a run the mobile scene has no depth for,
                # stood out before the step moves (_pc_hop_steps' `out` run,
                # _pc_departure_step)
                self.velocity = (0.0, 0.0)
                self._stand()
                return
            if 'pc_prehold' in st0:
                del st0['pc_prehold']
                self._pc_hold_t = 0.0
            if st0.get('pc_wait'):
                # the walk step's check: a tick with no move, or a detour's
                # ticks stood out (_pc_walk_check)
                self.velocity = (0.0, 0.0)
                self._stand()
                return
            if st0.get('pc_hop') is not None and not st0.get('pc_hop_on'):
                # (the pass's movement is under way, its later steps with
                # it: pc_room)
                st0['pc_hop_on'] = True
                for s2 in self.steps:
                    if s2.get('pc_hop') is not st0['pc_hop']:
                        break
                    s2['pc_hop_on'] = True
            tx, ty = self._step_target()
            if self._pc_no_move_run(st0):
                st0['pc_snap0'] = True    # (the run's hold counts this frame: the arrival below)
            if self._pc_no_move(st0) or self._pc_no_move_door(st0) or st0.get('pc_snap0'):
                # the PC profile's Season 2: a floor stretch between two
                # points of one PC x is no movement there (fcn.10009177 goes
                # straight on) — the pawn is put on the step's end, where the
                # mobile scene sets the two apart, and the step costs no
                # frame (Pawn.update's pass over such steps). 204's gong
                # under its stairs' door: 420 px both, 0.13 u in the scene —
                # the last move in 454 on the original, the stand 0.4 ticks
                # late here
                self.sprite.x, self.sprite.y = tx, ty
                self.pos_snap = True
            dx, dy = tx - self.sprite.x, ty - self.sprite.y
            mag = (dx * dx + dy * dy) ** 0.5
            # HasPassedTarget: WalkOnPath also stops when the pawn has crossed
            # the target x — a step can be bigger than UseDistance, and without
            # this the pawn oscillates around the goal forever. The original
            # tracked x only; a fixed 1/60 step makes the same loop possible
            # on the y axis (arrival window 2*MinDist < one velocity step), so
            # the same crossing check guards y too.
            sign = (dx > 0) - (dx < 0)
            passed = (self._step_sign is not None and sign != 0
                      and sign != self._step_sign)
            if self._step_sign is None and sign != 0:
                self._step_sign = sign
            sign_y = (dy > 0) - (dy < 0)
            passed_y = (self._step_sign_y is not None and sign_y != 0
                        and sign_y != self._step_sign_y)
            if self._step_sign_y is None and sign_y != 0:
                self._step_sign_y = sign_y
            # CanPassTarget (Pawn.cs:1032-1035, 1725-1728): the crossing snap
            # runs only on steps with a Passable target — an impassable door
            # (L201's TransitionDownwards, L213's DoorBack) leaves the pawn
            # where the crossing found it, as does a bare point step
            s0 = self._step
            target = s0.get('door') if s0['kind'] == 'door' else \
                s0.get('item') if s0['kind'] == 'item' else None
            can_pass = target is not None and getattr(target, 'passable', True)
            if passed and can_pass:
                self.sprite.x = tx        # MoveToItem snaps onto the target
                self.pos_snap = True
            if passed_y:
                if can_pass:
                    self.sprite.y = ty
                    self.pos_snap = True
                passed = True
            if mag <= self._min_dist() or passed:
                s = self._step
                if self.walk_hook is not None and pcprofile.is_pc() and not self.nfh2 \
                        and not s.get('pc_noticed'):
                    # game.exe's nearobj triggers are tested every tick wherever
                    # he stands (fcn.00472390 over fcn.00471bc0), the tick he
                    # arrives in too — the frame of the arrival runs
                    # UpdateWalking's notice once more (a walk that lasts the
                    # PC's ticks may reach its target without a frame inside
                    # the notice distance before it)
                    s['pc_noticed'] = True
                    self.walk_hook()
                    if self.state != self.WALK:
                        return
                pc = s.get('pc_piece')
                if pc is not None and 'pc_secs' not in s:
                    self._pc_piece_secs(s)   # (a piece reached at once: its seconds)
                if 'pc_secs' in s and self._pc_step_t < s['pc_secs'] - 1e-9:
                    # a timed step of the PC profile holds until its time is out
                    # (a walked one's last frame, _pc_aim's, keeps its strip)
                    self.velocity = (0.0, 0.0)
                    if s.get('pc_path') or s.get('pc_len', 0.0) <= 1e-6:
                        self._stand()
                    return
                if pc is not None and 'pc_secs' not in s and pc.get('secs') \
                        and pc.get('el', 0.0) < pc['secs'] - 1e-9 \
                        and ('transfer' in s or not self.steps
                             or self.steps[0].get('pc_piece') is not pc):
                    # a PC-timed piece's end, reached inside its time
                    # (_pc_aim): held to its last tick, its strip kept
                    self.velocity = (0.0, 0.0)
                    return
                door = s.get('pc_claim')
                run = s.get('pc_hold_run')
                if door is not None and not s.get('pc_claimed') and not s.get('pc_claim_up'):
                    # the PC's door-pass step starts at the near door's
                    # `<actor>` hotspot — the route pushes it once its
                    # movement there is done (0x1000aac2, fcn.10003d50 at
                    # 0x1000ab17): the `in` run's part to it first, then the
                    # pair, or a stand there while another holds it
                    # (_pc_claim_marks)
                    if run is not None:
                        if not s.get('pc_holding'):
                            s['pc_holding'] = True
                            s['pc_nb'] = self._pc_run_secs(run, nb_only=True)
                            # (a step with no move of its own is reached in
                            # the frame it became current in: the run's clock
                            # has that frame, as a timed step's — _pc_piece_secs)
                            self._pc_hold_t = pcprofile.GameClock.STEP if s.pop('pc_snap0', None) else 0.0
                        if self._pc_hold_t < s['pc_nb'] - 1e-9:
                            self.velocity = (0.0, 0.0)
                            self._stand()
                            return
                    if (s.get('pc_waited') and run is not None
                            and int(round(self._pc_hold_t * 60.0)) % 5) \
                            or not self._pc_claim_pair(door):
                        # (the waiting pass step looks at the pair once a
                        # tick of its own: the ticks since it came to the
                        # door)
                        s['pc_waited'] = True
                        self.velocity = (0.0, 0.0)
                        self._stand()
                        return
                    s['pc_claimed'] = True
                    if s.get('pc_waited') and run is not None:
                        # the pass from here: its own movement up to
                        # `<actor>_in` steps first in this tick — after no
                        # wait in the tick of the route's last step to the
                        # hotspot (jt[0]), which the hold's count has in it
                        p = run[1].pc_pass.get(self.role) or {}
                        jt0 = (p.get('jt') or (0, 0, 0))[0] if 'enter' not in p else 0
                        self._pc_hold_t = s['pc_nb'] + jt0 / pcprofile.TICKS_PER_SECOND
                if run is not None:
                    # the `in` run of the hop this step brings the pawn to,
                    # stood out at the near door (_pc_hop_steps)
                    if 'pc_hold' not in s:
                        s['pc_holding'] = True
                        s['pc_hold'] = self._pc_run_secs(run)
                        if 'pc_nb' not in s:
                            self._pc_hold_t = pcprofile.GameClock.STEP if s.pop('pc_snap0', None) else 0.0
                    if self._pc_hold_t < s['pc_hold'] - 1e-9:
                        self.velocity = (0.0, 0.0)
                        self._stand()
                        return
                # MoveToAdjacentZone runs at arrival for the NFH2 pawns
                # (Pawn.cs:983); a held transition parks the pawn standing
                if self.adjacent_zones and self._complex_arrival():
                    return
                if s.get('transfer') is not None:
                    if os.environ.get('NFH_PASS_LOG') and self.role == 'Rottweiler':
                        pc = s.get('pc_piece') or {}
                        print('PASS t=%.2f transfer: piece secs=%s el=%.2f began=%s hold=%s nb=%s waited=%s' % (
                            getattr(getattr(self, 'world', None), 'time', 0.0), pc.get('secs'), pc.get('el', 0.0), pc.get('t0'), s.get('pc_hold'), s.get('pc_nb'), s.get('pc_waited')), flush=True)
                    self._transfer_zone(s['transfer'])
                    if s.get('pc_hop') is not None:
                        self._pc_release()   # the far room set at `<actor>_out`
                if s['kind'] == 'door':
                    self._begin_transit(s['door'])
                elif s['kind'] == 'item' and s['item'].should_walk_up:
                    it = s['item']
                    ticks = self._pc_station_ticks(it)
                    dist = abs(it.y - self.sprite.y) - (self.item_threshold + it.delta_use_height)
                    if ticks and self.role == 'Woody' and pcprofile.SEASON2 \
                            and not s.get('pc_approached') and self.at_use_location(it):
                        # Woody's run to the hotspot's height where the
                        # mobile scene has no climb to spread it over: stood
                        # out, the use's frame its last tick's last as a
                        # climb's is (201's buffet, its `woody` hotspot 15 px
                        # under the deck's line: on the original the floor's
                        # last move in 1395, 324, 318 and 315 to 1398, the
                        # knife's action built in 1399)
                        s['pc_approached'] = True
                        s['pc_secs'] = ticks / pcprofile.TICKS_PER_SECOND - pcprofile.FRAME_DT
                        s['pc_len'] = 0.0
                        self._pc_step_t = 0.0
                        self.velocity = (0.0, 0.0)
                        self._stand()
                        return
                    # MoveToItem's first call (cs:1740-1752) raises ItemMove
                    # and MovingUp and returns: the climb strip, the velocity
                    # and the use-location test start next frame, and the
                    # walk's Velocity integrates once more below
                    self.state = self.ITEM_CLIMB
                    # the PC profile: the climb lasts the PC run up or down to
                    # the station's hotspot (Item.pc_approach)
                    self._pc_climb_pace = (dist * pcprofile.TICKS_PER_SECOND / ticks
                                           if ticks and dist > 0.0 else None)
                    frames = int(round((ticks or 0) * 60.0 / pcprofile.TICKS_PER_SECOND))
                    if self._pc_climb_pace is not None and frames > 1:
                        # the run lasts its ticks from this frame to the one
                        # the use starts in: the climb's first move is the
                        # next frame's (MoveToItem's first call returns) and
                        # the use-location test wants him inside its window
                        # — one frame less of moves, a hair past the window's
                        # edge. Paced over all of them the stand came two
                        # frames late (203's toilet on the original: the last
                        # move in 361, the use from 362 — 362.4 here)
                        self._pc_climb_pace = (dist + 1e-6) * 60.0 / (frames - 1)
                else:
                    if s['kind'] == 'item':
                        if not s.get('pc_approached'):
                            # the PC profile: the run up or down to the
                            # station's hotspot, stood out where the mobile
                            # scene has no climb (Item.pc_approach)
                            s['pc_approached'] = True
                            ticks = self._pc_station_ticks(s['item'])
                            if ticks:
                                s['pc_secs'] = ticks / pcprofile.TICKS_PER_SECOND
                                s['pc_len'] = 0.0
                                self._pc_step_t = 0.0
                                self.velocity = (0.0, 0.0)
                                self._stand()
                                return
                        self._arm_item_snap(s['item'], tx)
                        self._pc_arrived(s['item'])
                        self._pc1_arrived(s)
                    self._next_step()     # TryUseItem / TakeNextStep: zero
                return
            nx, ny = dx / mag, dy / mag
            # WalkOnPath: dominant axis picks the force and the animation, and
            # IsInUrgentMove switches to the Running magnitudes; _walk_anim
            # holds each pawn's UpdateWalkingAnimation override
            if self.walk_hook is not None:
                # WalkOnPath -> UpdateWalking (Pawn.cs:981, Rottweiler.cs:833)
                self.walk_hook()
                if self.state != self.WALK:
                    return                # a near-surprise took the pawn over
            if nx != 0.0 and abs(nx) > abs(ny):   # cs:961-969
                f = self.run_force if self.in_urgent else self.force
                self._face_towards(nx)
                self.anim.play_looping(self._walk_anim(self.facing))
            else:                                  # cs:970-979
                f = self.run_door_force if self.in_urgent else self.door_force
                self.anim.play_looping(
                    self._walk_anim('Up' if ny > 0 else 'Down'))
            self.velocity = (nx * f, ny * f)
        elif self.state == self.DOOR_CLIMB:
            # checks run before the move, as MoveToDoor runs before
            # ProcessMovement applies the velocity
            d = self._step['door']
            other = self.level.door_by_pid(d.link_to)
            if other is None:
                self.state = self.IDLE
                return
            if not self._pc1_doors() and self._wait_for_passing(d, other):
                return                    # MoveToDoor's head, Pawn.cs:1359
            s = self._step
            if s.get('pc_claim_up') and not s.get('pc_claimed'):
                # the PC profile: a back door whose `<actor>` hotspot sits up
                # the climb — the route's movement there first (fcn.1000901b
                # at 0x1000ab8d), then the pass's claim, or a stand there
                # while another holds the pair (_pc_claim_marks)
                y0, dy = self._pc_climb_claim or (self.sprite.y, 0.0)
                if abs(self.sprite.y - y0) >= dy - 1e-9:
                    if not self._pc_claim_pair(d):
                        self.velocity = (0.0, 0.0)
                        self._stand()
                        return
                    s['pc_claimed'] = True
            # the climb arm (Pawn.cs:1398-1416): the climb strip is
            # re-asserted every frame (a wait's stand ends), and
            # UseDoorAtOnce leaves at once, from any height
            up = self._portal_up_anim()
            if up and self.anim.has(up):
                self.anim.play_looping(up)
            # the velocity precedes the arrival test (cs:1404-1416), and the
            # leave animation leaves it standing (cs:1615-1626): the hidden,
            # warping pawn keeps rising in the original until the far door
            # places it (OnDoorEnterAnimationFinished) — DOOR_ANIM is not a
            # MOVING state here, the placement makes the drift moot
            self.velocity = (0.0, self.run_door_force if self.in_urgent
                             else self.door_force)
            if self.at_use_location(d) or self.use_door_at_once:
                if self._pc1_doors() and self._wait_for_passing(d, other):
                    return                # (the PC's door step, on the door's point)
                self.use_door_at_once = False           # Pawn.cs:1414
                # the mobile runs a walk-up door's strips one after the
                # other; the PC's door step starts its two ACTION entries
                # together (pcprofile.doors_concurrent)
                self._transit_animations(
                    d, other, sequential=not (pcprofile.is_pc()
                                              and pcprofile.doors_concurrent()))
                return
        elif self.state == self.DESCEND:
            # WalkOnPath's else-branch runs MoveToItem before MoveToDoor on
            # every frame of the descent as well (Pawn.cs:983), and its head
            # (cs:1735-1738) snaps x to the step's TargetLocation.x — the
            # NEAR door's — when the walk has crossed it (HasPassedTarget
            # against WasMovingLeft as the walk set it) and the door is
            # Passable: the far door's placement (WarpThroughDoor, Woody's
            # DeltaExitLocation) keeps its y, but the pawn comes down the
            # stairs at the near door's x. Level101/111 click traces
            # (tools/livediff/README.md).
            d = self._step.get('door')
            if d is not None and self._step_sign is not None \
                    and getattr(d, 'passable', True):
                tx = self._step_target()[0]
                sign = (tx > self.sprite.x) - (tx < self.sprite.x)
                if sign != 0 and sign != self._step_sign \
                        and abs(self.sprite.x - tx) > 1e-9:
                    self.sprite.x = tx
                    self.pos_snap = True
            # IsAtPortalTargetLocation: signed, no snapping afterwards
            if self.sprite.y - self.floor_y() < self.zone_threshold:
                self._next_step()         # EndPortalMove -> TakeNextStep
                return
            self.velocity = (0.0, -(self.run_door_force if self.in_urgent
                                    else self.door_force))    # cs:1430-1437
        elif self.state == self.ITEM_CLIMB:
            # MoveToItem's climb (cs:1756-1787): the strip re-asserted, the
            # velocity set, then the use-location test — where TryUseItem
            # zeroes the velocity in the same frame (cs:1795)
            it = self._step['item']
            up = self._portal_down_anim() if it.should_walk_down \
                else self._portal_up_anim()
            if up and self.anim.has(up):
                self.anim.play_looping(up)
            direction = -1.0 if it.should_walk_down else 1.0
            self.velocity = (0.0, direction * (self.run_door_force
                                               if self.in_urgent
                                               else self.door_force))
            if self.at_use_location(it):
                self.velocity = (0.0, 0.0)
                self._arm_item_snap(it, self._step_target()[0])
                self._pc_arrived(it)
                self._pc1_arrived(self._step)
                self._next_step()         # on_arrive fires the use

    def _arm_item_snap(self, item, tx):
        """the state MoveToItem's head will test next frame (cs:1735-1738):
        WasMovingLeft as TakeNextStep set it (cs:1109) and Passable"""
        self._item_snap = (tx, self._step_sign == -1,
                           getattr(item, 'passable', True))


class AlerterFSM:
    """Alerter.cs, the sleeping pet. Two booleans (Awake, Alert) plus the two
    AlerterDelay coroutines; every sequence that Alerter.cs starts with the
    OnAnimationSequenceCompleted callback carries it here too."""

    def __init__(self, world, item):
        self.world = world
        self.item = item
        self.player = world.players.get(id(item.sprite)) if item.sprite else None
        self.awake = False
        self.alert = False
        self.triggered_by_woody = False
        self.animation_type = 0
        self.can_start = True            # IntroAnimation.cs:293 sets it post-intro
        self.start_timer = item.alert_on_start_timer
        self._see_delay = None           # CoRoutineWoodySeeAlerter
        self._see_hold = 0
        self._hear_hold = 0
        self._hear_delay = None          # CoRoutineRottweilerHearAlerter
        # the PC profile's awake timer, seconds (pcprofile.s1_pets)
        self.pc_timer = 0.0
        self.pc_busy = False             # a bark or a whine holds the PC class's step
        self.pc_idle = False             # the PC class's idle: the timer counts, it may sleep
        self.pc_whistle = False          # the whistle's flag (+0x1d): the next free step barks
        self.pc_paused = False           # `pause` .. `resume` (+0xc): the class does nothing
        self.pc_job_seq = 0              # the action in hand on the pet's queue (_play)
        self.pc_job_left = 0.0
        self.pc_job_done = None
        if self.player is not None:
            self._play(item.sleep_sequence, chain=True)

    # -- helpers -----------------------------------------------------------
    def _play(self, names, chain=False, ticks=None, on_end=None):
        """the sequence; under the profile an action's `ticks` pace it
        (the remaster's clips at the rate that lasts the PC action)"""
        if self.player is None:
            return
        names = [n for n in names if n and self.player.has(n)]
        done = on_end or (self._sequence_done if chain else None)
        if names:
            scale = 1.0
            if ticks:
                mobile = self.player.sequence_seconds(names)
                if mobile > 0.0:
                    scale = pcprofile.Paced(mobile / (ticks / float(pcprofile.S1_TICK_HZ)))
            self.player.time_scale = scale
            # a PC action ends with its timer whatever the clip's loop flag
            # (the whine's: the PC's poor1 is a loop its 25 ticks cut, the
            # remaster's DogPoorRight an InfiniteLoop clip that had held the
            # class's step for good)
            self.player.ignore_infinite = bool(ticks)
            if ticks and done is not None:
                # the PC action is a job of its ticks on the pet's queue: it
                # ends with its timer whatever plays over the sprite meanwhile
                # (109's feeding and fire clips over the parrot's whine), the
                # clip's own end then coming to nothing (tick)
                self.pc_job_seq += 1
                seq = self.pc_job_seq
                self.pc_job_left = ticks / float(pcprofile.S1_TICK_HZ)
                self.pc_job_done = done

                def end(seq=seq):
                    if seq == self.pc_job_seq:
                        self.pc_job_seq += 1
                        self.pc_job_left = 0.0
                        done()
                self.player.play_sequence(names, on_end=end)
            else:
                self.player.play_sequence(names, on_end=done)
        elif done is not None:
            done()

    def _woody(self):
        return self.world.woody

    def _pc(self):
        w = self.world.woody
        return w is not None and pcprofile.s1_pets(w.nfh2)

    def _pc_rott_in(self):
        rott = self.world.pawns.get('Rottweiler')
        return rott is not None and rott.zone is not None \
            and rott.zone.pid == self.item.zone

    def _woody_moving(self):
        w = self._woody()
        return w is not None and w.state in (w.WALK, w.DOOR_CLIMB,
                                             w.DESCEND, w.ITEM_CLIMB)

    def can_see_woody(self):
        """Alerter.CanSeeWoody: Woody.IsSneaking counts standing still as
        sneaking (Woody.cs:1075), and only fools a sleeping pet."""
        w = self._woody()
        if w is None or w.zone is None or w.zone.pid != self.item.zone:
            return False
        sneaking = w.sneaking or not self._woody_moving()
        seen = not w.is_warping and not w.hiding and (not sneaking or self.awake)
        if seen and os.environ.get('NFH_NO_CATCH'):
            # the harness switch (World._catch): the originals run with the pet blind too — NFH1's
            # pet update (fcn.0045bfa0) has its `Woody in my room` byte cleared at 0x45c161 before
            # the bark and the neighbour's catch — so the port's replay records the sighting once a
            # second as a would-be catch and the pet stays quiet
            g = self.world.game
            lst = getattr(g, 'would_catch', None)
            if lst is None: lst = g.would_catch = []
            if not lst or self.world.time - lst[-1][0] >= 1.0:
                lst.append((self.world.time, 'pet'))
            return False
        return seen

    def _alert_pair(self):
        w = self._woody()
        left = w is not None and w.sprite.x < self.item.x
        a = self.item.alert_left if left else self.item.alert_right
        return [a, a]

    # -- the Alerter.Update body -------------------------------------------
    def tick(self, dt):
        w = self._woody()
        if w is None:
            return
        if self._pc() and self.pc_job_left > 0.0:
            self.pc_job_left -= dt
            if self.pc_job_left <= 1e-6:
                self.pc_job_left = 0.0
                self.pc_job_seq += 1
                self.pc_job_done()
        if self._pc() and self.pc_paused:
            # the class's update returns at once while paused (fcn.0045bfa0's
            # +0xc test): no decision, no timer
            return
        if self._pc() and self.awake and not self.alert and not self.pc_busy \
                and self.pc_timer > 0.0:
            # the PC class's idle branch: neither Woody in the room unhidden
            # nor the neighbour, no bark or whine in hand — the only place
            # the awake timer counts; at 0 it falls asleep there and then
            woody_in = w.zone is not None and w.zone.pid == self.item.zone \
                and not w.hiding
            if not woody_in and not self._pc_rott_in():
                self.pc_timer = max(0.0, self.pc_timer - dt)
                if self.pc_timer <= 0.0 and self.pc_idle:
                    self._pc_fall_asleep()
        if self._pc() and self.pc_busy:
            # a bark or a whine holds the class's step: state 4 looks at
            # Woody again as it ends (_pc_step_done)
            pass
        elif self.can_see_woody() and self._woody_moving() and not self.alert:
            self.animation_type = 1
            self.triggered_by_woody = True
            self.on_notice_woody()
        elif (w.zone is not None and w.zone.pid == self.item.zone
                and not w.is_warping and not self.alert and self.awake
                and not self._woody_moving() and not w.hiding):
            self.animation_type = 0
            self.triggered_by_woody = True
            self.on_notice_woody()
        if not self.can_see_woody() and not self.alert:
            self.triggered_by_woody = False
        if self.can_start and self.start_timer > 0.0:
            self.start_timer -= dt
            if self.start_timer <= 0.0:
                self.triggered_by_woody = False
                self.on_notice_woody()
        # the two AlerterDelay coroutines (Alerter.cs:92-99, 106-113): a
        # WaitForSeconds started from an animation's end — the door's
        # OnAnimationEnded that brought Woody into the zone — and counted in
        # single precision; the original's flinch comes 32 frames after the
        # placement for a 0.5 s delay (Level111, tools/livediff/README.md):
        # the 30 frames of the wait, and two for the coroutine's start and
        # resume around the frame's phases — three holds here, the first
        # of which the same tick's FSM pass consumes
        if self._see_delay is not None:
            if self._see_hold:
                self._see_hold -= 1
            else:
                self._see_delay -= dt
                if self._see_delay <= WAIT_EPS:
                    self._see_delay = None
                    if self.can_see_woody():
                        self.world.woody_see_alerter(self.item)
        if self._hear_delay is not None:
            if self._hear_hold:
                self._hear_hold -= 1
            else:
                self._hear_delay -= dt
                if self._hear_delay <= WAIT_EPS:
                    self._hear_delay = None
                    self.world.rott_hear_alerter(self, self.triggered_by_woody)

    def _pc_first_bark(self):
        """seconds to the PC pet's first bark: the `wakeup` action from
        asleep (pcprofile.S1_PET_WAKEUP_TICKS), none when already awake"""
        if self.awake:
            return 0.0
        return pcprofile.S1_PET_WAKEUP_TICKS.get(self.item.name, 0) \
            / float(pcprofile.S1_TICK_HZ)

    def on_notice_woody(self):
        pc_delay = self._pc_first_bark() if self._pc() else None
        self.wake_up()
        if pc_delay is not None:
            # the PC's `startle_woody` goes out with the first bark
            # (0x45c259, once per entry)
            self._see_delay = pc_delay
            self._see_hold = 0
            return
        self._see_delay = self.item.alerter_delay
        self._see_hold = 3

    def wake_up(self):
        self._hear_delay = self.item.alerter_delay
        self._hear_hold = 3
        if self._pc():
            # the neighbour hears the first bark's noise 2 (its action's
            # start), past the `wakeup` action when the pet slept
            self._hear_delay = self._pc_first_bark()
            self._hear_hold = 0
            asleep = not self.awake
            if asleep:
                # state 3: the `wakeup` action and the awake timer (0x45c153)
                self.pc_timer = pcprofile.S1_PET_AWAKE_TICKS / float(pcprofile.S1_TICK_HZ)
            self.awake = True
            self.alert = True
            self.pc_idle = False
            if asleep and self.item.alert_start:
                # the `wakeup` action (the remaster's AlertSequenceStart at
                # its ticks), then the first bark
                self.pc_busy = True
                self._play([self.item.alert_start],
                           ticks=pcprofile.S1_PET_WAKEUP_TICKS.get(self.item.name),
                           on_end=lambda: self._pc_bark(first=True))
            else:
                self._pc_bark(first=True)
            return
        self.awake = True
        self.alert = True
        if self.animation_type == 1:
            seq = [self.item.alert_start] + self._alert_pair()
        else:
            seq = self._alert_pair()
        self._play(seq, chain=True)

    def pc_noise_wake(self):
        """generic/trigger.xml's `wakeup` on a noise of 1 in its room (the
        dog whistle's own, at its action's start — Woody's action on the pet,
        the noise located at it: World._pc_whistle): asleep, state 3 — the
        `wakeup` action and the awake timer (0x45c129-0x45c153) — then state
        4, whose step barks at Woody in the room or on the whistle's flag and
        else whines or idles (_pc_step_done); awake, nothing"""
        if self.awake or self.pc_paused:
            return
        self.pc_timer = pcprofile.S1_PET_AWAKE_TICKS / float(pcprofile.S1_TICK_HZ)
        self.awake = True
        self.alert = False
        self.pc_idle = False
        self.pc_busy = True
        self._play([self.item.alert_start] if self.item.alert_start else [],
                   ticks=pcprofile.S1_PET_WAKEUP_TICKS.get(self.item.name),
                   on_end=self._pc_step_done)

    def pc_whistle_heard(self):
        """the whistle's behaviour, posted as Woody's action ends and
        delivered the tick after: the pet class's flag +0x1d (0x45bf6a) — an
        awake pet's next free step barks (0x45c2ae: bark1/bark3, noise 2, the
        neighbour's `alarm`), the idle's at once; one asleep wakes first
        (0x45be33: state 3, the `wakeup`)"""
        self.pc_whistle = True
        self.triggered_by_woody = False
        if not self.awake:
            self.pc_noise_wake()
        elif not self.pc_busy:
            self._pc_step_done()

    def _pc_bark(self, first):
        """one bark (bark1/bark3, pcprofile.S1_PET_BARK): the remaster's
        alert clips at its ticks; every bark after the first is noise 2 again,
        the neighbour's `alarm` (the first one's is the wake-up's _hear_delay)"""
        self.pc_busy = True
        self.pc_idle = False
        if not first:
            self.world.rott_hear_alerter(self, self.triggered_by_woody)
        ticks, n = pcprofile.S1_PET_BARK.get(self.item.name, (None, 2))
        self._play(self._alert_pair()[:1] * n, chain=True, ticks=ticks)

    def _pc_whine(self):
        """one whine (whine1/whine3, pcprofile.S1_PET_WHINE): the
        remaster's PoorSequence clips at its ticks"""
        self.pc_busy = True
        self.pc_idle = False
        ticks, n = pcprofile.S1_PET_WHINE.get(self.item.name, (None, 1))
        self._play((self.item.poor_sequence or [])[:n], chain=True, ticks=ticks)

    def _pc_fall_asleep(self):
        """state 1: `fallasleep`, then the sleep (0x45c45a-0x45c46f)"""
        self.awake = False
        self.alert = False
        self.pc_busy = False
        self.pc_idle = False
        self._play(self.item.sleep_sequence, chain=True)

    def _pc_step_done(self):
        """the PC class's state 4 as a bark, a whine or the idle ends: a bark
        at an unhidden Woody in the room, else a whine at the neighbour in
        it, else the idle while the timer lasts, else asleep (fcn.0045bfa0)"""
        self.pc_busy = False
        self.pc_idle = False
        if not self.awake or self.pc_paused:
            return
        w = self._woody()
        if w is not None and w.zone is not None and w.zone.pid == self.item.zone \
                and not w.hiding and not w.is_warping:
            self.pc_whistle = False       # (the bark at Woody clears it, 0x45c2a5)
            if self.alert:
                self._pc_bark(first=False)
            else:
                self.animation_type = 0
                self.triggered_by_woody = True
                self.on_notice_woody()
            return
        if self.pc_whistle:
            # the whistle's bark (0x45c2ae-0x45c350): noise 2, the
            # neighbour's `alarm` at its start
            self.pc_whistle = False
            self.alert = True
            self._pc_bark(first=False)
            return
        self.alert = False
        if self._pc_rott_in():
            self._pc_whine()
        elif self.pc_timer > 0.0:
            self.pc_idle = True
            self._play(self.item.wake_sequence, chain=True)
        else:
            self._pc_fall_asleep()

    def pc_post(self, name):
        """a behaviour the level class posts to the pet (fcn.004728d0): the
        class's filter (slot 5, 0x45be80) sets +0xc on `pause` and clears it
        on `resume`, its handler (slot 4, 0x45bdd0) takes `wakeup` from asleep
        to state 3 — neither while paused (0x45bdea); resumed, its update
        decides on the next tick"""
        if name == 'pause':
            # (the station's stay plays the pet's own clips over its sprite:
            # a whine in hand ends with it — its end decides nothing paused)
            self.pc_paused = True
            self.pc_busy = False
            self.pc_idle = False
        elif name == 'resume':
            if self.pc_paused:
                self.pc_paused = False
                self._pc_step_done()
        elif name == 'wakeup':
            self.pc_noise_wake()

    def on_rottweiler_enter(self):
        if self._pc():
            if self.pc_paused:
                return
            # the PC class whines at the neighbour only awake and with no
            # Woody to bark at (state 4's third branch), as its step is free;
            # asleep it goes on sleeping — the neighbour's gaits make no noise
            if self.awake and not self.alert and not self.pc_busy:
                self._pc_whine()
            return
        self.awake = True
        self._play(self.item.poor_sequence)      # no completion chain

    def on_rottweiler_leave(self):
        if self._pc():
            # the whine or bark in hand runs to its end; state 4 decides then
            return
        if self.awake:
            self._play(self.item.wake_sequence, chain=True)
            self.alert = False

    def _sequence_done(self):
        """Alerter.OnAnimationSequenceCompleted"""
        if self._pc():
            self._pc_step_done()
            return
        w = self._woody()
        rott = self.world.pawns.get('Rottweiler')
        if self.alert:
            if (w is not None and w.zone is not None
                    and w.zone.pid == self.item.zone
                    and not w.hiding and not w.is_warping):
                self._play(self._alert_pair(), chain=True)
            else:
                self.alert = False
                self._play(self.item.wake_sequence, chain=True)
        elif self.awake:
            if (rott is None or rott.zone is None
                    or rott.zone.pid != self.item.zone) \
                    and not self.can_see_woody():
                self.awake = False
                self.alert = False
                self._play(self.item.sleep_sequence, chain=True)


class InventoryState:
    """InventoryManager: a flat list, a two-stage selection — clicking an
    icon sets CurrentInventory, the next world-bound click promotes it to
    UsedInventory (HUD.CheckClick, HUD.cs:1309-1322)."""

    def __init__(self):
        self.items = []                  # dicts: {'type','use_count','name'}
        self.used = None                 # UsedInventory
        self.current = None              # CurrentInventory
        # HUD.OnInventoryAdded / OnInventoryRemoved (InventoryManager.cs:20,
        # 53) — the HUD hooks its paging in here
        self.on_added = None
        self.on_removed = None

    def add(self, new_items):
        """InventoryManager.AddInventory (InventoryManager.cs:15-23): the
        list grows first, then OnInventoryAdded fires once per new item"""
        new_items = [dict(i) for i in new_items]
        self.items.extend(new_items)
        for _ in new_items:
            if self.on_added is not None:
                self.on_added()

    def has(self, required):
        """InventoryManager.HasInventory"""
        return any(i['type'] == required for i in self.items)

    def is_using(self, required):
        """InventoryManager.IsUsingInventory"""
        return self.used is not None and self.used['type'] == required

    def remove(self, required):
        """InventoryManager.RemoveInventory (InventoryManager.cs:47-58):
        first match only; OnInventoryRemoved fires before the RemoveAt, so
        the HUD's clamp still sees the old count"""
        for i, it in enumerate(self.items):
            if it['type'] == required:
                if self.on_removed is not None:
                    self.on_removed()
                del self.items[i]
                break
        if self.used is not None and self.used['type'] == required and \
                not self.has(required):
            self.used = None
        if self.current is not None and self.current['type'] == required \
                and not self.has(required):
            self.current = None

    def promote(self):
        """the non-icon click's SetUsedInventory(CurrentInventory) +
        SetCurrentInventory(null) pair (HUD.cs:1320-1322): both writes are
        unconditional (Woody.SetUsedInventory, Woody.cs:1062-1073), so a
        click with nothing selected also drops the used one"""
        self.used = self.current
        self.current = None

    def select(self, idx):
        """the viewer's digit keys / the recorder's `inv N`: the icon click's
        SetCurrentInventory (HUD.cs:1314) — the next non-icon click promotes
        it exactly as an icon click would; 0 (idx -1) deselects"""
        self.current = self.items[idx] if 0 <= idx < len(self.items) else None


class GameState:
    """GameInfo: trick counters and the win flags."""

    def __init__(self, info):
        self.total = info.get('total', 0)
        self.winning = info.get('winning', 0)
        self.completed = 0
        self.won = False
        self.caught_by = None            # the port's record: 'Rottweiler' / 'Mother'
        self.linked_trick = False
        self.compound_tricks = 0
        self.log = []
        self.got_caught = False          # GameInfo.gotCaught
        self.ending = False              # GameInfo.GameEnding (FinishGame)
        self.ended = False               # GameInfo.GameEnded (FinishAnimationEnded)
        self.win_timer = None            # WinGameOnCompleteAllTricks' 2.5s wait
        self.win_immediate = False       # GameInfo.WinImmediate (ForceWinGame)
        self.lives = 0                   # PC profile only: On Vacation's three attempts
        self.final_trick_score = 0       # GameInfo.FinalTrickScore
        # the clock: TimedGame counts down from TimeMinutes, else up
        # (GameInfo.Start 171-177, Update 239-254; PlayerPrefs default is on)
        self.timed = True
        self.time_seconds = (info.get('time_minutes') or 0.0) * 60.0
        self.time_up = False
        self.is_tutorial = bool(info.get('is_tutorial'))
        self.compound_trick_score = info.get('compound_trick_score') or 0
        self.ignore_score = bool(info.get('ignore_score'))
        self.dont_show_angry_count = bool(info.get('dont_show_angry_count'))
        # the score screen strings (GameInfo.CalculateScore)
        self.rating = ''
        self.trick_ratio = ''
        self.viewer_rating = ''
        self.final_viewer_rating = 0
        self.pc_points = None            # PC profile: the COLLAPSE! board's sum
        self.pc_min_rating = None        # PC profile: the level's minquota (Season 1)
        self.pc_lines = []               # its rows, (points, label)
        self.on_trick_done = None        # Woody.PlayTrickDone -> the HUD
        # GameInfo.ShowInteractionIcon: true while the HUD info button is
        # held; every item then draws its ItemTipIcon (HUD.cs:860-895)
        self.show_interaction_icon = False

    def calculate_score(self, angry_count_ticks, nfh2=False, elapsed=0.0):
        """GameInfo.CalculateScore + CalculateRating (GameInfo.cs:392-465).
        The label lines ride localization files that are not extracted, so
        only the value halves render. `elapsed` (the seconds played) is the
        PC profile's clock input; the mobile score never reads the clock."""
        if not nfh2 and pcprofile.is_pc():
            # the PC's viewer rating, read live off Badinfos' HUD (E01: 16 ->
            # 49 -> 72 -> 100 for Microwave 16, Binoculars 30, TV 20, Sofa 25
            # with the tick counter 0/1/2/3; E02: 18, 31, 44, 54, 72, 100 for
            # Beer 18, three 10s, TV 15, Sofa 25 with 0/1/2/2/3/4): each
            # trick pays its TrickScore — the mobile data's values ARE the
            # PC's — plus 3 for every angry tick; the mobile's
            # CompletedTricksCount x min(CompoundTrickScore, ticks) reaches
            # the same 100 at the end of both runs but not the same value on
            # the way (E02 after two tricks: 48 against the PC's 49)
            final = self.final_trick_score + 3 * angry_count_ticks
            if self.pc_min_rating is not None:
                # the PC's SUCCESS: the minimum viewer rating reached
                # (leveldata minquota; the manual's "Minimum viewer
                # ratings") — the mobile's Won is its WinningTricksCount
                # (GameInfo.cs) and the rating is graded after
                self.won = min(100, final) >= self.pc_min_rating
        elif not nfh2:
            compound = self.compound_trick_score
            if not self.is_tutorial and angry_count_ticks < compound:
                compound = angry_count_ticks
            final = self.final_trick_score + self.completed * compound
        else:
            final = int(self.completed * 90.0 / max(1, self.total))
            # the tick bonus honors IgnoreScore (GameInfo.cs:414-419);
            # no shipped level sets it (tests/run_csdiff.py caught the gap)
            # the PC profile scores the collapse itself: the PC gauge may
            # fill more than once (docs/PC_VS_MOBILE.md, the gauge measured)
            one = angry_count_ticks == 1 or (pcprofile.is_pc()
                                             and angry_count_ticks >= 1)
            if one and not self.ignore_score:
                final += 10
            if pcprofile.is_pc():
                # the PC's COLLAPSE! board as GameLogic.dll sums it
                # (fcn.10040226 / fcn.10040205, docs/PC_ROUTINES.md): 1000 a
                # coin AND 1000 a life left (the status struct's +0 and
                # +0x14 together), 5000 when the gauge overflowed (the
                # accounting's flag at 100 000 rage, once), and 6 000 000
                # over the level's ticks at 12 a second for the clock —
                # 500 000 / the seconds played. Badinfos' thirteen end
                # screens (docs/PC_VS_MOBILE.md) read the same sums: his
                # three untouched lives were the "3000 for a collapse" and
                # the overflow the "5000 trophy" of the earlier reading
                coins = self.completed * 1000
                lives = self.lives * 1000
                collapse = 5000 if angry_count_ticks >= 1 else 0
                ticks = max(1, int(round(float(elapsed or 0.0) * pcprofile.S2_TICK_HZ)))
                clock = 6000000 // ticks
                self.pc_points = coins + lives + collapse + clock
                self.pc_lines = [(coins, 'coins'), (lives, 'lives'),
                                 (collapse, 'collapse'), (clock, 'time')]
        self.final_viewer_rating = min(final, 100)
        self.trick_ratio = '%d / %d' % (self.completed, self.total)
        self.viewer_rating = '%d%%' % self.final_viewer_rating
        if not self.won:
            self.rating = 'TIME UP' if self.time_up else 'FAILED'
        elif self.final_viewer_rating >= 100:
            self.rating = 'EXCELLENT'
        elif self.final_viewer_rating >= 60:
            self.rating = 'GOOD'
        else:
            self.rating = 'PASSED'
        if nfh2 and pcprofile.is_pc():
            # the PC board's caption (pcprofile.s2_result, GUIEngine
            # 0x10001536): FAILURE, COLLAPSE! on an overflow, GOOD JOB! with
            # every coin, else SUCCESS! — the mobile's bands are its own
            self.rating = pcprofile.s2_result(self.won, angry_count_ticks >= 1,
                                              self.completed, self.total)
        if not nfh2 and pcprofile.is_pc():
            # the PC's own captions (pcprofile.s1_result): BRILLIANT! from a
            # viewer rating of 90, SUCCESS! below it, TIME'S UP! and FAILED!
            # — the mobile's EXCELLENT/GOOD/PASSED bands are its own
            self.rating = pcprofile.s1_result(self.won, self.time_up,
                                              self.final_viewer_rating)

    def pc_record_coin(self):
        """the PC's done count is its trick table's credited records
        (fcn.1000140b -> fcn.100522e6, the count fcn.1005225b): a linked
        pair's first record books its coin on its own tick (E09: the hot
        shoe's and the drain's coins 1.5 s apart), the pair's TrickDone the
        other (World._on_trick_done)"""
        if self.on_trick_done is not None:
            self.on_trick_done()
        self.completed += 1
        if self.completed >= self.winning:
            self.won = True

    def trick_done(self, score):
        """GameInfo.TrickDone (GameInfo.cs:467): Woody.PlayTrickDone leads"""
        if self.on_trick_done is not None:
            self.on_trick_done()
        if self.linked_trick:
            self.linked_trick = False
            self.completed += 1
        self.completed += 1
        self.log.append(score)
        self.final_trick_score += score  # FinalTrickScore += trickScore
        if self.completed >= self.winning:
            self.won = True

    def force_win(self):
        """GameInfo.ForceWinGame (GameInfo.cs:315-321): all tricks counted,
        FinalTrickScore = 100 (a 100 rating), Won, and WinImmediate skips
        the 2.5 s coroutine (Update, cs:228-235). Its only caller is the
        tutorial LevelScript (LevelScript.cs:191); the recorder's `forcewin`
        drives it."""
        self.completed = self.total
        self.final_trick_score = 100
        self.won = True
        self.win_immediate = True

    def all_done(self):
        """the immediate-win check in GameInfo.Update"""
        return self.total > 0 and self.completed >= self.total


class Routine:
    """ActionManager: a cyclic action list. Zero-duration actions end when the
    use sequence drains; advancement happens on the next Update tick."""

    IDLE, MOVING, USING = 'idle', 'moving', 'using'

    def __init__(self, level, pawn, spec, role='Rottweiler'):
        self.level = level
        self.pawn = pawn
        self.role = role
        self.actions = spec['actions']
        self.actions_to_add = spec.get('actions_to_add') or []
        self.index = spec['start_index']
        self.start_index = spec['start_index']
        self.selected_index = spec['selected_index']
        self.loop_from_start = spec['loop_from_start']
        self.loop_from_selected = spec.get('loop_from_selected', False)
        self.frozen = spec['frozen']
        self.freeze_neighbour = False    # ActionManager.FreezeNeighbour
        self.stop_dog_action = False     # ActionManager.StopDogAction
        self.state = self.IDLE
        self.timer = 0.0
        self._pc_hold = 0.0
        self._pc_hold_frame = -1         # the frame a hold was set in (the pc_hold property)
        self._pc_hold_skip = -1          # the frame a hold does not count (Season 2: one set in an arrival's tick, _pc_return_use)
        self._pc_hold_now = False        # its callback acts in the frame it is called in (a walk, a use, a clip)
        self.pc_hold = 0.0               # the PC profile's stand at a walk-by station (_pc_use_seconds)
        self.pc_zero_visit = False       # this visit's PCUseSeconds is 0: the PC plays nothing
        self._pc_pass_done = None        # the action whose passing steps have been stood out (_pc_pass_hold)
        self._pc_redo = None             # the ReuseAfterFix redo's item (PCRedoSeconds)
        self._pc_redo_cut = 0.0          # the seconds the redo under way starts later than a visit (PCRedoCut)
        self._pc_stand_tricked = False   # the stand under way is a PC tricked stand (_pc_use_seconds)
        self._pc_rush_from = None        # the item whose trick started the rush under way (move_to_toilet)
        self._pc_redo_pose = None        # ... and the animation it leaves (PCPoseAfter)
        self._pc_alarm_listed = False    # the PC alarm's list begun (the pet's icon up)
        self.pc_mutex_left = None        # the PC profile's timed mutex (a PC stay on a MutexAction)
        self.pc_hold_cb = None           # what a pc_hold ends in, when not the use's own end
        self.pc_return = None            # the tricked station whose shout waits for the return (PCTrickReturn)
        self._pc_kept = None             # the visit's seconds on the arm of a trick whose item is not taken (PCTrickNeedsTaken)
        self.pc_pair_pending = None      # a partner's reaction the shared step plays after the next station (PCPairNext)
        self._pc_wait = None             # the PC profile's held clip of this use (_pc_clip_use)
        self._pc_wait_spent = None       # the action index whose hold has released (_pc_wait_tick)
        self._pc_credit = None           # the PC profile's early credit of this tricked use (PCCreditInClip)
        self._pc_credit_linked = None    # the linked trick's own, in its clip (PCLinkedCreditInClip)
        self._pc_scene_defer = None      # a scene held until the visit's poll clip is over
        self.pc_run_next = False         # the next urgent runs: a lost PC game's `run` (_dex_surprise)
        self.pc_fire_at = 0.0            # the PC fire due so many seconds into a tricked use (PCFireAt)
        self._pc_fire_frame = -1         # the frame that fire was armed in (Routine._use)
        self._pc_arm_frame = -1          # Season 2: the frame a stand's timers were armed in (_use, _pc_s2_arm)
        self._pc_clip_timed = False      # Season 2: the stay under way is timed per clip (_pc_step_tick)
        # the PC profile's next icon: up so many seconds into the use (the
        # stay less its PCIconLead), and the icon the bubble shows from then
        self.pc_icon_at = 0.0
        self.pc_icon_due = None          # Season 1: the level clock's second the next case's ICON is up at
        self._pc_rush_icon = None        # ... the rush's, where the stand ends in one (_use)
        self._pc_icon_peek = None        # ... a silent tricked stand's: the item whose flow ends (_use)
        self._pc_rush_cause = None       # the trick whose reaction ends in a rush (World.play_angry -> _angry_done)
        self._pc_rush_held = False       # ... and _angry_done holds the rush for the leave before it
        self.pc_bubble_next = None
        self._pc_icon_sched = None       # the visit's icon changes to come (PCIconAt): [(t, icon)]
        self.pc_hurt = None              # a fight's bubble after a trick: (item, 'wait' | 'shout')
        self.pc_walkby_icon = None       # Season 1: the icon up as a walk-by's handler took over
        self.pc_fix_icon = None          # Season 2: the repair's step's icon over the repair (PCFixIcon)
        self._pc_fear_start = None       # Season 2: the start the after-toilet flow's end takes up (_urgent_finished)
        self._pc_kid_cried = False       # Season 2: the kid's cry came with a clip's post (PCPostAt)
        self._pc_put_done = None         # the item whose use was marked inside a clip (PCPutAtRole)
        self._pc_scene_lag = 0.0         # the frames a held clip's mark was found late by (pc_scene_start)
        self._pc_clip_at = None          # (clip, play, icon): a later step's icon inside a clip (PCIconClipAt)
        self._pc_last_clip_icon = None   # Season 2: the last clip icon of a stay timed per clip (pc_think_icon)
        self._pc_post_clip = None        # the (clip, play) whose post is scheduled (Routine.tick)
        self._pc_fix_t0 = None           # Season 2: the level time a tricked flow's repair began at (play_angry)
        self.pc_shout_icon = None        # Season 1: the fire list's `shout` icon, up to the next case's
        self._pc_icon_t = 0.0
        self.pc_credit_timer = 0.0       # Season 2: the record's credit due so many seconds into it (PCCreditAt)
        self.pc_credit_item = None
        self.pc_credit2_timer = 0.0      # the linked trick's own record, due later in the linked step (PCLinkedPaysAt)
        self.pc_credit2_item = None
        self.pc_credit3_timer = 0.0      # the linked shot's third record (206's ExtraCoin206, PCExtraPaysAtLinked)
        self.pc_jingles = []             # Season 2: the flow's jingle records due so many seconds on (PCJingleAt)
        self.pc_credit3_item = None
        self.pc_fire_item = None
        self.delay_start = 1.5           # Rottweiler/Mother/Olga DelayStart
        self._pc_start_job = False       # the PC's Season 1 start job has run its first step
        self._pc_start_s1 = False        # ... the Season 1 neighbour's: his first case's ICON a tick before its walk
        self._pc_start_s2 = False        # ... a Season 2 script's: its first step's ICON a tick before its walk
        self.pc_start_icon = None        # that ICON, up before the first action starts (Hud.think_icon)
        self.started = False             # ActionManager.CurrentAction != null
        self.on_use = None
        self.log = []
        self._pending = None
        self.urgent_item = None          # ActionManager.UrgentAction's item
        # the running urgent template — kind + the flags Rottweiler.
        # IsAlarmPostponed reads off it (None while a routine action runs)
        self._urgent_action = None
        self.was_alerted = None          # Rottweiler.WasAlerted + RottAlerter
        self._pc_near_in = set()         # the floor tricks in his nearobj range at the last standing tick
        # the two parked runs are separate slots: the alerter/notice run
        # (Rottweiler.ShouldStartSurpriseActionFar + SurpriseActionFar.Item,
        # cs:88, 271, 305) and the phone alarm (PendingAlarm/PendingAlarmItem,
        # cs:96-98, 1043-1044), released by CheckSurpriseActionFar (cs:1139)
        # and CheckPendingAlarm (cs:231) respectively
        self.pending_surprise = None
        self.pending_alarm = None
        # AlarmAction.Urgent: serialized false, and the CabinPhone hack sets
        # it for good (Rottweiler.MoveToAlarm, cs:872-875)
        self._alarm_urgent = bool(self.pawn.alarm_action.get('urgent'))
        self._urgent_handler = None      # a chain step's own arrival handler
        self._fix_tool = None            # the FixingItem being fetched
        self._fix_target = None          # the tricked item it fixes
        self._urgent_stack = []          # interrupted urgents to replay, LIFO
        self.marbles_next = False        # ActionManager.MarblesNextAction
        self.remove_watering_can = False  # the L108 watering-can dance
        self.remove_now = False
        self.routine_behavior = None     # Pawn.RoutineBehavior instance
        self.alarm_next_action = False   # ActionManager.AlarmNextAction
        self.action_changed = False      # ActionManager.ActionChanged
        self.cont_aux = -1               # ActionManager.ContAux (KidActions)
        self._same_zone = False          # ActionManager.SameZone (Dog/Chili)
        self._sz_watch = False           # an urgent MoveAction toward a Dog/Chili
        self._sz_flag = False            # RoutineActionMove.Flag
        self._sz_pos = None              # RoutineActionMove.RottPos
        self._sz_door = None             # RoutineActionMove.RottweilerLastDoor
        self._manager_dead = False       # ActionManager.Update dying at cs:444
        self._same_zone_yelled = False   # ActionManager.AngryAnimationStarted
        self._pc_yell_secs = None        # the PC alarm's shout0_light at the pet: the yell's pace
        self._alarm_use = False          # the AlarmAction urgent runs a full Use
        self._angry_target = None        # the item the current angry set is for
        self._wait_in_fear_done = None   # the parked resume of the affect flow
        self._hit_target = None          # RoutineActionHitPawn.Target
        # StartUrgentAction's OriginalAction (ActionManager.cs:715-718): the
        # routine action an urgent interrupted, restarted by StopUrgentAction
        # (cs:647) even when the list or the index moved underneath
        self._original_action = None
        self._override = None            # that restart, while it runs
        # ActionManager.ActiveAction: the action StartAction started, until
        # AdvanceActionIndex — the list entry at the index can move under it
        # (Item.FishPlantBehavior, HatchFixBehavior, StopOlgaInfiniteLoop)
        self._active = None
        self._toilet_run = False         # the ToiletAction urgent is running
        # ActionManager's per-manager animation-instance stores
        # (ActionManager.cs:63-81)
        self.anim_aux = None             # animationAux
        self.anim_wc = None              # animationWC
        self.anim_standing_left = None
        self.anim_standing_up = None
        self.anim_wc_flag = False
        self.anim_standing_left_flag = False
        self.anim_standing_up_flag = False
        self.one_time_olga = False       # ActionManager.OneTime
        self.second_one_time_olga = False  # ActionManager.SecondOneTime
        # Rottweiler.Start wires the controller delegates (Rottweiler.cs:152)
        if role == 'Rottweiler':
            self.pawn.anim.last_element_hook = self._on_last_seq_element
            self.pawn.walk_hook = self._update_walking
            self.pawn.anim.show_child_hook = self._show_child_renderers
        self.pawn.anim.seq_step_hook = self._seq_step_hack

    @property
    def action(self):
        return self._active if self._active is not None else self._entry()
    def _entry(self):
        """Actions[ActiveActionIndex] — or the OriginalAction a
        StopUrgentAction restarts in its place (ActionManager.cs:647)"""
        if self._override is not None:
            return self._override
        if not self.actions:
            return None
        return self.actions[self.index % len(self.actions)]

    @property
    def item(self):
        a = self.action
        return self.level.items.get(a['item']) if a else None

    def start(self):
        if self.actions and not self.frozen:
            self._pending = 'first'      # StartFirstAction -> StartNextAction

    def _show_child_renderers(self):
        """StopSingleAnimation's ShowChildRenderersOnEnd arm: the current
        action's item re-shows its child renderers
        (AnimationControllerBase.cs:230-233)"""
        it = self.urgent_item if self.urgent_item is not None else self.item
        if it is not None and self.pawn.world is not None:
            self.pawn.world.set_child_renderers_hidden(it, False)

    def _on_last_seq_element(self):
        """Rottweiler.OnLastSequenceElementPlaying (Rottweiler.cs:256-263):
        an AlertNext use makes the next action's item ring while the last
        sequence element still plays — Level105's phones."""
        a = self.action
        it = self.item
        if (self.state == self.USING and self.urgent_item is None
                and a is not None and a.get('alert_next') and it is not None
                and not it.is_tricked(self.level.items)):
            i = self._next_index(self.index)   # GetNextAction (cs:112-117)
            nxt = self.level.items.get(self.actions[i]['item']) \
                if self.actions[i]['item'] else None
            if nxt is not None and self.pawn.world is not None:
                self.pawn.world.play_alert_animation(nxt)

    def _seq_step_hack(self, player, idx):
        """PlayNextSequenceAnimation's per-element bookkeeping: the two
        name-hacks (AnimationControllerBase.cs:261-275), the
        Item.CurrentSequenceIndex stamp for the Rottweiler and Mother owners
        (cs:277-284), and the OnSequenceIndexChange run of
        Item.OnSequenceIndexChanged (Item.cs:2693-2726)."""
        it = self.item if self.urgent_item is None else self.urgent_item
        if it is not None and self.role in ('Rottweiler', 'Mother'):
            it.current_seq_index = idx + 1        # assigned post-increment
            if it.enable_anim_index_control:
                self._anim_index_control(it, idx)
        if idx == 1 and it is not None and it.name == 'ChairAssembly':
            book = next((b for b in self.level.items.values()
                         if b.name == 'ChairAssemblyBook'), None)
            if book is not None and book.got_tricked and it.sprite is not None:
                it.sprite.hidden = True   # SetObjectHidden(true)
        if self.role == 'Olga' and idx < len(player.seq) \
                and player.seq[idx] == 'TowelSleep' \
                and player.has('TowelSleep'):
            player.sprite.anims[player.by_name['TowelSleep']].infinite = True

    def _anim_index_control(self, it, idx):
        """Item.OnSequenceIndexChanged (Item.cs:2693-2726): the controls
        matching the running sequence hide/show the item — or another item —
        at their start and end element indices (compared against
        CurrentSequenceIndex - 1, which is this element's index)."""
        w = self.pawn.world
        if w is None:
            return
        for c in it.anims_to_control:
            if not isinstance(c, dict):
                continue
            if c.get('AnimationSequence') != it.current_sequence:
                continue
            if c.get('AnimationStartIndex') == idx:
                if c.get('HideObjectOnStartIndex', True):
                    w.set_object_hidden(it, True)
            elif c.get('AnimationLastIndex') == idx \
                    and c.get('ShowObjectOnLastIndex'):
                w.set_object_hidden(it, False)
            if c.get('AnimationStartIndexItem') == idx:
                tgt = self.level.items.get(
                    (c.get('HideItemOnStartIndex') or {}).get('path'))
                if tgt is not None:
                    w.set_object_hidden(tgt, True)
            elif c.get('AnimationLastIndexItem') == idx:
                # the original shows the HIDE target here (Item.cs:2722-2725),
                # a shipped quirk kept as-is
                tgt = self.level.items.get(
                    (c.get('HideItemOnStartIndex') or {}).get('path'))
                if tgt is not None and c.get('ShowItemOnLastIndex') is not None:
                    w.set_object_hidden(tgt, False)
            return

    def _next_index(self, index):
        """ActionManager.AdvanceActionIndex (ActionManager.cs:566-584): the
        wrap goes to the start index, else to the selected index only when
        LoopFromSelectedIndex is set, else to 0 — Level206's Mother
        (LoopFromSelectedIndex=false, ActionSelectedIndex=3) wraps to 0."""
        index += 1
        if index >= len(self.actions):
            if self.loop_from_start:
                index = self.start_index
            elif self.loop_from_selected:
                index = self.selected_index
            else:
                index = 0
            if index >= len(self.actions):
                # (a wrap index past a list a trick's behaviour has cut —
                # 214's Olga between FishPlantBehavior, which strips her
                # glass and perch, and StopOlgaInfiniteLoop, which clears
                # LoopFromSelectedIndex: the mobile's infinite glass loop
                # keeps her from advancing in between, the profile's hit
                # ends there)
                index = 0
        return index

    @property
    def pc_hold(self):
        return self._pc_hold

    @pc_hold.setter
    def pc_hold(self, v):
        if v > 0.0 and not self._pc_hold > 0.0:
            self._pc_hold_frame = pcprofile.FRAME      # (a new hold: Routine.tick's countdown)
            self._pc_hold_now = False
        self._pc_hold = v

    def _pc1_icon_lead(self, it, pc, off=False):
        """Season 1: the level class sets the next case's ICON in the update
        its job runs the case in (fcn.00437f70 inside `run`) and pushes the
        case's GOTO behind it, whose first update — the first move, the
        stay's end here — is the tick after; a GOTO out of an object he
        entered pushes the LEAVE first (game.exe 0x475ce6), its ticks the
        stay's last (PCIconLead). The bubble takes the next station's icon
        a tick and that leave before the stay's end, on the level clock
        (101's sofa: ICON at 224, the leave from 225, the first move at 231;
        its window: ICON at 427, the first move at 428 — the bubble came
        with the move). False where the stay is not such a one (`off`: a
        tricked stand, a visit the PC plays nothing at), another season's
        or another pawn's"""
        if off or not pcprofile.is_pc() or self.pawn.nfh2 or pcprofile.SEASON2 or self.role != 'Rottweiler':
            return False
        lead = it.pc_icon_lead[pc_visit_ix(it, len(it.pc_icon_lead), max(it.pc_use_visit, 1) - 1)] \
            if it.pc_icon_lead else 0.0
        lead += 1.0 / pcprofile.TICKS_PER_SECOND
        w0 = self.pawn.world
        if 0.0 < lead < pc and w0 is not None:
            self.pc_icon_due = w0.time + pc - lead
        return True

    def _pc_peek_icon(self, target):
        """the icon of the action a finished tricked visit goes on to — what
        _angry_done's advance will land on (_advance's own skips: a visit
        its case gates by his inventory, the unprime visit a tricked
        three-phase station passes over), its PCIcon for the visit to come;
        None where it has none to show"""
        if not self.actions:
            return None
        items = self.level.items
        idx = self._next_index(self.index)
        if target is not None and target is self.item and target.pc_station_ends_on_trick \
                and self.actions[idx].get('item') == target.pid:
            idx = self._next_index(idx)             # (_end_pc_station)
        a = self.actions[idx]
        it = items.get(a.get('item')) if a and a.get('item') is not None else None
        flags = getattr(it, 'pc_visit_needs_held', None) if it is not None else None
        if flags and flags[pc_visit_ix(it, len(flags))] and it.is_tricked(items):
            idx = self._next_index(idx)             # (_advance: PCVisitNeedsHeld)
            a = self.actions[idx]
            it = items.get(a.get('item')) if a and a.get('item') is not None else None
        if it is None or self._pc_keeps_shout(it):
            # (a visit that sets no ICON — a later share of its case: 104's
            # deodorant at the basin after the aftershave's fire, the shout's
            # icon up to the basin's ICON after both)
            return None
        ic = self._pc_visit_icon(it, it.pc_use_visit)
        return ic if ic is not None else (it.bubble_icon_active or it.bubble_icon)

    def _pc_peek_after_rush(self):
        """the item the routine goes on with once the running rush's use is
        over — _urgent_finished's choice, read ahead: the action the rush
        interrupted (the toilet's ContinueToNextAfterFinished under the
        profile; the replay), the case the rush's use hands the class
        (PCRushNext), the next action where the routine still stands on the
        rush's cause or the interrupted item skips; None where another
        urgent waits"""
        ua = self._urgent_action or {}
        if ua.get('kind') != 'use' or ua.get('name') != 'toilet' or self._urgent_stack or not self.actions:
            return None
        items = self.level.items
        if bool(self.pawn.toilet_action.get('continue_to_next')):
            return self.item
        orig = self._original_action
        it = items.get(orig['item']) if orig is not None and orig.get('item') else self.item
        fin = self.urgent_item
        rn = fin.pc_rush_next if fin is not None else None
        if rn:
            return next((x for x in items.values() if x.name == rn), None)
        if it is not None and (it.skip_action or it is self._pc_rush_from
                               or (it.go_next_action and not self.marbles_next)):
            a = self.actions[self._next_index(self.index)]
            return items.get(a.get('item')) if a and a.get('item') is not None else None
        return it

    def _pc_rush_lead(self, done=None):
        """Season 1: the icon of the case after a rush's use, up in the
        use's last tick (the class sets it in the tick its last step is
        done in, the GOTO's first move a tick on — 102's toilet: the bowl's
        clean ends at 1763, ICON beer 1764, the first move 1765). `done`:
        the trick whose reaction is ending — not the last where the visit's
        case goes on with the stuffed bowl's look (_pc_case_visit_end)"""
        u = self.urgent_item
        if done is not None and u is not None and u.pc_case_handler and done is not u \
                and u.tricked and not u.pc_fired:
            return
        x = self._pc_peek_after_rush()
        if x is None or self._pc_keeps_shout(x):
            return
        ic = self._pc_visit_icon(x, x.pc_use_visit)
        self.pc_shout_icon = ic if ic is not None else (x.bubble_icon_active or x.bubble_icon)

    def pc_scene_poll_passed(self, passed=False):
        """the visit's poll clip is over: the step's list, its scene
        (_pc_scene_defer) — read each frame of the routine's tick, and by a
        behaviour's update in the frame it ends the poll's clip itself (207's
        board: the Mother seen in her chair), a frame the routine's next
        tick would come after"""
        if self.state == self.USING and self._pc_scene_defer is not None:
            head, st, ti, both = self._pc_scene_defer
            cur = self.pawn.anim.anim.name if self.pawn.anim.anim is not None else None
            # (a clip to pass, or one to reach: ('at', clip))
            go = cur == head[1] if isinstance(head, tuple) else (cur != head or passed)
            if cur is not None and go:
                self._pc_scene_defer = None
                w = self.pawn.world
                if w is not None:
                    w.pc_scene_start(self, st, ti, both)

    def _pc_put_mark(self, it):
        """this role's use of the item is marked for a clip held elsewhere
        (PCWaitFor: Item.pc_put, its routine index and whether the use is a
        tricked one)"""
        it.pc_put.add(self.role)
        it.pc_mark_index[('put', self.role)] = self.index
        it.pc_mark_index[('put_tricked', self.role)] = getattr(self, '_pc_use_tricked', False)
        it.pc_mark_index[('put_frame', self.role)] = pcprofile.FRAME

    def _pc_clip_elapsed(self):
        """the seconds the pawn's current clip has played by this tick of
        the routine: the frames since the one it began in (AnimPlayer.
        clip_frame)"""
        f0 = getattr(self.pawn.anim, 'clip_frame', None)
        return max(pcprofile.FRAME - f0, 0) * pcprofile.FRAME_DT if f0 is not None else 0.0

    def _take_pending(self):
        """the routine's pending step (Routine.tick): the advance, the
        skip, the start"""
        what, self._pending = self._pending, None
        if what == 'advance' and self._pc_pass_hold():
            return
        if what == 'advance':
            # FreezeAfterCompletion parks the manager instead of
            # advancing (ActionManager.cs:539-543)
            cur = self.action
            if cur is not None and cur.get('freeze_after_completion'):
                self.frozen = True
                self.freeze_neighbour = True   # ActionManager.cs:541
                self.state = self.IDLE
                return
        if what in ('advance', 'skip'):
            self._advance()
        # 'first' and 'advance' are StartNextAction; 'skip' and 'start'
        # go straight to StartAction (ActionManager.cs:608-648)
        self._start_action(start_next=what in ('first', 'advance'))

    def _pc_pass_of(self, a):
        """the PC steps that pass in a tick before the action `a` — the
        stations the mobile has taken out of the routine once their trick
        played, each still a step of the level script that builds nothing
        and names the next (Item.pc_pass_after; World._pc_pass_mark): a list
        of their icons, None for a step that goes on before its icon"""
        if a is None or self.role != 'Rottweiler' or not (pcprofile.is_pc() and pcprofile.SEASON2):
            return None
        # (a pass marked during the removed station's own visit starts with
        # the lap after it: the tricked flow itself names the next step —
        # _advance clears the mark's wait)
        return [ic for ic, wait in (a.get('pc_pass_before') or ()) if not wait] or None

    def _pc_pass_hold(self):
        """the passing steps before the routine's next action, a tick each
        under that action's icon: the step after them sets it and starts its
        GoTo, whose first move is the tick after. 214 on the original: the
        pistol's `use` done in 4485, the hatch step — written off — passing
        there, ICON shipshower in 4486 and the first move in 4487; the
        shower's `use` done in 7374 with ICON bouquet, ICON steering in 7375,
        the first move in 7376"""
        if not self.actions or self.urgent_item is not None or self._urgent_action is not None:
            return False
        na = self.actions[self._next_index(self.index)]
        pb = self._pc_pass_of(na)
        if not pb or self._pc_pass_done is na:
            return False
        self._pc_pass_done = na
        nit = self.level.items.get(na['item']) if na.get('item') else None
        self.state = self.USING
        self.timer = 0.0
        self.pawn._stand()
        self.pc_shout_icon = None
        self.pc_fix_icon = None           # (a tricked flow's end showed the pass's own icon: step_s2)
        self.pc_hurt = None
        ic = self._pc_visit_icon(nit, nit.pc_use_visit) if nit is not None else None
        if ic is None and nit is not None:
            ic = nit.bubble_icon_active or nit.bubble_icon
        self.pc_bubble_next = ic

        def go():
            # (in the hold's last frame: the step after the passes runs in
            # the tick after them)
            self._pending = 'advance'
            self._take_pending()
        self.pc_hold = len(pb) / pcprofile.TICKS_PER_SECOND
        self.pc_hold_cb = go
        return True

    def _pc_next_icon(self):
        """the icon of the routine's next action's item (the bubble's, under
        the profile's PCIconLead) — its PCIcon for the visit to come where it
        has one; None for a move or no item"""
        if not self.actions:
            return None
        if pcprofile.SEASON2 and self.action is not None and self.action.get('freeze_after_completion'):
            # the manager stops after this action: on the PC his script's
            # next step is its wait, ICON 0 (201's lesson: the rail's look
            # done in 1136 on the original, the null icon there)
            return ''
        ni = self._next_index(self.index)
        pb = self._pc_pass_of(self.actions[ni])
        if pb and self._pc_pass_done is not self.actions[ni]:
            # a passing step comes first: its own icon, none where it goes
            # on before it (_pc_pass_hold)
            return pb[0]
        if self.role == 'Rottweiler' and not pcprofile.SEASON2 and self.remove_watering_can \
                and len(self.actions) > 2 and ni % len(self.actions) == 1:
            # (the parked can's round shows the deck chair's icon from the
            # coffee's end: pc_think_icon — 108's case 7, ICON foldingchair
            # at 3363 on the original, the walk to the can from 3364)
            n2 = self.level.items.get(self.actions[2].get('item'))
            if n2 is not None:
                return n2.bubble_icon_active or n2.bubble_icon
        name = self.actions[ni]['item']
        nxt = self.level.items.get(name) if name else None
        if nxt is None:
            return None
        if self.role != 'Rottweiler':
            # another role's bubble: her PCIconRole, else the mobile's
            # (RoutineAction.BubbleMotherIcon, RoutineAction.cs:59-70)
            ic = nxt.pc_icon_role.get(self.role)
            if ic is not None:
                return ic
            if self.role == 'Mother' and nxt.special_bubble_for_mother:
                return nxt.bubble_mother_icon
            return nxt.bubble_icon_active or nxt.bubble_icon
        ic = self._pc_visit_icon(nxt, nxt.pc_use_visit)
        return ic if ic is not None else (nxt.bubble_icon_active or nxt.bubble_icon)

    def _pc_next_here(self, it):
        """the routine's next action's station stands on `it`'s PC hotspot
        (Item.pc_approach: the same x and height in the same room, neither
        visit moving him): the walk between them is none"""
        if not self.actions:
            return False
        name = self.actions[self._next_index(self.index)]['item']
        nxt = self.level.items.get(name) if name else None
        a, b = it.pc_approach.get(self.role), (nxt.pc_approach.get(self.role) if nxt is not None else None)
        if not a or not b or nxt is it or nxt.zone != it.zone:
            return False
        if any(k in a for k in ('tx', 'dpx')):
            return False
        return pc_ap_x(a, it) == pc_ap_x(b, nxt) and pc_ap_px(a, it) == pc_ap_px(b, nxt)

    def _pc_icon_tick(self, dt):
        """the visit's icon schedule (PCIconAt) so far into the stay"""
        self._pc_icon_t += dt
        while self._pc_icon_sched and self._pc_icon_sched[0][0] <= self._pc_icon_t + 1e-9:
            self.pc_bubble_next = self._pc_icon_sched.pop(0)[1]
            self.pc_shout_icon = None    # a later case's ICON replaces the shout's

    def _pc_keeps_shout(self, it):
        """the fire's `shout` icon stays over this visit: the redo of a
        ReuseAfterFix station whose cases set no ICON (PCRedoShout: 108's
        deck chair, case 10's branch to the empty case 11 and case 12's
        sunbathing), or a visit that is a later share of its PC case, after
        the case's ICON (PCNoIcon, per visit: 113's ladder drill in the
        ladder's case)"""
        if it is None or not pcprofile.is_pc():
            return False
        if it.pc_redo_shout and self._pc_redo is it:
            return True
        v = it.pc_no_icon
        if isinstance(v, list):
            v = v[pc_visit_ix(it, len(v))] if v else False
        return bool(v)

    @staticmethod
    def _pc_visit_icon(it, visit):
        """the item's PCIcon for a visit (cycling); None where it has none"""
        icons = getattr(it, 'pc_icon', None)
        return icons[pc_visit_ix(it, len(icons), visit)] if icons else None

    def pc_think_icon(self):
        """the PC script's bubble for the routine's action (the HUD's): the
        next or the tail's icon once up (PCIconLead, PCIconTail, PCIconClip),
        a clip's (PCIconClips), the visit's own (PCIcon) — '' no bubble —;
        None where the item's own shows as on the mobile"""
        if self.pc_fix_icon is not None and pcprofile.is_pc():
            # Season 2: the step a tricked flow's repair is in sets its own
            # icon over the repair ('' none: 203's generator, PCFixIcon)
            return self.pc_fix_icon
        if self.pc_shout_icon is not None and pcprofile.is_pc():
            # the Season 1 fire's list: its `shout` icon before the shout
            # (generic objects.xml: gui/bubbles/bubble_wut), up until the
            # next case sets its own (E01's tricks: 5-13 s each)
            return self.pc_shout_icon
        if pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
                and (self._urgent_action or {}).get('name') == 'use_fixing' \
                and self.pawn.fixing_item is not None:
            # the class's case sets no ICON between the tool's take and its
            # use (110's case 9, 0x460192: the take, the GOTO to
            # bal/barbecue_burn, extinguish — the original shows the bbq's
            # bubble from 90.5 to the plant's 109.92), where the mobile's
            # think is the fixed item's (the fuel beer's)
            t = self.pawn.fixing_item
            return t.bubble_icon_active or t.bubble_icon
        if self.pc_hurt is not None and pcprofile.is_pc():
            # a co-actor's fight after a trick: the step he waits in, then
            # his handler's SHOUT and the repair step's (PCHurtIcon; 211's
            # sign under the toilet's)
            hit, phase = self.pc_hurt
            sp = self.pawn.anim.sprite
            cur = sp.anims[sp.current].name \
                if 0 <= getattr(sp, 'current', -1) < len(sp.anims) else None
            fix = set(hit.fix_sequence or ()) | ({hit.fix_animation} if hit.fix_animation else set())
            fixing = phase == 'shout' and cur in fix
            at = hit.pc_hurt_icon.get('fix_at')
            wt = getattr(self.pawn.world, 'time', None)
            if fixing and at and wt is not None and self._pc_fix_t0 is not None \
                    and wt - self._pc_fix_t0 < at - pcprofile.TIMER_EPS:
                # (the repair's step runs after the SHOUT's step's last
                # elements: its icon from then — `fix_at`, 211's toilet a
                # tick into the repair)
                fixing = False
            ic = hit.pc_hurt_icon.get('fix' if fixing else phase)
            if ic is not None:
                return ic
        wd = getattr(self.pawn.world, 'woody', None)
        if self.role == 'Mother' and pcprofile.is_pc() and wd is not None and wd.nfh2 \
                and (self._urgent_action or {}).get('kind') == 'hit_pawn':
            # her fight step's icon as she runs to him and hits (m_hurt_n —
            # 207's 0x1001452c, 210's 0x10018d76, 214's 0x1003a21c; the
            # remaster's being_hit)
            return 'being_hit'
        u = self.urgent_item
        ukind = (self._urgent_action or {}).get('kind')
        if u is not None and pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
                and (ukind == 'surprise_near'
                     or (ukind == 'surprise_far' and u.kind != 'Alerter' and u.notice_enter
                         and not getattr(u, 'pc_run_to', False))) \
                and self.pc_walkby_icon is not None:
            # a walk-by's handler list sets no icon (the slips' fcn.0047d0e0,
            # fcn.0047ddc0, fcn.0047b6a0, the looks' fcn.0047d9e0, fcn.0047d520,
            # fcn.0047d780, the generic fcn.0047e120: no fcn.00437f70): the
            # station's stays up until the fire's `shout` icon — E08's coffee
            # over the banana slip (218.4-221.9 s), E05's toilet rush's over
            # the soap — where the mobile's surprise shows the floor item's.
            # A trick noticed on his way into its room is the station's own
            # case on the PC (107's dove: the painting's, its ICON up since
            # the walk began — no icon between it and the fire's `shout`,
            # 113.2 -> 127.08), where the mobile's run shows the dove's
            return self.pc_walkby_icon
        if u is not None and pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
                and u.kind == 'Alerter' and self.state == self.MOVING and not self._pc_alarm_listed:
            # the level class's `noise` case sets the noise icon (generic
            # objects.xml `noise`, gui/bubbles/bubble_what) before his run to
            # the pet's room; the alarm's list sets the pet's shout icon as it
            # starts there with his search (fcn.0047a690: fcn.00437f70 with
            # dog_shout, else chili_shout, 0x47a7d4-0x47a816) — the
            # Alerter's own mad icon from his arrival
            return 'bubble_what'
        it = self.item
        if not pcprofile.is_pc() or self.urgent_item is not None or it is None:
            return None
        if self.role == 'Rottweiler' and not pcprofile.SEASON2 and self.remove_watering_can \
                and len(self.actions) > 2 and self.index % len(self.actions) == 1:
            # the parked can's round is the deck chair's cases (108's case 7
            # sets ICON foldingchair before its GOTO to the can, 0x45d7cb;
            # _pc_next_tricked): the next station's bubble from the coffee's end
            nxt = self.level.items.get(self.actions[2].get('item'))
            if nxt is not None:
                return nxt.bubble_icon_active or nxt.bubble_icon
        if self.role != 'Rottweiler':
            # another role's (PCIconRole, PCIconClipsRole) — her next step's
            # once it is up (_use: the stay's last tick)
            if self.state == self.USING and self.pc_bubble_next is not None:
                return self.pc_bubble_next
            clips = it.pc_icon_clips_role.get(self.role)
            if self.state == self.USING and clips:
                sp = self.pawn.anim.sprite
                cur = sp.anims[sp.current].name \
                    if 0 <= getattr(sp, 'current', -1) < len(sp.anims) else None
                if cur in clips:
                    return clips[cur]
            return it.pc_icon_role.get(self.role)
        if self.state == self.USING:
            if self.pc_bubble_next is not None:
                return self.pc_bubble_next
            if it.pc_icon_clips and not (not pcprofile.SEASON2 and getattr(self, '_pc_use_tricked', False)):
                # (a Season 1 tricked stand is the case's tricked branch, before
                # the case whose ICON the clips stand for: 109's bed, case 6's
                # pins before case 7's sleep, 0x469124-0x46933e — E09's bed
                # icon up to the shout's. Season 2's tricked clips are steps
                # of the script like the plain ones, each with its ICON:
                # 202's mat with the crab — the bar's null icon in 3859, ICON
                # beer in 3980 on the original. The season is the profile's,
                # not the pawn's NFH2Path, which only Woody carries)
                sp = self.pawn.anim.sprite
                cur = sp.anims[sp.current].name \
                    if 0 <= getattr(sp, 'current', -1) < len(sp.anims) else None
                tr = getattr(self, '_pc_use_tricked', False) and pcprofile.SEASON2
                if cur in it.pc_icon_clips:
                    ic = it.pc_icon_clips[cur]
                    ca = self._pc_clip_at
                    if ca is not None and ca[0] == cur and ca[1] == self.pawn.anim._play_serial:
                        ic = ca[2]        # (a later step's icon inside the clip: PCIconClipAt, Routine.tick)
                    self._pc_last_clip_icon = ic
                    return self._pc_last_clip_icon
                if tr and self._pc_last_clip_icon is not None:
                    # (the reaction's clips are the same step's: its SHOUT
                    # and repair under the icon it set — 202's crab beer,
                    # ICON beer from 3980 to the goswim of 4076)
                    return self._pc_last_clip_icon
            # the visit is counted as its stay starts (_pc_visit_seconds)
            return self._pc_visit_icon(it, max(it.pc_use_visit - 1, 0))
        if it.pc_icon_arrive and not pcprofile.SEASON2 and not self.pawn.nfh2 and self.state == self.MOVING \
                and not it.is_tricked(self.level.items):
            # the stay's own case sets an ICON in its run — the tick before
            # its jobs' first update, the walk's last here (PCIconArrive:
            # 109's bed, case 5's ICON bed over the GOTO and case 7's ICON
            # sleep; the original's run: ICON bed 70, ICON sleep 74 with the
            # sleep's calls, its ENTER's GOTO from 75)
            lg = self.pawn._pc1_leg() if self.pawn.state in self.pawn.MOVING else None
            if lg is not None and lg.get('last') and lg.get('secs') is not None \
                    and lg['secs'] - lg.get('el', 0.0) < 1.0 / pcprofile.TICKS_PER_SECOND - pcprofile.TIMER_EPS:
                return it.pc_icon_arrive
        return self._pc_visit_icon(it, it.pc_use_visit)

    def _pc_shown_icon(self):
        """the icon the think bubble shows now (the HUD's think_icon over this
        routine: the PC script's, else the urgent's or the action's item's)"""
        th = self.pc_think_icon()
        if th is not None:
            return th
        it = self.urgent_item or self.item
        if it is None:
            return None
        if it.kind == 'Alerter':
            return it.bubble_icon_mad or it.bubble_icon
        return it.bubble_icon_active or it.bubble_icon

    def _advance(self):
        self._override = None
        self._active = None
        self._pc_pass_done = None
        self._pc_wait_spent = None
        self.pc_icon_at = 0.0
        self.pc_icon_due = None
        self.pc_bubble_next = None
        self._pc_icon_sched = None
        self.pc_fix_icon = None
        self.index = self._next_index(self.index)
        if self.actions:
            for mark in self.actions[self.index].get('pc_pass_before') or ():
                mark[1] = False           # (the passes before it from its next visit on: _pc_pass_of)
        skip = getattr(self, '_pc_skip_item', None)
        if skip is not None:
            # the noise wake's next case is 10, past the alarm clock's 9
            # (the pig class, 0x468be3-0x468beb)
            self._pc_skip_item = None
            a = self.actions[self.index] if self.actions else None
            it = self.level.items.get(a['item']) if a else None
            if it is not None and it.name == skip:
                self.index = self._next_index(self.index)
        if pcprofile.is_pc() and not self.pawn.nfh2 and self.actions:
            # a visit the PC's case gates by the neighbour's own inventory (PCVisitNeedsHeld, per visit):
            # 109's key return (case 1, `INV pigkey` at 0x468ca9 -> case 2's give, else case 3's teeth) is
            # skipped when Woody has the key — the first visit found the board empty (the item tricked) and
            # he took nothing; the skipped visit still counts in the station order
            a = self.actions[self.index]
            it = self.level.items.get(a.get('item')) if a and a.get('item') is not None else None
            flags = getattr(it, 'pc_visit_needs_held', None) if it is not None else None
            if flags and flags[pc_visit_ix(it, len(flags))] and it.is_tricked(self.level.items):
                it.pc_use_visit += 1
                self.index = self._next_index(self.index)
        if not self._pc_keeps_shout(self.item):
            self.pc_shout_icon = None

    def pc_wake_from_bed(self):
        """the pig level class's `wakeup` (level_pig's trigger.xml: noise 1 in
        the room, accepted in the bed's cases 7 and 8 — fcn.00468580 via the
        accept slot 0x468650): the sleep's job stopped (fcn.00476770), a new
        list of the LEAVE of bed/bed_sleep (fcn.00473ea0 at 0x468aff, its
        `leave` action — the remaster's BedOut at the pace that lasts the
        Loader's time, PCLeaveSeconds, else a frame a tick) and the switch
        back to bed/bed (fcn.00468700, a SwitchObjects job callback,
        instant), and case 10 next (fcn.0045c600, 0x468beb) — the alarm
        clock's case 9 skipped"""
        self._pc_skip_item = 'AlarmClock'
        self.pawn.pc_bed_waking = True
        anim = self.pawn.anim
        frames = 0
        if anim.has('BedOut'):
            ba = self.pawn.sprite.anims[anim.by_name['BedOut']]
            frames = len(ba.pattern) if ba.pattern else (ba.end - ba.start + 1)
        secs = getattr(self.item, 'pc_leave_secs', None) if self.item is not None else None
        if not secs:
            secs = frames / pcprofile.TICKS_PER_SECOND
        anim.time_scale = pcprofile.Paced((frames / (ba.fps or 10.0)) / secs) if frames else 1.0

        def left():
            self.pawn.pc_bed = False
            self.pawn.pc_bed_waking = False
            # the list's last step, the switch back to bed/bed, takes the
            # tick after the LEAVE and the class runs case 10 in it — its
            # ICON; the case's GOTO a tick on (the original's run: the
            # `leave` called at 1550, ICON teeth at 1568, the teeth's GOTO
            # from 1569 and their `take` called at 1571)
            anim.time_scale = 1.0
            idx = self._next_index(self.index)
            nit = self.level.items.get(self.actions[idx].get('item')) if self.actions else None
            if nit is not None and nit.name == self._pc_skip_item:
                idx = self._next_index(idx)
                nit = self.level.items.get(self.actions[idx].get('item'))
            if nit is not None and pcprofile.is_pc() and not self.pawn.nfh2:
                ic = self._pc_visit_icon(nit, nit.pc_use_visit)
                self.pc_bubble_next = ic if ic is not None else (nit.bubble_icon_active or nit.bubble_icon)
                self.pc_shout_icon = None
                self.pawn._stand()
                self.pawn.world.call_later(1.0 / pcprofile.TICKS_PER_SECOND, self._finish, owner=self.pawn)
            else:
                self._finish()
        if frames:
            anim.play_sequence(['BedOut'], on_end=left)
        else:
            left()

    def _trick_kid_actions(self, it):
        """TrickItem.KidActions (TrickItem.cs:632-653), run from
        TrickItem.RottweilerUse. Two different kids: the SandSculpture arm
        animates Item.Kid — a TrickItem (Item.cs:522; L205's OlgaKid) with
        its ITEM-side UseNormalSequence / UseTrickedSequence (cs:634-641);
        the SandCastle arm animates the Kid PAWN (Rottweiler.kid,
        Rottweiler.cs:122) with the pawn-side sequences (cs:642-653)."""
        w = self.pawn.world
        if w is None or it.kind not in TRICK_KINDS:
            return
        if it.name == 'SandSculpture':
            kid_it = self.level.items.get(it.kid_item) if it.kid_item else None
            p = w.players.get(id(kid_it.sprite)) \
                if kid_it is not None and kid_it.sprite is not None else None
            if p is None:
                return
            seq = kid_it.use_tricked_sequence if it.tricked \
                else kid_it.use_normal_sequence
            seq = [a for a in (seq or []) if p.has(a)]
            if seq:
                p.play_sequence(seq)
            return
        kid = w.pawns.get('Kid')
        if kid is None or it.name != 'SandCastle':
            return
        spec = self.level.pawns.get('Kid') or {}
        linked = self.level.items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        if not it.tricked:
            seq = spec.get('kid_use_normal_seq')
        elif linked is not None and linked.tricked:
            seq = spec.get('kid_use_linked_seq')
        else:
            seq = spec.get('kid_use_tricked_seq')
        seq = [a for a in (seq or []) if kid.anim.has(a)]
        if seq:
            kid.anim.play_sequence(seq)

    def _kid_actions(self):
        """ActionManager.KidActions (ActionManager.cs:394-419), fired from
        StartNextAction: the Rake starts the kid crying, Olga's mat hands him
        the remote and hides the next action's item, the bridge rail brings
        the submarine back, and the beach mat resets the kid's idle."""
        w = self.pawn.world
        it = self.item
        kid = w.pawns.get('Kid') if w is not None else None
        if it is not None and it.name == 'Rake' and kid is not None \
                and self.role == 'Rottweiler':
            if self._pc_kid_cried:
                # (the PC's cry came with the mat's `leave`: World.pc_post)
                self._pc_kid_cried = False
            else:
                kid.kid_start_crying = True
        self.cont_aux += 1
        if self.role == 'Olga' and it is not None and it.name == 'OlgaMat' \
                and self.cont_aux > 0 and kid is not None:
            kid.kid_using_remote = True
            if self.actions:
                nxt = self.level.items.get(
                    self.actions[(self.index + 1) % len(self.actions)]['item'])
                if nxt is not None:
                    if nxt.sprite is not None:
                        nxt.sprite.hidden = True   # SetObjectHidden(true)
                    nxt.clickable = False          # collider disabled
        if self.role == 'Rottweiler' and it is not None \
                and it.name == 'BridgeRail' and w is not None:
            sub = next((s for s in self.level.items.values()
                        if s.name == 'Submarine'), None)
            if sub is not None:
                if sub.sprite is not None:
                    sub.sprite.hidden = False
                sub.clickable = True
                p = w.players.get(id(sub.sprite)) if sub.sprite else None
                if p is not None and sub.primed_fucked_up \
                        and p.has(sub.primed_fucked_up):
                    p.play_single(sub.primed_fucked_up)
            if kid is not None:
                kid.kid_remote = True
        if self.role == 'Rottweiler' and self.actions and it is not None \
                and it.name == 'OlgaMatBeach' and w is not None:
            last = self.level.items.get(self.actions[-1]['item']) \
                if self.actions[-1]['item'] else None
            kid_it = self.level.items.get(last.kid_item) \
                if last is not None and last.kid_item else None
            if kid_it is not None and kid_it.sprite is not None:
                p = w.players.get(id(kid_it.sprite))
                if p is not None and kid_it.idle and p.has(kid_it.idle):
                    p.play_looping(kid_it.idle)

    def _olga_infinite_behavior(self, olga):
        """ActionManager.OlgaInfiniteBehavior (ActionManager.cs:384-392)"""
        if self.anim_aux is not None:
            self.anim_aux.infinite = True
        self.anim_aux = olga.anim.anim
        olga.anim.anim.infinite = False

    def _olga_extra_animations(self):
        """ActionManager.OlgaExtraAnimations (ActionManager.cs:268-382):
        the InfiniteLoop juggling that swaps Olga between her waiting poses
        as the routines advance — Sweets, LifeBoat, FishingRod, Tortilla,
        Pinata/BoatPicnic, MechanicalBullWait, CaptainDoor and Glass, each by
        item name, mutating the shared animation instances."""
        w = self.pawn.world
        olga = w.pawns.get('Olga') if w is not None else None
        if olga is None or not self.actions:
            return
        items = self.level.items
        cur = items.get(self.action['item']) if self.action and \
            self.action.get('item') else None
        prev = items.get(self.actions[(self.index - 1) % len(self.actions)]
                         ['item']) \
            if self.actions[(self.index - 1) % len(self.actions)]['item'] \
            else None
        name = cur.name if cur is not None else None
        # the profile's Olga stands on the neighbour's uses (PCWaitForRole):
        # 211's script (GameLogic 0x10031888) moves her on `bonbons` from the
        # dish's `use`, `roddone` from the rod's and `goup` from the diving
        # gear's, 213's (0x100393ee and its latches) on `boat` as he arrives
        # at the tortilla (0x10038696), `leave` from his picnic `leave` and
        # `bull` as he arrives at the controls (0x10037f5e) — each as his job
        # ends or he arrives. The arms' juggling of her loops is the mobile's
        # own clock for the same releases
        pc_held = pcprofile.is_pc() and \
            any(it.pc_wait_for_role.get('Olga') for it in items.values())
        if pc_held and name in ('Sweets', 'LifeBoat', 'FishingRod', 'Tortilla', 'Pinata'):
            name = None
        if self.role == 'Rottweiler' and prev is not None and \
                (prev.rott_use_olga_seq or prev.rott_use_tricked_olga_seq):
            # cs:270-273: Olga returns to her default pose after the drag
            if olga.default_anim and olga.anim.has(olga.default_anim):
                olga.anim.play_looping(olga.default_anim)
        if self.role == 'Rottweiler' and name == 'Sweets':   # cs:274-297
            if self.anim_standing_left_flag:
                self.anim_standing_left = olga.anim.anim
            if self.anim_standing_left is not None:
                self.anim_standing_left_flag = False
                self.anim_standing_left.infinite = False
            else:
                self.anim_standing_left_flag = True
            if self.anim_standing_up is not None:
                self.anim_standing_up.infinite = True
            if self.anim_wc is not None:
                self.anim_wc.infinite = True
        elif self.role == 'Rottweiler' and name == 'LifeBoat':   # cs:298-314
            if not self.anim_standing_up_flag:
                self.anim_standing_up_flag = True
                self.anim_standing_up = olga.anim.anim
            self.anim_standing_up.infinite = False
            if self.anim_standing_left is not None:
                self.anim_standing_left.infinite = True
            if self.anim_wc is not None:
                self.anim_wc.infinite = True
        elif self.role == 'Rottweiler' and name == 'FishingRod':  # cs:315-331
            if not self.anim_wc_flag:
                self.anim_wc_flag = True
                self.anim_wc = olga.anim.anim
            self.anim_wc.infinite = False
            if self.anim_standing_left is not None:
                self.anim_standing_left.infinite = True
            if self.anim_standing_up is not None:
                self.anim_standing_up.infinite = True
        if self.role == 'Rottweiler' and name == 'Tortilla':  # cs:332-336
            self._olga_infinite_behavior(olga)
            olga.olga_aux_anim = self.anim_aux
        ort = next((r for r in w.routines if r.role == 'Olga'), None)
        olga_cur = None
        if ort is not None and ort.actions:
            olga_cur = items.get(ort.actions[ort.index % len(ort.actions)]
                                 ['item']) \
                if ort.actions[ort.index % len(ort.actions)]['item'] else None
        if self.role == 'Rottweiler' and name == 'Pinata' \
                and olga_cur is not None and olga_cur.name == 'BoatPicnic' \
                and not self.second_one_time_olga:    # cs:337-345
            olga.anim.anim.infinite = False
            olga.olga_wait_picnic_anim = olga.anim.anim
        if self.role == 'Olga' and olga_cur is not None and not pc_held \
                and olga_cur.name in ('BoatPicnic', 'MechanicalBullWait') \
                and not self.one_time_olga:           # cs:346-350
            self.one_time_olga = True
            olga.olga_workout2_anim = olga.anim.anim
        if self.role == 'Olga' and olga_cur is not None and not pc_held \
                and olga_cur.name == 'MechanicalBullWait':   # cs:351-365
            if olga.olga_wait_picnic_anim is not None:
                olga.olga_wait_picnic_anim.infinite = True
                self.second_one_time_olga = False
            if olga.olga_workout2_anim is not None:
                olga.olga_workout2_anim.infinite = True
        if self.role == 'Rottweiler' and name == 'CaptainDoor':  # cs:366-377
            if prev is not None and prev.name == 'Shower' and prev.got_tricked:
                self._olga_infinite_behavior(olga)
            if prev is not None and prev.name == 'Bouquet' \
                    and not prev.got_tricked:
                self._olga_infinite_behavior(olga)
            olga.olga_aux_anim = self.anim_aux
        elif self.role == 'Olga' and name == 'Glass' \
                and olga.olga_aux_anim is not None:   # cs:378-381
            olga.olga_aux_anim.infinite = True

    def _start_action(self, start_next=False):
        self.started = True              # StartAction: CurrentAction = ...
        self.pc_fix_icon = None          # the next step sets its own
        if not self._pc_keeps_shout(self.item):
            self.pc_shout_icon = None    # the next case sets its own icon
        if pcprofile.is_pc() and self.item is not None and self._pc_redo is self.item \
                and self.item.pc_redo_icon:
            # the case's own queued ICON behind the repair, up over the redo
            # until the next case's (PCRedoIcon: 104's microwave, `applepie`
            # from the repair's end — the original's 226.67 after the shout
            # at 216.58 — to the cream's icon)
            self.pc_shout_icon = self.item.pc_redo_icon
        self._active = None              # the entry at the index from here on
        it = self.item
        a = self.action
        if start_next:
            # the StartNextAction extras (ActionManager.cs:178-237): the
            # previous action's final position, the kid hooks, the hide
            # releases, the gramophone skip and the spent-action removal
            w = self.pawn.world
            prev = None
            if self.actions:
                prev_i = (self.index - 1) % len(self.actions)
                prev = self.level.items.get(self.actions[prev_i]['item']) \
                    if self.actions[prev_i]['item'] else None
            if w is not None and self.role == 'Rottweiler' and prev is not None:
                # CheckFinalPosition of the finished action's item
                # (ActionManager.cs:180-191): UseFinalPositionsInBeginning,
                # the WaterPuddle unconditionally, then the one-shot reset
                if prev.use_final_positions_in_beginning \
                        and not self.pawn.normal_pos_aux:
                    w.check_final_position(self.pawn, prev)
                if prev.name == 'WaterPuddle':
                    w.check_final_position(self.pawn, prev)
                if self.pawn.normal_pos_aux:
                    self.pawn.normal_pos_aux = False
            self._kid_actions()
            self._olga_extra_animations()
            if w is not None and self.actions and len(self.actions) > 1:
                # NextActionAfterGramaphoneTricked skips one action
                # (ActionManager.cs:200-204)
                p2 = self.level.items.get(
                    self.actions[(self.index - 2) % len(self.actions)]['item']) \
                    if self.actions[(self.index - 2) % len(self.actions)]['item'] \
                    else None
                if p2 is not None and p2.next_action_after_gramaphone:
                    p2.next_action_after_gramaphone = False
                    self.index = (self.index + 1) % len(self.actions)
                    # the skipped entry is the nailed record player's second
                    # use ([8] of Level114, two after its fix at [6]): the
                    # original's StartAction(Actions[ActiveActionIndex])
                    # then starts the SHOTGUN — the port used to keep the
                    # entry it had already fetched (`a`), played the broken
                    # player and lost the shotgun instead (Badinfos' E14:
                    # pipe 301-313 > shotgun 319, no second listen)
                    it = self.item
                    a = self.action
            if w is not None and prev is not None:
                # the hide releases (ActionManager.cs:205-212)
                if prev.hide_during_rott_animation:
                    w.set_object_hidden(prev, False)
                hoda = self.level.items.get(prev.hide_object_during_animation) \
                    if prev.hide_object_during_animation else None
                if hoda is not None:
                    w.set_object_hidden(hoda, False)
            if self.actions:
                # RemoveActionAfterUse drops the spent action
                # (ActionManager.cs:218-227)
                last_i = (self.index - 1) % len(self.actions)
                if self.actions[last_i].get('remove_action_after_use'):
                    gone = self.level.items.get(self.actions[last_i].get('item')) \
                        if self.actions[last_i].get('item') else None
                    del self.actions[last_i]
                    if last_i >= len(self.actions):
                        last_i = 0
                    self.index = last_i
                    if gone is not None and w is not None:
                        # (still a step of the PC's script, one that passes
                        # in a tick: 211's boat gone, World._pc_pass_mark —
                        # from the next lap on: this start is the one its
                        # own flow named)
                        w._pc_pass_mark(self, last_i, gone, False)
                # IgnoreWoodyWhenUse releases at the next start
                # (ActionManager.cs:228-231)
                last = self.level.items.get(
                    self.actions[(self.index - 1) % len(self.actions)]['item']) \
                    if self.actions[(self.index - 1) % len(self.actions)]['item'] \
                    else None
                if last is not None and last.ignore_woody_when_use \
                        and self.role == 'Rottweiler':
                    self.pawn.ignore_woody = False
            self.action_changed = True    # ActionManager.cs:234
        # the watering-can round two (ActionManager.cs:196-199): reaching
        # index 2 with the parked can removes it for real
        if self.remove_watering_can and self.actions and \
                self.index % len(self.actions) == 2 and len(self.actions) > 1:
            self.remove_now = True
            self.remove_actions_by_item(self.actions[1]['item'])
            it = self.item
            a = self.action
        # the Iron routine jumps (ActionManager.cs:213-217, Rottweiler.cs:461):
        # a fixed primed iron rewinds the loop to the start index late in the
        # list, and jumps onward from the last action
        if it is not None and it.name == 'Iron' and self.actions:
            cur = self.index % len(self.actions)
            if it.change_iron_routine and cur > 8:
                it.change_iron_routine = False
                self.index = self.start_index
                it = self.item
                a = self.action
            elif it.change_iron_routine_last_path and \
                    cur == len(self.actions) - 1:
                it.change_iron_routine_last_path = False
                self._advance()
                it = self.item
                a = self.action
        if it is not None and not it.active and not it.started:
            if os.environ.get('NFH_ROUTINE_LOG'):
                print('routine %s t=%.1f inactive item skipped: %s index=%s' % (
                    self.role, getattr(self.pawn.world, 'time', 0.0), it.name, self.index), file=sys.stderr)
            # StartAction on an item whose object has never been active:
            # MoveToAction's Item.LoadRottweilerAnimations (ActionManager.
            # cs:119-127, Item.cs:785-811) dereferences the item's
            # Rottweiler, unset because Item.Start never ran (Item.cs:677-
            # 690 sets the pawn fields on the first active frame) — a
            # NullReferenceException that leaves the action unstarted
            # (ActiveAction stays the finished one) and the next Update's
            # AdvanceToNextAction moves the index on. Bench, Level214's
            # wheel race (the mug used late, the wheel still 11 s from its
            # DelayActivateItem): his index 1 at level frame 25717, 2 at
            # 25718, and off to the pistol. Under a hook on that chain the
            # exception cannot unwind and the game dies. An item that
            # started and was deactivated since is walked to and used as
            # any other — its fields are set, its animations loaded once
            # (RottweilerAnimationsLoaded): Level101's binoculars, glued to
            # his face by the trick (Level101Behavior.cs:29-33 SetActive
            # (false) on PeepTrick, the use rewritten to RottLookNoBin),
            # still take him to the window every round; skipped, he sat
            # on the sofa for good (the sofa is the routine's other action).
            self._pending = 'advance'
            self.state = self.IDLE
            return
        self._active = a                 # ActiveAction = action (cs:169)
        if a is not None and a.get('move_only'):
            if self.routine_behavior is not None:
                # ActionManager.MoveToAction (ActionManager.cs:119-124)
                self.routine_behavior.on_move_to_routine_action(None, a)
            # a MoveOnly step is a plain MoveToGoal (RoutineActionMove.cs:
            # 76-79), and MoveToGoal drops InUrgentMove (Pawn.cs:428-432):
            # the walk after an Urgent action is a walk
            self.pawn.in_urgent = False
            git = self.level.items.get(a.get('pc_goto_item')) \
                if (a.get('pc_goto_item') is not None and pcprofile.is_pc()) else None
            if git is not None:
                # a PC script's GoTo with no action after it — his wait at an
                # object (201's lesson: the hat, 0x1002a49e): the walk to its
                # hotspot, the climb with it, and the walk after it leaves
                # from there (Pawn._pc_arrived)
                def reached(git=git):
                    self.pawn._pc_arrived(git)
                    self._finish()
                if self.pawn.at_use_range(git):
                    reached()
                    return
                if self.pawn.goto_item(git, on_arrive=reached):
                    self.state = self.MOVING
                    return
            zone = self.level.zone_by_pid(a.get('move_zone'))
            if zone is not None and self.pawn.goto_zone(zone, a['move_x'],
                                                        on_arrive=self._finish):
                self.state = self.MOVING
                return
            self._pending = 'advance'
            self.state = self.IDLE
            return
        if it is None:
            self._pending = 'advance'
            self.state = self.IDLE
            return
        if pcprofile.is_pc() and not self.pawn.nfh2 and self.pawn.role == 'Rottweiler' \
                and not self.pawn.at_use_range(it) and self.pawn._pc1_case(it) == 'list':
            # a visit inside the PC case (PCCaseGoto false): no GOTO and no
            # move — the list goes on where he stands (Pawn._pc1_place_at)
            self.pawn._pc1_place_at(it)
        if self.pawn.at_use_range(it):
            if pcprofile.is_pc() and it.pc_approach.get(self.pawn.role):
                # used where he stands: the PC visit's step still leaves him
                # where its own actions put him (Pawn._pc_arrived, PCApproach
                # per visit — 209's shoe take after the curtain, the tricked
                # one's `burn` 69 px on, lap_model_s2.code_places_tricked)
                self.pawn._pc_arrived(it)
            if pcprofile.is_pc() and not self.pawn.nfh2 and self._pc1_inplace_walk(it):
                return
            self._use()
        else:
            if self.routine_behavior is not None:
                # ActionManager.MoveToAction (ActionManager.cs:119-124)
                self.routine_behavior.on_move_to_routine_action(it, a)
            self.state = self.MOVING
            # an Urgent action is approached at a run (MoveToGoalUrgent,
            # RoutineActionMove.cs:68-75); on PC the Season 2 ones are runs of
            # the level script too (206's pillows: the gait set to 2 before
            # each walk, GameLogic 0x1002ea9b-0x1002f0c4; the Mother's `call`
            # on 210, 0x10019270, and on 208, 0x1001d889) — Season 1 has no
            # Urgent routine action
            self.pawn.in_urgent = bool(a.get('urgent'))
            self.pawn.pc_run = bool(a.get('urgent')) and pcprofile.is_pc() \
                and pcprofile.SEASON2
            if self.pc_return is not None and it is self.pc_return:
                # back to the tricked station at a run (PCTrickReturn: 205's
                # nailed skis, the gait write 0x10024fde before the GoTo)
                self.pawn.in_urgent = True
                self.pawn.pc_run = True
            if not self.pawn.goto_item(it, on_arrive=self._use):
                self._pending = 'advance'
                self.state = self.IDLE

    def _pc1_inplace_walk(self, it):
        """the PC profile's Season 1: a station used where the mobile stands
        him whose visit opens its PC case (PCCaseGoto) — the case's GOTO:
        where the station's PC point is off the one he stands on it walks
        there (110's plant spray after the extinguisher: case 12's GOTO to
        bal/plant, 0x4609e2, from bal/barbecue_burn — 3 px along, 20 up),
        else it ends with no move: the walk job inside its first update, the
        arrival read on its second, the GOTO done on its third and the next
        case a tick later — three ticks, a GOTOENTER's ENTER from the second
        (pcprofile.s1_goto_ticks; 110's barbecue after the plant): he stands
        the GOTO's ticks (Pawn.pc1_goto_ticks), then the use. A visit
        that goes on inside a case (a split case's later ones: 111's washer,
        113's drill after the ladder) and a station's own visit again (105's
        piano after its repair at the smeared score: case 4's ENTER finds him
        seated) stand none — but a redo whose case walks its GOTO again
        (PCRedoGoto: 109's pig, case 18's catch back to case 17's GoTo
        anc/pig, from the pig let out to its pen). True when held"""
        p = self.pawn
        if self.log and self.log[-1][0] == it.name \
                and not (it.pc_redo_goto and self._pc_redo is it) \
                and it.pc_next_tricked != it.name:
            # (a station whose tricked case hands the class its own case
            # again — PCNextTricked itself: 101's sofa after the fart bag,
            # case 2 to case 1's ICON and GOTOENTER — walks that GOTO: from
            # the tricked object's leave point up to the sofa, four moves)
            return False
        kind = p._pc1_case(it)
        if kind is None or kind == 'list':
            return False
        pt = p._pc1_item_point(it)
        here = p._pc1_here()
        r = getattr(p.zone, 'pc_walk_room', None) if p.zone is not None else None
        if pt is None or here is None or r is None:
            return False
        if tuple(here) == tuple(pt):
            ticks, to, pose = pcprofile.s1_goto_ticks(kind, 0, own=True), tuple(pt), p.pc1_anim    # no move
        else:
            got = p.pc1_goto_ticks([pt[0], pt[1], r['room']], kind=kind)
            if not got or not got[0]:
                return False
            ticks, to, pose = got
        ticks += p._pc1_empty(it)          # (PCCaseEmpty: the job-less cases before it)
        self.state = self.USING
        self.timer = 0.0
        p._stand()

        def go():
            p.pc1_stand_at(to)
            p.pc1_pose(pose)
            self._use()
        self.pc_hold = ticks / pcprofile.TICKS_PER_SECOND
        self.pc_hold_cb = go
        self._pc_hold_now = True
        return True

    def _use(self):
        it = self.item
        a = self.action
        if os.environ.get('NFH_ROUTINE_LOG'):
            print('routine %s t=%.1f use start item=%s tricked=%s state=%s override=%s anim=%s' % (
                self.role, getattr(self.pawn.world, 'time', 0.0), getattr(it, 'name', None),
                it.is_tricked(self.level.items) if it is not None else None, self.state,
                (self.level.items.get(self._override['item']).name if self._override and self._override.get('item') is not None and self.level.items.get(self._override['item']) else None),
                self.pawn.anim.anim.name), file=sys.stderr)
        if it is None:
            self._pending = 'advance'; self.state = self.IDLE; return
        self._pc_last_clip_icon = None
        if it.pc_return_on and self.pc_return is not it and self.role == 'Rottweiler':
            it.pc_return_on = False       # (the station's own visit again: its hotspots by the visit)
        self._pc_alone_start(it)
        self._pc_kept_start(it)
        if self.routine_behavior is not None:
            # ActionManager.StartAction fires the hook right before the
            # action itself starts (ActionManager.cs:165-168)
            self.routine_behavior.on_start_routine_action(it, a)
        # RoutineActionUse.OnActionStarted fires on arrival (ActionManager.
        # StartAction interposes a MoveAction when the pawn is away); the
        # ignore-loop release opens it (RoutineActionUse.cs:152-171)
        self._infinite_flags_on_start(a, it)
        if pcprofile.is_pc():
            # a clip held elsewhere until this role's use of this item begins
            # (PCWaitFor `at` start: the behavior= message an action fires as
            # it starts, a poll on the actor's arrival)
            it.pc_began.add(self.role)
            it.pc_mark_index[('began', self.role)] = self.index
            it.pc_mark_index[('began_frame', self.role)] = pcprofile.FRAME
        if pcprofile.is_pc() and self.role == 'Rottweiler' \
                and pcprofile.sees_while_busy(self.pawn.nfh2):
            # 109's bed: the hideout enter (case 7) sets flag 4, the alarm
            # clock's leave (case 9) or the noise wake's clears it
            if it.name == 'Bed' and not it.is_tricked(self.level.items):
                self.pawn.pc_bed = True
            elif it.name != 'AlarmClock':
                self.pawn.pc_bed = False
        if a.get('mutex'):
            # MutexAction parks on its looping animation until another action's
            # PawnToAbortMutexOnFinish releases it (RoutineActionUse.cs:172-179)
            self.state = self.USING
            self.timer = 0.0
            secs = self._pc_use_seconds(it) if pcprofile.is_pc() else 0.0
            if secs > 0.0:
                # the PC's step has no mutex: it lasts its own actions and
                # goes on (205's mat: the `talk` and the 72-tick wait,
                # 0x100258fd), whoever else is done (PCUseSeconds)
                self.pc_mutex_left = secs
            if a.get('hide_owner'):
                # HideOwnerDuringUse -> Owner.SetHidden(true), cs:174-177
                self.pawn.set_hidden(True)
            if a.get('mutex_anim'):
                self.pawn.anim.play_looping(a['mutex_anim'])
            return
        # the walking-prop toggles (RoutineActionUse.cs:181-200): cake, Fifi
        # and skates ride the action flags and swap the walking sets
        if a.get('cake'):
            self.pawn.holding_cake = not self.pawn.holding_cake
        if a.get('give_fifi'):
            self.pawn.has_fifi = True
        if a.get('give_skates'):
            self.pawn.has_skates = True
        if a.get('remove_fifi'):
            self.pawn.has_fifi = False
        if a.get('remove_skates'):
            self.pawn.has_skates = False
        w = self.pawn.world
        if self.pc_return is not None and it is self.pc_return and w is not None:
            self._pc_return_use(it)
            return
        # Item.Use turns the item's sleep bar on: the Rottweiler-actor bar at
        # its head (Item.cs:831-834), the Mother-actor bar at its tail
        # (cs:861-864) and in MotherUse (cs:1110-1113); RottweilerPrime does
        # its own (cs:1322-1325), covered by activating before the prime leg
        if w is not None:
            if self.role == 'Mother':
                w.activate_progress_bar(it, 'Mother')
            else:
                w.activate_progress_bar(it, 'Rottweiler')
                w.activate_progress_bar(it, 'Mother')
        # Item.Use's Rottweiler branch (Item.cs:1056-1095): a toggles-prime
        # item alternates prime / use; RequireUnprime makes it three-phase
        # (prime, use, unprime). The PigKeys and Pipe name-hacks are skipped.
        valve_pc = pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler' \
            and it.name == 'ValveMain' and it.rott_toggles_prime and bool(it.pc_use_secs)
        valve_was_open = it.main_valve_open
        if valve_pc:
            # the main valve's two visits a lap are the class's cases 1 and 6
            # (Level_DIY: the close before the heater, the reopen after the
            # basin), each deciding on the valve as it stands: bas/valve_on
            # there -> switch_off, else his `surprise` (0x4521d3); and
            # bas/valve_off there -> switch_on, else `surprise` (0x452e06).
            # The mobile's toggle goes by Primed, which Woody's opening click
            # clears (Item.cs:1714-1726) — after it the port took his reopen
            # visit for a close
            it.primed = pc_visit_ix(it, len(it.pc_use_secs)) != 0
        if self.role == 'Rottweiler' and it.rott_toggles_prime and w is not None:
            # the PigKeys dispatch precedes the toggle (Item.cs:1057-1063):
            # taken keys reappear on the unprimed pass, primed keys are taken
            if it.name == 'PigKeys' and not it.tricked:
                if it.item_removed and not it.primed:
                    it.item_removed = False
                elif not it.item_removed and it.primed:
                    it.item_removed = True
            leg = None
            unprime = False
            if it.require_unprime:
                if not it.primed:
                    w.set_primed(it, True)
                    leg = it.rott_prime_anim
                elif not it.is_using:
                    it.is_using = True    # falls through to the plain use
                else:
                    w.set_primed(it, False)
                    it.is_using = False
                    leg = it.rott_unprime_anim
                    unprime = True
            else:
                was = it.primed
                w.set_primed(it, not it.primed)
                if not was:
                    leg = it.rott_prime_anim
                    # a closed main valve early in the loop plays the unprime
                    # set instead (Item.cs:1335-1338)
                    if it.name == 'ValveMain' and not it.main_valve_open \
                            and (self.start_index <= 3 or valve_pc):
                        leg = it.rott_unprime_anim
                    # RottweilerPrime's tail closes an open valve
                    # (Item.cs:1352-1355)
                    if it.name == 'ValveMain' and it.main_valve_open:
                        it.main_valve_open = False
                        if valve_pc:
                            # the water he turns off himself is no trick: the
                            # basin's case 4 asks for toi/basin_flooded at the
                            # repair, which only a valve open then gives —
                            # the original's run with Woody's opening after
                            # the repair (armlate: 105.67) has his surprise
                            # at the reopen visit (116.58), his close on the
                            # next lap (240.25) and the dry repair (277.75),
                            # where the mobile's flags stayed armed
                            it.tricked = False
                            it.got_tricked = False
                    # the first Fifi prime swaps the put animation in
                    # (Item.cs RottweilerPrime's DogFifi arm)
                    if it.name == 'DogFifi' and not it.prime_item_aux:
                        it.prime_item_aux = True
                        it.rott_prime_anim = ['FifiPutLeft']
                elif it.name == 'Pipe':
                    # an unprimed Pipe stops taking clicks (Item.cs:1085)
                    it.clickable = False
            if leg is not None and it.name == 'Pipe' and it.primed:
                it.clickable = True       # RottweilerPrime re-enables it
                                          # (Item.cs:1331-1334)
            if leg is it.rott_prime_anim and it.enable_collider_after_prime:
                it.clickable = True       # RottweilerPrime (Item.cs:1326-1329)
            if leg is not None:
                # RottweilerPrime / RottweilerUnprime raise WasPriming
                # (Item.cs:1330, 1361): IsTricked() reads false for the leg
                # (TrickItem.cs:260) — no angry, no exit delta swap, and
                # OnUseEnded keeps the primed pose (cs:691) — until the next
                # RottweilerUse clears it (Item.cs:835)
                pc_tricked = it.is_tricked(self.level.items)   # (read before the leg's flag)
                it.was_priming = True
                if unprime and it.kind in TRICK_KINDS:
                    # TrickItem.RottweilerUnprime returns the item to idle at
                    # the leg's start (TrickItem.cs:1052-1057)
                    w._return_to_idle(it)
                seq = [x for x in leg if self.pawn.anim.has(x)]
                self.state = self.USING
                self.timer = a['duration']
                # the prime and unprime legs are visits of the PC station too
                # (111's board: the give at his first ironing; the rack's
                # putclothes; 113's fuse take): they take this visit's
                # PCUseSeconds and play at its pace, keeping the per-visit
                # values in the PC's order (tools/pcref/pc_durations.py)
                if self.role == 'Rottweiler' and seq and pcprofile.is_pc() \
                        and pcprofile.rule('durations'):
                    pc = self._pc_visit_seconds(it)
                    if valve_pc and leg is it.rott_unprime_anim and it.pc_surprise_secs:
                        # (the valve found closed: his `surprise`, 26 ticks
                        # with the list's start, for the switch's 7 —
                        # PCSurpriseSeconds; armearly: 61.33 -> the heater's
                        # icon 63.50)
                        pc = float(it.pc_surprise_secs)
                    pst = pc_branch_key(self.level.items, it, 'PCPrimeSecondsTricked',
                                        getattr(it, 'pc_prime_secs_tricked', None))
                    # (the leg the mobile restarts the action with after the
                    # fix, ReuseAfterFix, is that part too — the item is
                    # untricked by then: Routine._angry_done's `_pc_redo`)
                    redo, self._pc_redo = (self._pc_redo is it and pcprofile.SEASON2), \
                        (None if self._pc_redo is it and pcprofile.SEASON2 else self._pc_redo)
                    if (pc_tricked or redo) and pst is not None:
                        # the tricked station's part the prime leg stands for
                        # (PCPrimeSecondsTricked: 103's cake, tricked through
                        # its candle, Level_Mail's case 4 — put_tnt and
                        # light_tnt before celebrate_boom and the fire; 210's
                        # Fifi taken after the fall, `take` 13 ticks, with the
                        # bone first over the drained pool, its PCWhenPrimed
                        # arm); its visit slot passes all the same
                        pc = float(pst)
                    if pc:
                        mobile = self.pawn.anim.sequence_seconds(seq)
                        if mobile > 0.0:
                            self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
                        self.pc_icon_due = None
                        self._pc1_icon_lead(it, pc)   # (104's pie taken: the microwave's ICON a tick on)
                        self.pc_icon_at = 0.0
                        nic = self._pc_next_icon() if pcprofile.SEASON2 else None
                        if nic and nic != self._pc_shown_icon() and not self._pc_next_here(it):
                            # Season 2: the leg is a stay of the script's as any other — the next step
                            # sets its icon on its first run (fcn.100422a5) and its GoTo's mover moves
                            # the tick after (the plain stay's rule below; 205's skis put: `putski`
                            # from 636, ICON eel in 646, the first move in 647 — the eleven ticks of
                            # its PCUseSeconds with the icon in the last). A next step with no icon
                            # of its own to show has no walk either — the bar the leg's own `enter`
                            # put him behind (209's shoes off and the Taj's curtain: the null icon in
                            # 251, the leg's last tick)
                            lead = 1.0 / pcprofile.TICKS_PER_SECOND
                            if it.pc_icon_lead:
                                lead = it.pc_icon_lead[pc_visit_ix(it, len(it.pc_icon_lead),
                                                                   max(it.pc_use_visit, 1) - 1)] or lead
                            if 0.0 < lead < pc:
                                self.pc_icon_at = pc - lead
                                self._pc_arm_frame = pcprofile.FRAME
                    elif it.pc_clip_secs:
                        # a stay timed per clip: the prime leg's clips at
                        # their PC seconds too (202's mat: its lay-down,
                        # the hideout's `enter` with the step's ticks)
                        self.pawn.anim.clip_pace = dict(it.pc_clip_secs)
                if a.get('hide_owner'):
                    self.pawn.set_hidden(True)   # cs:213-216
                self._after_use_side_effects(a, it)
                # RottweilerPrime / RottweilerUnprime return true (Item.cs:
                # 1356, 1359-1370), so RoutineActionUse.OnActionStarted's
                # teleport (cs:205-208) applies to the prime legs too —
                # L201's puddle stands the neighbour at 3.46 on every visit
                if it.teleport_rott_on_use:
                    self.pawn.sprite.x = it.x + it.rott_teleport_offset[0]
                    self.pawn.sprite.y = it.y + it.rott_teleport_offset[1]
                    self.pawn.pos_snap = True
                    self.pawn._item_snap = None
                if seq:
                    self.pawn.anim.play_sequence(seq, on_end=self._finish)
                else:
                    # no prime animation: StopCurrentAction(canPostponeStop:
                    # false) — no angry postpone (Item.cs RottweilerPrime tail)
                    self._action_stopped()
                    self._pending = 'advance'
                    self.state = self.IDLE
                    self._check_parked_runs()
                return
        # Item.RottweilerUse opens by clearing WasPriming (Item.cs:835) — the
        # plain use and the RequireUnprime use leg both come through here
        if self.role == 'Rottweiler':
            it.was_priming = False
        # Item.RottweilerUse's FixingItem dispatch (Item.cs:836-858): a raw-
        # Tricked item that names a fixing tool sends him fetching (neutral or
        # ForceUseFixingItem), and with the right tool in hand the item is
        # fixed and the tool used instead
        if self.role == 'Rottweiler' and w is not None and it.tricked \
                and not it.pc_masked and it.fixing_item is not None:
            if self._fixing_dispatch(it):
                return
            tool = self.level.items.get(it.fixing_item)
            if tool is not None and self.pawn.fixing_item is tool:
                w._fix(it)                     # Item.cs:854-857: Fix(); tool use
                tool.was_priming = False       # the tool's RottweilerUse head (cs:835)
                seq = tool.sequence_for(self.role,
                                        tool.is_tricked(self.level.items),
                                        self.level.items)
                self.state = self.USING
                self.timer = a['duration']
                if seq:
                    self.pawn.anim.play_sequence(list(seq), on_end=self._finish)
                else:
                    self._action_stopped()
                    self._pending = 'advance'
                    self.state = self.IDLE
                    self._check_parked_runs()
                return
        # TrickItem.MotherUse: a tricked ChangeActionsWhenTricked208 item
        # injects both managers' ActionsToAddInGame (TrickItem.cs:1253-1262)
        if self.role == 'Mother' and it.change_actions_208 and it.tricked \
                and self.pawn.world is not None:
            for r in self.pawn.world.routines:
                if r.role in ('Mother', 'Rottweiler'):
                    r.add_in_game_actions()
        tricked = it.is_tricked(self.level.items)
        if pcprofile.is_pc() and tricked and self.role == 'Rottweiler' \
                and 'txt' in (it.pc_approach.get('Rottweiler') or {}):
            # the arrival read the station before RottweilerUse cleared its
            # WasPriming (Item.cs:835): 209's shoes, primed by the put and
            # tricked for the take — the visit's tricked departure
            # (Pawn._pc_arrived, PCApproach `txt`)
            self.pawn._pc_arrived(it)
        # Item.RottweilerUse opens with the raw-Tricked GotTricked mark
        # (Item.cs:836-838) — before any animation concern; the sink/valve
        # chains hang off it — and IgnoreWoodyWhenUse (cs:827-830)
        if self.role == 'Rottweiler':
            if it.ignore_woody_when_use:
                self.pawn.ignore_woody = True
            # TrickItem.RottweilerUse re-opens a closed main valve
            # (TrickItem.cs:570-573)
            if it.name == 'ValveMain' and not it.main_valve_open:
                it.main_valve_open = True
            # TrickItem.KidActions (TrickItem.cs:632-653): the sand
            # sculpture/castle uses play the kid's reaction sets
            self._trick_kid_actions(it)
            if it.tricked and not it.pc_masked:
                it.got_tricked = True
                if w is not None:
                    w.pc_trick_pan_start(self.pawn)      # (the tricked arm's head: the scripts' STOPMSG)
                # UpdatePawnToAffectAnimation (Item.cs:868-882): the affected
                # Olga plays her tricked use alongside; the Mother arms hers
                if it.pawn_to_affect is not None and w is not None:
                    affected = w.pawn_by_pid(it.pawn_to_affect)
                    if affected is not None and affected.role == 'Olga':
                        it.use_olga_tricked_flag = True
                        if it.name != 'SandCastle':
                            oseq = [x for x in it.use_tricked_anim.get('Olga')
                                    or [] if affected.anim.has(x)]

                            def olga_tricked(oseq=oseq, affected=affected):
                                if oseq:
                                    affected.anim.play_sequence(oseq)
                                w.play_tricked_item_anim(it)
                            if pcprofile.is_pc() and it.pc_affect_at:
                                # the PC's part of his that posts her the
                                # behaviour is done first, her own action
                                # the tick after the offer (PCAffectAt:
                                # 201's buffet — his `flirt` from 1804 on
                                # the original, buffet_crash posted in 1806,
                                # her `crash` from 1808)
                                w.call_later(float(it.pc_affect_at), olga_tricked, owner=affected)
                            else:
                                olga_tricked()
                    if affected is not None and pcprofile.is_pc() and pcprofile.SEASON2 \
                            and it.pc_use_secs_tricked:
                        ha = (it.pc_hit_after or {}).get(affected.role)
                        if ha is not None and ha < 0.0:
                            # (her run starts before his flow's end)
                            w.call_later(float(it.pc_use_secs_tricked) + float(ha),
                                         lambda: w._pc_hit_run_early(self.pawn, it, affected), owner=self.pawn)
                    elif affected is not None and affected.role == 'Mother':
                        it.use_mother_tricked_flag = True
        # ChangeHitPawnAnimation207 (TrickItem.cs:1264-1280): the sand castle
        # and shell swap the hit-pawn opener and the wait-in-fear pose
        if self.role == 'Rottweiler' and w is not None:
            self._change_hit_pawn_animation_207(it)
        # the Mother's affected variant (TrickItem.PlayAnimation cs:795-798):
        # her angry-at-the-neighbour set plays first, and the ordinary
        # dispatch below immediately replaces it — kept transient like the
        # original's consecutive PlayAnimationSequence calls
        if self.role == 'Mother' and it.pawn_to_affect is not None \
                and it.use_mother_tricked_flag and it.mother_rott_angry:
            mseq = [x for x in it.mother_rott_angry if self.pawn.anim.has(x)]
            if mseq:
                self.pawn.anim.play_sequence(mseq)
        # the Rake subclass skips its animations outside the compound trick
        # (Rake.cs:3-11): the use goes straight to the stop flow
        if it.kind == 'Rake' and self.role == 'Rottweiler' \
                and not (it.tricked and it.compound_tricked):
            self.state = self.USING
            self.timer = a['duration']
            self._after_use_side_effects(a, it)
            self.log.append((it.name, tricked))
            self._pc_use_tricked = bool(tricked)
            if self.on_use:
                self.on_use(it, tricked)
            plain = it.pc_plain if (pcprofile.is_pc() and pcprofile.SEASON2 and it.tricked) else None
            clip = plain.get('clip') if plain else None
            if clip and self.pawn.anim.has(clip):
                # the laid rake without the weed is no PC trick (combine.xml
                # pond/rake_ground, trick="false"): his walk-by step plays its
                # `use` — the neighbour's `search` — up to the repair
                # (0x10022589's rake_ground branch, PCPlain), which the
                # reaction plays with no SHOUT (World.play_angry); the step
                # times it, no mobile Duration
                self.timer = 0.0
                mobile = self.pawn.anim.sequence_seconds([clip])
                if mobile > 0.0 and plain.get('stand'):
                    self.pawn.anim.time_scale = pcprofile.Paced(mobile / float(plain['stand']))
                self.pawn.anim.play_sequence([clip], on_end=self._finish)
                return
            self._finish()
            return
        # the Drawing subclass cycles its smears (Drawing.cs:44-68)
        if it.kind == 'Drawing' and self.role == 'Rottweiler' and w is not None:
            w.set_active(it, True)
            if it.drawing_done_cleaning:
                it.drawing_done_cleaning = False
                ru = it.use_anim.get('Rottweiler') or []
                if len(ru) > 1:                    # ResetUseAnimation
                    it.use_anim['Rottweiler'] = [ru[1]]
            if it.sprite is not None:
                it.sprite.hidden = False
            w.play_item_anim(it, 'Drawing%d' % it.drawing_current)
            it.drawing_current += 1
            if it.drawing_current >= 4:            # >= Drawing4
                it.drawing_current = 1
                ru = it.use_anim.get('Rottweiler') or []
                it.use_anim['Rottweiler'] = \
                    ['GoldCupClean'] + (ru[:1] if ru else [])
                it.drawing_done_cleaning = True
        seq, item_play = self._pick_use_sequence(it, tricked, w)
        # TrickItem.RottweilerUse's own side arms (TrickItem.cs:566-630)
        if self.role == 'Rottweiler' and w is not None:
            hoda = self.level.items.get(it.hide_object_during_animation) \
                if it.hide_object_during_animation else None
            if hoda is not None:              # cs:574-578
                w.set_object_hidden(hoda, True)
                w.set_tricked_object_hidden(hoda, True)
            dep = self.level.items.get(it.depends_on) \
                if it.depends_on is not None else None
            raw = it.tricked and not it.pc_masked   # (a visit the PC plays untricked)
            if it.hide_during_rott_animation:  # cs:579-593
                if raw or (dep is not None and dep.tricked):
                    if it.tricked_object_go is not None:
                        w.set_tricked_object_hidden(it, True)
                    else:
                        w.set_object_hidden(it, True)
                elif not raw and it.name != 'ChairAssembly':
                    w.set_object_hidden(it, True)
            if it.disable_collider_after_use:  # cs:594-598
                it.clickable = False
                it.can_use = False
            if it.use_at_other_place:          # cs:599-607
                if it.should_return:
                    it.at_home = not it.at_home
                    w.set_active_object_hidden(it, not it.at_home)
                    it.clickable = it.at_home
            elif raw:                          # cs:608-611
                w.check_destroy_when_tricked(it)
            if it.is_tricked(self.level.items):
                if it.force_fuckedup_when_tricked:   # cs:612-619
                    it.idle = it.idle_fucked_up
                    it.use_normal = it.use_fucked_up
                    it.primed_normal = it.primed_fucked_up
                if it.give_bowling_when_tricked:     # cs:620-624
                    self.pawn.has_bowling = True
            if it.remove_bowling:              # cs:625-628
                self.pawn.has_bowling = False
        self.state = self.USING
        self.timer = a['duration']
        if a.get('hide_owner'):
            self.pawn.set_hidden(True)    # HideOwnerDuringUse, cs:213-216
        self._after_use_side_effects(a, it)
        # RoutineActionUse.OnActionStarted's teleport (cs:205-208) and
        # Olga.TryUseItem's x-snap (Olga.cs:146-152)
        if it.teleport_rott_on_use and self.role == 'Rottweiler':
            self.pawn.sprite.x = it.x + it.rott_teleport_offset[0]
            self.pawn.sprite.y = it.y + it.rott_teleport_offset[1]
            self.pawn.pos_snap = True
            # the walk's deferred MoveToItem snap (_walk_on_path's head) would
            # read the teleported x as "passed the target" and put him back
            # on the walk target two frames later; the original holds the
            # teleported stand for the whole use (L201's WaterPuddle: 3.46
            # through both uses, not 3.12 / 4.32)
            self.pawn._item_snap = None
        if it.set_olga_x_on_use and self.role == 'Olga':
            self.pawn.sprite.x = it.x
            self.pawn.pos_snap = True
        self.log.append((it.name, tricked))
        self._pc_use_tricked = bool(tricked)
        if self.on_use:
            self.on_use(it, tricked)
        if pcprofile.is_pc() and self.pawn.world is not None:
            # the stay's case posts the pet its behaviour (109's case 27,
            # `pause`, 0x46b0bd) before the feeding
            self.pawn.world.pc_visit_post(it, 'use')
        pc = self._pc_use_seconds(it)
        if valve_pc and valve_was_open and it.pc_surprise_secs:
            # the reopen visit finds the valve open (Woody's): case 6's other
            # arm, his `surprise` and no switch (0x452e06; armlate: 116.58 ->
            # the fuse's icon 118.75) — the mobile's unprime set at its seconds
            sur = [a for a in (it.rott_unprime_anim or []) if self.pawn.anim.has(a)]
            if sur:
                seq = sur
            pc = float(it.pc_surprise_secs)
        if pc and pcprofile.is_pc() and self.role == 'Rottweiler' and it.rott_surprise \
                and list(seq or []) == [a for a in it.rott_surprise if self.pawn.anim.has(a)] \
                and getattr(it, 'pc_surprise_secs', None):
            # the station's own surprise set in place of its use (109's pig gone: the DependsPigKeys arm
            # of _pick_use_sequence) is the PC class's `surprise` action, not the station's stand —
            # PCSurpriseSeconds (24 ticks at 167.9 in the original's run), where PCUseSeconds is the feed's
            pc = float(it.pc_surprise_secs)
        if pc > 0.0:
            # the stay's actions: his animation is theirs (no neighbour
            # record of objects.xml plays ms1 or ms3 but a zero-time
            # `leave`), their last's next as it ends (PCNextAnim, _finish)
            self.pawn.pc1_pose('action')
        self.pc_icon_at = 0.0
        self.pc_icon_due = None
        self._pc_rush_icon = None
        self._pc_icon_peek = None
        self.pc_bubble_next = None
        self._pc_icon_sched = None
        self._pc_icon_t = 0.0
        self._pc_arm_frame = pcprofile.FRAME
        self._pc_clip_timed = False
        if pcprofile.is_pc() and pcprofile.SEASON2 and self.role == 'Rottweiler' and self.actions \
                and not self._pc_use_tricked:
            # the visit opens the step of the routine's next station
            # (PCScenePre), whose trick is in the scene: the step's list is
            # the tricked flow's from its first action — this visit's — and
            # so is its scene (World.pc_scene_pre)
            nxt = self.level.items.get(self.actions[self._next_index(self.index)]['item'] or '')
            w = self.pawn.world
            pre = getattr(nxt, 'pc_scene_pre', None) if nxt is not None else None
            if pre and w is not None and pre[0] == it.name:
                # (the step reads its variant as it runs — so far into this
                # visit: 209's shoes take the coal while he is in the Taj)
                w.pc_scene_pre(self, it, nxt, float(pre[1] or 0.0))
        sched = it.pc_icon_sched[pc_visit_ix(it, len(it.pc_icon_sched), max(it.pc_use_visit, 1) - 1)] \
            if pc and it.pc_icon_sched and not self._pc_use_tricked and not self.pc_zero_visit else None
        if sched:
            # the stay's parts run in steps of other icons, or a bar hides
            # the bubble (fcn.100422a5 at each step's start, fcn.1000e7f2's
            # stay): the icon changes so far into the stay (PCIconAt)
            self._pc_icon_sched = [(float(t), ic) for t, ic in sched]
            self._pc_icon_tick(0.0)
            if pcprofile.is_pc() and pcprofile.SEASON2 and self.role in ('Rottweiler', 'Mother') \
                    and not self._pc_next_here(it):
                # ... and the next station's icon the tick before the stay's
                # end, as after any stay (207's mat: the bar's null icon in
                # 1171, ICON divingboard in 1300, the first move in 1301)
                lead = 1.0 / pcprofile.TICKS_PER_SECOND
                if it.pc_icon_lead and self.role == 'Rottweiler':
                    lead = it.pc_icon_lead[pc_visit_ix(it, len(it.pc_icon_lead), max(it.pc_use_visit, 1) - 1)] or lead
                if 0.0 < lead < pc:
                    self.pc_icon_at = pc - lead
        elif pc and self._pc1_icon_lead(it, pc, ((self._pc_use_tricked or self._pc_stand_tricked)
                                                 and it.kind in TRICK_KINDS) or self.pc_zero_visit):
            # (a container found emptied is its case's other arm and no
            # trick's stand: the next case's ICON as after any stay — 109's
            # key board, the bottle's ICON at 1650, its walk from 1651)
            pass
        elif pc and not self._pc_use_tricked and not self.pc_zero_visit:
            lead = 0.0
            if it.pc_icon_lead and self.role == 'Rottweiler':
                # the next case's ICON comes before the leave its walk job plays
                # (game.exe 0x475ce6: the GOTO pushes the LEAVE after the case's
                # SetIcon): the bubble takes the next station's icon that many
                # seconds before the stay's end (PCIconLead; Season 2's count
                # to the walk's first move: the route's leave and the tick of
                # the step's own run before it)
                lead = it.pc_icon_lead[pc_visit_ix(it, len(it.pc_icon_lead), max(it.pc_use_visit, 1) - 1)]
            if lead <= 0.0 and pcprofile.is_pc() and pcprofile.SEASON2 and self.role in ('Rottweiler', 'Mother') \
                    and not self._pc_next_here(it):
                # Season 2: a level script's step sets its icon on its first run
                # (fcn.100422a5) and starts its GoTo there, whose mover makes its
                # first step the tick after — the bubble takes the next station's
                # icon a tick before the stay's end (a visit with no lead of its
                # own in the station's PCIconLead too: 205's skis put, ICON eel in
                # 646 and the first move in 647). The originals' runs: the
                # icon's change and the first move after it a tick apart on 308
                # of the 13 levels' 349 walks (203: ICON ricetoilet and the goto
                # in 232, the first move in 233), a route's leave between them on
                # the rest (PCIconLead); the Mother's the same (212: ICON whip in
                # 184, her first move in 185). A next station on this one's
                # hotspot has no walk — its GoTo finds him there and returns
                # (fcn.1000e3e0), the icon and the next stay in one tick (212's
                # bench after the cigars: ICON 0 and the goto in 617, the bench's
                # `enter` from 618)
                lead = 1.0 / pcprofile.TICKS_PER_SECOND
            if 0.0 < lead < pc:
                self.pc_icon_at = pc - lead
        if self.pc_zero_visit:
            # the PC plays nothing at this visit (_pc_use_seconds): no pose,
            # no clip — the stand ends at once, StopAction's side effects kept
            seq = None
            item_play = None
        # the item plays its own use pose alongside the pawn's sequence
        # (TrickItem.PlayUseAnimation / PlayTrickedAnimation, cs:947-994)
        if w is not None and item_play is not None:
            item_play()
        # the neighbour's use drags Olga through her set (TrickItem.cs:911-914)
        if self.role == 'Rottweiler' and w is not None \
                and (it.rott_use_olga_seq or it.rott_use_tricked_olga_seq):
            olga = w.pawns.get('Olga')
            if olga is not None:
                oseq = it.rott_use_tricked_olga_seq if it.tricked \
                    else it.rott_use_olga_seq
                oseq = [x for x in oseq if olga.anim.has(x)]
                if oseq:
                    olga.anim.play_sequence(oseq)
        ft = self._pc_trick_item(it)
        fire_at = self._pc_fire_at(ft, it)
        if pc and pcprofile.is_pc() and not pcprofile.SEASON2 and not self.pawn.nfh2 \
                and self.role == 'Rottweiler' and self._pc_use_tricked and ft is not None and w is not None \
                and ft.pc_shout_skip and ft.angry_without_animations \
                and ft.kind in TRICK_KINDS and ft.cause_rush_to_toilet(self.level.items) \
                and not ft.pc_fired and pc > 1.0 / pcprofile.TICKS_PER_SECOND:
            # a tricked stand whose step shouts nothing and sends him to the
            # toilet (102's laxative beer, flags 3: the fire inside the
            # stand, the LEAVE, `spit`, then the class's rush case — ICON
            # toilet at 1432, the run's first move at 1433; 105's cheese:
            # the fire as `sniff` ends, the step's two ticks, the flower's
            # message, ICON toilet in that tick): the rush's icon in the last
            # tick before the run — the stand's, or the fire step's own
            # and the case's instants after it (_s1_fire_stands, PCCaseTail)
            rush_it = self.level.items.get(self.pawn.toilet_action.get('item')) \
                if self.pawn.toilet_action.get('item') else None
            if rush_it is not None:
                early = fire_at is not None and ft.pc_fire_lead
                pays = w._would_pay(ft) > 0
                after = (0 if early else pcprofile.S1_FIRE_LEAD_TICKS) \
                    + (pcprofile.S1_FIRE_STOP_TICKS if (pays or early) and not ft.pc_stop_skip else 0) \
                    + (ft.pc_case_tail or 0)
                self._pc_rush_icon = rush_it.bubble_icon_active or rush_it.bubble_icon
                self.pc_icon_due = w.time + pc + (after - 1) / pcprofile.TICKS_PER_SECOND
        elif pc and pcprofile.is_pc() and not pcprofile.SEASON2 and not self.pawn.nfh2 \
                and self.role == 'Rottweiler' and self._pc_use_tricked and ft is not None and w is not None \
                and ft.pc_shout_skip and not ft.reuse_after_fix and ft.fixing_item is None \
                and not ft.pc_fix_secs and not ft.pc_after_shout and not ft.pc_react_tail and not ft.pc_redo_secs \
                and not ft.pc_fired and pc > 1.0 / pcprofile.TICKS_PER_SECOND:
            # a tricked stand whose step shouts nothing and has nothing after
            # it: the next case's ICON in the last tick of the stand — or of
            # the fire step's own ticks and the case's instants after it
            # (106's tub and towel: ICON towel at 3248, a tick before the
            # tub's stand ends; ICON photo_album at 3322, the LEAVE from 3323)
            early = fire_at is not None and ft.pc_fire_lead
            pays = w._would_pay(ft) > 0
            after = (0 if early else pcprofile.S1_FIRE_LEAD_TICKS) \
                + (pcprofile.S1_FIRE_STOP_TICKS if (pays or early) and not ft.pc_stop_skip else 0) \
                + (ft.pc_case_tail or 0)
            self._pc_icon_peek = it
            self.pc_icon_due = w.time + pc + (after - 1) / pcprofile.TICKS_PER_SECOND
        if pcprofile.is_pc() and self.role == 'Rottweiler' and it is not None \
                and fire_at is not None \
                and it.is_tricked(self.level.items) and not ft.pc_fired:
            # the PC step fires this far into the tricked stand when its own
            # clip or more actions follow the fire (PCFireAt: the tub's hair
            # after the shower clip, the dirty microwave on arrival at 0 and
            # the cooking after it — docs/PC_ROUTINES.md "The fire's tail");
            # the playing trick fires, the one the angry pays (_pc_trick_item)
            if fire_at > 0.0:
                self.pc_fire_at = fire_at
                self.pc_fire_item = ft
                self._pc_fire_frame = pcprofile.FRAME
            elif w is not None:
                w.s1_fire(self.pawn, ft)
        if pcprofile.is_pc() and pcprofile.SEASON2 and self.role == 'Rottweiler' \
                and it is not None and it.is_tricked(self.level.items):
            self._pc_s2_arm(it, seq)
        if os.environ.get('NFH_ROUTINE_LOG'):
            print('routine %s t=%.1f use sequence item=%s seq=%s pc=%s mobile=%.2f' % (
                self.role, getattr(self.pawn.world, 'time', 0.0), it.name, list(seq or []), pc,
                self.pawn.anim.sequence_seconds(seq) if seq else 0.0), file=sys.stderr)
        if seq:
            if pc:
                # the PC station lasts its DoActions' ticks (levels/pc overlays,
                # PCUseSeconds): the mobile clips play at the pace that lasts them
                mobile = self.pawn.anim.sequence_seconds(seq)
                if mobile > 0.0:
                    self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
            elif pcprofile.is_pc():
                self._pc_clip_use(it)
                self._pc_clip_timed = bool(self.pawn.anim.clip_pace)
            if pcprofile.is_pc() and it.pc_credit_in_clip and it.is_tricked(self.level.items):
                # the record pays so far into the clip that plays its PC
                # action (PCCreditInClip: fcn.1000140b on the tick its `time`
                # equals the action's count, the clip at the action's pace)
                clip = next((c for c in it.pc_credit_in_clip if c in seq), None)
                if clip is not None:
                    self._pc_credit = {'clip': clip, 'seen': False,
                                       'at': float(it.pc_credit_in_clip[clip]), 't': 0.0}
            linked = self.level.items.get(it.linked_item_trick) if it.linked_item_trick else None
            if pcprofile.is_pc() and it.pc_linked_credit_in_clip and it.is_tricked(self.level.items) \
                    and linked is not None and linked.tricked and it.tricked and it.use_tricked_linked:
                # the linked trick's own record so far into the clip of the
                # linked variant's action that carries it (PCLinkedCreditInClip:
                # 210's pole, electrify on the chair's `electrify` tick 0), the
                # pair's completion booked with it (pc_s2_linked_credit)
                clip = next((c for c in it.pc_linked_credit_in_clip if c in seq), None)
                if clip is not None:
                    it.pc_linked_due = True
                    self._pc_credit_linked = {'clip': clip, 'seen': False,
                                              'at': float(it.pc_linked_credit_in_clip[clip]), 't': 0.0}
            self.pawn.anim.play_sequence(list(seq), on_end=self._finish)
        elif pc:
            # a station the remaster only walks by is an action on the PC (the
            # shout at the window, the yoga): the stand holds for its ticks,
            # then the empty sequence's own end (_finish, with StopAction's
            # side effects) runs from the tick — an urgent or a surprise
            # meanwhile drops the hold
            self.pc_hold = pc
        else:
            # an empty sequence completes at once, and the angry postpone
            # still rides StopAction (OnUseAnimationsCompleted ->
            # StopAction(canPostponeStop: true)) — the invisible valves
            # of Level113 depend on this
            self._finish()

    def _pick_use_sequence(self, it, tricked, w):
        """the use-animation dispatch, branch for branch: the Rottweiler
        runs TrickItem.PlayAnimation (TrickItem.cs:791-916) over the base
        Item.PlayAnimation (Item.cs:894-905); the Mother runs
        PlayMotherAnimation with the DeckChair alternation (Item.cs:1117-1137);
        Olga runs PlayOlgaAnimation with its name-hacks (Item.cs:1144-1167)
        and the TrickItem override's item-side plays (cs:964-975). Returns
        the pawn's sequence and a callable that plays the item's own pose."""
        items = self.level.items
        linked = items.get(it.linked_item_trick) if it.linked_item_trick else None
        dep = items.get(it.depends_on) if it.depends_on is not None else None
        item_play = None
        if self.role == 'Mother':
            # PlayMotherAnimation (Item.cs:1117-1137); the Get* methods stamp
            # CurrentAnimationSequence (Item.cs:907-940)
            if not it.tricked:
                if it.is_mother_second_use and it.execute_once_mother \
                        and it.name == 'DeckChair':
                    it.current_sequence = 'MotherSecondUse'
                    return list(it.mother_second_use), None
                it.execute_once_mother = True
                it.current_sequence = 'MotherUse'
                return list(it.use_anim.get('Mother') or []), None
            it.execute_once_mother = False
            it.current_sequence = 'MotherUseTricked'
            return list(it.use_tricked_anim.get('Mother') or []), None
        if self.role == 'Olga':
            # PlayOlgaAnimation (Item.cs:1144-1167): the tricked name-hacks
            # and flags all resolve to the tricked set; the TrickItem
            # override adds the item-side pose (TrickItem.cs:964-975)
            olga_tricked = it.is_tricked(items) and (
                it.name in ('OlgaStandStill', 'MechanicalBull', 'PullKart')
                or it.use_olga_tricked_flag or it.use_olga_tricked_anim_flag)
            if it.kind in TRICK_KINDS:
                if it.tricked:
                    item_play = lambda: w.play_tricked_item_anim(it, self.pawn)
                else:
                    # the non-tricked use wires Olga.OnItemAnimationSequence-
                    # Ended into the item's UseNormalSequence (TrickItem.cs:
                    # 972): its end stops her current action — the release
                    # of a use whose owner is hidden (Level205/210's mat)
                    item_play = lambda: w.play_use_item_anim(
                        it, on_end=self._olga_item_seq_ended)
            if olga_tricked:
                return list(it.use_tricked_anim.get('Olga') or []), item_play
            return list(it.use_anim.get('Olga') or []), item_play
        # ---- the Rottweiler dispatch ----------------------------------
        if it.kind not in TRICK_KINDS:
            # base Item.PlayAnimation (Item.cs:894-905)
            table = it.use_tricked_anim if it.tricked else it.use_anim
            return list(table.get('Rottweiler') or []), None
        # the Drawing subclass cycles its RottweilerUse set itself
        # (Drawing.cs:44-68) — handled by _drawing_use before this call
        it.current_sequence = 'RottweilerUse'      # the default stamp
        if pcprofile.is_pc() and it.pc_case_handler:
            # the PC case's visit (102's toilet: shit_without_paper and the
            # paper's fire when the holder is empty, shit_with_paper and
            # grabpaper when not — level_sofa 0x470088-0x4703bd; 105's puke);
            # a stuffed bowl's own trick waits for the look handler after
            # the visit (_pc_case_visit_end)
            dep = items.get(it.depends_on) if it.depends_on is not None else None
            if dep is not None and dep.tricked:
                it.current_sequence = 'RottweilerUseTricked'
                return list(it.use_tricked_anim.get('Rottweiler') or []), \
                    (lambda: w.play_tricked_item_anim(it, self.pawn))
            return list(it.use_anim.get('Rottweiler') or []), \
                (lambda: w.play_use_item_anim(it))
        if it.pc_masked:
            # a visit the PC plays untricked (206: the pad's load and Fifi's
            # take while its rabbit waits, the harpoon's take with the pad
            # armed — Level206RoutineBehavior): the plain use
            return list(it.use_anim.get('Rottweiler') or []), \
                (lambda: w.play_use_item_anim(it))
        if linked is not None and linked.tricked and it.tricked \
                and it.use_tricked_linked and it.pc_alone_on:
            # the linked trick alone (PCLinkedAlone): the plain visit's
            # clips with the linked trick's own where the linked set
            # differs from the tricked one — 212's CliffJump, CliffBoatCrash,
            # CliffExitWater for the cliff's `use`, the boat's `crash` and
            # the water's exit
            it.current_sequence = 'RottweilerUseLinkedTricked'
            plain = list(it.use_anim.get('Rottweiler') or [])
            own = list(it.use_tricked_anim.get('Rottweiler') or [])
            both = list(it.use_tricked_linked)
            seq = [both[k] if (k >= len(own) or both[k] != own[k] or k >= len(plain)) else plain[k]
                   for k in range(len(both))]
            return seq, (lambda: w.play_use_item_anim(it))
        if linked is not None and linked.tricked and it.tricked \
                and it.use_tricked_linked:            # cs:804-817
            it.current_sequence = 'RottweilerUseLinkedTricked'
            if it.name == 'SandCastle':               # cs:806-811
                it.rott_use_exit_delta[0] = 0.0
                it.rott_prime_exit_delta = (0.0, it.rott_prime_exit_delta[1])
                it.rott_use_item_exit_delta[0] = 0.0
            self._extra_coin_210(it)                  # cs:812
            self._extra_coin_206(it)                  # cs:813
            self._change_animation_210(it)            # cs:814
            self._depends_nfh2(it, linked)            # cs:816
            return list(it.use_tricked_linked), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.play_custom_tricked and it.tricked:     # cs:818-823
            return list(it.rott_custom_tricked), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.compound and it.compound_tricked and it.tricked:   # cs:824-830
            self._extra_coin_compound(it)
            return list(it.rott_compound_use_tricked), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.fucked_up and it.should_play_rott_fuckedup:        # cs:831-836
            return list(it.rott_use_fuckedup), \
                (lambda: w.play_item_anim(it, it.use_fucked_up))
        if it.depends_pig_keys and w is not None:     # cs:837-842
            keys = items.get(it.pig_keys)
            milk = items.get(it.pig_milk)
            if keys is not None and keys.primed and keys.tricked and \
                    (milk is None or not milk.tricked):
                return list(it.rott_surprise), \
                    (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.tricked and not it.use_at_other_place and not it.neutral:
            if it.name == 'SandCastle':               # cs:843-856
                it.rott_use_exit_delta[0] = -0.9
                it.rott_use_item_exit_delta[0] = 0.4
            self._toilet_211(it)                      # cs:850
            self._fish_plant(it)                      # cs:851
            self._depends_nfh2(it, linked)            # cs:855
            it.current_sequence = 'RottweilerUseTricked'
            return list(it.use_tricked_anim.get('Rottweiler') or []), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))
        shade = shez = None
        if it.depends_on_shade_tricked:               # cs:799-803
            shade = next((i for i in items.values()
                          if i.name == 'SunShade'), None)
            shez = next((i for i in items.values()
                         if i.name == 'Shezlong'), None)
        if dep is not None and dep.tricked and dep.got_tricked \
                and (not it.use_depends_on_when_tricked or it.tricked) \
                and not it.depends_on_shade_tricked:  # cs:857-862
            return list(dep.use_tricked_anim.get('Rottweiler') or []), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.use_depends_on_when_tricked and it.tricked \
                and not it.depends_on_shade_tricked and dep is not None:
            return list(dep.use_anim.get('Rottweiler') or []), \
                (lambda: w.play_tricked_item_anim(it, self.pawn))   # cs:863-868
        if it.depends_on_shade_tricked and shade is not None \
                and shade.tricked and dep is not None:
            if not dep.tricked and (shez is None or not shez.tricked):
                return list(dep.use_anim.get('Rottweiler') or []), \
                    (lambda: w.play_tricked_item_anim(it, self.pawn))  # cs:869-874
            if dep.tricked and (shez is None or not shez.tricked):
                dep.got_tricked = True                # cs:875-881
                return list(dep.use_tricked_anim.get('Rottweiler') or []), \
                    (lambda: w.play_tricked_item_anim(it, self.pawn))
        if it.fucked_up:                              # cs:882-887
            return list(it.use_anim.get('Rottweiler') or []), \
                (lambda: w.play_item_anim(it, it.use_fucked_up))
        if it.name == 'SandCastle':                   # cs:888-895
            it.rott_prime_exit_delta = (0.0, it.rott_prime_exit_delta[1])
            it.rott_use_exit_delta[0] = 0.0
            it.rott_use_item_exit_delta[0] = 0.0
        if it.name == 'LaunchPad' and not it.tricked \
                and linked is not None and linked.tricked \
                and not pcprofile.is_pc():                   # cs:896-902
            # (the PC's pad steps never shoot the rubber alone: the shoot
            # step 0x1002d948 plays shootbear with no question; the rubber
            # fires at the harpoon's take, 0x1002dd0a -> 0x1002da29)
            it.harpoon_aux = True
            return list(linked.use_tricked_anim.get('Rottweiler') or []), \
                (lambda: w.play_tricked_item_anim(linked, self.pawn))
        self._depends_nfh2(it, linked)                # cs:905
        return list(it.use_anim.get('Rottweiler') or []), \
            (lambda: w.play_use_item_anim(it))

    def _extra_coin_compound(self, it):
        """Item.ExtraCoinCompound (Item.cs:2398-2409): the Tortilla and the
        carnivorous plant pay a second trick"""
        w = self.pawn.world
        if w is None:
            return
        if pcprofile.is_pc() and it.pc_extra_pays_at is not None:
            return            # booked with its record (World.pc_s2_extra_credit)
        if it.name == 'Tortilla' and it.tricked and it.compound_extra_coin:
            w.game.trick_done(it.trick_score)
        elif it.name == 'PlantCarnivore' and it.tricked \
                and it.plant_carnivore_extra:
            w.game.trick_done(it.trick_score)

    def _extra_coin_206(self, it):
        """Item.ExtraCoin206Calculation (Item.cs:2411-2418)"""
        w = self.pawn.world
        if pcprofile.is_pc() and it.pc_extra_pays_at_linked is not None:
            return            # booked with its record (World.pc_s2_extra_credit)
        linked = self.level.items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        if w is not None and it.name == 'LaunchPad' and it.tricked \
                and linked is not None and linked.tricked:
            w.game.trick_done(it.trick_score)

    def _extra_coin_210(self, it):
        """Item.ExtraCoin210Calculation (Item.cs:2420-2427)"""
        w = self.pawn.world
        linked = self.level.items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        basket = self.level.items.get(it.dog_basket_210) \
            if it.dog_basket_210 else None
        if pcprofile.is_pc() and it.pc_extra_pays_at_linked is not None:
            return            # booked with its record (World.pc_s2_extra_credit)
        if w is not None and it.name == 'DogBasket' and it.tricked \
                and linked is not None and linked.tricked \
                and basket is not None and basket.primed:
            w.game.trick_done(it.trick_score)

    def _change_animation_210(self, it):
        """Item.ChangeAnimation210 (TrickItem.cs:918-929)"""
        basket = self.level.items.get(it.dog_basket_210) \
            if it.dog_basket_210 else None
        if basket is not None and basket.primed and it.use_tricked_linked:
            it.use_tricked_linked = ['RottTickle', 'PoolFallEmpty',
                                     'PoolLeaveEmpty']

    def _depends_nfh2(self, it, linked):
        """TrickItem.DependsOnNFH2Behavior (TrickItem.cs:931-945): the
        NFH2 dependency acts its own use sequence alongside"""
        w = self.pawn.world
        dep = self.level.items.get(it.depends_nfh2) if it.depends_nfh2 else None
        if w is None or dep is None or linked is None:
            return
        p = w.players.get(id(dep.sprite)) if dep.sprite else None
        if p is None:
            return
        if dep.tricked and not linked.tricked:
            seq = [x for x in dep.use_tricked_sequence if p.has(x)]
        elif not dep.tricked and not linked.tricked:
            seq = [x for x in dep.use_normal_sequence if p.has(x)]
        elif dep.tricked and linked.tricked:
            seq = [x for x in dep.use_tricked_sequence if p.has(x)]
        else:
            seq = []
        if seq:
            p.play_sequence(seq)

    def _toilet_211(self, it):
        """Item.Toilet211Behavior (Item.cs:2373-2386): the tricked sweets
        with the tricked linked toilet retarget the toilet run, arm the
        after-toilet angry and pay the extra coin"""
        w = self.pawn.world
        rush = self.level.items.get(it.linked_trick_rush_toilet) \
            if it.linked_trick_rush_toilet else None
        if w is None or not it.tricked or rush is None or not rush.tricked \
                or it.name != 'Sweets':
            return
        if it.linked_trick_rush_toilet_target:
            self.pawn.toilet_action['item'] = it.linked_trick_rush_toilet_target
        olga = w.pawns.get('Olga')
        if olga is not None:
            spec = self.level.pawns.get('Olga') or {}
            it.pawn_to_affect = spec.get('pid')
        it.play_angry_after_toilet = True
        it.extra_coin_toilet_211 = True    # feeds the NFH2 anger ladder
        if pcprofile.is_pc() and it.pc_toilet_pays_at is not None:
            return            # booked with its record in the wc (World.pc_s2_extra_credit)
        w.game.trick_done(it.trick_score)

    def _fish_plant(self, it):
        """Item.FishPlantBehavior (Item.cs:2388-2396): the tricked bouquet
        strips Olga's next two actions"""
        if it.name != 'Bouquet' or not it.tricked \
                or self.role != 'Rottweiler':
            return
        ort = next((r for r in self.pawn.world.routines
                    if r.role == 'Olga'), None) if self.pawn.world else None
        if ort is not None and len(ort.actions) > 2:
            del ort.actions[1]
            del ort.actions[1]
            ort.index = max(0, ort.index - 1)

    def _change_hit_pawn_animation_207(self, it):
        """TrickItem.ChangeHitPawnAnimation207 (TrickItem.cs:1264-1280)"""
        w = self.pawn.world
        olga = w.pawns.get('Olga')
        rott = w.pawns.get('Rottweiler')
        linked = self.level.items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        if it.name == 'SandCastle':
            if olga is not None and olga.hit_pawn_action.get('sequence'):
                olga.hit_pawn_action['sequence'][0] = 'SandCastleLiftOlga'
            if rott is not None:
                rott.wait_in_fear_anim = 'SandCastleFallOneFrame'
        elif olga is not None and it.name == 'Shell':
            if olga.hit_pawn_action.get('sequence'):
                olga.hit_pawn_action['sequence'][0] = 'HitPawn'
            if rott is not None:
                rott.wait_in_fear_anim = 'WaitInFear'
        elif it.name == 'PoolBoard' and linked is not None and linked.tricked:
            if rott is not None:
                rott.wait_in_fear_anim = 'WaitInFear'

    def _after_use_side_effects(self, a, it):
        """RoutineActionUse.OnActionStarted's side-effect run
        (RoutineActionUse.cs:201-307), in source order: the toilet flag, the
        tricked hide-after, the during-use hides and activations, the layer
        swap, then the prime/trick-after-use tail and the Bed mark."""
        w = self.pawn.world
        if w is None:
            return
        items = self.level.items
        if a.get('is_toilet') and self.role == 'Rottweiler':
            self.pawn.is_using_toilet = True           # cs:201-204
        if it.is_tricked(items) and a.get('go_hide_after_use_tricked'):
            tgt = items.get(a['go_hide_after_use_tricked'])
            if tgt is not None:                        # cs:209-212
                w.set_active_object_hidden(tgt, True)
        if a.get('hide_object'):                       # cs:217-220
            w.set_active_object_hidden(it, True)
        if a.get('hide_object_tricked') and it.tricked:  # cs:221-224
            w.set_active_object_hidden(it, True)
        if a.get('hide_object_tricked_delayed'):       # cs:225-228
            tgt = items.get(a['hide_object_tricked_delayed'])
            if tgt is not None:
                w.call_later(a.get('hide_object_tricked_delay') or 0.0,
                             lambda t=tgt: w.set_active_object_hidden(t, True), owner=self.pawn)
        if a.get('hide_child'):                        # cs:229-232
            w.set_child_renderers_hidden(it, True)
        if a.get('object_to_hide'):                    # cs:233-236
            tgt = items.get(a['object_to_hide'])
            if tgt is not None:
                w.set_active_object_hidden(tgt, True)
        if a.get('object_to_hide_tricked') and it.is_tricked(items):
            tgt = items.get(a['object_to_hide_tricked'])
            if tgt is not None:                        # cs:237-240
                w.set_active_object_hidden(tgt, True)
        if a.get('object_to_activate'):                # cs:241-244
            tgt = items.get(a['object_to_activate'])
            if tgt is not None:
                w.set_active(tgt, True)
        if a.get('pawn_to_hide'):                      # cs:245-248
            p = w.pawn_by_pid(a['pawn_to_hide'])
            if p is not None:
                p.set_hidden(True)
        linked = items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        if a.get('change_layer_linked') and it.tricked \
                and linked is not None and linked.tricked:
            from scene import GUI_DEPTH                # cs:249-261
            depth = GUI_DEPTH.get(a.get('layer_to_change'))
            tgt = items.get(a.get('item_to_change_layer')) \
                if a.get('item_to_change_layer') else None
            if tgt is not None and tgt.sprite is not None and depth:
                a['_layer_aux'] = tgt.sprite.depth
                tgt.sprite.depth = depth
            p = w.pawn_by_pid(a.get('pawn_to_change_layer')) \
                if a.get('pawn_to_change_layer') else None
            if p is not None and depth:
                a['_layer_aux'] = p.sprite.depth
                p.sprite.depth = depth
        tgt = self.level.items.get(a.get('prime_after_use_tricked')) \
            if a.get('prime_after_use_tricked') else None
        if tgt is not None and it.tricked:
            d = a.get('prime_tricked_delay') or 0.0
            if d == 0.0:
                w.set_primed(tgt, not tgt.primed)
            else:
                w.call_later(d, lambda t=tgt: w.set_primed(t, not t.primed), owner=self.pawn)
        tgt = self.level.items.get(a.get('prime_after_use')) \
            if a.get('prime_after_use') else None
        if tgt is not None:
            d = a.get('prime_delay') or 0.0
            if d == 0.0:
                w.set_primed(tgt, not tgt.primed)
            else:
                w.call_later(d, lambda t=tgt: w.set_primed(t, not t.primed), owner=self.pawn)
        tgt = self.level.items.get(a.get('trick_after_use')) \
            if a.get('trick_after_use') else None
        if tgt is not None:
            tgt.tricked = not tgt.tricked  # RoutineActionUse.cs:298-301
        if it.kind in TRICK_KINDS and it.is_bed:
            it.is_rottweiler_sleeping = True   # cs:302-306

    def _pc_alone(self, it):
        """the PC step of this station plays its linked item's trick with
        the station's own not laid (Item.pc_linked_alone): the linked item
        tricked and its record not paid yet, the station plain"""
        if it is None or not it.pc_linked_alone or self.role != 'Rottweiler' \
                or not (pcprofile.is_pc() and pcprofile.SEASON2):
            return False
        lk = self.level.items.get(it.linked_item_trick) if it.linked_item_trick else None
        return lk is not None and lk.tricked and not lk.already_tricked and not it.tricked \
            and not it.pc_masked and not it.fucked_up

    def _pc_alone_start(self, it):
        """the visit that plays the linked trick alone (_pc_alone): carried
        by the mobile's linked flow — the station reads tricked for the
        visit, the keys are the alone arm's (pc_branch_of), its clips the
        plain visit's with the linked trick's own in their places
        (_pick_use_sequence), and only the linked record pays
        (_pc_s2_arm, World._on_trick_done); the reaction's end puts both
        back (World.play_angry: the PC switches the linked object back, the
        station was never tricked)"""
        if not self._pc_alone(it):
            return False
        it.tricked = True
        it.pc_alone_on = True
        return True

    def _tricked_item(self, it):
        """RoutineActionUse.GetTrickedItem"""
        if it.tricked and not it.use_depends_on_when_tricked:
            return it
        if it.depends_on is not None:
            dep = self.level.items.get(it.depends_on)
            if dep is not None and dep.tricked:
                if dep.force_fix_original:
                    return it
                return dep
        return None

    def abandon_urgent(self):
        """a running urgent template dropped by a script's restart of the
        routine (ActionManager.StartAction stops the Active urgent for the
        routine action it starts, cs:157-160; the SurpriseNear the skates
        ride began never reaches its own StopUrgentAction): the urgent
        fields clear so the next surprise stashes its own OriginalAction
        — without this the marbles' surprise after the skates inherited
        the mixer and sent him back to it, past the expander (Level112)"""
        self._urgent_action = None
        self.urgent_item = None
        self._urgent_handler = None
        self._original_action = None
        self._urgent_stack = []
        self.pawn.in_urgent = False

    def unfreeze(self, start_next=True, advance=False, idx_after=0):
        """ActionManager.Unfreeze (ActionManager.cs:797-812): drop the
        freeze, re-anchor at 0 when the caller says ...AfterForceAdvance
        is 1, optionally advance, then StartNextAction"""
        self.frozen = False
        if idx_after == 1:
            self.index = 0
        if advance:
            self._advance()
        if start_next:
            self._pending = 'first'      # StartNextAction on this index

    def remove_action_by_index(self, index):
        """ActionManager.RemoveActionByIndex (ActionManager.cs:844-850)"""
        if 0 <= index < len(self.actions):
            del self.actions[index]

    def add_in_game_actions(self, index=None):
        """ActionManager.AddInGameActions (ActionManager.cs:814-842): insert
        the serialized extras after the active action (or at the index)."""
        if not self.actions_to_add:
            return
        at = (self.index % len(self.actions)) + 1 if index is None else index
        for k, a in enumerate(self.actions_to_add):
            self.actions.insert(at + k, a)

    def _pc_next_tricked(self, name):
        """the PC level class's case after a tricked one (PCNextTricked): the
        routine goes on with the named item's action — 108's dead flower
        jumps to the coffee's case 3 (case 16's tricked branch:
        fcn.0045c600(ebx, 16, 15) at 0x45e2c4-0x45e33b, ebx = 3 at
        0x45cb2a), past the can's return in case 17, where the mobile goes
        on to the deck chair. The can he still holds goes back after that
        coffee: its case 5 asks for the can in the scene and, not finding
        it, goes on with case 7 — ICON foldingchair, the GOTO to bal/ewer
        (0x45d7cb-0x45d7fc) — and case 8's take_low (fcn.0045c950 from
        0x45d830) before the chair's case 9; the original's run past the
        plant (armshade) has the take_low at 300.5 between two chair icons,
        281.75 and 301.42, and none on the lap after. That is the round the
        mobile parks the can for as action 1, between the coffee and the
        chair (RemoveActionByItem, ActionManager.cs:781-789): it stays"""
        items = self.level.items
        for i, a in enumerate(self.actions):
            it = items.get(a['item']) if a['item'] else None
            if it is not None and it.name == name:
                self.index = (i - 1) % len(self.actions)     # the advance lands on it
                return

    def remove_actions_by_item(self, item_pid):
        """ActionManager.RemoveActionByItem (ActionManager.cs:748-790):
        rebuild the list and re-anchor the index the way the original does
        inside its loop, with the Plant and WateringCan arms."""
        if not self.actions:
            return
        removed = self.level.items.get(item_pid)
        if removed is not None and removed.name == 'Plant':
            removed.tricked = True        # ActionManager.cs:752-755
        cans = []
        if not self.remove_watering_can or self.remove_now:
            cur = self.index % len(self.actions)
            kept = []
            anchor = None
            for i, a in enumerate(self.actions):
                a_it = self.level.items.get(a['item']) if a['item'] else None
                if a_it is not None and a_it.name == 'WateringCan':
                    cans.append(a)
                if a['item'] != item_pid:
                    kept.append(a)
                if i == cur:
                    anchor = len(kept) - 1
            if kept:
                self.actions = kept
                if anchor is not None:
                    self.index = anchor   # the pending advance lands next
            if self.remove_now:           # ActionManager.cs:775-779
                self.index = 1
                self.remove_now = False
        if removed is not None and removed.name == 'WateringCan' \
                and not self.remove_watering_can and cans and \
                len(self.actions) >= 2:
            # the can's first removal parks it as action 1 for one more round
            # (ActionManager.cs:781-789)
            self.actions = [self.actions[0], cans[0], self.actions[1]]
            self.remove_watering_can = True

    def _stop_side_effects(self, a, it):
        """RoutineActionUse.StopAction's side-effect run (cs:386-535): the
        unlocks, the exit deltas with their one-shot aux flags, the unhides,
        the Bed clear, the after-use hide/show and the layer restore. The
        original runs this on BOTH stop calls of a tricked use."""
        w = self.pawn.world
        if w is None or a is None:
            return
        items = self.level.items
        # the unlocks and the tutorial's alternate switch run for EVERY
        # action, a MoveOnly one included — only the tricked unlocks sit
        # behind `Item != null` (RoutineActionUse.cs:390-407); Intro103's
        # dog walk is a MoveOnly step whose ItemsToUnlock opens the Drawer
        for pid in a.get('doors_to_unlock') or ():     # cs:390-393
            d = self.level.door_by_pid(pid)
            if d is not None:
                w.unlock_door(d)
        for pid in a.get('items_to_unlock') or ():     # cs:394-397
            tgt = items.get(pid)
            if tgt is not None:
                tgt.locked = False
        if it is not None and it.tricked:              # cs:398-404
            for pid in a.get('items_to_unlock_tricked') or ():
                tgt = items.get(pid)
                if tgt is not None:
                    tgt.locked = False
        if w.level_script is not None:
            # the tutorial's alternate-description switch
            # (RoutineActionUse.cs:405-407)
            w.level_script.on_rottweiler_action()
        if a.get('move_only') or it is None:
            # everything below reads the action's Item (cs:415-535)
            return
        dont_on_owner = it.dont_use_on is not None and \
            w.pawn_by_pid(it.dont_use_on) is self.pawn
        dx, dy = it.rott_use_item_exit_delta
        if (dx > 0 or dy > 0) and not it.exit_delta_aux and it.tricked:
            if not dont_on_owner:                      # cs:428-440
                self.pawn.sprite.x += dx
                self.pawn.sprite.y += dy
                self.pawn.pos_snap = True
                it.exit_delta_aux = True
        else:
            it.exit_delta_aux = False                  # cs:441-444
        dx, dy = it.rott_use_not_tricked_exit_delta
        if (dx > 0 or dy > 0) and not it.exit_delta_not_tricked_aux \
                and not it.tricked and \
                (not it.already_tricked or it.still_use_not_tricked_delta):
            if not dont_on_owner:                      # cs:445-453
                self.pawn.sprite.x += dx
                self.pawn.sprite.y += dy
                self.pawn.pos_snap = True
                it.exit_delta_not_tricked_aux = True
        else:
            it.exit_delta_not_tricked_aux = False      # cs:454-457
        # the plain exit delta, prime-vs-use by WasPriming (cs:458-480);
        # DontUseOn skips the owner it names
        delta = it.rott_prime_exit_delta if it.was_priming \
            else it.rott_use_exit_delta
        if not dont_on_owner:
            self.pawn.sprite.x += delta[0]
            self.pawn.sprite.y += delta[1]
            self.pawn.pos_snap = True
        if a.get('hide_object'):                       # cs:485-488
            w.set_active_object_hidden(it, False)
        if a.get('hide_object_tricked') and it.tricked:  # cs:489-492
            w.set_active_object_hidden(it, False)
        if a.get('hide_child'):                        # cs:493-496
            w.set_child_renderers_hidden(it, False)
        if a.get('object_to_hide'):                    # cs:497-500
            tgt = items.get(a['object_to_hide'])
            if tgt is not None:
                w.set_active_object_hidden(tgt, False)
        if a.get('object_to_hide_tricked'):            # cs:501-504
            tgt = items.get(a['object_to_hide_tricked'])
            if tgt is not None:
                w.set_active_object_hidden(tgt, False)
        if a.get('object_to_activate'):                # cs:505-508
            tgt = items.get(a['object_to_activate'])
            if tgt is not None:
                w.set_active(tgt, False)
        if a.get('pawn_to_hide'):                      # cs:509-512
            p = w.pawn_by_pid(a['pawn_to_hide'])
            if p is not None:
                p.set_hidden(False)
        if it.kind in TRICK_KINDS and it.is_bed:       # cs:513-516
            it.is_rottweiler_sleeping = False
        if a.get('go_hide_after_use'):                 # cs:517-520
            tgt = items.get(a['go_hide_after_use'])
            if tgt is not None:
                w.set_active_object_hidden(tgt, True)
        linked = items.get(it.linked_item_trick) \
            if it.linked_item_trick else None
        if a.get('change_layer_linked') and it.tricked \
                and linked is not None and linked.tricked \
                and a.get('_layer_aux') is not None:   # cs:521-531
            tgt = items.get(a.get('item_to_change_layer')) \
                if a.get('item_to_change_layer') else None
            if tgt is not None and tgt.sprite is not None:
                tgt.sprite.depth = a['_layer_aux']
            p = w.pawn_by_pid(a.get('pawn_to_change_layer')) \
                if a.get('pawn_to_change_layer') else None
            if p is not None:
                p.sprite.depth = a['_layer_aux']
        if a.get('go_show_after_use'):                 # cs:532-535
            tgt = items.get(a['go_show_after_use'])
            if tgt is not None:
                w.set_active_object_hidden(tgt, False)

    def _pc_trick_item(self, it):
        """the item whose PC trick a tricked station plays: the one its angry
        pays, RoutineActionUse.GetTrickedItem (_tricked_item). A station
        tricked through its DependsOn plays the dependency's trick — 113's
        chair kit the pain book's (lir/stoolkit_pain), 109's chili the chips'
        (kit/cookiebox_hot), 102's sofa the laxative beer's — with that
        trick's stand, fire and pay, as game.exe's level class runs that
        trick's own case (tools/pcref/pc_reactions.py maps every PC trick
        onto the item that pays it); the host's values are its own trick's"""
        if it is None or not it.is_tricked(self.level.items):
            return it
        if pcprofile.is_pc() and it.pc_case_handler:
            # a PC case visit plays its dependency's trick (102's toilet
            # paper, FIRE5 after shit_without_paper, 0x4703a1); the object's
            # own is the look handler's after it (_pc_case_visit_end)
            dep = self.level.items.get(it.depends_on) if it.depends_on is not None else None
            return dep if dep is not None and dep.tricked else it
        return self._tricked_item(it) or it

    def _pc_compound(self, it):
        """the visit plays the compound-tricked use (RottweilerCompoundUse-
        Tricked, the use selection's cs:824-830 arm) under the profile"""
        return pcprofile.is_pc() and it is not None and it.compound \
            and it.compound_tricked and it.tricked

    def _pc_fire_at(self, ft, it):
        """the second of the tricked stand at which the PC step fires
        (PCFireAt), the compound arm's own (PCFireAtCompound) at a
        compound-tricked visit (_pc_compound: 114's gun with the cork,
        shoot_loaded_plugged before its OBJ2); None: no fire inside the stand"""
        v = getattr(ft, 'pc_fire_at_compound', None) if self._pc_compound(it) else None
        if v is None:
            v = getattr(ft, 'pc_fire_at', None)
        # (a redo's stand starts its cut later: _pc_use_seconds, PCRedoCut)
        return None if v is None else max(float(v) - self._pc_redo_cut, 0.0)

    def _pc_clip_end(self):
        """the per-clip timing, the hold and the credit watch end with the use"""
        p = self.pawn
        dep = getattr(p, '_pc_depart', None)
        if dep is not None and dep[4] is self.item:
            # the use's clips may have moved the pawn (213's picnic boat: its
            # enter and leave carry him in and out) while the PC actor is at
            # the hotspot or where the actions' translations put him (`txt`,
            # the water's `neighbor_out` 200 px on): the record stays his
            # departure, re-stamped where the pawn stands as the use ends —
            # and a trick that landed during the visit takes the tricked
            # move (213's termites as he steps aboard)
            pcx, px = dep[0], dep[1]
            late = dep[5] if len(dep) > 5 else None
            if late is not None and self.item.is_tricked(self.level.items):
                pcx, px = late[0], late[1] if late[1] is not None else px
            # (the stand the visit leaves him in stays the untricked visit's)
            ms = dep[6] if len(dep) > 6 and not self.item.is_tricked(self.level.items) else None
            p._pc_depart = (pcx, px, p.sprite.x, p.sprite.y, dep[4], None, ms)
        if dep is not None and dep[4] is self.item:
            if os.environ.get('NFH_DEPART_LOG'):
                print('DEPART t=%.2f restamp %s at (%.3f, %.3f) pc (%s, %s)' % (getattr(p.world, 'time', -1), self.item.name, p.sprite.x, p.sprite.y, pcx, px), flush=True)
        p.anim.clip_pace = None
        self.pawn.anim.skip_clip = False
        self._pc_credit = None
        self._pc_credit_linked = None
        self._pc_scene_defer = None
        if self._pc_wait is not None:
            self._pc_wait = None
            self.pawn.anim.hold_clip = None

    def _pc_clip_use(self, it):
        """a use the profile times per clip: its clips at their PC seconds
        (PCClipSeconds for the neighbour's station, PCClipSecondsRole for
        another role's), and a clip held until another role has used an item
        (PCWaitFor — 202's swim step waits at the shore until the `sub`
        Olga's Submarine use switches into the sea, GameLogic 0x100224a8-
        0x10022563, then the kid's dive and run ashore, 0x10022046)"""
        if it is None or not pcprofile.rule('durations'):
            return
        table = it.pc_clip_secs if self.role == 'Rottweiler' \
            else it.pc_clip_secs_role.get(self.role)
        if table and self.role == 'Rottweiler' and self._pc_use_tricked and it.pc_clip_secs_tricked:
            table = dict(table, **it.pc_clip_secs_tricked)
        self.pawn.anim.clip_pace = dict(table) if table else None
        wf = it.pc_wait_for if self.role == 'Rottweiler' \
            else it.pc_wait_for_role.get(self.role)
        if wf and self._pc_wait_spent != self.index:
            # (a use resumed after an interruption — 214's Olga back at the
            # bouquet after her fight — does not wait again for the event
            # that released it)
            self._pc_wait = dict(wf, released=None)
            self.pawn.anim.hold_clip = wf['clip']

    def _pc_wait_tick(self, dt):
        """the held clip's release (PCWaitFor): once the awaited role has used
        the awaited item (its pc_put mark, consumed here — the one sub in the
        sea), or begun to (`at` start: its pc_began mark — 210's call and his
        arrival at her chair), the clip plays on for the `then` seconds, then
        the sequence goes on"""
        wt = self._pc_wait
        if wt['released'] is None and wt.get('at') == 'inside':
            # released while the awaited role is at its use of the item with
            # her flag 4 clear (214's pistol: the step 0x1003aa93 polls the
            # Mother placed on topright_deckchair, her current object, and
            # her flag 4 — her sitting awake, not a mark of a sit gone by:
            # World._pc_flag4_seen_clear)
            w = self.pawn.world
            rt = next((r for r in (w.routines if w is not None else ()) if r.role == wt['role']), None)
            if rt is None or rt.item is None or rt.item.name != wt['item'] \
                    or not w._pc_inside_awake(rt, rt.item, self.pawn):
                return
            wt['released'] = 0.0
        if wt['released'] is None:
            src = next((i for i in self.level.items.values()
                        if i.name == wt['item']), None)
            marks = None if src is None else \
                (src.pc_began if wt.get('at') == 'start' else src.pc_put)
            first = not wt.get('polled')
            wt['polled'] = True
            if marks is not None and wt['role'] in marks:
                marks.discard(wt['role'])
                key = ('began' if wt.get('at') == 'start' else 'put', wt['role'])
                if wt.get('index') is None or src.pc_mark_index.get(key) == wt['index']:
                    # (found at the arrival: the step's own run sees it and
                    # pushes its sequence — no poll's tick before it. 205's
                    # table with Olga there: the arrival in 146, the play
                    # from 147; a tick more where his poll finds her later)
                    wt['released'] = 1.0 / pcprofile.TICKS_PER_SECOND if (first and pcprofile.SEASON2) else 0.0
                    if not first and pcprofile.SEASON2:
                        # (the frames since the mark: a waiter whose tick
                        # runs before the marker's finds it a frame on —
                        # 202's swim a frame a lap behind the original)
                        f0 = src.pc_mark_index.get((key[0] + '_frame', wt['role']))
                        if f0 is not None:
                            wt['released'] = max(pcprofile.FRAME - f0, 0) * pcprofile.FRAME_DT
                            # (for the scene this pass starts, below)
                            self._pc_scene_lag = wt['released'] if self._pc_scene_defer is not None else 0.0
                    # (the scene deferred behind this clip is the list's the
                    # passed poll builds: from the pass, not from the clip's
                    # end `then` later — 202's shark: the dive step's tick,
                    # two before the sea's `enter`)
                    self.pc_scene_poll_passed(True)
                    if 'then_tricked' in wt and key[0] == 'put' \
                            and src.pc_mark_index.get(('put_tricked', wt['role'])):
                        # a tricked use's behaviour sends her on at once
                        # (214's `crash` from the bouquet_manip: no `wait`)
                        wt['then'] = wt['then_tricked']
                # (another visit's mark goes by: 213's controls after his
                # wait for her ride)
            return
        wt['released'] += dt
        if wt['released'] < float(wt['then']) - 1e-9:
            return
        self._pc_wait = None
        self._pc_wait_spent = self.index
        anim = self.pawn.anim
        anim.hold_clip = None
        if anim.anim is not None and anim.anim.name == wt['clip']:
            anim._stop_single()

    def _pc_s2_arm(self, it, seq=None):
        """Season 2: the tricked flow on its stand's clock — a use's
        (`_use`), an alarm run's (`_alarm_use`: 211's cabin phone) and a
        tricked walk-by's (`_on_surprise_near`: 208's tap). The trick's
        record pays on the tick its `time` equals the action's elapsed count
        (fcn.1000140b, the cmp at 0x10001455), this far into the tricked
        stand (PCCreditAt; the linked trick's own, PCCreditAtLinked) — the
        paced stand makes the PC seconds wall seconds"""
        w = self.pawn.world
        self._pc_arm_frame = pcprofile.FRAME
        target = self._tricked_item(it)
        linked = self.level.items.get(it.linked_item_trick) if it.linked_item_trick else None
        both = linked is not None and linked.tricked and it.tricked \
            and bool(it.use_tricked_linked)
        # (a station tricked through its DependsOn pays its dependency's
        # record: 206's pad shooting the rubber bear, the harpoon's)
        cal = pc_branch_key(self.level.items, it, 'PCCreditAtLinked', it.pc_credit_at_linked)
        at = cal if (cal is not None and both) \
            else getattr(self._pc_trick_item(it), 'pc_credit_at', None)
        comp = self._pc_compound(it) and it.pc_credit_at_compound is not None
        if comp:
            # the compound-tricked visit's first record (PCCreditAtCompound)
            at = it.pc_credit_at_compound
        pair = self._pc_pair_played(it)
        if pair is not None and pair.get('credit') is not None:
            at = pair['credit']           # the shared step's rest (PCPair `credit`)
        if it.pc_alone_on and target is not None:
            # (the linked trick alone: no record of the station's own — the
            # linked one's tick below pays and completes, the reaction pays
            # nothing more)
            at = None
            target.pc_credited = True
            target.pc_credit_overflow = False
            target.pc_done_due = True
        if at is not None and target is not None and not target.pc_credited:
            self.pc_credit_timer = float(at)
            self.pc_credit_item = target
        lpa = pc_branch_key(self.level.items, it, 'PCLinkedPaysAt', it.pc_linked_pays_at)
        if both and lpa is not None and target is not None:
            # the linked trick's own record, its own tick of the linked
            # step (fcn.1000140b credits each named record at its `time`:
            # 202's bridge_electrify 22 ticks after bridge_crash)
            target.pc_linked_due = True
            self.pc_credit2_timer = float(lpa)
            self.pc_credit2_item = target
        if both and it.pc_extra_pays_at_linked is not None and it.extra_coin_206 \
                and target is not None:
            # the linked shot's third record at its own tick (206's
            # rubberrabbit, the ExtraCoin206)
            self.pc_credit3_timer = float(it.pc_extra_pays_at_linked)
            self.pc_credit3_item = target
        basket = self.level.items.get(it.dog_basket_210) if it.dog_basket_210 else None
        if both and it.pc_extra_pays_at_linked is not None and it.extra_coin_210 \
                and target is not None and basket is not None and basket.primed:
            # ... and the drained pool's (210's fall_empty, the ExtraCoin210)
            self.pc_credit3_timer = float(it.pc_extra_pays_at_linked)
            self.pc_credit3_item = target
        if comp and it.pc_extra_pays_at is not None and target is not None \
                and (it.compound_extra_coin or it.plant_carnivore_extra):
            # the compound action's second record at its own tick (213's
            # carnivore_bigmanip 4 ticks after carnivore_big, tortilla_tequila
            # 10 after tortilla_sharp): the mobile's extra coin
            self.pc_credit3_timer = float(it.pc_extra_pays_at)
            self.pc_credit3_item = target
        jal = pc_branch_key(self.level.items, it, 'PCJingleAtLinked', it.pc_jingle_at_linked)
        js = jal if (jal is not None and both) \
            else getattr(self._pc_trick_item(it), 'pc_jingle_at', None)
        if comp and it.pc_jingle_at_compound:
            js = it.pc_jingle_at_compound
        if pair is not None and pair.get('credit') is not None:
            js = pair.get('jingles') or []
        if js:
            # the flow's jingle records, each on its own second of the
            # stand (PCJingleAt / PCJingleAtLinked, the credits' clock:
            # fcn.1000140b plays each on its tick, 0x10001528-0x1000153f)
            self.pc_jingles = [float(x) for x in js]
            self._pc_jingle_tick(0.0)
        if w is not None and target is not None:
            # the reaction's scene: the level's flag +0x6e, which holds
            # the completion check (World.pc_scene_start) — from the list
            # the step builds once its poll has passed where the visit opens
            # on the poll's clip (202's WaitSea, the PCWaitFor clip; 207's
            # WaitWatch, a clip its per-clip table leaves untimed): the list
            # and its wrapper come after the poll (0x100224a8's re-runs;
            # 0x100169c5's the Mother in her chair)
            head = seq[0] if seq else None
            poll = head is not None and bool(it.pc_clip_secs) and self.role == 'Rottweiler' \
                and (head not in it.pc_clip_secs or (it.pc_wait_for or {}).get('clip') == head)
            sc = it.pc_scene_clip
            if poll:
                self._pc_scene_defer = (head, it, self._pc_trick_item(it), both)
            elif sc and seq and sc in seq and seq[0] != sc and self.role == 'Rottweiler':
                # ... and from the clip the tricked step's list opens with
                # where the visit plays another step's clips first
                # (PCSceneClip: 202's mat with the crab)
                self._pc_scene_defer = (('at', sc), it, self._pc_trick_item(it), both)
            else:
                w.pc_scene_start(self, it, self._pc_trick_item(it), both)

    def _pc_use_seconds(self, it):
        """the PC station's seconds for this visit of the neighbour's routine under the
        profile (the item's PCUseSeconds, one value or one per visit, cycling); 0 = none"""
        redo = self._pc_redo
        self._pc_redo_cut = 0.0
        self._pc_stand_tricked = False
        v = self._pc_use_seconds0(it)
        cut = getattr(it, 'pc_redo_cut', 0) if it is not None else 0
        if v and cut and redo is it and self.role == 'Rottweiler' and getattr(it, 'pc_redo_secs', None) is None:
            # the redo after the repair is the class's cases after the
            # tricked one: of the station's stand — counted from the tick
            # after its first case's run — the ticks that case passed in
            # are not the redo's (PCRedoCut). 108's deck chair: case 10's
            # pins, the empty case 11 run in the tick the repair's message
            # ends in, case 12's list the tick after — on the original the
            # repair's switch at 1989, `sunbath` called at 1990 and the
            # can's ICON at 2018, a tick sooner than a visit's 30 from here
            self._pc_redo_cut = cut / pcprofile.TICKS_PER_SECOND
            v = max(v - self._pc_redo_cut, 0.0)
        return v

    def _pc_kept_start(self, it):
        """Season 2, a trick the PC plays only once another item is in
        Woody's pockets (PCTrickNeedsTaken: 205's chef — his step, GameLogic
        0x10024929, takes the chef that is in the scene, shop/chef or
        shop/chef_blind, and the chef is blind once his count ends on
        glasses that are gone, 0x10023902): the visit that finds the trick
        laid and that item still in its place plays the station's other arm
        — the seeing chef takes the tube out of the basket, `take_tyre`,
        hides it (Ef82b shop/tube) and cuts the eel as on any visit: no
        SHOUT, no record, the trick gone and the basket free for another
        tube. The arm's seconds stand for the visit's (_pc_use_seconds);
        the original's run with the tube alone: 111 ticks to the next icon"""
        self._pc_kept = None
        spec = getattr(it, 'pc_trick_needs_taken', None) if it is not None else None
        if not spec or not pcprofile.is_pc() or not pcprofile.SEASON2 or self.role != 'Rottweiler' \
                or not it.is_tricked(self.level.items):
            return
        need = next((x for x in self.level.items.values() if x.name == spec.get('item')), None)
        if need is None or need.item_removed or not need.inventory_items:
            return                        # (taken: the trick plays)
        w = self.pawn.world
        if w is not None:
            w._fix(it)                    # Item.Fix: the trick out of the scene, its FixItemTrick with it
        self._pc_kept = float(spec.get('PCUseSeconds') or 0.0)

    def _pc_pair_played(self, it):
        """Season 2: the partner's entry of a step two stations share
        (PCPair) when the partner's trick played in this visit — his use
        just before this one, tricked (203's toilet, 0x10033e20) —, else
        None"""
        if it is None or not it.pc_pair or not pcprofile.is_pc() or not pcprofile.SEASON2 \
                or len(self.log) < 2:
            return None
        prev = self.log[-2]
        return it.pc_pair.get(prev[0]) if prev[1] else None

    def _pc_use_seconds0(self, it):
        self.pc_zero_visit = False
        self._pc_redo_pose = None
        redo, self._pc_redo = self._pc_redo, None
        if it is None or not pcprofile.is_pc() or not pcprofile.rule('durations'):
            return 0.0
        kept, self._pc_kept = self._pc_kept, None
        if kept and self.role == 'Rottweiler':
            # the station's other arm while the item its trick needs is not
            # taken (PCTrickNeedsTaken, _pc_kept_start); the visit's slot
            # passes as its own would
            self._pc_visit_seconds(it)
            return kept
        if redo is it and getattr(it, 'pc_redo_secs', None) is not None and self.role == 'Rottweiler':
            # the mobile's redo of the normal use after the fix (ReuseAfterFix)
            # stands for the PC case's own actions after the repair
            # (PCRedoSeconds); the visit's slot passes as the redo's would
            self._pc_visit_seconds(it)
            self._pc_redo_pose = (it.pc_pose_after or {}).get('PCRedoSeconds')
            # (the redo is the case's play again — its arm by the class's
            # state, pc_branch: 105's piano with or without its angry look)
            return float(pc_branch_key(self.level.items, it, 'PCRedoSeconds', it.pc_redo_secs))
        if self.role == 'Rottweiler' and it.fucked_up and it.pc_use_secs_broken is not None \
                and not pcprofile.SEASON2:
            # the station its trick left broken: the case's arm for it
            # (PCUseSecondsBroken: 107's statue — case 11 finds
            # lir/statue_broken and plays its `sigh` through the DoAction
            # wrapper, 0x458326, 20 ticks at the statue's point, then case
            # 14; the mobile's Cry at the stool for the sculpt's 5.5 s);
            # the visit's slot passes
            self._pc_visit_seconds(it)
            return float(it.pc_use_secs_broken)
        if self.role != 'Rottweiler':
            # another actor's stand at the PC data's `time` (PCUseSecondsRole)
            vals = (getattr(it, 'pc_use_secs_role', None) or {}).get(self.role)
            if not vals:
                return 0.0
            k = it.pc_use_visit_role.get(self.role, 0)
            it.pc_use_visit_role[self.role] = k + 1
            return float(vals[k % len(vals)])
        t = self._pc_trick_item(it)
        if t is not it and t is not None and getattr(t, 'pc_use_secs_tricked', None) is None \
                and getattr(it, 'pc_use_secs_tricked', None) is not None \
                and not pcprofile.SEASON2 and not self.pawn.nfh2:
            # the PC trick is the station's own case — the item tricked its
            # dependency, with no case of its own: the stand is the host's
            # (108's flower: the poison is in the can, the class's case 16
            # plays water_to_death at anc/flower — the original's run: the
            # calls at 2453, the fire at 2484, where the plain watering's
            # 28 ticks put it at 2482)
            t = it
        linked = self.level.items.get(it.linked_item_trick) if it.linked_item_trick else None
        usl = pc_branch_key(self.level.items, it, 'PCUseSecondsLinked',
                            getattr(it, 'pc_use_secs_linked', None))
        if usl is not None and it.tricked \
                and linked is not None and linked.tricked and it.use_tricked_linked:
            # the linked-tricked stand (PCUseSecondsLinked: the use the
            # mobile plays as RottweilerUseLinkedTricked is the script's
            # other step — 201's crash_long by the open rail; a PCWhenPrimed
            # arm's own — 210's basket over the drained pool); its visit slot
            # passes as any
            self._pc_visit_seconds(it)
            return float(usl)
        if getattr(t, 'pc_use_secs_compound', None) is not None and self._pc_compound(it):
            # the compound-tricked stand (PCUseSecondsCompound: the second
            # combination's action — 213's carnivore_bigmanip `use`)
            self._pc_visit_seconds(it)
            return float(t.pc_use_secs_compound)
        if getattr(t, 'pc_use_secs_tricked', None) is not None \
                and (it.is_tricked(self.level.items)
                     or (it.kind == 'SearchItem' and it.tricked)):
            # (a SearchItem's tricked visit is the emptied container's: 109's
            # key board without its pigkey, the case's `surprise` branch)
            # the tricked stand's own seconds (PCUseSecondsTricked: game.exe
            # runs kit/foambottle's make_foampudding, 38 frames, not
            # kit/milkbottle's make_pudding — docs/PC_ROUTINES.md "The
            # stands"); 0 = the PC plays nothing before the fire (104's dirty
            # microwave fires on arrival and cooks after the clean): the
            # mobile's tricked clip runs at its own pace, not the normal stay's.
            # The stand is the playing trick's (_pc_trick_item). It is this
            # visit of the PC station order all the same — the case's other
            # branch, then the chain's next case — so its slot passes
            self._pc_visit_seconds(it)
            self._pc_stand_tricked = True     # (a tricked stand, whatever set the mobile picked: no icon lead)
            it.pc_after_fire = True       # (the station's next visit follows its fire: PCUseSecondsAfterFire)
            if it.pc_visit_reset_on_fire:
                # the class's own count of the station's visits starts again
                # after its trick (PCVisitResetOnFire: 107's painting — the
                # smear's clean leaves bal/picture_empty, and case 18 zeroes
                # its picture counter with the empty easel's switch,
                # 0x458cd2: paint1 again, 51 ticks, then paint2, paint3 and
                # the clean — the original's run past the smear: 235.83,
                # 289.92, 343.92, 397.92)
                it.pc_use_visit = 0
            secs = float(t.pc_use_secs_tricked)
            pair = self._pc_pair_played(it)
            if pair is not None and pair.get('tricked') is not None:
                # the partner's trick played in this visit, his use just
                # before this one: the shared step's rest from there
                # (PCPair `tricked`: 203's rice after the chili paper)
                secs = float(pair['tricked'])
            w0 = self.pawn.world
            if t.pc_fire_lead and not pcprofile.SEASON2 and not self.pawn.nfh2 and w0 is not None \
                    and self._pc_fire_at(t, it) is not None and secs > 1.0 / pcprofile.TICKS_PER_SECOND \
                    and w0._would_pay(t) <= 0:
                # the step's fire scores nothing a second time: it builds no
                # list and pushes its own clip itself (game.exe 0x47c04a-
                # 0x47c06c, the job at +0x18 through fcn.00444d30), a list's
                # first update sooner than the scoring fire whose list holds
                # the clip — one tick of the two the stand carries after its
                # fire (PCFireLead). 102's laxative beer on the original: the
                # LEAVE 14 ticks after the case's calls on the lap it fires,
                # 13 on every lap after, the run to the toilet 80 and 79
                # after the ENTER
                secs -= 1.0 / pcprofile.TICKS_PER_SECOND
            return secs
        br = pc_branch(self.level.items, it)
        if br is not None and br.get('PCUseSeconds') is not None \
                and not isinstance(br['PCUseSeconds'], list):
            # the case's other arm (PCWhenTricked: 107's painting with the
            # dove cut loose paints nonsense); its visit slot passes as any
            # (an arm given per visit is _pc_visit_seconds' own)
            self._pc_visit_seconds(it)
            return float(br['PCUseSeconds'])
        v = self._pc_visit_seconds(it)
        # a visit the PC plays no action at: its value 0 (PCUseSeconds [0.0] —
        # 107's stool, whose ENTER pushes an `enter` the object has no record
        # of: the ACTION step's start, fcn.004772f0, finds none and pushes no job)
        self.pc_zero_visit = bool(it.pc_use_secs) and v == 0.0
        return v

    def _pc1_in_hideout(self, it):
        """the stay at `it` is a GOTOENTER's, his station an object he
        occupies (PCCaseEnter of the visit under way)"""
        v = it.pc_case_enter
        if isinstance(v, list):
            return bool(v[pc_visit_ix(it, len(v), max(it.pc_use_visit, 1) - 1)]) if v else False
        return bool(v)

    def _pc1_stay_pose(self, it):
        """his animation as a Season 1 station's stay ends: the last action's
        next (PCNextAnim, per visit; the case's other arm's, PCWhenTricked;
        the redo's after a repair, PCPoseAfter) — and his place: a station
        he occupies (a GOTOENTER's, PCCaseEnter) puts him back on its
        hotspot with its LEAVE, wherever he entered it from: after the
        piano's repair at the keys (710 / 410) and the play again the
        original has him at 670 / 410, lir/score's hotspot, as the leave
        ends (105: ms2 at 710 at tick 860, ms0 at 670 at 861) — the next
        walk's five ticks more"""
        if pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler' \
                and it.pc_case_enter is not None and self._pc1_in_hideout(it):
            pt = (it.pc_walk or {}).get(self.role)
            z = self.pawn.zone
            r = getattr(z, 'pc_walk_room', None) if z is not None else None
            if pt and not isinstance(pt[0], list) and r is not None and (len(pt) < 3 or pt[2] == r['room']):
                self.pawn.pc1_stand_at((pt[0], pt[1]))
        if self._pc_redo_pose:
            self.pawn.pc1_pose(self._pc_redo_pose)
            self._pc_redo_pose = None
            return
        br = pc_branch(self.level.items, it)
        nx = br.get('PCNextAnim') if br is not None and br.get('PCNextAnim') else it.pc_next_anim
        if isinstance(nx, list):
            nx = nx[pc_visit_ix(it, len(nx), max(it.pc_use_visit, 1) - 1)] if nx else None
        if nx:
            self.pawn.pc1_pose(nx)

    def _pc_visit_seconds(self, it):
        """the item's PCUseSeconds for this visit: one value, or one per
        visit in the PC station order, cycling; 0 = none"""
        if not getattr(it, 'pc_use_secs', None):
            return 0.0
        v = it.pc_use_secs[pc_visit_ix(it, len(it.pc_use_secs))]
        fired = getattr(it, 'pc_use_secs_fired', None)
        if fired and (it.got_tricked or it.already_tricked):
            # the visit's other arm once the item's trick has fired
            # (PCUseSecondsFired: 113's fuse box found with the fuse in)
            fv = fired[pc_visit_ix(it, len(fired))]
            if fv is not None:
                v = fv
        # the case's other arm by another item's state, given per visit
        # (PCWhenFired {item: {PCUseSeconds: [...]}}: 110's barbecue with the
        # carnivore plant dead — the class byte 0x1d sends cases 8 and 9 to
        # case 10's `wait` at the grill, 16 ticks, in the plant's place)
        br = pc_branch(self.level.items, it)
        if br is not None and not isinstance(br.get('PCUseSeconds'), list):
            br = None                     # (a scalar arm is _pc_use_seconds' own)
        if br is not None and br.get('PCPerVisit'):
            pass                          # (an arm each visit's own step reads: PCWhenTaken)
        elif pc_visit_ix(it, len(it.pc_use_secs)) == 0:
            # ... decided as the lap's first visit ends (cases 8 and 9 read
            # the byte as they yield): the plant that dies in this lap had
            # its own visit, the wait is the next lap's
            it.pc_lap_arm = br
        else:
            br = it.pc_lap_arm
        arm = br.get('PCUseSeconds') if br is not None else None
        if isinstance(arm, list) and arm:
            bv = arm[pc_visit_ix(it, len(arm))]
            if bv is not None:
                v = bv
        if it.pc_after_fire:
            # the station's visit after its own fire, once (PCUseSecondsAfter
            # Fire, per visit; the arm's own where another item's state has
            # one): 110's barbecue is `empty` after the fire's repair and
            # case 14 skips its `take` (fcn.0047ac20 at 0x460d98)
            it.pc_after_fire = False
            af = (br.get('PCUseSecondsAfterFire') if br is not None else None) or it.pc_use_secs_after_fire
            if af:
                av = af[pc_visit_ix(it, len(af))]
                if av is not None:
                    v = av
        it.pc_use_visit += 1
        return float(v)

    def _pc_step_tick(self):
        """Season 2, a stay timed per clip (PCClipSeconds) at its end: the
        script's next step runs here — its ICON (fcn.100422a5 on its first
        run), its GoTo pushed — and the GoTo's mover makes its first move
        the tick after: the next station's icon for a tick, then the walk
        (a stay with its PCUseSeconds has that tick in them, the icon a
        tick before its end: _use). A next visit under the icon already up
        is no walk's (209's shoe take after the curtain's leave)"""
        if not (pcprofile.is_pc() and pcprofile.SEASON2 and self.role == 'Rottweiler'
                and self.state == self.USING and self._pc_clip_timed):
            return False
        self._pc_clip_timed = False
        if self._pc_use_tricked or self.pc_bubble_next is not None or self.urgent_item is not None:
            return False
        ic = self._pc_next_icon()
        passing = bool(self.actions) and bool(self._pc_pass_of(self.actions[self._next_index(self.index)]))
        if (ic is None or ic == self._pc_shown_icon()) and not passing:
            return False
        if ic is not None:
            self.pc_bubble_next = ic
        self.pc_shout_icon = None
        self.pawn.anim.time_scale = 1.0
        # (a passing step before the walking one sets the icon a tick
        # sooner: PCIconLead — 202's mat, the rake's step)
        it = self.item
        lead = 0.0
        if it is not None and it.pc_icon_lead:
            lead = it.pc_icon_lead[pc_visit_ix(it, len(it.pc_icon_lead), max(it.pc_use_visit, 1) - 1)]
        self.pc_hold = lead if lead > 0.0 else 1.0 / pcprofile.TICKS_PER_SECOND     # its end is _finish again
        return True

    def _finish(self):
        """RoutineActionUse.StopAction(canPostponeStop: true): the side
        effects run, then a tricked TrickItem does not finish the action —
        the owner plays the angry sequence first (RoutineActionUse.cs:
        541-553). The stop also removes spent actions (cs:415-427)."""
        if self._pc_step_tick():
            return
        self.pawn.anim.time_scale = 1.0
        self._pc_clip_end()
        w = self.pawn.world
        if w is not None and w._pc_scene_use is not None:
            w.pc_scene_use_end(self)          # a scene the stand's end drops
        if w is not None and w._pc_end_hook is not None and self.role == 'Rottweiler' \
                and self.item is not None:
            w.pc_end_after('use', self.item)  # a class's StopMsg after his use (PCEndAfter)
        if self.pawn.pc_bed and self.item is not None and self.item.name == 'AlarmClock':
            self.pawn.pc_bed = False      # the alarm clock's BedOut: the leave
        if pcprofile.is_pc() and self.item is not None and self.state == self.USING \
                and w is not None:
            # the case after the stay posts the pet its behaviour (109's case
            # 28, `resume`, 0x46b468) — the next case, a tick after the
            # stay's list ends
            w.call_later(1.0 / pcprofile.TICKS_PER_SECOND,
                         lambda it=self.item: w.pc_visit_post(it, 'end'), owner=self.pawn)
        if pcprofile.is_pc() and self.item is not None \
                and self.state == self.USING:
            # a held clip elsewhere waits for this role's use of this item
            # (PCWaitFor: Olga's sub in the sea) — marked in the clip
            # already where the item says so (PCPutAtRole, Routine.tick)
            if self._pc_put_done is not self.item:
                self._pc_put_mark(self.item)
            self._pc_put_done = None
        self.pc_hold = 0.0
        self.pc_fire_at = 0.0; self.pc_fire_item = None
        self.pc_credit_timer = 0.0; self.pc_credit_item = None
        self.pc_credit2_timer = 0.0; self.pc_credit2_item = None
        self.pc_credit3_timer = 0.0; self.pc_credit3_item = None
        self.pc_jingles = []
        it = self.item
        a = self.action
        self.timer = 0.0                  # Finished: no timeout can follow
        # the side effects run for EVERY stop — a MoveOnly step's unlocks
        # and the tutorial switch included (RoutineActionUse.cs:386-412)
        self._stop_side_effects(a, it)
        if it is not None:
            if it.should_destroy() and it.is_tricked(self.level.items):
                had = any(x.get('item') == it.pid for x in self.actions)
                self.remove_actions_by_item(it.pid)
                wp = self.pawn.world
                if had and wp is not None and self.actions:
                    # (still a step of the PC's script, one that passes in
                    # a tick from the next lap on: 211's boat gone —
                    # World._pc_pass_mark on the action the advance lands on)
                    wp._pc_pass_mark(self, self._next_index(self.index), it, True)
            dep = self.level.items.get(it.depends_on) \
                if it.depends_on is not None else None
            if dep is not None and dep.should_destroy() and dep.tricked:
                self.remove_actions_by_item(dep.pid)
            if it.remove_after_first_use:
                self.remove_actions_by_item(it.pid)
            if it.pc_next_tricked and pcprofile.is_pc() \
                    and it.is_tricked(self.level.items):
                self._pc_next_tricked(it.pc_next_tricked)
        w = self.pawn.world
        if self.role == 'Rottweiler' and it is not None and w is not None:
            # the Harpoon hand-off (cs:541-545): the pad's stop plays the
            # tricked harpoon's angry instead
            linked = self.level.items.get(it.linked_item_trick) \
                if it.linked_item_trick else None
            if linked is not None and linked.tricked \
                    and linked.name == 'Harpoon' and it.harpoon_aux:
                it.harpoon_aux = False
                self._angry_target = linked
                w.play_angry(self.pawn, linked, on_done=self._angry_done)
                return
            # `Item as TrickItem` (cs:419) passes the subclasses too — the
            # Drawing (L107) and the Rake (L202) go angry like any TrickItem
            if it.kind in TRICK_KINDS and it.is_tricked(self.level.items):
                target = self._tricked_item(it)
                if target is not None and self.pc_pair_pending is not None \
                        and it.name == self.pc_pair_pending.pc_pair_next:
                    # the partner tricked meanwhile: the shared step's pair
                    # reaction plays here (PCPair); the deferred partner's own
                    # ends silently, its repair with it
                    p, self.pc_pair_pending = self.pc_pair_pending, None
                    w._angry_without_animations(self.pawn, p, None, None, self.pawn.nfh2)
                if target is not None and self._pc_defer_angry(it, target):
                    return
                if target is not None and self._pc_pair_defer(it, target):
                    return
                hook = getattr(w.level_script, 'pc_trick_hook', None)
                if target is not None and hook is not None and hook(self, it, target):
                    return                # the PC tutorial's script goes on (201)
                if target is not None:
                    self._angry_target = target
                    w.play_angry(self.pawn, target, on_done=self._angry_done)
                    return
        if self.pc_pair_pending is not None and self.role == 'Rottweiler' and it is not None \
                and w is not None and it.name == self.pc_pair_pending.pc_pair_next:
            # the shared step's partner alone: after this station's own
            # part, its SHOUT and repair (PCPairNext: 203's chili paper — the
            # flush, then SHOUT 0 and the repair, 0x10033e20)
            target, self.pc_pair_pending = self.pc_pair_pending, None
            target.pc_pair_play = True
            self._angry_target = target
            w.play_angry(self.pawn, target, on_done=self._angry_done)
            return
        if it is not None and it.pc_masked:
            it.pc_masked = False           # the untricked visit is over
        if it is not None and self.role == 'Rottweiler':
            self._pc1_stay_pose(it)
            if pcprofile.is_pc():
                name, br = pc_branch_of(self.level.items, it)
                if br is not None and br.get('PCOnce'):
                    it.pc_branch_done.add(name)     # (its arm played)
        self._action_stopped()
        self._pending = 'advance'
        self._check_parked_runs()

    def _pc_defer_angry(self, it, target):
        """the PC's shout and repair of a tricked station played back at it
        after a run (PCTrickReturn: 205's nailed skis — the ride's record
        pays as the ride ends, then the script runs him to the ski, 0x10024fde,
        pants, shouts and repairs it, 0x1002512d): the coin now, the station's
        next visit — reached at a run — plays the rest"""
        if not pcprofile.is_pc() or not getattr(target, 'pc_trick_return', None) \
                or target is not it or not self.actions:
            return False
        nxt = self.actions[self._next_index(self.index)]
        if nxt.get('item') != it.pid:
            return False
        w = self.pawn.world
        if not target.pc_credited:
            w.pc_s2_credit(self.pawn, target)
        self.pc_return = target
        target.pc_return_on = True        # (its place is the run's until the station's next own visit: pc_ap_px)
        if pcprofile.SEASON2:
            # the step that runs him back is run in this tick and its GoTo's
            # mover makes its first move the tick after, as any step's (205:
            # the nailed ride's list done and the goto in 3279, the run's
            # first move in 3281 and the ski reached in 3305 — the plain
            # ride's walk back the same, the goto in 581, the first move 583)
            def go():
                self._action_stopped()
                self._pending = 'advance'
                self._check_parked_runs()
            self.state = self.USING
            self.timer = 0.0
            self.pc_hold = 1.0 / pcprofile.TICKS_PER_SECOND
            self.pc_hold_cb = go
            self._pc_hold_now = True
            return True
        self._action_stopped()
        self._pending = 'advance'
        self._check_parked_runs()
        return True

    def _pc_pair_defer(self, it, target):
        """a station of a step two stations share, tricked alone (PCPairNext:
        203's chili paper, whose step 0x10033e20 plays the flush after the
        `shit_chili` and then SHOUT 0 and the repair): the coin now, the
        reaction after the partner station's visit that ends the step —
        where the mobile's AngryWithoutAnimations pays silently. The
        partner tricked too plays the pair's (PCPair) at its own stop"""
        if not pcprofile.is_pc() or not pcprofile.SEASON2 or target is not it \
                or not it.pc_pair_next or not self.actions:
            return False
        nxt = self.actions[self._next_index(self.index)]
        partner = self.level.items.get(nxt.get('item')) if nxt.get('item') is not None else None
        if partner is None or partner.name != it.pc_pair_next \
                or partner.is_tricked(self.level.items):
            return False
        w = self.pawn.world
        if not target.pc_credited:
            w.pc_s2_credit(self.pawn, target)
        self.pc_pair_pending = target
        self._action_stopped()
        self._pending = 'advance'
        self._check_parked_runs()
        return True

    def _pc_return_use(self, it):
        """the return visit of a deferred station (PCTrickReturn): he stands
        panting for its seconds (`pant`, 205), then the shout and the repair
        — the angry set — and the visit ends as the angry's does"""
        self.pc_return = None
        self.pawn.pc_run = False
        self.state = self.USING
        self.timer = 0.0
        w = self.pawn.world
        self.pawn._stand()
        # the return stands in the place of the station's next visit of the
        # lap (205: the script goes from the nailed ride's step to this one,
        # 0x10024fc2, and on to the chef's — no `putski` step that lap; its
        # repair switches the plain skis back in, 0x10025132-): the visit's
        # slot of the per-visit values passes with it, and the item is as
        # the put's leg would have left it — the mobile's toggle
        # (RottweilerUseTogglesPrime, Item.cs:1066-1090), which this visit
        # does not come through. Without it the lap after played the put
        # first and rode from there (the original's lap after: the ride from
        # 4760, `putski` 5025, ICON eel 5035)
        self._pc_visit_seconds(it)
        if it.rott_toggles_prime and not it.require_unprime and not it.primed and w is not None:
            w.set_primed(it, True)

        def shout():
            self._angry_target = it
            w.play_angry(self.pawn, it, on_done=self._angry_done)
        pant = float((it.pc_trick_return or {}).get('pant') or 0.0)
        if pant > 0.0:
            self.pc_hold = pant
            self.pc_hold_cb = shout
            self._pc_hold_now = True
            # (the list is built in the arrival's tick and its jobs update
            # from the next: the arrival's own frame is none of the stand's)
            self._pc_hold_skip = pcprofile.FRAME
        else:
            shout()

    def _angry_done(self):
        """the second StopAction arrives with canPostponeStop=false: the
        side effects run again — the aux flags gate the delta doubling — and
        the action finishes, or restarts for a ReuseAfterFix item
        (Rottweiler.cs:707-714, ActionManager.RestartCurrentAction)"""
        it = self.item
        if it is not None:
            self._stop_side_effects(self.action, it)
        target = getattr(self, '_angry_target', None)
        self._angry_target = None
        if getattr(self, '_stopped_for_urgent', False):
            # OnActionStopped already ran at the WaitInFear urgent's start
            # (_start_wait_in_fear): the action is no longer Active, and the
            # next StartAction stops nothing (ActionManager.cs:157-160)
            self._stopped_for_urgent = False
        else:
            self._action_stopped()
        if target is not None and target.reuse_after_fix:
            self._pending = 'start'
            if pcprofile.is_pc():
                self._pc_redo = target    # the redo's PC seconds (PCRedoSeconds)
        else:
            self._pending = 'advance'
            if pcprofile.is_pc() and target is not None and target is it \
                    and target.pc_station_ends_on_trick:
                self._end_pc_station(target)
        self._check_parked_runs()
        s1 = pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
            and target is not None and target is it
        lead = target.pc_leave_tricked if s1 else 0.0
        if not s1 and pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler' \
                and target is not None and it is not None and it.depends_on is not None \
                and self.level.items.get(it.depends_on) is target:
            # the trick of the item this station depends on, fired at the
            # station — inside the object the station's case entered: the
            # leave is the station's (113's drill on the ladder with the fuse
            # out: ICON fuse in 3974 on the original, wor/ladder leave called
            # in 3975, the first move in 3976)
            lead = it.pc_leave_tricked or 0.0
        nxt = (target.pc_next_case_secs or 0.0) if s1 else 0.0
        rush = self._pc_rush_cause if s1 else None
        if rush is not None and lead > 0.0 and self._urgent_action is None:
            # the case after the trick is the class's rush (103's letter box:
            # case 7, ICON first_aid and the run to toi/firstaid): its GOTO
            # plays the LEAVE of the object he is in first — the rush's icon
            # up, he stands the leave, then runs (World.play_angry's
            # after_run starts the rush here, not at the reaction's end)
            pend = self._pending
            self._pending = None
            self.state = self.USING
            self.timer = 0.0
            self.pawn._stand()
            pid = self.pawn.toilet_action.get('item')
            rit = self.level.items.get(pid) if pid else None
            self.pc_shout_icon = None
            self.pc_bubble_next = (rit.bubble_icon_active or rit.bubble_icon) if rit is not None else None

            def run(cause=rush, pend=pend):
                self._pending = pend
                self.pawn.can_decrease_angry = False
                self.move_to_toilet(cause.cause_sickness, cause=cause)
            self.pc_hold = lead
            self.pc_hold_cb = run
            self._pc_hold_now = True
            self._pc_rush_held = True
            return
        if lead + nxt > 0.0 and self._pending == 'advance' and self._urgent_action is None:
            # the tricked case ends inside the object it entered: the next
            # case's walk job plays the LEAVE first, after the case's ICON
            # (game.exe 0x475ce6; PCLeaveTricked — the untricked visit's
            # stay carries it as PCIconLead): the next station's icon up, he
            # stands the leave, then walks (E06: the towel's tub, 0.58 s).
            # Or the class runs further cases where he stands before the
            # next station's walk, the first with its ICON (PCNextCaseSeconds:
            # 105's bowling ball — case 10's football icon and GoTo to the
            # ball in place, case 11's take_low and its messages before the
            # GoTo to the window, 0x46e355-0x46e528; E05's football icon
            # 0.25 s after the kick's shout, the take before the walk)
            self._pending = None
            self.state = self.USING
            self.timer = 0.0
            self.pawn._stand()
            if nxt:
                self.pawn.pc1_pose((target.pc_pose_after or {}).get('PCNextCaseSeconds'))
            self.pc_shout_icon = None      # the next case's ICON replaces the shout's
            self.pc_bubble_next = self._pc_next_icon()

            def go():
                self._pending = 'advance'
            self.pc_hold = lead + nxt
            self.pc_hold_cb = go

    def _end_pc_station(self, it):
        """the PC's three-phase machine (111's washer and drier, the
        overlay's PCStationEndsOnTrick: the mobile's RequireUnprime prime, use
        and unprime are one station of Level_Laundry::run, give, wash or dry,
        get_clothes or take): a tricked machine takes the case's other branch
        — the fire and the repair after the wash or the dry — which jumps to
        the case's yield (game.exe 0x455639), so the unprime visit that would
        follow is passed over and the machine is left unprimed for the next
        lap's give"""
        w = self.pawn.world
        if w is not None:
            w.set_primed(it, False)
        it.is_using = False
        if not self.actions:
            return
        nxt = self._next_index(self.index)
        if self.actions[nxt].get('item') == it.pid:
            # the queued advance then lands past the unprime, and its visit's
            # PCUseSeconds (get_clothes, take: played by the tricked branch
            # or not at all) passes with it
            self._pc_visit_seconds(it)
            self._advance()

    def _check_parked_runs(self):
        """the Rottweiler tail of RoutineActionUse.OnActionStopped
        (RoutineActionUse.cs:358-362): CheckSurpriseActionFar(NextAction)
        then CheckPendingAlarm(NextAction) fire the moment a non-mutex use
        stops — the parked run interrupts the action that was about to
        start (StartUrgentAction's nextAction wiring, ActionManager.cs:
        668-678), which is why the callers set `_pending` first: start_urgent
        materializes the advance and the resume lands on that action."""
        a = self.action
        if self.role != 'Rottweiler' or a is None or a.get('move_only') \
                or a.get('mutex'):
            return
        self._check_surprise_far()
        self._check_pending_alarm()

    def _anim_by_pid(self, pid):
        """resolve a serialized Item- or Pawn-component reference to the
        AnimPlayer it animates"""
        if pid is None or self.pawn.world is None:
            return None
        it = self.level.items.get(pid)
        if it is not None:
            return self.pawn.world.players.get(id(it.sprite)) \
                if it.sprite is not None else None
        for role, spec in self.level.pawns.items():
            if spec.get('pid') == pid:
                p = self.pawn.world.pawns.get(role)
                return p.anim if p is not None else None
        return None

    def _infinite_flags_on_start(self, a, it):
        """RoutineActionUse.OnActionStarted (RoutineActionUse.cs:152-171):
        SetIgnoreInfiniteLoop(true) on the item and pawn targets — the
        tricked variant reads the raw Item.Tricked flag — and
        SetIgnoreInfiniteLoopOnce (both flags, AnimationControllerBase.cs:
        213-217) on the once-targets."""
        t = self._anim_by_pid(a.get('stop_inf_item'))
        if t is not None:
            t.ignore_infinite = True
            if pcprofile.is_pc():
                # the PC's action posts its behavior= message as its job ends
                # and the other script answers on the tick after (205's
                # `talk`: behavior="pingpong" on Olga, whose step 0x10025b2a
                # gets her off the mat — `wakeup`, `leave`), PCBehaviourAt
                # into the stay: the loop ends then; not on the mat yet, she
                # goes straight to the table — her next use of it passes at
                # once (World.play_use_item_anim)
                stop_it = self.level.items.get(a.get('stop_inf_item'))

                def cut(t=t, stop_it=stop_it):
                    if t.anim is not None and t.anim.infinite:
                        t._stop_single()
                    elif stop_it is not None:
                        stop_it.pc_cut_pending = True
                at = getattr(it, 'pc_behaviour_at', None)
                w = self.pawn.world
                if at and w is not None:
                    w.call_later(float(at), cut, owner=self.pawn)
                else:
                    cut()
        if it.tricked:
            t = self._anim_by_pid(a.get('stop_inf_pawn_tricked'))
            if t is not None:
                t.ignore_infinite = True
        t = self._anim_by_pid(a.get('stop_inf_pawn'))
        if t is not None:
            t.ignore_infinite = True
        t = self._anim_by_pid(a.get('once_pawn'))
        if t is not None:
            t.ignore_infinite = t.ignore_infinite_once = True
            if os.environ.get('NFH_LOOP_LOG'):
                print('LOOP t=%.2f once on pid %s by %s (once_pawn)' % (getattr(self.pawn.world, 'time', -1), a.get('once_pawn'), it.name), flush=True)
        if not it.tricked:
            t = self._anim_by_pid(a.get('once_pawn_not_tricked'))
            if t is not None:
                t.ignore_infinite = t.ignore_infinite_once = True
                self._pc_behaviour_cut(t, getattr(it, 'pc_behaviour_at', None))

    def _pc_behaviour_cut(self, t, at):
        """the PC's answer to the stay's behaviour: the other actor's script
        takes it on the offer's tick, PCBehaviourAt into the stay or
        PCBehaviourAtEnd after it (213's controls: his step posts `bull` to
        Olga as he arrives, 0x10037f5e, before the controls' `use`; her ride
        posts `leave` to him as its job ends) — her waiting loop the mobile
        ends at its round ends then"""
        if at is None or not pcprofile.is_pc():
            return
        w = self.pawn.world

        def cut():
            if t.anim is not None and t.anim.infinite:
                t._stop_single()
                # the clip cut here is the round the mobile's once-on-end
                # ignore would have ended (AnimPlayer: the flags consumed at
                # that round's end, cs:213-217); cut before its round, the
                # flags would wait for his next looping clip — 213's wait at
                # the controls a lap later, ended after one round
                if t.ignore_infinite_once:
                    t.ignore_infinite = t.ignore_infinite_once = False
        if at and w is not None:
            w.call_later(float(at), cut, owner=self.pawn)
        else:
            cut()

    def _action_stopped(self):
        """RoutineActionUse.OnActionStopped (RoutineActionUse.cs:319-353):
        MoveOnly returns first; then the ignore flags reset, the once-on-end
        target fires, HideOwnerDuringUse unhides (cs:481-484), and a
        non-mutex action releases PawnToAbortMutexOnFinish's parked mutex."""
        if os.environ.get('NFH_LOOP_LOG') and self.role == 'Rottweiler' and self.item is not None \
                and self.item.name == 'MechanicalBullControlsWait':
            import traceback
            print('LOOP t=%.2f %s use of %s stopped; from %s' % (getattr(self.pawn.world, 'time', -1), self.role, self.item.name,
                  ' <- '.join('%s:%d' % (f.name, f.lineno) for f in traceback.extract_stack(limit=6)[:-1])), flush=True)
        a = self.action
        self.pawn.anim.time_scale = 1.0
        self._pc_clip_end()
        self.pc_hold = 0.0
        self.pc_hold_cb = None
        self.pc_mutex_left = None
        self.pc_fire_at = 0.0; self.pc_fire_item = None
        self.pc_credit_timer = 0.0; self.pc_credit_item = None
        self.pc_credit2_timer = 0.0; self.pc_credit2_item = None
        self.pc_credit3_timer = 0.0; self.pc_credit3_item = None
        self.pc_jingles = []
        if a is None or a.get('move_only'):
            return
        it = self.item
        t = self._anim_by_pid(a.get('stop_inf_item'))
        if t is not None:
            t.ignore_infinite = False
        if it is not None and it.tricked:
            t = self._anim_by_pid(a.get('stop_inf_pawn_tricked'))
            if t is not None:
                t.ignore_infinite = False
        t = self._anim_by_pid(a.get('stop_inf_pawn'))
        if t is not None:
            t.ignore_infinite = False
        t = self._anim_by_pid(a.get('once_pawn_on_end'))
        if t is not None:
            t.ignore_infinite = t.ignore_infinite_once = True
            if os.environ.get('NFH_LOOP_LOG'):
                print('LOOP t=%.2f once on pid %s by %s (once_pawn_on_end)' % (getattr(self.pawn.world, 'time', -1), a.get('once_pawn_on_end'), it.name if it is not None else None), flush=True)
            if it is not None:
                self._pc_behaviour_cut(t, getattr(it, 'pc_behaviour_at_end', None))
        if a.get('hide_owner'):
            self.pawn.set_hidden(False)   # cs:481-484
        if a.get('mutex'):
            return                        # cs:342: the mutex block ends here
        w = self.pawn.world
        if it is not None and w is not None:
            # Item.OnUseEnded resets the affect flags (Item.cs:2216-2223) and
            # the TrickItem override returns the pose to idle (cs:688-695)
            if self.role == 'Rottweiler' and it.pawn_to_affect is not None:
                it.use_olga_tricked_flag = False
                it.use_mother_tricked_flag = False
            if it.kind in TRICK_KINDS and not it.was_priming \
                    and not it.animate_after_use:
                w._return_to_idle(it)
            if a.get('is_toilet') and self.role == 'Rottweiler':
                self.pawn.is_using_toilet = False      # cs:354-357
        # Rottweiler.OnUseEnded lets the meter decay again (cs:879-892)
        self.pawn.can_decrease_angry = True
        self._abort_parked_mutex(a.get('abort_mutex_pawn'))

    def _abort_parked_mutex(self, pid):
        """OnActionStopped's PawnToAbortMutexOnFinish branch
        (RoutineActionUse.cs:344-351): SetHidden(false) on the named pawn,
        then AbortActiveMutex (cs:127-134) marks its mutex action Finished
        and calls AdvanceToNextAction — whose StartNextAction -> StartAction
        stops the still-Active mutex action first (ActionManager.cs:157-160
        -> RoutineAction.StopAction, cs:116-120), so its OnActionStopped
        DOES run: the ignore-loop resets of cs:326-341 (Level205's mat gets
        its InfiniteLoop back the moment the neighbour is sprung), while the
        cs:342 non-mutex block (OnUseEnded, the abort branch) is skipped."""
        if pid is None or self.pawn.world is None:
            return
        role = next((r for r, s in self.level.pawns.items()
                     if s.get('pid') == pid), None)
        if role is None:
            return
        for rt in self.pawn.world.routines:
            if rt.role == role:
                if rt.pc_mutex_left is not None:
                    return                # the PC's step times itself
                rt.pawn.set_hidden(False)
                act = rt.action
                if act is not None and act.get('mutex') \
                        and rt.state == rt.USING:
                    rt._action_stopped()
                    rt._pending = 'advance'
                return

    def _olga_item_seq_ended(self):
        """Olga.OnItemAnimationSequenceEnded (Olga.cs:154-158), the item
        controller's AlternateOnSequenceEnded delegate: the item's
        UseNormalSequence draining calls ActionManager.CurrentAction.
        StopAction(canPostponeStop: true) on whatever runs then — her mat
        use (a RoutineActionUse: the full stop, the postpone), a
        RoutineActionMove (the base Finished — the move restarts at the next
        Update, ActionManager.cs:449-457, a no-op here) or a HitPawn urgent
        (the base Finished -> StopUrgentAction resumes the use)."""
        if self.role != 'Olga' or self.state != self.USING:
            return
        ua = self._urgent_action
        if ua is None:
            self._finish()
        elif ua.get('kind') == 'hit_pawn':
            self._hit_pawn_done()

    # -- urgent interruptions (ActionManager.StartUrgentAction and the
    #    Rottweiler alarm plumbing) -----------------------------------------
    def is_alarm_postponed(self):
        """Rottweiler.IsAlarmPostponed (Rottweiler.cs:1047-1070) over the
        current action: a SurpriseNear always (cs:1049-1052); a SurpriseFar
        or a Grab by its PostponeAlarm (cs:1053-1056, 1061-1064); the
        interposed Move by NextAction.IsAlarmPostponed() (cs:1057-1060) —
        the action's own virtual, which is the bare PostponeAlarm for a Use
        (RoutineActionUse.cs:573-576) and a Grab (RoutineActionGrab.cs:26-29)
        and false for the rest (RoutineAction.cs:163-166); a Use — routine or
        the AlarmAction/ToiletAction/UseFixingItemAction templates — by
        PostponeAlarm || PostponeAlarmDuringUseOnly || Item.IsTricked()
        (cs:1065-1068). The port's MOVING state is the interposed Move."""
        ua = self._urgent_action
        moving = self.state == self.MOVING
        if ua is None:                    # the routine's RoutineActionUse
            a = self.action
            if a is None:
                return False
            if moving:
                return bool(a.get('postpone_alarm'))
            it = self.item
            return bool(a.get('postpone_alarm')
                        or a.get('postpone_alarm_during_use_only')
                        or (it is not None
                            and it.is_tricked(self.level.items)))
        if moving:
            return ua.get('kind') in ('grab', 'use') \
                and bool(ua.get('postpone_alarm'))
        return self._template_postponed(ua, self.urgent_item)

    def _template_postponed(self, ua, item):
        """the arms of Rottweiler.IsAlarmPostponed for an urgent template
        that is current (not its interposed move): cs:1049-1056, 1061-1068"""
        kind = ua.get('kind')
        if kind == 'surprise_near':
            return True
        if kind in ('surprise_far', 'grab'):
            return bool(ua.get('postpone_alarm'))
        if kind == 'use':
            return bool(ua.get('postpone_alarm')
                        or ua.get('postpone_alarm_during_use_only')
                        or (item is not None
                            and item.is_tricked(self.level.items)))
        return False

    def moving_to_alarm(self):
        """Rottweiler.MovingToAlarm"""
        return self.urgent_item is not None and self.urgent_item.kind == 'Alerter'

    def _passing_or_portal(self):
        """Rottweiler.HearAlerter's `!IsPassingDoor() && !PortalMove` (cs:272):
        the door transit itself and the walk-up climb / descend around it
        (Pawn.PortalMove spans Pawn.cs:1369-1371 to EndPortalMove, cs:1488-
        1493 / 1659)."""
        p = self.pawn
        return p.is_warping or p.state in (p.DOOR_CLIMB, p.DOOR_ANIM,
                                           p.DESCEND)

    def start_urgent(self, item, arrived=None, alarm_use=False, kind=None,
                     urgent=None, postpone_alarm=None,
                     postpone_alarm_during_use_only=False, name=None):
        """ActionManager.StartUrgentAction (ActionManager.cs:651-721) for
        the Rottweiler's urgent templates: drop the move in progress and go
        to the item; the interrupted action stays current for the resume. A
        chain step (the fixing-tool run) brings its own arrival handler;
        alarm_use marks a RoutineActionUse template (AlarmAction /
        ToiletAction), whose arrival runs a full Item.Use. `kind` and the
        flags describe the template for IsAlarmPostponed, `name` tells the
        templates of one kind apart; the default is Rottweiler.
        StartSurpriseActionFar's SurpriseActionFar (cs:1150-1154).
        The interposed move runs when the template's Urgent flag is set
        (RoutineActionMove.OnActionStarted, cs:68-75 -> Pawn.MoveToGoalUrgent,
        Pawn.cs:444-448) — SurpriseActionFar and ToiletAction serialize it,
        the AlarmAction and the Return leg do not, Grab/UseFixingItem do on
        L110/L113 only."""
        if self.role == 'Rottweiler' and self.state == self.USING and self.item is not None \
                and self._pc1_in_hideout(self.item):
            # a walk from the hideout he sits in opens with its LEAVE (the walk
            # job's, 0x475ce6): its next animation, the stay's last (PCNextAnim)
            self._pc1_stay_pose(self.item)
        self.pc_fix_icon = None
        if kind != 'return':
            # its handler's case sets its own icon; a fixing tool's walk back
            # is the tricked case's own GoTo and give, under the shout's icon
            # (111's vacuum, Level_Laundry's GOTO lir/vacuum after vacuum2:
            # E11's shout icon to the ironing board's, 13.37 s)
            self.pc_shout_icon = None
        self._pc_alarm_listed = False
        self.pawn.anim.time_scale = 1.0     # an urgent interrupts a paced station
        self.pc_hold = 0.0
        self.pc_fire_at = 0.0; self.pc_fire_item = None
        self.pc_credit_timer = 0.0; self.pc_credit_item = None
        self.pc_credit2_timer = 0.0; self.pc_credit2_item = None
        self.pc_credit3_timer = 0.0; self.pc_credit3_item = None
        self.pc_jingles = []
        self.started = True              # StartUrgentAction: CurrentAction = the urgent one
        w = self.pawn.world
        if self.role == 'Mother' and w is not None:
            # ActionManager.StartUrgentAction fires the Mother event
            # (ActionManager.cs:653-656)
            w.fire_event('mother_urgent')
        if self.frozen:
            return                        # ActionManager.cs:657-660
        # a queued advance means the next action already started in the
        # original's synchronous flow — materialize it so the resume lands
        # on the right action (StartUrgentAction interrupts the new one)
        if self._pending in ('advance', 'skip'):
            self._advance()
            self._pending = None
        elif self._pending in ('first', 'start'):
            self._pending = None
        if kind is None:
            tpl = self.pawn.surprise_far_action
            kind = 'surprise_far'
            if urgent is None:
                urgent = tpl.get('urgent', True)
            if postpone_alarm is None:
                postpone_alarm = tpl.get('postpone_alarm', False)
        if name is None:
            name = kind
        if arrived is None and self._urgent_action is not None:
            self._stash_interrupted_urgent(name)
        if self._urgent_action is None:
            self._original_action = self.action   # cs:715-718
        if os.environ.get('NFH_ROUTINE_LOG'):
            oa = self._original_action or {}
            oi = self.level.items.get(oa.get('item')) if oa.get('item') is not None else None
            print('routine %s t=%.1f urgent start kind=%s item=%s index=%s original=%s' % (
                self.role, getattr(self.pawn.world, 'time', 0.0), kind, getattr(item, 'name', None),
                self.index, getattr(oi, 'name', None)), file=sys.stderr)
        self.urgent_item = item
        self._urgent_action = {
            'kind': kind, 'name': name, 'postpone_alarm': bool(postpone_alarm),
            'postpone_alarm_during_use_only':
                bool(postpone_alarm_during_use_only)}
        self._urgent_handler = arrived
        self._alarm_use = alarm_use
        self.pawn.steps = []
        self.pawn.in_urgent = bool(urgent)
        self.pawn.pc_run = self._pc_runs(item, kind, name)
        w = self.pawn.world
        self._pc_music_fast = bool(
            pcprofile.is_pc() and self.role == 'Rottweiler' and w is not None
            and kind == 'surprise_far' and item is not None and item.pid in w.alerters
            and not getattr(self.level, '_season2', False))
        if self._pc_music_fast:
            # the pets' alarm: the level's `noise` case sets the music
            # override `fast` before his run to the pet (World.pc_music_override)
            w.pc_music_override('fast')
        self.state = self.MOVING
        # a new MoveAction target: RoutineActionMove.SameZone() is asked on
        # every ActionManager.Update while the urgent move toward a Dog/Chili
        # is active (ActionManager.cs:442-448, RoutineActionMove.cs:105-128;
        # IsUrgent() is the template's Urgent) — armed here, evaluated in
        # tick, and a manager killed by its null RottLastDoor lives again
        self._sz_watch = item.name in ('Dog', 'Chili') and bool(urgent)
        self._sz_flag = False
        self._manager_dead = False
        if self.routine_behavior is not None:
            # StartAction interposes MoveToAction for the away case
            # (ActionManager.cs:152-154, 119-124)
            if not self.pawn.at_use_range(item):
                self.routine_behavior.on_move_to_routine_action(item, None)
        if self.pawn.at_use_range(item):
            self._urgent_arrived()
        elif not self.pawn.goto_item(item, on_arrive=self._urgent_arrived,
                                     pc1_goto=self.role == 'Rottweiler'):
            self._urgent_finished()

    def _pc_runs(self, item, kind, name):
        """whether game.exe's level class runs this urgent's walk (Season 1,
        the neighbour: the case sets the gait to mr or mrwc before its GoTo,
        pcprofile.GAIT_PX_PER_TICK) — the pets' alarm (the `noise` case),
        the toilet and first-aid rushes (the mobile's ToiletAction) and the
        runs the overlay marks on their object (PCRunTo): the antenna's
        shout (101/102's Television, the notice run), the fetch of a fixing
        tool and the way back to the target (110's extinguisher, 113's
        valves); the other urgents the PC walks (111's vacuum and carpet
        cases leave the gait at 0)"""
        run_next, self.pc_run_next = self.pc_run_next, False
        if self.role != 'Rottweiler' or not pcprofile.is_pc() or item is None:
            return False
        if run_next:
            return True
        w = self.pawn.world
        if kind == 'surprise_far' and w is not None and item.pid in w.alerters:
            return True
        if name == 'toilet':
            # Season 2: 211's sweets send him to the loo at a run (the gait
            # set to 2 before the walk to the WC, GameLogic 0x10030e07)
            return True
        if kind in ('surprise_far', 'grab') or name == 'alarm':
            # 211's ringing cabin phone (0x1002fd04) with the Season 1 marks
            return bool(getattr(item, 'pc_run_to', False))
        if name == 'use_fixing':
            return bool(getattr(self._fix_tool, 'pc_run_to', False))
        return False

    def _stash_interrupted_urgent(self, new_name):
        """StartUrgentAction's OriginalAction wiring when an urgent lands on
        a running one (ActionManager.cs:679-718): the running template
        becomes the newcomer's OriginalAction and StopUrgentAction restarts
        it when the newcomer ends (cs:647) — except a running SurpriseNear
        (cs:681-691), a fixing-chain step handing over to the next step
        (cs:692-710; those bring an arrival handler and never reach here), a
        ForceUseOriginalAction carrier (cs:711-714; L110's UseFixingItem-
        Action, whose chain is then abandoned with the tool in hand — the
        next visit fixes with it, Item.cs:854-857), and the same template
        restarted on itself (cs:679: `action != ActiveAction` — a second
        alerter run, or the carpet run of Rottweiler.cs:504). The port
        stacks the interrupted template and replays it from
        _urgent_finished. A stashed toilet run has already had its
        OnUseEnded at the interruption (Rottweiler.cs:879-892: FeelSick and
        InUrgentMove drop; RoutineActionUse.cs:354-357: IsUsingToilet)."""
        ua = self._urgent_action or {}
        kind = ua.get('kind')
        if kind in ('surprise_near', 'hit_pawn') or ua.get('name') == new_name:
            return
        if self._fix_tool is not None and self._urgent_handler is not None:
            tpl0 = self.pawn.grab_action if kind == 'grab' \
                else self.pawn.use_fixing_action
            if kind in ('grab', 'use') and tpl0.get('force_use_original'):
                self._fix_tool = self._fix_target = None
                return
        toilet = bool(getattr(self, '_toilet_run', False))
        if toilet:
            self._toilet_run = False
            if self.state == self.USING:
                # only an Active use is stopped by StartAction(newcomer)
                # (cs:157-160) — its OnActionStopped runs Rottweiler.
                # OnUseEnded (FeelSick, InUrgentMove; cs:879-892) and drops
                # IsUsingToilet (RoutineActionUse.cs:354-357); a run caught
                # on its way keeps the sick walk
                self.pawn.feel_sick = False
                self.pawn.is_using_toilet = False
        self._urgent_stack.append({
            'item': self.urgent_item, 'arrived': self._urgent_handler,
            'ua': ua, 'urgent': self.pawn.in_urgent, 'toilet': toilet})

    def _urgent_arrived(self):
        """RoutineActionSurpriseFar.OnActionStarted"""
        if self._manager_dead:
            return                        # MoveAction.Finished is never asked
        if getattr(self, '_pc_music_fast', False):
            # at the pet the class's next case clears the override (the
            # alarm's list, fcn.0047a690 at 0x47a6d5)
            self._pc_music_fast = False
            w = self.pawn.world
            if w is not None:
                w.pc_music_override(None)
        handler, self._urgent_handler = self._urgent_handler, None
        if handler is not None:
            handler()
            return
        it = self.urgent_item
        if it is None:
            return
        self._sz_watch = False            # the MoveAction is over
        if self.routine_behavior is not None:
            # StartAction's hook, on the urgent action too
            # (ActionManager.cs:165-168)
            self.routine_behavior.on_start_routine_action(it, None)
        # the SameZone shortcut's completion chains into the walk instead of
        # finishing the urgent (ActionManager.cs:459-481)
        done = self._same_zone_walk if self._same_zone else self._urgent_finished
        if self._alarm_use:
            # Rottweiler.MoveToAlarm's AlarmAction is a RoutineActionUse: the
            # arrival runs a full Item.Use (RoutineActionUse.cs:205)
            self._alarm_use = False
            if it.tricked and self.role == 'Rottweiler':
                it.got_tricked = True                    # Item.cs:836-838
                if self.pawn.world is not None:
                    self.pawn.world.pc_trick_pan_start(self.pawn)
            seq = [x for x in it.sequence_for(self.role,
                                              it.is_tricked(self.level.items),
                                              self.level.items)
                   if self.pawn.anim.has(x)]
            self.state = self.USING
            # the PC stand of a rush's use (108's toothbrush on the coffee
            # rush): the same pace and fire as a routine use (PCUseSeconds
            # Tricked, PCFireAt — docs/PC_ROUTINES.md "The stands")
            pc = self._pc_use_seconds(it) if pcprofile.is_pc() else 0.0
            w = self.pawn.world
            if pcprofile.is_pc() and pcprofile.SEASON2 and self.role == 'Rottweiler' \
                    and getattr(self, '_toilet_run', False):
                # the rush's own record this far into the wc's puke (211's
                # wcright, 27 of its 40 ticks: PCToiletPaysAt, fcn.1000140b)
                src = next((x for x in self.level.items.values()
                            if x.play_angry_after_toilet and x.extra_coin_toilet_211
                            and x.pc_toilet_pays_at is not None), None)
                if src is not None:
                    self.pc_credit3_timer = float(src.pc_toilet_pays_at)
                    self.pc_credit3_item = src
                    # (the stand's first frame is the next: Routine.tick's `armed`)
                    self._pc_arm_frame = pcprofile.FRAME
            ft = self._pc_trick_item(it)
            fire_at = self._pc_fire_at(ft, it)
            if pcprofile.is_pc() and self.role == 'Rottweiler' \
                    and fire_at is not None \
                    and it.is_tricked(self.level.items) and not ft.pc_fired:
                if fire_at > 0.0:
                    self.pc_fire_at = fire_at
                    self.pc_fire_item = ft
                    self._pc_fire_frame = pcprofile.FRAME
                elif w is not None:
                    w.s1_fire(self.pawn, ft)
            if pcprofile.is_pc() and pcprofile.SEASON2 and self.role == 'Rottweiler' \
                    and it.is_tricked(self.level.items) \
                    and not getattr(self, '_toilet_run', False):
                # the alarm's step is the item's tricked flow (211's cabin
                # phone, the `phone` behaviour's 0x1002fcbe): its records,
                # jingles and scene as a use's; the toilet rush is the
                # sweets' flow going on (its record PCToiletPaysAt above,
                # its scene the sweets')
                self._pc_s2_arm(it)
            if os.environ.get('NFH_ROUTINE_LOG'):
                print('routine %s t=%.1f use sequence (rush) item=%s seq=%s pc=%s mobile=%.2f' % (
                    self.role, getattr(self.pawn.world, 'time', 0.0), it.name, list(seq or []), pc,
                    self.pawn.anim.sequence_seconds(seq) if seq else 0.0), file=sys.stderr)
            if seq:
                if pc:
                    mobile = self.pawn.anim.sequence_seconds(seq)
                    if mobile > 0.0:
                        self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
                        tick = 1.0 / pcprofile.TICKS_PER_SECOND
                        if (self._urgent_action or {}).get('name') == 'toilet' and not self.pawn.nfh2 \
                                and not pcprofile.SEASON2 \
                                and self.role == 'Rottweiler' and pc > tick and self.pawn.world is not None:
                            # the rush's stay with no shout to come: the next
                            # case's ICON in the last tick of what it plays
                            # (_pc_rush_lead) — the stay's, or the silent
                            # fire's own ticks after it (_s1_fire_stands)
                            items = self.level.items
                            if it.pc_case_handler:
                                dep = items.get(it.depends_on) if it.depends_on is not None else None
                                trick = dep if (dep is not None and dep.tricked) else None
                                more = it.tricked and not it.pc_fired      # (the bowl's look: _pc_case_visit_end)
                            else:
                                trick = self._tricked_item(it) if (it.kind in TRICK_KINDS
                                                                   and it.is_tricked(items)) else None
                                more = False
                            after = 0
                            if trick is not None and trick.pc_shout_skip and not more:
                                early = self._pc_fire_at(trick, it) is not None and trick.pc_fire_lead
                                pays = self.pawn.world._would_pay(trick) > 0
                                after = (0 if early else pcprofile.S1_FIRE_LEAD_TICKS) \
                                    + (pcprofile.S1_FIRE_STOP_TICKS if (pays or early) and not trick.pc_stop_skip
                                       else 0)
                            if not more and (trick is None or trick.pc_shout_skip) \
                                    and not (trick is not None and trick.pc_redo_secs):
                                self.pawn.world.call_later(pc - tick + after * tick, self._pc_rush_lead,
                                                           owner=self.pawn)
                self.pawn.anim.play_sequence(seq, on_end=self._alarm_use_done)
            else:
                self._alarm_use_done()
            return
        # RoutineActionSurpriseFar.OnActionStarted
        # (RoutineActionSurpriseFar.cs:40-63): a tricked item goes straight
        # to the angry flow, a Neutral TrickItem gets a full Use, anything
        # else plays its surprise animation
        if it.is_tricked(self.level.items):
            stand = it.pc_use_secs_tricked if (pcprofile.is_pc() and not self.pawn.nfh2
                                               and self.role == 'Rottweiler'
                                               and getattr(it, 'pc_run_to', False)) else None
            if stand:
                # the antenna run's arrival: the GOTO done, the gait's message
                # back, the class's next case calling the handler, its list's
                # first update and StopMsg before the OBJ2 (PCUseSecondsTricked,
                # tools/pcref/pc_reactions.py ANTENNA_RUN)
                self.state = self.USING
                self.pawn._stand()
                self.pawn.world.call_later(
                    stand, lambda i=it: self.pawn.world.play_angry(self.pawn, i,
                                                                    on_done=self._urgent_finished), owner=self.pawn)
            else:
                self.pawn.world.play_angry(self.pawn, it,
                                           on_done=self._urgent_finished)
        elif it.kind in TRICK_KINDS and it.neutral and self.role == 'Rottweiler':
            if self._fixing_dispatch(it):
                return                     # the fetch replaces the use
            # Item.Use -> RottweilerUse: the raw-Tricked mark and the
            # tricked-or-normal use sequence (Item.cs:836-838, 894-908)
            if it.tricked:
                it.got_tricked = True
                if self.pawn.world is not None:
                    self.pawn.world.pc_trick_pan_start(self.pawn)
            seq = [a for a in it.sequence_for(self.role, it.tricked,
                                              self.level.items)
                   if self.pawn.anim.has(a)]
            self.state = self.USING
            if seq:
                self.pawn.anim.play_sequence(seq, on_end=done)
            else:
                done()
        elif it.kind == 'Alerter' or it.rott_surprise:
            seq = [a for a in it.rott_surprise if self.pawn.anim.has(a)]
            self.state = self.USING
            # (the alarm's list begins: its pet's icon from here, pc_think_icon)
            self._pc_alarm_listed = it.kind == 'Alerter'
            secs = getattr(it, 'pc_surprise_secs', None) \
                if it.kind == 'Alerter' and pcprofile.is_pc() else None
            if seq and secs:
                # the PC's alarm: the `search` of the case after the pet's
                # `noise` run (fcn.0047a690) — the remaster's Search at its pace
                mobile = self.pawn.anim.sequence_seconds(seq)
                if mobile > 0.0:
                    self.pawn.anim.time_scale = pcprofile.Paced(mobile / secs)
                    searched = done
                    shout = getattr(it, 'pc_alarm_shout_secs', None) \
                        if not pcprofile.SEASON2 else None
                    if shout and self.pawn.zone is not None and it.zone != self.pawn.zone.pid:
                        # the list's other branch: no pet in his room, the
                        # icon and `shout2` where he stands (0x47a893-0x47a8d2)
                        shout = pcprofile.S1_SHOUT_TICKS['shout2'] / pcprofile.TICKS_PER_SECOND
                    elif shout and self._same_zone:
                        # the pet in his room and the remaster's SameZone
                        # choreography on: its walk to the pet after the
                        # surprise is the list's GoTo to it, and its yell
                        # there the list's `shout0_light` (0x47a7b1-0x47a887)
                        # — at that shout's pace (_same_zone_yell), not here
                        self._pc_yell_secs = shout
                        shout = None

                    def done():
                        self.pawn.anim.time_scale = 1.0
                        clip = 'AngryHard'
                        if shout and self.pawn.anim.has(clip):
                            # the list goes on at the pet (0x47a7b1-0x47a887):
                            # `wakeup` sent to it, the `dog_shout` icon, the
                            # GoTo to it — where the mobile's run already
                            # ends — and `shout0_light`, its ACTION's ticks
                            m = self.pawn.anim.sequence_seconds([clip])
                            if m > 0.0:
                                self.pawn.anim.time_scale = pcprofile.Paced(m / shout)

                            def shouted():
                                self.pawn.anim.time_scale = 1.0
                                searched()
                            self.pawn.anim.play_sequence([clip], on_end=shouted)
                            return
                        if self._pc_yell_secs and self.pawn.world is not None:
                            # the list's `wakeup` to the pet and its icon, a
                            # message step a tick each, before the GoTo
                            self.pawn.world.call_later(
                                2 / pcprofile.TICKS_PER_SECOND, searched, owner=self.pawn)
                            return
                        searched()
            pc_secs = getattr(it, 'pc_surprise_secs', None) if pcprofile.is_pc() and it.kind != 'Alerter' else None
            if seq and pc_secs:
                # a station's own surprise at the PC's seconds (PCSurpriseSeconds): 109's pig gone is the
                # class's `surprise` through the DoAction wrapper, 24 ticks (0x479c13 at 167.9 in the
                # original's run), where the mobile's SurpriseNotFound runs 6.0 s
                mobile = self.pawn.anim.sequence_seconds(seq)
                if mobile > 0.0:
                    self.pawn.anim.time_scale = pcprofile.Paced(mobile / float(pc_secs))
                    inner = done

                    def done():
                        self.pawn.anim.time_scale = 1.0
                        inner()
            if seq:
                self.pawn.anim.play_sequence(seq, on_end=done)
            else:
                done()
        else:
            done()

    def _alarm_use_done(self):
        """the AlarmAction use drains into StopAction(canPostponeStop: true):
        a tricked item still plays the angry set first
        (RoutineActionUse.cs:546-553)"""
        it = self.urgent_item
        if pcprofile.is_pc() and it is not None and it.pc_case_handler \
                and self.pawn.world is not None:
            self._pc_case_visit_end(it)
            return
        target = None
        if it is not None and it.kind in TRICK_KINDS \
                and it.is_tricked(self.level.items) \
                and self.pawn.world is not None:
            # PlayAngryAnimation(GetTrickedItem(trickItem)) (cs:548, 556-571):
            # a use tricked only through its dependency angers at the
            # dependency — Level102's toilet, fixed by the walk-past
            # surprise, pays the ToiletPaper on the same visit
            target = self._tricked_item(it)
        if target is None and it is not None and pcprofile.is_pc() and not self.pawn.nfh2 \
                and self.role == 'Rottweiler':
            # (his animation as the rush's untricked stay ends: the case's
            # last action's next, as a routine visit's — 103's first aid,
            # put_plaster's ms0)
            self._pc1_stay_pose(it)
        if target is not None:
            done = self._urgent_finished
            if pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler' \
                    and target is it and it.pc_redo_secs:
                # a rush's use is the class's case as a routine visit's is: the
                # steps the case queued behind the fire play after the shout
                # (108's toothbrush on the soil coffee's jump — case 2's
                # brush_teeth and take3 behind its FIRE5; PCRedoSeconds, the
                # stand a routine visit's redo has). The original's run of a
                # plan that goes on past it (armshade): shout2_extra to
                # 254.58, brush_teeth 254.75-258.08, take3, the walk from
                # 258.42 — the port had left at the shout's end
                done = lambda i=it: self._pc_rush_redo(i)
            self.pawn.world.play_angry(self.pawn, target, on_done=done)
        else:
            self._urgent_finished()

    def _pc_rush_redo(self, it):
        """the case's own actions after the fire of a rush's use (the
        station's normal use at the PC's seconds, as the routine visit's
        redo plays it: _pc_use_seconds' PCRedoSeconds), then the urgent's
        end"""
        secs = float(pc_branch_key(self.level.items, it, 'PCRedoSeconds', it.pc_redo_secs))
        pose = (it.pc_pose_after or {}).get('PCRedoSeconds')
        seq = [x for x in it.sequence_for(self.role, False, self.level.items)
               if self.pawn.anim.has(x)]

        def fin():
            self.pawn.anim.time_scale = 1.0
            self.pawn.pc1_pose(pose)
            self._urgent_finished()
        self.state = self.USING
        mobile = self.pawn.anim.sequence_seconds(seq) if seq else 0.0
        lead = secs - 1.0 / pcprofile.TICKS_PER_SECOND
        if lead > pcprofile.TIMER_EPS and not self.pawn.nfh2:
            # the case after the rush sets its ICON in the tick the redo's
            # last step is done in, its GOTO's first move a tick on (108's
            # brush on the original: take3 to 3082, the switch back 3083,
            # ICON coffee 3084, the move 3085)
            self.pawn.world.call_later(lead, self._pc_rush_lead, owner=self.pawn)
        if mobile > 0.0 and secs > 0.0:
            self.pawn.anim.time_scale = pcprofile.Paced(mobile / secs)
            self.pawn.anim.play_sequence(seq, on_end=fin)
        elif secs > 0.0:
            self.pawn._stand()
            self.pawn.world.call_later(secs, fin, owner=self.pawn)
        else:
            fin()

    def _pc_case_visit_end(self, it):
        """the end of a PC case's visit (Item.pc_case_handler): the visit's
        dependency trick pays first — 102's paper, fired in the visit at
        PCFireAt, its step's shout-less tail — then the level class's next
        case asks IsVariant for the stuffed bowl (level_sofa 0x4704e7, after
        its LEAVE; level_piano 0x46ec14) and runs the look handler on it
        (fcn.0047d9e0: StopMsg, the GoToObjX, the doubletake, OBJ2, the
        clean), where the mobile noticed the bowl on his way in"""
        w = self.pawn.world
        dep = self.level.items.get(it.depends_on) if it.depends_on is not None else None

        def stuffed():
            if it.tricked and not it.pc_fired:
                self._pc_case_look(it, self._urgent_finished)
            else:
                self._urgent_finished()
        if dep is not None and dep.tricked:
            w.play_angry(self.pawn, dep, on_done=stuffed)
        else:
            stuffed()

    def _pc_case_look(self, it, done):
        """the look handler a PC case runs on its tricked object
        (fcn.0047d9e0): its list pushed as the case runs, its first element
        after the list's own update and StopMsg (PCReactLead), the GoToObjX
        to the object's hotspot x (PCAlignX, PCFixPoint), the doubletake
        (PCSurpriseSeconds), then the fire, the shout and the clean
        (play_angry; PCFixSeconds, PCReactTail) — as _on_surprise_near plays
        a trigger's. The GoToObjX and the doubletake only when he does not
        stand on the object's hotspot: isActorAtObject (fcn.0047aa90: its
        room and the very point) jumps past both to the OBJ2 (0x47daac-
        0x47dab6 -> 0x47dba5) — the toilet cases' visits end on the bowl's
        hotspot (102's LEAVE to its neighbor_out, 105's GoTo), so their
        stuffed bowl fires on the list's StopMsg (E02: the toilet's `shout`
        icon 2.2 s after the paper's fire, no look between)"""
        w = self.pawn.world
        seq = it.surprise_right if self.pawn.facing == 'Right' else it.surprise_left
        seq = [a for a in seq if self.pawn.anim.has(a)]
        at = self.pawn.pc1_at_point(getattr(it, 'pc_fix_point', None))
        if at:
            seq = []

        def angry():
            self.pawn.anim.time_scale = 1.0
            w.play_angry(self.pawn, it, on_done=done)

        def look():
            if seq:
                pc = getattr(it, 'pc_surprise_secs', None)
                if pc:
                    mobile = self.pawn.anim.sequence_seconds(seq)
                    if mobile > 0.0:
                        self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
                self.pawn.anim.play_sequence(seq, on_end=angry)
            else:
                angry()

        def begin():
            g = self.pawn.pc1_goto_ticks(getattr(it, 'pc_fix_point', None), x_only=True) \
                if getattr(it, 'pc_align_x', False) and not at else None
            if g is not None:
                self.pawn.pc1_stand_at(g[1])
                self.pawn.pc1_pose(g[2])
                self.pawn._stand()
                w.call_later(g[0] / pcprofile.TICKS_PER_SECOND, look, owner=self.pawn)
            else:
                look()
        self.pawn._stand()
        if it.pc_react_lead:
            w.call_later(it.pc_react_lead / pcprofile.TICKS_PER_SECOND, begin, owner=self.pawn)
        else:
            begin()

    def _same_zone_check(self):
        """RoutineActionMove.SameZone (RoutineActionMove.cs:105-128), asked
        on every ActionManager.Update while the urgent MoveAction toward a
        Dog/Chili is active (ActionManager.cs:442-448): once the pawn is in
        the item's zone and not passing a door, the position of that first
        frame (RottPos) and the door he last came through (RottLastDoor,
        Pawn.cs:1644-1647 — the port's rott_last_door) latch, and the run
        switches to the SameZone choreography as soon as he stands at or past
        RottLastDoor.RottweilerExitLocation + RottPos — (0,0) on every door of
        the Dog/Chili levels, so on that very frame, wherever he landed:
        StartAction(SurpriseActionFar) skips the MoveToAction (cs:152, the
        MoveAction stops with Velocity 0 + PauseMovement, RoutineActionMove.
        cs:97-102), the surprise plays on the spot, and Finished + SameZone
        walks him to the pet for the yell (cs:459-481). A neighbour who has
        not passed a door yet has no RottLastDoor: cs:121 throws inside
        Update every frame — the manager is dead (he walks to the pet and
        stands there) until the next StartUrgentAction retargets the
        MoveAction (a Level113 start: he begins in the dog's zone)."""
        it = self.urgent_item
        p = self.pawn
        if it is None or p.zone is None or it.zone != p.zone.pid \
                or p.is_warping:
            return
        if not self._sz_flag:
            self._sz_flag = True
            self._sz_pos = (p.sprite.x, p.sprite.y)
            self._sz_door = p.rott_last_door  # RottLastDoor, RoutineActionMove.cs:119
        if self._sz_door is None:
            self._manager_dead = True
            return
        ex = self._sz_door.rott_exit
        if p.sprite.x >= ex[0] + self._sz_pos[0] \
                and p.sprite.y >= ex[1] + self._sz_pos[1]:
            self._sz_flag = False
            self._sz_watch = False
            self._same_zone = True
            self._same_zone_yelled = False
            p.steps = []
            p.state = p.IDLE
            p.movement_paused = True      # MoveAction.OnActionStopped
            self._urgent_arrived()

    def _same_zone_walk(self):
        """ActiveAction.Finished with SameZone set: walk to the target
        (ActionManager.cs:461-469); the proximity check in tick plays the
        yell when he closes within 0.05"""
        it = self.urgent_item
        if it is None:
            self._urgent_finished()
            return
        self.state = self.MOVING
        self.pawn.movement_paused = False       # Owner.ContinueMovement
        # Owner.MoveToGoal(Item, Zone, TargetLocation, stopAtExitDoor: false)
        # (cs:466) is the plain walk: InUrgentMove drops (Pawn.cs:428-433)
        self.pawn.in_urgent = False
        if not self.pawn.goto_item(it, on_arrive=self._same_zone_yell,
                                   pc1_goto=self.role == 'Rottweiler'):
            self._same_zone_yell()

    def _same_zone_yell(self):
        """RottweilerPositionToDog < 0.05: StopAction and the surprise-left
        yell (ActionManager.cs:470-480)"""
        if self._same_zone_yelled:
            return
        self._same_zone_yelled = True
        it = self.urgent_item
        self.pawn.steps = []
        self.pawn.state = self.pawn.IDLE
        seq = [a for a in (it.surprise_left if it is not None else [])
               if self.pawn.anim.has(a)]
        self.state = self.USING
        secs, self._pc_yell_secs = self._pc_yell_secs, None
        if seq and secs:
            # the PC alarm's `shout0_light` at the pet (PCAlarmShoutSeconds)
            mobile = self.pawn.anim.sequence_seconds(seq)
            if mobile > 0.0:
                self.pawn.anim.time_scale = pcprofile.Paced(mobile / secs)

                def yelled():
                    self.pawn.anim.time_scale = 1.0
                    self._yell_done()
                self.pawn.anim.play_sequence(seq, on_end=yelled)
                return
        if seq:
            self.pawn.anim.play_sequence(seq, on_end=self._yell_done)
        else:
            self._yell_done()

    def _yell_done(self):
        """Rottweiler.OnAnimationSequenceEnded's Angry tail
        (Rottweiler.cs:485-510): a SurpriseSequenceLeft opening on 'Angry'
        resets the SameZone flags, and a tricked DirtyCarpet in the zone gets
        its urgent run — the one OnChangeZone always skips"""
        it = self.urgent_item
        self._same_zone = False
        self._same_zone_yelled = False
        if it is not None and it.surprise_left \
                and it.surprise_left[0] == 'Angry' \
                and self.pawn.zone is not None and self.pawn.world is not None:
            for carpet in self.pawn.world.notice_items.get(
                    self.pawn.zone.pid, ()):
                if carpet.tricked and carpet.name == 'DirtyCarpet' \
                        and carpet.zone == self.pawn.zone.pid:
                    self.pawn.movement_paused = False
                    self.start_urgent(carpet)
                    return
        self._urgent_finished()

    def _urgent_finished(self):
        """ActionManager.StopUrgentAction (ActionManager.cs:586-649): a routine
        item that has already fired is skipped, otherwise the interrupted
        action restarts. MarblesNextAction suppresses the skip and clears
        when the marbles urgent itself ends (cs:614, 642-646)."""
        finished = self.urgent_item
        ua, self._urgent_action = self._urgent_action, None
        kind = ua.get('kind') if ua else None
        w = self.pawn.world
        nfh2 = w is not None and w.woody is not None and w.woody.nfh2
        self.urgent_item = None
        self.pawn.in_urgent = False
        # StopUrgentAction's meter release is !NFH2Path-gated (ActionManager.
        # cs:588-591); a use template's stop sets it through OnUseEnded
        # regardless (Rottweiler.cs:879-892)
        if kind == 'use' or not nfh2:
            self.pawn.can_decrease_angry = True
        toilet_continue = False
        fear_flow = False
        if getattr(self, '_toilet_run', False):
            # Rottweiler.OnUseEnded ends the sickness (cs:879-892) and
            # OnActionStopped drops IsUsingToilet (cs:354-357)
            self._toilet_run = False
            if w is not None and w._pc_end_hook is not None:
                w.pc_end_after('rush')        # the toilet case's StopMsg (PCEndAfter)
            self.pawn.feel_sick = False
            self.pawn.is_using_toilet = False
            toilet_continue = bool(self.pawn.toilet_action.get(
                'continue_to_next'))
            it2 = self.item
            if pcprofile.is_pc() and pcprofile.SEASON2:
                # the PC's rush goes on from the wc to its SHOUT (211:
                # 0x10030dc2's puke, then 0x10030d0f on Olga's fight): the
                # rush's own item, whichever action the routine had reached —
                # the mobile reads the interrupted action's (ActionManager.cs:
                # 597), the fishing rod by then, and loses it
                it2 = next((x for x in self.level.items.values()
                            if x.play_angry_after_toilet), it2)
            if it2 is not None and it2.play_angry_after_toilet \
                    and self.pawn.world is not None and not toilet_continue:
                # StopUrgentAction's after-toilet angry (ActionManager.cs:
                # 597-603): the sweets' postponed rage fires now
                it2.play_angry_after_toilet = False
                it2.fix_item_trick = it2.linked_trick_rush_toilet
                it2.angry_without_animations = False
                if pcprofile.is_pc() and pcprofile.SEASON2 and it2.pc_toilet_place \
                        and self.pawn.zone is not None:
                    # the rush step's GoTo element after the wc's action
                    # leaves him beside it (PCToiletPlace: 211's `beat`,
                    # 495 px and 19 under the floor line, 0x1003102b) in the
                    # `fear` pose: the place the walk step's check finds
                    # him at, the co-actor's fight beside it, the repair's
                    # walk from it
                    px, ph = it2.pc_toilet_place
                    self.pawn._pc_depart = (
                        float(px), float(ph), self.pawn.sprite.x, self.pawn.sprite.y,
                        _PCStartPoint(self.pawn.zone.pid, {self.role: {'x': px, 'px': ph}}))
                    fear_flow = True
                self.pawn.world.play_angry(self.pawn, it2)
        self._same_zone = False
        self._same_zone_yelled = False
        self._sz_watch = False
        self._alarm_use = False
        self.stop_dog_action = True      # ActionManager.cs:596
        if self.role == 'Mother' and self.pawn.world is not None:
            # StopUrgentAction fires the Mother event (ActionManager.cs:592-595)
            self.pawn.world.fire_event('mother_urgent_stop')
        if toilet_continue:
            # ToiletAction.ContinueToNextAfterFinished (Level102): the urgent
            # clears and AdvanceToNextAction advances the routine normally —
            # StopUrgentAction never runs (ActionManager.cs:530-538, 544-548)
            # — nor does its OriginalAction replay
            self._urgent_stack = []
            self._original_action = None
            # the PC's toilet case goes back to the beer: Level_Sofa's case 13
            # pushes the bowl's handler and sets case 2 (ICON beer, the GoTo
            # to it; 0x470532-0x47056b) — the action the rush interrupted,
            # where the mobile's ContinueToNextAfterFinished advances past
            # it to the sofa
            self._pending = 'start' if (pcprofile.is_pc() and not nfh2) else 'advance'
            self.state = self.IDLE
            self._release_at_urgent_stop(ua, finished)
            return
        if self.frozen:
            # a frozen manager swallows the resume (ActionManager.cs:604-606);
            # the Unfreeze that lifts it starts the routine again
            self._urgent_stack = []
            self._original_action = None
            self.state = self.IDLE
            return
        if self._urgent_stack:
            # StopUrgentAction's StartAction(OriginalAction) (cs:647) replays
            # the urgent this one interrupted (see _stash_interrupted_urgent)
            r = self._urgent_stack.pop()
            ua0 = r['ua']
            self.state = self.IDLE
            if r['toilet']:
                self._toilet_run = True   # the ToiletAction restarts (cs:647)
                if self.pawn.toilet_action.get('is_toilet'):
                    self.pawn.is_using_toilet = True   # RoutineActionUse.cs:201-204
            self.start_urgent(r['item'], arrived=r['arrived'],
                              alarm_use=(ua0.get('kind') == 'use'
                                         and r['arrived'] is None),
                              kind=ua0.get('kind'), name=ua0.get('name'),
                              urgent=r['urgent'],
                              postpone_alarm=ua0.get('postpone_alarm'),
                              postpone_alarm_during_use_only=ua0.get(
                                  'postpone_alarm_during_use_only'))
            self._release_at_urgent_stop(ua, finished)
            return
        if finished is not None and finished.name == 'GroundMarbles':
            self.marbles_next = False
        # the branches read ActiveAction.OriginalAction.Item (cs:607-647):
        # the interrupted action's, wherever the routine's index went
        orig, self._original_action = self._original_action, None
        if os.environ.get('NFH_ROUTINE_LOG'):
            oi = self.level.items.get(orig.get('item')) if orig and orig.get('item') is not None else None
            print('routine %s t=%.1f urgent end kind=%s finished=%s index=%s original=%s got_tricked=%s go_next=%s marbles_next=%s' % (
                self.role, getattr(self.pawn.world, 'time', 0.0), kind, getattr(finished, 'name', None), self.index,
                getattr(oi, 'name', None), getattr(oi, 'got_tricked', None), getattr(oi, 'go_next_action', None), self.marbles_next), file=sys.stderr)
        it = self.level.items.get(orig['item']) \
            if orig is not None and orig.get('item') else self.item
        linked = self.level.items.get(it.linked_item_trick) \
            if it is not None and it.linked_item_trick else None
        replay = False
        pc_go = False
        rush_done = (ua or {}).get('name') == 'toilet' and pcprofile.is_pc() and not nfh2
        rush_from = self._pc_rush_from if rush_done else None
        if rush_done:
            self._pc_rush_from = None
        rush_next = finished.pc_rush_next if (finished is not None and kind == 'use'
                                              and pcprofile.is_pc() and not nfh2) else None
        if rush_next:
            # a rush's use is the level class's own case, and the class goes
            # on in its case order, whatever the routine had reached
            # (PCRushNext: 108's toothbrush after the soil coffee — case 5's
            # tricked branch yields to case 6, ICON toothbrush and the GOTO,
            # 0x45d722; case 2's both arms to 3, the coffee again: the
            # original's run past it has the coffee's icon at 258.50 after
            # the brush, a whole coffee, then the can and the deck chair —
            # where the mobile restarts the action the rush interrupted, or
            # skips it if its trick has fired)
            self._pc_next_tricked(rush_next)
            self._pending = 'advance'
        elif kind == 'hit_pawn' and pcprofile.is_pc() and nfh2 and orig is not None \
                and not any(a is orig for a in self.actions):
            # the action her hit interrupted is no longer in her list — the
            # trick's own behaviour cut it (214's bouquet strips Olga's
            # glass and perch, Item.FishPlantBehavior): on the PC her
            # script goes on from the fight to its next step, the shower
            # (GameLogic's Olga, ship4: the fight done in 6304 and her first
            # move to the shower in 6305 on the original), where the mobile
            # walks her back to the glass first
            self._pending = 'advance'
            pc_go = True
        elif it is not None and it.skip_action:
            # StopUrgentAction's SkipAction arm (ActionManager.cs:608-613):
            # a wiped drawing skips its own redo
            self._pending = 'skip'
        elif rush_done and it is not None and it is rush_from:
            # a rush is the level class's own cases, ending in the yield to
            # the case after the tricked station's: the station whose trick
            # sent him is passed where the routine still stands on it (103's
            # letter box: case 6's tricked arm -> 7, 8, the first aid -> 1)
            self._pending = 'skip'
        elif it is not None and it.got_tricked and not self.marbles_next and \
                it.name not in ('WateringCan', 'ValveHot', 'ValveMain') \
                and not (kind == 'surprise_near' and pcprofile.is_pc() and not nfh2) \
                and not rush_done \
                and not (pcprofile.is_pc() and it.pc_redo_after_urgent):
            # (... and where the routine had gone on already, that next
            # action runs whether its own trick has fired or not: 106's
            # candy, case 4's tricked arm -> 16, the toilet's cases -> 5. The
            # original's run past it (armm1): the candy 286.42, the toilet
            # 290.08-309.67, ICON milk_bottle 312.58 and kit/milkbottle
            # make_pudding 329.08, the foam pudding's own trick fired at
            # 201.6 — where the mobile skips a GotTricked action)
            # (the PC's walk-by is a trigger: the level class's handleTrigger
            # re-runs the interrupted case — Level_Laundry's 0x454726 sets
            # the case to the one last run — and that case decides on its own
            # objects: 109's key board, emptied by Woody, is walked to again
            # and plays its `surprise` branch, Level_Pig 0x46a109, as E09
            # shows after the bedroom banana)
            # the skip goes straight to StartAction, without the
            # StartNextAction extras (ActionManager.cs:614-619). GotTricked
            # is the sticky "its trick has fired on him" mark (Item.cs:836-
            # 838), not the armed state: the expander and weights Badinfos
            # chains after the marbles and the trap on E12, the shotgun on
            # E14, are unfired at the walk-by (got_tricked False in the
            # port's routine log), so the PC neighbour going back to them
            # is this same rule, not an exception to it; the pudding of
            # Level106, fired at [2], is skipped at [6] after the candy's
            # toilet rush on both profiles (docs/PC_FIDELITY.md §7)
            self._pending = 'skip'
        elif it is not None and it.go_next_action and not self.marbles_next:
            # Item.GoNextAction (ActionManager.cs:620-626)
            it.go_next_action = False
            self._pending = 'skip'
        elif it is not None and linked is not None and linked.tricked \
                and it.name == 'MechanicalBullWait':
            # the bull-wait double skip (ActionManager.cs:627-639)
            if self.actions:
                cur = self.index % len(self.actions)
                if cur >= len(self.actions) - 1 or cur + 2 > len(self.actions) - 1:
                    self.index = 0
                else:
                    self.index = cur + 2
            self._pending = 'start'
        else:
            self._pending = 'start'
            replay = True
            # (the PC's case plays the fired station again after the urgent —
            # PCRedoAfterUrgent, the skip above passed: 105's piano after the
            # toilet rush. It is the station's case from its top — ICON piano
            # 0x46d728, the GOTOENTER, the ENTER — so its stay is the visit's
            # own, the class's arm for the state it finds: the original's
            # run, the ENTER at 2192, play_piano_noangry, the first move at
            # 2270, 78 ticks; read as the repair's redo, PCRedoSeconds, it
            # was 75)
        if replay and orig is not None and orig is not self._entry():
            # StartAction(ActiveAction.OriginalAction) (cs:647) restarts the
            # interrupted action itself, not the routine's current entry:
            # Level214's tricked bouquet strips Olga's Glass and BirdPerch
            # and steps her index to the Shower while her HitPawn urgent
            # runs (Item.FishPlantBehavior, Item.cs:2388-2396), and she
            # still walks back to the glass for one more cycle of her pose
            # before AdvanceActionIndex sends her to the shower (bench,
            # Level214 at 323.2-326.2 s of level time)
            self._override = orig
        self.state = self.IDLE
        pend_go = 'advance'
        place, self.pawn.pc_hit_place = getattr(self.pawn, 'pc_hit_place', None), None
        if not pc_go and kind == 'hit_pawn' and pcprofile.is_pc() and pcprofile.SEASON2 and nfh2 \
                and self._pending in ('start', 'skip') and place is not None:
            # (... and back to the action the fight interrupted the same way:
            # 210's Mother from the elephant to her chair — the fight done
            # in 5393 on the original, ICON deckchair and her GoTo there,
            # the first move in 5394, 142 ticks through the bar's door)
            pc_go, pend_go = True, self._pending
        if pc_go:
            # her step runs in the fight's done tick and its GoTo's first
            # move is the next: a tick's stand, then the walk — from the
            # fight's place, his x less or plus the gap at his height
            # (fcn.1000e601), as from a station (_pc_departure_step)
            tp, self._pc_hit_by = getattr(self, '_pc_hit_by', None), None
            dep = getattr(tp, '_pc_depart', None) if tp is not None else None
            if isinstance(place, (list, tuple)) and self.pawn.zone is not None:
                # (her own action's place: 207's lift, from the destroyed
                # castle's `olga` hotspot — the lift done in 4203 on the
                # original, her first move in 4204, 166 ticks to her mat)
                self.pawn._pc_depart = (float(place[0]), float(place[1]), self.pawn.sprite.x,
                                        self.pawn.sprite.y, _PCStartPoint(self.pawn.zone.pid))
            elif dep is not None and self.pawn.zone is not None and tp.zone is self.pawn.zone:
                gap = pcprofile.S2_FIGHT_GAP
                x = dep[0] - gap if self.pawn.sprite.x <= tp.sprite.x else dep[0] + gap
                self.pawn._pc_depart = (x, dep[1], self.pawn.sprite.x, self.pawn.sprite.y,
                                        _PCStartPoint(self.pawn.zone.pid))
            self._pending = None
            self.state = self.USING
            self.timer = 0.0
            self.pawn._stand()

            def go():
                self._pending = pend_go
                self._take_pending()
            # (set in her pawn's tick, before the routine's own of this
            # frame — which counts it: a frame over the tick)
            self.pc_hold = 1.0 / pcprofile.TICKS_PER_SECOND + pcprofile.GameClock.STEP
            self.pc_hold_cb = go
        if fear_flow and self.pawn.movement_paused and self._wait_in_fear_done is None:
            # the PC's rush is its trick's own steps on to the hurt step,
            # the fight's SHOUT and the repair (211: 0x10030dc2, 0x10030d0f,
            # 0x10030b9d), and the script's next step runs as that flow
            # ends — the action the mobile restarts right here
            # (ActionManager.cs:647), its movement held by the WaitInFear.
            # The start is parked for the flow's end: its GoTo is pushed
            # then, from where the repair left him (ICON fishing and the
            # goto in 3512 at the repaired sign on the original, the first
            # move in 3513)
            pend, self._pending = self._pending, None
            self._pc_fear_start = pend
            self.state = self.USING
            self.timer = 0.0

            def start():
                self._pc_fear_start = None
                self._pending = pend
            self._wait_in_fear_done = start
        self._release_at_urgent_stop(ua, finished)

    def _release_at_urgent_stop(self, ua, finished):
        """the parked-run checks each urgent template's OnActionStopped runs
        when the resumed action starts: RoutineActionSurpriseFar's
        CheckPendingAlarm (RoutineActionSurpriseFar.cs:66-71); the use
        templates' CheckSurpriseActionFar + CheckPendingAlarm
        (RoutineActionUse.cs:358-362 — the AlarmAction, the ToiletAction and
        the UseFixingItemAction, whose own check is deferred behind the
        Return leg it queues right after it, RoutineActionUseFixingItem.cs:
        63-73 -> the Return's OriginalAction). Called after `_pending` is
        set so the released run resumes at the chosen action. The stopping
        template is still the CurrentAction the checks read (ActionManager.
        cs:157-170 stop it before replacing it), so IsAlarmPostponed is
        evaluated over it — unless CheckSurpriseActionFar just started the
        alerter run, whose move is what CheckPendingAlarm then sees."""
        if self.role != 'Rottweiler' or ua is None:
            return
        kind = ua.get('kind')
        w = self.pawn.world
        if kind == 'surprise_near' and pcprofile.is_pc() and w is not None \
                and w.woody is not None and not w.woody.nfh2:
            # the PC's walk-by is a trigger's handler list on top of the level
            # class; a behaviour posted meanwhile (the ringing phone's) stays
            # pending until every job above the class is abortable and is
            # then taken (fcn.00448180 -> fcn.00447d90): the class's next
            # GOTO after the list carries the flag (the cases' GoTos pass 1)
            # — 105's phone rung during the picture's reaction is answered
            # on the way to the plant (E05: rung 125.8, paid 139.4), where
            # the mobile's walk-by end checks nothing and the tricked plant
            # postponed it past the loo
            self._check_pending_alarm(False)
            return
        if kind == 'surprise_far':
            self._check_pending_alarm(self._template_postponed(ua, finished))
        elif kind in ('use', 'return'):
            started = self._check_surprise_far()
            self._check_pending_alarm(
                None if started else self._template_postponed(ua, finished))

    def _check_surprise_far(self):
        """Rottweiler.CheckSurpriseActionFar (Rottweiler.cs:1139-1148): a
        parked alerter/notice run starts now — no gate of its own"""
        if self.pending_surprise is None:
            return False
        it, self.pending_surprise = self.pending_surprise, None
        self.start_urgent(it)             # StartSurpriseActionFar (cs:1150)
        return True

    def _check_pending_alarm(self, postponed=None):
        """Rottweiler.CheckPendingAlarm (Rottweiler.cs:231-240): the parked
        phone alarm starts when nothing postpones it and no door is being
        passed — as MoveToAlarm, i.e. the AlarmAction's full use"""
        if postponed is None:
            postponed = self.is_alarm_postponed()
        if self.pending_alarm is None or postponed or self.pawn.is_warping:
            return False
        it, self.pending_alarm = self.pending_alarm, None
        self.move_to_alarm(it)
        return True

    def move_to_alarm(self, item):
        """Rottweiler.MoveToAlarm (Rottweiler.cs:869-877): the AlarmAction
        urgent — a RoutineActionUse whose arrival answers the phone; the
        CabinPhone hack sets its Urgent flag for good (cs:872-875)"""
        if item.name == 'CabinPhone':
            self._alarm_urgent = True
        tpl = self.pawn.alarm_action
        self.start_urgent(item, alarm_use=True, kind='use', name='alarm',
                          urgent=self._alarm_urgent,
                          postpone_alarm=tpl.get('postpone_alarm'),
                          postpone_alarm_during_use_only=tpl.get(
                              'postpone_alarm_during_use_only'))

    # -- the fixing-tool run (Rottweiler.RunToFixingItem and the Grab /
    #    UseFixingItem / Return action chain) ------------------------------
    def _fixing_dispatch(self, it):
        """Item.RottweilerUse's FixingItem head (Item.cs:847-852): a raw-
        Tricked neutral (or ForceUseFixingItem) item with empty hands starts
        the fetch; True means the use itself must not continue. The urgent
        path reaches it too — the urgent action is a RoutineActionUse, so its
        OnActionStarted also calls Item.Use."""
        w = self.pawn.world
        if w is None or not it.tricked or it.fixing_item is None:
            return False
        if self.pawn.fixing_item is not None:
            return False
        neutral = it.kind in TRICK_KINDS and it.neutral       # Item.IsNeutral
        if not (neutral or it.force_use_fixing_item):
            return False
        tool = self.level.items.get(it.fixing_item)
        if tool is None:
            return False
        it.got_tricked = True                                 # Item.cs:838
        self.run_to_fixing_item(tool, w._tricked_item_to_fix(it))
        return True

    def _pc_tool_pace(self, seq, secs):
        """under the profile a fixing tool's step lasts its PC action's
        seconds — the tool's PCGrabSeconds, PCUseSecondsTricked,
        PCFixUseSeconds or PCReturnSeconds (tools/pcref/pc_reactions.py's
        `tool`: the take, the stand at the target, the use after the repair,
        the give) — the mobile clips at that pace (AnimPlayer.time_scale,
        reset by the step's end)"""
        self.pawn.anim.time_scale = 1.0
        if secs and seq and pcprofile.is_pc() and pcprofile.rule('durations'):
            mobile = self.pawn.anim.sequence_seconds(seq)
            if mobile > 0.0:
                self.pawn.anim.time_scale = pcprofile.Paced(mobile / float(secs))

    def _pc1_part_pose(self, it, key, secs):
        """his animation after a part of a Season 1 trick's flow that played
        (`secs` > 0): its last record's next (PCPoseAfter[key]; not known
        without it) — a part the case plays none of leaves it"""
        if it is not None and secs and float(secs) > 0.0:
            self.pawn.pc1_pose((getattr(it, 'pc_pose_after', None) or {}).get(key))

    def run_to_fixing_item(self, tool, tricked):
        """Rottweiler.RunToFixingItem (Rottweiler.cs:1077-1082): shift the
        tricked item's stand spot by DeltaFixLocation, wire the chain, and
        run to the tool as an urgent action."""
        tricked.dx += tricked.delta_fix_x
        tricked.dy += tricked.delta_fix_y
        self._fix_tool = tool
        self._fix_target = tricked
        self._fix_redo = False
        g = self.pawn.grab_action            # the RoutineActionGrab template
        self.start_urgent(tool, arrived=self._grab_arrived, kind='grab',
                          urgent=g.get('urgent'),
                          postpone_alarm=g.get('postpone_alarm'))

    def _grab_arrived(self):
        """RoutineActionGrab.OnActionStarted -> OnSequenceEnded: play the
        GrabSequence, hide the tool, carry it, hop to the tricked item."""
        seq = [x for x in self.pawn.grab_action.get('sequence', [])
               if self.pawn.anim.has(x)]
        self.state = self.USING
        tool = self._fix_tool
        g = getattr(tool, 'pc_grab_secs', None)
        if g is not None and tool.pc_grab_secs_tricked is not None and tool.tricked \
                and not (tool.kind in TRICK_KINDS and tool.neutral):
            # the tricked tool's arm of the case, its own list (PCGrabSecondsTricked)
            g = tool.pc_grab_secs_tricked
        self._pc_tool_pace(seq, g)
        w = self.pawn.world
        if g and seq and w is not None and pcprofile.is_pc() and pcprofile.rule('durations') \
                and not self.pawn.nfh2 and not pcprofile.SEASON2 \
                and tool.pc_tool_use_secs is not None and float(tool.pc_tool_use_secs) == 0.0 \
                and tool.pc_return_secs is not None and float(tool.pc_return_secs) == 0.0 \
                and self._fix_target is tool:
            # a case that ends with the tool's own action (113's valves: the
            # switch, no use and nothing to bring back): the next case's ICON
            # in the tick of its last step, that case's GOTO a tick on. The
            # original's run: bas/valve_on switch_off called in 1377, ICON
            # fuse in 1384, the first move in 1385
            lead = float(g) - 1.0 / pcprofile.TICKS_PER_SECOND

            def icon():
                ic = self._pc_peek_icon(None)
                if ic is not None:
                    self.pc_shout_icon = ic
            if lead > pcprofile.TIMER_EPS:
                w.call_later(lead, icon, owner=self.pawn)

        def grabbed():
            self.pawn.anim.time_scale = 1.0
            tool = self._fix_tool
            self._pc1_part_pose(tool, 'PCGrabSeconds', 1.0 if g is None else g)
            if tool is not None and tool.sprite is not None:
                tool.sprite.hidden = True    # SetActiveObjectHidden(true)
            self.pawn.fixing_item = tool     # Rottweiler.FixingItem = Item
            u = self.pawn.use_fixing_action  # RoutineActionUseFixingItem, a
            self.start_urgent(self._fix_target,  # RoutineActionUse subclass
                              arrived=self._use_fixing_arrived, kind='use',
                              name='use_fixing', urgent=u.get('urgent'),
                              postpone_alarm=u.get('postpone_alarm'))
        if seq:
            self.pawn.anim.play_sequence(seq, on_end=grabbed)
        else:
            grabbed()

    def _use_fixing_arrived(self):
        """RoutineActionUseFixingItem.TryUseFixingItem: a tricked (non-neutral)
        tool fires its own trick first and the action redoes (RedoAction);
        else the target gets CanFix=true, FuckedUp=false, TryFix, and the
        UseFixingItemSequence plays."""
        w = self.pawn.world
        tool = self.pawn.fixing_item
        tgt = self._fix_target
        if w is None or tgt is None:
            self._urgent_finished()
            return
        if tool is not None and tool.tricked and \
                not (tool.kind in TRICK_KINDS and tool.neutral):
            tool.got_tricked = True
            # FixingItem.Use -> RottweilerUse plays the tool's tricked use
            # first (Item.cs:894-908); the angry flow rides its end through
            # StopAction's postpone, and RedoAction then re-enters here
            seq = [x for x in tool.sequence_for('Rottweiler', True,
                                                self.level.items)
                   if self.pawn.anim.has(x)]

            def angry():
                self.pawn.anim.time_scale = 1.0
                self._fix_redo = True      # RedoAction re-enters after the angry
                w.play_angry(self.pawn, tool, on_done=self._use_fixing_arrived)
            self.state = self.USING
            # the PC case's stand at the target (111's vacuum_hole and its
            # explode clip) and the fire before that clip (FIRE5, PCFireAt) —
            # a tool pc_reactions.py maps as one (PCGrabSeconds); another
            # tool's PCUseSecondsTricked is its own station's stand
            pc_tool = tool.pc_grab_secs is not None
            self._pc_tool_pace(seq, tool.pc_use_secs_tricked if pc_tool else None)
            if pcprofile.is_pc() and pc_tool and tool.pc_fire_at is not None \
                    and not tool.pc_fired:
                if float(tool.pc_fire_at) > 0.0:
                    self.pc_fire_at = float(tool.pc_fire_at)
                    self.pc_fire_item = tool
                    self._pc_fire_frame = pcprofile.FRAME
                else:
                    w.s1_fire(self.pawn, tool)
            if seq:
                self.pawn.anim.play_sequence(seq, on_end=angry)
            else:
                angry()
            return
        tgt.can_fix = True
        tgt.fucked_up = False
        w._try_fix(tgt)
        seq = [x for x in self.pawn.use_fixing_action.get('sequence', [])
               if self.pawn.anim.has(x)]
        self.state = self.USING
        # the PC case's use at the target: after the tricked branch's repair
        # the actions that follow it (111's vacuum2; 110's case has none —
        # PCFixUseSeconds 0 drops the clip), of a sound tool the normal
        # branch's action (the vacuum, the extinguish; 113's valves have
        # none past the switch — PCToolUseSeconds 0)
        redo = getattr(self, '_fix_redo', False)
        self._fix_redo = False
        secs = None
        if tool is not None and tool.pc_grab_secs is not None and pcprofile.is_pc():
            secs = tool.pc_fix_use_secs if redo else tool.pc_tool_use_secs
            if secs is not None and float(secs) == 0.0:
                seq = []
        self._pc_tool_pace(seq, secs)
        tail = tool is not None and not redo and pcprofile.is_pc() \
            and tool.pc_tool_shout is not None

        def repaired():
            self.pawn.anim.time_scale = 1.0
            self._pc1_part_pose(tool, 'PCToolRepair', tool.pc_tool_repair)
            self._fixing_done()

        def shouted():
            # the check StopMsg (0x46076c) — a level whose last step skipped its
            # own ends here (PCEndAfter 'tool') — then the repair and the switch
            self.pawn.anim.time_scale = 1.0
            self._pc1_part_pose(tool, 'PCToolShout', tool.pc_tool_shout)
            w.pc_end_after('tool', tgt)
            fix = [x for x in [tgt.fix_animation] if x and self.pawn.anim.has(x)]
            self._pc_tool_pace(fix, tool.pc_tool_repair)
            lead = float(tool.pc_tool_repair or 0.0) - 1.0 / pcprofile.TICKS_PER_SECOND
            if lead > pcprofile.TIMER_EPS and not self.pawn.nfh2 and not pcprofile.SEASON2:
                # (the next case's ICON in the tick of the list's last step:
                # ICON plant at 1319, the walk from 1320)
                def icon():
                    ic = self._pc_peek_icon(None)
                    if ic is not None:
                        self.pc_shout_icon = ic
                w.call_later(lead, icon, owner=self.pawn)
            if fix:
                self.pawn.anim.play_sequence(fix, on_end=repaired)
            else:
                self.pawn._stand()
                w.call_later(float(tool.pc_tool_repair or 0.0), repaired, owner=self.pawn)

        def used():
            self.pawn.anim.time_scale = 1.0
            if secs is not None:
                self._pc1_part_pose(tool, 'PCFixUseSeconds' if redo else 'PCToolUseSeconds', secs)
            elif seq:
                self.pawn.pc1_pose(None)      # the mobile's clips: not known
            if tail:
                # the case's shout after the sound tool's use (PCToolShout:
                # the state message and shout0_medium) at the angry's pace
                shout = [x for x in [tgt.angry_hard] if x and self.pawn.anim.has(x)]
                self._pc_tool_pace(shout, tool.pc_tool_shout)
                if shout:
                    self.pawn.anim.play_sequence(shout, on_end=shouted)
                else:
                    self.pawn._stand()
                    w.call_later(float(tool.pc_tool_shout), shouted, owner=self.pawn)
                return
            self._fixing_done()
        if seq:
            self.pawn.anim.play_sequence(seq, on_end=used)
        else:
            used()

    def _fixing_done(self):
        """RoutineActionUseFixingItem.StopAction clears Rottweiler.FixingItem;
        OnActionStopped starts the Return urgent when ShouldReturnFixingItem
        (its Item is pre-serialized to the tool)."""
        self.pawn.fixing_item = None
        tool = self._fix_tool
        if pcprofile.is_pc() and tool is not None and tool.pc_grab_secs is not None \
                and tool.pc_return_secs is not None and float(tool.pc_return_secs) == 0.0:
            # the PC case keeps the tool (110's case 9 takes the extinguisher
            # and gives nothing back): no walk back, the tool stays taken
            self._fix_tool = self._fix_target = None
            self._urgent_finished()
            return
        if self.pawn.use_fixing_action.get('should_return') \
                and self._fix_tool is not None:
            # RoutineActionReturn: its Urgent is never serialized — a walk
            self.start_urgent(self._fix_tool, arrived=self._return_arrived,
                              kind='return', urgent=self.pawn.use_fixing_action
                              .get('return_urgent'))
        else:
            self._fix_tool = self._fix_target = None
            self._urgent_finished()

    def _return_arrived(self):
        """RoutineActionReturn: the ReturnSequence, then the tool reappears
        (SetObjectHidden(false)) and the routine resumes."""
        seq = [x for x in self.pawn.use_fixing_action.get('return_sequence', [])
               if self.pawn.anim.has(x)]
        self.state = self.USING
        self._pc_tool_pace(seq, getattr(self._fix_tool, 'pc_return_secs', None))
        r = getattr(self._fix_tool, 'pc_return_secs', None)
        w = self.pawn.world
        if r and seq and w is not None and pcprofile.is_pc() and pcprofile.rule('durations') \
                and not self.pawn.nfh2 and not pcprofile.SEASON2:
            # the case's end: the ICON of the case the class runs next in
            # the tick of its last step, that case's GOTO a tick on (111's
            # vacuum on the original: the give's 5 from 6821, the closing
            # message 6826, case 23 6827, ICON ironing 6828 — case 7 again,
            # the one the carpet's trigger cut in — and the first move 6829)
            lead = float(r) - 1.0 / pcprofile.TICKS_PER_SECOND
            if lead > pcprofile.TIMER_EPS:
                w.call_later(lead, self._pc_resume_lead, owner=self.pawn)

        def returned():
            self.pawn.anim.time_scale = 1.0
            tool = self._fix_tool
            r = getattr(tool, 'pc_return_secs', None)
            self._pc1_part_pose(tool, 'PCReturnSeconds', 1.0 if r is None else r)
            if tool is not None and tool.sprite is not None:
                tool.sprite.hidden = False
            self._fix_tool = self._fix_target = None
            self._urgent_finished()
        if seq:
            self.pawn.anim.play_sequence(seq, on_end=returned)
        else:
            returned()

    def _pc_resume_lead(self):
        """the ICON of the case a trigger's handler gives the class back to:
        the interrupted one's again (Level_Laundry's handleTrigger, 0x454726,
        sets the case to the one last run; its case 23 the way back) — the
        urgent this one cut in, else the routine's action it interrupted"""
        if self._urgent_stack:
            r0 = self._urgent_stack[-1]
            rit = r0.get('item')
            if (r0.get('ua') or {}).get('kind') == 'use' and rit is not None and rit.kind != 'Alerter':
                self.pc_shout_icon = rit.bubble_icon_active or rit.bubble_icon
            return
        orig = self._original_action
        it0 = self.level.items.get(orig['item']) if orig is not None and orig.get('item') else self.item
        if it0 is None:
            return
        ic = self._pc_visit_icon(it0, it0.pc_use_visit)
        self.pc_shout_icon = ic if ic is not None else (it0.bubble_icon_active or it0.bubble_icon)

    def hear_alerter(self, alerter_item, triggered_by_woody):
        """Rottweiler.HearAlerter (Rottweiler.cs:265-301)"""
        if self.moving_to_alarm():
            return
        postponed = self.is_alarm_postponed()
        if postponed and self.state == self.MOVING:
            # cs:272's exception for a tricked current item dereferences
            # ActionManager.CurrentAction.Item — the interposed MoveAction's,
            # which nothing ever sets (ActionManager.cs:23): the original
            # throws out of Alerter.CoRoutineRottweilerHearAlerter
            # (Alerter.cs:116-120) and this bark is lost — neither started
            # nor parked
            return
        # the CurrentAction's item: the urgent template's or the routine's
        cur = self.urgent_item if self._urgent_action is not None else self.item
        if not self._passing_or_portal() and \
                (not postponed or (cur is not None and cur.tricked)):
            if self.pawn.alarm_postponed:
                # Rottweiler.cs:274-278: a PostponeAlarm (SurpriseNear,
                # WaitInFear, a behavior) parks it — PostponeAlerterAction
                self.pending_surprise = alerter_item
                return
            if self.state == self.MOVING:
                self.start_urgent(alerter_item)
                return
            if cur is not None and cur.name != 'Bed':   # cs:285-289
                self.was_alerted = alerter_item     # consumed when he moves
            if self.pawn.animal_tutorial:
                w = self.pawn.world
                ls = getattr(w, 'level_script', None) if w is not None else None
                wait = getattr(ls, 'pc_nb_wait', None)
                left = wait() if wait is not None else 0.0
                if left > 0.0:
                    # the PC's tutorial_3: his start job heads his queue
                    # (pcprofile.S1_START_TICKS) — the dog's alarm reaches his
                    # script in the pass after it (TutorialPCS1.pc_nb_wait)
                    w.call_later(left, lambda: self.hear_alerter(alerter_item, triggered_by_woody), owner=self.pawn)
                    return
                # Intro103's frozen tutorial neighbour: Unfreeze and run
                # (Rottweiler.cs:290-295; CheckHiddenItem is a no-op here,
                # HideObjectDuringUse being unported)
                self.frozen = False
                self.start_urgent(alerter_item)
        else:
            self.pending_surprise = alerter_item    # PostponeAlerterAction

    def _update_walking(self):
        """Rottweiler.UpdateWalking (Rottweiler.cs:833-849): a tricked
        NoticeWhenWalkNearby item within NoticeWhenNearTrickedDistance slips
        (CauseSlip -> FallAction) or startles (SurpriseActionNear) — both are
        RoutineActionSurpriseNear instances. WalkOnPath calls it on every
        walk (Pawn.cs:981) — an urgent run included: the near surprise then
        interrupts the run and StartUrgentAction chains the run as its
        OriginalAction (ActionManager.cs:715-718), replayed at its end —
        Level102's toilet rush passes the tricked toilet on the way. No
        break: every item in range fires, the last one standing."""
        w = self.pawn.world
        if w is None or self.pawn.zone is None:
            return
        for it in list(w.near_items.get(self.pawn.zone.pid, ())):
            if it.tricked and self._near_hit(it):
                self._on_surprise_near(it)

    def _near_hit(self, it):
        """the walk-by notice's test: the pawn within the item's reach
        (_notice_distance) — under the profile's Season 1 a station's nearobj
        trigger on the PC's geometry: |his x - the object's `neighbor`
        hotspot x| < 15 px in its room (fcn.00471bc0; PCFixPoint), his x the
        mover's on the leg he walks (Pawn.pc1_point_now) — the mobile item's
        place mapped into the PC room is 6-61 px off the PC object's (103's
        toilet 38, 113's trap 61) — and a floor trick's where Woody laid it
        (_pc_floor_point; since 2026-10-11, the mobile sprite's x against
        the click's before, where the mobile walk's place — a door's, the
        zone's — is up to 20 px off the PC mover's); he stands on that point
        as the handler takes over (its GoToObjX walks from there)"""
        p = self.pawn
        fp = None
        if self._pc_nearobj(it) and not p.nfh2:
            fp = self._pc_floor_point(it) if it.is_floor else getattr(it, 'pc_fix_point', None)
        if fp:
            here, room = p.pc1_point_now()
            if here is not None and (len(fp) < 3 or fp[2] == room):
                if abs(here[0] - fp[0]) < pcprofile.S1_NEAROBJ_PX:
                    p.pc1_stand_at(here)
                    return True
                return False
        return abs(p.sprite.x - it.target_x) < self._notice_distance(it)

    def _pc_floor_point(self, it):
        """a Season 1 floor trick's nearobj point [x, y, room]: game.exe
        creates the object where Woody lays it, its `woody` hotspot on his
        place — the click's, mapped into the zone's room (Pawn._pc1_map, as
        his walk to it is) — and the trigger tests its `neighbor` hotspot
        (PCNearDx: the marbles' 25 px on; the soap's, the banana's and the
        skate's 0); None where the zone has no PC room"""
        z = self.level.zone_by_pid(it.zone) if self.level is not None else None
        r = getattr(z, 'pc_walk_room', None) if z is not None else None
        if r is None:
            return None
        at = self.pawn._pc1_map(z, it.target_x, self.pawn.floor_y(z))
        return [at[0] + it.pc_near_dx, at[1], r['room']]

    def _notice_distance(self, it):
        """the walk-by notice's reach: the pawn's NoticeWhenNearTrickedDistance
        (0.1 u), under the profile a Season 1 floor trick's nearobj trigger —
        15 px (pcprofile.S1_NEAROBJ_PX, fcn.00471bc0)"""
        if self._pc_nearobj(it):
            return pcprofile.S1_NEAROBJ_PX / pcprofile.PX_PER_UNIT
        return self.pawn.notice_near_distance

    def _pc_nearobj(self, it):
        """a walk-by item that is a nearobj trigger of the level's trigger.xml
        under the profile: Season 1's floor tricks and the stations of
        pcprofile.S1_NEAROBJ_ITEMS, Season 2's S2_NEAROBJ_ITEMS"""
        if not pcprofile.is_pc():
            return False
        if self.pawn.nfh2:
            return it.name in pcprofile.S2_NEAROBJ_ITEMS
        return it.is_floor or it.name in pcprofile.S1_NEAROBJ_ITEMS

    def _pc_notice_standing(self):
        """game.exe tests its nearobj triggers on every tick wherever he
        stands (fcn.00472390 over fcn.00471bc0; GameLogic.dll the same,
        fcn.1003f573), not only on a walk's: a Season 1 floor trick or a
        trigger.xml station (_pc_nearobj; Season 2's electrified tap)
        tricked within reach of him standing is noticed as the condition
        turns true (the trigger's flag 2: once until he is out of reach
        again) — not in his hideout (flag 4: 109's bed, Season 2's
        pc_flag4)"""
        w = self.pawn.world
        if w is None or self.pawn.zone is None or self.pawn.pc_bed \
                or (self.pawn.nfh2 and self.pawn.pc_flag4):
            self._pc_near_in = set()
            return
        inside = set()
        hit = None
        for it in list(w.near_items.get(self.pawn.zone.pid, ())):
            if self._pc_nearobj(it) and it.tricked and self._near_hit(it):
                inside.add(id(it))
                if hit is None and id(it) not in self._pc_near_in:
                    hit = it
        self._pc_near_in = inside
        if hit is not None:
            self._on_surprise_near(hit)

    def _pc_near_waiting(self, but=None):
        """another nearobj trigger's trick within his reach as he stands,
        not noticed yet (_pc_notice_standing's test): its handler runs
        next"""
        w = self.pawn.world
        if w is None or self.pawn.zone is None:
            return False
        return any(it is not but and id(it) not in self._pc_near_in
                   and self._pc_nearobj(it) and it.tricked and self._near_hit(it)
                   for it in w.near_items.get(self.pawn.zone.pid, ()))

    def _on_surprise_near(self, it):
        """Rottweiler.OnSurpriseNear / OnFall -> StartUrgentAction ->
        RoutineActionSurpriseNear.OnActionStarted (cs:12-37): pause, postpone
        the alarm, and the facing-matched surprise sequence shifted by
        SurpriseDeltaLocation."""
        self.pc_walkby_icon = self._pc_shown_icon() \
            if pcprofile.is_pc() and not pcprofile.SEASON2 else None
        if self._urgent_action is not None:
            # the run it lands on becomes its OriginalAction (cs:679-718) —
            # unless that is a SurpriseNear itself (cs:681-691)
            self._stash_interrupted_urgent('surprise_near')
        if self._urgent_action is None:
            self._original_action = self.action   # cs:715-718
        if os.environ.get('NFH_ROUTINE_LOG'):
            nm = lambda e: self.level.items.get(e['item']).name if e and e.get('item') is not None and self.level.items.get(e['item']) else None
            print('routine %s t=%.1f surprise_near item=%s index=%s action=%s active=%s override=%s original=%s running=%s' % (
                self.role, getattr(self.pawn.world, 'time', 0.0), it.name, self.index, nm(self.action), nm(self._active),
                nm(self._override), nm(self._original_action), (self._urgent_action or {}).get('kind')), file=sys.stderr)
        self.urgent_item = it
        self._urgent_handler = None
        if self.pawn.world is not None:
            self.pawn.world.pc_trick_pan_start(self.pawn)    # (the walk-by handlers' head: game.exe 0x47d154 and its kin)
        self.pc_hold = 0.0                    # a held station yields to the surprise
        self.pc_fire_at = 0.0; self.pc_fire_item = None
        self.pc_credit_timer = 0.0; self.pc_credit_item = None
        self.pc_credit2_timer = 0.0; self.pc_credit2_item = None
        self.pc_credit3_timer = 0.0; self.pc_credit3_item = None
        self.pc_jingles = []
        self.pawn.anim.time_scale = 1.0
        w = self.pawn.world
        # a station the mobile makes a walk-by: 111's rack, whose case 14
        # fires its OBJ2 bal/clothes_food on his arrival — after its list's
        # start and StopMsg (PCFireAt, stood before the fire) — then the
        # repair and the take — no doubletake (tools/pcref/trick_branches.py)
        station = pcprofile.is_pc() and getattr(it, 'pc_fire_at', None) is not None
        fire_first = pcprofile.is_pc() and w is not None and it.tricked and not it.pc_fired \
            and (getattr(it, 'pc_fire_before', False) or station)
        # a RoutineActionSurpriseNear is current: IsAlarmPostponed's first
        # arm (Rottweiler.cs:1049-1052)
        self._urgent_action = {'kind': 'surprise_near'}
        self.pawn.steps = []
        self.pawn.state = self.pawn.IDLE
        self.pawn.movement_paused = True      # Owner.PauseMovement
        self.postpone_alarm()                 # Owner.PostponeAlarm
        seq = it.surprise_right if self.pawn.facing == 'Right' \
            else it.surprise_left             # Owner.IsMovingRight
        self.pawn.sprite.x += it.surprise_delta[0]
        self.pawn.sprite.y += it.surprise_delta[1]
        self.pawn.pos_snap = True
        self.state = self.USING
        seq = [a for a in seq if self.pawn.anim.has(a)]

        # Season 2: a walk-by whose tricked step the lap model reads (208's
        # tap: trigger.xml's `electrify` near the electrified tap, whose
        # handler 0x1001e50f runs 0x1001d608 in his step's place — the tap's
        # `electrify`, SHOUT 0, the repair) plays that step as a tricked
        # stand's: the surprise at its stand's pace (PCUseSecondsTricked),
        # its record and jingles on its clock (PCCreditAt, PCJingleAt), its
        # scene (World.pc_scene_start) — as `_use` arms a use's
        s2 = pcprofile.is_pc() and pcprofile.SEASON2 and w is not None \
            and it.is_tricked(self.level.items)

        def surprise():
            if s2:
                self._pc_s2_arm(it)
            if seq:
                pc = (getattr(it, 'pc_slip_secs', None) or getattr(it, 'pc_surprise_secs', None)
                      or ((it.pc_use_secs_tricked or 0.0) - float(it.pc_fire_at) if station else None)
                      or (it.pc_use_secs_tricked if s2 else None)) \
                    if pcprofile.is_pc() else None
                if pc:
                    # the PC fall (slip1/slip3, 31 frames) or the doubletake
                    # (its ACTION step, 16 ticks), or the station's tricked
                    # stand (the rack's take, 0.33 s): the mobile clip at the
                    # pace that lasts it
                    mobile = self.pawn.anim.sequence_seconds(seq)
                    if mobile > 0.0:
                        self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
                self.pawn.anim.play_sequence(seq, on_end=self._surprise_near_done)
            else:
                self._surprise_near_done()

        def begin():
            if fire_first:
                # the soap and marbles slips: game.exe's five-argument step
                # scores first and plays the fall inside it (PCFireBefore); the
                # station fires on arrival
                w.s1_fire(self.pawn, it)
            g = self.pawn.pc1_goto_ticks(getattr(it, 'pc_fix_point', None), x_only=True) \
                if pcprofile.is_pc() and getattr(it, 'pc_align_x', False) else None
            if g is not None:
                # the PC's look: CreateGoToObjXJob to the tricked object's hotspot
                # x before the doubletake (fcn.0047a4a0 in fcn.0047d520 and its
                # kin) — its ticks stood, the pawn then on that point
                self.pawn.pc1_stand_at(g[1])
                self.pawn.pc1_pose(g[2])
                self.pawn._stand()
                self.pawn.world.call_later(g[0] / pcprofile.TICKS_PER_SECOND, surprise, owner=self.pawn)
            else:
                surprise()

        lead = it.pc_react_lead if pcprofile.is_pc() and not pcprofile.SEASON2 else 0
        if lead and self._pc_then_look_item(it) is not None:
            # the trigger's combined handler (fcn.0047e000: a list of the
            # slip's list, fcn.0047ddc0, and the look's, fcn.0047d9e0 — both
            # appended, fcn.004766e0, the list pushed, fcn.00444d30): the
            # slip's list is its first element, pushed on its first update,
            # a tick deeper than the slip's handler alone (104's soap by the
            # stuffed bowl on the original: the trigger pass before tick
            # 1587, the fire in 1590)
            lead += 1
        if station:
            lead += int(round(float(it.pc_fire_at) * pcprofile.TICKS_PER_SECOND))
        wp = it.pc_wake_pet if pcprofile.is_pc() and not pcprofile.SEASON2 else None
        if wp and self.pawn.world is not None:
            # the handler's list wakes a pet on its way: 112's skate list's
            # fifth element (fcn.0047c6c0 over fcn.00462d90, 0x4631aa) posts
            # `wakeup` from the neighbour to the dog (fcn.004728d0), which
            # reaches it with the slide's first move (PCWakePet)
            wd = self.pawn.world
            wd.call_later(wp[1] / pcprofile.TICKS_PER_SECOND, lambda n=wp[0]: wd.pc_wake_pet(n), owner=self.pawn)
        if lead:
            # the handler's list (fcn.0047d520, fcn.0047b6a0 and their kin):
            # pushed with the run-now flag 0 as the trigger pass delivers the
            # behaviour, its first update in the same tick's actors' pass (the
            # level's update runs fcn.00472390 before fcn.00439cd0), its StopMsg
            # on the next — the first element two ticks after the trigger
            self.pawn._stand()
            self.pawn.world.call_later(lead / pcprofile.TICKS_PER_SECOND, begin, owner=self.pawn)
        else:
            begin()

    def _surprise_near_done(self):
        """the drain reaches StopAction(canPostponeStop: true): a tricked
        item goes angry first (RoutineActionSurpriseNear.cs:47-57)"""
        self.pawn.anim.time_scale = 1.0       # the paced fall or doubletake is over
        it = self.urgent_item
        w = self.pawn.world
        if it is not None and it.tricked and w is not None and pcprofile.is_pc() \
                and getattr(it, 'pc_fire_wait', 0) and not it.pc_fired:
            # the handler's steps between the doubletake and the fire (tutorial_2's
            # tut_laugh1 message step, 0x45afff-0x45b085): the level script shows
            # its message, the fire follows a tick each later
            self.pawn._stand()
            if w.level_script is not None:
                w.level_script.pc_react_step(it, 'fire_wait')
            w.call_later(it.pc_fire_wait / pcprofile.TICKS_PER_SECOND,
                         lambda: w.play_angry(self.pawn, it, on_done=self._surprise_near_stopped), owner=self.pawn)
            return
        if it is not None and it.tricked and self.pawn.world is not None:
            self.pawn.world.play_angry(self.pawn, it,
                                       on_done=lambda i=it: self._pc_then_look(i))
        else:
            self._surprise_near_stopped()

    def _pc_then_look(self, it):
        """the trigger's list going on after the slip with another object's
        look (PCThenLook: the soap's trigger with the bowl stuffed runs
        fcn.0047e000 — the slip's list, then the bowl's look handler
        fcn.0047d9e0 — 0x47e214-0x47e283; E05: the slip by the stuffed toilet,
        the doubletake at the bowl and its fire 13.0 s after the slip, no
        puke between), the walk-by's end after it"""
        other = self._pc_then_look_item(it)
        if other is not None:
            # (the combined list pushes the look's list in the tick the slip's
            # ends, as a case pushes its own: the same lead)
            self._pc_case_look(other, self._surprise_near_stopped)
        else:
            self._surprise_near_stopped()

    def _pc_then_look_item(self, it):
        """the object whose look the trigger's list goes on with after `it`'s
        own (PCThenLook), tricked and not fired yet; None else"""
        name = getattr(it, 'pc_then_look', None) if pcprofile.is_pc() else None
        other = next((x for x in self.level.items.values() if x.name == name), None) \
            if name else None
        return other if (other is not None and other.tricked and not other.pc_fired) else None

    def _surprise_near_stopped(self):
        """OnActionStopped (cs:39-45): ContinueMovement, ContinueAlarm and
        the pending-alarm check. StopUrgentAction picks the resume first —
        OnActionStopped fires from inside StartAction(next) (ActionManager.
        cs:157-160) — so a released run interrupts that action; here the
        resume is chosen (`_pending`) before the checks for the same reason.
        The pending-alarm gate reads the stopping SurpriseNear (postponed,
        cs:1049) — the alarm stays parked unless ContinueAlarm's released
        alerter run is what it sees (cs:1053-1060: not postponed)."""
        self.pawn.movement_paused = False
        ua = self._urgent_action
        self._urgent_finished()
        started = self.continue_alarm()
        self._check_pending_alarm(None if started else
                                  self._template_postponed(ua or {}, None))

    def run_to_hit_pawn(self, target_pawn):
        """Pawn.RunToHitPawn (Pawn.cs:1837-1841) -> StartUrgentAction(
        HitPawnAction): walk into the target's zone within
        MaximumPawnDistanceToAction, then the hit choreography
        (RoutineActionHitPawn.cs:13-45)."""
        if self.frozen:
            return
        # a use still running (no advance queued by its end) is the active
        # action StartAction stops below; a queued advance means it ended
        in_use = self.state == self.USING and self._pending is None \
            and self.action is not None
        if self._pending in ('advance', 'skip'):
            self._advance()
        self._pending = None
        self._hit_target = target_pawn
        if self._urgent_action is None:
            self._original_action = self.action   # cs:715-718
        # StartUrgentAction -> StartAction stops the active action first
        # (ActionManager.cs:157-160, through MoveToAction's StartAction
        # (MoveAction) in the far case too): a use in progress runs its
        # OnActionStopped, whose HideOwnerDuringUse unhides the owner
        # (RoutineActionUse.cs:481-484 — outside the !MutexAction block,
        # which closes at cs:363). A Hidden controller never refreshes
        # (AnimationControllerBase.OnGUI), so Olga parked hidden on her
        # Level205 table-tennis mutex must be shown for her HitPawnSequence
        # to run out: without the stop the port's hit never ended and the
        # neighbour waited in fear for the rest of the level (the sofa-
        # first-style reverse plan of Level205; the standard plan tricks
        # the table last and never saw it).
        if in_use:
            self._action_stopped()
        self.urgent_item = None
        self._urgent_action = {'kind': 'hit_pawn'}
        self.pawn.steps = []
        # HitPawnAction.Urgent picks the run (RoutineActionMove.cs:72-75):
        # Olga's is serialized true, the Mother's only on Level210
        self.pawn.in_urgent = bool(self.pawn.hit_pawn_action.get('urgent'))
        # the PC runs it where the co-actor's script sets her gait to 2
        # before the walk to him (the trick item's PCRunTo, World.play_angry);
        # her other walks to him the PC walks
        self.pawn.pc_run = bool(self.pawn.pc_run_hit) and pcprofile.is_pc()
        self.state = self.MOVING
        maxd = self.pawn.hit_pawn_action.get('max_distance') or 0.03
        if self.pawn.zone is target_pawn.zone and \
                abs(self.pawn.sprite.x - target_pawn.sprite.x) < maxd:
            secs, self.pawn.pc_hit_run_secs = self.pawn.pc_hit_run_secs, None
            if secs and self.pawn.world is not None:
                # the PC's run from her hideout's `<actor>_out` to the point
                # beside him where the mobile scene has her there already
                # (214's shower: its olga_out, then 40 px along): its
                # seconds before the hit (PCHitRun)
                self.pawn.world.call_later(float(secs), self._hit_pawn_arrived, owner=self.pawn)
            else:
                self._hit_pawn_arrived()
        elif target_pawn.zone is None or not self.pawn.goto_zone(
                target_pawn.zone, target_pawn.sprite.x,
                on_arrive=self._hit_pawn_arrived):
            self._hit_pawn_arrived()
        elif self.pawn.world is not None:
            secs, self.pawn.pc_hit_run_secs = self.pawn.pc_hit_run_secs, None
            if secs:
                # the PC's run from her hideout's `<actor>_out` to the point
                # beside him (PCHitRun): the path's steps timed to it by
                # their share of its length (`pc_secs`) — and the fight
                # starts on its tick, her GoTo's moves and two after its
                # start, whatever frames the step machine loses on the
                # mobile path's steps and door (207's Olga to the castle,
                # 65 moves through the fence: the lift from 4172 on the
                # original, three frames late by her place)
                self.pawn.pc_time_path(float(secs), maxd)
                catcher = self.pawn

                def reach():
                    if self._urgent_action is None or self._urgent_action.get('kind') != 'hit_pawn' \
                            or self.state != self.MOVING:
                        return
                    catcher.steps = []
                    catcher.on_arrive = None
                    catcher.velocity = (0.0, 0.0)
                    catcher.state = catcher.IDLE
                    self._hit_pawn_arrived()
                self.pawn.world.call_later(float(secs), reach, owner=self.pawn)
                return
            # the move ends by distance inside the target's zone
            # (RoutineActionHitPawn.IsAtActionLocation, cs:13-18, read by
            # RoutineActionMove.Finished every frame)
            self.pawn.world._hit_watches.append(
                (self.pawn, target_pawn, maxd, True, self._hit_pawn_arrived))

    def _hit_pawn_arrived(self):
        """RoutineActionHitPawn.OnActionStarted (cs:20-38): the target —
        the neighbour being hit — hides (the hit sheets contain him), the
        owner's current item can reveal itself, and the HitPawnSequence
        plays. The Olga toilet-delay arm rides the unported Bouquet hack."""
        target = getattr(self, '_hit_target', None)
        w = self.pawn.world
        if w is not None:
            w._hit_watches = [x for x in w._hit_watches
                              if x[4] != self._hit_pawn_arrived]
        if target is None or w is None:
            self._urgent_finished()
            return
        # (the PC fights on arrival: fcn.1000eb19 queues the `fight` once
        # fcn.1000e601 has her at him, and the job starts on her queue's
        # next run with no look at his — the job queue fcn.100492a8 locks
        # no other actor; _hit_begin)
        self._hit_begin()

    def _pc_jingle_tick(self, dt):
        """the tricked flow's jingle records that fall due (PCJingleAt): each
        plays on its second of the stand, counted down as the credits' are
        (pc_credit_timer)"""
        self.pc_jingles = [x - dt for x in self.pc_jingles]
        w = self.pawn.world
        while self.pc_jingles and self.pc_jingles[0] <= 0.0:
            self.pc_jingles.pop(0)
            if w is not None:
                w.pc_trick_jingle()

    def _hit_begin(self):
        """the hit's start: RoutineActionHitPawn.OnActionStarted's body"""
        target = getattr(self, '_hit_target', None)
        w = self.pawn.world
        if target is None or w is None:
            self._urgent_finished()
            return
        # Target.AnimController.Hidden — the PC's `fight` alike: its job
        # sets the neighbour `inv` in its state 0 and `ms2` in its state 2
        # (generic objects.xml: objanim / objnextanim on him, 0x10002301-
        # 0x100024e9), and posts olga_fight / mother_fight as it ends
        # (fcn.1004000a, 0x10002708), on which his step's SHOUT goes on
        target.sprite.hidden = True
        oit = self.item
        if oit is not None and oit.show_item_when_affected:
            w.set_object_hidden(oit, False)    # cs:32-36
        seq = [x for x in self.pawn.hit_pawn_action.get('sequence', ())
               if self.pawn.anim.has(x)]
        self.state = self.USING
        js, self.pawn.pc_hit_jingles = getattr(self.pawn, 'pc_hit_jingles', None), None
        for sec in js or ():
            # the hit action's own jingle records, from its start
            # (PCHitJinglesLinked, fcn.1000140b)
            if sec <= 0.0:
                w.pc_trick_jingle()
            else:
                w.call_later(sec, w.pc_trick_jingle, owner=self.pawn)
        if seq:
            pc = getattr(self.pawn, 'pc_hit_secs', None)
            if pc:
                # the PC's hit lasts its action's ticks (the co-actor's
                # generic `fight`, fcn.1000eb19; 207's lift, 0x1001513f)
                mobile = self.pawn.anim.sequence_seconds(seq)
                if mobile > 0.0:
                    self.pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
            self.pawn.anim.play_sequence(seq, on_end=self._hit_pawn_done)
        else:
            self._hit_pawn_done()

    def _hit_pawn_done(self):
        """RoutineActionHitPawn.OnActionStopped (cs:40-45): the target
        reappears and its parked angry resumes"""
        target, self._hit_target = getattr(self, '_hit_target', None), None
        w = self.pawn.world
        tail = getattr(self.pawn, 'pc_hit_tail', 0.0) or 0.0
        self.pawn.pc_hit_tail = 0.0
        if getattr(self.pawn, 'pc_hit_secs', None):
            self.pawn.anim.time_scale = 1.0
            self.pawn.pc_hit_secs = None
        self._pc_hit_by = target              # (where the fight leaves her: _urgent_finished)
        if target is not None:
            target.sprite.hidden = False
            if w is not None:
                if tail > 0.0:
                    # (the PC's handler step before the shout: S2_HIT_TAIL_TICKS)
                    w.call_later(tail, lambda t=target: w.continue_angry_animation(t), owner=self.pawn)
                else:
                    w.continue_angry_animation(target)   # Target.ContinueAngryAnimation
        self._urgent_finished()

    def move_to_toilet(self, feel_sick, cause=None):
        """Rottweiler.MoveToToilet (Rottweiler.cs:863-867) +
        ActionManager.StartToiletAction: the sick run to the serialized
        ToiletAction item; the use end clears the flags
        (Rottweiler.OnUseEnded cs:879-892, OnActionStopped cs:354-357).
        `cause`: the item whose trick sends him (the profile's
        _urgent_finished reads it)"""
        pid = self.pawn.toilet_action.get('item')
        it = self.level.items.get(pid) if pid else None
        if it is None:
            return
        self._pc_rush_from = cause
        self.pawn.feel_sick = feel_sick   # Pawn.MoveToToilet
        if self.pawn.toilet_action.get('is_toilet'):
            self.pawn.is_using_toilet = True
        self._toilet_run = True
        t = self.pawn.toilet_action       # the RoutineActionUse template:
        self.start_urgent(it, alarm_use=True, kind='use',   # Urgent=true
                          name='toilet',                    # everywhere
                          urgent=t.get('urgent'),
                          postpone_alarm=t.get('postpone_alarm'),
                          postpone_alarm_during_use_only=t.get(
                              'postpone_alarm_during_use_only'))

    def postpone_alarm(self):
        """Rottweiler.PostponeAlarm (Rottweiler.cs:1126-1130)"""
        self.pawn.alarm_postponed = True

    def continue_alarm(self):
        """Rottweiler.ContinueAlarm (Rottweiler.cs:1132-1137): drop the
        postpone and fire the parked alerter run (CheckSurpriseActionFar); a
        frozen manager keeps it parked until the Unfreeze"""
        self.pawn.alarm_postponed = False
        if self.frozen:
            return False
        return self._check_surprise_far()

    def on_zone_changed(self):
        """Rottweiler.OnChangeZone: tricked noticing items, pending alarms,
        and calming the alerter he was called by. Returns True when it took
        over the pawn — OnChangeZone's own return value."""
        w = self.pawn.world
        for it in w.notice_items.get(self.pawn.zone.pid, ()):
            # the DirtyCarpet is excluded from the generic run
            # (Rottweiler.cs:188) — its urgent rides the Dog/Chili yell
            # choreography instead (_yell_done). The PC data has the carpet
            # as a room trigger (level_laundry/trigger.xml: object
            # lir/dirtycarpet, position "room", type "always"): the
            # neighbour goes for the vacuum on entering the room, which is
            # how Badinfos' E11 pays the vacuum 30 s after the marbles and
            # the ironing board 22 s later — the profile keeps the trigger
            if it.name == 'DirtyCarpet' and not pcprofile.is_pc():
                continue
            if it.tricked and it.already_tricked and pcprofile.is_pc() and not self.pawn.nfh2:
                # a trick that has fired is no trigger of the PC's: 107's
                # dove is gone from the scene (level_art's trigger.xml has
                # none on `aux`; the painting's case paints nonsense from
                # then on — the original's run: the shout 127.08, then
                # paint_nonsense 198.42 and 256 with no stop on his way in),
                # where the mobile's Tricked stays up and he runs to look on
                # every entry, 1.4 s a lap
                continue
            if it.tricked:
                # RunToTrickedItem: PauseMovement + a startled look, then the
                # urgent run (consumed in OnSingleAnimationEnded)
                self.pawn.steps = []
                self.pawn.state = self.pawn.IDLE
                if it.name == 'DirtyCarpet' and pcprofile.is_pc():
                    # the PC's room trigger runs Level_Laundry's case 20 —
                    # the variant test and the ACTION `search` on him
                    # (fcn.00479ba0 at 0x4564ee) — then case 21's vacuum
                    # icon and walk (0x456502) and case 22 (game.exe). The
                    # behaviour is delivered once no job above the level
                    # class refuses to be broken (fcn.00447d90: the job's
                    # +4; the door step's is 0, 0x474075), i.e. at the far
                    # clip's end, where this runs; the search is the item's
                    # SurpriseFar (the remaster's Search) at the PC's
                    # 26 ticks (PCSurpriseSeconds, tools/pcref/
                    # pc_durations.py SEARCHES)
                    startle = it.surprise_far_left if self.pawn.facing == 'Right' \
                        else it.surprise_far_right
                    secs = getattr(it, 'pc_surprise_secs', None)
                    if startle and secs and self.pawn.anim.has(startle):
                        # the jobs above the level class are aborted with the
                        # delivery (fcn.00447d90, 0x447e74-0x447f00): a pet
                        # alarm's run and its case's list end here — E11's
                        # `dog_shout` case 18 is cut by case 20's search
                        self._sz_watch = False
                        self.state = self.USING
                        mobile = self.pawn.anim.sequence_seconds([startle])
                        if mobile > 0.0:
                            self.pawn.anim.time_scale = pcprofile.Paced(mobile / secs)

                        def searched(i=it):
                            self.pawn.anim.time_scale = 1.0
                            if self.role == 'Rottweiler' and self._fixing_dispatch(i):
                                # case 21's GOTO takes him to the tool, not
                                # to the carpet (0x45654d: lir/vacuum; its
                                # take, then case 22's GOTO to lir/dirty
                                # carpet, 0x456704) — the mobile runs to the
                                # carpet first and dispatches there
                                return
                            self.start_urgent(i)
                        self.pawn.anim.play_sequence(
                            [startle], on_end=searched, as_sequence=False)
                    else:
                        self.start_urgent(it)
                    return True
                startle = it.surprise_far_left if self.pawn.facing == 'Right' \
                    else it.surprise_far_right
                run = lambda i=it: self.start_urgent(i)
                if pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler':
                    self.pc_walkby_icon = self._pc_shown_icon()    # (the bubble up as the notice begins: pc_think_icon)
                if pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler' \
                        and it.pc_notice_lead and not getattr(it, 'pc_run_to', False):
                    # the trick's own case after the room's GoTo is one list —
                    # its first update, the StopMsg, the GOTO to the object,
                    # the OBJ2 — run a tick after the pass: he stands the
                    # three ticks where the door left him, in its `leave`'s
                    # next animation, then walks (PCNoticeLead: 107's dove on
                    # the original — out of the door at 1504, ms1; the first
                    # move, 16 px, in 1507; on the dove's hotspot in 1521; the
                    # fire in 1523)
                    # (the pass ends here, on its door step: the leg after it
                    # is the step's `pc1_out`, Pawn._pc1_marks)
                    st = self.pawn._step
                    lg = st.get('pc1_out') if st is not None and st.get('kind') == 'door' else None
                    if lg is not None and lg.get('anim'):
                        self.pawn.pc1_pose(lg['anim'])
                    go, lead_n = run, it.pc_notice_lead

                    def run(go=go, lead_n=lead_n):
                        self.pawn.steps = []
                        self.pawn.state = self.pawn.IDLE
                        self.pawn._stand()
                        self.pawn.world.call_later(lead_n / pcprofile.TICKS_PER_SECOND, go, owner=self.pawn)
                if pcprofile.is_pc() and not self.pawn.nfh2 and self.role == 'Rottweiler' \
                        and getattr(it, 'pc_run_to', False):
                    # the PC's antenna run (101's and 102's level classes,
                    # tools/pcref/pc_reactions.py ANTENNA_RUN): the case's
                    # `discover3` (PCSurpriseSeconds), then the next case's
                    # `shout` icon and its list — the run's first move
                    # PCReactLead ticks after the icon
                    secs = getattr(it, 'pc_surprise_secs', None)
                    if secs and secs > 1.0 / pcprofile.TICKS_PER_SECOND:
                        # the class runs the case in the tick the room's GoTo
                        # ends in — the pass's last — and `discover3` goes
                        # through the DoAction wrapper (fcn.00479c70: pushed at
                        # the queue's head, fcn.00444d30), its first update in
                        # that tick: one tick of it is the pass's (the oracle's
                        # 101: hidden to tick 1684, the call in 1684, the
                        # `shout` ICON eight on in 1692 — seven after the door)
                        secs -= 1.0 / pcprofile.TICKS_PER_SECOND
                    if startle and secs and self.pawn.anim.has(startle):
                        mobile = self.pawn.anim.sequence_seconds([startle])
                        if mobile > 0.0:
                            self.pawn.anim.time_scale = pcprofile.Paced(mobile / secs)
                    lead = int(it.pc_react_lead or 0)

                    def go(i):
                        self.start_urgent(i)
                        self.pc_shout_icon = 'bubble_wut'    # (the case's, over the run)

                    def run(i=it, lead=lead):
                        self.pawn.anim.time_scale = 1.0
                        self.pc_shout_icon = 'bubble_wut'
                        if lead:
                            self.pawn.world.call_later(lead / pcprofile.TICKS_PER_SECOND,
                                                       lambda: go(i), owner=self.pawn)
                        else:
                            go(i)
                if startle and self.pawn.anim.has(startle):
                    # RunToTrickedItem is a PlaySingleAnimation, not a
                    # sequence (Rottweiler.cs:329-342)
                    self.pawn.anim.play_sequence([startle], on_end=run, as_sequence=False)
                else:
                    run()
                return True
        # cs:194-201: the parked alerter run behind CanCheckSurpriseActionFar,
        # then the parked phone alarm behind its own gate
        if self._can_check_surprise_far() and self._check_surprise_far():
            return True
        if self._check_pending_alarm():
            return True
        if self.moving_to_alarm() and self.urgent_item.zone == self.pawn.zone.pid:
            fsm = w.alerters.get(self.urgent_item.pid)
            if fsm is not None:
                fsm.on_rottweiler_enter()
        return False

    def _can_check_surprise_far(self):
        """Rottweiler.CanCheckSurpriseActionFar (Rottweiler.cs:209-229): the
        fixing-tool chain with PostponeAlarm blocks it, then the primary
        behavior gets its veto."""
        # IsFixingBlockingItem (cs:218-229): a Grab or UseFixingItem step —
        # or the walk toward one — whose PostponeAlarm is set (the Return
        # leg does not block)
        ua = self._urgent_action or {}
        if self._fix_tool is not None and ua.get('kind') in ('grab', 'use') \
                and ua.get('postpone_alarm'):
            return False
        if self.pawn.behaviors:
            return self.pawn.behaviors[0].can_check_surprise_action_far()
        return True

    def tick(self, dt):
        # the 1.5 s DelayStart before the first action (Rottweiler.cs:153,
        # 916-932; Mother.cs:18, Olga.cs:8) — the intro gate (CanStart) is
        # immediate here since the title cards are not modelled. It counts
        # on the pawn, not the manager: a routine that ships Frozen (L201's
        # LevelScript holds the neighbour until its action 2) has spent it
        # long before the unfreeze, and StartFirstAction under Frozen is a
        # no-op (ActionManager.cs:106) — the Unfreeze's StartNextAction is
        # what starts him, at once
        if self.delay_start > 0.0 and pcprofile.is_pc() and pcprofile.SEASON2 \
                and not self._pc_start_job:
            # the PC's level scripts run from the level's first update — no
            # 1.5 s before the first action: the level update (0x100442b3)
            # runs the actors' jobs on every call and its status tick counts
            # the time (+0x24) up by one, which the HUD clock divides by 12
            # (0:01 on the twelfth update: the first is a tick after the
            # clock's origin); a script's first step pushes its GoTo without
            # a first run (0x1001e0ce), whose first update moves (its first
            # movement step included) — the first move two ticks in
            # (pcprofile.S2_START_TICKS: the first stations of E02-E14
            # 0.15 s sooner on the port's walks from the first frame).
            # The ticks count from the frame after this one, as the Season 1
            # start job's do (the neighbour's and the Mother's first ICON in
            # the original's tick 2 on all thirteen levels, their first move
            # in tick 3: frame 10), and the bubble is empty until that ICON,
            # a tick before the move (pc_start_icon)
            # (an actor whose script's first step is the GoTo itself moves
            # a tick sooner — PCStart `tick`, the tick of its first GoTo in
            # the original's run: Olga's 1 on 202, 205, 207, 211 and 214,
            # the Mother's on 206 and 211)
            self._pc_start_job = True
            self._pc_start_s2 = True
            self.delay_start = (getattr(self.pawn, 'pc_start_tick', None) or pcprofile.S2_START_TICKS) \
                / pcprofile.TICKS_PER_SECOND
            return
        if self.delay_start > 0.0 and pcprofile.is_pc() and self.role == 'Rottweiler' \
                and not self._pc_start_job:
            # the PC's Season 1 neighbour: the start job in front of his
            # level class's pushes its wait on this first tick of play, and
            # the class's case 0 runs on the tick the wait ends, 37 later
            # (pcprofile.S1_START_TICKS) — not the mobile's 1.5 s
            # (the case sets its ICON on that tick and pushes its GOTO, whose
            # first update — the first move — is the tick after: all
            # fourteen level classes' first ICON at tick 38 of the original,
            # the first move in update 39. The first action starts with
            # that move, its icon up a tick before: pc_start_icon)
            self._pc_start_job = True
            self._pc_start_s1 = True
            self.delay_start = (pcprofile.S1_START_TICKS + 1) / pcprofile.TICKS_PER_SECOND
            return
        if self.delay_start > 0.0:
            self.delay_start -= dt
            if (self._pc_start_s1 or self._pc_start_s2) and self.pc_start_icon is None and not self.frozen \
                    and self.delay_start <= 1.0 / pcprofile.TICKS_PER_SECOND + pcprofile.TIMER_EPS:
                it0 = self.item
                if it0 is not None:
                    ic = self._pc_visit_icon(it0, it0.pc_use_visit)
                    self.pc_start_icon = ic if ic is not None else (it0.bubble_icon_active or it0.bubble_icon)
            if self.delay_start > (pcprofile.TIMER_EPS if pcprofile.is_pc() else 0.0):
                return
        if self.frozen:
            return
        # ActionManager.OlgaActions (ActionManager.cs:501-509): the one-shot
        # OlgaWCUse infinite release
        w = self.pawn.world
        olga = w.pawns.get('Olga') if w is not None else None
        if w is not None and olga is not None and not w.flag_aux \
                and self.index > 0 and self.actions \
                and olga.anim.anim.name == 'OlgaWCUse':
            w.flag_aux = True
            olga.anim.anim.infinite = False
            self.anim_aux = olga.anim.anim
        # the nearobj triggers (game.exe's and GameLogic.dll's pass before
        # the actors'): a trigger item within reach of him standing (under
        # the profile; the walk's own frames run UpdateWalking)
        if self.role == 'Rottweiler' and pcprofile.is_pc() \
                and self.pawn.state == self.pawn.IDLE and self._urgent_action is None:
            self._pc_notice_standing()
            if self._urgent_action is not None:
                return
        # Rottweiler.Update: a deferred alert fires once he moves again
        if self.was_alerted is not None and self.state == self.MOVING:
            it, self.was_alerted = self.was_alerted, None
            self.start_urgent(it)
            return
        # Rottweiler.Update (Rottweiler.cs:897-901): an AlarmNextAction gate
        # re-checks the pending alarm when the routine advances
        if self.action_changed and self.alarm_next_action:
            self.action_changed = False
            if self._check_pending_alarm():
                return
        # ActionManager.Update itself (cs:421-499) — dead while the null
        # RottLastDoor exception fires at cs:444 (see _same_zone_check)
        if self._manager_dead:
            return
        # the urgent MoveAction toward a Dog/Chili asks SameZone() first
        # (ActionManager.cs:442-448)
        if self._sz_watch and self.state == self.MOVING \
                and self.urgent_item is not None and not self._same_zone:
            self._same_zone_check()
            if self._manager_dead:
                return
        # the SameZone run's proximity yell (ActionManager.cs:459-481):
        # closing within 0.05 of the target stops the walk and plays the
        # surprise-left set once
        # (the PC's alarm list walks its GoTo to the pet to its end, the
        # shout its next element: the walk's arrival yells, _same_zone_walk)
        pc_list = pcprofile.is_pc() and not pcprofile.SEASON2 and self.role == 'Rottweiler'
        if self._same_zone and self.state == self.MOVING and not pc_list \
                and self.urgent_item is not None and not self._same_zone_yelled:
            if abs(self.pawn.sprite.x
                   - self.urgent_item.move_x(self.role)) < 0.05:
                self._same_zone_yell()
                return
        if self._pending:
            self._take_pending()
            return
        if self.state == self.USING and self.pc_mutex_left is not None:
            self.pc_mutex_left -= dt
            if self.pc_mutex_left <= 1e-9:
                # the timed mutex ends as an abort would (_abort_parked_mutex)
                self._action_stopped()
                self._pending = 'advance'
            return
        if self.state == self.USING and self._pc_wait is not None:
            self._pc_wait_tick(dt)
        it0 = self.item
        if self.state == self.USING and it0 is not None and pcprofile.is_pc() \
                and self._pc_put_done is not it0 and it0.pc_put_at_role.get(self.role):
            # the use's mark inside its clip (PCPutAtRole)
            an = self.pawn.anim
            cur = an.anim.name if an.anim is not None else None
            at = it0.pc_put_at_role[self.role].get(cur) if cur is not None else None
            if at is not None and self._pc_clip_elapsed() >= float(at) - pcprofile.TIMER_EPS:
                self._pc_put_done = it0
                self._pc_put_mark(it0)
        if self.state == self.USING and it0 is not None and it0.pc_icon_clip_at and pcprofile.is_pc():
            # a later step's icon inside a clip (PCIconClipAt), on the
            # clip's own frames
            an = self.pawn.anim
            cur = an.anim.name if an.anim is not None else None
            for at_s, ic2 in (it0.pc_icon_clip_at.get(cur) or ()) if cur is not None else ():
                if self._pc_clip_elapsed() >= float(at_s) - pcprofile.TIMER_EPS:
                    self._pc_clip_at = (cur, an._play_serial, ic2)
        if self.state == self.USING and it0 is not None and it0.pc_post_at and self.role == 'Rottweiler' \
                and pcprofile.is_pc() and pcprofile.SEASON2 and self.urgent_item is None:
            # a behaviour the clip's PC action posts as its job ends
            # (PCPostAt), so far into the clip — once a play of it
            an = self.pawn.anim
            cur = an.anim.name if an.anim is not None else None
            spec = it0.pc_post_at.get(cur) if cur is not None else None
            key = (cur, an._play_serial)
            if spec is not None and self._pc_post_clip != key:
                self._pc_post_clip = key
                w0 = self.pawn.world
                left = float(spec[0]) - self._pc_clip_elapsed()
                if w0 is not None:
                    w0.call_later(max(left, 0.0), lambda b=spec[1]: w0.pc_post(b, self), owner=self.pawn)
        if self.state == self.USING and self._pc_credit is not None:
            # the record pays so far into its clip (PCCreditInClip), the
            # reaction still waiting for the use; a clip paced short of that
            # second pays as it ends (the Loader clamps a record to its
            # action's time, fcn.1000140b's last count)
            cur = self.pawn.anim.anim.name if self.pawn.anim.anim is not None else None
            if cur == self._pc_credit['clip']:
                first, self._pc_credit['seen'] = not self._pc_credit['seen'], True
                if self._pc_credit.get('at') is not None:
                    # (the clip's own frames: one that began in this frame's
                    # pawn pass, before this tick, has played none yet — the
                    # record of 202's crab fell a frame early, 4003.8 for 4004)
                    self._pc_credit['t'] = self._pc_clip_elapsed() if first else self._pc_credit['t'] + dt
                    if self._pc_credit['t'] >= self._pc_credit['at'] - pcprofile.TIMER_EPS:
                        self._pc_credit = None
                        w = self.pawn.world
                        if w is not None and self.item is not None:
                            w.pc_s2_credit(self.pawn, self.item)
            elif self._pc_credit['seen']:
                self._pc_credit = None
                w = self.pawn.world
                if w is not None and self.item is not None:
                    w.pc_s2_credit(self.pawn, self.item)
        wp = self.pawn.world
        if wp is not None and wp._pc_scene_pre is not None and wp._pc_scene_pre[0] is self:
            # the scene the step's first visit raised (World.pc_scene_pre):
            # the trick item's own flow takes it over at its use — a routine
            # that went elsewhere, or a use of it that plays no trick, drops it
            _r, pre_st, pre_it = wp._pc_scene_pre
            gone = self.item not in (pre_st, pre_it) and self.state != self.IDLE
            plain = self.item is pre_it and self.state == self.USING and not self._pc_use_tricked
            if gone or plain:
                wp._pc_scene_pre = None
                wp._pc_scene_up_for = None
                wp._pc_scene_set(False)
        self.pc_scene_poll_passed()
        if self.state == self.USING and self._pc_credit_linked is not None:
            # the linked trick's record in its clip (PCLinkedCreditInClip)
            cur = self.pawn.anim.anim.name if self.pawn.anim.anim is not None else None
            cl = self._pc_credit_linked
            if cur == cl['clip']:
                first, cl['seen'] = not cl.get('seen'), True
                cl['t'] = self._pc_clip_elapsed() if first else cl['t'] + dt
                if cl['t'] >= cl['at'] - pcprofile.TIMER_EPS:
                    self._pc_credit_linked = None
                    w = self.pawn.world
                    if w is not None and self.item is not None:
                        w.pc_s2_linked_credit(self.pawn, self.item)
        # Season 2: a stand's timers count whole frames after the one that
        # armed them — the stand's first frame is the next, whether the walk's
        # arrival began it (the pawns' pass, before this one) or the action
        # before it did (below, in this pass): a record due N ticks into the
        # stand pays 5 N frames after its `using` row, the original's tick
        # (203's microphone: the list pushed in 1337, the credit in 1425)
        armed = pcprofile.SEASON2 and self._pc_arm_frame == pcprofile.FRAME
        if self.state == self.USING and self.pc_credit_timer > 0.0 and not armed:
            self.pc_credit_timer -= dt
            if self.pc_credit_timer <= pcprofile.TIMER_EPS:
                self.pc_credit_timer = 0.0
                it, self.pc_credit_item = self.pc_credit_item, None
                w = self.pawn.world
                if it is not None and w is not None and not it.pc_credited:
                    w.pc_s2_credit(self.pawn, it)
        if self.state == self.USING and self.pc_credit2_timer > 0.0 and not armed:
            self.pc_credit2_timer -= dt
            if self.pc_credit2_timer <= pcprofile.TIMER_EPS:
                self.pc_credit2_timer = 0.0
                it, self.pc_credit2_item = self.pc_credit2_item, None
                w = self.pawn.world
                if it is not None and w is not None:
                    w.pc_s2_linked_credit(self.pawn, it)
        if self.state == self.USING and self.pc_jingles and not armed:
            self._pc_jingle_tick(dt)
        if self.state == self.USING and self.pc_credit3_timer > 0.0 and not armed:
            self.pc_credit3_timer -= dt
            if self.pc_credit3_timer <= pcprofile.TIMER_EPS:
                self.pc_credit3_timer = 0.0
                it, self.pc_credit3_item = self.pc_credit3_item, None
                w = self.pawn.world
                if it is not None and w is not None:
                    w.pc_s2_extra_credit(self.pawn, it)
        if self.state == self.USING and self.pc_icon_due is not None \
                and self.pawn.world.time >= self.pc_icon_due - pcprofile.TIMER_EPS:
            self.pc_icon_due = None
            nm = self.actions[self._next_index(self.index)]['item'] if self.actions else None
            nx = self.level.items.get(nm) if nm else None
            if self._pc_rush_icon is not None:
                self.pc_bubble_next = self._pc_rush_icon     # (the rush's case: _use)
                self._pc_rush_icon = None
            elif self._pc_icon_peek is not None:
                ic = self._pc_peek_icon(self._pc_icon_peek)  # (a silent tricked stand: _use)
                self._pc_icon_peek = None
                if ic is not None:
                    self.pc_bubble_next = ic
                    self.pc_shout_icon = None
            elif not (self.pc_shout_icon is not None and nx is not None and self._pc_keeps_shout(nx)):
                self.pc_bubble_next = self._pc_next_icon()
                self.pc_shout_icon = None    # the next case's ICON replaces the shout's
        if self.state == self.USING and self.pc_icon_at > 0.0 and not armed:
            self.pc_icon_at -= dt
            if self.pc_icon_at <= pcprofile.TIMER_EPS:
                self.pc_icon_at = 0.0
                self.pc_bubble_next = self._pc_next_icon()
                self.pc_shout_icon = None    # the next case's ICON replaces the shout's
        if self.state == self.USING and self._pc_icon_sched and not armed:
            self._pc_icon_tick(dt)
        it = self.item
        if self.state == self.USING and self.pc_bubble_next is None and it is not None \
                and getattr(it, 'pc_icon_clip', None) and not self._pc_use_tricked:
            sp = self.pawn.anim.sprite
            cur = sp.anims[sp.current].name if 0 <= getattr(sp, 'current', -1) < len(sp.anims) else None
            if cur == it.pc_icon_clip:
                self.pc_bubble_next = self._pc_next_icon()
                self.pc_shout_icon = None
        if self.state == self.USING and self.pc_fire_at > 0.0:
            # the PC's five-argument step fires so many seconds into the
            # tricked use, before the trick's own clip (PCFireAt,
            # docs/PC_ROUTINES.md "The fire's tail"); the paced use makes
            # the PC seconds wall seconds
            # (armed in this frame, by the use begun in it: the stand's
            # first frame is the next, as its clip's — the fire fell in the
            # last frame of the tick before its own, 108's brush at f15264
            # for tick 3054)
            if not (self._pc_fire_frame == pcprofile.FRAME or armed):
                self.pc_fire_at -= dt
            if self.pc_fire_at <= pcprofile.TIMER_EPS:
                self.pc_fire_at = 0.0
                it, self.pc_fire_item = self.pc_fire_item, None
                w = self.pawn.world
                if it is not None and w is not None and not it.pc_fired:
                    w.s1_fire(self.pawn, it)
        if self.state == self.USING and self.pc_hold > 0.0:
            # a hold whose end acts in its own frame — a callback's walk or
            # use, a clipless tricked stand's fire — counts whole frames
            # after the one that set it; one that ends the action hands over
            # through `_pending`, a frame on, and counts the frame it is set
            # in (109's pig out fired at f16984 for tick 3398; 103's leave
            # before the run to the first aid began at f8814 for 1764)
            now = (self._pc_hold_frame == pcprofile.FRAME and not pcprofile.SEASON2
                   and ((self.pc_hold_cb is not None and self._pc_hold_now)
                        or (self.pc_hold_cb is None and self._pc_stand_tricked and not self.pc_fire_at > 0.0))) \
                or self._pc_hold_skip == pcprofile.FRAME
            if not now:
                self.pc_hold -= dt
            # (the ticks counted in frames: what the subtractions leave of a
            # whole number of them is no frame more — 3 ticks' 0.25 s less
            # fifteen sixtieths, 4.9e-17, held 101's sofa a frame)
            if self.pc_hold <= pcprofile.TIMER_EPS:
                self.pc_hold = 0.0
                self.pc_fire_at = 0.0; self.pc_fire_item = None
                self.pc_credit_timer = 0.0; self.pc_credit_item = None
                self.pc_credit2_timer = 0.0; self.pc_credit2_item = None
                self.pc_credit3_timer = 0.0; self.pc_credit3_item = None
                self.pc_jingles = []
                cb, self.pc_hold_cb = self.pc_hold_cb, None
                if cb is not None:
                    cb()
                else:
                    self._finish()        # the held empty sequence completes
            return
        if self.state == self.USING and self.timer > 0.0:
            self.timer -= dt
            if self.timer <= 0.0:
                # a Duration that runs out only marks the action Finished
                # (RoutineAction.cs:91-98); AdvanceToNextAction follows and
                # the next start runs OnActionStopped alone (ActionManager.
                # cs:157-160) — no StopAction(bool) body, no angry postpone.
                # Data: L110 action 1 (Duration 1.0), whose TakeGround drains
                # in 4/7 s first, so this branch stays latent
                self._action_stopped()
                self._pending = 'advance'
                self._check_parked_runs()


def _dex_surprise(world, rt, item):
    """SurpriseActionFar.Item = alerter; CheckHiddenItem;
    StartSurpriseActionFar (DexterityComponent.cs:416-421). CheckHiddenItem
    un-hides the routine item a HideObjectDuringUse action tucked away
    (Rottweiler.cs)."""
    a = rt.action
    if a is not None and a.get('hide_object') and rt.item is not None:
        world.set_active_object_hidden(rt.item, False)
    if pcprofile.is_pc() and getattr(item, 'pc_minigame_ticks', None):
        # the PC's game lost: its object's `failed` action sends the
        # neighbour's `run` behaviour (GameLogic's registry fcn.1003ef32:
        # `run`, the UTF-16 string at 0x100b21c4, -> 0x1003e278; its step
        # 0x1003dec1, vtable 0x100b0f7c) — the alarm sound, a running GoTo
        # to the object (fcn.100080e1) and `search` there
        rt.pc_run_next = True
    rt.start_urgent(item)
    rt.pc_run_next = False               # a frozen manager never took it


class DexterityState:
    """One DexterityComponent (DexterityComponent.cs): the lockpick minigame.
    A wandering cursor must be held inside the field; the fill drains outside
    it and losing wakes the Rottweiler onto the item."""

    def __init__(self, world, spec):
        self.world = world
        self.spec = spec
        self.item = world.level.items.get(spec['item'])
        self.enabled = False             # Behaviour.enabled — armed by CanWoodyUse
        self.percent = 0.0               # PercentageDone
        self.first_time = False          # FirstTimeOnly
        self.fill_speed = 1.0
        self.rott_in_animation = False   # RottInAnimation
        self.start_again = False         # StartDexterityAgain
        self.update_aux = True
        self.wrong = False               # BackgroundTexture == Wrong
        self.fg = [0.0, 0.0, 0.0, 0.0]   # ForegroundRect (x, y, w, h) px
        self.bg = [0.0, 0.0, 0.0, 0.0]
        self.item_rect = [0.0, 0.0, 0.0, 0.0]
        self.rand_vec = [0.0, 0.0]       # UpdateMovementRandomVector
        self.last_rand_time = 0.0
        self.input = (0.0, 0.0)          # the frame's touch/mouse delta
        # the PC's game (tools/pcref/pc_minigames.py): the action's `time`,
        # its elapsed count, the level tick's accumulator, the game's own
        # tick count (+0x20), its rate (+0x18), the 10 % latch (+0x50), its
        # progress (+0x1c), the wobble's three phases (+0x28..+0x38), the
        # frame's mouse motion in screen px (the PC's thumb is the mouse
        # itself), the mouse, the field's middle (the level's point and its
        # screen px), the port's screen px to the PC's px and the pair the
        # last state message carried (the drawn thumb)
        self.pc_total = 0
        self.pc_elapsed = 0
        self.pc_acc = 0.0
        self.pc_ticks = 0
        self.pc_rate = 0
        self.pc_latch = False
        self.pc_progress = 0
        self.pc_phase = [0.0, 0.0, 0.0]
        self.pc_move = (0.0, 0.0)
        self.pc_mouse = [0.0, 0.0]
        self.pc_mid = None
        self.pc_mid_px = (0.0, 0.0)
        self.pc_k = 1.0
        self.pc_thumb = (0, 0)
        # a lost game's behaviour on its way: [seconds to the level tick
        # that offers it, its actor] (pc_offer_tick)
        self.pc_offer = None
        self._pc_frame0 = -1             # the frame the PC's game was made in (start)

    def start(self):
        """StartDexterity (DexterityComponent.cs:137-177)"""
        import random
        w = self.world
        self.enabled = True
        w.is_dexterity_on = True
        self.percent = 20.0
        ticks = getattr(self.item, 'pc_minigame_ticks', None) if pcprofile.is_pc() else None
        self.pc_total = int(ticks) if ticks else 0
        self.pc_elapsed = 0
        self.pc_acc = 0.0
        self.pc_ticks = 0
        self.pc_rate = 0
        self.pc_latch = False
        self.pc_progress = 0
        self.pc_move = (0.0, 0.0)
        if self.pc_total:
            self.percent = 0.0
        self.first_time = False
        self.wrong = False
        self._rng = random.Random(random.random())   # seeded from the run's random state (tests/run_tricks.py)
        if self.pc_total:
            # the constructor (fcn.100507f4) starts each wobble phase at
            # rand(8) quarter turns of its GetTickCount generator
            self.pc_phase = [self._rng.randrange(8) * pcprofile.S2_GAME_QUARTER
                             for _ in range(3)]
            # the field's middle: Woody's `minigame` hotspot, in the level's
            # px (y down) from his point (fcn.10049e01;
            # pcprofile.S2_GAME_HOTSPOT) — the object's `woody` hotspot the
            # use put him on, PCMinigameLift px above the room's floor line,
            # where the port keeps his point on its walking line and the
            # remaster's clip draws him from it (204's dispenser: 24 px up,
            # GetToyMachineDexterity's frame raised by its offset)
            hx, hy = pcprofile.S2_GAME_HOTSPOT
            lift = getattr(self.item, 'pc_minigame_lift', None) or 0
            self.pc_mid = (w.woody.sprite.x + hx / pcprofile.PX_PER_UNIT,
                           w.woody.floor_y() + (lift - hy) / pcprofile.PX_PER_UNIT) \
                if w.woody is not None else None
        else:
            self.pc_mid = None
        if w.snap_camera is not None:
            # SnapToWoodyImmediate (cs:149); the PC's scroll holds the field's
            # middle there (GFXEngine 0x1000ab08-0x1000ab7e, dexterity_focus)
            if self.pc_mid is not None:
                w.snap_camera(self.pc_mid)
            else:
                w.snap_camera()
        W, H = w.screen_size
        sx, sy = w.screen_point(self.spec['x'], self.spec['y'])
        fa = self.spec['fg_aux']; ba = self.spec['bg_aux']
        ia = self.spec['item_aux']
        # the original divides in int (Screen.height * 190 / 800 etc,
        # DexterityComponent.cs:158-169) — 600*190/800 is 142, not 142.5
        fh = H * 80 // 800; fw = W * 80 // 1280
        self.fg = [sx - fw / 1.2 + fa.get('x', 0.0),
                   sy - fh * 2.5 + fa.get('y', 0.0), fw, fh]
        bh = H * 190 // 800; bw = W * 190 // 1280
        self.bg = [sx - bw / 1.5 + ba.get('x', 0.0),
                   sy - (bh + bh / 3.0) + ba.get('y', 0.0), bw, bh]
        if self.pc_mid is not None:
            # the PC's field is drawn round its middle at its textures' own
            # sizes (hud._draw_pc_game); its px are the level's, 1/96 unit
            # (pcprofile.PX_PER_UNIT), so a PC px is the camera's screen px
            # a unit over it; the mouse starts on the middle (0x1000ab81-
            # 0x1000abb8: the middle's screen point to the scene's +8,
            # slot 0x48)
            mx, my = self.pc_mid
            cx, cy = w.screen_point(mx, my)
            self.pc_k = (cy - w.screen_point(mx, my + 1.0)[1]) / pcprofile.PX_PER_UNIT
            self.pc_mid_px = (cx, cy)
            self.pc_mouse = [cx, cy]
            self.pc_thumb = (0, 0)
        ih = H * 80 // 800; iw = W * 80 // 1280
        self.item_rect = [sx - iw / 1.2 + ia.get('x', 0.0),
                          sy - ih * 2.5 + ia.get('y', 0.0), iw, ih]
        if w.woody is not None:
            w.woody.freeze()                  # Woody.Freeze
            w.woody.movement_paused = True
        if self.spec['hide_object'] and self.item is not None:
            w.set_object_hidden(self.item, True)
        if self.pc_total:
            # the game is made in Woody's job pass of a level tick (the
            # use_object step, fcn.10041735: [level+0xc]) and has its first
            # update at the end of that tick (0x1004482b); the action step
            # made with it only sets up on its first run (0x100020c0, state
            # 0 -> 1). This frame is that tick's first: the next update a
            # whole tick on (_pc_tick)
            self._pc_frame0 = pcprofile.FRAME
            self._pc_update()

    def tick(self, dt):
        """FixedUpdate (DexterityComponent.cs:183-271), the running branch"""
        if not self.enabled:
            return
        w = self.world
        if self.start_again:
            self.start_again = False
            self.start()
        if self.update_aux and not self.pc_total and (w.can_mother_see_woody()
                                                      or w.can_rottweiler_see_woody()):
            # (the remaster's rule, DexterityComponent.cs:192-199: a watcher
            # in sight puts the game off. The PC's game object has no such
            # test — fcn.100508a1 rates the thumb and nothing else; a
            # watcher's business there is the catch — and 206's Mother in her
            # deck chair is inside a hideout, blind to him: the original's
            # run plays the denture machine under her from 2010 to 2080)
            self.update_aux = False
            self.cleanup()
            self.start_again = True
            return
        if self.pc_total:
            # the PC's thumb is the mouse (fcn.100508a1 reads it each level
            # tick): the frame's motion moves it one to one, with neither the
            # remaster's drift nor its margins
            mx, my = self.pc_move
            self.pc_move = (0.0, 0.0)
            self.input = (0.0, 0.0)
            self.pc_mouse[0] += mx
            self.pc_mouse[1] += my
            self._pc_tick(dt)
            return
        dx, dy = self.input
        self.input = (0.0, 0.0)
        rx, ry = self._random_move()
        if not self.first_time:
            self.first_time = True
        elif self._check_margins():
            self.fg[0] += (dx + rx) * dt
            self.fg[1] -= (dy + ry) * dt
            self.fill_speed = 1.0         # cs:243: unconditional, so the
                                          # margin boost never survives
        W, H = w.screen_size
        ratio_x = 1280.0 / W
        ratio_y = 800.0 / H
        w1 = abs(self.fg[0] + self.fg[2] / 2.0) * ratio_x
        w2 = abs(self.bg[0] + self.bg[2] / 2.0) * ratio_x
        h1 = abs(self.fg[1] + self.fg[3] / 2.0) * ratio_y
        h2 = abs(self.bg[1] + self.bg[3] / 2.0) * ratio_y
        sway = 25.0 - (abs(w1 - w2) + abs(h1 - h2))
        sway = max(-25.0, min(25.0, sway))
        self.percent += sway * self.fill_speed * dt
        if self.percent >= 85.0:                   # CompletedPercentage
            self._win()
        elif self.percent <= 10.0:
            if self.item is not None and self.item.dexterity_cannot_lose:
                self.percent = 12.0
            else:
                self._lose()

    def add_mouse(self, xrel, yrel):
        """the player's mouse motion, screen px: the PC's thumb follows it one
        to one (pc_move), the remaster's pick takes it as the touch delta at
        25 (the viewer's scale, DexterityComponent.FixedUpdate cs:227)"""
        if self.pc_total:
            self.pc_move = (self.pc_move[0] + xrel, self.pc_move[1] + yrel)
        else:
            self.input = (self.input[0] + xrel * 25.0, self.input[1] - yrel * 25.0)

    def middle(self):
        """the field's middle in screen px: the PC's game's (pc_mid_px), the
        remaster's field's centre"""
        if self.pc_total:
            return self.pc_mid_px
        return (self.bg[0] + self.bg[2] / 2.0, self.bg[1] + self.bg[3] / 2.0)

    def pointer(self):
        """the thumb's point in screen px: the PC's mouse, the remaster's
        pick's centre"""
        if self.pc_total:
            return tuple(self.pc_mouse)
        return (self.fg[0] + self.fg[2] / 2.0, self.fg[1] + self.fg[3] / 2.0)

    def _pc_offset(self):
        """the mouse's displacement from the field's middle as the PC's game
        reads it (pcprofile.s2_game_offset: whole px, x 10, each axis held),
        in the level's px (pc_k)"""
        ox = (self.pc_mouse[0] - self.pc_mid_px[0]) / self.pc_k
        oy = (self.pc_mouse[1] - self.pc_mid_px[1]) / self.pc_k
        return pcprofile.s2_game_offset(int(ox), int(oy))

    def _pc_push(self, px, py):
        """the level tick moves the mouse by the game's output (whole PC px)"""
        self.pc_mouse[0] += px * self.pc_k
        self.pc_mouse[1] += py * self.pc_k

    def _pc_tick(self, dt):
        """the PC's game, once a level tick (12 a second): the DoAction step
        (fcn.10001b2c) is Woody's job — the use_object step pushes it on his
        list (fcn.10049246, [actor+0x18]), his tick runs it (fcn.100492a8,
        from the actors' pass fcn.10044234 the level update 0x100442b3
        calls at 0x100445f8) — and the game's update
        (fcn.100508a1) comes after it at 0x1004482b, so a tick adds the rate
        the last update left: the step adds it to the action's elapsed count,
        clamped at its `time`, and hands the game the progress, elapsed x 100
        / time (fcn.100507dd, latching at 10); the count at the action's time
        wins it (the object's action), below 0 fails it (the `failed`
        action); then the update (_pc_update)"""
        if pcprofile.FRAME == self._pc_frame0:
            return
        self.pc_acc += dt
        step = 1.0 / pcprofile.TICKS_PER_SECOND
        while self.pc_acc >= step - pcprofile.TIMER_EPS and self.enabled:
            self.pc_acc -= step
            self.pc_elapsed = min(self.pc_elapsed + self.pc_rate, self.pc_total)
            if self.pc_elapsed < 0:
                # the `failed` action: the PC game can always be lost (201's
                # toolbox too, the mobile's DexterityCannotLose); its
                # behaviour sends the neighbour running — straight or through
                # Olga's shout (203) — or reaches 201's `aux`, the tutorial's
                # director, which relays the run (TutorialPC201.on_behaviour),
                # or nobody (212's spikes, 213's pinata: PCMinigameFailed).
                # The game's job ends on the next tick (its state 2) and the
                # use_object step behind it pushes the `failed` job in front
                # of itself (0x10004d51-0x10004d69), whose first update is a
                # tick later; the job posts the behaviour as it ends, its
                # PCMinigameFailedTicks after that (fcn.1004000a,
                # 0x10002708), and it is offered on the tick after the post
                # (pc_offer_tick)
                self.pc_elapsed = 0
                self.pc_progress = 0
                self.percent = 0.0
                failed = getattr(self.item, 'pc_minigame_failed', None)
                ft = getattr(self.item, 'pc_minigame_failed_ticks', None) or 0
                self._lose(alert=False)
                if failed in ('neighbor', 'olga', 'aux'):
                    self.pc_offer = [(ft + 3) * step - self.pc_acc, failed]
                return
            self.pc_progress = self.pc_elapsed * 100 // self.pc_total
            if self.pc_progress >= 10:
                self.pc_latch = True
            self.percent = float(self.pc_progress)
            if self.pc_elapsed >= self.pc_total:
                self._win()
                return
            self._pc_update()

    def _pc_update(self):
        """GameLogic.dll's game object (fcn.100508a1): it puts the thumb back
        on the middle over its first three ticks and leaves the rate at 0;
        after them it rates the thumb by its distance to the field's middle
        and pushes it by the wobble (pcprofile.s2_game_rate / s2_game_push,
        the factor from the combination's levels, PCMinigameLevels)"""
        levels = getattr(self.item, 'pc_minigame_levels', None) or (0, 0)
        self.pc_ticks += 1
        dx, dy = self._pc_offset()
        # the state message's pair, sent before the push: the drawn thumb
        # (hud._draw_pc_game)
        self.pc_thumb = pcprofile.s2_game_thumb(dx, dy, self.pc_ticks)
        if self.pc_ticks < 4:
            self._pc_push(int(-dx * 1000 / 10000), int(-dy * 1000 / 10000))
            self.pc_rate = 0
        else:
            self.pc_rate = pcprofile.s2_game_rate(dx, dy, self.pc_progress, self.pc_latch)
            self._pc_push(*pcprofile.s2_game_push(dx, dy, self.pc_progress,
                                                  levels, self.pc_phase))
        self.wrong = self.pc_rate < 0

    def _random_move(self):
        """UpdateRandomMovement (cs:341-359); Dificulty is 2"""
        w = self.world
        if w.time - self.last_rand_time > 1.0:
            self.last_rand_time = w.time
            self.rand_vec[0] = self._rng.randrange(-20, 20)
            if self._rng.randrange(-1, 1) < 0:
                self.rand_vec[0] = -self.rand_vec[0]
            self.rand_vec[1] = self._rng.randrange(-20, 20)
            if self._rng.randrange(-1, 1) < 0:
                self.rand_vec[1] = -self.rand_vec[1]
        return self.rand_vec[0] * 2.0, self.rand_vec[1] * 2.0

    def _check_margins(self):
        """CheckMargins (cs:273-339): clamp into the inner window; touching a
        margin shows the alarm field and boosts the drain"""
        mx = self.bg[2]; my = self.bg[3]
        left = mx * 0.2 + self.bg[0]
        up = my * 0.2 + self.bg[1]
        right = self.bg[0] + self.bg[2] - mx * 0.6
        down = self.bg[1] + self.bg[3] - my * 0.6
        self.wrong = False
        if self.fg[0] <= left:
            self.fg[0] = left
            self.wrong = True
        elif self.fg[0] > right:
            self.fg[0] = right
            self.wrong = True
        if self.fg[1] <= up:
            self.fg[1] = up
            self.wrong = True
        elif self.fg[1] > down:
            self.fg[1] = down
            self.wrong = True
        # CheckMargins sets FillSpeed=1.2, but FixedUpdate's line 243
        # unconditionally resets it to 1 before the drain reads it
        # (DexterityComponent.cs:237-243, 254) — the boost is dead code;
        # only the `wrong` background art survives
        return True

    def _win(self):
        """WinDexterity (cs:369-388)"""
        w = self.world
        woody = w.woody
        if woody is not None:
            woody.mouse_click_after_dexterity = True
            woody.dexterity_done = True
        self.cleanup()
        if woody is not None and self.pc_total:
            # the PC's action job ends in the tick after the one its count
            # reached the time in, and the step behind it goes on in the
            # next — the opened container's `open`, its `take`: his retry
            # is that last tick's last frame, as a walk's arrival is its
            # last move's (201's toolbox on the original: the count full in
            # 1278, ms0 in 1279, `open` built in 1280, `take` in 1283)
            woody._pc_dex_retry = pcprofile.FRAME + 2 * 5 - 1
            woody.input_locked = True
        it = self.item
        if it is None:
            return
        if it.dexterity_run_other and it.sprite is not None:
            # DexterityOtherAnimation is the literal N2TrickItemUseNormal
            # (cs:374-379) — both carriers serialize UseNormal as NONE
            w.play_item_anim(it, 'N2TrickItemUseNormal')
        if it.activate_trick_if_search:
            it.tricked = True
        if it.dexterity_trick_item or it.take_item_count > 0:
            self.start_again = True

    def _lose(self, alert=True):
        """LoseDexterity (cs:361-367)"""
        self.cleanup()
        w = self.world
        if w.woody is not None and w.woody.anim.has('DexterityFailed'):
            w.woody.anim.play_single('DexterityFailed')
        self.start_again = True
        if alert:
            self.alert()

    def _pc_failed_clip(self):
        """the PC's `failed` behaviour on an actor other than the neighbour
        plays that actor's action of the behaviour's name first — 203's Olga
        `shout`: shout_chinese, 69 frames at 12 a second, then eat_chinese
        (cn_c2's olga record; PCMinigameFailedClip) — and that action's own
        behaviour, the neighbour's `run`, is posted as its job ends, the
        clip's `ticks` after its first update (pc_offer_tick)"""
        fc = getattr(self.item, 'pc_minigame_failed_clip', None)
        pawn = self.world.pawns.get(fc['role']) if fc else None
        if pawn is None or not pawn.anim.has(fc['clip']):
            return
        anim = pawn.anim
        then = fc.get('then')
        anim.clip_pace = {fc['clip']: float(fc['secs'])}

        def back():
            anim.clip_pace = None
            anim.time_scale = 1.0
            if then and anim.has(then):
                anim.play_looping(then)
        anim.play_sequence([fc['clip']], on_end=back, as_sequence=False)

    def pc_offer_tick(self, dt):
        """a lost PC game's behaviour reaching its actor: the `failed`
        action's job posts it as it ends (state 2, fcn.1004000a), in the
        actors' pass, and the level update's walker (fcn.1003fc90, at
        0x100445f1, before that pass) makes it on the next level tick
        (fcn.1003e769) and offers it to the actor (fcn.1004b27f ->
        fcn.1004abcf), again every tick until it is taken. 201's `aux`
        relays the run (TutorialPC201.on_behaviour); 203's Olga takes her
        `shout` at once — her handler's update pushes the action, whose job
        starts in that tick's pass — and its job posts his `run` as it ends
        (_pc_failed_clip). The neighbour's jobs vote front to
        back (slot 5) and a passing job whose +4 is 0 refuses the offer:
        his level script's walks are made with 1 (fcn.1000e3e0 ->
        fcn.10007a10, the GoTo job 0x100ab3d8 storing it at 0x10007350) and
        its actions with 0 (fcn.1000efcd's push 0, the direct fcn.10002cd5
        calls' zeroed ebx) — so a walk is cut at once and an action runs to
        its end, the run then taken as his next walk begins (the mobile's
        DexterityAlert and its deferred watcher, a level tick apart)"""
        self.pc_offer[0] -= dt
        if self.pc_offer[0] > 1e-9:
            return
        left, actor = self.pc_offer
        self.pc_offer = None
        w = self.world
        step = 1.0 / pcprofile.TICKS_PER_SECOND
        if actor == 'aux':
            ls = w.level_script
            if getattr(ls, 'on_behaviour', None) is not None:
                ls.on_behaviour('run', self.item)
            return
        if actor == 'olga':
            self._pc_failed_clip()
            fc = getattr(self.item, 'pc_minigame_failed_clip', None) or {}
            self.pc_offer = [(int(fc.get('ticks') or 0) + 1) * step + left, 'neighbor']
            return
        rott = w.pawns.get('Rottweiler')
        rt = next((r for r in w.routines if r.pawn is rott), None) \
            if rott is not None else None
        if rt is None or self.item is None:
            return
        if rott.state == rott.WALK:
            _dex_surprise(w, rt, self.item)
        else:
            self.pc_offer = [step + left, 'neighbor']

    def cleanup(self):
        """CleanUp (cs:390-406)"""
        w = self.world
        w.is_dexterity_on = False
        self.enabled = False
        self.wrong = False
        if w.woody is not None:
            w.woody.unfreeze()                 # Woody.UnFreeze
            w.woody.movement_paused = False
        it = self.item
        if it is not None and (it.hide_in_dexterity or self.spec['hide_object']):
            w.set_object_hidden(it, False)

    def alert(self):
        """DexterityAlert (cs:414-426): a walking Rottweiler surprises onto
        the item at once; otherwise the item's Update watcher waits for him"""
        w = self.world
        rott = w.pawns.get('Rottweiler')
        if rott is None or self.item is None:
            return
        rt = next((r for r in w.routines if r.pawn is rott), None)
        if rt is not None and rott.state == rott.WALK:
            _dex_surprise(w, rt, self.item)
        else:
            self.rott_in_animation = True


class ProgressBarState:
    """One ProgressBar component (ProgressBar.cs): the sleep bar that fills
    while its item's use sequence sits between two element indices, putting
    the owning pawn to sleep for the duration."""

    def __init__(self, world, spec):
        self.world = world
        self.spec = spec
        self.item = world.level.items.get(spec['item'])
        self.blind = spec['blind']
        self.mother_210 = spec['mother_210']
        self.active = spec['active']     # the GameObject's active state
        self.disabled = False            # Behaviour.enabled = false
                                         # (DisableProgressBar, cs:303-307)
        # Start (cs:77-105)
        self.visible = False
        self.progress = 0.0
        self.executed_once = True        # ExecutedOnce
        self.execute_once_2 = True
        self.execute_once_3 = True
        self.execute_once_4 = True
        self.seconds = 0.0               # SecondsCount
        self.stop_progress = False       # StopProgressBar
        self.is_pawn_hud = spec['actor'] in ('Rottweiler', 'Mother')
        self.hud_tex = spec['rott_hud'] if spec['actor'] == 'Rottweiler' \
            else spec['mother_hud']
        # OnEnable (cs:108-114)
        world.subscribe('mother_urgent', self.stop_for_urgency)
        world.subscribe('mother_urgent_stop', self.resume_after_urgency)

    @property
    def pawn(self):
        """SelectedPawn; resolved late — the pawns spawn after the level
        components are built (Start does the same lookup, cs:82-105)"""
        return self.world.pawns.get(self.spec['actor'])

    def tick(self, dt):
        """Update (ProgressBar.cs:123-173)"""
        if not self.active or self.disabled or self.item is None \
                or self.pawn is None:
            return
        w = self.world
        # the once-only cancel when the pawn spots Woody or an urgency stops
        # the bar (cs:125-142); a non-Mother210 bar dies for the level
        if self.execute_once_3 and self.spec['actor'] == 'Mother' and \
                (w.can_mother_see_woody() or self.stop_progress):
            self.execute_once_3 = False
            self.set_sleeping(False)
            if not self.mother_210:
                self.active = False
        elif self.execute_once_4 and self.spec['actor'] == 'Rottweiler' and \
                (w.can_rottweiler_see_woody() or self.stop_progress):
            self.execute_once_4 = False
            self.set_sleeping(False)
            if not self.mother_210:
                self.active = False
        idx = self._check_state(self.item.current_sequence)   # cs:143
        if idx == -1:
            return
        s = self.spec['seqs'][idx]
        if s['AnimationStartIndex'] <= self.item.current_seq_index \
                < s['AnimationEndIndex']:                      # cs:148
            if self.pawn.pc_frozen:
                # the PC's bar (fcn.1000b154's object, a job of its actor's
                # queue) counts no tick while a scene has that actor paused
                # (World._pc_freeze): 210's Mother's nap ran 41.3 s for its
                # 20.5 through his fall into the empty pool (the bar probe,
                # 2026-10-03), 214's chair sleep 63.6 for 50
                return
            self.seconds += dt
            if self.executed_once:
                self.set_sleeping(True)
            if self.seconds <= s['Duration']:
                self.progress = self.seconds / s['Duration']
            else:
                self.progress = 1.0
        elif self.execute_once_2 and self.visible:             # cs:164-172
            self.execute_once_2 = False
            self.set_sleeping(False)
            if not self.mother_210:
                self.active = False

    def set_sleeping(self, value):
        """SetSleeping (cs:175-225): the pawn's IsSleeping detection gate and
        the HUD face swap with the think bubble disabled"""
        self.executed_once = False
        self.visible = value
        self.pawn.is_sleeping = value
        if self.spec['actor'] in ('Rottweiler', 'Mother'):
            self.pawn.hud_blind = bool(value and self.blind)
            self.pawn.hud_disable_think = value

    def disable(self):
        """DisableProgressBar (ProgressBar.cs:303-307), the
        GameInfo.DisableProgressBar subscriber fired by FinishAnimationEnded
        (GameInfo.cs:346, 535-541): SetSleeping(false) — the pawn wakes for
        the HUD, the bar and its face drain vanish — and the behaviour is
        disabled. Only an active bar is subscribed (OnEnable/OnDisable,
        cs:108-121); a bar killed by SetActive(false) is not."""
        if not self.active or self.disabled:
            return
        self.set_sleeping(False)
        self.disabled = True

    def stop_for_urgency(self):
        """StopForUrgency (cs:233-237)"""
        self.set_sleeping(False)
        self.stop_progress = True

    def resume_after_urgency(self):
        """ResumeAfterUrgency (cs:227-231)"""
        if self.item is not None:
            self.item.current_seq_index = -1
        self.restore()

    def restore(self):
        """RestoreVariables (cs:291-301)"""
        self.visible = False
        self.progress = 0.0
        self.executed_once = True
        self.execute_once_2 = True
        self.execute_once_3 = True
        self.execute_once_4 = True
        self.seconds = 0.0
        self.stop_progress = False

    def _check_state(self, state):
        """CheckAnimationSequenceState (cs:279-289)"""
        for i, s in enumerate(self.spec['seqs']):
            if s['AnimationSequence'] == state:
                return i
        return -1


class World:
    def __init__(self, level, sound_sink=None, music=None, defer_music=False):
        self.level = level
        self.woody = None
        self.pawns = {}
        self.routines = []
        # (catcher, target, maxd, same_zone, reach): a walk toward a pawn
        # that RoutineActionMove.Finished ends by distance
        self._hit_watches = []
        self.game = GameState(level.game_info)
        if pcprofile.is_pc() and getattr(level, '_season2', False):
            self.game.lives = 3           # the PC's three attempts (4PDA, 2017)
        self.inventory = InventoryState()
        # InventoryManager.InventoryItems is a serialized List<Inventory>
        # (InventoryManager.cs:5): Unity deserializes it before any Start,
        # so Woody holds it from the first frame with no OnInventoryAdded —
        # L209 ships the pen knife (HUD.OnGUI's FirstInventoryItem draw only
        # runs Inventory.Initialize on it, HUD.cs:972-978: the icons and the
        # localized strings, which the port resolves at draw time)
        self.inventory.items = [dict(e) for e in level.inventory_items]
        # the MusicPlayer port: the entrance clap fires at load, the level
        # track follows after the first-run delay (MusicPlayer.Start,
        # PlayLevelMusic — MusicPlayer.cs:44-51, 88-98; Level.cs:295-297)
        self.music_bank = music
        self.sound_sink = sound_sink
        self._last_input_time = 0.0      # Woody.LastInputTime
        self.pay_log = []                # (t, item, points, hot) per paid trick under the profile
        self.pc_jingle_log = []          # the level time of each trick jingle (pc_trick_jingle)
        # the PC's Season 1 success check (game.exe fcn.00436bb0): the flag +0x8a
        # a trick's StopMsg sets (fcn.0047bc90), read and cleared by the level's
        # state function on the same tick; the last fire's item
        self._pc_end_check = False
        self._pc_last_fire = None
        self._pc_end_hook = None          # (item, PCEndAfter): a flag-1 step's later StopMsg
        # the PC's Season 2 scene flag, the level's +0x6e: the camera
        # callbacks store it first (fcn.10040137 from fcn.1000d31a / fcn.1000d559)
        # and the completion check (fcn.10041086) tests done == reachable only
        # while it is clear; the reaction whose SHOUT's end drops it and the
        # latest scene's token (pc_scene_start)
        self._pc_scene = False
        self._pc_scene_up_for = None     # the trick item whose scene its step's first visit raised (pc_scene_pre)
        self._pc_scene_pre = None        # ... (the routine, that visit's station, the trick item) until its flow takes the scene over
        self._pc_scene_by = None         # the actor whose sequence the scene's start and end run in
        # the PC's Trick Camera (pc_trick_camera): the user's option where
        # the app's prefs hold one (None: the original's default), the pawns
        # the scene up has paused, the pawn its camera is on, and a click of
        # the player's that waits for Woody's release
        self.trick_camera = None
        # the seed of the Season 2 level's generator (pc_s2_random)
        self.pc_seed = None
        self._pc_s2_rng = None
        self._pc_scene_hold = None       # (his pawn, the flags): a scene's start waiting for Woody's mini-game
        self._pc_scene_frozen = ()
        self.pc_scene_camera = None
        self._pc_frozen_click = None
        self.pc_trick_pan = None         # Season 1's Trick Camera: the point the view scrolls to (pc_trick_pan_start)
        self._pc_scene_shout = None
        self._pc_scene_use = None         # (routine, station, token): dropped at the stand's end
        self._pc_scene_token = 0
        self._pc_board_score = False      # the PC's Season 2 board reads the score (_win)
        self._pc_clock_end = None         # the level's time at the board (the PC's HUD clock stops)
        self._entrance_hello = False
        self._open_furniture = []        # SearchItem.CloseTime holders
        self.snap_request = None         # HUD face clicks -> CameraMover
        self.camera_frozen = False       # GameCamera.Freeze (FinishGame)
        # Woody.PlayFinishAnimation's deferral pair (Woody.cs:1104-1128):
        # a finish that arrives mid-door-pass or while hiding waits
        # (ShouldPlayFinish) for the arrival / the leave animation's end;
        # IsPlayingFinish routes the win/lose pose's end into
        # FinishAnimationEnded (Woody.cs:325-327)
        self.should_play_finish = False  # Woody.ShouldPlayFinish
        self.is_playing_finish = False   # Woody.IsPlayingFinish
        self._music_timer = None
        # the PC's Season 1 level music (_pc_music_tick): the set the level
        # drew (game.exe fcn.0040eef0(2) on the app's Mersenne Twister ->
        # fcn.0040ef50: ingame1 or ingame2 — the scene's LevelSounds or
        # AlternateLevelSounds; its own generator, the world's draws
        # untouched), the posts' clock and the override (fast: the pets'
        # alarm run)
        self._pc_music_on = False
        self._pc_music_poll = 0.0
        self._pc_music_override = None
        self._pc_music_set = _PC_MUSIC_RNG.choice((1, 2)) \
            if self._pc_music_s1(level) else None
        # the exit door's confirmation (Pawn.cs:1378-1383 ->
        # Woody.ShowExitConfirmation, Woody.cs:552-556): the application
        # hangs its ExitConfirmation dialog here; without one (the bare
        # viewer) the pass runs straight through
        self.show_exit_confirmation = None
        # the tutorial layer (runtime/tutorial.py): GameInfo.LevelScript;
        # the signal sites below call its hooks when the application set it
        self.level_script = None
        # GameInfo.CalculateScore's tail is Level.SaveScore (GameInfo.cs:
        # 409/429-435) — the application saves the progress here, right
        # after the numbers exist (the all-tricks win raises GameEnding
        # 2.5 s before FinishGame computes them, cs:226-236)
        self.on_score_computed = None
        if music is not None and level.music is not None and not defer_music:
            # the viewer alone: its t=0 is IntroAnimation.StartGame; the clap
            # and the 15 s Invoke started intro_total earlier, at the scene
            # load (MusicPlayer.Start cs:43-51, Level.cs:295-297): the clap
            # resumes intro_total in, the track follows at 15 - intro_total.
            # The application runs the title cards itself and calls
            # start_music(elapsed) at StartGame instead.
            intro = level.music.get('intro_total') or 0.0
            self.play_clap(intro)
            self.start_music(intro, clap=False)
        self.hud = None                  # set by the viewer; the description
                                         # bubble and whistle land here
        self.players = {id(s): AnimPlayer(s, sound_sink) for s in level.sprites}
        for d in level.doors:
            if d.sprite is not None:
                d.sprite = self.players.get(id(d.sprite))
            # Door.Start's DisableOnStart deactivation (Door.cs:63-66)
            if d.disabled and d.sprite is not None:
                d.sprite.sprite.hidden = True
        # Zone.ZoneEnter / ZoneLeave: items whose EnterZone / LeaveZone anims
        # react when a pawn passes a door of their zone
        self._zone_items = {}
        for it in level.items.values():
            if it.enter_zone or it.leave_zone:
                self._zone_items.setdefault(it.zone, []).append(it)
        # Alerter.Start: one FSM per pet; Zone.NoticeOnEnterItems from
        # TrickItem.Start's NoticeWhenEnterZone registration
        # an inactive GameObject gets no Update, hence no FSM (Level112's dog
        # is enabled later by its level script); the sprite exists only for
        # active objects
        self.alerters = {it.pid: AlerterFSM(self, it)
                         for it in level.items.values()
                         if it.kind == 'Alerter' and it.sprite is not None}
        self.notice_items = {}
        for it in level.items.values():
            if it.notice_enter:
                self.notice_items.setdefault(it.zone, []).append(it)
        # Zone.NoticeWhenNearItems from TrickItem.Start's NoticeWhenWalkNearby
        self.near_items = {}
        for it in level.items.values():
            if it.notice_near:
                self.near_items.setdefault(it.zone, []).append(it)
        self._delayed = []               # (seconds left, fn) Invoke timers
        # the PC profile's Season 2 respawn (pcprofile.s2_respawn): the catch
        # fiber's span on Woody's queue up to its case 5 (the flag 0x10000),
        # and the seconds left on the respawn timer after it
        self._pc_catch_seq = False
        self._pc_respawn_left = 0.0
        self._pc_landing = None          # the `respawn` action's run (_pc_landing_tick)
        self.snake_aux_208 = False       # GameInfo.SnakeAux208 (the L208 chain)
        self._entrance_timer = None      # Woody's walk-in countdown
        self._pc_s1_entrance = None      # the PC's Season 1 start (PCStart), its job's walk
        self._pc_s1_armed = False
        self.time = 0.0                  # Time.time for the alarm intervals
        self._woody_show_after = []      # Woody.ItemToShowAfterAnim queue
        self._woody_layer_restore = []   # (pawn, depth) from the hide layers
        self._woody_use_anim_item = None  # Woody.itemAux (HideDuringWoodyUseAnim)
        self.flag_aux = False            # GameInfo.flagAux (the OlgaWCUse shot)
        self._woody_use_anim_hidden = False
        self.behavior_objs = []          # live level-behavior instances
        self.search_behavior = None      # Woody.SearchBehavior
        self.events = {}                 # the behaviors' static C# events
        # the ProgressBar components (ProgressBar.cs)
        self.progress_bars = [ProgressBarState(self, s)
                              for s in level.progress_bars]
        # the DexterityComponent minigames (DexterityComponent.cs)
        self.is_dexterity_on = False     # GameInfo.IsDexterityOn
        self.menu_open = False           # InGameMenu enabled (timeScale=0)
        self.menu_toggle_hook = None     # the application's InGameMenu.Toggle
        self.screen_size = (800, 600)    # the viewer overrides these two
        self.screen_point = self._default_screen_point
        self.snap_camera = None          # CameraMover.SnapToWoodyImmediate
        self.dex_states = {pid: DexterityState(self, s)
                           for pid, s in level.dexterity.items()}
        # Item.InvUsed (Item.cs:628): the inventory the running dexterity
        # was armed with, removed on completion (cs:1442, 1472, 1479, 1505);
        # one game-wide slot here, as only one dexterity runs at a time
        self._dex_inv_used = None
        for ds in self.dex_states.values():
            if ds.item is not None:
                ds.item.dexterity_hide_object = ds.spec['hide_object']
        # Item.Start ends in SetPrimed(Primed): the initial primed visibility
        # (Item.cs:697, 1219-1235)
        for it in level.items.values():
            if it.sprite is not None:
                if it.show_only_when_primed:
                    it.sprite.hidden = not it.primed
                if it.hide_when_primed and it.primed:
                    it.sprite.hidden = True
        # the Start-time plays that give an item controller its first
        # CurrentAnimation (every item sprite loads with none, scene.py
        # _add_sprite)
        self._start_item_animations()
        # Drawing.Start parks its smear hidden (Drawing.cs:17-22)
        for it in level.items.values():
            if it.kind == 'Drawing' and it.sprite is not None:
                it.sprite.hidden = True
        # TrickItem.OnItemAnimationCompleted (TrickItem.cs:1059-1079): the
        # zone poses and an AnimateAfterUse use pose return to idle
        for it in level.items.values():
            if it.kind in TRICK_KINDS and it.sprite is not None:
                p = self.players.get(id(it.sprite))
                if p is not None:
                    p.single_end_hook = \
                        (lambda name, i=it: self._item_anim_completed(i, name))

    def on_mouse_hover(self, item):
        """TrickItem.OnMouseHover (TrickItem.cs:557-565): the hover pose
        plays while the item is untricked and not already playing it"""
        if item.kind not in TRICK_KINDS:
            return
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is None or not item.animating or not item.hover_anim:
            return
        if item.is_tricked(self.level.items):
            return
        # !AnimController.IsPlaying(HoverAnim): a null CurrentAnimation is
        # "not playing" (AnimationControllerBase.cs:403-410)
        if p.has(item.hover_anim) and \
                (p.anim is None or p.anim.name != item.hover_anim):
            self.play_item_anim(item, item.hover_anim)

    def toggle_menu(self):
        """Woody.ToggleMenu -> InGameMenu.Toggle (InGameMenu.cs:28-61):
        Enable freezes time, Disable resumes it. The application hangs the
        widget tree on menu_toggle_hook (runtime/app.py's InGameMenu); the
        bare viewer keeps the pause and the HUD fill hide alone."""
        if self.menu_toggle_hook is not None:
            self.menu_toggle_hook()
        else:
            self.menu_open = not self.menu_open

    def dexterity_focus(self):
        """the camera's point while a dexterity game is on: Woody
        (GameCamera.Freeze + SnapToWoodyImmediate, DexterityComponent.cs:149,
        171); the PC's game holds its field's middle there (GFXEngine
        0x1000ab08-0x1000ab7e: the scroll puts it at the middle of the scene,
        pcprofile.S2_GAME_HOTSPOT)"""
        for ds in self.dex_states.values():
            if ds.enabled and ds.pc_mid is not None:
                return ds.pc_mid
        return self.woody.sprite.x, self.woody.sprite.y

    def _default_screen_point(self, x, y):
        """WorldToScreenPoint with the y flip, camera on Woody — the viewer
        swaps in its real (clamped) camera"""
        W, H = self.screen_size
        cx = self.woody.sprite.x if self.woody is not None else 0.0
        cy = self.woody.sprite.y if self.woody is not None else 0.0
        aspect = W / float(H)
        sx = (x - cx) / (3.0 * aspect) * (W * 0.5) + W * 0.5
        sy = (y - cy) / 3.0 * (H * 0.5) + H * 0.5
        return sx, H - sy

    def activate_progress_bar(self, item, actor):
        """ProgressBarObject.SetActive(true) (Item.cs:831-834, 861-864,
        1110-1113, 1322-1325): the bar's GameObject ships inactive; OnEnable
        re-arms its variables (ProgressBar.cs:108-114)"""
        if not item.progress_bar_animation or item.progress_bar_object is None:
            return
        for pb in self.progress_bars:
            if pb.spec['go'] == item.progress_bar_object \
                    and pb.spec['actor'] == actor and not pb.active:
                pb.active = True
                pb.restore()

    def _on_compound_trick_done(self, item):
        """Item.OnCompoundTrickDone (Item.cs:2161-2169): counts once while
        the item has not paid its plain trick yet, with the statue strip and
        the whistle"""
        if not item.already_tricked:
            self.game.compound_tricks += 1
            if self.hud is not None:
                self.hud.statue_anim.restart()     # PlayStatueAchieved
                self.hud.play_whistle()

    def _audience_laugh(self, pawn, kind):
        """Rottweiler.PlayAudienceLaugh (Rottweiler.cs:805-818): a random
        clip from the medium/big pool"""
        import random
        pool = pawn.medium_laughs if kind == 'medium' else pawn.big_laughs
        if pool and self.sound_sink is not None:
            self.sound_sink(random.choice(pool))

    def _hud_angry(self, level):
        """Woody.HUD.PlayRottweilerAngry(level)"""
        if self.hud is not None:
            self.hud.play_rottweiler_angry(level)

    def _s2_credit(self, pawn, item, part=None):
        """the NFH2 ladder's meter arithmetic (Rottweiler.cs:613-663): the
        compounds' extras, the linked pair and the item's own AngerAmount;
        returns whether the meter overflowed. Under the PC profile the linked
        trick's own record may pay at its own tick of the linked step
        (item.pc_linked_due, PCLinkedPaysAt): `part='linked'` pays that arm
        alone, the rest leaves it for then — the arm's amount settled by
        whichever part comes first (item.pc_linked_amount), before the
        trick's OnTrickDone marks the pair (cs:785-787)."""
        items = self.level.items
        linked = items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        aux = item if item.kind in TRICK_KINDS else None
        if part == 'toilet':
            # 211's rush record at its tick of the wc's puke (wcright, 27 of
            # 40; PCToiletPaysAt) — the ladder's cs:615-619 arm alone
            item.extra_coin_toilet_211 = False
            pawn.angry_meter += 20.0
            overflow = pawn.angry_meter > pawn.angry_max
            if overflow:
                pawn.angry_meter = pawn.angry_max
                pawn.pc_rage_full = True
            return overflow
        if part == 'extra':
            # 206's linked shot's third record at its own tick (the
            # ExtraCoin206, PCExtraPaysAtLinked: rubberrabbit 50 ticks into
            # the ramp's rubberrabbit, fcn.1000140b) — the ladder's cs:625-629
            # arm alone
            item.extra_coin_206 = False
            pawn.angry_meter += self._pc_extra(item, 15.0, 'pc_extra_coin_206')
            overflow = pawn.angry_meter > pawn.angry_max
            if overflow:
                pawn.angry_meter = pawn.angry_max
                pawn.pc_rage_full = True
            return overflow
        if part == 'pool':
            # 210's drained pool's record at its own tick of the diving
            # board's `fall_empty` (fall_empty, 25 into it for fifi_bone's 2
            # and fall_water's 20: PCExtraPaysAtLinked) — the ladder's
            # cs:635-639 arm alone
            item.extra_coin_210 = False
            pawn.angry_meter += self._pc_extra(item, 10.0)
            overflow = pawn.angry_meter > pawn.angry_max
            if overflow:
                pawn.angry_meter = pawn.angry_max
                pawn.pc_rage_full = True
            return overflow
        if part == 'compound':
            # 213's compound action's second record at its own tick
            # (PCExtraPaysAt: carnivore_bigmanip, tortilla_tequila) — the
            # ladder's cs:620-624 or cs:630-634 arm alone
            if item.compound_extra_coin:
                item.compound_extra_coin = False
                pawn.angry_meter += self._pc_extra(item, 20.0)
            elif item.plant_carnivore_extra:
                item.plant_carnivore_extra = False
                pawn.angry_meter += self._pc_extra(item, 10.0)
            overflow = pawn.angry_meter > pawn.angry_max
            if overflow:
                pawn.angry_meter = pawn.angry_max
                pawn.pc_rage_full = True
            return overflow
        if part == 'linked':
            pass
        elif item.extra_coin_toilet_211 and not (pcprofile.is_pc()
                                                 and item.pc_toilet_pays_at is not None):  # cs:615-619
            # (under the profile at its record's tick: the `toilet` part)
            item.extra_coin_toilet_211 = False
            pawn.angry_meter += 20.0
        elif item.compound_extra_coin and aux is not None \
                and aux.compound_tricked and not (pcprofile.is_pc()
                                                  and item.pc_extra_pays_at is not None):  # cs:620-624
            # (under the profile at its record's tick: the `compound` part)
            item.compound_extra_coin = False
            # the PC pays the record the extra stands for (tricks.xml
            # rage: 206's harpoon_fifi 30, 213's tortilla_tequila 20 —
            # levels/pc overlays, PCExtraCoin); the accounting
            # fcn.1000140b credits each named record of the action once
            pawn.angry_meter += self._pc_extra(item, 20.0)
        elif item.tricked and linked is not None and linked.tricked \
                and item.extra_coin_206 and not (pcprofile.is_pc()
                                                 and item.pc_extra_pays_at_linked is not None):  # cs:625-629
            # (under the profile with its own tick: the `extra` part)
            item.extra_coin_206 = False
            # 206: the PC's three records (harpoon_fifi, harpoon_rubber,
            # rubberrabbit) are the pad, the linked harpoon and one extra
            # of 30 through whichever branch fires (PCExtraCoin206 30)
            pawn.angry_meter += self._pc_extra(item, 15.0, 'pc_extra_coin_206')
        elif item.plant_carnivore_extra and aux is not None \
                and aux.compound_tricked and not (pcprofile.is_pc()
                                                  and item.pc_extra_pays_at is not None):  # cs:630-634
            # (under the profile at its record's tick: the `compound` part)
            item.plant_carnivore_extra = False
            # 213: carnivore_bigmanip 20 in me_c2/tricks.xml
            pawn.angry_meter += self._pc_extra(item, 10.0)
        elif item.extra_coin_210 and item.tricked \
                and linked is not None and linked.tricked \
                and not (pcprofile.is_pc() and item.pc_extra_pays_at_linked is not None):  # cs:635-639
            # (under the profile at its record's tick: the `pool` part)
            basket = items.get(item.dog_basket_210) \
                if item.dog_basket_210 else None
            if basket is not None and basket.primed:
                item.extra_coin_210 = False
                # the PC pays the drained pool as its own trick record:
                # in_b2/objects.xml `pool/divingboard_oil` lists
                # fifi_bone, fall_water and fall_empty in one
                # `fall_empty` action, fall_empty 20000 in tricks.xml
                # (the mobile's 10 is that coin halved; PCExtraCoin 20)
                pawn.angry_meter += self._pc_extra(item, 10.0)
        if item.pc_linked_amount is not None:
            # the arm settled by the other part: paid now if this is the
            # linked record's tick
            if part == 'linked':
                pawn.angry_meter += item.pc_linked_amount
                item.pc_linked_amount = 0.0
        elif linked is not None and linked.tricked and item.tricked:
            # the linked-pair arm (cs:640-654)
            if not linked.already_tricked:
                amount = linked.anger_amount
                if item.extra_coin_linked:
                    if pcprofile.is_pc() and item.pc_extra_coin_linked is not None:
                        # the PC's record for it pays later in the linked
                        # flow, as his parked angry resumes (PCExtraCoinLinked:
                        # 207's bill, 30 ticks into the billboard at Olga's
                        # lift's end)
                        item.pc_extra_due = True
                    else:
                        amount += item.extra_coin_anger
                if item.pc_linked_due and part != 'linked':
                    item.pc_linked_amount = amount     # its record's tick pays it
                else:
                    pawn.angry_meter += amount
                    if item.pc_linked_due:
                        item.pc_linked_amount = 0.0    # paid ahead of the own part
            elif item.already_tricked and linked.already_tricked \
                    and part != 'linked':
                pawn.tricked_aux = True
        if part != 'linked' and not item.dont_get_angry \
                and not pawn.tricked_aux \
                and not item.already_tricked:  # cs:655-658
            pawn.angry_meter += item.anger_amount
        overflow = False
        if pawn.angry_meter > pawn.angry_max:  # cs:659-663
            pawn.angry_meter = pawn.angry_max
            overflow = True
            pawn.pc_rage_full = True
        return overflow

    def pc_s2_credit(self, pawn, item):
        """the Season 2 trick paid on its record's tick, before the rest of
        the tricked use (PCCreditAt, PCCreditInClip: 202's shark in the sea's
        `enter`, its 119-tick bar still to come): the meter's credit and the
        coin now, the tantrum at the use's end plays without paying again
        (play_angry)"""
        if self.game is None or item.pc_credited:
            return
        item.pc_credit_overflow = self._s2_credit(pawn, item)
        item.pc_credited = True
        if item.pc_jingle:
            # a stand-in's record with its jingle on its tick (PCJingle:
            # 202's shark in the sea's `enter`, PCCreditInClip)
            self.pc_trick_jingle()
        if item.pc_credit_overflow:
            # the gauge fills as the record pays: the overflow's tick (the
            # collapse the PC scores) and its whistle now, not at the tantrum
            # (the level may end on this very coin)
            pawn.angry_count_ticks += 1
            self._hud_angry(3)
            if self.hud is not None:
                self.hud.play_whistle()
        if item.pc_linked_due and not item.pc_linked_paid:
            # the pair is done with its last record: the level's done count
            # is its trick table's credited records (fcn.1000140b ->
            # fcn.100522e6, the count fcn.1005225b), so the linked record
            # completes it after its rage (pc_s2_linked_credit) — this
            # record's coin now
            item.pc_done_due = True
            lk = self.level.items.get(item.linked_item_trick) if item.linked_item_trick else None
            if not item.pc_coin_booked and not item.already_tricked                     and lk is not None and not lk.already_tricked:
                # (a fresh pair: its TrickDone books the two coins)
                item.pc_coin_booked = True
                self.game.pc_record_coin()
            return
        self._pc_trick_done(item)

    def pc_scene_span(self, item, both):
        """the tricked reaction's scene, [rise, drop] (PCScene; the linked
        variant's PCSceneLinked), [] for none. Where the lap model reads no
        tricked flow of the item the reaction's own span stands: from the
        stand's start to the end of the SHOUT the profile plays for it (the
        trick record's PCLaugh) — every flow it reads closes its scene right
        after its SHOUT (fcn.1000f5c9's end or fcn.1000ebbf after
        fcn.1000f977; lap_model_s2._scene_span)"""
        scl = pc_branch_key(self.level.items if self.level is not None else None, item,
                            'PCSceneLinked', item.pc_scene_linked)
        span = scl if (both and scl is not None) else item.pc_scene
        return [0.0, 'shout'] if span is None else span

    def pc_scene_start(self, routine, station, item, both):
        """a tricked stand's scene under the PC's Season 2 (GameLogic.dll):
        the camera callback's update (0x1000d70b) stores the level's flag
        +0x6e before anything else — fcn.1000d31a sets it for a start
        (fcn.1000f51a's, or the one fcn.1000f5c9 puts before the list),
        fcn.1000d559 clears it for an end (fcn.1000ebbf's, or the wrapper's
        after the list) — the camera itself the `autoscroll` option's (flag
        8); it rises so far into the stand and drops as the reaction's SHOUT
        ends (_pc_scene_shout_end), as the stand ends (pc_scene_use_end) or
        so far into the stand"""
        if not pcprofile.is_pc() or self.woody is None or not self.woody.nfh2:
            return
        span = self.pc_scene_span(item, both)
        if not span:
            return
        rise, drop = float(span[0] or 0.0), span[1]
        # (a start behind a held clip is counted from the awaited mark's own
        # frame, which a waiter ticking before the marker finds a frame on:
        # Routine._pc_wait_tick)
        lag, routine._pc_scene_lag = getattr(routine, '_pc_scene_lag', 0.0), 0.0
        rise = max(rise - lag, 0.0)
        # (the scene elements' flags where the flow's are not the usual 6)
        flags = int(span[2]) if len(span) > 2 else pcprofile.S2_SCENE_FLAGS
        self._pc_scene_token += 1
        tok = self._pc_scene_token

        def live():
            # the same stand still playing (its list not dropped)
            return tok == self._pc_scene_token and routine.state == routine.USING \
                and station in (routine.item, routine.urgent_item)

        def up():
            if live():
                if self._pc_scene_up_for is item:
                    self._pc_scene_up_for = None
                    self._pc_scene_pre = None
                    if self._pc_scene:
                        return            # up since the step's first visit (pc_scene_pre)
                if self.pc_trick_camera() and self.is_dexterity_on:
                    # the start is not done while Woody's mini-game runs (the
                    # level's slot 0x50, fcn.1000d31a 0x1000d347-0x1000d354,
                    # the flag +0x6e already stored): the step's list waits
                    # on it — he stands, his clips and timers with him —
                    # until the game is over (World.tick, _pc_scene_hold)
                    self._pc_scene = True
                    self._pc_scene_hold = (routine.pawn, flags)
                    self._pc_freeze(routine.pawn, True)
                    if os.environ.get('NFH_TC_LOG'):
                        print('TC t=%.2f scene start waits for the mini-game' % self.time, flush=True)
                    return
                self._pc_scene_set(True, flags, routine.pawn)
            elif tok == self._pc_scene_token and self._pc_scene_frozen and not self._pc_scene:
                self._pc_scene_release()  # (a stand dropped in the tick its start ran in: _pc_scene_early's)

        def down():
            if live():
                self._pc_scene_set(False)
                self._pc_scene_shout = None

        # (the angry's item is the stand's trick or the station itself; a
        # drop 'shout+N' so many ticks after the SHOUT's end — the step's
        # elements between it and the wrapper's end)
        after = int(drop[6:]) if (isinstance(drop, str) and drop.startswith('shout+')) else 0
        if after:
            drop = 'shout'
        self._pc_scene_shout = (station, item, after) if drop == 'shout' else None
        self._pc_scene_use = (routine, station, tok) if drop == 'use' else None
        tick = 1.0 / pcprofile.TICKS_PER_SECOND
        if rise >= tick - 1e-9 and not (self._pc_scene_up_for is item and self._pc_scene):
            def early():
                if live():
                    self._pc_scene_early(flags, routine.pawn)
            if rise > tick + 1e-9:
                self.call_later(rise - tick, early, owner=routine.pawn)
            else:
                early()
        if rise > 0.0:
            self.call_later(rise, up, owner=routine.pawn)
        else:
            up()
        if isinstance(drop, (int, float)):
            self.call_later(float(drop), down, owner=routine.pawn)

    def pc_scene_pre(self, routine, station, item, at=0.0):
        """the scene of a tricked flow whose step opens with another
        station's visit in the mobile's routine (Item.pc_scene_pre): the
        camera callback's start comes before the step's list (fcn.1000f5c9),
        whose first action is that visit's — 212's throne, the look around
        at the hands first: on the original the Mother's wait at her bull
        stops in the tick after his arrival (4700) and her next walk's GoTo
        comes at 4854, as the SHOUT ends. The scene rises so far into this
        visit (`at`: the visit's parts before the list's first and the rise
        on the step's clock) and the flow's own start, at the trick item's
        use, takes it over (pc_scene_start: up already) to drop it"""
        if not pcprofile.is_pc() or self.woody is None or not self.woody.nfh2:
            return
        span = self.pc_scene_span(item, False)
        if not span:
            return
        flags = int(span[2]) if len(span) > 2 else pcprofile.S2_SCENE_FLAGS
        self._pc_scene_token += 1
        tok = self._pc_scene_token

        def on():
            # (the trick in the scene as the step reads it: an item between
            # the two visits of its prime round — 209's shoes, off on the
            # mat — is tricked for the visit to come, WasPriming or not)
            will = item.is_tricked(routine.level.items) or (
                item.tricked and item.was_priming and not item.neutral and not item.use_at_other_place
                and not item.fucked_up and not item.pc_masked) or routine._pc_alone(item)
            return tok == self._pc_scene_token and routine.state == routine.USING and routine.item is station \
                and will

        def up():
            if os.environ.get('NFH_TC_LOG'):
                print('TC t=%.2f pre-scene of %s at %s: %s' % (self.time, item.name, station.name, on()), flush=True)
            if on():
                self._pc_scene_set(True, flags, routine.pawn)
                self._pc_scene_up_for = item
                self._pc_scene_pre = (routine, station, item)
            elif tok == self._pc_scene_token and self._pc_scene_frozen and not self._pc_scene:
                self._pc_scene_release()
        rise = at
        tick = 1.0 / pcprofile.TICKS_PER_SECOND
        if rise >= tick - 1e-9:
            def early():
                if on():
                    self._pc_scene_early(flags, routine.pawn)
            if rise > tick + 1e-9:
                self.call_later(rise - tick, early, owner=routine.pawn)
            else:
                early()
        if rise > 0.0:
            self.call_later(rise, up, owner=routine.pawn)
        else:
            up()

    def pc_scene_use_end(self, routine):
        """the tricked stand is over: the scene that drops with it ends
        (210's dog basket alone: its flow has no SHOUT, the camera back as
        it ends)"""
        r, station, tok = self._pc_scene_use
        if r is routine and tok == self._pc_scene_token \
                and station in (routine.item, routine.urgent_item):
            self._pc_scene_use = None
            if not self._pc_scene_hand_on(routine, station):
                self._pc_scene_set(False)

    def _pc_scene_hand_on(self, routine, station):
        """the stand that ends is the first station's visit of a step whose
        wrapper's list goes on in the routine's next station, its trick in
        the scene too (Item.pc_scene_pre): one list, one scene — it stays
        up for that station's flow to drop (203's toilet with the chili
        paper and the rice: on the original Woody stands paused from 1743
        to 2076, through the sit, the flush and the SHOUT)"""
        if routine is None or not routine.actions or not self._pc_scene:
            return False
        nxt = routine.level.items.get(routine.actions[routine._next_index(routine.index)]['item'] or '')
        pre = getattr(nxt, 'pc_scene_pre', None) if nxt is not None else None
        if not pre or station is None or pre[0] != station.name or not nxt.is_tricked(routine.level.items):
            return False
        self._pc_scene_up_for = nxt
        self._pc_scene_pre = (routine, station, nxt)
        return True

    def _pc_scene_shout_end(self, item):
        """the reaction's SHOUT is over: the scene that drops after it ends
        (the end callback the list runs next, fcn.1000d559)"""
        if self._pc_scene_shout is not None and item in self._pc_scene_shout[:2]:
            station, _item, after = self._pc_scene_shout
            self._pc_scene_shout = None
            rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)

            def end():
                if not self._pc_scene_hand_on(rt, station):
                    self._pc_scene_set(False)
            if after:
                tok = self._pc_scene_token
                self.call_later(after / pcprofile.TICKS_PER_SECOND,
                                lambda: end() if tok == self._pc_scene_token else None,
                                owner=rt.pawn if rt is not None else None)
            else:
                end()

    def pc_trick_pan_start(self, pawn):
        """Season 1's Trick Camera under the PC profile (NFH1's manual: "the
        trick camera will pan to the neighbour just before a successful
        trick takes effect"). NFH1 keeps the option as NFH2 does —
        gameoptions.xml `<ingame autoscroll=>`, the options' byte +4 (the
        loader, game.exe 0x00409f8b), off as the constructor leaves it
        (fcn.0040a8c0, 0x0040a90e) — and reads it in one place: the callback
        the level classes queue on the neighbour at the head of a tricked
        arm and of every walk-by handler (0x47b350, 82 sites — the scripts'
        STOPMSG step), which posts the GUI's reset and, with the option on,
        a scroll-to message naming the neighbour (0x47b401-0x47b43b,
        fcn.0047b250). GFXEngine's handler (fcn.10028dc0) sets the view's
        target on him, clamped to the level (fcn.10024d20's bounds); the
        view then moves 16 px a step on each axis (fcn.10024b00) and stays
        where it arrived — nothing sends it back and nobody is paused: the
        oracle's runs of 101 with the option off and on have the neighbour's
        steps on the same ticks and Woody walking through the reaction.
        The point is the neighbour's place as the message goes"""
        if not pcprofile.is_pc() or pcprofile.SEASON2 or pawn is None or pawn.role != 'Rottweiler':
            return
        v = os.environ.get('NFH_TRICK_CAMERA')
        if (v == '1') if v is not None else bool(self.trick_camera):
            self.pc_trick_pan = (pawn.sprite.x, pawn.sprite.y)

    def pc_s2_random(self):
        """the Season 2 level's generator (pcprofile.S2Random), seeded with
        the count the level was made at (World.pc_seed: the App's clock as
        the original's, a replayed run's own seed, the harness's) — unseeded
        where none came"""
        if self._pc_s2_rng is None:
            self._pc_s2_rng = pcprofile.S2Random(self.pc_seed)
        return self._pc_s2_rng

    def pc_trick_camera(self):
        """the PC's Trick Camera is on (the manual's Options Menu;
        gameoptions.xml `<ingame autoscroll=>`): Season 2's scene elements
        carry it as their flag 8 (fcn.1000f51a / fcn.1000ebbf OR it in from
        the level's option byte, [level+0x28]->+4). NFH2 ships it on (the
        options' constructor, game.exe fcn.0040c26d: +4 = 1), NFH1 off — and
        Season 1's own camera is not read, so only Season 2 has it here.
        NFH_TRICK_CAMERA=0/1 pins it (the harness), else the user's stored
        option (World.trick_camera), else the original's default"""
        if not pcprofile.is_pc() or self.woody is None or not self.woody.nfh2:
            return False
        v = os.environ.get('NFH_TRICK_CAMERA')
        if v is not None:
            return v == '1'
        if self.trick_camera is not None:
            return bool(self.trick_camera)
        return pcprofile.S2_TRICK_CAMERA

    def _pc_scene_set(self, on, flags=None, actor=None):
        """the level's scene flag written, with what the camera callback
        does after it under the Trick Camera (GameLogic.dll, the callback's
        update 0x1000d70b). A start (fcn.1000d31a): the flag +0x6e first
        (0x1000d338), and with the scene's flag 8 the camera goes to the
        actor (the level's slot 0x40, 0x1000d420), the actor named `mother`
        is paused where the scene's flags have bit 1 (0x1000d423: her flag
        0x100000 set unless her 0x10000 — a behaviour fiber of hers — is up,
        0x1000d471-0x1000d489) and the actor named `woody` the same way
        whatever the flags (0x1000d4e6-0x1000d4fe). An end (fcn.1000d559):
        the flag cleared (0x1000d57a), the camera released (0x1000d596),
        both actors' 0x100000 cleared (0x1000d5e8, 0x1000d64f). A paused
        actor's queue runner runs nothing (fcn.100492a8: 0x100492c5-
        0x100492cc) — its walk, its action and its bar stand where they are;
        the oracle's run of 207 has Woody and the Mother paused 8.3, 18.5,
        14.3 and 28.0 s through the spring's, the elephant's, the shell's
        and the castle's scenes and Woody alone through the crash on her
        (flags 4)"""
        self._pc_scene = bool(on)
        if not on:
            self._pc_scene_release()
            return
        if not self.pc_trick_camera():
            return
        flags = pcprofile.S2_SCENE_FLAGS if flags is None else flags
        held = list(self._pc_scene_frozen)
        self._pc_scene_by = actor if actor is not None else self.pawns.get('Rottweiler')
        for p in self._pc_scene_actors(flags):
            if p not in held:
                held.append(p)
        for p in held:
            if not p.pc_frozen:
                self._pc_freeze(p, True)
        self._pc_scene_frozen = tuple(held)
        if os.environ.get('NFH_TC_LOG'):
            print('TC t=%.2f scene up flags=%s held=%s' % (self.time, flags, [p.role for p in held]), flush=True)
        self.pc_scene_camera = actor if actor is not None else self.pawns.get('Rottweiler')

    def _pc_scene_actors(self, flags):
        """the actors a scene's start pauses (fcn.1000d31a): `woody`
        whatever the flags, `mother` with their bit 1 — not the pawn the
        catch's own sequence has in hand"""
        out = []
        w = self.woody
        if w is not None and not self._pc_catch_seq:
            out.append(w)
        m = self.pawns.get('Mother')
        if flags & pcprofile.S2_SCENE_MOTHER and m is not None \
                and not (self._pc_catch_seq and getattr(self, '_last_catcher', None) is m):
            out.append(m)
        return out

    @staticmethod
    def _pc_runs_first(a, b):
        """pawn `a`'s queue runs before `b`'s in a tick (level.xml's order
        of the actors, Pawn.pc_order); None where the order is not known"""
        if a is None or b is None or a.pc_order is None or b.pc_order is None:
            return None
        return a.pc_order < b.pc_order

    def _pc_scene_early(self, flags, actor):
        """the tick the scene's start runs in, for the actors whose queues
        come after its actor's: the camera element sets their flag 0x100000
        in its own tick and their queue runner, later in that tick, passes
        them over already — an actor whose queue ran before it is paused
        from the next (_pc_scene_set, a tick on). 204 on the original
        (level.xml: the neighbour, Olga, Woody): Woody's flag from 2875,
        the tick the neighbour's start element ran in"""
        if not self.pc_trick_camera() or self.is_dexterity_on:
            return
        held = list(self._pc_scene_frozen)
        for p in self._pc_scene_actors(flags):
            if p not in held and self._pc_runs_first(actor, p):
                held.append(p)
                self._pc_freeze(p, True)
        self._pc_scene_frozen = tuple(held)

    def _pc_scene_release(self):
        """the scene's end under the Trick Camera: the paused actors go on,
        the camera returns to Woody and the click he was sent while paused
        is taken (his queue's job, run from the tick after). An actor whose
        queue runs before the scene's actor's in a tick was passed over in
        the end's tick already — the flag cleared after its turn — and goes
        on a tick later (212 on the original, the Mother and Woody before
        the neighbour: the flag cleared in 9791, her walk on from 9792)"""
        held, self._pc_scene_frozen = self._pc_scene_frozen, ()
        if self._pc_scene_hold is not None:
            held = held + (self._pc_scene_hold[0],)
            self._pc_scene_hold = None
        by = self._pc_scene_by
        late = [p for p in held if self._pc_runs_first(p, by)]
        for p in held:
            if p not in late:
                self._pc_freeze(p, False)
        if held and os.environ.get('NFH_TC_LOG'):
            print('TC t=%.2f scene down, click=%s late=%s' % (self.time, self._pc_frozen_click is not None,
                                                           [p.role for p in late]), flush=True)

        def woody_on():
            if self.pc_scene_camera is not None:
                self.pc_scene_camera = None
                self.snap_request = 'Woody'
            click, self._pc_frozen_click = self._pc_frozen_click, None
            if click is not None and self.woody is not None and not self.game.ending:
                used, args = click
                self.inventory.used = used
                self.woody_click(*args)
        if late:
            gens = [(p, p._pc_freeze_gen) for p in late]

            def later():
                for p, g in gens:
                    # (unless a scene that rose in between holds it again)
                    if p._pc_freeze_gen == g and p not in self._pc_scene_frozen:
                        self._pc_freeze(p, False)
                        if p is self.woody:
                            woody_on()
            self.call_later(1.0 / pcprofile.TICKS_PER_SECOND, later)
        if self.woody not in late:
            woody_on()

    def _pc_freeze(self, pawn, on):
        """an actor paused by a scene (the PC's flag 0x100000) or released:
        its tick, its routine's and its bar's are passed over while it is
        (World.tick, ProgressBarState.tick), its own animation clock and the
        clock of the item whose clips time its stay stand"""
        pawn.pc_frozen = bool(on)
        if on:
            pawn._pc_freeze_gen += 1
        pawn.anim.pc_paused = bool(on)
        self._pc_wait(pawn, on)
        rt = next((r for r in self.routines if r.pawn is pawn), None)
        it = rt.item if rt is not None and rt.state == rt.USING else None
        pl = self.players.get(it.pid) if it is not None else None
        if pl is not None and pl is not pawn.anim:
            pl.pc_paused = bool(on)
        if not on:
            # (whatever item player the stay had held)
            for q in self.players.values():
                if q.pc_paused and not any(x.pc_frozen and x.anim is q for x in self.pawns.values()) \
                        and not any(r.pawn.pc_frozen and r.item is not None
                                    and self.players.get(r.item.pid) is q for r in self.routines):
                    q.pc_paused = False

    def _pc_wait(self, pawn, on):
        """the paused actor's animation: the queue runner that passes over a
        paused actor (fcn.100492a8, 0x100492c5-0x100492cc) hands it to
        fcn.10008a92, which compares its current animation with its gait's
        walk set and puts a walking actor into `wait` (the global at
        0x100e1b64) — the oracle's run of 207 has Woody in `wait` at 440 /
        570 for the 222 ticks of the elephant's scene, his climb's mg0
        before it and after. generic/anims.xml: woody's `wait` is the frames
        of ms2 (his stand facing down: the mobile sheet W_Stand's row,
        Stand_Down), the mother's her own loop with its steps' sounds — the
        mobile's WaitWatch (the sheet M_wait, seven sounds as the PC's
        seven). The scene's start pauses these two by name
        (World._pc_scene_set). The walk's clip, held with the actor's clock,
        is not replayed: a second controller on the sprite loops the `wait`
        over it (no behaviour hears it start) and the frame it stood in for
        is back with the release"""
        if not on:
            if pawn.pc_wait is not None:
                _wp, (cur, frame) = pawn.pc_wait
                pawn.pc_wait = None
                pawn.sprite.current, pawn.sprite.cur_frame = cur, frame
            return
        a = pawn.anim
        cur = a.anim
        if pawn.pc_wait is not None or cur is None or a.mode != 'looping' \
                or pawn.role not in ('Woody', 'Mother') \
                or cur.name not in [pawn._walk_anim(d) for d in ('Down', 'Left', 'Right', 'Up')]:
            return
        wait = pawn.stand.get('Down', 'Stand_Down') if pawn.role == 'Woody' else 'WaitWatch'
        if not a.has(wait):
            return
        keep = (pawn.sprite.current, pawn.sprite.cur_frame)
        wp = AnimPlayer(pawn.sprite, sound_sink=a.sound_sink)
        wp.play_looping(wait)
        pawn.pc_wait = (wp, keep)

    def _pc_trick_done(self, item):
        """the trick's completion as the mobile books it (cs:785-792)"""
        if not item.dont_get_angry:
            self._on_trick_done(item)              # cs:785-787
        if self.level_script is not None:
            self.level_script.on_trick_done()      # cs:789-792

    def pc_s2_linked_credit(self, pawn, item):
        """the linked trick's own record paid at its tick of the linked step
        (PCLinkedPaysAt: fcn.1000140b credits each named record of a playing
        action at its `time` — 202's bridge_electrify on the electrify's
        fifth tick, 22 after the crash's bridge_crash): the linked arm's rage
        now, the overflow's tick and whistle with it"""
        if self.game is None or not item.pc_linked_due or item.pc_linked_paid:
            return
        item.pc_linked_paid = True
        was = pawn.angry_meter >= pawn.angry_max
        if self._s2_credit(pawn, item, part='linked') and not was \
                and not (item.pc_credited and item.pc_credit_overflow):
            item.pc_linked_overflow = True
            pawn.angry_count_ticks += 1
            self._hud_angry(3)
            if self.hud is not None:
                self.hud.play_whistle()
        if item.pc_done_due:
            item.pc_done_due = False
            self._pc_trick_done(item)

    def pc_s2_extra_credit(self, pawn, item):
        """the linked shot's third record at its tick (206's rubberrabbit,
        50 ticks into the ramp's rubberrabbit: the ExtraCoin206 the mobile
        pays with the ladder, PCExtraPaysAtLinked) or the rush's own in the
        wc (211's wcright, 27 ticks into the puke: the Toilet211 extra coin,
        PCToiletPaysAt), or a compound action's second (213's
        carnivore_bigmanip, tortilla_tequila: the ExtraCoinCompound,
        PCExtraPaysAt): its rage, the overflow's tick and whistle, and its
        completion (the level's done count is its credited records,
        fcn.100522e6 — the mobile books it as the use starts,
        Item.ExtraCoin206Calculation, Item.Toilet211Behavior,
        Item.ExtraCoinCompound)"""
        if self.game is None:
            return
        part = 'extra' if item.extra_coin_206 else 'toilet' if item.extra_coin_toilet_211 \
            else 'compound' if (item.compound_extra_coin or item.plant_carnivore_extra) \
            else 'pool' if item.extra_coin_210 else None
        if part is None:
            return
        was = pawn.angry_meter >= pawn.angry_max
        if self._s2_credit(pawn, item, part=part) and not was:
            pawn.angry_count_ticks += 1
            self._hud_angry(3)
            if self.hud is not None:
                self.hud.play_whistle()
        self.game.trick_done(item.trick_score)

    def s1_fire(self, pawn, item):
        """the PC's trick fire (game.exe fcn.0047bd00, docs/PC_ROUTINES.md "The
        fire's tail"): the bonus test, the score, the rage and the face, and
        the shout the step plays after the trick's own clip. play_angry calls
        it when the step fires after the animation (an OBJ2 station, a
        doubletake); the tricked use calls it earlier at PCFireAt (the
        five-argument stations, whose clip follows the fire) and the near
        surprise before the fall (PCFireBefore, the slips). The mobile's
        OnTrickDone score rides the fire, so the completion count and the
        level's end follow it too."""
        points = self._would_pay(item)
        # the current this fire finds: the ticks since the last fire, the
        # level tick of this one still to come (pcprofile.s1_rage_before)
        before = pcprofile.s1_rage_before(
            pawn.rage_amount, pcprofile.s1_ticks(self.time - pawn.rage_fire_t)) \
            if pawn.rage_fire_t is not None else 0
        bonus = points > 0 and before > 0
        if points > 0:
            # the profile's payment record (the harness reads it for the chains)
            self.pay_log.append((round(self.time, 2), item.name, points, bool(bonus)))
        if bonus:
            pawn.angry_count_ticks += 1
            self._on_compound_trick_done(item)   # the mobile's arm (cs:608)
            self._audience_laugh(pawn, 'big')
        else:
            self._audience_laugh(pawn, 'medium')
        if points > 0:
            self._hud_angry(3 if bonus else 2 if points > 10 else 1)
            # the jingle after the face (0x47be39 the face, 0x47be4f the
            # jingle_joke message; the level track goes on under it)
            self.pc_trick_jingle()
            pawn.rage_amount = pcprofile.s1_rage_fire(
                before, item.pc_angry_time or pawn.rage_max)[0]
            pawn.rage_fire_t = self.time
            pawn.rage_current, pawn.rage_hold = pcprofile.s1_rage_at(pawn.rage_amount, 0)
            pawn.rage_bonus = bonus
            pawn.angry_meter = float(
                pcprofile.s1_rage_percent(pawn.rage_current, pawn.rage_max))
        item.pc_shout_secs = pcprofile.s1_shout_seconds(
            points, bonus, item.pc_shout_index, item.pc_shout_skip)
        item.pc_shout_clip = pcprofile.s1_shout_clip(
            points, bonus, item.pc_shout_index, item.pc_shout_skip)
        item.pc_fire_points = points
        self._pc_last_fire = item
        # a step without its StopMsg (flag 1) leaves the check flag to the
        # class's own StopMsg further on (PCEndAfter, pc_end_after)
        self._pc_end_hook = (item, item.pc_end_after) \
            if (points > 0 and item.pc_stop_skip and item.pc_end_after) else None
        if not item.dont_get_angry:
            self._on_trick_done(item)              # cs:785-787, at the PC's fire
        if self.level_script is not None:
            self.level_script.on_trick_done()      # cs:789-792
            # the PC tutorials' message steps timed from the fire (tutorial_3's
            # `marbles` handler, 0x459f63: the fire's ready list)
            self.level_script.pc_react_step(item, 'fire')
        item.pc_fired = True

    def _s1_fire_stands(self, item, fired_early, shout):
        """the seconds the PC's fire step stands before its shout and after it
        (game.exe 0x47bd00, pcprofile.S1_FIRE_LEAD_TICKS): its first update
        fires and pushes its list, whose first update pushes the first element
        — two ticks, which the early fire's paced span carries when the
        overlay says so (PCFireLead: the use past PCFireAt, the fall, the
        shock) or its site stood them (the skates); the `shout` icon before a
        shout; the StopMsg after the list unless the step's flag 1 (PCStopSkip)
        — a fire that scored nothing builds no list, only its two ticks"""
        listed = (item.pc_fire_points or 0) > 0
        stood = fired_early and (item.pc_fire_lead or item.pc_lead_stood)
        item.pc_lead_stood = False
        pre = (0 if stood else pcprofile.S1_FIRE_LEAD_TICKS) \
            + (pcprofile.S1_FIRE_ICON_TICKS if shout > 0.0 else 0)
        # (a fire inside its stand that scores nothing pushes the step's own
        # clip itself, no list and no StopMsg — and is done on the update
        # after the clip's end, the next case a tick on as after the
        # StopMsg: 102's toilet without paper on the original, the first
        # move 111 ticks after the ENTER on every lap after the one it
        # paid on, the LEAVE a tick sooner — _pc_use_seconds)
        post = pcprofile.S1_FIRE_STOP_TICKS if (listed or stood) and not item.pc_stop_skip else 0
        own = (item.pc_own_before_shout or 0.0) if (listed and not fired_early) else 0.0
        return pre / pcprofile.TICKS_PER_SECOND + own, post / pcprofile.TICKS_PER_SECOND

    def _angry_without_animations(self, pawn, item, on_done, routine, nfh2):
        """Rottweiler.PlayAngryAnimation's AngryWithoutAnimations branch
        (cs:719-736). (The PC's step shouts whatever the mobile's flag: 103's
        letter box, anc/mailbox_trap's five-argument step with flags 0 at
        0x45f140, plays shout2 — or shout2_extra on a bonus — like any trick;
        the profile's shout and repair take play_angry's own path.) Source
        order: CheckRushToToilet, TryFix, the stop/restart, FixDirectly,
        OnTrickDone, the meter latch (cs:721-796)"""
        items = self.level.items
        rush = item.kind in TRICK_KINDS and item.cause_rush_to_toilet(items) \
            and routine is not None
        if not (rush and pcprofile.is_pc() and nfh2 and item.play_angry_after_toilet):
            # (a rush whose reaction comes after the wc keeps the scene up to
            # that SHOUT's end: 211's sweets — the flag set in 3226 on the
            # original and cleared in 3452, past the puke and Olga's fight)
            self._pc_scene_shout_end(item)     # no reaction to wait for
        self.pc_end_after('reaction', item)
        fetch = self._try_fix(item, pawn)      # a fetch owns the resume
        if on_done and not fetch:
            on_done()
        if item.fix_directly:                  # cs:781-784
            self._fix(item)
        item.pc_linked_due = item.pc_linked_paid = item.pc_linked_overflow = False
        item.pc_linked_amount = None
        if item.pc_done_due:               # booked at play_angry at the latest
            item.pc_done_due = False
            self._pc_trick_done(item)
        if item.pc_credited:
            item.pc_credited = False           # paid already (pc_s2_credit)
        else:
            if not item.dont_get_angry:
                self._on_trick_done(item)      # cs:785-787
            if self.level_script is not None:
                self.level_script.on_trick_done()  # cs:789-792
        if rush and not fetch:
            # the run started before the stop in the original (cs:721),
            # so the meter latch of cs:793-796 holds through it — the
            # port starts it after the stop, whose OnUseEnded release
            # (RoutineActionUse.cs:352 -> Rottweiler.cs:891) it follows
            if not nfh2:
                pawn.can_decrease_angry = False
            if pcprofile.is_pc() and nfh2:
                # the rush is the script's next step: its ICON — the wc's —
                # and its GoTo in the tick the tricked list ends, his first
                # move the tick after (211: ICON toilet in 3254 on the
                # original, the run from 3255)
                pend, routine._pending = routine._pending, None
                routine.state = routine.USING
                routine.timer = 0.0
                pawn._stand()
                rit = items.get(pawn.toilet_action.get('item')) if pawn.toilet_action.get('item') else None
                if rit is not None:
                    routine.pc_bubble_next = rit.bubble_icon_active or rit.bubble_icon

                def run(pend=pend):
                    routine._pending = pend
                    routine.move_to_toilet(item.cause_sickness, cause=item)
                # (set in his pawn's tick, before the routine's own of this
                # frame — which counts it: a frame over the tick)
                routine.pc_hold = 1.0 / pcprofile.TICKS_PER_SECOND + pcprofile.GameClock.STEP
                routine.pc_hold_cb = run
            else:
                routine.move_to_toilet(item.cause_sickness, cause=item)

    def _pc_hit_setup(self, item, pawn, affected, linked):
        """the co-actor's run to him and her hit by the PC's seconds (the
        trick item's PCRunTo, PCHitRun, PCHitSeconds ...): set as she is sent
        (play_angry's affect arm, _pc_hit_run_early)"""
        # on PC the co-actor's walk to him is her script's run where
        # it sets her gait to 2 first (the item's PCRunTo:
        # pc_reactions.py RUNTO_S2)
        affected.pc_run_hit = bool(getattr(item, 'pc_run_to', False))
        # her run from the hideout she leaves at the PC's seconds
        # (PCHitRun: 204's Olga from the rickshaw's olga_out)
        affected.pc_hit_run_secs = (item.pc_hit_run or {}).get(affected.role) \
            if pcprofile.is_pc() else None
        # the PC's hit: the co-actor's `fight` ticks (PCHitSeconds; the
        # linked flow's own action, PCHitSecondsLinked)
        hs = item.pc_hit_secs
        affected.pc_hit_jingles = None
        if linked is not None and linked.tricked and item.tricked \
                and item.use_tricked_linked and item.pc_hit_secs_linked:
            hs = item.pc_hit_secs_linked
            # its own jingle records from its start (PCHitJinglesLinked:
            # 207's n_lift, jingle on its tick 0)
            affected.pc_hit_jingles = (item.pc_hit_jingles_linked or {}).get(affected.role) \
                if pcprofile.is_pc() else None
        affected.pc_hit_secs = (hs or {}).get(affected.role) \
            if pcprofile.is_pc() else None
        # where the fight stands her, for her way back
        # (Routine._urgent_finished): beside him — the generic
        # `fight`'s GoTo, fcn.1000e601 — or on the hotspot of the
        # object her own action names (PCHitPlaceLinked)
        affected.pc_hit_place = None
        if affected.pc_hit_secs and pcprofile.SEASON2:
            affected.pc_hit_place = 'beside' if hs is item.pc_hit_secs \
                else (item.pc_hit_place_linked or {}).get(affected.role)
        # the shout two ticks after the fight's end: his handler's
        # step reads the fight's behaviour the tick after and builds
        # its sequence (pcprofile.S2_HIT_TAIL_TICKS; not the linked
        # flow's lift, PCResumeHeadSeconds)
        affected.pc_hit_tail = pcprofile.S2_HIT_TAIL_TICKS / pcprofile.TICKS_PER_SECOND \
            if (affected.pc_hit_secs and pcprofile.SEASON2 and hs is item.pc_hit_secs) else 0.0
        if affected.pc_hit_secs and pcprofile.SEASON2 and hs is item.pc_hit_secs_linked \
                and item.pc_extra_pays_after_hit > 0.0:
            # the linked flow's own record falls after the
            # co-actor's action's end: his parked angry resumes on
            # its tick (PCExtraPaysAfterHit: 207's bill — the lift
            # done in 4203 on the original, the record paid in 4205)
            affected.pc_hit_tail = item.pc_extra_pays_after_hit

    def _pc_hit_run_early(self, pawn, item, affected):
        """her run to him started before his tricked flow's end (a negative
        PCHitAfter: 201's damaged buffet — her own `crash` over, she runs
        while his is still on, 0x1002ae7b; play_angry finds her on her way)"""
        afr = next((r for r in self.routines if r.pawn is affected), None)
        if afr is None or not item.tricked:
            return
        linked = self.level.items.get(item.linked_item_trick) if item.linked_item_trick else None
        self._pc_hit_setup(item, pawn, affected, linked)
        affected._pc_hit_early = item
        afr.run_to_hit_pawn(pawn)

    def play_angry(self, pawn, item, on_done=None):
        """Rottweiler.PlayAngryAnimation (Rottweiler.cs:552-797), the
        GameMode.Classic branch, with the name-hack heads, the extra-angry
        insert, the affected-pawn hand-off and the after-run of
        OnAnimationSequenceEnded (FixTrickedItem, the toilet rush)."""
        items = self.level.items
        routine = next((r for r in self.routines if r.pawn is pawn), None)
        # the parked angry's resume after a co-actor's hit
        # (continue_angry_animation hands the item in again)
        resume = pawn.item_to_ignore_next_time is item
        if resume and item.pc_extra_due and self.game is not None:
            # the linked flow's own record for the extra coin, paid at his
            # resume (PCExtraCoinLinked: 207's bill, 30 ticks into the
            # billboard after the lift, GameLogic 0x1001513f; fcn.1000140b
            # credits it), done with it (Item.cs:2143-2146)
            item.pc_extra_due = False
            was = pawn.angry_meter >= pawn.angry_max
            pawn.angry_meter += float(item.pc_extra_coin_linked)
            if pawn.angry_meter > pawn.angry_max:
                pawn.angry_meter = pawn.angry_max
                pawn.pc_rage_full = True
                if not was:
                    # the overflow's tick counted here, not again by the
                    # freakout branch below (its `ticked`)
                    item.pc_linked_overflow = True
                    pawn.angry_count_ticks += 1
                    self._hud_angry(3)
                    if self.hud is not None:
                        self.hud.play_whistle()
            self.game.trick_done(self.trick_score(item))
        if item.dont_get_angry:
            item.use_once = False                  # cs:564-568
            item.got_tricked = False
        self.check_final_position(pawn, item)      # cs:569
        if item.name == 'Chef' and item.activate_item_trick is not None:
            fx = items.get(item.fix_item_trick) \
                if item.fix_item_trick else None
            if fx is not None:                     # cs:570-573
                self.set_object_hidden(fx, True)
        hoda = items.get(item.hide_object_during_animation) \
            if item.hide_object_during_animation else None
        if hoda is not None:                       # cs:574-577
            self.set_object_hidden(hoda, False)
        if item.name == 'ChairAssemblyBook':       # cs:578-585
            chair = next((i for i in items.values()
                          if i.name == 'ChairAssembly'), None)
            if chair is not None:
                self.set_object_hidden(chair, False)
        if item.name == 'LiveBull':                # cs:586-592
            fx = items.get(item.fix_item_trick) \
                if item.fix_item_trick else None
            linked = items.get(item.linked_item_trick) \
                if item.linked_item_trick else None
            if fx is not None:
                fx.idle = 'N2TrickItemUseTricked'
                self.play_item_anim(fx, fx.idle)
                if fx.sprite is not None:
                    from scene import GUI_DEPTH
                    fx.sprite.depth = GUI_DEPTH['ItemsFront']
            if linked is not None:
                self.set_active(linked, True)
        self._show_objects(item)                   # Item.ShowObjects
        if item.change_item_anim_when_angry and item.item_anim_when_angry:
            p = self.players.get(id(item.sprite)) if item.sprite else None
            if p is not None and p.has(item.item_anim_when_angry):
                p.play_directly(item.item_anim_when_angry)   # Item.cs:2654-2660
        seq = []
        nfh2 = self.woody is not None and self.woody.nfh2
        pc_s1 = self.game is not None and not nfh2 and pcprofile.is_pc() \
            and pawn.rage_max > 0
        fired_early = False
        pc_shout = 0.0
        fire_pre = fire_post = 0.0
        if pc_s1:
            # the PC's trick step (game.exe fcn.0047bd00, docs/PC_ROUTINES.md
            # "The anger and the bonus" and "The fire's tail"): the fire —
            # s1_fire: the bonus iff the rage current is above zero, the
            # score, the current raised to the trick's angrytime and held
            # 60 ticks, the face — then one shout, shout2_extra on a bonus
            # and a short one by the points otherwise, none on a flag-2
            # step, then the repair. The fire has already happened when the
            # PC's step scores before the trick's own clip (PCFireAt,
            # PCFireBefore); the mobile's AngryHard plays at the pace that
            # lasts the PC shout, the fix clips at the pace of the PC's
            # repair or clean action (PCFixSeconds), where the mobile's
            # levels (cs:597-607) play AngryEasyUp alone on an empty meter
            # and AngryEasyDown before AngryHard on a hot one
            fired_early = bool(getattr(item, 'pc_fired', False))
            if not fired_early:
                self.s1_fire(pawn, item)
            pc_shout = item.pc_shout_secs or 0.0
            shout_clip, item.pc_shout_clip = item.pc_shout_clip, None
            item.pc_fired = False
            item.pc_shout_secs = None
            # the tricked stand's actions have left his animation (PCPoseAfter)
            pose = item.pc_pose_after
            br0 = pc_branch(self.level.items if self.level is not None else None, item)
            if br0 is not None and br0.get('PCPoseAfter'):
                pose = br0['PCPoseAfter']       # the case's other arm (PCWhenTricked)
            key = 'PCUseSecondsCompound' if item.compound and item.compound_tricked \
                and item.tricked and 'PCUseSecondsCompound' in pose else 'PCUseSecondsTricked'
            if key in pose:
                pawn.pc1_pose(pose[key])        # (the compound arm's own stand)
            lp = getattr(item, 'pc_leave_point', None)
            r0 = getattr(pawn.zone, 'pc_walk_room', None) if pawn.zone is not None else None
            if lp and r0 is not None and (len(lp) < 3 or lp[2] == r0['room']):
                # the tricked case's LEAVE — before its fire — left him on
                # the tricked object's `neighbor_out` (PCLeavePoint: 101's
                # fart-bag sofa, the floor line under the sofa's own hotspot;
                # 107's fast wheel, 515/420 off the stool's 490/415): the
                # next walk — the case's GoTo to its repair — is from there
                pawn.pc1_stand_at((lp[0], lp[1]))
            if item.angry_hard and pc_shout > 0.0:
                seq = [item.angry_hard]
            fire_pre, fire_post = self._s1_fire_stands(item, fired_early, pc_shout)
        elif self.game is not None and not nfh2:   # Classic (cs:595-612)
            if pawn.angry_meter <= 0.0:
                if item.angry_easy_up:
                    seq = [item.angry_easy_up]
                self._hud_angry(1)                 # PlayRottweilerAngry(L1)
                self._audience_laugh(pawn, 'medium')   # cs:601
            else:
                pawn.angry_count_ticks += 1
                seq = [a for a in (item.angry_easy_down, item.angry_hard) if a]
                self._hud_angry(3)                 # PlayRottweilerAngry(L3)
                self._on_compound_trick_done(item)   # cs:608
                self._audience_laugh(pawn, 'big')      # cs:609
            if pcprofile.is_pc() and item.angry_hard:
                # the PC neighbour's one tantrum for a level without the PC
                # data (the tutorials): AngryHard alone
                seq = [item.angry_hard]
            pawn.angry_meter = pawn.angry_max
        elif self.game is not None:
            # the NFH2/Modern anger ladder (Rottweiler.cs:613-693): the
            # meter accumulates AngerAmount per trick, the extra-coin hacks
            # top it up, and only overflow costs a tick — with the freakout,
            # the statue strip and the whistle
            # the coin is credited as the trick action completes — the PC's
            # bar jumps 4-12 s before he leaves a tricked station, at the
            # reaction's start (tools/pcref/amounts.py against the bubble
            # spans of docs/PC_LAPS_DETAIL.md, 2026-09-18); tricks.xml's
            # `time` is a frame of the record's own action, not a credit tick
            if item.pc_credited:
                # paid as the PC's trick action ended (pc_s2_credit)
                overflow = item.pc_credit_overflow
            else:
                overflow = self._s2_credit(pawn, item)
                if item.pc_jingle and pcprofile.is_pc():
                    # the stand-in's record carries the jingle on its tick
                    # (PCJingle): its credit plays it
                    self.pc_trick_jingle()
            if item.pc_linked_due and not item.pc_linked_paid:
                # the linked record's tick not reached in the paced stand:
                # it pays with the rest
                self.pc_s2_linked_credit(pawn, item)
            overflow = overflow or item.pc_linked_overflow
            # cs:664 divides by Item.AngerAmount raw: a 0 gives Infinity/NaN
            # in C# float math (neither <= 1 nor <= 2), never the 20 default
            # (Item.cs:392); no shipped item serializes 0
            num = pawn.angry_meter / float(item.anger_amount) \
                if item.anger_amount else float('inf')
            if overflow:
                num = 3.0
            if num <= 1.0:                         # cs:669-673
                seq = [a for a in (item.angry_easy_up,) if a]
                self._hud_angry(1)
            elif num <= 2.0:                       # cs:674-678
                seq = [a for a in (item.angry_easy_up, item.angry_hard) if a]
                self._hud_angry(2)
            elif pawn.angry_meter < pawn.angry_max and not overflow:    # cs:679-683 (the PC credit's overflow may have decayed by the tantrum)
                seq = [a for a in (item.angry_easy_up, item.angry_hard) if a]
                self._hud_angry(3)
            else:                                  # cs:684-692
                ticked = (item.pc_credited and item.pc_credit_overflow) \
                    or item.pc_linked_overflow
                if not ticked:                     # (counted at pc_s2_credit / pc_s2_linked_credit)
                    pawn.angry_count_ticks += 1
                # RandomFreakOut: Range(0,1) is always 0 — RottFreakoutHead
                seq = ['RottFreakoutHead'] \
                    if pawn.anim.has('RottFreakoutHead') else []
                self._hud_angry(3)
                if self.hud is not None and not ticked:
                    if not pcprofile.is_pc():
                        # PlayStatueAchieved; the PC lights the statue with
                        # the last coin instead (_on_trick_done)
                        self.hud.statue_anim.restart()
                    self.hud.play_whistle()
                # GameInfo.OnStatueAchieved sets a flag nothing reads
        if item.object_to_show_before_angry_go is not None:
            self.set_go_renderer(item.object_to_show_before_angry_go, True)
        if item.kind in TRICK_KINDS:               # cs:698-706
            self.play_item_anim(item, item.before_angry)   # PlayBeforeAngry
            # the compound statue/whistle is a Classic-path arm (cs:702:
            # `!Woody.NFH2Path`); Season 2's statue rides the meter overflow
            if item.compound and item.compound_tricked and not nfh2:
                self._on_compound_trick_done(item)
        restart = item.reuse_after_fix             # cs:707-714
        if item.name == 'MumStatueFootStool' and item.tricked:
            item.tricked = False                   # cs:715-718

        def after_run(played_angry=True):
            """the OnAnimationSequenceEnded tail (Rottweiler.cs:454-484):
            FixTrickedItem -> TryFix (cs:460), which nulls TrickedItem before
            the IsPlayingAngryAnimation arm asks CheckRushToToilet (cs:478-
            484, 544) — the animated angry never rushes to the toilet; only
            the AngryWithoutAnimations branch below does (cs:721). A started
            fetch owns the resume"""
            pawn.anim.time_scale = 1.0             # (the profile's reaction pace, below)
            # (the reaction's end: its scene's end callback has run; a
            # class's StopMsg after it, PCEndAfter)
            self._pc_scene_shout_end(item)
            self.pc_end_after('reaction', item)
            fetch = self._try_fix(item, pawn)
            if item.pc_alone_on:
                # the linked trick alone is over: the PC's flow switches the
                # linked object back (212: the boat to the rental,
                # 0x10035388's last SWITCH) and the station was never
                # tricked (Routine._pc_alone_start)
                item.pc_alone_on = False
                item.tricked = False
                item.got_tricked = False
                lk = items.get(item.linked_item_trick) if item.linked_item_trick else None
                if lk is not None and lk.tricked:
                    self._fix(lk)
            pawn.can_decrease_angry = True         # Rottweiler.OnUseEnded
            if pcprofile.is_pc() and item.pc_fix_depart and played_angry:
                # the PC's repair walked him to the repaired object (211's
                # sign, 203's generator): his next walk leaves its hotspot
                # (the PCFixSeconds took the walk; _pc_departure_step)
                fx = items.get(item.fix_item_trick) if item.fix_item_trick else None
                cands = [fx, item] + ([routine.item] if routine is not None else [])
                src = next((c for c in cands if c is not None and pawn.zone is not None
                            and c.zone == pawn.zone.pid), None)
                if src is not None:
                    pawn._pc_depart = (float(item.pc_fix_depart[0]), float(item.pc_fix_depart[1]),
                                       pawn.sprite.x, pawn.sprite.y, src)
            rushes = pc_s1 and item.angry_without_animations and routine is not None and not fetch \
                and item.kind in TRICK_KINDS and item.cause_rush_to_toilet(items)
            if rushes:
                routine._pc_rush_cause = item      # (_angry_done: the leave before the run)
                routine._pc_rush_held = False
            if on_done and not fetch:
                on_done()
            if rushes:
                # the mobile's rush (cs:721) after the PC's shout: 103's letter
                # box goes to the first aid as Level_Mail's case 7 does after
                # the trap (the first_aid icon, the gait 2 run, the GoTo to
                # toi/firstaid, 0x45f3be; take3 and put_plaster, case 8)
                routine._pc_rush_cause = None
                if not routine._pc_rush_held:
                    pawn.can_decrease_angry = False
                    routine.move_to_toilet(item.cause_sickness, cause=item)

        pair_play, item.pc_pair_play = item.pc_pair_play, False
        # (the case's instants behind a silent step with nothing after it:
        # PCCaseTail — 105's cheese in the flower, the object's switch back
        # and its message after the fire's two ticks)
        silent_tail = (item.pc_case_tail or 0) / pcprofile.TICKS_PER_SECOND if pc_s1 else 0.0
        if item.angry_without_animations and not (pc_s1 and pc_shout > 0.0) \
                and not pair_play and fire_pre + fire_post + silent_tail > 0.0:
            # the PC fire step's own ticks before the stop (_s1_fire_stands:
            # a step without a shout — 102's laxative beer, flags 3)
            pawn._stand()
            if fire_post > 0.0:
                # its StopMsg's check flag (fcn.0047bc90), after the fire's ticks
                self.call_later(fire_pre, lambda: setattr(self, '_pc_end_check', True), owner=pawn)
            self.call_later(fire_pre + fire_post + silent_tail,
                            lambda: self._angry_without_animations(pawn, item, on_done, routine, nfh2), owner=pawn)
            return
        if item.angry_without_animations and not (pc_s1 and pc_shout > 0.0) \
                and not pair_play:                  # cs:719-736
            self._angry_without_animations(pawn, item, on_done, routine, nfh2)
            return
        affected = self.pawn_by_pid(item.pawn_to_affect) \
            if item.pawn_to_affect is not None else None
        linked = items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        affect_live = affected is not None \
            and item is not pawn.item_to_ignore_next_time \
            and (not item.pawn_to_affect_only_linked
                 or (linked is not None and linked.tricked))
        if affect_live:                            # cs:737-753
            pawn.item_to_ignore_next_time = item
            self._start_wait_in_fear(pawn, on_done)
            if pcprofile.is_pc() and nfh2 and item.pc_hurt_icon:
                rt = next((r for r in self.routines if r.pawn is pawn), None)
                if rt is not None:
                    rt.pc_hurt = (item, 'wait')
            afr = next((r for r in self.routines if r.pawn is affected), None)
            if afr is not None:
                early, affected._pc_hit_early = affected._pc_hit_early is item, None
                if early:
                    pass          # on her way already (_pc_hit_run_early)
                else:
                    self._pc_hit_setup(item, pawn, affected, linked)
                    after = (item.pc_hit_after or {}).get(affected.role) \
                        if pcprofile.is_pc() else None
                    if after and after > 0.0:
                        # her own steps and her walk to him before the fight
                        # (PCHitAfter: 213's Olga out of the boat, into the water
                        # and out — GameLogic 0x100391cc, 0x1003917e -> fcn.1000eb19)
                        self.call_later(after, lambda afr=afr, pawn=pawn: afr.run_to_hit_pawn(pawn), owner=pawn)
                    else:
                        afr.run_to_hit_pawn(pawn)      # Pawn.RunToHitPawn
                oit = afr.item
                if oit is not None and oit.change_item_anim_when_affected \
                        and oit.item_anim_when_affected:
                    p = self.players.get(id(oit.sprite)) if oit.sprite else None
                    if p is not None and p.has(oit.item_anim_when_affected):
                        p.play_directly(oit.item_anim_when_affected)
            if item.fix_directly:                  # cs:781-784
                self._fix(item)
            item.pc_linked_due = item.pc_linked_paid = item.pc_linked_overflow = False
            item.pc_linked_amount = None
            if item.pc_done_due:               # booked at play_angry at the latest
                item.pc_done_due = False
                self._pc_trick_done(item)
            if item.pc_credited:
                item.pc_credited = False           # paid already (pc_s2_credit)
            else:
                if not item.dont_get_angry:
                    self._on_trick_done(item)      # cs:785-787
                if self.level_script is not None:
                    self.level_script.on_trick_done()  # cs:789-792
            if not nfh2:
                pawn.can_decrease_angry = False    # cs:793-796
            return
        # the extra-angry insert, gated for the sand castle (cs:754-766)
        if item.sand_castle_flag:
            if linked is not None and item.tricked and linked.tricked:
                seq = list(item.rott_extra_angry) + seq
        else:
            seq = list(item.rott_extra_angry) + seq
        # the fix animation rides at the tail of the same sequence (cs:767-777)
        fix_seq = []
        if item.can_fix:
            if item.use_fix_sequence:
                fix_seq = list(item.fix_sequence)
            elif not item.fix_without_animations and item.fix_animation:
                fix_seq = [item.fix_animation]
        if not pc_s1:
            seq.extend(fix_seq)
        if item.fix_directly:                      # cs:781-784
            self._fix(item)
        item.pc_linked_due = item.pc_linked_paid = item.pc_linked_overflow = False
        item.pc_linked_amount = None
        if item.pc_done_due:               # booked at play_angry at the latest
            item.pc_done_due = False
            self._pc_trick_done(item)
        if item.pc_credited:
            item.pc_credited = False               # paid already (pc_s2_credit)
        elif not fired_early and not pc_s1:
            if not item.dont_get_angry:
                self._on_trick_done(item)          # cs:785-787
            if self.level_script is not None:
                self.level_script.on_trick_done()  # cs:789-792
        if not nfh2:
            # the meter stops decaying through the angry set — Classic only
            # (`!Woody.NFH2Path`, cs:793-796; Season 2 keeps decaying)
            pawn.can_decrease_angry = False
        seq = [a for a in seq if pawn.anim.has(a)]
        if pc_s1:
            # the PC order: the shout (paced), then the repair (paced to the
            # PC action, none when the PC object has none) — two sequences
            fixes = [a for a in fix_seq if pawn.anim.has(a)]
            fix_secs = item.pc_fix_secs
            br = pc_branch(self.level.items if self.level is not None else None, item)
            if br is not None and br.get('PCFixSeconds') is not None:
                # the case's other arm after the fire (PCWhenTricked: 107's
                # smeared picture with the dove cut loose, paint_nonsense)
                fix_secs = float(br['PCFixSeconds'])
            if fix_secs is not None and fix_secs <= 0.0:
                fixes = []
            walk = [bool(fixes) and pawn.role == 'Rottweiler']

            def play_fixes():
                pawn.anim.time_scale = 1.0
                # (its mover starts from the animation the shout left)
                g = pawn.pc1_goto_ticks(getattr(item, 'pc_fix_point', None)) if walk[0] else None
                fl = item.pc_fix_leave if walk[0] else None
                walk[0] = False
                if fl and g is not None and g[0] > 0:
                    # the helper's GoTo out of the object he sits in
                    # (PCFixLeave): its walk job leaves the object first —
                    # the `leave` puts him on the object's out point, its
                    # last tick the mover's first (the walk job's: Routine's
                    # leaves) — and walks on from there; on the hotspot
                    # already, the GOTO is done a tick after the leave and
                    # the repair a tick later (pcprofile.S1_GOTO_TAIL). 102's
                    # sawed sofa on the original: the fall's ms3 in 1758,
                    # lir/sofa_broken leave in 1760 and he on 335/420,
                    # use_low from 1763
                    pawn.pc1_stand_at(tuple(fl[1][:2]))
                    if len(fl) > 2 and fl[2]:
                        pawn.pc1_pose(fl[2])
                    g2 = pawn.pc1_goto_ticks(getattr(item, 'pc_fix_point', None))
                    if g2 is not None:
                        t2 = g2[0] if g2[0] > 0 else pcprofile.S1_GOTO_TAIL['goto']
                        g = (int(fl[0]) - 1 + t2, g2[1], g2[2])
                if g is not None and g[0] > 0 and item.pc_fix_goto:
                    # the walk is the case's own GoTo before its REPAIR
                    # (PCFixGoto): the helper's list was built with the
                    # case's sequence, he off the object then — its GoTo is
                    # in it and ends with no move, three ticks (pcprofile.
                    # s1_goto_ticks: the walk job inside its first update).
                    # 107's fast wheel on the original: the last move in
                    # 2431, use_low from 2436
                    g = (g[0] + pcprofile.s1_goto_ticks('goto', 0, own=True), g[1], g[2])
                elif g is not None and g[0] == 0 and item.pc_fix_helper_goto:
                    # the helper's GoTo on the point he stands on
                    # (PCFixHelperGoto): fcn.0047ae70 asks isActorAtObject as
                    # the case builds its sequence (0x47aebb), and the tricked
                    # object is not in the world yet — the case's own list
                    # switches it in before the fire (114: wor/cups for
                    # wor/cups_black, the repair's object) — so the GoTo is
                    # in the helper's list and ends with no move, three
                    # ticks. The original's run: shout0_medium's last tick
                    # 2595, the clean from 2601 where another repair starts
                    # two ticks after its shout
                    g = (pcprofile.s1_goto_ticks('goto', 0, own=True), g[1], g[2])
                if g is not None:
                    # the repair's walk to the tricked object's hotspot when
                    # he does not stand on it (fcn.0047ae70: isActorAtObject,
                    # fcn.0047aa90, then fcn.0044ac80 to it) — its ticks
                    # stood; the next walk leaves from that point
                    pawn.pc1_stand_at(g[1])
                    pawn.pc1_pose(g[2])
                    if g[0] > 0:
                        pawn._stand()
                        self.call_later(g[0] / pcprofile.TICKS_PER_SECOND, play_fixes, owner=pawn)
                        return
                if fixes:
                    if fix_secs:
                        mobile = pawn.anim.sequence_seconds(fixes)
                        if mobile > 0.0:
                            pawn.anim.time_scale = pcprofile.Paced(mobile / fix_secs)
                            lead_at('fix', fix_secs)
                    # the repair or clean leaves its record's next animation
                    # (PCPoseAfter; not known without the PC's)
                    pawn.pc1_pose(pose.get('PCFixSeconds'))
                    pawn.anim.play_sequence(fixes, on_end=tail)
                else:
                    if not seq and pawn.anim.seq_end_hook is not None:
                        # nothing to play at all (a flag-3 step with no repair:
                        # 112's skates) — the angry sequence still ends for the
                        # behaviours (Rottweiler.OnAnimationSequenceEnded's
                        # BehaviorOnAnimationSequenceEnded, cs:448: the
                        # RollerSkater's SHOUT state waits for it)
                        pawn.anim.seq_end_hook()
                    tail(bool(seq))

            def tail(played_angry=True):
                def done():
                    if late_tail[0]:
                        # the case's steps after its repair (the gramophone's
                        # close after the repair helper's)
                        late_tail[0] = False
                        stand_late(lambda: after_run(played_angry))
                    else:
                        after_run(played_angry)
                # the message step closing the handler's list or the repair
                # helper's (PCReactTail: the object switched back, the floor
                # object removed — fcn.0047ae70's fcn.0047add0, fcn.0047b610),
                # and the case's own instants behind the fire (PCCaseTail)
                if tail_ticks:
                    pawn.anim.time_scale = 1.0
                    pawn._stand()
                    secs = tail_ticks / pcprofile.TICKS_PER_SECOND
                    lead_at('tail', secs)
                    self.call_later(secs, done, owner=pawn)
                else:
                    done()

            # the case's steps after the fire, which wait for the fire's own
            # list on his queue (PCAfterShout: the gun's give, the
            # gramophone's close after its repair — PCAfterShoutFirst)
            comp = bool(item.compound and item.compound_tricked and item.tricked
                        and item.pc_after_shout_compound is not None)
            late = (item.pc_after_shout_compound if comp else item.pc_after_shout) or 0.0
            late_pose = pose.get('PCAfterShoutCompound' if comp else 'PCAfterShout')
            late_first = bool(item.pc_after_shout_first)

            def stand_late(then):
                if late > 0.0:
                    pawn.anim.time_scale = 1.0
                    pawn.pc1_pose(late_pose)
                    pawn._stand()
                    lead_at('late', late)
                    self.call_later(late, then, owner=pawn)
                else:
                    then()

            # the flow's last part, and the next case's ICON in its last
            # tick: the level class runs the next case — its SetIcon, its
            # GOTO pushed behind — in the tick the last step before it is
            # done in, the GOTO's first move a tick on (the original's runs:
            # 107's flash, the fire at 1735 and shout2_extra's 93, the
            # magnesium's ICON at 1831 and the first move at 1832; 101's
            # microwave clean ending at 1373, the binoculars' ICON at 1374,
            # the move at 1375). The port's parts end on that move, so the
            # bubble takes the icon a tick before the last one ends
            tail_ticks = (item.pc_react_tail or 0) + (item.pc_case_tail or 0)
            if tail_ticks:
                last_part = 'tail'
            elif late > 0.0 and not (late_first and fixes):
                last_part = 'late'
            elif fixes:
                last_part = 'fix'
            elif fire_post > 0.0:
                last_part = 'post'
            else:
                last_part = 'shout'
            # (a redo that is the class's ICON case again — PCRedoGoto: 109's
            # pig, case 18's catch back to case 17 — has that ICON too: the
            # original's run, the catch from 3448, ICON pig at 3461, the walk
            # to the pen from 3462)
            # — or the stay's own case with its ICON (PCIconArrive: 109's bed
            # after the pins, the switch back and case 7's ICON sleep at 4421)
            redo_icon = bool(item.reuse_after_fix and (item.pc_redo_goto or item.pc_icon_arrive))
            # (a station whose case after the tricked one runs to its fixing
            # tool — 113's flooded basin and hot heater, the valves: that
            # case's ICON, the tool's)
            run_tool = items.get(item.fixing_item) if item.fixing_item is not None else None
            if run_tool is not None and (run_tool.pc_grab_secs is None or not getattr(run_tool, 'pc_run_to', False)
                                         or pawn.nfh2 or pcprofile.SEASON2):
                run_tool = None
            lead_ok = routine is not None and pawn.role == 'Rottweiler' \
                and (not item.reuse_after_fix or redo_icon) \
                and (item.fixing_item is None or run_tool is not None)
            lead_rush = item.kind in TRICK_KINDS and item.cause_rush_to_toilet(items)

            def lead_icon():
                if run_tool is not None:
                    # Level_DIY's case 5 after the flooded basin's shout, ICON
                    # valve and the run (0x4529ef), case 9 after the hot
                    # heater's (0x45246e): the original's run, shout2 to
                    # 1280, ICON valve in 1281, the first move in 1282
                    routine.pc_shout_icon = run_tool.bubble_icon_active or run_tool.bubble_icon
                    return
                if redo_icon and routine._urgent_action is None:
                    it0 = routine.item or item
                    if item.pc_icon_arrive:
                        routine.pc_shout_icon = item.pc_icon_arrive
                        return
                    ic = routine._pc_visit_icon(it0, max(it0.pc_use_visit - 1, 0))
                    routine.pc_shout_icon = ic if ic is not None else (it0.bubble_icon_active or it0.bubble_icon)
                    return
                if routine._urgent_action is not None and routine._urgent_action.get('kind') == 'use' \
                        and routine._urgent_action.get('name') == 'toilet':
                    routine._pc_rush_lead(item)    # (a rush's use: the class's case after it)
                    return
                if routine._urgent_action is not None and routine._urgent_action.get('name') == 'use_fixing':
                    # a tool's case ends as any: the next case's ICON in the
                    # tick of its last step (110's extinguisher on the
                    # original: the barbecue's repair from 1399, the switches
                    # back, ICON plant at 1425, the walk from 1426) — a case
                    # that goes on past the repair (111's vacuum: vacuum2, the
                    # walk back and the give, PCFixUseSeconds and
                    # PCReturnSeconds) has it at its own end
                    # (Routine._return_arrived)
                    if float(item.pc_fix_use_secs or 0.0) > 0.0 or float(item.pc_return_secs or 0.0) > 0.0:
                        return
                    ic = routine._pc_peek_icon(None)
                    if ic is not None:
                        routine.pc_shout_icon = ic
                    return
                if routine._urgent_action is not None:
                    # a walk-by's handler: the case he was in runs again, its
                    # ICON the interrupted station's — unless another
                    # trigger's list waits behind this one (104's stuffed
                    # bowl behind the soap's slip, both handlers' lists made
                    # in the tick he came in: the shout's icon stays up to
                    # the basin's ICON after the bowl's clean)
                    other = routine._pc_then_look_item(routine.urgent_item)
                    if routine._urgent_action.get('kind') not in ('surprise_near', 'surprise_far') \
                            or (other is not None and other is not item) \
                            or routine._pc_near_waiting(item):
                        return      # (the trigger's list goes on with another object's look: _pc_then_look)
                    if routine._urgent_stack:
                        # the walk-by cut a run in: the class's case of that
                        # run again, its ICON (103's picture on the way to the
                        # first aid: first_aid again as the clean ends)
                        r0 = routine._urgent_stack[-1]
                        rit = r0.get('item')
                        if (r0.get('ua') or {}).get('kind') == 'use' and rit is not None and rit.kind != 'Alerter':
                            routine.pc_shout_icon = rit.bubble_icon_active or rit.bubble_icon
                        return
                    orig = routine._original_action
                    it0 = items.get(orig['item']) if orig is not None and orig.get('item') else routine.item
                    if it0 is None:
                        return
                    ic = routine._pc_visit_icon(it0, it0.pc_use_visit)
                    routine.pc_shout_icon = ic if ic is not None else (it0.bubble_icon_active or it0.bubble_icon)
                    return
                if lead_rush:
                    # (the class's rush case next: its ICON, the toilet's or
                    # the first aid's — 103's trap, first_aid at 1762)
                    pid = pawn.toilet_action.get('item')
                    rit = items.get(pid) if pid else None
                    if rit is not None and item.angry_without_animations:
                        routine.pc_shout_icon = rit.bubble_icon_active or rit.bubble_icon
                    return
                if routine.item is not None and routine.state == routine.USING:
                    ic = routine._pc_peek_icon(item)
                    if ic is not None:
                        routine.pc_shout_icon = ic

            def lead_at(part, secs):
                if part != last_part or not lead_ok:
                    return
                d = float(secs or 0.0) - 1.0 / pcprofile.TICKS_PER_SECOND
                if d > pcprofile.TIMER_EPS:
                    self.call_later(d, lead_icon, owner=pawn)
                else:
                    lead_icon()

            def fixes_then_late():
                if late > 0.0 and not late_first:
                    late_tail[0] = True
                play_fixes()

            late_tail = [False]

            def shouted():
                # the StopMsg closing the fire's list (_s1_fire_stands); its
                # callback fcn.0047bc90 sets the level's check flag +0x8a
                # (0x47bfdd), read on the same tick (World._pc_s1_success)
                pawn.anim.time_scale = 1.0
                nxt = (lambda: stand_late(play_fixes)) if (late > 0.0 and late_first) \
                    else fixes_then_late
                if fire_post > 0.0:
                    self._pc_end_check = True
                    pawn._stand()
                    lead_at('post', fire_post)
                    self.call_later(fire_post, nxt, owner=pawn)
                else:
                    nxt()

            def icon():
                if pc_shout > 0.0 and routine is not None:
                    # the list's `shout` icon element (fcn.0047bd00's list;
                    # flag 2 builds neither): the message step's one update
                    # applies the icon (0x47c550 -> 0x479610, fcn.00437f70)
                    # and is done, the shout's ACTION starting a tick later
                    routine.pc_shout_icon = 'bubble_wut'

            def shout():
                if pc_shout > 0.0:
                    # the shout's ACTION leaves its record's next
                    pawn.pc1_pose(pcprofile.S1_SHOUT_NEXT.get(shout_clip))
                if seq:
                    mobile = pawn.anim.sequence_seconds(seq)
                    if mobile > 0.0 and pc_shout > 0.0:
                        pawn.anim.time_scale = pcprofile.Paced(mobile / pc_shout)
                        lead_at('shout', pc_shout)
                    pawn.anim.play_sequence(seq, on_end=shouted)
                else:
                    shouted()

            if fire_pre > 0.0:
                # the fire's own tick, its list's first update and the
                # `shout` icon's tick before the shout (_s1_fire_stands)
                pawn._stand()
                lead = fire_pre - (pcprofile.S1_FIRE_ICON_TICKS / pcprofile.TICKS_PER_SECOND
                                   if pc_shout > 0.0 else 0.0)
                if lead > pcprofile.TIMER_EPS:
                    self.call_later(lead, icon, owner=pawn)
                else:
                    icon()
                self.call_later(fire_pre, shout, owner=pawn)
            else:
                icon()
                shout()
            return
        level = None
        both = linked is not None and linked.tricked and item.tricked \
            and bool(item.use_tricked_linked)
        if nfh2 and pcprofile.is_pc():
            shout = getattr(self.level_script, 'pc_shout', None)
            level = shout(pawn, item) if shout is not None else None
            shl = pc_branch_key(self.level.items if self.level is not None else None, item,
                                'PCShoutLinked', getattr(item, 'pc_shout_linked', None))
            if level is None and both and shl is not None:
                # the linked variant's own SHOUT (PCShoutLinked: 202's
                # electrified rail pushes 2 where the crash alone pushes 1;
                # 210's basket over the drained pool, its PCWhenPrimed arm)
                level = shl
            elif level is None:
                level = getattr(item, 'pc_shout', None)
        pair = None
        if nfh2 and pcprofile.is_pc() and item.pc_pair and routine is not None \
                and len(routine.log) >= 2:
            # a step two stations share (203's toilet, 0x10033e20): the
            # partner's trick played in this visit — his use just before
            # this one — makes the step's other branch: its SHOUT and repair
            # (PCPair), where each alone ends on the item's own
            prev = routine.log[-2]
            pair = item.pc_pair.get(prev[0]) if prev[1] else None
            if pair is not None:
                level = pair.get('shout')
        plain = None
        if nfh2 and pcprofile.is_pc() and item.kind == 'Rake' and not item.compound_tricked:
            # 202's rake keys are the weeded rake's branch of his walk-by
            # (0x10022589: rake_ground_weed's `crash`, SHOUT 0); the laid
            # rake alone (combine.xml pond/rake_ground, trick="false") is its
            # other branch, `use` and repair with no SHOUT (PCPlain; the
            # mobile's angry where it has none)
            plain = item.pc_plain
            level = -1 if plain else None
        if level is not None and seq:
            # the tricked step's own SHOUT and repair (fcn.1000f977: the level
            # picks the action, pcprofile.s2_reaction_seconds — the freakout
            # once the gauge has overflowed; -1 none — no
            # SHOUT in the step, or 201's buffet, whose SHOUT takes the actor
            # for the level, 0x10029a6c), then the repair at its ticks
            # (PCFixSeconds; 0: the step has none — the mobile's fix clips go):
            # the mobile's angry set at the pace of the shout, its fix clips
            # at the repair's, one after the other
            fixes = [a for a in fix_seq if pawn.anim.has(a)]
            head = [a for a in seq if a not in fixes] if level >= 0 else []
            fix_secs = getattr(item, 'pc_fix_secs', None)
            fxl = pc_branch_key(self.level.items if self.level is not None else None, item,
                                'PCFixSecondsLinked', getattr(item, 'pc_fix_secs_linked', None))
            if both and fxl is not None:
                fix_secs = fxl                         # PCFixSecondsLinked
            if plain:
                fix_secs = plain.get('repair')         # PCPlain: the plain flow's repair
            if pair is not None:
                fix_secs = pair.get('repair')          # PCPair: the shared step's repair
            if fix_secs is not None and fix_secs <= 0.0:
                fixes = []
            tail_secs = getattr(item, 'pc_shout_tail', None)
            if both and pc_branch_key(self.level.items if self.level is not None else None, item,
                                      'PCShoutLinked', getattr(item, 'pc_shout_linked', None)) is not None:
                tail_secs = pc_branch_key(self.level.items if self.level is not None else None, item,
                                          'PCShoutTailLinked', getattr(item, 'pc_shout_tail_linked', None))
            if plain:
                tail_secs = plain.get('tail')          # its switch back
            if pair is not None:
                tail_secs = pair.get('tail')

            def step_s2(played_angry=True):
                # the flow's end is the tick the script's next step runs in:
                # its ICON there (fcn.100422a5 on the step's first run), its
                # GoTo's first move the tick after — the next station's icon
                # up for that tick before the walk (203's stage on the
                # original: the generator's repair, ICON ricetoilet in 1587,
                # the first move in 1588)
                ic = routine._pc_next_icon() if (routine is not None and routine.role == 'Rottweiler') else None
                walk = routine is not None and routine.role == 'Rottweiler' and routine._pc_fear_start is not None
                if item.reuse_after_fix and not walk:
                    # the flow goes on at the station itself (the mobile's
                    # ReuseAfterFix restart: 210's basket — the walk back,
                    # `take_bone` and the take under ICON fifi, 0x1001ad44 —
                    # and its deck chair): no next station's icon yet, the
                    # restart's own leg carries it in its last tick
                    after_run(played_angry)
                    return
                if walk:
                    # (the next step is the action the flow's end starts,
                    # _urgent_finished: its own icon — 211's rod after the
                    # sweets' rush, ICON fishing in 3512 on the original,
                    # the repair's end)
                    cur = routine.item
                    ic = routine._pc_visit_icon(cur, cur.pc_use_visit)
                    if ic is None:
                        ic = cur.bubble_icon_active or cur.bubble_icon
                if ic is None or (not walk and routine.item is not None and routine._pc_next_here(routine.item)):
                    # (no icon to show, or a next station on this one's
                    # hotspot: its GoTo returns at once, the step's tick is
                    # the next visit's first — 212's bench after the blown
                    # cigars: ICON 0 and the goto in 10054, `enter` in 10055)
                    after_run(played_angry)
                    return
                routine.pc_fix_icon = ic
                pawn.anim.time_scale = 1.0
                pawn._stand()
                hold = 1.0 / pcprofile.TICKS_PER_SECOND
                st0 = routine.item
                if not walk and st0 is not None and st0.pc_icon_lead_tricked:
                    # (the steps that pass under the next icon before the
                    # one that walks: PCIconLeadTricked — 202's mat, the
                    # rake's step between the beer's and the swim's: ICON
                    # goswim in 4076 and 4077, the first move in 4078)
                    hold = max(hold, st0.pc_icon_lead_tricked)
                    lc = st0.pc_icon_lead_clip
                    if lc and pawn.anim.has(lc[0]) and lc[1] > 0.0:
                        # (a row of the visit that plays a part of its own
                        # on the spot under that icon: its list's first
                        # element the tick after the step's — PCIconLeadClip,
                        # 210's elephant: Fifi's `take1` once she has fallen,
                        # 0x10019ddb — ICON fifi in 5424 on the original, the
                        # take's animation from 5425)
                        def lead_clip(nm=lc[0], secs=float(lc[1])):
                            mobile = pawn.anim.sequence_seconds([nm])
                            if mobile > 0.0:
                                pawn.anim.time_scale = pcprofile.Paced(mobile / secs)

                            def stood():
                                pawn.anim.time_scale = 1.0
                                pawn._stand()
                            pawn.anim.play_sequence([nm], on_end=stood, as_sequence=False)
                        self.call_later(1.0 / pcprofile.TICKS_PER_SECOND, lead_clip, owner=pawn)
                self.call_later(hold, lambda: after_run(played_angry), owner=pawn)

            def tail_s2(played_angry=True):
                # the rest of the SHOUT's step after the repair, or after
                # the SHOUT with none (PCShoutTail: its SET and SWITCH, 210's
                # take) — stood before the next step
                hook = getattr(self.level_script, 'pc_fix_done', None)
                if hook is not None and fixes:
                    hook(pawn, item)      # (a lesson's step after the repair: 201's buffet)
                if tail_secs:
                    pawn.anim.time_scale = 1.0
                    pawn._stand()
                    self.call_later(tail_secs, lambda: step_s2(played_angry), owner=pawn)
                else:
                    step_s2(played_angry)

            def play_fixes_s2():
                pawn.anim.time_scale = 1.0
                # the SHOUT's end: the list's end callback next (fcn.1000d559)
                self._pc_scene_shout_end(item)
                hook = getattr(self.level_script, 'pc_shout_done', None)
                if hook is not None:
                    hook(pawn, item)      # (a lesson's step after it: 201's reply to the director)
                if routine is not None:
                    routine._pc_fix_t0 = self.time
                if routine is not None and item.pc_fix_icon is not None and fixes:
                    # the repair's step sets its icon (PCFixIcon) on its
                    # first run, after the SHOUT's step's own last elements
                    # (PCFixIconAt: 203's stage — the wrapper's end and the
                    # image's hide, the generator step's null icon in 1532,
                    # two ticks after the shout)
                    if item.pc_fix_icon_at:
                        ic_fix = item.pc_fix_icon
                        self.call_later(float(item.pc_fix_icon_at),
                                        lambda: setattr(routine, 'pc_fix_icon', ic_fix), owner=pawn)
                    else:
                        routine.pc_fix_icon = item.pc_fix_icon
                if fixes:
                    if fix_secs:
                        mobile = pawn.anim.sequence_seconds(fixes)
                        if mobile > 0.0:
                            pawn.anim.time_scale = pcprofile.Paced(
                                mobile / (fix_secs + self._pc_fix_walk_detour(pawn, item)))
                    pawn.anim.play_sequence(fixes, on_end=tail_s2)
                else:
                    tail_s2(bool(head))

            extra = [a for a in item.rott_extra_angry if a in head] \
                if (resume and item.pc_resume_head_secs is not None) else []

            def play_head():
                pawn.anim.time_scale = 1.0
                rest = [a for a in head if a not in extra]
                if not rest:
                    play_fixes_s2()
                    return
                pc = pcprofile.s2_reaction_seconds(level, self.pc_s2_random(), pawn.pc_rage_full)
                mobile = pawn.anim.sequence_seconds(rest)
                if mobile > 0.0 and pc > 0.0:
                    pawn.anim.time_scale = pcprofile.Paced(mobile / pc)
                pawn.anim.play_sequence(rest, on_end=play_fixes_s2)

            if extra:
                # the rest of the linked flow before its SHOUT, after the
                # co-actor's action (PCResumeHeadSeconds: 207's billboard,
                # its `enter` 56 ticks, 0x1001513f)
                mobile = pawn.anim.sequence_seconds(extra)
                if mobile > 0.0 and item.pc_resume_head_secs > 0.0:
                    pawn.anim.time_scale = pcprofile.Paced(mobile / item.pc_resume_head_secs)
                pawn.anim.play_sequence(extra, on_end=play_head)
            elif head:
                play_head()
            else:
                play_fixes_s2()
        elif seq:
            if nfh2 and pcprofile.is_pc() and getattr(item, 'pc_laugh', None) is not None:
                # an item the lap model has no tricked step for: the reaction
                # clip by the trick record's laugh level (PCLaugh) over the
                # whole angry set
                pc = pcprofile.s2_reaction_seconds(item.pc_laugh, self.pc_s2_random(), pawn.pc_rage_full)
                mobile = pawn.anim.sequence_seconds(seq)
                if mobile > 0.0 and pc > 0.0:
                    pawn.anim.time_scale = pcprofile.Paced(mobile / pc)

            def reacted():
                # the reaction standing for the SHOUT is over (pc_scene_span)
                self._pc_scene_shout_end(item)
                after_run()
            pawn.anim.play_sequence(seq, on_end=reacted)
        else:
            after_run(False)

    def _show_objects(self, item):
        """Item.ShowObjects (Item.cs:2662-2674): the MechanicalBull's coins
        and the fuckedup Hatch reveal their linked halves"""
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        rott = self.pawns.get('Rottweiler')
        if item.name == 'MechanicalBull' and linked is not None \
                and rott is not None and not rott.show_coins:
            rott.show_coins = True
            self.set_active(linked, True)
        if item.name == 'Hatch' and item.dexterity and linked is not None:
            # cs:2668 wants Dexterity, which his first Fix sets
            # (HatchFixBehavior, cs:2560): the fish come out on his second
            # fall, after Woody's shards round — not on the carpet's
            item.item_anim_when_angry = 'N2TrickItemIdleFuckedup'
            self.set_active(linked, True)

    def _start_wait_in_fear(self, pawn, resume):
        """Rottweiler.StartWaitInFearAction (cs:827-831) ->
        RoutineActionWaitInFear.OnActionStarted (cs:13-19): pause, postpone
        the alarm and loop the fear pose until the hit lands; the resume is
        parked for ContinueAngryAnimation."""
        routine = next((r for r in self.routines if r.pawn is pawn), None)
        pawn.movement_paused = True
        if routine is not None:
            if routine.state == routine.USING and routine.action is not None \
                    and routine._pending is None:
                # StartWaitInFearAction -> StartUrgentAction -> StartAction
                # stops the use in progress right here (ActionManager.cs:
                # 157-160 -> RoutineAction.StopAction(next), cs:116-120:
                # Active = false, OnActionStopped) — at the tricked use's
                # FIRST StopAction (canPostponeStop: true), not after the
                # angry: the second StopAction(false) only sets Finished and
                # the next StartAction finds the action inactive. Bench,
                # Level205's tennis tricked first (olga.js): Olga unhidden
                # and her parked mutex aborted at 133.03, the WaitInFear's
                # start; nothing at 141.18, the fix's end — so she sits
                # down on the mat at 139.4 hidden and stays, her sequence
                # frozen, until his mat visit drains the item's loop. The
                # port ran OnActionStopped at 141.18: her unhide let her
                # mat animation run out, she left for the tennis park and
                # the two waited for each other for good.
                routine._action_stopped()
                routine._stopped_for_urgent = True
            routine.postpone_alarm()
            routine._wait_in_fear_done = resume
            routine.state = routine.USING
        if pawn.wait_in_fear_anim and pawn.anim.has(pawn.wait_in_fear_anim):
            pawn.anim.play_looping(pawn.wait_in_fear_anim)

    def _pc_fix_walk_detour(self, pawn, item):
        """the seconds the walk step's check adds to a repair whose GoTo
        walks him to the repaired object (PCFixDepart; the walk's ticks are
        on the repair's clock, PCFixSeconds, the mobile fixing where he
        stands): the movement from his place to the repair's with the room's
        standing actors in its way and without (GameLogic.dll fcn.10009889 ->
        fcn.10009489, pcprofile.s2_walk_ticks) — 211's sign on the original:
        from the wc's `beat` to 410 / 344 round Olga at the kid's (367 /
        367), 31 moves for the path's 30, 3454-3484"""
        if not (pcprofile.is_pc() and pcprofile.SEASON2) or not item.pc_fix_depart:
            return 0.0
        z = pawn.pc_room()
        room = getattr(z, 'pc_room', None) if z is not None else None
        rec = pcprofile.s2_walk_rec(pawn.role, pawn._pc_gait(), pawn.sneaking)
        pl = pawn._pc_place()
        if room is None or rec is None or pl is None:
            return 0.0
        fy = room['floor']
        cur = (int(round(pl[0])), int(round(pl[1])))
        target = (int(round(item.pc_fix_depart[0])), fy + int(round(item.pc_fix_depart[1])))
        block = [o for o in pawn._pc_check_others(z) if not o[2]]
        if not block or cur == target:
            return 0.0
        bounds = (room['x1'], room['x2'])
        t1 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, block)
        t0 = pcprofile.s2_walk_ticks(cur, target, fy, bounds, rec, ())
        if os.environ.get('NFH_DETOUR_LOG'):
            print('DETOUR t=%.2f %s repair walk %s -> %s round %s: %d ticks for %d' % (
                self.time, pawn.role, cur, target, [(o[3].role, o[0], o[1]) for o in block], t1, t0), flush=True)
        return max(t1 - t0, 0) / pcprofile.TICKS_PER_SECOND

    def continue_angry_animation(self, pawn):
        """Pawn.ContinueAngryAnimation -> Rottweiler's override
        (Rottweiler.cs:820-825): the parked angry now plays, against the
        ItemToIgnoreNextTime that blocks a second affect run"""
        item, pawn.item_to_ignore_next_time = pawn.item_to_ignore_next_time, None
        routine = next((r for r in self.routines if r.pawn is pawn), None)
        resume = None
        if routine is not None:
            resume, routine._wait_in_fear_done = \
                routine._wait_in_fear_done, None

        if routine is not None and routine.pc_hurt is not None:
            routine.pc_hurt = (routine.pc_hurt[0], 'shout')

        def stopped():
            """RoutineActionWaitInFear.OnActionStopped (cs:21-27) fires when
            the resumed action starts, i.e. after the parked angry has run
            its stop: ContinueMovement, then ContinueAlarm's release of a
            parked alerter run. (The original wires that run's
            OriginalAction to the WaitInFear itself, ActionManager.cs:715-
            718, and replays the fear loop for good afterwards; the port
            resumes the routine.)"""
            if routine is not None:
                routine.pc_hurt = None
            if resume:
                resume()
            pawn.movement_paused = False
            if routine is not None:
                routine.continue_alarm()
        if item is None:
            stopped()
            return
        pawn.item_to_ignore_next_time = item       # the gate the re-entry sees
        self.play_angry(pawn, item, on_done=stopped)
        pawn.item_to_ignore_next_time = None       # Rottweiler.cs:824

    def trick_score(self, item):
        """Item.GetTrickScore (Item.cs:2156-2159) and the TrickItem override
        (TrickItem.cs:391-398): a compound-tricked compound item pays
        Item.CompoundTrickScore (L114's Shotgun: 13 over its 10)."""
        if item.kind in TRICK_KINDS and item.compound and item.compound_tricked:
            return item.compound_trick_score_v
        return item.trick_score

    @staticmethod
    def _pc_extra(item, mobile, field='pc_extra_coin'):
        """the NFH2 ladder's hard-coded extra coin: the mobile's amount, or
        under the PC profile the tricks.xml rage of the record it stands
        for (the overlays' PCExtraCoin / PCExtraCoin206 on the item)"""
        if pcprofile.is_pc():
            v = getattr(item, field, None)
            if v is not None:
                return float(v)
        return mobile

    def _would_pay(self, item):
        """the score _on_trick_done is about to pay for this trick, 0 when
        it pays nothing (Item.cs:2121-2154 without the side effects) — the
        PC's `points`, whose zero skips the anger (game.exe fcn.0047bd00)"""
        if self.game is None or item.dont_get_angry:
            return 0
        score = self.trick_score(item)
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        if linked is not None and linked.tricked and item.tricked:
            if item.already_tricked and linked.already_tricked:
                return 0
            return score
        return 0 if item.already_tricked else score

    def _on_trick_done(self, item):
        """Item.OnTrickDone (Item.cs:2121-2154): score once, linked pairs pay
        both; every payment goes through the virtual GetTrickScore, and a
        fresh linked pair with ExtraCoinLinkedTrick pays a second time
        (cs:2143-2146 — L207's SandCastle counts three tricks)."""
        if self.game is None:
            return
        score = self.trick_score(item)
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        if item.pc_alone_on:
            # the linked trick alone (PCLinkedAlone): its record is the
            # flow's only one — the station's own trick stays unspent
            if linked is not None and not linked.already_tricked:
                linked.already_tricked = True
                self.game.linked_trick = False
                self.game.trick_done(self.trick_score(linked))
            if pcprofile.is_pc() and self.hud is not None \
                    and self.game.total > 0 \
                    and self.game.completed >= self.game.total:
                self.hud.statue_anim.restart()
            return
        # (a pair whose first record booked its coin on its tick under the
        # profile: pc_s2_credit, Game.pc_record_coin)
        booked, item.pc_coin_booked = item.pc_coin_booked, False
        if linked is not None and linked.tricked and item.tricked:
            if item.already_tricked and not linked.already_tricked:
                linked.already_tricked = True
                self.game.linked_trick = False
                self.game.trick_done(score)
            elif not item.already_tricked and linked.already_tricked:
                item.already_tricked = True
                self.game.linked_trick = False
                self.game.trick_done(score)
            elif not item.already_tricked and not linked.already_tricked:
                item.already_tricked = True
                linked.already_tricked = True
                self.game.linked_trick = not booked
                self.game.trick_done(score)
                if item.extra_coin_linked:                # Item.cs:2143-2146
                    if not item.pc_extra_due:
                        self.game.trick_done(score)
                    # (the PC's record for it is done as it pays: the
                    # resume, play_angry)
        elif not item.already_tricked:
            item.already_tricked = True
            self.game.trick_done(score)
        if pcprofile.is_pc() and self.hud is not None \
                and self.game.total > 0 \
                and self.game.completed >= self.game.total:
            # the PC's trophy: the statue lights with the last coin
            self.hud.statue_anim.restart()

    def _tricked_item_to_fix(self, item):
        """TrickItem.GetTrickedItemToFix (TrickItem.cs:1136-1143)"""
        if item.depends_on is not None and item.fix_depends_on:
            dep = self.level.items.get(item.depends_on)
            if dep is not None:
                return dep
        return item

    def _try_fix(self, item, pawn=None):
        """TrickItem.TryFix (TrickItem.cs:1115-1134): fix, or run to the
        fixing tool when one is named and the neighbour's hands are empty,
        or break for good; LetUntrickTrickedItem rides the tail. Returns
        True when the fetch started — the urgent chain then owns the
        resume, and the interrupted action must not advance over it."""
        fetch = False
        if item.can_fix:
            self._fix(item)
        elif item.fixing_item is not None and pawn is not None \
                and pawn.fixing_item is None:
            tool = self.level.items.get(item.fixing_item)
            routine = next((r for r in self.routines if r.pawn is pawn), None)
            if tool is not None and routine is not None:
                routine.run_to_fixing_item(tool, self._tricked_item_to_fix(item))
                fetch = True
            else:
                item.fucked_up = True
        else:
            item.fucked_up = True
        if item.let_untrick and item.set_tricked_on_item is not None:
            tgt = self.level.items.get(item.set_tricked_on_item)
            if tgt is not None:
                tgt.tricked = False
                tgt.got_tricked = True
        return fetch

    def _fix(self, item):
        """Item.Fix / TrickItem.Fix, the state core: the trick is disarmed and
        the item shows its normal idle again (Item.cs:2102, TrickItem.cs:443),
        plus the name-hack arms of both Fix bodies. The UseAtOtherPlace guard
        and the tricked-overlay swap come from TrickItem.Fix (cs:438-446)."""
        # Item.Fix opens by releasing the neighbour's linked-pair anger latch
        # (Item.cs:2065) — the Season 2 meter accumulates again after any fix
        rott = self.pawns.get('Rottweiler')
        if rott is not None:
            rott.tricked_aux = False
        # the Drawing subclass resets and skips its redo (Drawing.cs:30-42)
        if item.kind == 'Drawing':
            item.drawing_current = 1
            self.set_active(item, False)
            item.skip_action = True
            item.drawing_done_cleaning = False
            ru = item.use_anim.get('Rottweiler') or []
            if len(ru) > 1:
                item.use_anim['Rottweiler'] = [ru[1]]
        # the Item.Fix body, in source order (Item.cs:2063-2119)
        self._gold_cup_behavior(item)              # cs:2066
        if item.restart_after_tricked and item.tricked:
            rt = next((r for r in self.routines
                       if r.role == 'Rottweiler'), None)
            if rt is not None and rt.actions:      # StarActionAgain, cs:2365
                rt.index = (rt.index - 1) % len(rt.actions)
        act = self.level.items.get(item.activate_item_after_fix) \
            if item.activate_item_after_fix else None
        if act is not None:                        # ActivateItem, cs:2356-2363
            self.set_active(act, True)
        self._fix_kart_behavior(item)
        self._fix_throne_behavior(item)
        self._fix_bull_behavior(item)
        self._fix_boat_behavior(item)
        self._rabbit_behavior(item)
        if item.name == 'TurbanShop':              # cs:2074-2077
            item.used = False
        if item.name == 'BeerMat' and item.rott_prime_anim:   # cs:2078-2081
            item.rott_prime_anim[0] = 'BeachLayDown'
        if item.name == 'MechanicalBullControls' and item.tricked:
            rt = next((r for r in self.routines
                       if r.role == 'Rottweiler'), None)
            if rt is not None:                     # cs:2082-2085
                rt.index += 2
        self._fix_plant_carnivore(item)            # cs:2086
        self._hatch_fix_behavior(item)             # cs:2087
        self._stop_olga_infinite_loop(item)        # cs:2088
        # FixItemTrickLinked before the Tricked clear (Item.cs:2097-2101)
        fxl = self.level.items.get(item.fix_item_trick_linked) \
            if item.fix_item_trick_linked else None
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        if fxl is not None and linked is not None and linked.tricked \
                and item.tricked:
            fxl.tricked = False
            self._return_to_idle(fxl)
        item.tricked = False                       # cs:2102
        fx = self.level.items.get(item.fix_item_trick) \
            if item.fix_item_trick else None
        if fx is not None:
            fx.tricked = False
            self._return_to_idle(fx)
        if item.block_after_fix:                   # cs:2108-2112
            item.can_undo_trick = False
            item.use_once = True
        if item.use_fixed_strings:                 # cs:2113-2118
            item.name_string = item.name_fixed_string
            item.with_string = item.with_fixed_string
            item.description_string = item.description_fixed
        if item.block_valve_after_fix:             # TrickItem.cs:421-425
            item.required_inventory = 'IT_Balloon'
            item.change_mouse_over_after_trick = True
        # TrickItem.Fix tail (TrickItem.cs:412-455)
        self.call_later(0.3, lambda it=item: self._bbq_dirty(it))
        if item.name == 'Rope' and item.got_tricked:
            item.got_tricked = False
            item.use_once = False
        if item.depends_pig_keys and item.name == 'Pig':
            keys = self.level.items.get(item.pig_keys)
            if keys is not None:
                keys.tricked = False
                keys.primed = False
        if item.fix_all:
            item.tricked = False
            item.primed = False
            item.is_using = False
            item.next_action_after_gramaphone = True   # TrickItem.cs:436
        # a fetched-away item skips the visual tail (TrickItem.cs:438-441)
        if item.use_at_other_place and not item.at_home:
            return
        self.set_tricked_object_hidden(item, True)     # cs:442
        rott = self.pawns.get('Rottweiler')
        if (rott is None or rott.fixing_item is not item) \
                and not item.dont_show_on_fix and item.name != 'Pipe':
            self.set_object_hidden(item, False)        # cs:443-446
        if item.take_off_iron_primed:
            item.primed = False
            item.change_iron_routine = True
            item.change_iron_routine_last_path = True
            if item.name == 'Iron':
                item.use_once = False
        # Item.Fix tail (Item.cs:2089-2095)
        if item.name == 'WaterPuddle':
            item.primed = True
        if item.use_item_multiple_times:
            item.use_once = False
        self._fix_idle_tail(item)                    # TrickItem.cs:457-471

    def _gold_cup_behavior(self, item):
        """Item.GoldCupBehavior (Item.cs:2770-2776)"""
        extra = self.level.items.get(item.extra_item_aux) \
            if item.extra_item_aux else None
        if item.name == 'Polish' and extra is not None and not item.tricked:
            self.set_object_hidden(extra, True)

    def _fix_bull_behavior(self, item):
        """Item.FixBullBehavior (Item.cs:2494-2504)"""
        if not (item.fix_without_animations and item.name == 'LiveBull'):
            return
        if item.use_anim.get('Rottweiler'):
            item.use_anim['Rottweiler'][0] = 'LookRight'
        item.idle = 'N2TrickItemExtra1'
        item.primed = True
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        if rt is not None and rt.action is not None:
            rt.action['object_to_hide'] = None     # ObjectToHideDuringUse = null

    def _fix_boat_behavior(self, item):
        """Item.FixBoatBehavior (Item.cs:2519-2531): the picnic boat sinks
        for good — both routines lose an action"""
        if not (item.fix_without_animations and item.name == 'BoatPicnic'):
            return
        self.set_active(item, False)
        olga = self.pawns.get('Olga')
        if olga is not None and olga.olga_aux_anim is not None:
            olga.olga_aux_anim.infinite = True
            olga.olga_workout_anim = olga.olga_aux_anim
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        if rt is not None and len(rt.actions) > 3:
            del rt.actions[3]
            rt.index = max(0, rt.index - 1)
        ort = next((r for r in self.routines if r.role == 'Olga'), None)
        if ort is not None and len(ort.actions) > 1:
            del ort.actions[1]
            ort.index = max(0, ort.index - 1)

    def _rabbit_behavior(self, item):
        """Item.RabbitBehavior (Item.cs:2625-2631)"""
        rabbit = self.level.items.get(item.rabbit_206) \
            if item.rabbit_206 else None
        if item.name == 'LaunchPad' and item.tricked and rabbit is not None:
            self.set_active(rabbit, True)

    def _fix_plant_carnivore(self, item):
        """Item.FixPlantCarnivoreBehavior (Item.cs:2506-2517)"""
        if item.name != 'PlantCarnivore':
            return
        if item.compound_tricked:
            item.compound_tricked = False
        else:
            item.compound_required = 'IT_NONE'

    def _pc_swap_second_tricked(self, item):
        """the PC keys of an item's second tricked identity swap in with its
        tricked set (PCSecondTricked: 214's hatch — the shards' crash through
        the closed hatch is the step's other arm, hatch_closed_manip: the
        stand 9.08 s, SHOUT 2, the credit 1.5 s in), the first's kept for a
        swap back; the swaps are DoubleRequiredItemsBehavior's (Item.cs:
        1734-1758) and HatchFixBehavior's first pass (Item.cs:2550-2579)"""
        if not pcprofile.is_pc() or not getattr(item, 'pc_second_tricked', None):
            return
        for key, attr in (('PCUseSecondsTricked', 'pc_use_secs_tricked'), ('PCShout', 'pc_shout'),
                          ('PCCreditAt', 'pc_credit_at'), ('PCJingleAt', 'pc_jingle_at'),
                          ('PCShoutTail', 'pc_shout_tail'), ('PCFixSeconds', 'pc_fix_secs')):
            if key in item.pc_second_tricked:
                item.pc_second_tricked[key], cur = getattr(item, attr, None), item.pc_second_tricked[key]
                setattr(item, attr, cur)

    def _hatch_fix_behavior(self, item):
        """Item.HatchFixBehavior (Item.cs:2550-2579): the first fix turns
        the hatch into its dexterity round, the second writes it off"""
        if item.name != 'Hatch':
            return
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        if not item.dexterity:
            item.idle = 'N2TrickItemPrimedNormal'
            item.idle_tricked = 'N2TrickItemPrimedNormal'
            if item.use_anim.get('Rottweiler'):
                item.use_anim['Rottweiler'][0] = 'HatchLook'
            if rt is not None and rt.action is not None:
                rt.action['hide_object'] = True
            item.animation = 'TakeOneFrameNFH2Down'
            item.already_tricked = False
            item.dexterity = True
            item.dexterity_trick_item = True
            item.use_once = False
            item.use_tricked_anim['Rottweiler'] = \
                list(item.rott_use_second_tricked)
            self._pc_swap_second_tricked(item)      # (the PC keys with the set)
            # cs:2567-2569: Woody's spot for the round moves 1.5 to the
            # right (onto the hatch itself) and 0.3 lower — the original
            # stands him at (3.14, -2.86) for the shards round and the
            # done pass, the port stood him at (1.65, -2.57) and so walked
            # him down and up again for the pass, 60 frames the original
            # does not spend (replay49)
            item.delta_woody_x = 1.5
            item.woody_delta_use_height = 0.7
        else:
            item.use_once = True
            item.idle = 'N2TrickItemIdleFuckedup'
            if rt is not None and len(rt.actions) > 4:
                own = rt.item is item
                del rt.actions[4]
                rt.index = max(0, rt.index - 1)
                self._pc_pass_mark(rt, 4, item, own)

    def _stop_olga_infinite_loop(self, item):
        """Item.StopOlgaInfiniteLoop (Item.cs:2581-2604): the tricked
        bouquet rewires Olga's shower rage and the toilet delay"""
        if item.name != 'Bouquet' or not item.tricked:
            return
        olga = self.pawns.get('Olga')
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        ort = next((r for r in self.routines if r.role == 'Olga'), None)
        if olga is not None:
            olga.anim.anim.infinite = False
            if olga.hit_pawn_action.get('sequence') is not None:
                olga.hit_pawn_action['sequence'] = \
                    ['OlgaShipShowerAngry', 'HitPawn']
            olga.delay_toilet_211 = 4.8
        if ort is not None and ort.actions:
            first = self.level.items.get(ort.actions[0]['item']) \
                if ort.actions[0]['item'] else None
            if first is not None:
                first.use_anim['Rottweiler'] = ['LookAround', 'BucketLook']
            ort.index = 0                  # cs:2601-2602
            ort.loop_from_selected = False
        if rt is not None and len(rt.actions) > 1:
            own = rt.item is item
            del rt.actions[1]
            rt.index = max(0, rt.index - 1)
            self._pc_pass_mark(rt, 1, item, own)

    def _pc_pass_mark(self, rt, i, item, own):
        """the action the mobile has just taken out of the routine at `i`
        is still a step of the PC's level script, one that passes in a tick
        (Item.pc_pass_after): the action that follows it now carries the
        pass — its icon, or None where the step names the next before it
        sets one (Routine._pc_pass_hold). `own`: taken out during its own
        visit, whose flow names the next step itself — the pass is the
        next lap's"""
        spec = getattr(item, 'pc_pass_after', None)
        if not spec or not rt.actions or not (pcprofile.is_pc() and pcprofile.SEASON2):
            return
        a = rt.actions[i % len(rt.actions)]
        ic = (item.bubble_icon_active or item.bubble_icon) if spec.get('icon') else None
        a.setdefault('pc_pass_before', []).append([ic, bool(own)])

    def _bbq_dirty(self, item):
        """TrickItem.BbqDirty (TrickItem.cs:472-480), invoked 0.3 s after Fix"""
        if item.tricked or item.primed or item.name != 'Beer':
            return
        item.idle = 'BBQDirty'
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is not None and p.has('BBQDirty'):
            p.play_single('BBQDirty')

    def _item_anim_completed(self, item, name):
        """TrickItem.OnItemAnimationCompleted (TrickItem.cs:1059-1079): the
        WaterPuddleBehavior head, then the EnterZone / LeaveZone / HoverAnim
        poses always return to idle, the use poses only with AnimateAfterUse."""
        if name is None:
            return
        # TrickItem.WaterPuddleBehavior (cs:1240-1251): the L210 Valve's
        # N2TrickItemExtra1 — its primed pose, played when the Pool's prime
        # chains into it — ends once into the hand-over: the valve's collider
        # off, its ObjectToPrimeWhenPrimed puddle's on, the puddle's
        # PrimedAnimation set to N2TrickItemIdleNormal and played
        if item.name == 'Valve' and name == 'N2TrickItemExtra1' \
                and not item.only_once_water_puddle:
            tgt = self.level.items.get(item.object_to_prime) \
                if item.object_to_prime else None
            if tgt is not None:
                item.only_once_water_puddle = True
                item.clickable = False
                tgt.clickable = True
                tgt.primed_animation = 'N2TrickItemIdleNormal'
                self.search_play(tgt, tgt.primed_animation)
        if name in (item.enter_zone, item.leave_zone, item.hover_anim):
            self._return_to_idle(item)                   # cs:1062-1073
        elif item.animate_after_use and \
                name in (item.use_normal, item.use_tricked_single):
            self._return_to_idle(item)                   # cs:1074-1077

    def _start_item_animations(self):
        """The Item family's Start-time animation calls, per item in the
        original's order. Item.Start's SetPrimed(Primed) (Item.cs:697) is
        overridden by TrickItem to play the primed pose while Primed —
        PrimedFuckedUp under FuckedUp, else PlayPrimedAnimation
        (TrickItem.cs:996-1010, 483-493); the subclass Start then follows:
        TrickItem.Start's ReturnToIdleAnimation unless DontPlayIdleOnStart
        (TrickItem.cs:214-217; Drawing/Rake/Toilet/Television inherit it),
        SearchItem.Start's PlayItemAnimation(FullAnimation) (SearchItem.cs:
        91-107), HideItem.Start's PlayAnimationDirectly(IdleAnim) (HideItem
        .cs:24-30); Alerter.Start's SleepSequence is AlerterFSM's
        constructor, a Door's idle the loader's (scene.py _add_sprite).
        Each play is the controller's first SetAnimation — before it the
        controller has no CurrentAnimation and draws nothing (Animation
        ControllerBase.cs:13, 172-189), and one that nothing here plays
        (IdleNormal NONE, Animating false — TrickItem.cs:1020, a NONE
        FullAnimation) stays that way until a later play. The dispatch is
        the runtime's own: play_item_anim's UseAnimationType / Looping /
        single split (TrickItem.cs:1028-1039), search_play's Looping flag
        (SearchItem.cs:75-82) — so a Single-typed idle under
        UseAnimationType plays once and parks (L205 SandSculpture, L208
        Snake) instead of looping."""
        for it in self.level.items.values():
            p = self.players.get(id(it.sprite)) if it.sprite else None
            if p is None:
                continue
            if it.kind in TRICK_KINDS:
                if it.primed:                            # TrickItem.cs:999-1009
                    if it.fucked_up:
                        self.play_item_anim(it, it.primed_fucked_up)
                    else:
                        self._play_primed_animation(it)
                if not it.dont_play_idle_on_start:       # TrickItem.cs:214-217
                    self._return_to_idle(it)
            elif it.kind == 'SearchItem':                # SearchItem.cs:106
                self.search_play(it, it.full_animation)
            elif it.kind == 'HideItem':                  # HideItem.cs:26-29
                if it.hide_idle and p.has(it.hide_idle):
                    p.play_directly(it.hide_idle)

    def _return_to_idle(self, item):
        """TrickItem.ReturnToIdleAnimation (TrickItem.cs:696-731): the
        FuckedUp pose, the IgnoreDependsOnWhenFixed escape, the primed hold,
        and the idle SEQUENCES where the flags ask (the Pig, the Airer, the
        bull, the carnivore, the parrot ledge)"""
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is None or not item.animating:
            return
        if item.fucked_up:
            # cs:699-702: the broken pose (L103's CakeDead, L107's
            # MumStatueBroken, L110's CarnivorPlantDead / BBQDirty)
            self.play_item_anim(item, item.idle_fucked_up)
            return
        tricked = item.is_tricked(self.level.items)
        # cs:703: a fixed item with IgnoreDependsOnWhenFixed idles normally
        # even while its dependency stays tricked
        if not item.tricked and item.ignore_depends_when_fixed:
            tricked = False
        if tricked:
            self._play_idle_tricked_anim(item)          # cs:717-720
            return
        if item.primed and item.force_primed_on_start:
            return          # TrickItem.cs:705: hold the primed pose instead
        if item.play_idle_normal_seq:                   # cs:707-714
            seq = [a for a in item.idle_normal_sequence if p.has(a)]
            if seq:
                p.play_sequence(seq)
            return
        # PlayItemAnimation(IdleNormal): the UseAnimationType /
        # Looping-flag play modes, the HideWhenNotAnimating unhide, and the
        # NONE hide (cs:709, 1018-1050) — a plain PlaySingle froze the
        # UseAnimationType items' looping idles on their last frame
        self.play_item_anim(item, item.idle)

    def _play_idle_tricked_anim(self, item):
        """TrickItem.PlayIdleTrickedAnim (TrickItem.cs:723-732): the single
        IdleTricked through PlayItemAnimation, or the IdleTrickedSequence."""
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is None:
            return
        if not item.play_idle_tricked_seq:
            self.play_item_anim(item, item.idle_tricked)
            return
        seq = [a for a in item.idle_tricked_sequence if p.has(a)]
        if seq:
            p.play_sequence(seq)

    def _play_primed_animation(self, item):
        """TrickItem.PlayPrimedAnimation (TrickItem.cs:483-493): PrimedTricked
        while IsTricked() and it exists, else PrimedNormal — both through
        PlayItemAnimation."""
        if item.is_tricked(self.level.items) and item.primed_tricked:
            self.play_item_anim(item, item.primed_tricked)
        else:
            self.play_item_anim(item, item.primed_normal)

    def _fix_idle_tail(self, item):
        """TrickItem.Fix's pose tail (TrickItem.cs:457-471): a still-primed
        item replays its primed pose instead of the idle (the re-primed
        WaterPuddle, Item.cs:2089-2092); the ElectricTrap disables its
        controller for good instead — nothing draws or advances it again
        (its UseOnce keeps every re-play path shut in the shipped data)."""
        if item.name == 'ElectricTrap':
            if item.sprite is not None:
                item.sprite.hidden = True                # cs:468-471
            return
        if not item.primed:
            self._return_to_idle(item)                   # cs:459-462
        else:
            self._play_primed_animation(item)            # cs:463-466

    def pawn_by_pid(self, pid):
        """resolve a serialized Pawn-component reference to the live pawn"""
        for role, spec in self.level.pawns.items():
            if spec.get('pid') == pid:
                return self.pawns.get(role)
        return None

    def play_use_item_anim(self, item, on_end=None):
        """TrickItem.PlayUseAnimation (TrickItem.cs:982-994): the item's own
        normal-use pose — the single UseNormal, or the UseNormalSequence
        with the caller's sequence-ended delegate (PlayAnimationSequence's
        AlternateOnSequenceEnded, AnimationControllerBase.cs:312-316; Olga's
        use passes Olga.OnItemAnimationSequenceEnded, TrickItem.cs:972).
        The AnimateDependant echo is unused by the shipped use flows."""
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is None:
            return
        if not item.play_use_normal_seq:
            self.play_item_anim(item, item.use_normal)
            return
        seq = [x for x in item.use_normal_sequence if p.has(x)]
        if seq:
            if pcprofile.is_pc() and (item.pc_item_clip_secs or item.pc_cut_pending):
                # the item's own clips at the PC's ticks while another role
                # uses it hidden (PCItemClipSeconds: 205's mat under Olga);
                # a use the PC's script has already called off passes at once
                # (every clip skipped: 205's first mat, the `pingpong` come
                # before she lay down)
                if item.pc_cut_pending:
                    item.pc_cut_pending = False
                    p.clip_pace = {x: 0.0 for x in seq}
                else:
                    p.clip_pace = dict(item.pc_item_clip_secs)
                inner = on_end

                def on_end():
                    p.clip_pace = None
                    p.time_scale = 1.0
                    if inner is not None:
                        inner()
            p.play_sequence(seq, on_end=on_end)

    def play_tricked_item_anim(self, item, pawn=None):
        """TrickItem.PlayTrickedAnimation (TrickItem.cs:947-962): the single
        UseTricked — gated by DontUseOn — or the UseTrickedSequence."""
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if p is None:
            return
        if not item.play_use_tricked_seq:
            if item.dont_use_on is None or \
                    (pawn is not None
                     and self.pawn_by_pid(item.dont_use_on) is not pawn):
                self.play_item_anim(item, item.use_tricked_single)
            return
        seq = [x for x in item.use_tricked_sequence if p.has(x)]
        if seq:
            p.play_sequence(seq)

    def check_destroy_when_tricked(self, item):
        """TrickItem.CheckDestroyWhenTricked (TrickItem.cs:656-665): a
        DestroyAfterUseTricked item vanishes and leaves the notice lists"""
        if not item.destroy_after_use_tricked:
            return
        self.set_object_hidden(item, True)
        self.set_tricked_object_hidden(item, True)
        if item.notice_enter:
            lst = self.notice_items.get(item.zone)
            if lst and item in lst:
                lst.remove(item)
        if item.notice_near:
            lst = self.near_items.get(item.zone)
            if lst and item in lst:
                lst.remove(item)

    def play_item_anim(self, item, name, _echo=False):
        """TrickItem.PlayItemAnimation (TrickItem.cs:1018-1050): a no-op
        unless Animating; NONE hides a HideWhenNotAnimating item; the type
        comes from UseAnimationType / Looping. AnimateDependant echoes the
        same state onto the item's Dependant — whoever names it in
        DependsOn (Start's back-link, cs:218-220); L110's Beer and L113's
        valves carry it."""
        if item.animating:
            p = self.players.get(id(item.sprite)) if item.sprite else None
            if name:
                if item.hide_when_not_animating and item.sprite is not None:
                    item.sprite.hidden = False
                if p is not None and p.has(name):
                    if item.use_anim_type:
                        p.play_directly(name)
                    elif item.looping_flag:
                        p.play_looping(name)
                    else:
                        p.play_single(name)
            elif item.hide_when_not_animating and item.sprite is not None:
                item.sprite.hidden = True
        if name and not _echo and getattr(item, 'animate_dependant', False):
            dep = next((i for i in self.level.items.values()
                        if i.depends_on == item.pid), None)
            if dep is not None:
                self.play_item_anim(dep, name, _echo=True)

    def search_play(self, it, name):
        """SearchItem.PlayItemAnimation (SearchItem.cs:68-89): unhide and
        play by the Looping flag, or hide a HideWhenNotAnimating item."""
        p = self.players.get(id(it.sprite)) if it.sprite else None
        if name:
            if p is not None and p.has(name):
                it.sprite.hidden = False       # SetObjectHidden(false)
                if it.looping_flag:
                    p.play_looping(name)
                else:
                    p.play_single(name)
        elif it.hide_when_not_animating and it.sprite is not None:
            it.sprite.hidden = True

    def _search_switch(self, it):
        """SearchItem.Update's four-state animation switcher
        (SearchItem.cs:214-244): each Tricked x Primed combination plays its
        animation once, re-arming the other three states."""
        if it.aux1 and it.tricked and it.primed:
            it.aux1 = False; it.aux2 = it.aux3 = it.aux4 = True
            self.search_play(it, it.empty_animation)
        elif it.aux2 and it.tricked and not it.primed:
            it.aux2 = False; it.aux1 = it.aux3 = it.aux4 = True
            self.search_play(it, it.tricked_animation)
        elif it.aux3 and not it.tricked and it.primed:
            it.aux3 = False; it.aux1 = it.aux2 = it.aux4 = True
            self.search_play(it, it.primed_animation)
        elif it.aux4 and not it.tricked and not it.primed:
            it.aux4 = False; it.aux1 = it.aux2 = it.aux3 = True
            self.search_play(it, it.full_animation)

    def play_alert_animation(self, item):
        """TrickItem.PlayAlertAnimation (TrickItem.cs:1150-1162): the ring
        pose, the collider, and the Football's CanUse name-hack."""
        self.play_item_anim(item, item.alert_animation)
        if item.enable_collider_when_alerted:
            item.clickable = True
            if item.name == 'Football':
                item.can_use = True

    def set_active(self, item, active):
        """GameObject.SetActive, approximated to what the port models: the
        renderer and the click collider follow the flag."""
        if item.sprite is not None:
            item.sprite.hidden = not active
        q = self.level.quads_by_go.get(item.go) if item.go is not None else None
        if q is not None:
            q['active'] = active
        item.clickable = active
        item.active = active
        if active:
            item.started = True          # Start runs on its first active frame

    def set_go_renderer(self, go, enabled):
        """Renderer.enabled on a bare object: its backdrop quad or sprite"""
        q = self.level.quads_by_go.get(go)
        if q is not None:
            q['renderer_enabled'] = enabled
            return
        for s in self.level.sprites:
            if s.go == go:
                s.hidden = not enabled
                return

    def set_go_active(self, go, active):
        """GameObject.SetActive on a bare object: the quad's active flag or
        the sprite's visibility"""
        q = self.level.quads_by_go.get(go)
        if q is not None:
            q['active'] = active
            return
        for s in self.level.sprites:
            if s.go == go:
                s.hidden = not active
                return

    def open_search_furniture(self, item):
        """SearchItem.PreUse (SearchItem.cs:125-152): the open-state object
        shows for the search; SetCloseTime — only on a SearchingItem — picks
        1.5 s, or 1 s once a take has landed (AcquiredInventoryCount > 0).
        The 19 SearchingItem=False openers (the pin boards, the toilet-paper
        holders, the bins, the mobile, the soil bag, L201's soap chest) open
        and never close: Update's tail returns for them (cs:252)."""
        if item.open_object is None and item.open_render_object is None:
            return
        if item.open_object is not None:
            self.set_go_active(item.open_object, True)
        else:
            self.set_go_renderer(item.open_render_object, True)
        if not item.searching_item:
            return
        item.close_time = 1.0 if item.acquired_inventory_count > 0 else 1.5
        if item not in self._open_furniture:
            self._open_furniture.append(item)

    def _tick_open_furniture(self, dt):
        """SearchItem.Update's closing tail (SearchItem.cs:250-268)"""
        for item in self._open_furniture[:]:
            item.close_time -= dt
            if item.close_time >= 0.0:
                continue
            self._open_furniture.remove(item)
            if item.open_object is not None and item.name != 'ToolBox' \
                    and not item.leave_toolbox_open:
                self.set_go_active(item.open_object, False)
            elif item.open_render_object is not None:
                self.set_go_renderer(item.open_render_object, False)

    def set_object_hidden(self, item, hidden):
        """Item.SetObjectHidden (Item.cs:1984-1995): the object's own
        renderer — a backdrop quad on the static items — and its controller"""
        if item.sprite is not None:
            item.sprite.hidden = hidden
        if item.go is not None:
            q = self.level.quads_by_go.get(item.go)
            if q is not None:
                q['renderer_enabled'] = not hidden

    def set_tricked_object_hidden(self, item, hidden):
        """TrickItem.SetTrickedObjectHidden (TrickItem.cs:400-410): the
        overlay's renderer, and for a ground trick the overlay's BoxCollider
        rides along (cs:405-407). That collider is the click surface of the
        GroundItem(s) living on the overlay object (57 Ground/GroundMarbles
        tricks, 107 colliders — all shipped disabled), so their clickability
        follows the overlay: the slippery patch only answers the raycast
        while the trick lies on the floor. GetComponent<BoxCollider> is
        the first collider only, but every Item on that object resolves to
        that same first collider (Item.cs:1260/1328, the raycast's
        GetComponent("Item")), which is what the port's per-item boxes are."""
        if item.tricked_object_go is None:
            return
        self.set_go_renderer(item.tricked_object_go, not hidden)
        if item.is_ground_trick:
            for other in self.level.items.values():
                if other.go == item.tricked_object_go \
                        and other.collider is not None:
                    other.clickable = not hidden

    def set_active_object_hidden(self, item, hidden):
        """Item.SetActiveObjectHidden + the TrickItem override that prefers
        the tricked overlay while tricked (Item.cs:1964-1967,
        TrickItem.cs:495-505)"""
        if item.kind in TRICK_KINDS and item.tricked \
                and item.tricked_object_go is not None:
            self.set_tricked_object_hidden(item, hidden)
        else:
            self.set_object_hidden(item, hidden)

    def set_child_renderers_hidden(self, item, hidden):
        """Item.SetChildRendererHidden (Item.cs:1969-1978): the first child
        renderer, plus the second once tricked"""
        goes = item.child_renderers[:2 if item.tricked else 1]
        for go in goes:
            if go is not None:
                self.set_go_renderer(go, not hidden)

    def unlock_door(self, door):
        """Door.Unlock (Door.cs:198-207): the alternate idle takes over. The
        zone graph does NOT change: Zone.Neighbors is built once by
        ZoneController.Start from (!Locked || TemporalLock) doors
        (ZoneController.cs:8-28) and Zone.AddNeighbor has no other caller —
        a door unlocked at runtime is crossed only by a direct own-zone
        click, never by the path search. (Only the Intro scenes ship
        TemporalLock doors; the playable levels' DoorsToUnlock — L201's
        TransitionDownwards — target a door that is not locked to begin
        with.)"""
        if not door.locked:
            return
        door.locked = False
        door.use_alternate_idle = True
        # door.sprite already IS the AnimPlayer (wired in World.__init__)
        p = door.sprite
        if p is not None and door.alternate_idle and p.has(door.alternate_idle):
            p.play_looping(door.alternate_idle)

    def check_final_position(self, pawn, item):
        """Rottweiler.CheckFinalPosition (Rottweiler.cs:1241-1291): the
        normal / tricked / linked-tricked stand shifts, exact or relative,
        with the NormalPosAux one-shot."""
        if item is None:
            return
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        fx, fy = item.final_normal
        if (fx or fy) and not item.tricked and not pawn.normal_pos_aux:
            if item.exact_normal:
                pawn.sprite.x, pawn.sprite.y = fx, fy
            else:
                pawn.sprite.x += fx
                pawn.sprite.y += fy
            pawn.pos_snap = True
            return
        fx, fy = item.final_linked
        if (fx or fy) and linked is not None and linked.tricked \
                and item.tricked:
            pawn.normal_pos_aux = True
            if item.exact_linked:
                pawn.sprite.x, pawn.sprite.y = fx, fy
            else:
                pawn.sprite.x += fx
                pawn.sprite.y += fy
            pawn.pos_snap = True
            return
        fx, fy = item.final_tricked
        if (fx or fy) and item.tricked and \
                (linked is None or not linked.tricked):
            pawn.normal_pos_aux = True
            if item.exact_tricked:
                pawn.sprite.x, pawn.sprite.y = fx, fy
            else:
                pawn.sprite.x += fx
                pawn.sprite.y += fy
            pawn.pos_snap = True

    def icon_pressed(self, entry):
        """Item.OnIconPressed (Item.cs:2176-2199), polled every frame by
        HUD.DrawInventory on the CurrentInventory's item (HUD.cs:944): the
        phones raise the alarm instead and answer false, which deselects
        the icon; true keeps it selected. Gated on !IsPassingDoor() &&
        !DonePassingToOtherZone (cs:2178)."""
        src = self.level.items.get(entry.get('item')) \
            if entry.get('item') else None
        w = self.woody
        if src is None or w is None:
            return True
        if not w.is_warping and not w.done_passing:
            if src.cause_alarm:
                if src.last_alarm_time is None or \
                        self.time - src.last_alarm_time > src.cause_alarm_interval:
                    w.steps = []
                    w.state = w.IDLE               # Woody.Stop
                    src.last_alarm_time = self.time
                    if src.direct_use and w.anim.has(src.direct_use):
                        w.anim.play_single(src.direct_use)
                    self.call_later(src.action_duration,
                                    lambda s=src: self._raise_alarm(s), owner=w)
                return False
            if src.wake_alerter_flag:
                if pcprofile.is_pc() and src.pc_whistle_pet:
                    # the PC's whistle is the one item of the chest's that
                    # whistles (its PCWoodySeconds), as Woody's action
                    if entry.get('type') not in src.pc_woody_secs:
                        return True
                    self._pc_whistle(src, entry)
                    return False
                if src.direct_use and w.anim.has(src.direct_use):
                    w.anim.play_single(src.direct_use)
                for fsm in self.alerters.values():
                    fsm.wake_up()                  # GameInfo.Alerter.WakeUp
                return False
        return True

    def pc_wake_pet(self, name):
        """a `wakeup` behaviour posted to a pet (the pet class's slot 4,
        0x45bdfe-0x45be2e: asleep, state 3 — the `wakeup` action and the
        timer; awake, nothing)"""
        self.pc_pet_post(name, 'wakeup')

    def pc_pet_post(self, name, behaviour):
        """a behaviour posted to the named pet (AlerterFSM.pc_post)"""
        fsm = next((f for f in self.alerters.values() if f.item.name == name), None)
        if fsm is not None and behaviour:
            fsm.pc_post(behaviour)

    def pc_visit_post(self, it, phase):
        """the neighbour's stay at a pet's own station (the parrot's Alerter
        and the TrickItem he feeds it by share 109's GameObject): the
        behaviour its PCVisitPosts names for the phase"""
        fsm = next((f for f in self.alerters.values()
                    if f.item.go == it.go and f.item.pc_visit_posts), None)
        if fsm is not None:
            b = fsm.item.pc_visit_posts.get(phase)
            if b:
                fsm.pc_post(b)

    def _pc_whistle(self, src, entry):
        """the PC's dog whistle: Woody's `dogwhistle` (level_hunter's
        objects.xml, the `dog` actor's record — the whistle clip, time auto
        20: an ACTION step of 22 ticks, PCWoodySeconds), the remaster's
        DirectUse clip at its pace. The step's first update makes its noise 1
        located at its object, the pet (fcn.004729c0 at 0x477724 over the
        object's name): the pet's `wakeup` trigger in its room
        (generic/trigger.xml), the next tick's trigger pass delivering it
        (AlerterFSM.pc_noise_wake); the step's end posts its behaviour
        `whistle` to the pet (fcn.004728d0 at 0x4778e7, the update's branch
        for a started step: the tick its timer is done, time + 1 after the
        start), delivered the tick after that — the step's whole ticks from
        its start (AlerterFSM.pc_whistle_heard). E14: the whistle's sound
        (frame 5) at 253.85 s, the neighbour's noise icon at 255.27"""
        w = self.woody
        w.steps = []
        w.state = w.IDLE                       # Woody.Stop
        secs = src.pc_woody_secs.get(entry.get('type'))
        w.pc1_pose((getattr(src, 'pc_woody_next', None) or {}).get(entry.get('type')) or 'action')
        if src.direct_use and w.anim.has(src.direct_use):
            w.anim.clip_pace = {src.direct_use: secs}
            w.anim.time_scale = 1.0
            w.anim.play_single(src.direct_use)
        fsm = next((f for f in self.alerters.values() if f.item.name == src.pc_whistle_pet), None)
        if fsm is not None and secs:
            tick = 1.0 / pcprofile.TICKS_PER_SECOND
            self.call_later(tick, fsm.pc_noise_wake)
            self.call_later(secs, fsm.pc_whistle_heard)

    def _raise_alarm(self, src):
        """Item.RaiseAlarm (Item.cs:2201-2205) + Rottweiler.OnAlarmRaised
        (Rottweiler.cs:1036-1045): run to the alarm item and answer it, or
        park the alarm when passing a door or postponed."""
        alarm = self.level.items.get(src.alarm_item) if src.alarm_item else None
        if alarm is None:
            return
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        if rt is not None:
            # (the DonePassingToOtherZone term is Woody-only, Pawn.cs:319)
            if not rt.pawn.is_warping and not rt.is_alarm_postponed():
                rt.move_to_alarm(alarm)
            else:
                rt.pending_alarm = alarm         # PendingAlarm/PendingAlarmItem
        self.play_item_anim(alarm, alarm.alarm_animation)

    def _phone_behavior(self, item):
        """Item.PhoneBehavior (Item.cs:2429-2448), run from Woody's use tail
        (Woody.cs:428): a tricked CauseAlarmWhenTrickItem item re-raises the
        alarm or wakes the pet."""
        if not item.tricked or not item.cause_alarm_when_trick:
            return
        if item.cause_alarm:
            if item.last_alarm_time is None or \
                    self.time - item.last_alarm_time > item.cause_alarm_interval:
                if self.woody is not None:
                    self.woody.steps = []
                    self.woody.state = self.woody.IDLE     # Woody.Stop
                item.last_alarm_time = self.time
                self.call_later(item.action_duration,
                                lambda s=item: self._raise_alarm(s), owner=self.woody)
        elif item.wake_alerter_flag:
            for fsm in self.alerters.values():
                fsm.wake_up()

    def _kart_behavior(self, item):
        """Item.KartBehavior (Item.cs:2638-2644)"""
        olga = self.pawns.get('Olga')
        if item.name == 'PullKart' and item.tricked and olga is not None \
                and olga.anim.has('RickshawWaitManip'):
            olga.anim.play_single('RickshawWaitManip')

    def _fix_kart_behavior(self, item):
        """Item.FixKartBehavior (Item.cs:2646-2652)"""
        olga = self.pawns.get('Olga')
        if item.name == 'PullKart' and item.tricked and olga is not None \
                and olga.anim.has('RickshawWait'):
            olga.anim.play_single('RickshawWait')

    def _captain_door_behavior(self, item):
        """Item.CaptainDoorBehavior (Item.cs:2606-2623): the tricked door
        activates its two replacements and retargets every CaptainDoor
        action at ExtraItem"""
        if item.name != 'CaptainDoor' or not item.tricked:
            return
        item.clickable = False
        for pid in (item.captain_door_1, item.captain_door_2):
            d = self.level.door_by_pid(pid) if pid else None
            if d is None:
                continue
            # gameObject.SetActive(true) (cs:2614-2615): the DisableOnStart
            # pair (Door.cs:63-66) comes back — its collider answers the
            # raycast (Level._hit_at) and LinkNodes finds it between Zone03
            # and Zone05 again (Level.find_path), so the cabin opens for
            # Woody's click and the neighbour's retargeted action
            d.disabled = False
            if d.sprite is not None:
                # d.sprite is the door's AnimPlayer (World.__init__); the
                # drawn Sprite hangs under it, as the DisableOnStart hide
                # at load (above, `d.sprite.sprite.hidden = True`)
                d.sprite.sprite.hidden = False
        rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
        if rt is not None and item.extra_item:
            for a in rt.actions:
                a_it = self.level.items.get(a['item']) if a['item'] else None
                if a_it is not None and a_it.name == 'CaptainDoor':
                    a['item'] = item.extra_item

    def _throne_behavior_212(self, item):
        """Item.ThroneBehavior212 (Item.cs:2450-2469): the two thrones
        alternate their colliders and play the linked-tricked pose"""
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        if not (item.name in ('AztecThrone', 'AztecThrone2')
                and (self.level.objs.get(str(item.pid), {}).get('data', {})
                     .get('Throne212Behavior'))):
            return
        item.use_once = True
        if linked is not None:
            linked.use_once = True
            linked.clickable = True
        item.clickable = False
        if linked is not None and item.tricked and linked.tricked:
            if item.name == 'AztecThrone':
                self.play_item_anim(item, item.idle_linked_tricked)
            else:
                self.play_item_anim(linked, linked.idle_linked_tricked)

    def _fix_throne_behavior(self, item):
        """Item.FixThroneBehavior (Item.cs:2471-2492)"""
        if item.name not in ('AztecThrone', 'AztecThrone2'):
            return
        linked = self.level.items.get(item.linked_item_trick) \
            if item.linked_item_trick else None
        item.clickable = True
        item.use_once = False
        if linked is not None:
            linked.clickable = False
            linked.use_once = False
        if linked is not None and linked.tricked:
            item.idle = 'N2TrickItemExtra1'
            self.play_item_anim(item, item.idle)
        else:
            act = self.level.items.get(item.activate_item_trick) \
                if item.activate_item_trick else None
            if act is not None:
                act.tricked = False
                self.play_item_anim(act, act.idle)

    def _plant_carnivore_behavior(self, item):
        """Item.PlantCarnivoreBehavior (Item.cs:2541-2548)"""
        if item.name == 'PlantCarnivore':
            item.compound_required = 'IT2_Piranha'

    def _fifi_bone_behavior(self, item):
        """Item.FifiBoneBehavior (Item.cs:2762-2768): the held bone at the
        unprimed basket plays the beg pose"""
        used = self.inventory.used
        if item.name == 'DogBasket' and used is not None \
                and used.get('item') is not None \
                and used.get('type') == 'IT2_Bone' and not item.primed:
            p = self.players.get(id(item.sprite)) if item.sprite else None
            if p is not None and p.has('N2TrickItemExtra2'):
                p.play_directly('N2TrickItemExtra2')

    def rott_hear_alerter(self, fsm, triggered_by_woody):
        """the CoRoutineRottweilerHearAlerter target"""
        rott = self.pawns.get('Rottweiler')
        routine = next((r for r in self.routines if r.pawn is rott), None)
        if routine is not None:
            routine.hear_alerter(fsm.item, triggered_by_woody)

    def woody_see_alerter(self, item):
        """Woody.SeeAlerter -> PlayShortFearAnimation: velocity zeroed, stand,
        PauseMovement — the path survives, movement halts. When the blocking
        FearShort ends, Woody.OnBlockingAnimationEnded runs RestartMovement:
        the stored move goes inert and movement unblocks (Woody.cs:317-320,
        Pawn.StopMovement/ContinueMovement)."""
        w = self.woody
        if w is None:
            return
        # a use animation in flight postpones the flinch until it ends
        # (Woody.SeeAlerter, Woody.cs:1033-1044; released in Update, cs:232)
        if w.animations_in_progress:
            w.postponed_alerter = item
            return
        # `!Frozen && alerter.Zone == Zone` (Woody.cs:1040): Frozen is the
        # dexterity snap (DexterityComponent.cs:172) and FinishGame's freeze
        # (GameInfo.cs:364), which the port carries as game.ending
        if w.frozen or self.game.ending:
            return
        if w.zone is None or w.zone.pid != item.zone:
            return
        w.movement_paused = True
        left = item.x < w.sprite.x
        fear = 'FearLeftShort' if left else 'FearRightShort'

        def restart_movement():
            w.steps = []
            w._step = None
            w.state = w.IDLE
            w.movement_paused = False
            # OnBlockingAnimationEnded parks him in the fear loop until the
            # next click (Woody.cs:343-353)
            rep = 'FearLeftRepeat' if left else 'FearRightRepeat'
            if w.anim.has(rep):
                w.anim.play_looping(rep)
            else:
                st = w._stand_name()
                if st:
                    w.anim.play_looping(st)
        if w.anim.has(fear):
            # PlayShortFearAnimation is a PlaySingleAnimation (Woody.cs:1005)
            w.anim.play_sequence([fear], on_end=restart_movement,
                                 as_sequence=False)
        else:
            restart_movement()

    def on_pawn_zone_changed(self, pawn, old_zone_pid):
        """zone-crossing hooks: the alerter left behind calms down
        (Rottweiler.WarpThroughDoor), the new zone may raise alarms
        (Rottweiler.OnChangeZone). Returns True when the zone change took the
        pawn over, mirroring OnChangeZone's return."""
        self.crab_animations(pawn, pawn.zone.pid if pawn.zone else None,
                             old_zone_pid)
        # Pawn.ChangeZone: CrabAnimations, then ElephantAnimations (Pawn.cs:1528-1529)
        self.elephant_animations(pawn, pawn.zone.pid if pawn.zone else None)
        if pawn.role == 'Woody' and self.level_script is not None \
                and pawn.zone is not None:
            # the tutorial's zone signal (Pawn.cs:1592-1595)
            self.level_script.on_woody_zone_entered(pawn.zone.pid)
        if pawn.role != 'Rottweiler':
            return False
        for fsm in self.alerters.values():
            if fsm.item.zone == old_zone_pid:
                fsm.on_rottweiler_leave()
            elif fsm._pc() and pawn.zone is not None and fsm.item.zone == pawn.zone.pid:
                rt = next((r for r in self.routines if r.pawn is pawn), None)
                if fsm.item.pc_visit_posts and rt is not None and rt.item is not None \
                        and rt.item.go == fsm.item.go and rt.urgent_item is None:
                    # his visit to the pet: the class's case after the room's
                    # GoTo posts its behaviour (109's case 26, `wakeup`)
                    fsm.pc_post(fsm.item.pc_visit_posts.get('enter'))
                # the PC's pet whines whenever the neighbour is in its room
                # (not only at the alarm's end)
                fsm.on_rottweiler_enter()
        routine = next((r for r in self.routines if r.pawn is pawn), None)
        if routine is not None:
            return routine.on_zone_changed()
        return False

    def door_exit_catch(self):
        """Pawn.HasNeighborCaughtWoody / HasMotherCaughtWoody
        (Pawn.cs:366-388) — the door-exit and zone-crossing catch check.
        Unlike GameInfo's per-frame predicate it has NO sneaking escape and
        no Bed arm: sneaking past a blocking neighbour does not survive the
        frame a pass ends on."""
        woody = self.woody
        if woody is None or self.game.ending or self.game.got_caught:
            return False
        if pcprofile.is_pc() and pcprofile.s2_sight(woody.nfh2):
            # the PC has one catch, the level tick's watch predicate
            # (_pc_s2_sees): the crossing check reads it as well
            for role in ('Rottweiler', 'Mother'):
                p = self.pawns.get(role)
                if p is not None and self._pc_s2_sees(p) \
                        and not self._pc_catch_barred():
                    self._catch(p)
                    return True
            return False
        rott = self.pawns.get('Rottweiler')
        if rott is not None and woody.zone is not None \
                and rott.zone is not None \
                and woody.zone.pid == rott.zone.pid \
                and not woody.is_warping and not rott.is_warping \
                and not rott.ignore_woody and not woody.hiding \
                and not rott.anim.blocking and not rott.is_sleeping \
                and not woody.anim.blocking and not woody.done_passing \
                and not rott.passing_complex and not woody.passing_complex:
            self._catch(rott)
            return True
        mother = self.pawns.get('Mother')
        if mother is not None and woody.zone is not None \
                and mother.zone is not None \
                and woody.zone.pid == mother.zone.pid \
                and not woody.is_warping and not mother.is_warping \
                and not mother.ignore_woody and not woody.hiding \
                and not mother.anim.blocking and not mother.is_sleeping \
                and woody.at_zone_y() \
                and not woody.anim.blocking and not woody.done_passing \
                and not mother.done_passing \
                and not mother.passing_complex and not woody.passing_complex:
            self._catch(mother)
            return True
        return False

    def crab_animations(self, pawn, new_zone_pid, old_zone_pid):
        """Pawn.CrabAnimations (Pawn.cs:1560-1596), run on every zone change
        of Woody or the Rottweiler. The SearchItem crabs play INVERTED zone
        animations — entering their zone hides them (the LeaveZone strip),
        leaving un-hides and plays EnterZone (SearchItem.cs:275-293). NFH2
        adds a second TrickItem pass gated on !Primed."""
        if pawn.role not in ('Woody', 'Rottweiler'):
            return
        # SearchItem.PlayFullanimationZoneEnter / Leave (SearchItem.cs:
        # 275-293) go through SearchItem.PlayItemAnimation — no Animating
        # gate, an unconditional unhide, the Looping flag (cs:68-89) — not
        # the TrickItem twin (Animating is TrickItem-only, TrickItem.cs:54)
        for it in self._zone_items.get(new_zone_pid, ()):
            if it.kind == 'SearchItem' and it.enter_zone \
                    and not it.is_tricked(self.level.items):
                self.search_play(it, it.leave_zone)
        for it in self._zone_items.get(old_zone_pid, ()):
            if it.kind == 'SearchItem' and it.leave_zone and not it.tricked:
                if it.sprite is not None:
                    it.sprite.hidden = False       # AnimController.Hidden
                self.search_play(it, it.enter_zone)
        if self.woody is not None and self.woody.nfh2:
            for it in self._zone_items.get(old_zone_pid, ()):
                if it.kind in TRICK_KINDS and it.leave_zone and not it.primed:
                    self._play_zone_leave(it)         # Pawn.cs:1577-1583
            for it in self._zone_items.get(new_zone_pid, ()):
                if it.kind in TRICK_KINDS and it.enter_zone and not it.primed:
                    self._play_zone_enter(it)         # Pawn.cs:1584-1590

    def _play_zone_enter(self, it):
        """TrickItem.PlayZoneEnter (TrickItem.cs:1095-1101): gated on
        IsTricked(), through PlayItemAnimation (UseAnimationType keeps the
        strip's own Looping type — L110's BBQFullSmoke loops)"""
        if not it.is_tricked(self.level.items):
            self.play_item_anim(it, it.enter_zone)

    def _play_zone_leave(self, it):
        """TrickItem.PlayZoneLeave (TrickItem.cs:1103-1113): gated on the raw
        Tricked flag, unhides first, then PlayItemAnimation(LeaveZone)"""
        if not it.tricked:
            if it.sprite is not None:
                it.sprite.hidden = False           # AnimController.Hidden
            self.play_item_anim(it, it.leave_zone)

    def elephant_animations(self, pawn, new_zone_pid):
        """Pawn.ElephantAnimations (Pawn.cs:1536-1558), run on every
        ChangeZone: while Woody.ItemBehavior (L208's AngryElephant) is primed
        and Woody changes to a zone that is not the elephant's, the elephant
        plays its primed-then-idle pair (tricked or normal), its
        ObjectToPrimeWhenPrimed — the SafetyLine — locks again, and the
        ElephantBehaviorAux latch stops the repeat until the Mouse arm of
        CanWoodyUse re-arms it (Item.cs:1581)."""
        if pawn.role != 'Woody':
            return
        spec = self.level.pawns.get('Woody') or {}
        eb = self.level.items.get(spec.get('item_behavior')) \
            if spec.get('item_behavior') else None
        if eb is None or new_zone_pid == eb.zone or eb.elephant_behavior_aux:
            return
        if eb.name != 'AngryElephant' or not eb.primed:
            return
        eb.elephant_behavior_aux = True
        pair = ['N2TrickItemPrimedTricked', 'N2TrickItemIdleTricked'] \
            if eb.tricked else ['N2TrickItemPrimedNormal', 'N2TrickItemIdleNormal']
        p = self.players.get(id(eb.sprite)) if eb.sprite else None
        if p is not None:
            seq = [a for a in pair if p.has(a)]
            if seq:
                p.play_sequence(seq)
        tgt = self.level.items.get(eb.object_to_prime) \
            if eb.object_to_prime else None
        if tgt is not None:
            tgt.locked = True                      # Pawn.cs:1547, 1555

    def zone_reaction(self, zone_pid, which):
        """Zone.PlayItemsZoneEnter / PlayItemsZoneLeave (Zone.cs:64-79) —
        the TrickItem lists only; the SearchItem crabs ride CrabAnimations
        instead"""
        for it in self._zone_items.get(zone_pid, ()):
            if it.kind not in TRICK_KINDS:
                continue
            if which == 'enter':
                if it.enter_zone:
                    self._play_zone_enter(it)
            elif it.leave_zone:
                self._play_zone_leave(it)

    def player_for(self, sprite):
        """port plumbing: the AnimPlayer (AnimationControllerBase) of a
        sprite"""
        return self.players.get(id(sprite))

    # -- Woody using items -------------------------------------------------
    def call_later(self, delay, fn, owner=None):
        """MonoBehaviour.Invoke, as GameInfo.InvokeMethodForSetPrime uses it;
        `owner`: the pawn whose action the wait is part of — it stands while
        a scene has that pawn paused (_pc_freeze)"""
        self._delayed.append([delay, fn] if owner is None else [delay, fn, owner])

    def set_primed(self, item, primed):
        """Item.SetPrimed (Item.cs:1169-1243) + the TrickItem override that
        plays the primed idle (TrickItem.cs:996-1010, 483-491). PrimedOffset
        is zero throughout the shipped data; the WaterPuddle name-hack
        (Item.cs:1196-1200) is the sign flip below."""
        if item.dont_prime_while_tricked and item.tricked:
            return
        item.primed = primed
        # the WaterPuddle negates its DeltaLocation and FinalDeltaLocationNormal
        # outright and skips the delta arms (Item.cs:1196-1210)
        if item.name == 'WaterPuddle':
            item.dx = -item.dx
            item.dy = -item.dy
            item.final_normal = (-item.final_normal[0], -item.final_normal[1])
        elif item.delta_primed_x or item.delta_primed_y:
            sign = 1.0 if primed else -1.0
            item.dx += sign * item.delta_primed_x
            item.dy += sign * item.delta_primed_y
        if primed and item.primed_mouse_over:
            # the primed cursor swap (Item.cs:1215-1218)
            item.mouse_over_icon = 'Textures/GUI/cursor/' + item.primed_mouse_over
        if primed and item.primed_material and item.go is not None:
            # the material swap on the item's quad (Item.cs:1236-1239)
            q = self.level.quads_by_go.get(item.go)
            if q is not None:
                q['texture'] = item.primed_material
        if item.sprite is not None:
            if item.show_only_when_primed:
                item.sprite.hidden = not primed      # Item.cs:1219-1231
            if item.hide_when_primed:
                item.sprite.hidden = primed          # Item.cs:1232-1235
        if primed and item.kind in TRICK_KINDS:
            # TrickItem.SetPrimed (cs:996-1010): PrimedFuckedUp after a failed
            # fix, else PlayPrimedAnimation — both through PlayItemAnimation,
            # so a NONE pose hides a HideWhenNotAnimating item (L113's
            # FuseBox drops its FusePlaced strip while primed)
            if item.fucked_up:
                self.play_item_anim(item, item.primed_fucked_up)
            else:
                self._play_primed_animation(item)

    def woody_prime(self, item, at=None):
        """Item.WoodyPrime (Item.cs:1246-1300): transform the held inventory
        to PrimedInventoryType, prime, consume it when asked, chain to
        ObjectToPrimeWhenPrimed, and play the prime animation on Woody. The
        IceBucket branch is a name-hack, not ported. `at`: the item clicked,
        where the one primed is the held inventory's source (its PC action:
        PCWoodySeconds by the type held)."""
        used = self.inventory.used
        typ0 = used['type'] if used is not None else None
        if item.primed_inventory_type and item.primed_inventory_type != 'IT_NONE' \
                and used is not None:
            used['type'] = item.primed_inventory_type   # UsedInventory.ChangeType
        self.set_primed(item, True)
        # the mesh and collider drops right after the prime
        # (Item.cs:1253-1261): the tatter disappears and stops taking clicks
        if item.disable_mesh and item.primed:
            item.disable_mesh = False
            if item.sprite is not None:
                item.sprite.hidden = True
        if item.disable_collider_when_primed:
            item.clickable = False
        if item.remove_inv_after_priming and used is not None:
            self.inventory.remove(used['type'])
        other = self.level.items.get(item.object_to_prime) \
            if item.object_to_prime else None
        if other is not None:
            self.woody_prime(other)
            if item.unlock_object_to_prime:
                other.locked = False
            if other.name == 'IceBucket':
                # the IceBucket re-arms for a second round with the bucket
                # and writes its own target off (Item.cs:1274-1281)
                tgt = self.level.items.get(other.object_to_prime) \
                    if other.object_to_prime else None
                other.primed = False
                other.require_priming = True
                other.primed_inventory_type = 'IT2_Bucket'
                if tgt is not None:
                    tgt.fucked_up = True
                other.object_to_prime = None
                if used is not None:
                    self.inventory.remove(used['type'])
        seq = [a for a in item.woody_prime_anim if self.woody.anim.has(a)]
        if seq:
            # ReturnWoodyToStand is the sequence-end delegate; the stand hook
            # in AnimPlayer covers it
            src = at if at is not None else item
            pcw = getattr(src, 'pc_woody_secs', None) \
                if pcprofile.is_pc() and pcprofile.rule('durations') and self._pc1_queues_click() else None
            secs = pcw.get(typ0) if pcw and typ0 else None
            if secs:
                # the PC's combination and what follows it by itself — the
                # opened container's `open` and `take` (PCWoodySeconds by the
                # inventory held: 111's shovel on the flower, 48 ticks) —
                # the remaster's prime clips at the pace that lasts them. A
                # sequence on Woody's controller ends twice, its last element
                # standing one more period (AnimPlayer._stop_single): that
                # period is the action's too
                wa = self.woody.anim
                mobile = wa.sequence_seconds(seq)
                last = wa.sprite.anims[wa.by_name[seq[-1]]]
                total = mobile + (1.0 / (last.fps or 10.0) if wa.double_end else 0.0)
                if mobile > 0.0:
                    wa.time_scale = 1.0
                    wa.clip_pace = {nm: secs * wa.sequence_seconds([nm]) / total for nm in seq}
                self.woody.pc_acting = set(seq)
                pose = (getattr(src, 'pc_woody_next', None) or {}).get(typ0) or 'action'
                self.woody.pc1_pose(pose)
                if at is None:
                    # (the item clicked is the one primed and its use goes on
                    # in this click — 108's first aid, Item.cs:1407-1413:
                    # that use's clips are the action's, _woody_try_use)
                    self.woody._pc_unlock = (item, secs, pose, pcprofile.FRAME)

                def primed():
                    self.woody.anim.clip_pace = None
                    self.woody.pc_acting = None
                self.woody.anim.play_sequence(seq, on_end=primed)
            else:
                self.woody.anim.play_sequence(seq)

    def _add_inventory_to_object(self, item, object_type, entry):
        """Item.AddInventoryToObject (Item.cs:1791-1810): a one-entry refill
        of an emptied SearchItem — case 1 fills the held inventory's source
        item's InventoryToAdd (cs:1795-1801: L208's Mouse points at itself,
        so the emptied Mouse gets its rat back), case 2 this item's own
        (cs:1802-1808); only an empty stock (InventoryItems == null) is
        refilled. The `invItems` parameter of the original is unused."""
        used = self.inventory.used
        if object_type == 1:
            src = self.level.items.get(used.get('item')) \
                if used is not None and used.get('item') else None
            target = self.level.items.get(src.inventory_to_add) \
                if src is not None and src.inventory_to_add else None
        elif object_type == 2:
            target = self.level.items.get(item.inventory_to_add) \
                if item.inventory_to_add else None
        else:
            target = None
        if target is not None and not target.inventory_items:
            target.inventory_items = [dict(entry)]

    def woody_use(self, item):
        """Click on an item: walk to it, then the Woody.TryUseItem chain.
        The click gate is Woody.Frozen (Woody.cs:637) — FinishGame's freeze,
        not GameEnding: the 2.5 s win wait keeps item clicks live."""
        if self.woody is None or self.woody.frozen:
            return False
        self.woody.start_move_flags()
        return self.woody.goto_item(item,
                                    on_arrive=lambda: self._woody_try_use(item))

    def _wont_go(self):
        """Woody.PlayWontGoAnimation (Woody.cs:872-884): the held
        inventory's WrongZoneTooltip speaks at Woody — only while
        WrongZoneDescritionTooltip is up, which GetMoveDestination raises
        for the floor-item refusal alone (Pawn.cs:615) and a non-empty
        bubble consumes (Woody.cs:878-882); the door refusal (Pawn.cs:
        633-638) is a bare NoNo — then the NoNo"""
        woody = self.woody
        used = self.inventory.used
        wz = (used or {}).get('wrong_zone')
        if woody.wrong_zone_tooltip and wz and self.hud is not None:
            self.hud.show_item_tooltip(wz, woody.sprite.x, woody.sprite.y,
                                       False)
            woody.wrong_zone_tooltip = False
        if woody.anim.has('NoNo'):
            woody.anim.play_single('NoNo')

    def woody_click(self, wx, wy, item, door):
        """One world click — the Woody.ProcessMoveInput chain:
        GetMoveDestination (Pawn.cs:556-714) with Woody.CheckTargetItem /
        ShouldGoToItem (Woody.cs:848-870) and ShouldAbortMove
        (Woody.cs:782-810); a refused click clears the used inventory and
        keeps the old route (StartMoveToLocation's else, Woody.cs:736-741).
        Returns True when the click was handled."""
        woody = self.woody
        inv = self.inventory
        self._last_input_time = self.time    # FindInput's input stamp
        if woody.pc_frozen:
            # a click while a scene has him paused: the PC's message loop
            # still takes it — its job is pushed onto his queue, which runs
            # nothing until the scene's end (fcn.100492a8) — so the click
            # waits, the latest one, with the inventory it was made with
            self._pc_frozen_click = (inv.used, (wx, wy, item, door))
            if os.environ.get('NFH_TC_LOG'):
                print('TC t=%.2f click held: %s %s' % (self.time, getattr(item, 'name', None) or getattr(door, 'name', None),
                                                       (inv.used or {}).get('type')), flush=True)
            return True
        # GetMoveDestination's head (Pawn.cs:593-595): DoorClicked drops,
        # ItemAux takes the raw collider hit — a Door is an Item too
        # (Helpers.GetItemFromCollider, Helpers.cs:138-141), which is what
        # arms FlagAux from a walk-up door in Woody's zone (Pawn.cs:314-317)
        woody.door_clicked = None
        woody.item_aux = item if item is not None else door
        # CheckTargetItem: a floor item clicked bare-handed walks its zone
        if item is not None and item.is_floor and inv.used is None:
            item = None
        # Woody.ShouldAbortMove's WasHiding arm (Woody.cs:798-808): the
        # first click after leaving a hiding spot re-targets that same item
        # as a plain walk to its TargetLocation instead of hiding again
        if woody.was_hiding:
            woody.was_hiding = False
            if item is not None and item is woody.last_hiding_item:
                woody.last_hiding_item = None
                if self.hud is not None:
                    self.hud.colored_tooltip = False    # ClearTooltip
                dest = self.level.zone_by_pid(item.zone)
                if dest is not None:
                    woody.start_move_flags()
                    woody._capture_click(dest)
                    woody._route(dest, {'kind': 'point',
                                        'x': item.target_x}, None)
                return True
        if item is not None:
            # ShouldGoToItem: a floor item with the wrong inventory in hand
            if item.is_floor and inv.used is not None \
                    and inv.used['type'] != item.required_inventory:
                woody.wrong_zone_tooltip = True     # Pawn.cs:615
                self._wont_go()          # Pawn.cs:615-618
                self._move_refused()
                return True
            if item.is_floor and pcprofile.is_pc() and not pcprofile.SEASON2:
                # the PC lays a floor trick where Woody stands: he walks to
                # the clicked point of the room's floor and `laydown` there
                # (Item.pc_drop_x, applied at _woody_trick_done)
                z = self.level.zone_by_pid(item.zone)
                lo, hi = (z.play_left, z.play_right) if z is not None else (wx, wx)
                item.pc_drop_x = min(max(wx, lo), hi)
            self.woody_use(item)
            return True
        if door is not None:
            woody.door_clicked = door    # Pawn.cs:624-627, before the gates
            # a locked Transition swallows the click (Pawn.cs:628-632)
            if door.is_transition and door.locked:
                self._move_refused()
                return True
            # a held item-sourced inventory (or the knife) refuses the door
            # (Pawn.cs:633-638)
            if inv.used is not None and (inv.used.get('item') is not None
                                         or inv.used['type'] == 'IT2_Knife'):
                self._wont_go()
                self._move_refused()
                return True
            woody_zone = woody.zone.pid if woody.zone else None
            if not door.locked and door.zone == woody_zone:
                # own-zone door: cross it and stop past the exit — the far
                # target's last step is cut (StopAtExitDoor, Pawn.cs:654-657;
                # BuildPathToDoor, Pawn.cs). NFH2 walks the full path.
                other = self.level.door_by_pid(door.link_to)
                if other is None:
                    return True
                # Clicking the door he is standing on — the one he just came
                # through — passes it at once, skipping the walk and the
                # repeated climb: ShouldExitDoorNow + UseDoorAtOnce ride the
                # path build (Woody.cs:777-780, Pawn.cs:744-780) inside
                # Pawn._route, for this click and for any other whose route
                # starts back through that door. InitializePath replaces
                # MovePath (Pawn.cs:480-498): the pending final item use of
                # the previous route dies with the new on_arrive=None —
                # keeping it made a wardrobe click, overridden by a door
                # click, fire its hide+SetWoodyXOnUse teleport at the end of
                # the door pass, across half the level.
                woody.start_move_flags()
                dest = self.level.zone_by_pid(other.zone)
                if dest is None:
                    return True
                woody._capture_click(dest)
                if woody.nfh2:
                    woody._route(dest, {'kind': 'point',
                                        'x': other.x + other.dx}, None)
                else:
                    woody._route(dest, [], None)
                return True
            if door.locked and door.zone == woody_zone:
                # used like an item: Door.CanWoodyUse refuses with a
                # Stand_Down loop, the door's description and a tooltip
                # clear (Pawn.cs:688-690, Door.cs:230-240)
                if woody.anim.has('Stand_Down'):
                    woody.anim.play_looping('Stand_Down')
                if self.hud is not None:
                    if door.description_string:
                        self.hud.show_item_tooltip(door.description_string,
                                                   door.x, door.y, False)
                    self.hud.colored_tooltip = False   # Woody.ClearTooltip
                return True
            # any far-zone door (locked or not): walk to the door itself
            woody.start_move_flags()
            dest = self.level.zone_by_pid(door.zone)
            if dest is None:
                return True
            woody._capture_click(dest)
            woody._route(dest, {'kind': 'point', 'x': door.x + door.dx},
                         None)
            return True
        # the bare-zone walk; a held inventory makes the miss an abort:
        # SetUsedInventory(null), ClearTooltip, and the old route continues
        # (Woody.ShouldAbortMove, Woody.cs:786-792; StartMoveToLocation's
        # else, Woody.cs:736-741)
        if inv.used is not None:
            inv.used = None
            if self.hud is not None:
                self.hud.colored_tooltip = False
            return True
        woody.start_move_flags()
        if not woody.goto(wx, wy):
            self._move_refused()
            return False
        return True

    def _move_refused(self):
        """StartMoveToLocation's else (Woody.cs:736-741): when MoveToLocation
        comes back false — no zone under the click, a WrongZone or door
        refusal of GetMoveDestination, a locked Transition — the latched
        tooltip and the used inventory drop and the old route stays
        (LoadMoveState); the port's steps are simply left alone"""
        self.inventory.used = None
        if self.hud is not None:
            self.hud.colored_tooltip = False

    def _can_woody_use(self, item):
        """Item.CanWoodyUse, the always-live gates (Item.cs:1671-1704), behind
        the subclass overrides that run first: GroundItem / InspectItem
        (GroundItem.cs:3-8, InspectItem.cs:5-22) and TrickItem.CanWoodyUse's
        compound / away / bed arms (TrickItem.cs:507-543)."""
        inv = self.inventory
        # Drawing.CanWoodyUse (Drawing.cs:81-88) is the outermost override: a
        # hidden drawing refuses before anything else runs — before the
        # TrickItem arms and before the base gate's CheckDescriptionTooltip,
        # so the EmptyDrawingString override (cs:90-100) is unreachable from
        # a click and no bubble shows
        if item.kind == 'Drawing' and item.sprite is not None \
                and item.sprite.hidden:
            return False
        if item.kind in ('GroundItem', 'InspectItem'):
            # GroundItem.CanWoodyUse / InspectItem.CanWoodyUse replace the
            # whole gate: stand, the description bubble (InspectItem's primed
            # variant once ItemThatChangesTooltip.GotTricked), refuse — no
            # use, no trick, no laugh (the 107 SlipperyGround strips, L110's
            # CarnivorPlant)
            name = self.woody._stand_name()
            if name:
                self.woody.anim.play_looping(name)   # SwitchToStandAnimation
            key = item.description_string
            if item.kind == 'InspectItem' and item.item_that_changes_tooltip:
                changer = self.level.items.get(item.item_that_changes_tooltip)
                if changer is not None and changer.got_tricked:
                    key = item.description_primed    # InspectItem.cs:13-20
            self.show_item_tooltip(item, key)
            return False
        if item.kind in TRICK_KINDS:
            # TrickItem.CanWoodyUse (TrickItem.cs:507-543) precedes the base
            # gates and their description bubble
            if item.compound and inv.used is not None and \
                    inv.used['type'] == item.compound_required:
                if item.name != 'Rake' or item.tricked:
                    # the compound trick applies immediately (cs:511-529);
                    # a DontGetAngry item drops that and becomes single-shot
                    item.compound_tricked = True
                    if item.dont_get_angry:            # cs:514-518
                        item.dont_get_angry = False
                        item.use_once = True
                    if item.animation and self.woody.anim.has(item.animation):
                        self.woody.anim.play_single(item.animation)
                    inv.remove(item.compound_required)
                    self.play_item_anim(item, item.compound_double_anim
                                        if item.tricked
                                        else item.compound_tricked_anim)
                    return None                # handled; no ordinary use follows
                # the untricked Rake refuses its compound with the HideString
                # bubble and falls through to the base gates (cs:531)
                self.show_item_tooltip(item, item.hide_string_key)
            if item.use_at_other_place and not item.at_home:
                return False                       # cs:533-536
            if item.is_bed and item.is_rottweiler_sleeping:
                # cs:537-541: the slept-in bed refuses before the base gates —
                # so before CheckDescriptionTooltip: no bubble
                self._woody_cant_use()
                return False
        # the description bubble runs first in the base gate (Item.cs:1378)
        self.check_description_tooltip(item)
        # DoubleRequiredItemsBehavior (Item.cs:1734-1758): holding the second
        # required inventory swaps the whole tricked identity — the required
        # type, the tricked use set, the tricked idle and the paid flag
        required = item.required_inventory
        if item.second_required and item.second_required != 'IT_NONE' and \
                inv.used is not None and inv.used['type'] == item.second_required:
            item.second_required, required = required, item.second_required
            item.required_inventory = required
            item.use_tricked_anim['Rottweiler'], item.rott_use_second_tricked = \
                item.rott_use_second_tricked, \
                item.use_tricked_anim.get('Rottweiler') or []
            item.idle_tricked, item.second_idle_tricked = \
                item.second_idle_tricked, item.idle_tricked
            item.already_tricked, item.second_already_tricked = \
                item.second_already_tricked, item.already_tricked
            self._pc_swap_second_tricked(item)
        # the Mouse/AngryElephant/ArmsBowl/Snake primed toggles at the head
        # (Item.cs:1385-1410) — the held mouse arms by target and type
        if held_pre := (self.level.items.get(inv.used.get('item'))
                        if inv.used is not None and inv.used.get('item')
                        else None):
            if held_pre.name == 'Mouse':
                t = inv.used['type']
                if item.name == 'AngryElephant':
                    held_pre.primed = (t == 'IT2_Snake')
                elif item.name == 'ArmsBowl' and t == 'IT2_Snake':
                    held_pre.primed = True
                elif item.name == 'Snake' and t == 'IT2_Rat' \
                        and self.snake_aux_208:
                    held_pre.primed = True
        # CowBehavior (Item.cs:1760-1780): flowers at the cow become a
        # priming item and the cow primes at once
        if item.name == 'Cow' and inv.used is not None \
                and inv.used['type'] == 'IT2_Flowers':
            fl = self.level.items.get(item.cow_flowers) \
                if item.cow_flowers else None
            if fl is not None:
                inv.used['item'] = fl.pid
                fl.primed_inventory_type = 'IT_NONE'
                fl.primed = False
                fl.require_priming = True
            item.prime_other = item.primed_tricked if item.tricked \
                else item.primed_normal
            self.set_primed(item, True)
            self.inventory.remove(inv.used['type'])
            # CowBehavior returns void — the gate flow continues bare-handed
        # Item.cs:1384-1390 (CanWoodyUse head): clicking the marbles makes the
        # next urgent resume advance instead of skipping (MarblesNextAction)
        if item.name == 'GroundMarbles':
            rt = next((r for r in self.routines if r.role == 'Rottweiler'), None)
            if rt is not None:
                rt.marbles_next = True
        # Item.cs:1515-1518: taken PigKeys answer with WhatsUp
        if item.item_removed and item.name == 'PigKeys':
            if self.woody.anim.has('WhatsUp'):
                self.woody.anim.play_single('WhatsUp')
            return False
        # Item.cs:1407-1413 (CanWoodyUse head): the FirstAid + key name-hack
        # — the only way Level108's locked kit opens. The key must come from
        # a source item, and the kit teleports to FirstAidPos — internal
        # initializers (-5.98, -2.544), Item.cs:640-646 — where the shipped
        # L108 transform already sits, so the assignment is a no-op there.
        if item.name == 'FirstAid' and inv.used is not None \
                and inv.used.get('item') is not None \
                and inv.used['type'] == 'IT_Key':
            item.x, item.y = -5.98, -2.544
            if item.sprite is not None:
                item.sprite.x, item.sprite.y = -5.98, -2.544
            item.locked = False
            self.woody_prime(item)
            return True
        # TakeItemMultipleTimes' already-have gate (Item.cs:1415-1420):
        # bare-handed at a repeatable source while already holding its
        # inventory refuses with the MultipleItemsString bubble
        if item.take_multiple and inv.used is None and item.inventory_items \
                and inv.has(item.inventory_items[0].get('type')):
            self._woody_cant_use()
            self.show_item_tooltip(item, item.multiple_items_string)
            return False
        # the Flowers pick with the knife (Item.cs:1421-1426): the held
        # knife becomes the flowers (WoodyPrime's ChangeType through
        # PrimedInventoryType) and a fresh knife entry lands back in the
        # inventory (AddItemToInventory)
        if item.name == 'Flowers' and item.pick_up_without_go \
                and inv.used is not None \
                and inv.used['type'] == item.required_inventory \
                and item.kind != 'TrickItem':
            item.primed_inventory_type = 'IT2_Flowers'
            self.woody_prime(item)
            inv.add([{'type': 'IT2_Knife', 'use_count': 0,
                      'name': 'PENKNIFE2_NAME', 'desc': 'PENKNIFE2_DESC',
                      'wrong_zone': '', 'long': False}])
        # DoNothingWhileBeeingUsed (Item.cs:1429-1437) reads Item.IsUsing —
        # raised at the RequireUnprime use leg and cleared only at the unprime
        # leg (Item.cs:1076, 1080; FixAll, TrickItem.cs:435) — so the refusal
        # spans the whole use->unprime stretch, neighbour present or not
        # (L114's gramophone); a nail adds its bubble
        if item.do_nothing_while_used and item.is_using:
            if inv.used is not None and inv.used['type'] == 'IT_Nail':
                self.show_item_tooltip(item, item.not_primed_tooltip)
            self._woody_cant_use()
            return False
        held_src = self.level.items.get(inv.used.get('item')) \
            if inv.used is not None and inv.used.get('item') else None
        # the dexterity minigame gate (Item.cs:1438-1507); the cs:1510 check
        # is the else of its chain
        dex = self._dexterity_gate(item, inv)
        if dex == 'armed':
            return False
        if dex == 'done':
            # the two dexterity arms end without a return (Item.cs:1462-1474,
            # 1495-1507) and the refusal cluster is their `else` — a
            # finished minigame skips straight to the tail
            return self._can_woody_use_tail(item)
        if dex is None:
            # Item.cs:1510: holding anything at a plain (non-TrickItem) item
            # that needs no priming is a flat no
            if inv.used is not None and item.kind not in TRICK_KINDS \
                    and not item.require_priming:
                self._woody_cant_use()
                return False
        # Item.cs:1520-1535: a neighbour-primed item refuses Woody until the
        # neighbour has primed it
        if item.require_priming and not item.primed and item.rott_toggles_prime:
            if inv.used is not None:
                self._woody_cant_use()
                item.wrong_trick = True
            elif item.force_whatsup_not_primed and self.woody.anim.has('WhatsUp'):
                self.woody.anim.play_single('WhatsUp')
            return False
        # Item.cs:1537-1613: the held inventory's source item wants priming —
        # clicking its PrimingItem primes it, anything else refuses (the
        # DoublePrimingItem name-hacks are not ported); the OnlyWhenTricked
        # variant fires only on a tricked target
        if held_src is not None and held_src.require_priming \
                and not held_src.primed:
            live = (not held_src.require_priming_only_tricked) or item.tricked
            if live:
                # the LionStatue accepts its priming inventory only once
                # tricked (Item.cs:1544-1553: the untricked statue raises
                # TrickedItem, which blocks the prime and falls to the no)
                blocked = item.name == 'LionStatue' and not item.tricked
                if held_src.priming_item == item.pid and not blocked:
                    if item.name == 'LionStatue' and item.tricked:
                        self.set_primed(item, True)      # Item.cs:1550-1552
                    if item.name == 'Snake':
                        # the snake round of the L208 chain (Item.cs:1554-1560):
                        # SnakeAux208, the snake primes, the held rat becomes
                        # the snake, and the emptied Mouse gets a fresh rat
                        # (AddInventoryToObject, cs:1559)
                        self.snake_aux_208 = True
                        self.set_primed(item, True)
                        inv.used['type'] = 'IT2_Snake'
                        self._add_inventory_to_object(item, 1, _RAT_ENTRY_208)
                    self.woody_prime(held_src, at=item)
                    p = self.players.get(id(item.sprite)) if item.sprite else None
                    if p is not None and item.prime_other \
                            and p.has(item.prime_other):
                        p.play_single(item.prime_other)  # PlayAnimationDirectly
                elif held_src.double_priming_item:
                    # DoublePrimingItem (Item.cs:1573-1589): the mouse's
                    # second target is the elephant, which primes and eats it
                    if held_src.priming_item != item.pid \
                            and item.name != 'AngryElephant':
                        self._woody_cant_use()
                    elif held_src.name == 'Mouse' \
                            and item.name == 'AngryElephant':
                        # Item.cs:1581 re-arms Pawn.ElephantAnimations;
                        # cs:1582 refills the emptied Mouse with a rat
                        item.elephant_behavior_aux = False
                        self._add_inventory_to_object(item, 1, _RAT_ENTRY_208)
                        self.woody_prime(item)
                        if item.prime_other:
                            seq = [x for x in item.woody_prime_anim
                                   if self.woody.anim.has(x)]
                            if seq:
                                self.woody.anim.play_sequence(seq)
                            if inv.used is not None:
                                self.inventory.remove(inv.used['type'])
                else:
                    self._woody_cant_use()
                    if not held_src.require_priming_only_tricked:
                        item.wrong_trick = True          # Item.cs:1595
                return False
        # Item.cs:1615-1641: this item wants priming and Woody holds something
        fell_through = False
        if item.require_priming and not item.primed and inv.used is not None:
            if item.prime_with_inventory and item.prime_with_inventory != 'IT_NONE':
                if inv.used['type'] == item.prime_with_inventory:
                    self.woody_prime(item)
                    self.inventory.remove(item.prime_with_inventory)
                else:
                    self._woody_cant_use()
                return False
            if item.priming_item is None:
                self._woody_cant_use()               # Item.cs:1638
                return False
            # a designated PrimingItem elsewhere: the block ends without a
            # return, and the gate cluster below sits in its else — skipped
            fell_through = True
        elif item.require_priming and not item.primed and inv.used is None \
                and item.name == 'ElectricTrapTatter':
            # Item.cs:1643-1651: the tatter primes bare-handed, and the
            # else-cluster is skipped
            self.woody_prime(item)
            fell_through = True
        if not fell_through:
            # Item.cs:1654-1669: a spent UseOnce item; Iron alone skips the
            # WrongTrick mark (cs:1665)
            if item.use_once and item.used:
                if not (item.tricked ^ item.got_tricked):
                    self._woody_cant_use()
                else:
                    # cs:1660-1663: the bubble plus a plain stand instead
                    self.show_item_tooltip(item)
                    name = self.woody._stand_name()
                    if name:
                        self.woody.anim.play_looping(name)
                if item.name != 'Iron':
                    item.wrong_trick = True
                return False
            # Item.cs:1671-1688; an unprimed held source never counts as the
            # required inventory
            if required and required != 'IT_NONE':
                unprimed_held = held_src is not None \
                    and held_src.require_priming and not held_src.primed
                if ((not inv.is_using(required)) or unprimed_held) \
                        and not item.grab_directly:
                    if inv.used is not None:
                        self._woody_cant_use()
                        item.wrong_trick = True
                    return False
            elif inv.used is not None:
                self._woody_cant_use()     # holding something at a bare item
                return False
            if item.locked:
                # Item.cs:1694-1700: the locked refusal speaks (the
                # TutorialDrawers stand variant has no data in either season)
                self._woody_cant_use()
                self.show_item_tooltip(item)
                return False
        return self._can_woody_use_tail(item)

    def _can_woody_use_tail(self, item):
        """CanWoodyUse's tail past the refusal cluster (Item.cs:1704-1730):
        the mouse-over swap and the ValveMain name-hack, then true. The
        cluster (cs:1510-1700) is the `else` of the dexterity chain, so a
        finished dexterity (cs:1462-1474 / 1495-1507) lands here directly."""
        # the ValveMain name-hack (Item.cs:1714-1726): Woody's click toggles
        # the main valve — opening arms Tricked AND GotTricked at once, which
        # is what starts Level113's sink spraying immediately
        if item.name == 'ValveMain':
            if item.main_valve_open:
                item.main_valve_open = False
                item.tricked = False
                item.got_tricked = False
            else:
                item.tricked = True
                item.got_tricked = True
                item.main_valve_open = True
                self.set_primed(item, False)
        return True

    def _dexterity_gate(self, item, inv):
        """Item.CanWoodyUse's dexterity chain (Item.cs:1438-1507): the first
        pass arms the minigame and blocks the use; after DexterityDone the
        pass falls through as done, unlocking and consuming the unlocker."""
        woody = self.woody
        used = inv.used
        unlocker_held = used is not None \
            and used['type'] == item.dexterity_unlocker
        no_req = item.dexterity_unlocker in (None, '', 'IT_NONE')
        search_branch = (
            item.dexterity
            and (unlocker_held or no_req or woody.in_dexterity)
            and not item.dexterity_trick_item
            and item.kind == 'SearchItem' and item.inventory_items
            and (not inv.has(item.inventory_items[0].get('type'))
                 or item.name == 'WhipStonePlate'))
        trick_branch = (
            not search_branch and item.dexterity
            and (unlocker_held or no_req)
            and item.dexterity_trick_item and not item.tricked)
        if not search_branch and not trick_branch:
            return None
        if not woody.in_dexterity:
            self._dex_inv_used = used              # InvUsed
            woody.in_dexterity = True
        if pcprofile.is_pc() and not woody.dexterity_done \
                and not item.pc_minigame_ticks:
            # a dexterity item with no PC game object (the overlays' PCMinigame
            # Ticks, tools/pcref/pc_minigames.py): the first click wins it
            # outright, with WinDexterity's side effects (the search item's
            # ActivateTrickIfSearch coin, the DexterityOtherAnimation)
            ds = self.dex_states.get(item.dexterity_alert) \
                if item.dexterity_alert else None
            if ds is not None:
                ds._win()
            else:
                woody.dexterity_done = True
        if not woody.dexterity_done:
            def arm():
                if search_branch and item.hide_in_dexterity:
                    self.set_object_hidden(item, True)
                if not item.play_dexterity_seq:
                    if item.dexterity_animation \
                            and woody.anim.has(item.dexterity_animation):
                        woody.anim.play_looping(item.dexterity_animation)
                else:
                    seq = [x for x in item.dexterity_sequence
                           if woody.anim.has(x)]
                    if seq:
                        woody.anim.play_sequence(seq)
                ds = self.dex_states.get(item.dexterity_alert) \
                    if item.dexterity_alert else None
                if ds is not None:
                    ds.start()
            if pcprofile.is_pc() and item.pc_minigame_ticks:
                # the PC's handler builds the game's action — and the game
                # with it — in the tick after his walk's last move, whose
                # last frame this is (201's toolbox on the original: the
                # last move in 1206, `hairpin` built in 1207, the director's
                # poll of the game passing in 1208)
                woody.input_locked = True
                woody._pc_dex_arming = True

                def armed():
                    woody._pc_dex_arming = False
                    woody.input_locked = False
                    arm()
                self.call_later(0.0, armed)
            else:
                arm()
            return 'armed'
        woody.in_dexterity = False
        woody.dexterity_aux = False        # the retry one-shot re-arms (cs:1463, 1496)
        woody.dexterity_done = False
        item.locked = False
        if item.take_item_count == 1:
            item.dexterity = False
        if not no_req and not item.dexterity_keep_item \
                and not item.dexterity_keep_use_item \
                and self._dex_inv_used is not None:
            inv.remove(self._dex_inv_used['type'])
        return 'done'

    def hide_during_woody_anim(self, item, layer=True):
        """Item.InternalUse's HideDuringWoodyAnim block (Item.cs:1929-1938):
        PawnToChangeLayerDuringHide moves to LayerDepth until Woody's next
        blocking end (OriginalLayer, Woody.cs:304-307), and the item's active
        object hides until his next single ends (ShowAfterFinishAnimation,
        cs:381-385). HideItem.Leave repeats the pair without the layer swap
        (HideItem.cs:66-70) — layer=False."""
        if layer:
            from scene import GUI_DEPTH
            p = self.pawn_by_pid(item.pawn_to_change_layer_during_hide) \
                if item.pawn_to_change_layer_during_hide else None
            if p is not None and item.layer_depth in GUI_DEPTH:
                self._woody_layer_restore.append((p, p.sprite.depth))
                p.sprite.depth = GUI_DEPTH[item.layer_depth]
        self._woody_show_after.append(item)
        self.set_active_object_hidden(item, True)

    def _woody_single_ended(self, name):
        """Woody.OnSingleAnimationEnded's ItemToShowAfterAnim restore
        (Woody.cs:381-385) plus the layer restore of
        OnBlockingAnimationEnded (Woody.cs:304-307)"""
        # NFH2Path: the Entrance greeting's end unlocks the input
        # (Woody.cs:372-375) — StartGame locked it (IntroAnimation.cs:302)
        if self.woody is not None and self.woody.nfh2 \
                and name == self.woody.hello_animation_nfh2:
            self.woody.input_locked = False
            if isinstance(self.woody.anim.time_scale, pcprofile.Paced):
                self.woody.anim.time_scale = 1.0      # (the PC's `start` pace, spawn_woody's)
        # the use chain's tail drops AnimationsInProgress (Woody.cs:376-380)
        if name in ('TrickLaugh', 'WhatsUp', 'TakeInventory') \
                and self.woody is not None:
            self.woody.animations_in_progress = False
        for it in self._woody_show_after:
            self.set_active_object_hidden(it, False)
        self._woody_show_after = []
        for pawn, depth in self._woody_layer_restore:
            pawn.sprite.depth = depth
        self._woody_layer_restore = []

    def _woody_cant_use(self):
        """Woody.PlayCantUseAnimation"""
        if self.woody.anim.has('NoNo'):
            self.woody.anim.play_single('NoNo')

    def show_item_tooltip(self, item, key=None):
        """Item.ShowItemTooltip (Item.cs:1844-1853): non-empty text opens
        the HUD's description bubble at the item plus its
        DeltaDescriptionLocation; key=None asks GetDescriptionString"""
        if self.hud is None:
            return
        if key is None:
            key = self.hud.get_description_string(item)
        if not key:
            return
        self.hud.show_item_tooltip(key, item.x + item.delta_desc[0],
                                   item.y + item.delta_desc[1],
                                   item.long_description)

    def check_description_tooltip(self, item):
        """Item.CheckDescriptionTooltip (Item.cs:1812-1830) at the head of
        CanWoodyUse (Item.cs:1378), with the TrickItem bed override
        (TrickItem.cs:545-556) and Drawing's empty-wall override
        (Drawing.cs:90-100). Both override arms are unreachable from a
        click: TrickItem.CanWoodyUse returns for a slept-in bed and
        Drawing.CanWoodyUse for a hidden drawing before base.CanWoodyUse
        gets here (TrickItem.cs:537-542, Drawing.cs:81-88), and nothing
        else calls CheckDescriptionTooltip."""
        inv = self.inventory
        if item.kind in TRICK_KINDS and item.is_bed \
                and item.is_rottweiler_sleeping:
            self.show_item_tooltip(item, item.item_in_use_string)
            return
        if item.kind == 'Drawing' and item.sprite is not None \
                and item.sprite.hidden:
            self.show_item_tooltip(item, item.empty_drawing_string)
            return
        req = item.required_inventory not in (None, '', 'IT_NONE')
        if inv.used is None and (req or item.ignore_required_for_desc):
            self.show_item_tooltip(item)
            if self.level_script is not None:
                # the tutorial's look-at signal (Item.cs:1817-1819)
                self.level_script.on_item_lookat(item)
        elif inv.used is not None \
                and inv.used['type'] != item.required_inventory:
            for t in item.inventory_tooltips:
                if t['type'] == inv.used['type']:
                    self.show_item_tooltip(item, t['desc'])
                    break
        elif item.require_priming and not item.primed:
            self.show_item_tooltip(item, item.not_primed_tooltip)

    def _woody_try_use(self, item):
        """Woody.TryUseItem (Woody.cs:499-550): Item.Use -> WoodyUse gate ->
        the use teleports -> the item's animation on Woody; the state change
        happens when it ends."""
        # Item target = MovePath.Steps[MoveIndex].Target (Woody.cs:515) —
        # kept for the dexterity retry, which re-runs TryUseItem on the same
        # step a frame after the win (Woody.cs:218-222)
        self.woody.use_target = item
        item.wrong_trick = False           # Item.WoodyUse (Item.cs:1857)
        self.woody.animations_in_progress = True   # Item.cs:1858
        ok = self._can_woody_use(item)
        if ok is not True:
            return
        if item.hide_during_woody_use_anim:
            self._woody_use_anim_item = item   # Woody.itemAux (Woody.cs:216)
        # the use teleports (Woody.cs:520-533)
        if item.teleport_woody_on_use:
            self.woody.sprite.x, self.woody.sprite.y = item.x, item.y
            self.woody.pos_snap = True
        if item.set_woody_x_on_use:
            self.woody.sprite.x = item.x
            self.woody.pos_snap = True
        if item.woody_target_y:
            self.woody.sprite.y = item.woody_target_y
            self.woody.pos_snap = True
        # Item.PreUse for the end-of-animation users (Item.cs:2225-2235)
        if item.kind == 'SearchItem':
            # SearchItem.PreUse opens the furniture (SearchItem.cs:125-152)
            self.open_search_furniture(item)
        if item.kind in TRICK_KINDS or item.kind == 'SearchItem':
            if item.hide_before_use:
                self.set_object_hidden(item, True)
            other = self.level.items.get(item.hide_other_object_woody) \
                if item.hide_other_object_woody else None
            if other is not None:
                self.set_active_object_hidden(other, True)
        # WoodyUse: remember what was held for the later decrement
        item_used_inventory = self.inventory.used
        if item.kind == 'HideItem':
            # ShouldUseAfterAnimationFinishes is UseAfterAnimation (false on
            # all 33 HideItems), so UseItem runs at once (Item.cs:1870):
            # Used, the base InternalUse — HideDuringWoodyAnim hides the bed
            # for the span of Woody's Hide_In (Item.cs:1929-1938) — then
            # HideItem.InternalUse's Woody.Hide + HideAnim (HideItem.cs:32-44)
            # and Woody plays Hide_In
            item.used = True                             # Item.cs:1893
            if self.level_script is not None:
                self.level_script.on_item_used(item)     # cs:1894-1897
            self._item_internal_use(item)
            self.woody.hide(item)
            if self.hud is not None:
                self.hud.colored_tooltip = False         # Item.cs:1916
            if item.animation and self.woody.anim.has(item.animation):
                # the PC hideout's `enter` of Woody's (PCWoodySeconds
                # `enter`: the wardrobe 19 ticks, the bed 4)
                pcw = getattr(item, 'pc_woody_secs', None) \
                    if pcprofile.is_pc() and pcprofile.rule('durations') else None
                self.woody.anim.clip_pace = {item.animation: pcw['enter']} \
                    if pcw and pcw.get('enter') else None
                self.woody.anim.time_scale = 1.0
                self.woody.anim.play_single(item.animation)
            return
        seq = list(item.animation_sequence) if item.use_woody_sequence \
            else ([item.animation] if item.animation else [])
        seq = [a for a in seq if self.woody.anim.has(a)]
        # the PC's trick action of Woody's (PCWoodySeconds: the object's action
        # named after the inventory item he holds, or `use`, at the Loader's
        # time — tools/pcref/pc_woody.py): the remaster's clips at the pace that
        # lasts it; any other use at the clips' own
        self.woody.anim.clip_pace = None
        self.woody.anim.time_scale = 1.0
        pcw = getattr(item, 'pc_woody_secs', None) \
            if pcprofile.is_pc() and pcprofile.rule('durations') else None
        searching = item.kind == 'SearchItem'
        # the unlock this use follows in the same click (woody_prime): the
        # PC's one action — the combination, then the opened container's
        # open, take and pick — whatever clips the remaster's use plays
        unlock = getattr(self.woody, '_pc_unlock', None)
        self.woody._pc_unlock = None
        if unlock is not None and (unlock[0] is not item or unlock[3] != pcprofile.FRAME):
            unlock = None
        if pcprofile.is_pc():
            # his animation once the action is done: its record's next
            # (PCWoodyNext); not known, an action's all the same — no
            # standing one a mover takes its `start` px from
            pcn = getattr(item, 'pc_woody_next', None) or {}
            key = (item_used_inventory or {}).get('type') or 'use'
            self.woody.pc1_pose(pcn.get(key) or pcn.get('use') or 'action')
        if pcw and seq:
            key = (item_used_inventory or {}).get('type') or 'use'
            secs = pcw.get(key, pcw.get('use'))
            # a search is its pick-up and the take after it (the
            # SearchingItem branch, _woody_search_step): the PC's `take` is
            # the whole of it
            clips = list(seq)
            if searching and item.inventory_items:
                take = list(item.take_sequence) if item.use_take_sequence \
                    else ([item.take_animation] if item.take_animation else [])
                clips += [a for a in take if self.woody.anim.has(a)]
            elif searching and pcw.get('empty'):
                # a container with nothing left: the PC's `open` and his
                # `surprise` (PCWoodySeconds `empty`) — the remaster's
                # pick-up and its WhatsUp (_woody_search_step)
                secs = pcw['empty']
                self.woody.pc1_pose((getattr(item, 'pc_woody_next', None) or {}).get('empty') or 'ms2')
                if self.woody.anim.has('WhatsUp'):
                    clips.append('WhatsUp')
            if unlock is not None:
                # 108's key on the first aid: give3 at 863 on the original,
                # open 865, take_high3 from 867, ms3 from 882 — 21 ticks
                secs = unlock[1]
                self.woody.pc1_pose(unlock[2])
            elif secs and pcprofile.SEASON2 and not searching:
                # Season 2: the use's handler builds the action in the tick
                # after his walk's last move — the clips over that tick and
                # the action's (201 on the original: the last move in 780,
                # the soap's givelow0 from 781, done in 795 for its 14; the
                # knife 1398, 1399 and 1412 for 13)
                secs = secs + 1.0 / pcprofile.TICKS_PER_SECOND
            mobile = self.woody.anim.sequence_seconds(clips)
            if secs and mobile > 0.0:
                self.woody.anim.clip_pace = {
                    nm: secs * self.woody.anim.sequence_seconds([nm]) / mobile
                    for nm in clips}
            if secs and pcprofile.SEASON2 and searching and item.inventory_items and unlock is None \
                    and len(clips) > len(seq):
                # Season 2's pick-up by its steps (pcprofile.S2_WOODY_OPEN_
                # TICKS): the remaster's reach over the handler's tick and
                # the `open`, its take clips — the last one's second end
                # with them (AnimPlayer._stop_single) — over the `take`, and
                # the input held to the tick before a walk told meanwhile
                # may move
                wa = self.woody.anim
                take = clips[len(seq):]
                # (the handler's own tick first: the `open` is built in the
                # tick after his last move, whose last frame this is)
                lead = (pcprofile.S2_WOODY_OPEN_TICKS + 1) / pcprofile.TICKS_PER_SECOND
                m_seq = wa.sequence_seconds(seq)
                last = wa.sprite.anims[wa.by_name[take[-1]]]
                m_take = wa.sequence_seconds(take) + (1.0 / (last.fps or 10.0) if wa.double_end else 0.0)
                if m_seq > 0.0 and m_take > 0.0:
                    pace = {nm: lead * wa.sequence_seconds([nm]) / m_seq for nm in seq}
                    pace.update({nm: secs * wa.sequence_seconds([nm]) / m_take for nm in take})
                    wa.clip_pace = pace
                    ticks = pcprofile.S2_WOODY_OPEN_TICKS + 1 + int(round(secs * pcprofile.TICKS_PER_SECOND)) \
                        + pcprofile.S2_WOODY_TAKE_TAIL_TICKS - 1
                    # (his arrival is the last frame of his last move's tick:
                    # the lock ends with the first frame of the tick the walk
                    # may move in, a kept click replayed in that frame)
                    self.woody._pc_take_until = pcprofile.FRAME + ticks * 5 + 1
        # only a TrickItem defers its use to the animation's end
        # (ShouldUseAfterAnimationFinishes: TrickItem.cs:263-266,
        # SearchItem.cs:121-124); every other kind — the L109 parrot is the
        # one clickable Alerter — runs UseItem now (Item.cs:1865-1871) and
        # its animation ends into nothing (Woody.cs:412-444)
        deferred = item.kind in TRICK_KINDS or searching
        if not deferred:
            self._use_item(item)
        # BlockWhenItemPick: the pick animation locks the input outright and
        # nothing is buffered (Woody.cs:534-538); InternalUse's tail unlocks
        # (Item.cs:1943-1947)
        if item.block_when_item_pick:
            self.woody.input_locked = True
            if not self._pc1_queues_click():
                self.woody.stored_input = None

        def anim_ended():
            if not searching:
                self.woody.anim.clip_pace = None
                self.woody.anim.time_scale = 1.0
                self.woody.pc_acting = None
            if searching:
                self._woody_search_step(item)
            elif deferred:
                self._woody_trick_done(item, item_used_inventory)
        if seq and self._pc1_queues_click():
            # (the action's clips: a click made while one of them plays is
            # kept for its end — Pawn.pc_acts, the frame loops' replay)
            acts = set(seq)
            if searching:
                take = list(item.take_sequence) if item.use_take_sequence \
                    else ([item.take_animation] if item.take_animation else [])
                acts |= set(take) | {'WhatsUp'}
            self.woody.pc_acting = acts
        if seq:
            # a bare Animation is a PlaySingleAnimation (Woody.cs:539-546)
            self.woody.anim.play_sequence(seq, on_end=anim_ended,
                                          as_sequence=item.use_woody_sequence)
        else:
            anim_ended()

    def _pc1_queues_click(self):
        """the PC's Season 1 keeps a click made during Woody's action: its
        GOTO is pushed behind the action's job and runs as that ends (106 on
        the original: `surprise` at the emptied drawer from 757, a click at
        770, the walk from 772) — where the remaster drops a click made
        during a pick-up (BlockWhenItemPick, Woody.cs:534-538)"""
        return pcprofile.is_pc() and not pcprofile.SEASON2 and self.woody is not None and not self.woody.nfh2

    def _use_item(self, item):
        """Item.UseItem (Item.cs:1879-1917) — shared by TrickItem.
        OnUseAnimationCompleted (TrickItem.cs:275), SearchItem.
        OnFinishAnimationCompelted (SearchItem.cs:114-119) and the immediate
        use of every other kind (Item.WoodyUse, cs:1870): the Dove hack, Used,
        the CowCrap and Rabbit hacks — SearchItems both, so they live here and
        not on the trick tail — the InternalUse dispatch, Woody.ClearTooltip."""
        if item.name == 'Dove':                          # cs:1881-1892
            item.clickable = False
            drawing = self.level.items.get(
                (self.level.objs.get(str(item.pid), {}).get('data', {})
                 .get('Drawing') or {}).get('path'))
            if drawing is not None and drawing.use_anim.get('Rottweiler'):
                da = drawing.use_anim['Rottweiler']
                da[1 if len(da) > 1 else 0] = 'BalconyDrawingWithoutBird'
        item.used = True                                 # cs:1893
        if self.level_script is not None:
            self.level_script.on_item_used(item)         # cs:1894-1897
        if item.name == 'CowCrap':                       # cs:1898-1910
            cow = self.level.items.get(
                (self.level.objs.get(str(item.pid), {}).get('data', {})
                 .get('CrapBehaviorCow') or {}).get('path'))
            if cow is not None:
                p = self.players.get(id(cow.sprite)) if cow.sprite else None
                name = cow.idle_tricked if cow.tricked else cow.idle
                if p is not None and name and p.has(name):
                    p.play_looping(name)
            item.clickable = False                       # the collider
            if item.sprite is not None:
                # its ItemAnimationController is disabled for good: nothing
                # draws it again
                item.sprite.hidden = True
        if item.name == 'Rabbit':
            self.set_active(item, False)                 # cs:1911-1914
        if item.kind == 'SearchItem':
            self._search_internal_use(item)              # SearchItem.cs:156-212
        else:
            self._item_internal_use(item)                # Item.cs:1919-1953
        if self.hud is not None:
            self.hud.colored_tooltip = False             # Woody.ClearTooltip, cs:1916

    def _item_internal_use(self, item):
        """Item.InternalUse (Item.cs:1919-1953): HideAfterUse / ShowAfterUse,
        HideDuringWoodyAnim with the layer swap and the show-at-next-single
        restore, the RubyThrone deactivation, the BlockWhenItemPick unlock
        (nothing buffered survives it) and the post-dexterity unlock."""
        if item.hide_after_use:                          # cs:1921-1928
            self.set_object_hidden(item, True)
        elif item.show_after_use:
            self.set_object_hidden(item, False)
        if item.hide_during_woody_anim:                  # cs:1929-1938
            from scene import GUI_DEPTH
            p = self.pawn_by_pid(item.pawn_to_change_layer_during_hide) \
                if item.pawn_to_change_layer_during_hide else None
            if p is not None and item.layer_depth in GUI_DEPTH:
                self._woody_layer_restore.append((p, p.sprite.depth))
                p.sprite.depth = GUI_DEPTH[item.layer_depth]
            # Woody.ShowAfterFinishAnimation: reappears when his next single
            # ends (Woody.cs:381-385, 304-307)
            self._woody_show_after.append(item)
            self.set_active_object_hidden(item, True)
        if item.name == 'RubyThrone':
            self.set_active(item, False)                 # cs:1939-1942
        if item.block_when_item_pick and self.woody is not None:
            until = self.woody._pc_take_until
            if until is not None and pcprofile.FRAME < until and pcprofile.is_pc():
                # (the PC's take is done and his queue takes a walk two
                # ticks on: the lock is the tick's, World._tick)
                pass
            else:
                self.woody._pc_take_until = None
                self.woody.input_locked = False          # cs:1943-1947
            if not self._pc1_queues_click():
                self.woody.stored_input = None           # ClearStoreBlockedInput
        if self.woody is not None and self.woody.mouse_click_after_dexterity:
            self.woody.mouse_click_after_dexterity = False   # cs:1948-1952
            self.woody.input_locked = False

    def _search_internal_use(self, item):
        """SearchItem.InternalUse (SearchItem.cs:156-212): the KeepFull /
        TakeItemCount head, the base InternalUse, then — with stock — the
        source stamps, Woody.OnSearchItemUsed, the hand-over, the collider
        drop, the IceBucket re-arm, AcquiredInventoryCount, the emptying and
        TrickAfterWoodyUse; without stock only AcquiredInventoryCount = 0."""
        first = item.inventory_items[0].get('type') \
            if item.inventory_items else None
        if item.take_item_count > 0 and item.keep_full \
                and first is not None and not self.inventory.has(first):
            item.take_item_count -= 1                    # cs:158-161
        else:
            item.keep_full = False                       # cs:162-165
        self._item_internal_use(item)                    # cs:166
        if not item.inventory_items:
            item.acquired_inventory_count = 0            # cs:208-211
            return
        # inventory.Item = this on every entry — or the first alone under
        # AssignFirstInventoryOnly (cs:167-177); the priming gates and the
        # door click read the stamp
        entries = [dict(e, item=item.pid)
                   if i == 0 or not item.assign_first_inventory_only
                   else dict(e)
                   for i, e in enumerate(item.inventory_items)]
        if self.search_behavior is not None:
            # Woody.OnSearchItemUsed runs between the stamps and the
            # hand-over (cs:178, Woody.cs:985-991)
            self.search_behavior.on_search_item_used(item)
        self.inventory.add(entries)                      # cs:179
        if item.disable_collider_after_use:              # cs:180-183
            item.clickable = False
        if item.name == 'IceBucket':                     # cs:184-190
            item.primed_animation = None
            item.woody_prime_anim = ['ItemFoundUp', 'TakeLow']
        item.acquired_inventory_count = len(item.inventory_items)  # cs:191
        if not item.keep_full:                           # cs:192-202
            if not item.dont_remove_inventory and not item.dexterity_keep_item:
                item.inventory_items = []
            else:
                item.item_removed = True
        if item.trick_after_woody_use:                   # cs:203-206
            self._get_tricked(item, True)

    def _woody_trick_done(self, item, used_inventory):
        """TrickItem.OnUseAnimationCompleted (TrickItem.cs:268-380)."""
        if item.wrong_trick:
            return
        self._use_item(item)               # cs:275: Item.UseItem
        if used_inventory is not None:
            used_inventory['use_count'] -= 1
            if item.required_inventory != 'IT_NONE' and not item.keep_after_use \
                    and used_inventory['use_count'] <= 0:
                self.inventory.remove(item.required_inventory)
        if item.grab_directly:
            self.inventory.add([{'type': item.required_inventory,
                                 'use_count': 0, 'name': item.name}])
        if item.pc_drop_x is not None:
            # the PC's floor trick lies where Woody laid it (toi/groundsoap and
            # its kin, created at his position): the neighbour's notice point
            # (TargetLocation) and the overlay move there from the mobile's spot
            off = item.pc_drop_x - (item.x + item.dx)
            if item.tricked_object_go is not None:
                for sp in self.level.sprites:
                    if sp.go == item.tricked_object_go:
                        sp.x += off - item.pc_drop_dx
            item.pc_drop_dx = off
            item.pc_drop_x = None
        # the tricked overlay swap (TrickItem.OnUseAnimationCompleted,
        # cs:295-299) and the hide-other restore (cs:300-304)
        if item.tricked_object_go is not None:
            self.set_object_hidden(item, True)
            self.set_tricked_object_hidden(item, False)
        other = self.level.items.get(item.hide_other_object_woody) \
            if item.hide_other_object_woody else None
        if other is not None:
            self.set_active_object_hidden(other, False)
        # both arms skip ValveMain — the CanWoodyUse hack alone drives its
        # state (TrickItem.cs:305, 315)
        if item.can_undo_trick and item.tricked and item.name != 'ValveMain':
            self._get_tricked(item, False)
        else:
            # Iron and Rope become single-shot once tricked (TrickItem.cs:311)
            if item.name in ('Iron', 'Rope'):
                item.use_once = True
            if item.name != 'ValveMain':
                self._get_tricked(item, True)
                self._pc_mask_laid(item)
            act = self.level.items.get(item.activate_item_trick) \
                if item.activate_item_trick else None
            if act is not None:
                # cs:323-332: the target arms and plays its tricked idle
                # outright (PlayIdleTrickedAnim, not ReturnToIdleAnimation);
                # the ElephantBucket also rewrites its normal idle
                act.tricked = True
                self._play_idle_tricked_anim(act)
                if act.name == 'ElephantBucket':
                    act.idle = 'N2TrickItemIdleNormal'
            aiu = self.level.items.get(item.activate_item_after_using) \
                if item.activate_item_after_using else None
            if aiu is not None:
                # cs:333-351: every routine action on "CaptainControls" is
                # retargeted at ActivateItemAfterUsingObject with
                # HideObjectDuringUse, which activates after the delay
                # (DelayActivateItem, cs:382-389, also drops LinkedItemTrick)
                # — L214's grog mug: the CaptainWheel, 11 s later
                for rt in self.routines:
                    if rt.role != 'Rottweiler':
                        continue
                    for a in rt.actions:
                        cur = self.level.items.get(a.get('item')) \
                            if a.get('item') else None
                        if cur is not None and cur.name == 'CaptainControls':
                            a['item'] = aiu.pid
                            a['hide_object'] = True
                linked = self.level.items.get(item.linked_item_trick) \
                    if item.linked_item_trick else None

                def delay_activate_item(aiu=aiu, linked=linked):
                    self.set_active(aiu, True)
                    if linked is not None:
                        self.set_active(linked, False)
                if item.delay_activate_after_using > 0.0:
                    self.call_later(item.delay_activate_after_using,
                                    delay_activate_item, owner=self.woody)
                else:
                    self.set_active(aiu, True)
            tgt = self.level.items.get(item.set_tricked_on_item) \
                if item.set_tricked_on_item else None
            if tgt is not None:
                tgt.tricked = True
        # the idle switch (cs:357-379): a compound item plays its tricked idle
        # until CompoundTricked, then CompoundDoubleTrickedAnim; else the raw
        # Tricked flag picks PlayIdleTrickedAnim (a Neutral item too — L104's
        # deodorant shows its hair), else the normal idle or its sequence
        p = self.players.get(id(item.sprite)) if item.sprite else None
        if item.compound:
            if not item.compound_tricked:
                self._play_idle_tricked_anim(item)
            else:
                self.play_item_anim(item, item.compound_double_anim)
        elif item.tricked:
            self._play_idle_tricked_anim(item)
        elif item.play_idle_normal_seq:
            if p is not None:
                seq = [a for a in item.idle_normal_sequence if p.has(a)]
                if seq:
                    p.play_sequence(seq)
        else:
            self.play_item_anim(item, item.idle)
        # Woody laughs (Woody.OnSingleAnimationEnded, Woody.cs:418)
        if not item.dont_laugh and self.woody.anim.has('TrickLaugh'):
            self.woody.anim.play_single('TrickLaugh')
        # the BeerMat prime-pose swap (Woody.cs:421-424)
        if item.name == 'BeerMat' and item.rott_prime_anim:
            item.rott_prime_anim[0] = 'BeachPinLayDown'
        # the use tail's name-hack run (Woody.cs:426-431)
        self._kart_behavior(item)
        self._captain_door_behavior(item)
        self._phone_behavior(item)
        self._throne_behavior_212(item)
        self._plant_carnivore_behavior(item)
        self._fifi_bone_behavior(item)
        if item.use_item_multiple_times:      # Woody.cs:432-435
            item.use_once = True

    def _pc_mask_laid(self, item):
        """Season 2 under the PC profile: a trick laid on the station the
        neighbour is standing at plays on his next visit. His step builds
        its list in the tick his GoTo is done, with the variant in the scene
        then (GameLogic: the step's IsVariant / isObjectPresent tests ahead
        of its DoActions), where the mobile's stop asks IsTricked as the use
        ends (RoutineActionUse.cs:541-553). 206's dumbbell on the original:
        the flea blanket laid in 1852 under his workout of 1801-1910 — no
        SHOUT, the stay its 109 ticks — and the manipulated dumbbell's flow
        on the next lap, its credit in 2438. The visit reads untricked
        (Item.pc_masked, cleared as the item's visit ends); a station whose
        step waits for another actor before it reads its variant (PCWaitFor:
        213's picnic re-picks on Olga's `boat`) keeps its own rule"""
        if not (pcprofile.is_pc() and pcprofile.SEASON2) or item.pc_wait_for:
            return
        r = next((x for x in self.routines if x.role == 'Rottweiler'), None)
        if r is None or r.state != r.USING or r.item is None or not r.actions:
            return
        # (the item he is using: a station whose PC step other mobile items
        # share — the dumbbell's Fifi put before the workout, 14 ticks — is
        # read by its own use's start here; a station on the same hotspot
        # with a step of its own reads its variant when that step runs:
        # 209's shoes laid hot while he is behind the Taj's curtain)
        if r.item is not item:
            return
        item.pc_masked = True

    def _get_tricked(self, item, tricked):
        """Item.GetTricked (Item.cs:1957)"""
        item.tricked = tricked
        if item.get_tricked_at_once:
            item.got_tricked = tricked

    def _woody_search_step(self, item):
        """Woody.OnSingleAnimationEnded, the SearchingItem branch
        (Woody.cs:386-411): a stocked item plays the take animation, an empty
        one gets WhatsUp — and SearchAnimation is raised either way (cs:409),
        so both ends run OnFinishAnimationCompelted (cs:438-442)."""
        if item.inventory_items:
            take = list(item.take_sequence) if item.use_take_sequence \
                else ([item.take_animation] if item.take_animation else [])
            take = [a for a in take if self.woody.anim.has(a)]
            if take:
                self.woody.anim.play_sequence(
                    take, on_end=lambda: self._woody_search_done(item),
                    as_sequence=item.use_take_sequence)
            else:
                self._woody_search_done(item)
        elif self.woody.anim.has('WhatsUp'):
            self.woody.anim.play_sequence(
                ['WhatsUp'], on_end=lambda: self._woody_search_done(item),
                as_sequence=False)
        else:
            self._woody_search_done(item)

    def _woody_search_done(self, item):
        """SearchItem.OnFinishAnimationCompelted (SearchItem.cs:114-119):
        Item.UseItem — Used, the SearchItem.InternalUse hand-over and
        emptying — then the empty pose through SearchItem.PlayItemAnimation
        (its own twin: no Animating gate, the Looping flag, the NONE hide)."""
        if self.woody is not None:
            # the profile's paced search is over (World.woody_use)
            self.woody.anim.clip_pace = None
            self.woody.anim.time_scale = 1.0
            self.woody.pc_acting = None
        self._use_item(item)                             # cs:117
        self.search_play(item, item.empty_animation)     # cs:118
        if self.woody is not None and self.woody._pc_take_until is not None \
                and pcprofile.FRAME < self.woody._pc_take_until and pcprofile.is_pc():
            # Season 2's pick-up holds his queue to its last tick whatever
            # the remaster's BlockWhenItemPick says (the vanity bag's take on
            # the original: done in 1166, a walk told before it moves first
            # in 1168): a click meanwhile is kept for it (World._tick)
            self.woody.input_locked = True

    def _kid_update(self, kid):
        """Kid.Update (Kid.cs:25-51): the crying and remote flags raised by
        ActionManager.KidActions and SandCastleBehavior resolve into plays;
        crying also breaks Olga's current infinite loop."""
        spec = self.level.pawns.get('Kid') or {}
        if kid.kid_start_crying:
            kid.kid_start_crying = False
            olga = self.pawns.get('Olga')
            if olga is not None:
                was = olga.anim.anim.infinite
                olga.anim.anim.infinite = False   # CurrentAnimation.InfiniteLoop
                if pcprofile.is_pc() and was:
                    # the PC's Olga wakes at once: her mat state's handler
                    # of `kid_cry` (GameLogic 0x10023601 -> 0x100233ed) plays
                    # the mat's `wakeup` on the next tick, not after the
                    # sleep loop's round
                    olga.anim._stop_single()
            if spec.get('kid_use_crying_sequence'):
                seq = [a for a in spec.get('kid_crying_sequence') or ()
                       if kid.anim.has(a)]
                if seq:
                    kid.anim.play_sequence(seq)
            elif spec.get('kid_crying') and kid.anim.has(spec['kid_crying']):
                kid.anim.play_looping(spec['kid_crying'])
        elif kid.kid_using_remote:
            kid.kid_using_remote = False
            rs = spec.get('kid_remote_sequence')
            if rs and kid.anim.has(rs):
                kid.anim.play_looping(rs)
        if kid.kid_remote:
            kid.kid_remote = False
            if kid.default_anim and kid.anim.has(kid.default_anim):
                kid.anim.play_looping(kid.default_anim)

    def pc_post(self, behaviour, routine):
        """a behaviour a PC action posts as its job ends (Item.pc_post_at):
        `kid_cry` — the kid cries and Olga wakes (Kid.Update's StartCrying
        arm, _kid_update), in place of the mobile's cry at his next
        action's start (Routine._kid_actions)"""
        if behaviour == 'kid_cry':
            kid = self.pawns.get('Kid')
            if kid is not None:
                kid.kid_start_crying = True
                routine._pc_kid_cried = True

    def kid_start_crying(self):
        """Kid.StartCrying (Kid.cs:53-59): plays only with UseCryingSequence"""
        kid = self.pawns.get('Kid')
        spec = self.level.pawns.get('Kid') or {}
        if kid is not None and spec.get('kid_use_crying_sequence'):
            seq = [a for a in spec.get('kid_crying_sequence') or ()
                   if kid.anim.has(a)]
            if seq:
                kid.anim.play_sequence(seq)

    def spawn_pawn(self, role):
        spec = self.level.pawns.get(role)
        if not spec:
            return None
        if spec['zone'] is None and not (role == 'Woody'
                                         and self.level.start_zone):
            # a pawn with no serialized Zone never acts; Woody alone gets
            # parked into Level.StartZone regardless (Woody.cs:187-192 —
            # Intro102/103 ship his Zone empty)
            return None
        p = Pawn(self.level, spec['sprite'],
                 self.level.zone_by_pid(spec['zone']), spec,
                 player=self.players[id(spec['sprite'])], role=role)
        p.world = self
        self.pawns[role] = p
        st = spec.get('pc_start')
        if st and pcprofile.is_pc() and pcprofile.SEASON2 and role != 'Woody':
            self._pc_place_start(p, st)
            p.pc_start_tick = st.get('tick')
        elif st and st.get('room') and pcprofile.is_pc() and not pcprofile.SEASON2 \
                and role != 'Woody' and p.zone is not None \
                and (getattr(p.zone, 'pc_walk_room', None) or {}).get('room') == st['room']:
            # the PC profile's Season 1 start (PCStart): level.xml's place,
            # which his first case's GOTO walks from (tools/pcref/
            # pc_walks_s1.py neighbour_start: 101's 500/420, not the sofa's
            # 335/410) — the mobile start stood on it
            p.pc1_stand_at((st['x'], st['y']))
        if role == 'Woody':
            # Woody.OnSingleAnimationEnded restores the hidden-during-anim
            # items, and OnBlockingAnimationEnded the swapped layers
            # (Woody.cs:381-385, 304-307)
            p.anim.single_end_hook = self._woody_single_ended
            p.anim.double_end = True      # no ActionManager on Woody's controller
        if role == 'Woody' and self.level.start_location is not None:
            # Woody.Start parks him at StartLocation in the StartZone with
            # InputLocked = !FinishedEntrance (Woody.cs:187-192); with the
            # serialized FinishedEntrance false (Season 1) the EntranceTimer
            # (0.5 s, Woody.cs:114) runs after the intro (immediate here —
            # the title cards are not modelled) and he walks in
            # (Woody.cs:223-231); Season 2 ships it TRUE: no walk-in
            p.sprite.x, p.sprite.y = self.level.start_location
            p.pos_snap = True
            z = self.level.zone_by_pid(self.level.start_zone)
            if z is not None:
                p.zone = z
            st = spec.get('pc_start')
            pr = getattr(z, 'pc_room', None) if z is not None else None
            if st and pr and pcprofile.is_pc() and pcprofile.SEASON2 \
                    and st.get('zone') == z.name:
                # the PC profile's Season 2 start: Woody at level.xml's x of
                # his start room (PCStart), on the mobile's floor
                w = (pr['x2'] - pr['x1']) or 1.0
                p.sprite.x = z.left + (float(st['x']) - pr['x1']) * (z.right - z.left) / w
            p.input_locked = not p.finished_entrance
            if not p.finished_entrance:
                self._entrance_timer = 0.5
            if st and st.get('room') and pcprofile.is_pc() and not pcprofile.SEASON2 \
                    and not p.finished_entrance:
                # the PC profile's Season 1 start (PCStart): level.xml puts
                # him in the street (fro 380/218), which the mobile's porch
                # zone does not reach — his start job's walk leaves from that
                # point (Pawn._pc1_marks) on its third tick
                # (pcprofile.S1_WOODY_WALK_TICKS), armed on the first
                p.pc1_stand_at((st['x'], st['y']))
                self._entrance_timer = None
                self._pc_s1_entrance = st
            if p.nfh2:
                # IntroAnimation.StartGame (cs:300-304): the NFH2Path Woody
                # starts locked and plays HelloAnimationNFH2 (Entrance); its
                # single end unlocks him (Woody.OnSingleAnimationEnded,
                # Woody.cs:372-375, in _woody_single_ended)
                p.input_locked = True
                name = p.hello_animation_nfh2
                if name and p.anim.has(name):
                    if pcprofile.is_pc() and pcprofile.SEASON2:
                        # the PC's `start` is done in tick 13 and his queue
                        # takes its next job there (S2_WOODY_START_TICKS):
                        # the greeting at the pace that ends on that tick's
                        # last frame — a click stored meanwhile walks from
                        # the next, the first of tick 14
                        mobile = p.anim.sequence_seconds([name])
                        secs = pcprofile.S2_WOODY_START_TICKS / pcprofile.TICKS_PER_SECOND - pcprofile.FRAME_DT
                        if mobile > 0.0:
                            p.anim.time_scale = pcprofile.Paced(mobile / secs)
                    p.anim.play_single(name)
            if st and pr and pcprofile.is_pc() and pcprofile.SEASON2 and st.get('zone') == z.name:
                # ... and his first walk leaves level.xml's point as from a
                # station's hotspot (_pc_departure_step)
                p._pc_depart = (float(st['x']), float(st.get('px') or 0.0), p.sprite.x, p.sprite.y,
                                _PCStartPoint(z.pid))
        return p

    def _pc_place_start(self, p, st):
        """the PC profile's Season 2 start (PCStart): the actor where
        level.xml places it — the zone of its room, the mobile x of its PC x
        on the room's floor line (pc_room_x's inverse) — and its first walk
        comes down to the floor from its height there, as from a station's
        hotspot (_pc_departure_step); a room of another zone than the
        mobile's is left alone"""
        z = next((z for z in self.level.zones if z.name == st.get('zone')), None)
        pr = getattr(z, 'pc_room', None) if z is not None else None
        if z is None or pr is None or p.zone is None or z.pid != p.zone.pid:
            return
        w = (pr['x2'] - pr['x1']) or 1.0
        p.sprite.x = z.left + (float(st['x']) - pr['x1']) * (z.right - z.left) / w
        p.pos_snap = True
        p._pc_depart = (float(st['x']), float(st.get('px') or 0.0), p.sprite.x, p.sprite.y,
                        _PCStartPoint(z.pid))

    def spawn_woody(self, sprite, zone, spec=None):
        """port plumbing: build the Woody pawn over his AnimController sprite
        (Unity instantiates him with the scene; the placement is Woody.Start,
        see Pawn.__init__ / _apply_level_locations)"""
        self.woody = Pawn(self.level, sprite, zone, spec,
                          player=self.players[id(sprite)], role='Woody')
        self.woody.world = self
        return self.woody

    def start_routines(self):
        """port scaffolding: one Routine per serialized ActionManager (Unity
        instantiates them with the scene); r.start() is each pawn's
        ActionManager.StartFirstAction (ActionManager.cs:103-110, called
        from Rottweiler.cs:927, Mother.cs:83, Olga.cs:36)"""
        for spec in self.level.routines:
            pawn = self.pawns.get(spec['owner'])
            if pawn is None or not spec['actions']:
                continue
            r = Routine(self.level, pawn, spec, role=spec['owner'])
            self.routines.append(r)
            r.start()
        self._build_behaviors()
        return self.routines

    # -- the level behaviors (Actor.Behavior / SecondaryBehaviors,
    #    Pawn.RoutineBehavior, Woody.SearchBehavior) -----------------------
    def subscribe(self, name, fn):
        self.events.setdefault(name, []).append(fn)

    def fire_event(self, name):
        for fn in list(self.events.get(name, ())):
            fn()

    def _build_behaviors(self):
        """wire the serialized behavior components to their owners the way
        Actor.BehaviorPlayAnimation / BehaviorOnAdvanceFrame dispatch
        (Actor.cs:93-115), Rottweiler adds the sequence-ended and caught
        hooks (Rottweiler.cs:448, 514-524, 1218-1239), ActionManager consults
        Pawn.RoutineBehavior (ActionManager.cs:119-124, 165-168) and
        SearchItem reaches Woody.SearchBehavior (Woody.cs:985-991). An
        inactive GameObject's component neither updates nor hooks."""
        import behaviors as behaviors_mod
        by_pid = {}
        for spec in self.level.behaviors:
            if not spec.get('active'):
                continue
            cls = behaviors_mod.REGISTRY.get(spec['type'])
            if cls is None:
                continue
            by_pid[spec['pid']] = cls(self, spec['data'])
        self.behavior_objs = list(by_pid.values())

        def hook_player(player, blist):
            player.on_play.append(
                lambda name, bl=tuple(blist):
                [b.play_animation(name) for b in bl])
            player.on_advance.append(
                lambda idx, bl=tuple(blist):
                [b.on_advance_frame(idx) for b in bl])
            # the animation already running when the behaviour attaches:
            # the original's ActorBehavior.PlayAnimation ran at that
            # animation's InitializeCurrentAnimation (Actor.
            # BehaviorPlayAnimation), the behaviour being enabled from its
            # Start — MugBehavior tracks the captain's idle from the first
            # cycle (the bench: the mug's collider off at 3.07 s from the
            # load, then 4 s in 8), where a hook attached after the idle's
            # start never learned its name and the mug stayed clickable
            if player.anim is not None:
                for b in blist:
                    b.play_animation(player.anim.name)
        for role, spec in self.level.pawns.items():
            pawn = self.pawns.get(role)
            if pawn is None:
                continue
            blist = []
            b = by_pid.get(spec.get('behavior'))
            if b is not None:
                blist.append(b)
            for pid in spec.get('secondary_behaviors') or ():
                b2 = by_pid.get(pid)
                if b2 is not None:
                    blist.append(b2)
            pawn.behaviors = blist
            if blist:
                hook_player(pawn.anim, blist)
            if role == 'Rottweiler' and blist:
                pawn.anim.seq_end_hook = \
                    lambda bl=tuple(blist): \
                    [b.on_animation_sequence_ended() for b in bl]
            rb = by_pid.get(spec.get('routine_behavior'))
            if rb is not None:
                for r in self.routines:
                    if r.pawn is pawn:
                        r.routine_behavior = rb
            sb = by_pid.get(spec.get('search_behavior'))
            if sb is not None:
                self.search_behavior = sb
        # items carrying the shared component get its hooks on their own
        # controller (the Vacuum, GroundSkates, PoolBoard, Bird, Mug)
        for it in self.level.items.values():
            b = by_pid.get(it.behavior) if it.behavior else None
            if b is None or it.sprite is None:
                continue
            p = self.players.get(id(it.sprite))
            if p is not None:
                hook_player(p, [b])

    def _detect_common(self, catcher):
        """the zone/door/hiding/blocking chain both predicates share
        (GameInfo.cs:189, 198): IsPassingDoor is is_warping here,
        IsMovingToAdjacentZone the TransitionMove flag, and the NFH2 terms
        are DonePassingToOtherZone and PassingComplexMove on both pawns"""
        woody = self.woody
        same_room = (woody.zone is not None and catcher.zone is not None
                     and woody.zone.pid == catcher.zone.pid
                     and not woody.is_warping and not catcher.is_warping
                     and not woody.moving_to_adjacent_zone()
                     and not catcher.moving_to_adjacent_zone()
                     and not woody.hiding
                     and not woody.done_passing and not catcher.done_passing
                     and not woody.passing_complex
                     and not catcher.passing_complex)
        if pcprofile.is_pc() and pcprofile.sees_while_busy(woody.nfh2):
            # the PC's catch is the room and the hideout flag alone
            # (pcprofile.sees_while_busy()): no IgnoreWoodyWhenUse, no
            # blocking-animation clause
            if pcprofile.door_warp_early(woody.nfh2):
                # and no door term: a pawn inside a door clip is in the room
                # its placement put it in (pcprofile.door_warp_early)
                return (woody.zone is not None and catcher.zone is not None
                        and woody.zone.pid == catcher.zone.pid
                        and not woody.hiding and not woody.pc_leaving_hideout())
            return same_room and not woody.pc_leaving_hideout()
        return (same_room and not catcher.ignore_woody
                and (not catcher.anim.blocking or not woody.sneaking)
                and not woody.anim.blocking)

    def _pc_bed_noise(self):
        """109's neighbour asleep in his bed (Pawn.pc_bed) wakes on a noise of
        1 in the room (level_pig's trigger.xml `wakeup`, type always): a
        walking Woody's gait record carries it on every tick of the walk,
        a sneaking one's 0 (generic/objects.xml `mg…` / `sn…`, the walk
        step's tail 0x47ced5-0x47cf36) — the pig class takes it in the
        bed's cases 7 and 8, the sleep, not in the alarm clock's 9"""
        rott = self.pawns.get('Rottweiler')
        w = self.woody
        if rott is None or not rott.pc_bed or rott.pc_bed_waking or w.zone is None:
            return
        routine = next((r for r in self.routines if r.pawn is rott), None)
        it = routine.item if routine is not None else None
        if it is None or it.name != 'Bed' or routine.state != routine.USING:
            return
        if w.zone.pid != it.zone or w.hiding or w.sneaking or rott.pc_bed_noise:
            return
        noisy = w.state in (w.WALK, w.DOOR_CLIMB, w.DESCEND, w.ITEM_CLIMB)
        if not noisy and w.state == w.DOOR_ANIM and w._pc1_pass_end is not None and w.steps \
                and self.time >= w._pc1_pass_end - 1.0 / pcprofile.TICKS_PER_SECOND - pcprofile.TIMER_EPS:
            # (the leg after a pass makes its first move in the pass's last
            # tick — the walk job pushes its mover with the run-now flag 1)
            noisy = True
        if noisy:
            # the move's noise is the next tick's trigger pass's: the class
            # takes `wakeup` there and pushes its list — the LEAVE, the
            # switch back — whose first update pushes the LEAVE, its own a
            # tick on: two ticks after the move (the original's run: Woody's
            # first move in the bedroom in update 1548, the bed's `leave`
            # called at 1550)
            rott.pc_bed_noise = True

            def wake():
                rott.pc_bed_noise = False
                if rott.pc_bed and not rott.pc_bed_waking and routine.item is it \
                        and routine.state == routine.USING:
                    routine.pc_wake_from_bed()
            self.call_later(2.0 / pcprofile.TICKS_PER_SECOND, wake, owner=rott)

    def _pc_flag4_tick(self):
        """the catchers' flag 4 under the profile's Season 2 catch (Item.
        pc_hideout, tools/pcref/pc_catch_s2.py): the enter step of a station
        whose PC object is a neighbor_hideout sets it (GameLogic.dll
        0x100067e9) as the routine's use of the station starts, the leave
        step's end clears it (0x10006ab7) as the use ends — unless `until`
        keeps it to the next station's end (209's shoe mat, 0x10020d0e) —
        and the level steps set or clear it with the clips they name (the
        sleep and the wake of 202, 206, 210 and 214) or so many ticks into
        the use (`clear_after`)"""
        for r in self.routines:
            p = r.pawn
            if p.role not in ('Rottweiler', 'Mother'):
                continue
            was = p.pc_flag4
            self._pc_flag4_of(r, p)
            if p.pc_flag4 != was:
                p._pc_flag4_frame = pcprofile.FRAME

    def _pc_flag4_seen_clear(self, actor, by):
        """`actor`'s flag 4 clear as `by`'s step reads it (fcn.100450dc with
        4): the actors' queues run in level.xml's order every tick, so a
        flag the actor's own step has cleared is clear to an actor after it
        in that tick and to one before it from the next. 214's pistol step
        polls the Mother's (0x1003abf6) — her awake step clears it in the
        tick her chair's `enter` is done (0x10039efa: 1902 on the original,
        11 ticks after her arrival) and his `use` is built in 1903, the
        neighbour's queue being the first"""
        if actor.pc_flag4:
            return False
        f = actor._pc_flag4_frame
        if f is None or self._pc_runs_first(actor, by):
            return True
        return pcprofile.FRAME - f >= int(round(1.0 / (pcprofile.TICKS_PER_SECOND * pcprofile.GameClock.STEP)))

    def _pc_inside_awake(self, rt, item, by):
        """the routine's actor placed in the hideout `item` with its flag 4
        clear, as `by`'s step reads the two: its use of the hideout under
        way and taken by the flag's tick — the enter sets the current object
        and the flag together (0x100067e9-0x100067f9), so a use the tick has
        not seen yet is not one — and the flag cleared since
        (_pc_flag4_seen_clear)"""
        if rt is None or item is None or rt.urgent_item is not None \
                or rt.item is not item or rt.state != rt.USING:
            return False
        p = rt.pawn
        if p._pc_use != (rt.index, id(item)):
            return False
        return self._pc_flag4_seen_clear(p, by)

    def _pc_inside_seen(self, rt, item, by):
        """the routine's actor placed in the hideout `item` as `by`'s step
        reads her current object (fcn.10049190): the hideout's enter element
        sets it on its first update, the tick after her arrival (0x100067f9),
        and an actor whose queue runs before hers reads it a tick later
        still. 207's board step waits for the Mother in her deck chair
        (0x100169c5): her `enter` from 4726 on the original, his `dive`
        built in 4727"""
        if rt is None or item is None or rt.urgent_item is not None \
                or rt.item is not item or rt.state != rt.USING:
            return False
        p = rt.pawn
        if p._pc_use != (rt.index, id(item)):
            return False
        tick = int(round(1.0 / (pcprofile.TICKS_PER_SECOND * pcprofile.GameClock.STEP)))
        return pcprofile.FRAME - p._pc_use_frame >= tick * (1 if self._pc_runs_first(p, by) else 2)

    def _pc_flag4_of(self, r, p):
        """the flag of one catcher's routine (_pc_flag4_tick)"""
        it = r.item if (r.state == r.USING and r.urgent_item is None) else None
        spec = it.pc_hideout.get(p.role) if it is not None else None
        use = (r.index, id(it)) if spec is not None else None
        if use != p._pc_use:
            if p._pc_use is not None and not p._pc_keep:
                p.pc_flag4 = False
            p._pc_use = use
            p._pc_use_frame = pcprofile.FRAME     # (the frame the use began in: _pc_inside_seen)
            p._pc_clip = None
            p._pc_keep = False
            p._pc_clear_at = None
            if spec is not None:
                until = spec.get('until')
                if spec.get('clear_after') is not None:
                    # the step that runs as the hideout's `enter` is done
                    # clears it: that many whole ticks into the use (214's
                    # Mother awake in her chair, 0x10039efa)
                    p._pc_clear_at = pcprofile.FRAME + int(round(
                        float(spec['clear_after']) / pcprofile.GameClock.STEP))
                if until is None:
                    p.pc_flag4 = True
                elif r.actions:
                    nxt = r.actions[(r.index + 1) % len(r.actions)]
                    nit = self.level.items.get(nxt['item']) if nxt.get('item') else None
                    if nit is not None and nit.name == until:
                        p.pc_flag4 = True
                        p._pc_keep = True
        if spec is not None:
            if p._pc_clear_at is not None and pcprofile.FRAME >= p._pc_clear_at:
                p._pc_clear_at = None
                p.pc_flag4 = False
            a = p.anim.anim
            clip = a.name if a is not None else None
            if clip != p._pc_clip:
                p._pc_clip = clip
                if clip in spec.get('clear', ()):
                    p.pc_flag4 = False
                elif clip in spec.get('set', ()):
                    p.pc_flag4 = True

    def _pc_s2_sees(self, catcher):
        """the Season 2 catch under the profile: generic/trigger.xml's `fight`
        on Woody, position room, type always — the watch predicate
        fcn.1003f573 under mode 1 (pcprofile.s2_sight): both room pointers
        set and equal (Pawn.pc_room), neither party's flag 4 — Woody hiding
        or in his hideout's leave clip (the leave step clears it once the
        clip has played, 0x10006ab7), the catcher's pc_flag4. No busy,
        sleep, sneak or animation term."""
        woody = self.woody
        if woody is None or catcher is None:
            return False
        rw, rc = woody.pc_room(), catcher.pc_room()
        if rw is None or rc is None or rw.pid != rc.pid:
            return False
        if woody.hiding or woody.pc_leaving_hideout():
            return False
        return not catcher.pc_flag4

    def can_rottweiler_see_woody(self):
        """GameInfo.CanRottweilerSeeWoody (GameInfo.cs:181-192), the Classic
        detection predicate. Pure zone containment; the Bed special case swaps
        the sleep term for a movement term."""
        rott = self.pawns.get('Rottweiler')
        woody = self.woody
        if rott is None or woody is None:
            return False
        # both branches of the original require ActionManager.CurrentAction
        # (GameInfo.cs:183, 187): ActiveAction is first assigned by the
        # StartAction after DelayStart (ActionManager.cs:103-110, 169) and
        # never nulled again — so no detection during the 1.5 s DelayStart,
        # nor for a manager that never starts (no actions / frozen at start)
        routine = next((r for r in self.routines if r.pawn is rott), None)
        if routine is None or not routine.actions:
            return False
        if not routine.started and not (pcprofile.is_pc()
                                        and pcprofile.sees_while_busy(woody.nfh2)):
            return False
        # (the PC's Season 1 catch is the state function's rooms test —
        # fcn.00436bb0: Woody's and the neighbour's rooms, his pause byte
        # +0x78, the hideout flag 4 by fcn.0043c2b0 — from the first tick of
        # play, his script's start job or not)
        if pcprofile.is_pc() and pcprofile.s2_sight(woody.nfh2):
            return self._pc_s2_sees(rott)
        if not self._detect_common(rott):
            return False
        it = routine.item if routine else None
        if pcprofile.is_pc() and pcprofile.sees_while_busy(woody.nfh2):
            # the PC neighbour sees Woody whatever he is doing, except from
            # inside his hideout: 109's bed carries `neighbor_hideout`, and a
            # walking Woody's noise 1 wakes him there while a sneaking one's 0
            # does not (pcprofile.sees_while_busy())
            # (the bed is flag 4 — the neighbour in it is out of the
            # catch, fcn.00436bb0 via fcn.0043c2b0 — and a walking Woody's
            # noise wakes him out of it: World._pc_bed_noise)
            return not rott.pc_bed
        # Rottweiler.CanSeeWoody defers to the primary behavior
        # (Rottweiler.cs:1218-1221)
        if rott.behaviors and not rott.behaviors[0].can_see_woody():
            return False
        if it is not None and it.name == 'Bed':
            moving = woody.state in (woody.WALK, woody.DOOR_CLIMB,
                                     woody.DESCEND, woody.ITEM_CLIMB)
            return moving                 # the Bed case demands Velocity > 0
        return not rott.is_sleeping

    def can_mother_see_woody(self):
        """GameInfo.CanMotherSeeWoody (GameInfo.cs:194-199): the neighbour's
        non-Bed chain, for the Mother; Mother.CanSeeWoody defers to level
        behaviors, which are not ported (default true)."""
        mother = self.pawns.get('Mother')
        if mother is None or self.woody is None:
            return False
        # ActionManager.CurrentAction != null (GameInfo.cs:196), as above
        routine = next((r for r in self.routines if r.pawn is mother), None)
        if routine is None or not routine.actions or not routine.started:
            return False
        if pcprofile.is_pc() and pcprofile.s2_sight(self.woody.nfh2):
            return self._pc_s2_sees(mother)
        if pcprofile.is_pc() and pcprofile.sees_while_busy(self.woody.nfh2):
            return self._detect_common(mother)
        # Mother.CanSeeWoody defers to the primary behavior (Mother.cs:103-106)
        if mother.behaviors and not mother.behaviors[0].can_see_woody():
            return False
        return self._detect_common(mother) and not mother.is_sleeping

    def _catch(self, catcher=None):
        """GameInfo.OnNeighborCaughtWoody / OnMotherCaughtWoody + FinishGame +
        the catcher's HitWoody urgent run (Mother.OnCaughtWoody calls
        HitWoody too, Mother.cs:108-111) +
        RoutineActionHitWoody.OnActionStarted."""
        import random
        # gotCaught is the neighbour's flag alone: every caller of
        # OnNeighborCaughtWoody sets it first (GameInfo.cs:216-218,
        # Pawn.cs:370-372, 1228-1230); OnMotherCaughtWoody's callers do not
        # (cs:222-224), so a Mother's catch ends the game with gotCaught
        # false. caught_by is the port's own record of who did it (the
        # runner / the recorder read it; no game rule hangs off it)
        catcher = catcher or self.pawns.get('Rottweiler')
        if os.environ.get('NFH_NO_CATCH'):
            # a harness switch (tools/pcoracle: the originals run with their catch stubbed — NFH2's
            # predicate fcn.1003f573, NFH1's rooms test at 0x436d2c — so a plan runs its whole length and
            # every would-be catch is logged; the port's replay of such a run must go on the same way):
            # the catch is recorded once a second and not played — no game rule reads would_catch
            lst = getattr(self.game, 'would_catch', None)
            if lst is None: lst = self.game.would_catch = []
            if not lst or self.time - lst[-1][0] >= 1.0:
                lst.append((round(self.time, 2), catcher.role if catcher is not None else 'Rottweiler'))
                print('WOULD CATCH t=%.2f by %s' % lst[-1], flush=True)
            return
        if os.environ.get('NFH_CATCH_TRACE'):
            import traceback
            w = self.woody
            rt = next((r for r in self.routines if r.pawn is catcher), None)
            print('CATCH t=%.2f by %s woody(zone=%s state=%s sneak=%s hiding=%s warp=%s anim=%s) catcher(zone=%s state=%s warp=%s item=%s rstate=%s anim=%s)' % (
                self.time, getattr(catcher, 'role', None),
                w.zone.pid if w and w.zone else None, getattr(w, 'state', None), getattr(w, 'sneaking', None), getattr(w, 'hiding', None), getattr(w, 'is_warping', None), w.anim.anim.name if w else None,
                catcher.zone.pid if catcher and catcher.zone else None, getattr(catcher, 'state', None), getattr(catcher, 'is_warping', None),
                rt.item.name if rt and rt.item else None, rt.state if rt else None, catcher.anim.anim.name if catcher else None), flush=True)
            traceback.print_stack(limit=6)
        if catcher is None or catcher.role == 'Rottweiler':
            self.game.got_caught = True
        self.game.caught_by = catcher.role if catcher is not None else 'Rottweiler'
        self.game.won = False             # GameInfo.cs:325/335
        self._respawning = False
        if pcprofile.is_pc() and self.game.lives > 1:
            # the PC profile's lives: the beating plays, then Woody respawns
            # and the neighbour resumes (docs/PC_FIDELITY.md 2.5); the last
            # life has no respawn — the catch fiber's case 4 skips the fall
            # on status +0x14 at 1 (fcn.1004012a, 0x1000634d) and case 5
            # ends the level (fcn.10042471, 0x100424dc)
            self._respawning = True
            self._last_catcher = catcher
            if pcprofile.s2_respawn(self.woody.nfh2):
                # the fiber heads Woody's queue up to its case 5, and the
                # catch's flag 0x10000 bars both behaviours meanwhile
                # (_pc_catch_barred); the life goes at the landing's end
                self._pc_catch_seq = True
                self.woody.input_locked = True
            else:
                self.game.lives -= 1
        elif pcprofile.is_pc() and self.game.lives > 0 \
                and pcprofile.s2_respawn(self.woody.nfh2):
            # the Season 2 last life runs the same fiber: case 4 skips the
            # fall (fcn.1004012a at 0x1000634d) and case 5 takes the life
            # and ends the level (_pc_lives_out); the level runs on until
            # then, its completion check with it (_pc_s2_check)
            self._last_catcher = catcher
            self._pc_catch_seq = True
            self.woody.input_locked = True
            self._play_jingle('caught')       # PlayCaughtMusic (cs:329/339)
        else:
            if pcprofile.is_pc() and self.game.lives > 0:
                self.game.lives -= 1          # fcn.10042471 on the last life
            self._finish_game()               # FinishGame (cs:326/336)
            self._play_jingle('caught')       # PlayCaughtMusic (cs:329/339)
        woody = self.woody
        # Woody.PlayFearAnimation(catcher): face whoever caught him
        fear = woody.fear_left if catcher.sprite.x < woody.sprite.x \
            else woody.fear_right
        pc_fear = 'PCFear1' if catcher.sprite.x > woody.sprite.x else 'PCFear3'
        if pcprofile.s2_respawn(woody.nfh2) and woody.anim.has(pc_fear):
            # the catch fiber's case 1 (0x100064fe-0x1000651e): fear1 when
            # the catcher's x is the greater, else fear3 — the action's
            # frames, then its actornextanim loop until the fight hides him
            # (tools/pcref/pc_respawn_s2.py fear_anims)
            def fear_loop(name=pc_fear + 'Loop'):
                if not woody.sprite.hidden and woody.anim.has(name):
                    woody.anim.play_looping(name)
            woody.anim.play_sequence([pc_fear], on_end=fear_loop, as_sequence=False)
        elif woody.anim.has(fear):
            woody.anim.play_single(fear)
        woody.steps = []
        woody.state = woody.IDLE
        # Rottweiler.OnCaughtWoody / Mother.OnCaughtWoody dispatch the
        # behavior hook before HitWoody (Rottweiler.cs:1223-1239)
        for b in catcher.behaviors:
            b.on_caught_woody()
        # HitWoody: stop the routine, walk to Woody, then the hit
        for r in self.routines:
            if r.pawn is catcher:
                r.frozen = True           # ActionManager.Freeze in the action
        # HitWoody's StopCurrentAction (Rottweiler.cs:1088) drops the move
        # in progress with its arrival — the routine's use must not start
        # under the hit
        was_running = catcher._pc_gait() == 'run'
        saved_run = catcher.pc_run
        pc_approach = self._pc_catch_approach(catcher, was_running)
        catcher.steps = []
        catcher.on_arrive = None
        catcher.in_urgent = False         # HitWoodyAction.Urgent = false

        def hit():
            self._hit_watches = [w for w in self._hit_watches
                                 if w[4] is not hit]
            if pc_approach is not None:
                # the fight fiber's case 1 puts his gait back (0x10007034)
                catcher.pc_run = saved_run
                catcher.in_urgent = False
            # RoutineActionHitWoody.OnActionStarted (cs:24-33) opens with
            # Owner.PauseMovement: nothing integrates or arrives from here
            # on — a door descent in progress would otherwise land on the
            # floor and hand the walk's arrival to the stopped routine
            catcher.movement_paused = True
            catcher.velocity = (0.0, 0.0)
            catcher.steps = []
            catcher.on_arrive = None
            catcher.state = catcher.IDLE
            seqs = [q for q in catcher.hit_action.get('sequences', [])
                    if all(catcher.anim.has(a) for a in q)]
            # MoveToEmptySpace (Rottweiler.cs:1156-1203, Mother.cs:142): the
            # catcher snaps onto Woody's exact position — the hit sheets are
            # anchored there, not at the catcher's own floor line (his
            # PlayerHeightDelta differs) — then backs off the nearest flat
            # door of his zone by MinDistanceToNearestDoor. Only the
            # Rottweiler does this: RoutineActionMotherHitWoody never calls
            # MoveToEmptySpace (RoutineActionMotherHitWoody.cs:24-32,
            # Mother.cs:142 has no caller) — the Mother beats from where
            # her walk stopped
            if catcher.role == 'Rottweiler':
                self._move_to_empty_space(catcher)
            woody.sprite.hidden = True    # the hit sheets contain Woody
            if seqs:
                # GetRandomSequence's thresholds on Range(0,100) weight the
                # four sets 26/25/25/24 (RoutineActionHitWoody.cs)
                num = random.randrange(0, 100)
                pick = 0 if num <= 25 else 1 if num <= 50 else \
                    2 if num <= 75 else 3
                fight = pcprofile.S2_FIGHT_TICKS.get(catcher.role) \
                    if pcprofile.s2_respawn(woody.nfh2) else None
                catcher.anim.play_sequence(seqs[min(pick, len(seqs) - 1)],
                                           on_end=None if fight else self._after_hit)
                if fight:
                    # the PC's `fight` is one DoActions job (the catch
                    # fiber's cases 2-3 wait on Woody's fly_away): its end
                    # is the fiber's case 4 (pcprofile.S2_FIGHT_TICKS)
                    self.call_later(fight / float(pcprofile.S2_TICK_HZ), self._after_hit)
            else:
                self._after_hit()
        # HitWoodyAction serializes Urgent=false — the catcher walks over
        catcher.in_urgent = False
        if pc_approach is not None:
            # the PC's approach (the fight fiber's case 0): to the point 70 px
            # short of Woody, at the run when it lies more than 80 px off
            x, run = pc_approach
            if run:
                catcher.in_urgent = True
                catcher.pc_run = True
            if abs(x - catcher.sprite.x) < 1e-6 \
                    or not catcher.goto_zone(woody.zone, x, on_arrive=hit):
                hit()
            return
        # StartAction (ActionManager.cs:146-155) walks only when the action
        # is not already at its location: RoutineActionHitWoody's test is
        # the x distance to Woody against MaximumPawnDistanceToAction
        # (RoutineActionHitWoody.cs:15-18; 0.8 in the levels' data) — a
        # catch at the foot of a door starts the hit where the pawn stands
        maxd = catcher.hit_action.get('max_distance') or 0.03
        if abs(catcher.sprite.x - woody.sprite.x) <= maxd:
            hit()
        elif catcher.goto_zone(woody.zone, woody.sprite.x, on_arrive=hit):
            # MoveToAction: the walk ends the frame the distance drops under
            # MaximumPawnDistanceToAction (RoutineActionMove.Finished,
            # cs:39-40), 0.8 in the data — well short of Woody himself
            self._hit_watches.append((catcher, woody, maxd, False, hit))
        else:
            hit()

    def _pc_catch_approach(self, catcher, was_running):
        """the Season 2 catcher's walk to Woody under the profile, (x, run)
        or None: the `fight` behaviour's start (0x1003d4d3 -> fcn.10007238)
        pushes a fiber on the catcher (vtable 0x100ab36c, its step
        0x10006e9f) whose case 0 keeps his gait (+0x3c into +0x10) and walks
        him (fcn.10006d0a) to 70 px short of Woody on the side he comes from,
        inside the room's path (0x10006da1-0x10006de1), on the gait 2 when
        that point lies more than 80 px off and his gait was the walk
        (0x10006dec-0x10006df6); case 1 puts the gait back and the fight
        follows. None off the profile's Season 2 or across rooms"""
        woody = self.woody
        if not pcprofile.is_pc() or woody is None or not pcprofile.s2_respawn(woody.nfh2):
            return None
        z = catcher.zone
        if z is None or woody.zone is None or z.pid != woody.zone.pid \
                or getattr(z, 'pc_room', None) is None:
            return None
        pr = z.pc_room
        cx = pc_room_x(z, catcher.sprite.x)
        wx = pc_room_x(z, woody.sprite.x)
        if cx < wx:
            tx = max(pr['x1'] + 70, wx) - 70
        else:
            tx = min(pr['x2'] - 70, wx) + 70
        w = (pr['x2'] - pr['x1']) or 1.0
        x = z.left + (tx - pr['x1']) * (z.right - z.left) / w
        return x, (was_running or abs(tx - cx) > 80)

    def _move_to_empty_space(self, catcher):
        """Rottweiler.MoveToEmptySpace (Rottweiler.cs:1156-1203); Mother's
        copy is identical. No flat door in the zone means no reposition."""
        woody = self.woody
        door = None
        best = None
        for d in self.level.doors:
            if d.should_walk_up:
                continue
            if catcher.zone is None or d.zone != catcher.zone.pid:
                continue
            dist = ((woody.sprite.x - d.x) ** 2
                    + (woody.sprite.y - d.y) ** 2) ** 0.5
            if best is None or dist < best:
                best, door = dist, d
        if door is None:
            return
        catcher.sprite.x = woody.sprite.x
        catcher.sprite.y = woody.sprite.y
        dx = woody.sprite.x - door.x
        if abs(dx) < catcher.min_door_distance:
            catcher.sprite.x += catcher.min_door_distance \
                * (1.0 if dx >= 0 else -1.0)

    def _after_hit(self):
        """the beating's end: the ending in the mobile game, a respawn under
        the PC profile's lives; the Season 2 last life's case 4 skips the
        fall and leaves case 5 to the next tick (the fiber's state 5 set at
        0x10006405, its return not done). Nothing once the level has ended
        under the beating (_pc_s2_success)"""
        if self.game.ended:
            return
        if getattr(self, '_respawning', False):
            self._respawn()
        elif self._pc_catch_seq:
            self.call_later(1.0 / pcprofile.S2_TICK_HZ, self._pc_lives_out)
        else:
            if self.woody is not None and pcprofile.s1_jingles(self.woody.nfh2):
                # the PC's second jingle of a catch: the beating's state 1
                # turns 2, or 5 with the quota reached (pcprofile.S1_JINGLES)
                self._play_jingle(pcprofile.S1_JINGLES[5 if self.game.won else 2])
            self._finish_animation_ended()

    def _respawn(self):
        """PC profile only (docs/PC_FIDELITY.md 2.5): Woody reappears, the
        catcher goes back to his routine, the clock and the tricks stay as
        they are. Season 2 (pcprofile.s2_respawn) is the catch fiber's case
        4: the room of fcn.10005f58 (_pc_respawn_zone), the middle of its
        path — x the two ends' mean, 0x10006330-0x1000634a — where the
        `respawn` action lands him from 900 px up (its translation, ticks
        0-5), and the action's job holds his queue until case 5
        (_pc_landing_tick, _pc_respawn_landed); without a room, the level
        entrance"""
        self._respawning = False
        w = self.woody
        catcher = getattr(self, '_last_catcher', None)
        z_pc = self._pc_respawn_zone() if self._pc_catch_seq else None
        if w is not None:
            w.sprite.hidden = False
            w.frozen = False
            w.movement_paused = False
            w.input_locked = z_pc is not None
            w.steps = []
            w.on_arrive = None
            w.state = w.IDLE
            w.hiding = False
            if z_pc is not None:
                pr = z_pc.pc_room
                x_pc = (pr['x1'] + pr['x2']) // 2
                w.sprite.x = z_pc.left + (x_pc - pr['x1']) * (z_pc.right - z_pc.left) \
                    / float((pr['x2'] - pr['x1']) or 1)
                w.pos_snap = True
                w.zone = z_pc
                # 900 px above the path (0x10006336) and unseen on the tick
                # of case 4 — the fight left him `inv` (objnextanim)
                w.sprite.y = w.floor_y(z_pc) + pcprofile.S2_RESPAWN_FALL[2] \
                    / pcprofile.PX_PER_UNIT
                w.sprite.hidden = True
                self._pc_landing = {'t': 0.0, 'base': w.floor_y(z_pc), 'started': False}
            else:
                loc = self.level.entrance_location
                if loc:
                    w.sprite.x, w.sprite.y = loc
                    w.pos_snap = True      # a legal snap for the continuity invariant
                    z = self.level.zone_at(loc[0], loc[1])
                    if z is not None:
                        w.zone = z
            if z_pc is None:
                for name in ('switch_to_stand', 'stand'):
                    if hasattr(w.anim, name):
                        getattr(w.anim, name)()
                        break
        if catcher is not None:
            catcher.movement_paused = False
            catcher.state = catcher.IDLE
            catcher.steps = []
            catcher.on_arrive = None
            for r in self.routines:
                if r.pawn is catcher:
                    r.unfreeze()
        self.game.got_caught = False
        if z_pc is None and self._pc_catch_seq:
            self._pc_respawn_landed()

    def _pc_landing_tick(self, dt):
        """the `respawn` action's job on Woody's queue, from the catch
        fiber's case 4 (tick 0) to case 5: its first update the tick after
        the push (fcn.10049246 without a first run) sets the animation
        (`PCRespawn`, tools/pcref/pc_respawn_s2.py: generic/anims.xml's
        38 frames on the remaster's W_Landing sheet, a frame a tick), each
        tick of its count the translation (fcn.100015c4: the base plus
        destination * (count - start) / (end - start), integer division,
        for a count in (start, end] — S2_RESPAWN_FALL), and the job done
        (S2_RESPAWN_ACTION_TICKS) the fiber's case 5 runs"""
        ld = self._pc_landing
        w = self.woody
        if ld is None or w is None:
            return
        ld['t'] += dt
        k = int(ld['t'] * pcprofile.S2_TICK_HZ + 1e-6)
        if k >= 1 and not ld['started']:
            ld['started'] = True
            w.sprite.hidden = False
            if w.anim.has('PCRespawn'):
                w.anim.play_single('PCRespawn')
        start, end, dest = pcprofile.S2_RESPAWN_FALL
        count = max(0, k - 1)
        moved = dest if count > end else (dest * (count - start)) // (end - start) \
            if count > start else 0
        y = ld['base'] + (dest - moved) / pcprofile.PX_PER_UNIT
        if y != w.sprite.y:
            w.sprite.y = y
            w.pos_snap = True      # the translation's step, not a walk
        if k >= pcprofile.S2_RESPAWN_ACTION_TICKS:
            self._pc_landing = None
            w.sprite.y = ld['base']
            self._pc_respawn_landed()

    def _pc_respawn_zone(self):
        """fcn.10005f58, the room the catch fiber's case 4 drops Woody into:
        every room of the level in the order of its map (the names' — the
        iterator fcn.1004018d, the UTF-16 compare fcn.10058390) scores 50
        with more than one <neighbor> record (0x1000610c: 0 with one), 101
        more with an object flagged `hideout` in it (0x100060b7; Loader.dll
        maps the name to 0x40 at 0x10009e4e — PCRoom `hideout`), 50 less
        with a `bad` actor (0x8000, 0x10009ff2: the neighbour's and the
        Mother's generic record) in the room and in his hideout (flag 4,
        0x100060a0) and 10000 less with one out of it (0x10006139); the
        first room scoring above 0 and above every earlier one is taken
        (0x1000613f). An actor counts in the room its pointer names
        (fcn.10040a7d, Pawn.pc_room)"""
        best, score = None, 0
        bad = [p for p in (self.pawns.get('Rottweiler'), self.pawns.get('Mother'))
               if p is not None]
        for z in sorted((z for z in self.level.zones if z.pc_room is not None),
                        key=lambda z: z.pc_room['room']):
            pr = z.pc_room
            s = 50 if len(pr.get('nb') or ()) > 1 else 0
            if pr.get('hideout'):
                s += 101
            there = [p for p in bad if p.pc_room() is z]
            if any(p.pc_flag4 for p in there):
                s -= 50
            if any(not p.pc_flag4 for p in there):
                s -= 10000
            if s > score:
                best, score = z, s
        return best

    def _pc_respawn_landed(self):
        """the catch fiber's case 5 (0x10006274-0x100062c7), the respawn
        job done: the catch's flag 0x10000 off Woody and fcn.10042471 — the
        life taken, the respawn timer at respawntime (0x100424b6), the
        outline on (0x10042515)"""
        self._pc_catch_seq = False
        self.game.lives -= 1
        self._pc_respawn_left = pcprofile.S2_RESPAWN_TICKS / float(pcprofile.S2_TICK_HZ)
        w = self.woody
        if w is not None:
            w.input_locked = False

    def _pc_lives_out(self):
        """the catch fiber's case 5 on the last life (0x10006274-0x100062c7):
        the catch's flag 0x10000 off Woody and fcn.10042471 — status +0x14 at
        1 (fcn.1004012a, 0x10042483), the life taken and vf34(0)
        (0x100424d8-0x100424dc): the level ends a failure"""
        if self.game.ending or self.game.ended:
            return
        self._pc_catch_seq = False
        self.game.lives -= 1
        self.game.won = False
        self._finish_game()
        self._finish_animation_ended()

    def _pc_catch_barred(self):
        """the Season 2 catch is the catchers' `fight` behaviour on Woody and
        Woody's `die` on them (generic/trigger.xml); both predicates (slot 4
        of the vtables 0x100b0eec / 0x100b0e8c, fcn.1003d526 / fcn.1003cd8e)
        refuse while the catch's flag 0x10000 is on the behaviour's actor
        (0x1003d6b5 / 0x1003cf1d: set by both behaviours' starts,
        0x1003d4bf / 0x1003cd27, cleared off Woody by the fiber's case 5)
        and while the respawn timer runs with Woody a party (0x1003d5f9,
        0x1003d646 / 0x1003ce61, 0x1003ceae)"""
        return self._pc_catch_seq or self._pc_respawn_left > 0.0

    def pc_outlined(self):
        """GFXEngine's flag +0x39 on Woody's sprite: on at case 5
        (0x10042515), off when the level update's countdown reaches 0
        (0x10044765) — the respawn timer's span"""
        return self._pc_respawn_left > 0.0

    def blow_whistle(self):
        """the dog whistle's icon pressed (114's IT_Dogwhistle from the
        study's DeskDrawer: Item.OnIconPressed's WakeAlerter, Item.cs:
        2190-2195 — the DirectUse clip and every Alerter woken; under the
        profile Woody's `dogwhistle`, _pc_whistle); False without a whistle"""
        if self.woody is None:
            return False
        for entry in self.inventory.items:
            src = self.level.items.get(entry.get('item')) if entry.get('item') else None
            if src is None or not src.wake_alerter_flag:
                continue
            if pcprofile.is_pc() and src.pc_whistle_pet \
                    and entry.get('type') not in src.pc_woody_secs:
                continue
            self.icon_pressed(entry)
            return True
        return False

    def _finish_game(self):
        """GameInfo.FinishGame (GameInfo.cs:358-371), shared by every ending:
        the neighbour drops the cake, Woody freezes and his input locks, the
        description bubble closes, GameEnding, the camera snaps to Woody and
        freezes, and the score is computed right here (CalculateScore)"""
        rott = self.pawns.get('Rottweiler')
        if rott is not None:
            rott.holding_cake = False     # Rottweiler.SetHoldCake(false), cs:362
        w = self.woody
        if w is not None:
            self._freeze_woody()          # Woody.Freeze, cs:364
            w.input_locked = True         # cs:365
        if self.hud is not None:
            self.hud.show_description = False   # cs:366
        self.game.ending = True           # cs:367
        if self.snap_camera is not None:
            self.snap_camera()            # SnapToWoodyImmediate, cs:368
        self.camera_frozen = True         # GameCamera.Freeze, cs:369
        if not self._pc_board_score:
            self._score()                 # CalculateScore, cs:370

    def _freeze_woody(self):
        """Woody.Freeze (Woody.cs:993-997): Frozen — the click gate of
        CheckMouseClick (Woody.cs:637) and the alerter flinch's gate
        (Woody.cs:1040) — plus PauseMovement. The port also drops his path:
        the original keeps it and resumes it once the finish pose's stand
        switch runs ContinueMovement (PawnAnimationController.cs:97) — a
        walk under the score screen this port does not reproduce."""
        w = self.woody
        w.frozen = True
        w.movement_paused = True
        if not w.is_warping:              # a pass in flight completes as is
            w.steps = []
            w.state = w.IDLE

    def _freeze_pawn(self, pawn):
        """Rottweiler.Freeze / Mother.Freeze (Rottweiler.cs:1095-1099,
        Mother.cs:136-140): SwitchToStandAnimation, then PauseMovement — the
        pawn's own freeze, not ActionManager.Freeze: the routine keeps
        ticking on a pawn that cannot move"""
        st = pawn._stand_name()
        if st:
            pawn.anim.play_looping(st)
        pawn.movement_paused = True

    def _finish_animation_ended(self):
        """GameInfo.FinishAnimationEnded (GameInfo.cs:343-356): GameEnded
        (the score board, HUD.DrawScore cs:731), every active sleep bar is
        disabled, and the three pawns freeze"""
        if self._pc_clock_end is None:
            self._pc_clock_end = self.time
        if self._pc_board_score:
            # the PC's Season 2 board: the level-end status of the triumph's
            # end (fcn.1004256d), its time that tick's (_win)
            self._pc_board_score = False
            if self.woody is not None:
                self.woody.anim.time_scale = 1.0
            self._score()
        self.game.ended = True
        # DisableAllProgressBars (cs:346, 535-541) -> ProgressBar.
        # DisableProgressBar on every subscribed (active) bar (cs:303-307)
        for pb in self.progress_bars:
            pb.disable()
        if self.woody is not None:
            self._freeze_woody()          # cs:347
        for role in ('Rottweiler', 'Mother'):
            p = self.pawns.get(role)      # cs:348-355
            if p is not None:
                self._freeze_pawn(p)

    def _score(self):
        """GameInfo.CalculateScore (GameInfo.cs:392-431, called from
        FinishGame at cs:370): the arithmetic lives in
        GameState.calculate_score; this hands it the two live inputs the
        original reads off other objects — Rottweiler.AngryCountTicks
        (cs:396-398, 416) and Woody.NFH2Path (cs:394)"""
        rott = self.pawns.get('Rottweiler')
        if pcprofile.is_pc():
            self.game.pc_min_rating = pcprofile.min_rating(self.level.name)
        self.game.calculate_score(
            rott.angry_count_ticks if rott is not None else 0,
            nfh2=self.woody.nfh2 if self.woody is not None else False,
            elapsed=self.time)
        if self.on_score_computed is not None:
            self.on_score_computed()      # Level.SaveScore (cs:409/429)

    def _time_up(self):
        """GameInfo.Update's clock arm (GameInfo.cs:241-249): TimeUp = true,
        then FinishGameOnHUDClick — Won is NOT touched, so a player who
        reached WinningTricksCount and let the clock run out still gets the
        success jingle and the EXCELLENT/GOOD/PASSED band (CalculateRating
        checks Won before TimeUp, cs:438-465)"""
        self.game.time_up = True
        self.finish_game_on_hud_click()

    def finish_game_on_hud_click(self):
        """GameInfo.FinishGameOnHUDClick (GameInfo.cs:373-390): FinishGame,
        Woody's win/lose animation, the neighbour and the Mother freeze,
        then the outcome jingle by Won — PlaySuccess(Perfect) or the failed
        music. GameEnded comes only from FinishAnimationEnded, at the end
        of the finish pose. The original shows the ExitConfirmation dialog
        first on an exit door (Pawn.cs:1378-1383) — the menu widgets are
        not modelled, so the pass ends the level directly."""
        g = self.game
        self._finish_game()               # cs:375
        self._play_finish_animation()     # cs:376
        for role in ('Rottweiler', 'Mother'):
            p = self.pawns.get(role)      # cs:377-381
            if p is not None:
                self._freeze_pawn(p)
        if self.woody is not None and pcprofile.s1_jingles(self.woody.nfh2):
            # the PC's table: 5 success, 4 time's up (pcprofile.S1_JINGLES)
            self._play_jingle(pcprofile.S1_JINGLES[5 if g.won else 4])
        elif g.won:                       # cs:382-389
            self._play_jingle('success_perfect'
                              if g.final_viewer_rating >= 100 else 'success')
        else:
            self._play_jingle('failed')

    def _play_finish_animation(self):
        """Woody.PlayFinishAnimation (Woody.cs:1104-1128): mid-door-pass the
        finish waits for the arrival (ShouldPlayFinish, replayed at
        OnDoorEnterAnimationFinished, Woody.cs:490-493); hiding, Woody
        leaves the spot first and the finish rides the leave animation's
        blocking end (OnBlockingAnimationEnded, Woody.cs:331-334); else
        IsPlayingFinish and WinAnimation / LoseAnimation by Won, whose end
        is FinishAnimationEnded (Woody.cs:325-327). Both deferrals also
        stamp LastInputTime."""
        w = self.woody
        if w is None:
            return False
        if w.is_warping:                  # IsPassingDoor(), cs:1106-1111
            self.should_play_finish = True
            self._last_input_time = self.time
            return True
        if w.hiding:                      # cs:1112-1118
            self.should_play_finish = True
            self._last_input_time = self.time
            w.unhide()                    # -> HideItem.Leave -> LeaveAnimation
            # the leave animation is a blocking single: its end replays the
            # finish (OnBlockingAnimationEnded, Woody.cs:331-334)
            if w.anim.mode == 'single':
                w.anim.on_end = self._play_finish_animation
                w.anim.as_sequence = False
            else:
                self._play_finish_animation()
            return True
        self.should_play_finish = False
        self.is_playing_finish = True     # cs:1119
        name = w.win_animation if self.game.won else w.lose_animation
        if name and w.anim.has(name):     # cs:1120-1127
            if self._pc_board_score and self.game.won:
                # the PC's `triumph` and the board at its end (_win): the
                # mobile's win clip at the pace that lasts it
                mobile = w.anim.sequence_seconds([name])
                if mobile > 0.0:
                    w.anim.time_scale = pcprofile.Paced(mobile / (pcprofile.S2_WON_TICKS / float(pcprofile.S2_TICK_HZ)))
            w.anim.play_sequence([name],
                                 on_end=self._finish_animation_ended,
                                 as_sequence=False)
            return True
        # the original throws on a missing pose (no data does); the port
        # ends the game at once instead of parking it
        self._finish_animation_ended()
        return False

    def pc_end_after(self, event, item=None):
        """the StopMsg a level class posts after a step that skips its own
        (flag 1, PCStopSkip) — fcn.0047c6c0 with the check callback
        fcn.0047bc90, which sets the level's +0x8a (read by fcn.00436bb0 on the
        tick): 'rush' as the toilet rush's business ends (102's grabpaper,
        105's and 106's puke), 'use' as his use of the named station ends
        (106's towel case after the bath or the towel, 114's hat after the
        medal box), 'reaction' as the trick's own reaction ends (112's skate:
        back in, wheeze, the shout), 'tool' as a sound fixing tool's shout at
        the target ends (110's burning barbecue: the extinguish and
        shout0_medium); tools/pcref/pc_reactions.py END_AFTER"""
        hook = self._pc_end_hook
        if hook is None:
            return
        it, spec = hook
        if (event == 'rush' and spec == 'rush') \
                or (event == 'reaction' and spec == 'reaction' and item is it) \
                or (event == 'tool' and spec == 'tool') \
                or (event == 'use' and item is not None and item.name == spec):
            self._pc_end_hook = None
            self._pc_end_check = True

    def _pc_s1_success(self, end_check):
        """the PC's Season 1 success (game.exe fcn.00436bb0, state 5; docs/
        PC_VERIFICATION.md "The level's end"): with every trick fired the
        level runs on — the catch on sight checked first, as the state
        function does — until a StopMsg sets the check flag +0x8a
        (fcn.0047bc90: the last fire's list after its shout, 0x47bfdd), and
        the win plays on that tick, where the mobile starts its 2.5 s wait at
        the pay; a last trick whose step has no StopMsg (PCStopSkip) waits
        for its level class's own (PCEndAfter, pc_end_after). False where
        the mobile's rule stays: the Season 2 profile, the mobile one and a
        forced win"""
        if not pcprofile.is_pc() or self.woody is None or self.woody.nfh2 \
                or self.game.win_immediate:
            return False
        last = self._pc_last_fire
        if last is None or (last.pc_stop_skip and not last.pc_end_after):
            return False
        if end_check:
            self.game.ending = True
            self._win()
        return True

    def _pc_s2_check(self):
        """the PC's Season 2 level update runs its completion check
        (fcn.10041086, 0x100447f8) after its watch walker (fcn.1003fc90,
        0x100445f1) on every tick, a sight or a catch on that tick or not —
        the mobile's chain (GameInfo.cs:212-236) reaches the win only past
        both sights. A no-op off the PC's Season 2 (_pc_s2_success)"""
        if not self.game.ending and self.game.all_done():
            self._pc_s2_success()

    def _pc_s2_success(self):
        """the PC's Season 2 completion (GameLogic.dll): the level update's
        status tick (0x10044710-0x100447f1) calls fcn.10041086 at 0x100447f8
        every tick, which succeeds while the scene flag +0x6e is clear and
        done == reachable (status +0xc / +0x10, the credits' count,
        fcn.1000140b -> fcn.100522e6): the tick the last reaction's scene
        ends (pc_scene_start) — the level runs on until then, its time
        with it (the status's count +0x24, 0x100447df). The success: the
        camera on Woody (the level's slot 0x40, `woody`), the neighbour and
        the Mother frozen (flag 0x100000, fcn.100450bf), Woody's `won`
        (fcn.100409f8 / fcn.1004000a) — _win; with Woody under a catch (its
        flag 0x10000, fcn.100450dc at 0x1004114b: from the catch to the
        fiber's case 5) the level ends there and then instead — vf34(1)
        (0x10041159-0x10041162) past the freeze and the `won`: the board, the
        fiber's rest unrun. Either way the level ends a success, vf34's byte
        (fcn.1004256d: the end message's +4, 0x100425ce-0x100425d1), a catch
        before it or not. False where the mobile's rule stays: Season 1, the
        mobile profile, a forced win"""
        if not pcprofile.is_pc() or self.woody is None or not self.woody.nfh2 \
                or self.game.win_immediate:
            return False
        if self._pc_scene:
            return True
        self.game.ending = True
        self.game.won = True
        if self._pc_catch_seq:
            self._pc_catch_seq = False
            self._respawning = False
            self._pc_landing = None
            self._hit_watches = [x for x in self._hit_watches
                                 if x[1] is not self.woody]
            self._pc_board_score = True
            self._finish_game()
            self._play_jingle('success_perfect')   # as _win's
            self._finish_animation_ended()
            return True
        self._win()
        return True

    def _win(self):
        """GameInfo.PlayWinAnimations (GameInfo.cs:304-313): FinishGame,
        Woody's win animation, only the Rottweiler freezes here (the Mother
        keeps moving until FinishAnimationEnded, cs:343-356), and
        PlaySuccess(perfect: true) regardless of the rating. The PC's
        Season 2 success (_pc_s2_success) freezes the Mother with him
        (fcn.100450bf(0x100000, 1) on `mother`, 0x10041185), plays Woody's
        `triumph` and shows the board at its end — the score's time read
        there (pcprofile.S2_WON_TICKS)"""
        s2 = pcprofile.is_pc() and self.woody is not None and self.woody.nfh2 \
            and not self.game.win_immediate
        self._pc_board_score = s2
        self._finish_game()               # cs:306
        self._play_finish_animation()     # cs:307
        rott = self.pawns.get('Rottweiler')
        if rott is not None:
            self._freeze_pawn(rott)       # Rottweiler.Freeze, cs:308-311
        mother = self.pawns.get('Mother') if s2 else None
        if mother is not None:
            self._freeze_pawn(mother)
        if s2:
            # (the PC's flag 0x100000 on both: their queues run nothing more
            # — no next step, no icon of it; 201 on the original: the
            # freakout's job done and `won` posted in 3196, the neighbour
            # paused from there, his bubble as it was)
            for p in (rott, mother):
                if p is not None and not p.pc_frozen:
                    self._pc_freeze(p, True)
        if self.woody is not None and pcprofile.s1_jingles(self.woody.nfh2):
            self._play_jingle(pcprofile.S1_JINGLES[5])   # the PC's state 5
        else:
            self._play_jingle('success_perfect')   # cs:312

    def start_music(self, elapsed, clap=True, music_on=True, audio_on=True):
        """IntroAnimation.StartGame's sound side (cs:309-312 ->
        PlayEntranceMusic) with the scene-load clocks `elapsed` seconds in:
        the 15 s PlayLevelMusic Invoke (MusicPlayer.cs:71-80) keeps its
        remainder; `clap` plays the EntranceClap MusicPlayer.Start fired at
        the load (cs:43-47) when nobody did yet. The settings' gates:
        the clap and the track ride Level.MusicEnabled (PlayEffectsMusic
        cs:168-176, PlayMusic cs:90-96), the entrance Level.AudioEnabled
        (IntroAnimation.cs:309-312); the bare viewer passes both True."""
        music, m = self.music_bank, self.level.music
        if music is None or m is None:
            return
        if clap and music_on and m.get('clap'):
            self.play_clap(elapsed)
        if self._pc_music_s1(self.level):
            # the PC's level posts its music from its first update on
            # (_pc_music_tick); the clap holds it as an intermezzo and the
            # track opens as the clap ends
            self._pc_music_on = bool(music_on)
            self._pc_music_poll = 0.0
        elif music_on and m.get('level'):
            self._music_timer = max(0.0, (m.get('delay') or 0.0) - elapsed)
        if audio_on and m.get('entrance'):
            music.play_entrance(m['entrance'])

    def play_clap(self, offset=0.0):
        """MusicPlayer.Start's clap, jingle_levelstart (cs:43-47) `offset`
        seconds in; under the profile's Season 1 the level's first update
        stops the music and posts it as a jingle (game.exe 0x43b245-0x43b259:
        the level's slot 10, fcn.00438690), SFXEngine's intermezzo"""
        m = self.level.music
        if self.music_bank is None or not m or not m.get('clap'):
            return
        if self._pc_music_s1(self.level):
            self.music_bank.stop_music()
            self.music_bank.play_intermezzo(m['clap'], offset=offset)
        else:
            self.music_bank.play_music(m['clap'], loop=False, offset=offset)

    @staticmethod
    def _pc_music_s1(level):
        """the PC's Season 1 music system under the profile"""
        return pcprofile.is_pc() and not getattr(level, '_season2', False) \
            and bool((level.music or {}).get('sets'))

    def pc_music_override(self, name):
        """the level's music override (game.exe: vf20(name, 1) on the level
        state +0x40): `fast` from the pets' alarm on — every level class's
        `noise` case sets it with the noise icon before the run to the pet
        (0x454253, 0x4563c6, 0x458e5c, 0x459b9d, 0x45e430, 0x461597,
        0x46507f, 0x468334, 0x46b4f8, 0x46ece3) — and None as the next case
        comes at the pet (the alarm's list fcn.0047a690 at 0x47a6d5; 105's
        own at 0x46ed53)"""
        self._pc_music_override = name

    def _pc_music_mood(self):
        """the level's mood (+0x3c): `slow` while Woody's walk sneaks — the
        player's walk step sets it with the actor's gait 1 on its first
        update (0x472e90: the job's sneak flag +0x16, 0x472ef2) — and
        `normal` as a walk of his stops (fcn.00472cb0, 0x472d8c), at the
        level's start (0x43bafd) and at the start job's end (fcn.00471570)"""
        wd = self.woody
        if wd is not None and wd.sneaking and wd.state != wd.IDLE:
            return 'slow'
        return 'normal'

    def _pc_music_tick(self, dt):
        """the level update's music post (fcn.00438280): every 12 ticks the
        override, else the mood, as the set's clip with a 500 ms crossfade
        (the message 0x4e0a10, +8 = 500, to the app's music listener)"""
        bank = self.music_bank
        if not self._pc_music_on or bank is None:
            return
        bank.pc_tick()
        self._pc_music_poll -= dt
        if self._pc_music_poll > pcprofile.TIMER_EPS:
            return
        self._pc_music_poll += 12.0 / pcprofile.TICKS_PER_SECOND
        tracks = (self.level.music.get('sets') or {}).get(self._pc_music_set) or []
        mood = self._pc_music_override or self._pc_music_mood()
        i = {'slow': 0, 'normal': 1, 'fast': 2}[mood]
        if i < len(tracks) and tracks[i]:
            bank.pc_track(tracks[i], 500)

    def pc_trick_jingle(self):
        """the PC's jingle of a trick, music/jingle_joke.mp3 (the remaster's
        Joke clip, which MusicPlayer.PlayJokeMusic has no caller for): Season
        1's fire posts it through the jingle message after its face when it
        scores (game.exe fcn.00438690 at 0x47be4f; a fire of no points
        leaves at 0x47bdcf first), Season 2's action plays it on the tick of
        each of its trick records flagged jingle="true", named or not
        (GameLogic.dll fcn.1000140b, 0x10001528-0x1000153f: fcn.10041ffb) —
        Routine.pc_jingles, the stand-ins' credit (PCJingle), the co-actor's
        lift (PCHitJinglesLinked); SFXEngine plays a jingle as an intermezzo,
        the level track held under it (SoundBank.play_intermezzo)"""
        self.pc_jingle_log.append(round(self.time, 2))
        if self.music_bank is None or self.level.music is None:
            return
        name = self.level.music.get('joke')
        if name:
            self.music_bank.play_intermezzo(name)

    def _play_jingle(self, key):
        """MusicPlayer.PlayEffectsMusic: the jingle stops the level track
        (MusicPlayer.cs:143-176)"""
        if self.music_bank is None or self.level.music is None:
            return
        self._music_timer = None
        self._pc_music_on = False        # the level's posts end with it
        name = self.level.music.get(key)
        if name:
            self.music_bank.play_music(name, loop=False)
        else:
            self.music_bank.stop_music()

    def tick_ambient(self, dt):
        """the title-card span: the item/door controllers animate
        (AnimationControllerBase.OnGUI refreshes regardless of the intro,
        cs:172-189) while every actor waits for CanStart
        (IntroAnimation.StartGame, cs:293-299) and the clock holds
        (GameInfo's timer gates on IntroAnimation.Finished, cs:241) — the
        port's world clock starts at StartGame, so the cards phase advances
        only the ambient AnimPlayers"""
        pawn_players = {id(p.anim) for p in self.pawns.values()}
        for p in self.players.values():
            if id(p) not in pawn_players:
                p.tick(dt)

    def tick(self, dt):
        """a frame of the world; the profile's frame count goes on as it
        ends (pcprofile.FRAME: what is started between two frames, a click,
        is before the next one's updates)"""
        pcprofile.FRAME_DT = dt
        try:
            self._tick(dt)
        finally:
            pcprofile.FRAME += 1

    def _tick(self, dt):
        self.time += dt                  # Time.time
        if self.woody is not None and self.woody._pc_take_until is not None \
                and pcprofile.FRAME >= self.woody._pc_take_until:
            # Season 2's pick-up is over on the PC's tick (_woody_try_use)
            self.woody._pc_take_until = None
            self.woody.input_locked = False
        if self.music_bank is not None:
            self.music_bank.tick_intermezzo()
            self._pc_music_tick(dt)
        # PlayLevelMusic's first-run delay (MusicPlayer.cs:88-98); the
        # track loops per the serialized LevelMusicSource flag
        if self._music_timer is not None:
            self._music_timer -= dt
            if self._music_timer <= 0.0:
                self._music_timer = None
                self.music_bank.play_music(
                    self.level.music['level'],
                    loop=self.level.music.get('loop', True))
        # the MonoBehaviour.Invoke queue (GameInfo.InvokeMethodForSetPrime);
        # under the PC profile a wait of whole PC ticks ends on the frame its
        # ticks are reached — k/12 s counted down in 1/60 s steps leaves a
        # +1e-17 residue that cost a 5k+1th frame on 50 of the first 60 k
        # (pcprofile.TIMER_EPS)
        eps = pcprofile.TIMER_EPS if pcprofile.is_pc() else 0.0
        for entry in self._delayed[:]:
            if len(entry) > 2 and entry[2].pc_frozen:
                continue                  # (its owner paused by a scene: _pc_freeze)
            entry[0] -= dt
            if entry[0] <= eps:
                self._delayed.remove(entry)
                entry[1]()
        if self._pc_scene_hold is not None and not self.is_dexterity_on:
            # Woody's mini-game is over: the scene's start goes on — the
            # neighbour's list with it, Woody (and the Mother) paused
            pawn, flags = self._pc_scene_hold
            self._pc_scene_hold = None
            self._pc_freeze(pawn, False)
            if self._pc_scene:
                self._pc_scene_set(True, flags, pawn)
        if self._pc_landing is not None:
            self._pc_landing_tick(dt)
        # the entrance walk (Woody.cs:223-229): the timer runs down, he walks
        # to Level.EntranceLocation, and arrival unlocks the input
        # (OnFinishedEntrance)
        pc_s1 = self._pc_s1_entrance
        if pc_s1 is not None and not self._pc_s1_armed and self.woody is not None:
            # the PC's Season 1 start job: this first tick of play idles it,
            # the walk moves on its third (pcprofile.S1_WOODY_WALK_TICKS)
            self._pc_s1_armed = True
            self._entrance_timer = pcprofile.S1_WOODY_WALK_TICKS / pcprofile.TICKS_PER_SECOND
        elif self._entrance_timer is not None and self.woody is not None:
            # EntranceTimer -= Time.deltaTime in Woody.Update (Woody.cs:225):
            # 0.5 s runs out on the 30th frame (a double's countdown would
            # leave +1e-16 for a 31st)
            self._entrance_timer -= dt
            if self._entrance_timer <= WAIT_EPS:
                self._entrance_timer = None
                self.woody.start_move_flags()   # StartMoveToLocation(0)
                ex, ey = self.level.entrance_location or \
                    (self.woody.sprite.x, self.woody.sprite.y)

                def _entrance_done():
                    # the path's end plays the Hello greeting while the
                    # entrance is unfinished (Pawn.cs:1064-1067); its
                    # blocking end is what unlocks the input
                    # (Woody.OnBlockingAnimationEnded, Woody.cs:304-312)
                    w = self.woody
                    name = w.hello_animation
                    def _unlock():
                        w.input_locked = False
                        w.finished_entrance = True
                        self._entrance_hello = False
                        w.anim.time_scale = 1.0
                    if name and w.anim.has(name):
                        self._entrance_hello = True
                        w.pc1_pose('start')       # (his `start` action's animation: no standing one)
                        if pc_s1 is not None and pc_s1.get('start'):
                            # the PC's start job: the walk done, his `start`
                            # ACTION (PCStart `start`, 10 ticks) and `normal`
                            # — the remaster's greeting at the pace that
                            # lasts it
                            mobile = w.anim.sequence_seconds([name])
                            if mobile > 0.0:
                                w.anim.time_scale = pcprofile.Paced(
                                    mobile * pcprofile.TICKS_PER_SECOND / float(pc_s1['start']))
                        w.anim.play_sequence([name], on_end=_unlock,
                                             as_sequence=False)
                    else:
                        w.input_locked = False
                if not self.woody.goto(ex, ey, on_arrive=_entrance_done):
                    self.woody.input_locked = False
                    self.woody.finished_entrance = True
        elif self.woody is not None and self.woody.input_locked and \
                not self.woody.finished_entrance and \
                not getattr(self, '_entrance_hello', False) and \
                self.woody.state == self.woody.IDLE and not self.woody.steps:
            # an unfinished entrance that has nowhere to walk: unlock as
            # OnFinishedEntrance would (Season 1 only — a FinishedEntrance
            # Woody's lock is StartGame's NFH2 one, lifted by the Entrance
            # single's end, Woody.cs:372-375)
            self.woody.input_locked = False     # OnFinishedEntrance
            self.woody.finished_entrance = True
        self._tick_open_furniture(dt)
        # Woody.Update's dexterity retry (Woody.cs:218-222): the frame after
        # WinDexterity latched DexterityDone (DexterityComponent.cs:369-373),
        # TryUseItem re-runs on the same step — CanWoodyUse now falls
        # through its DexterityDone branch to the unlock and the take
        # (Item.cs:1445-1474, 1482-1507); DexterityAux is the one-shot, which
        # that branch clears again (cs:1463, 1496)
        wd = self.woody
        if wd is not None and wd.dexterity_done and not wd.dexterity_aux \
                and (wd._pc_dex_retry is None or pcprofile.FRAME >= wd._pc_dex_retry):
            if wd._pc_dex_retry is not None:
                wd._pc_dex_retry = None
                wd.input_locked = False
            wd.dexterity_aux = True
            if wd.use_target is not None:
                self._woody_try_use(wd.use_target)
        # the postponed flinch fires once the use chain ends (Woody.cs:232)
        if self.woody is not None and self.woody.postponed_alerter is not None \
                and not self.woody.animations_in_progress:
            it0, self.woody.postponed_alerter = self.woody.postponed_alerter, None
            self.woody_see_alerter(it0)
        # Woody.FindInput's boredom (Woody.cs:612-623): 30 idle seconds
        # play a random stretch/yawn — Season 1 only (the NFH2Path gate)
        w0 = self.woody
        if w0 is not None:
            if w0.state != w0.IDLE or self.game.ending:
                self._last_input_time = self.time
            elif not w0.hiding and \
                    self.time - self._last_input_time > w0.idle_threshold:
                self._last_input_time = self.time
                if not w0.nfh2 and w0.idle_animations:
                    import random
                    name = random.choice(w0.idle_animations)
                    if w0.anim.has(name):
                        w0.anim.play_single(name)
                    # (the PC's idle1 / idle2 leave him in ms2, generic/
                    # objects.xml: no `start` px for the walk after)
                    w0.pc1_pose('ms2')
        # HideDuringWoodyUseAnim rides Woody.Update's itemAux watch
        # (Woody.cs:237-250): hidden while his current animation is the
        # item's use animation, shown again after
        ua = self._woody_use_anim_item
        if ua is not None and self.woody is not None:
            cur = self.woody.anim.anim.name
            if cur == ua.animation and not self._woody_use_anim_hidden:
                self.set_object_hidden(ua, True)
                self._woody_use_anim_hidden = True
            elif cur != ua.animation and self._woody_use_anim_hidden:
                self._woody_use_anim_hidden = False
                self.set_object_hidden(ua, False)
        # every AnimationControllerBase refreshes once per frame (OnGUI's
        # Repaint -> Refresh, AnimationControllerBase.cs:172-189); a pawn's
        # controller is the AnimPlayer its Pawn.tick advances, so the item
        # pass skips those — ticking them here as well ran every pawn
        # animation at twice its FrameRate
        pawn_players = {id(p.anim) for p in self.pawns.values()}
        for p in self.players.values():
            if id(p) not in pawn_players:
                p.tick(dt)
        # RoutineActionMove.Finished for a move toward a pawn (RoutineAction
        # Move.cs:26-41): the x distance to the target under
        # MaximumPawnDistanceToAction — and for a HitPawn, its zone
        # (RoutineActionHitPawn.cs:13-18) — ends the move and starts the
        # action; ActionManager.Update reads it before ProcessMovement
        for w in list(self._hit_watches):
            catcher, target, maxd, same_zone, reach = w
            if catcher.is_warping:
                continue
            if same_zone and (catcher.zone is None or target.zone is None
                              or catcher.zone.pid != target.zone.pid):
                continue
            if abs(catcher.sprite.x - target.sprite.x) < maxd:
                self._hit_watches.remove(w)
                # MoveAction.OnActionStopped: Velocity = 0, PauseMovement
                # (RoutineActionMove.cs:98-103) — the hit takes it from here
                catcher.steps = []
                catcher.on_arrive = None
                catcher.velocity = (0.0, 0.0)
                catcher.state = catcher.IDLE
                reach()
        for p in self.pawns.values():
            if p is not self.woody and not p.pc_frozen:
                p.tick(dt)
            if p.pc_wait is not None:
                p.pc_wait[0].tick(dt)        # (the paused walker's `wait` plays on: _pc_wait)
        for r in self.routines:
            if not r.pawn.pc_frozen:
                r.tick(dt)
        # the behaviors' MonoBehaviour.Update bodies (enabled components only)
        for b in self.behavior_objs:
            if b.enabled:
                b.update(dt)
        for pb in self.progress_bars:
            pb.tick(dt)
        for ds in self.dex_states.values():
            if ds.pc_offer is not None:
                ds.pc_offer_tick(dt)
            ds.tick(dt)
        # SearchItem/TrickItem.Update's deferred dexterity alert
        # (SearchItem.cs:245-251, TrickItem.cs:243-249)
        rott = self.pawns.get('Rottweiler')
        if rott is not None and rott.state == rott.WALK:
            for it in self.level.items.values():
                if it.dexterity_alert is None:
                    continue
                ds = self.dex_states.get(it.dexterity_alert)
                if ds is not None and ds.rott_in_animation:
                    ds.rott_in_animation = False
                    rt = next((r for r in self.routines if r.pawn is rott),
                              None)
                    if rt is not None and ds.item is not None:
                        _dex_surprise(self, rt, ds.item)
        # SearchItem.Update's animation switcher (SearchItem.cs:214-244)
        # and TrickItem.Update's UseMultipleTimes sync (TrickItem.cs:226-241)
        for it in self.level.items.values():
            if it.kind == 'SearchItem' and it.sprite is not None:
                self._search_switch(it)
            if it.use_multiple_times:
                linked = self.level.items.get(it.linked_item_trick) \
                    if it.linked_item_trick else None
                if linked is not None:
                    linked.use_once = linked.tricked
                it.use_once = it.tricked
        # the Kid pawn's flag machine (Kid.cs:25-51)
        kid = self.pawns.get('Kid')
        if kid is not None:
            self._kid_update(kid)
        for fsm in self.alerters.values():
            fsm.tick(dt)
        if self.woody and not self.woody.pc_frozen:
            self.woody.tick(dt)
        if pcprofile.is_pc() and self.woody is not None \
                and pcprofile.s2_sight(self.woody.nfh2):
            self._pc_flag4_tick()
        if pcprofile.is_pc() and self.woody is not None \
                and pcprofile.sees_while_busy(self.woody.nfh2):
            self._pc_bed_noise()
        # the WinGameAnimations coroutine (GameInfo.cs:298-302): armed by
        # WinGameOnCompleteAllTricks, it runs on its own clock outside
        # Update's GameEnding gate and fires PlayWinAnimations after 2.5 s
        if self.game.win_timer is not None:
            self.game.win_timer -= dt
            if self.game.win_timer <= 0.0:
                self.game.win_timer = None
                self._win()
        # GameInfo.Update, the Classic checks (GameInfo.cs:203-256), gated
        # on !GameEnded && !GameEnding (cs:212) and in the original's order:
        # the neighbour's catch, the Mother's, the all-tricks win, the clock
        if self.game.ending or self.game.ended:
            return
        # (the PC's Season 2 respawn timer: the level update counts it down
        # after the watch walker has fired, 0x10044725 past 0x100445f1)
        # the PC's Season 1 check flag: read (and cleared) on this tick
        end_check, self._pc_end_check = self._pc_end_check, False
        barred = self._pc_catch_barred()
        if self._pc_respawn_left > 0.0:
            self._pc_respawn_left = max(0.0, self._pc_respawn_left - dt)
        # (the profile's clock runs through a sighting no catch comes of — one
        # the PC's rules bar, one the harness stubs as the oracle's originals
        # are stubbed: game.exe counts the level's ticks on every update of a
        # running level, fcn.00438a80 called at 0x43b2fc, whatever its rooms
        # test answered — where the original's chain reaches its clock arm
        # only with nobody seeing Woody, a sighting being the game's end there)
        clock = False
        unplayed = pcprofile.is_pc() and (barred or bool(os.environ.get('NFH_NO_CATCH')))
        if self.can_rottweiler_see_woody():
            if not self.game.got_caught and not barred:
                self._catch()             # cs:214-221
            self._pc_s2_check()
            clock = unplayed
        elif self.can_mother_see_woody():
            if not barred:
                self._catch(self.pawns.get('Mother'))   # cs:222-225, no gotCaught guard
            self._pc_s2_check()
            clock = unplayed
        elif self.game.all_done():
            # cs:226-236: WinGameOnCompleteAllTricks sets GameEnding at once
            # and starts the 2.5 s coroutine (cs:292-302) — the clock, the
            # catches and the HUD are dead for the wait while Woody's own
            # input stays live (Frozen comes with FinishGame at its end);
            # WinImmediate (ForceWinGame, cs:315-321) plays the win now
            if self._pc_s1_success(end_check):
                pass
            elif self._pc_s2_success():
                pass
            elif not self.game.win_immediate:
                self.game.ending = True
                self.game.win_timer = 2.5
            else:
                self._win()
        else:
            clock = True
        if clock and not (self.game.ending or self.game.ended):
            if self.game.timed:
                # the clock (cs:237-255; the IntroAnimation.Finished gate belongs
                # to the unported title cards): timed games count down and end
                # the game at zero, untimed ones count up
                if self.game.time_seconds > 0.0:
                    self.game.time_seconds -= dt
                    if pcprofile.is_pc() and not pcprofile.SEASON2:
                        # the PC's Season 1 ends on the limit itself: the
                        # level's elapsed ticks +0x58 against its limit +0x5c
                        # (game.exe fcn.00438a80, 0x438aee-0x438b79: clamped
                        # at the limit, posted each twelfth tick) — the
                        # originals' runs to it: Woody's `lose` four ticks
                        # after the limit (102: 3604 of 3600, 111: 7204 of
                        # 7200) — where the remaster's truncation ends a
                        # second short of it
                        up = self.game.time_seconds <= pcprofile.TIMER_EPS
                    else:
                        up = int(self.game.time_seconds) <= 0
                    if up:
                        self._time_up()       # TimeUp + FinishGameOnHUDClick
            else:
                self.game.time_seconds += dt
