"""The PC-experience profile (docs/PC_FIDELITY.md): the default since
2026-09-09; NFH_PROFILE=mobile (or --profile=mobile) selects the
mobile-parity runtime, which stays untouched. This module is the one
switch the profile hangs off — a data overlay applied after the
mobile level loads (levels/pc/<Level>.overlay.json) and the rule switches
the world reads through is_pc(). Every overlay entry carries a "source"
(the PC guide / video the deviation comes from), the profile's counterpart
of the runtime's `cs:` citations."""
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_pc():
    """read live, not at import: the harness sets the env after its imports"""
    return os.environ.get('NFH_PROFILE', 'pc') != 'mobile'


# the frame the world is in, counted on as each ends, and its seconds: what
# has had its update of the frame and what has not (AnimPlayer._set_start, a
# paced clip started before its controller's update; Pawn._pc1_marks, a walk
# laid after the pawn's movement)
FRAME = 0
FRAME_DT = 1.0 / 60.0


class Paced(float):
    """an AnimPlayer's time_scale set as the profile's pace of its clips —
    the mobile seconds over the PC action's: a pace of exactly 1 still a
    pace (AnimPlayer.paced), where a plain 1.0 is none"""
    __slots__ = ()


def overlay_path(level_path):
    name = os.path.basename(level_path).replace('.json', '.overlay.json')
    return os.path.join(ROOT, 'levels', 'pc', name)


def apply_overlay(level):
    """patch level.objs in place. An entry matches components by type
    (`component`), the GameObject's name (`object`) or the component's own
    fields (`match`), and optionally the item's zone (`zone`); `set` updates
    fields, `append` extends list fields, `anim` + `anim_set` retunes one
    animation of an ItemAnimationController by Name. A Season 2 level takes
    levels/pc/Season2.overlay.json's patches first (tools/pcref/
    pc_respawn_s2.py: Woody's landing). Returns the number of components
    touched."""
    global SEASON2
    SEASON2 = os.path.basename(level.path or '').startswith('Level2')
    n = 0
    if SEASON2:
        # (a level without a Mother leaves her patch unmatched: no warnings)
        n += _apply_file(level, os.path.join(ROOT, 'levels', 'pc', 'Season2.overlay.json'),
                         warn=False)
    p = overlay_path(level.path)
    if not os.path.exists(p):
        return n
    return n + _apply_file(level, p)


def _tick_snap(v):
    """an overlay's PC time as the whole ticks it stands for: the tools write
    the seconds of k ticks to two or three decimals, and a value rounded up
    (14.42 for 173 ticks, x.17, x.42, x.67, x.92) counted down in the
    frame's steps is not out on the frame its ticks are — one frame more,
    every stay and wait that carries one (102's sofa 866 frames for 865).
    Floats within 0.075 of a tick take the tick's seconds, the rest (a
    clip's own length, 0.56 s) stay; lists and tables are walked"""
    if isinstance(v, bool):
        return v
    if isinstance(v, float):
        k = v * 12.0
        r = round(k)
        return r / 12.0 if 1e-9 < abs(k - r) < 0.075 else v
    if isinstance(v, list):
        return [_tick_snap(x) for x in v]
    if isinstance(v, dict):
        return {k: _tick_snap(x) for k, x in v.items()}
    return v


def _apply_file(level, p, warn=True):
    if not os.path.exists(p):
        return 0
    ov = json.load(open(p, encoding='utf-8'))
    n = 0
    for op in ov.get('patches', []):
        hit = 0
        for pid, o in level.objs.items():
            if o.get('type') != op.get('component'):
                continue
            d = o.get('data') or {}
            if 'match' in op:
                if any(d.get(k) != v for k, v in op['match'].items()):
                    continue
            else:
                goname = (d.get('m_GameObject') or {}).get('name')
                if goname is None:
                    go = level._go_of(o)
                    goname = ((level._o(go) or {}).get('data') or {}).get('name')
                if goname != op.get('object'):
                    continue
            if op.get('zone') and (d.get('Zone') or {}).get('name') != op['zone']:
                continue
            if 'set' in op:
                d.update({k: (_tick_snap(v) if k.startswith('PC') else v) for k, v in op['set'].items()})
                n += 1; hit += 1
            if 'append' in op:
                for k, v in op['append'].items():
                    d.setdefault(k, []).extend(v)
                n += 1; hit += 1
            if 'anim' in op:
                for a in d.get('Animations') or []:
                    if a.get('Name') == op['anim']:
                        a.update(op.get('anim_set') or {}); n += 1; hit += 1
        if hit == 0 and warn:
            import sys
            # a patch that touched nothing is a wrong object/component name
            # (the Season 2 neighbour's GameObject is "Rottweiler2", not
            # "Rottweiler"): say so, per patch, instead of applying silently
            print('pcprofile: overlay %s: patch %s matched nothing' % (
                os.path.basename(p), json.dumps({k: op[k] for k in ('object', 'component', 'zone', 'match') if k in op})), file=sys.stderr)
    if n == 0 and warn:
        import sys
        print('pcprofile: overlay %s matched nothing' % os.path.basename(p), file=sys.stderr)
    return n


# The PC's pass rule (leveldata.xml of the Season 1 game, "minquota"; the
# manual: an episode is a SUCCESS once the minimum viewer rating is reached):
# the same numbers the mobile Entry scene carries as MinRatings, but the
# mobile wins a level on its WinningTricksCount and grades the rating after.
S1_MIN_RATING = {101: 50, 102: 55, 103: 60, 104: 65, 105: 70, 106: 75, 107: 60,
                 108: 65, 109: 70, 110: 75, 111: 60, 112: 65, 113: 70, 114: 75}


def min_rating(level_name):
    """the PC minquota for a Season 1 level name ('Level106'), else None"""
    try:
        return S1_MIN_RATING.get(int(str(level_name)[-3:]))
    except ValueError:
        return None


# The Season 1 anger rule, read from the PC game.exe (docs/PC_ROUTINES.md,
# "The anger and the bonus"): the level state ticks 12 times a second —
# the same tick counts the clock (leveldata's time=4320 is the 6:00 the HUD
# shows, and the HUD divides the remaining ticks by 12), and the raw
# mercury column holds 5.4-5.8 s after a trick (60 ticks plus the top 3 %)
# and falls 0.7 of the level's angrytime in ticks over the visible tube.
# A trick that pays raises the neighbour's rage current to max(current, its
# angrytime — the level's when the trick has none) and starts a 60-tick
# hold (fcn.00438b90); every tick the hold counts down first, then the
# current, one per tick (fcn.00438a80); the HUD's mercury is current * 100
# / the level's angrytime clipped at 100 (GFXEngine 0x10011460); the bonus,
# +3 on the rating, is paid iff the current is above zero when the next
# trick fires (fcn.0047bd00: fcn.004357e0 returns the current). The values
# are the PC data's, in ticks: PCAngryTime on the Rottweiler is level.xml's
# angrytime, PCAngryTime on an item its tricks.xml angrytime.
S1_TICK_HZ = 12
S1_RAGE_HOLD_TICKS = 60


# The Season 1 shout after a trick, read from game.exe (fcn.0047bd00,
# docs/PC_ROUTINES.md "The fire's tail"): the fire scores, then plays one
# clip on the neighbour — shout2_extra when the trick was a bonus (the rage
# current above zero as it fired), else by the points and the step's index:
# 5 or fewer shout0_light or shout2, 10 or fewer shout0_medium or shout2,
# more shout0 or shout2, the second of each pair at index 1 (the tables at
# 0x51b584, 0x51b590, 0x51b598, 0x51b5a0); a step carrying flag 2 plays
# none (the tub's hair, the dirty towel, the bath candy, the fuel beer …).
# The fire plays it as an ACTION step on the neighbour (0x47bf7d over
# fcn.00477f60, the name from those tables), so it lasts the action record's
# time as Loader.dll stores it: time="auto" over generic/anims.xml's oneshot
# (92, 25, 45, 26 and 26 frames) less one (0x1000a9e6-0x1000aa05), at 12 a
# second. The mobile's AngryHard plays at the pace that lasts the PC clip
# (World.play_angry); the profile carries the index and the flag per item as
# PCShoutIndex and PCShoutSkip (tools/pcref/pc_reactions.py from
# tools/pcref/fire_sites.py).
# The ACTION step lasts the time + 2: its start (fcn.004772f0 returns not
# done, 0x477ad6), its timer's time + 1 updates (0x47e500, the first on the
# tick after the push), the step ended in the timer's last tick and the next
# one pushed with the run-now flag 0, starting on the tick after
# (tools/pcref/lap_model.py job_ticks).
S1_SHOUT_TICKS = {'shout2_extra': 93, 'shout0_light': 26, 'shout0_medium': 46,
                  'shout0': 27, 'shout2': 27}
# the neighbour's animation once the shout's ACTION is done: its record's
# actornextanim (generic/objects.xml; the step sets it by name, +0x3c) — the
# next mover's first move reads it (s1_start_ok)
S1_SHOUT_NEXT = {'shout2_extra': 'ms3', 'shout0_light': 'ms0', 'shout0_medium': 'ms0',
                 'shout0': 'ms0', 'shout2': 'ms2'}
# The fire is itself a step of the stand's list (vtable 0x4e5944, update
# 0x47bd00): its first update fires — the score, the rage, the face, the
# jingle — builds a list of its own (fcn.00476770) and pushes it with the
# run-now flag 0 (0x47c015-0x47c031), returning not done; the list's first
# update only pushes its first element (the sequence update 0x476530, the
# run-now flag 0 again), so that element starts two ticks after the fire.
# The list: the step's own clip where it has one (the five- and four-argument
# steps' +0x18: the fall, the shock, the explode), then — unless flag 2 —
# the `shout` icon message (fcn.004618b0 wrapped by fcn.0047c640: an instant
# step, one tick) and the shout ACTION, then — unless flag 1 — a StopMsg
# (fcn.0047c6c0 with fcn.0047bc90, which sets the actor's +0x8a, the level's
# end check; one tick). The step ends with its list, and the stand's next
# step starts on the tick after: flags 0 and no clip of its own, the shout
# starts three ticks after the fire and the next step four after its end.
S1_FIRE_LEAD_TICKS = 2           # the fire's own tick and its list's first update
# The profile's waits and paced clips are whole PC ticks (1/12 s), counted down
# in the frame's steps: k/12 s less 5k steps of 1/60 s leaves a float residue
# (+1e-17 in doubles, ~1e-8 in the clips' floats) that cost one frame more on
# most k — a frame a wait, some 0.1-0.3 s over a chain of reactions. A wait
# ends once what is left is below this.
TIMER_EPS = 1e-6
S1_FIRE_ICON_TICKS = 1           # the `shout` icon message before the shout
S1_FIRE_STOP_TICKS = 1           # the StopMsg after it


def s1_shout_clip(points, bonus, index=0, skip=False):
    """the PC clip name the fire plays, or None"""
    if skip or points <= 0:
        return None
    if bonus:
        return 'shout2_extra'
    if index:
        return 'shout2'
    if points <= 5:
        return 'shout0_light'
    if points <= 10:
        return 'shout0_medium'
    return 'shout0'


def s1_shout_seconds(points, bonus, index=0, skip=False):
    """the PC shout's seconds after a trick, 0 when the step plays none"""
    clip = s1_shout_clip(points, bonus, index, skip)
    return S1_SHOUT_TICKS[clip] / float(S1_TICK_HZ) if clip else 0.0


def s1_rage_fire(current, amount):
    """the trick handler's rage part: the new (current, hold)"""
    return max(current, amount), S1_RAGE_HOLD_TICKS


def s1_rage_tick(current, hold):
    """one 1/12 s tick of the level state: the new (current, hold)"""
    if hold > 0:
        return current, hold - 1
    if current > 0:
        return current - 1, hold
    return current, hold


def s1_rage_at(amount, ticks):
    """(current, hold) at the end of the level tick `ticks` after the fire's —
    the fire in the actors' pass (0x43b2f5), the level state's tick after it
    in the same game tick (0x43b2fc): the hold 59 as the fire's tick ends"""
    return max(0, amount - max(0, ticks - 59)), max(0, 59 - ticks)


def s1_rage_before(amount, gap):
    """the current a fire `gap` ticks after the last one finds — its tick's
    actors' pass comes before its level tick: the state at the end of the
    tick before; the +3 is paid iff it is above zero (gap <= amount + 59)"""
    return s1_rage_at(amount, gap - 1)[0] if gap > 0 else amount


def s1_ticks(seconds):
    """the port's seconds between two events as the PC's whole ticks: the
    nearest (the PC runs every step on the 12 Hz tick, the port on its 60 Hz
    frames — a step's end falls up to a frame late)"""
    return int(seconds * S1_TICK_HZ + 0.5)


def s1_rage_percent(current, level_angrytime):
    """the mercury: integer percent of the level's angrytime, clipped"""
    if level_angrytime <= 0:
        return 0
    return min(100, current * 100 // level_angrytime)


# The Season 2 gauge, read from GameLogic.dll (docs/PC_ROUTINES.md): the
# level state ticks 12 times a second too (the HUD clock divides the tick
# count by 12); every tick the rage falls by the level record's `time`
# (leveldata.xml, 30 on every level) and the status goes to the HUD; a trick
# adds tricks.xml's rage; the gauge is 100 000 long (the dialog's range, the
# accounting's flag). In the port's units (1 = 1000 rage) the decay per tick
# is PCRageDecay / 1000.
S2_TICK_HZ = 12


# The Season 2 neighbour's reaction to a trick, read from GameLogic.dll: the
# level script's SHOUT (fcn.1000f977) — its last parameter, the step's
# constant (PCShout, tools/pcref/lap_model_s2.py code_stays_tricked), picks
# the neighbour's action from one of four tables the DLL's static
# initializers fill (0x1007b54b-0x1007b61d): 0 [shout2_light] (0x100df45c),
# 1 [shout2, shout2] (0x100df434), 2 [shout2_hard x3] (0x100df450), 3
# [shout2_high] (0x100df41c), any other level none; before them it always
# picks one of [freakout1, freakout2, freakout3] (0x100df43c,
# 0x1000f998-0x1000f9b0), which the SHOUT element (vtable 0x100ab99c, update
# 0x1000d751) plays instead once the level's status byte +0x28 is set: the
# trick credit fcn.1000140b sets it as the rage reaches 100 000
# (0x10001500) and the level tick (0x10044710-0x100447f1) never clears it,
# so every shout after the gauge's first overflow is a freakout. Each draw
# is the level's random(n) (fcn.10040141), the freakout's first. The
# actions (generic/objects.xml) play the neighbour's animations of their
# names — shout2_light the shout2 one — time="auto" over generic/anims.xml's
# oneshots (shout2 26 frames, shout2_hard 85, shout2_high 26, freakout1 37,
# freakout2 38, freakout3 63), which Loader.dll stores less one. The SHOUT
# element's first update pushes the action's DoActions job in front of
# itself without a first run (fcn.10049216) and returns 0 (0x1000d8a2), the
# job runs the Loader's time + 2 ticks from the tick after (its states 0-2,
# 0x100020c0: the count fcn.100011f2 ends past the time), and the element's
# next update — in the job's last tick, the runner going on past a done job
# (fcn.100492a8) — returns 1 at once (0x1000d8a6): the reaction lasts the
# time + 3 — shout2 28, shout2_hard 87, shout2_high 28, freakout1 39,
# freakout2 40, freakout3 65 (a tick more until 2026-09-27, the element's
# done update counted as its own tick). Where the model reaches no
# SHOUT the trick record's `laugh` stands in for the level (PCLaugh); the
# mobile's tantrum is its own AngryEasyUp + AngryHard clips (~7.6 s), paced
# to the PC clip under the profile (World.play_angry).
S2_SHOUT_TICKS = {0: (28,), 1: (28, 28), 2: (87, 87, 87), 3: (28,)}
S2_FREAKOUT_TICKS = (39, 40, 65)
# a co-actor's fight on him (the generic `fight`, fcn.1000eb19) posts
# olga_fight / mother_fight as its job ends; his handler's step reads its
# latch on the tick after (the offer's tick) and pushes its sequence, the
# SHOUT first, without a first run: the shout's first update two ticks after
# the fight's end (213's 0x10038221, 207's 0x1001596a, 204's 0x10032b6f,
# 210's 0x1001a379, 214's three: lap_model_s2's `cont` a tick each)
S2_HIT_TAIL_TICKS = 2
# The co-actor's place for the fight: the GoTo fcn.1000e601 builds ends at
# his x less the gap where she stands left of him — an equal x takes the
# left side, 0x1000e6fe-0x1000e714 — else plus it, at his height (214's
# Olga at the bouquet: he at 367/478, she at 317/478)
S2_FIGHT_GAP = 50
# The Season 2 success (GameLogic fcn.10041086) hands Woody the `won`
# behaviour (fcn.100409f8 -> fcn.1004000a); his script's filter (0x100136ab)
# takes it on the tick after, and its step (0x100135c0) plays `triumph`
# (fcn.1000efcd; generic/objects.xml woody: 23 frames, time="auto" — the
# Loader's 22, the job's 24 ticks), whose end runs 0x1001355a: the level's
# slot 0x34 with 1 (fcn.1004256d), the level-end status the board shows —
# its time the status's count (+0x24) on that tick. 25 ticks from the
# success: the camera's cut to Woody to the board, 2.069 s in the video's
# E02 (502.636 -> 504.705) and 2.068 s in E03 (734.603 -> 736.671)
S2_WON_TICKS = 25
# The Trick Camera — the manual's Options Menu ("the trick camera will pan to
# the neighbour just before a successful trick takes effect"), gameoptions.xml
# `<ingame autoscroll=>`: NFH2's options are built with it on (game.exe
# fcn.0040c26d: the byte +4 = 1, the level's [+0x28]->+4 the scene builders
# read, fcn.1000f5c9 at 0x1000f5f4), NFH1's file comes with it off. The flags
# a scene's elements are built with (the camera callback's +4): 2 = the actor
# named `mother` is paused with Woody (fcn.1000d31a, 0x1000d423), 4 = the
# camera takes the actor's room; 6 on 41 of GameLogic's 71 sites, the others
# in the overlays (PCScene's third entry, tools/pcref/lap_model_s2.py
# _scene_flags)
S2_TRICK_CAMERA = True
S2_SCENE_FLAGS = 6
S2_SCENE_MOTHER = 2


class S2Random(object):
    """The Season 2 level's generator (GameLogic.dll: the object at the
    level's +0x74, vtable 0x100b29f4 — the MT19937 of 1998, 624 words,
    fcn.100593b0). Its seed slot (fcn.100591c0) fills them from the seed by
    mt[i] = 69069 * mt[i-1]; the draw (0x10059200) regenerates the block
    past its end — seeding with 4357 first where no seed came (0x1005921a) —
    and tempers a word; random(n), the level's fcn.10040141 (the slot
    0x10059330), is the draw modulo n. The level's constructor seeds it with
    the app's count (0x10044dfa: [+0x44]->+0x1c — game.exe's GetTickCount as
    it creates the level, 0x4032bd) and writes the seed to the gamelog
    (`<level value= seed=>`). Its draws: the SHOUT builder's two
    (fcn.1000f977: the freakout's of three, then the level's table's) and the
    laugh picker's where the level's byte +0x70 is set (fcn.1004274e; clear in
    the oracle's runs). Three of those runs end on a freakout the eighth to
    tenth draw picks — 207 seeded 64104604 freakout2, 54110186 freakout1,
    201 seeded 241525063 freakout3 — and the generator gives each."""
    N, M = 624, 397
    DEFAULT_SEED = 4357

    def __init__(self, seed=None):
        self.mt = None
        if seed is not None:
            self.seed(seed)

    def seed(self, seed):
        mt = [int(seed) & 0xffffffff]
        for _i in range(1, self.N):
            mt.append((69069 * mt[-1]) & 0xffffffff)
        self.mt = mt
        self.i = self.N

    def draw(self):
        if self.mt is None:
            self.seed(self.DEFAULT_SEED)
        mt = self.mt
        if self.i >= self.N:
            n, m = self.N, self.M
            for k in range(n):
                y = (mt[k] & 0x80000000) | (mt[(k + 1) % n] & 0x7fffffff)
                mt[k] = mt[(k + m) % n] ^ (y >> 1) ^ (0x9908b0df if y & 1 else 0)
            self.i = 0
        y = mt[self.i]
        self.i += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9d2c5680
        y ^= (y << 15) & 0xefc60000
        y ^= y >> 18
        return y & 0xffffffff

    def randrange(self, n):
        return self.draw() % n


def s2_reaction_seconds(level, rng, full=False):
    """the seconds of the PC neighbour's SHOUT at this level (the trick
    record's laugh level where the model reaches no SHOUT): the level's
    action, or, once the gauge has overflowed (`full`), the freakout the
    SHOUT picked first — both drawn from the level's generator
    (World.pc_s2_random, S2Random)"""
    freak = S2_FREAKOUT_TICKS[rng.randrange(len(S2_FREAKOUT_TICKS))]
    table = S2_SHOUT_TICKS[min(max(int(level), 0), 3)]
    pick = table[rng.randrange(len(table))]
    return (freak if full else pick) / float(S2_TICK_HZ)


def s2_rage_tick(meter, decay_per_tick):
    """one 1/12 s tick of the Season 2 gauge: the meter less the decay, not below zero"""
    return max(0.0, meter - decay_per_tick / 1000.0)


# The Season 2 mini-game, read from GameLogic.dll (docs/PC_FIDELITY.md 2.6):
# the game object (vtable 0x100b1a7c, constructor fcn.100507f4, run once a
# level tick with the mouse by fcn.100508a1 from 0x1004482b) measures the
# thumb from the field's middle in 1/10 px, (mouse - middle) x 10000 / 1000
# with each axis held in -1000..1000 and the pair then to a radius of 1000.
# Its first three ticks move the mouse back onto the middle and leave the
# rate at the constructor's 0; after them it rates the distance and pushes
# the mouse by three sinusoids — amplitudes 20, 10, 5 (0x100b1ff0), 0.064774,
# -0.146118 and 0.369593 rad a tick (0x100cc838), the y's a quarter turn
# ahead (0x100b2010, the binary's pi/4), a phase wrapped once above 6.283078
# (0x100b2020) — times a factor that grows from the combination's startlevel
# to its endlevel with the progress, min(progress, 90) / 90 (0x100b2028;
# combine.xml through the object's +0x28/+0x2c, tools/pcref/pc_minigames.py);
# the constructor starts each phase at rand(8) quarter turns. The level tick
# then moves the mouse by the push (0x100448c6-0x100448db) and draws the
# alarm field while the rate is negative (0x10044880).
S2_GAME_AMPS = (20.0, 10.0, 5.0)
# The field's middle is Woody's `minigame` hotspot (generic/objects.xml:
# woody's <hotspot name="minigame" offset="0/-150"/>): the use_object step
# (fcn.10041735) reads it as the actor's +0x2c/+0x30 plus the offset
# (fcn.10049e01) into the game's middle (the constructor's +0xc/+0x10) and
# the create message (vtable 0x100b1444, slot 79 of the GFX visitor: its
# +0xc/+0x10); GFXEngine makes the field round it (0x1000aa80 -> fcn.10004b00
# -> fcn.1000fb30: +0x24/+0x28), scrolls the camera to hold it at (400, 256),
# the middle of the 800 x 512 scene, within the level (0x1000ab08-0x1000ab7e)
# and puts the mouse on it. Its px are the level's (the PC draws the scene
# 1:1), PX_PER_UNIT to the port's unit.
S2_GAME_HOTSPOT = (0, -150)
# The game's progress bar: every minigame/<tool>.xml (all fifteen alike)
# has <progressbar vertical="true" front="gui/ingame/minigame_progress_
# front.tga" offset="28/28"/>, drawn from the field's corner (fcn.1000fcf0,
# slot 9 of the game's +4): the front 28 px in on each side — the field's
# disk inside its ring (the 138 px field's ring at 26-27 and 110-111) —
# its rows from the bottom up to the progress.
S2_GAME_BAR = (28, 28)
S2_GAME_FREQS = (0.064774, -0.14611809302325582, 0.36959282352941175)
S2_GAME_QUARTER = 0.78538475
S2_GAME_TWO_PI = 6.283078


def s2_game_offset(ox, oy):
    """(mouse - middle) in whole px -> the game's displacement in 1/10 px, each axis held"""
    return max(-1000, min(1000, ox * 10)), max(-1000, min(1000, oy * 10))


def _s2_game_radius(dx, dy):
    """the pair held to a radius of 1000, truncated (fcn.100508a1, 0x10050963 / 0x10050acd)"""
    d2 = dx * dx + dy * dy
    if d2 > 1000000:
        r = math.sqrt(d2)
        return int(dx * 1000 / r), int(dy * 1000 / r)
    return dx, dy


def s2_game_thumb(dx, dy, ticks):
    """the pair the state message carries (the game's +4/+8, 0x10044864-0x1004486f, sent
    before the push): each axis held, past the first three ticks the pair to the radius
    (fcn.100508a1 writes it back at 0x1005097f / 0x1005099a)"""
    return (dx, dy) if ticks < 4 else _s2_game_radius(dx, dy)


def s2_thumb_corner(x, y, field, thumb):
    """GFXEngine's thumb setter (fcn.1000fa00, from fcn.10003b90 on the state message):
    the thumb's corner in the field, (x + 1000) x (field - thumb) / 2000 each axis,
    truncated — the radius's reach puts the thumb's edge on the field's"""
    def cdiv(p):
        q = abs(p) // 2000
        return q if p >= 0 else -q
    return (cdiv((x + 1000) * (field[0] - thumb[0])),
            cdiv((y + 1000) * (field[1] - thumb[1])))


def s2_game_rate(dx, dy, progress, latched):
    """the rate of a tick past the first three (0x1005099d-0x10050a17): by the squared
    distance before the radius, 4 under 200, 3 under 400, 2 under 600, 1 under 800, beyond
    it 0 or, once the progress has latched at 10, -(progress x 4 / 10) held in -40..-4"""
    d2 = dx * dx + dy * dy
    if d2 < 40000:
        return 4
    if d2 < 160000:
        return 3
    if d2 < 360000:
        return 2
    if d2 < 640000:
        return 1
    if latched:
        return max(-40, min(-4, int(-progress * 4 / 10)))
    return 0


def s2_game_push(dx, dy, progress, levels, phases):
    """the mouse push of a tick past the first three, in whole px (0x10050a1a-0x10050b35):
    the wobble added to the displacement held to the radius, less the displacement, over
    ten; `phases` advance in place"""
    dx, dy = _s2_game_radius(dx, dy)
    lo, hi = levels
    factor = (hi - lo) * min(progress, 90) * (1.0 / 90.0) + lo
    sx = sy = 0.0
    for i, (amp, freq) in enumerate(zip(S2_GAME_AMPS, S2_GAME_FREQS)):
        ph = phases[i]
        sx += math.sin(ph) * factor * amp
        sy += math.cos(ph + S2_GAME_QUARTER) * factor * amp
        ph += freq
        if ph > S2_GAME_TWO_PI:
            ph -= S2_GAME_TWO_PI
        phases[i] = ph
    vx, vy = _s2_game_radius(dx + int(sx), dy + int(sy))
    return int((vx - dx) * 1000 / 10000), int((vy - dy) * 1000 / 10000)

# The Season 1 result screen, read from the PC binaries (docs/PC_VERIFICATION.md
# "The level's end"). The level state machine (game.exe fcn.00436bb0, run
# every tick from fcn.00439cd0) ends a level with 5 = success once the score
# reaches 100 or every reachable trick has fired (the check runs after each
# trick's reaction, fcn.0045b470 -> fcn.0047bc90), with 4 = time's up when
# the clock runs out below the level's minquota and 5 when at or above it,
# and with 2 = caught after the beating (the level classes' last case sets
# state 1) — unless the score already reaches minquota, which makes a catch
# a 5 as well. The game-over dialog (GFXEngine.dll 0x1000e0f9-0x1000e2b1)
# captions the success flag as `perfect` when the viewer rating is 90 or
# more (0x1000e201: cmp [esp+0x70], 0x5a) and `success` below, the time-up
# flag as `timeover` and everything else as `failed`; generic/strings.xml
# spells them BRILLIANT!, SUCCESS!, TIME'S UP!, FAILED!. The same 90 marks
# the episode `perfect` on the level map (fcn.00437de0 at 0x437ebe writes
# the leveldata state 4 for a score of 90 or more, 3 for one at minquota).
S1_PERFECT_RATING = 90
S1_RESULT = {'brilliant': 'BRILLIANT!', 'success': 'SUCCESS!',
             'timeover': "TIME'S UP!", 'failed': 'FAILED!'}


def s1_perfect(rating):
    """the PC's BRILLIANT / map-perfect threshold for a Season 1 rating"""
    return int(rating) >= S1_PERFECT_RATING


def s1_result(won, time_up, rating):
    """the PC game-over caption for a Season 1 outcome (GFXEngine
    0x1000e113-0x1000e2b1): the success flag first, then time's up, else
    failed — a catch with the quota reached is a success (fcn.00436bb0)"""
    if won:
        return S1_RESULT['brilliant' if s1_perfect(rating) else 'success']
    return S1_RESULT['timeover' if time_up else 'failed']


# The Season 1 jingles: fcn.00437de0 posts its message on every change of
# the level state to 2..5 (the tick, 0x439dd6-0x439df3), and the level
# classes' slot 43 (0x440d40, vtables 0x4e07b8 / 0x4e1638) plays the jingle
# of the table at 0x440fbc by the state less 2 (0x440f23-0x440f34): 2 caught
# after the beating and 4 time's up `jingle_failed`, 3 the catch on sight
# `jingle_caught`, 5 success `jingle_success_normal` — the perfect one is
# never played. A catch plays two: the caught one as it happens, then the
# failed or the success one when the beating's state 1 turns 2 or 5.
S1_JINGLES = {2: 'failed', 3: 'caught', 4: 'failed', 5: 'success'}


def s1_jingles(nfh2=False):
    """Season 1 under the profile: the PC's jingle table"""
    return is_pc() and not nfh2


# The Season 2 result screen (docs/PC_VERIFICATION.md "Season 2"): the
# GameLogic level end hands GUIEngine the status struct (eleven dwords) and
# a failed flag, and the dialog fill at GUIEngine 0x10001536-0x10001652
# captions the `rating` text `failed` when the flag is set, `bonus` when
# the status's collapse byte (+0x28, the gauge overflowed) is set,
# `perfect` when the coins (+0) equal the level's total (+4), else
# `success`; generic/strings.xml spells them FAILURE, COLLAPSE!, GOOD JOB!,
# SUCCESS!. The rows below the caption are the board's coins, lives,
# bonus and time (calculate_score's pc_lines).
S2_RESULT = {'failed': 'FAILURE', 'bonus': 'COLLAPSE!', 'perfect': 'GOOD JOB!',
             'success': 'SUCCESS!'}


def s2_result(won, collapsed, completed, total):
    """the PC game-over caption for a Season 2 outcome (GUIEngine
    0x10001536): failed, then the overflow, then every coin, else success"""
    if not won:
        return S2_RESULT['failed']
    if collapsed:
        return S2_RESULT['bonus']
    if total > 0 and completed >= total:
        return S2_RESULT['perfect']
    return S2_RESULT['success']



# -- the walk (docs/PC_VERIFICATION.md "the walking speed", "the lap's timing") -----------
# generic/objects.xml <speed> records of each actor: px a tick along the floor (the facing 1/3
# gaits) and up or down the room (facing 0/2), one axis a tick — fcn.0047c7f0 adds the record
# of the facing animation to the coordinate on every tick of the walk fiber fcn.00475b30
# (0x476148), 12 ticks a second. The mobile scene is 96 px a unit (the house of 101: the
# living room's 586 px path against the 6.8 u zone less the collider's margin, the hall
# 740/8.4, the kitchen 412/5.1; the neighbour's start 504 px against -1.75 u within 9 px;
# Season 2's scenes 93-100 px a unit by the actors' starts of 208 and 201's bridge-to-rail
# span) — one figure serves both seasons. Checked by tools/pcref/lap_model.py: nine Season 1
# laps within 12 % of the PC video.
PX_PER_UNIT = 96.0
TICKS_PER_SECOND = 12.0
# game.exe's pacer runs a tick once the clock has passed the last tick's time
# + the interval in .data and steps that time on by the interval (to the clock
# itself when it lags two): NFH1 0x408e68-0x408e85 over [0x513cc4], NFH2
# 0x40976a-0x40978f over [0x464660] — 83 in both, 1000 / 12 in whole
# milliseconds (fcn.00408210 sets it from the rate [0x513cc0], 12, which the
# debug keys speed_inc / speed_dec step; NFH2 0x407217). Twelve ticks are 996
# ms: the HUD clock's second is 0.99600 of the videos' (S1 103, 109, 113 and
# S2 205, 213, 150 s each). The profile runs the game's clock that much ahead
# of the frames' (GameClock).
TICK_MS = 83


class GameClock:
    """the world's steps for a frame's real seconds. Under the profile the
    game's second is TICKS_PER_SECOND ticks of TICK_MS, and the world steps in
    whole sixtieths of it — five a tick, as the PC's waits are whole ticks: a
    wait of k ticks ends on its 5k-th step, where steps of a sixtieth of the
    frames' second (4.98 a tick) ended k ticks up to a step late, a tenth of
    a tick a wait on average, a tick over a chain of reactions (104's picture
    to its oven, 324 ticks against E04's 323). A frame steps the world as
    many times as the game's clock has passed (one, every 249th frame two);
    a frame's seconds count up to 0.1 (the viewer's stall clamp)"""
    STEP = 1.0 / 60.0

    def __init__(self):
        self.acc = 0.0

    def steps(self, dt):
        if not (is_pc() and rule('tick')):
            return (dt,)
        self.acc += min(dt, 0.1) * 1000.0 / (TICK_MS * TICKS_PER_SECOND)
        n = int(self.acc / self.STEP + 1e-6)
        self.acc -= n * self.STEP
        return (self.STEP,) * n


def frame_seconds():
    """the real seconds of a scripted frame (the recorder's, the tests'): one
    step of the world's, a sixtieth of the game's second — 83 ms over five
    under the profile (GameClock), a sixtieth else"""
    if is_pc() and rule('tick'):
        return TICK_MS * TICKS_PER_SECOND / 1000.0 / 60.0
    return 1.0 / 60.0
# the Season 1 neighbour's first case, so many ticks into play: the AddActor
# handler pushes his level class's job (0x43a35c: level_sofa's fcn.00470600)
# and then, in front of it (fcn.00444d30 -> fcn.00478f90 pushes at the head),
# the start job fcn.004718b0 (0x43a7cb, vtable 0x4e5260) — Woody's one plays
# his `start`, the neighbour's (fcn.004715c0) pushes a wait of 36 on its first
# tick (fcn.00471410 -> fcn.0047e520 with 0x24) and posts `normal` as it ends
# (fcn.00471570). The wait's step (0x47e500) counts down and ends on the count
# 0 — 37 steps — so the class's case 0 (the first icon, 0x46f96a) runs on the
# 37th tick after the first: 3.08 s, the video's 3.07-3.10 s (E01-E06)
S1_START_TICKS = 37
# Woody's idle job of Season 1 (game.exe fcn.00479040, the job under all his
# others): its first update notes the level's tick (+0xc, the flag +0x10)
# and each later one compares — past 360 ticks (0x168, the `jae` at
# 0x479083: on the 361st) it notes the tick again, draws one of two names
# (fcn.00435810 with 2, the table at 0x51b430) and pushes that action on his
# queue: `idle1` or `idle2` (generic/objects.xml: time auto, the next
# animation ms2; anims.xml: w_clock, 31 frames, and w_toc with its knock on
# the glass, 22 — a frame a tick). Its first update is the one after a
# walk's last move, the second after an action's next animation is set, the
# one the start job ends in; the pushed action's animation is set the update
# after the push. The original's runs, 137 clips in 38: 363 records after a
# walk's stand, 364 after an action's `smile` or `ms0`, 372 after `start`,
# and 361 from clip to clip — the count goes on under the clip
S1_IDLE_TICKS = 361
# ... the remaster's two clips for them, at the PC animations' ticks
S1_IDLE_CLIPS = {'IdleClock': 31, 'IdleKnock': 22}
# his `decline` of an input (generic/objects.xml: time auto, the next
# animation ms2; anims.xml: w_nono, 19 frames) — the remaster's NoNo. A job
# of his as any: the idle job starts anew behind it (112 on the original:
# the action built in update 3041, the animation in the records 3043-3061,
# idle1 pushed in 3423 where the trick before it had it due in 3261)
S1_DECLINE_TICKS = 19
# Season 2's (NFH2's generic/objects.xml: the same action, time auto, the next
# animation ms2; anims.xml: `decline`, 14 frames): its animation in fifteen
# records, set the update after the one the action is built in — the update
# of his walk's last move — and ms2 after it whatever he stood in (208 on the
# original: the action in 1925, `decline` in the records 1927-1941, ms2 from
# 1942; 214's two on the bridge, 10877 and 11065, after ms1). A job an input
# cuts as it does his trick's action (World.pc_cut_action: 202's, cut in its
# seventh record, 5189 — ms0 again and the walk a record on)
S2_DECLINE_TICKS = 15
# the Season 2 scripts' first move, so many ticks after the clock's origin:
# the level update's first call a tick in (its status tick counts the time
# the HUD clock divides by 12), the script's first step there pushing its
# GoTo without a first run (0x1001e0ce), the GoTo's first update moving
S2_START_TICKS = 2
# Season 2's Woody: the level's first step builds his `start` (generic/
# objects.xml: the oneshot's frames; the DoAction at 0x10013791, tick 2 of
# every run of the original) and its job is done in tick 13 — a walk told
# before then is pushed behind it and moves first in 14 (201, 202 and 207:
# the first GoToPos taken in tick 9 or 10, the first move in update 14)
S2_WOODY_START_TICKS = 13
# ... and his pick-up: the use's handler runs in the tick after his walk's
# last move and builds the container's `open` (objects.xml: time 0, a job of
# two ticks), the `take` three ticks after it (0x1000b790, 0x1000c18a) with
# a first run — its job the Loader's time + 2, PCWoodySeconds `use` — and a
# walk told meanwhile moves first two ticks after the take is done (201 on
# the original: the last move in 93, `open` 94, `take` 97, take0 97-112,
# the first move in 115; the vanity bag the same from 1146: 1168)
S2_WOODY_OPEN_TICKS = 3
S2_WOODY_TAKE_TAIL_TICKS = 2
# Woody's own start job (the same fcn.004718b0, pushed at the head of his queue at
# 0x43a207; its Woody branch fcn.00471960): its first tick idles, its second pushes
# the walk to the room `anc` (fcn.004716f0 -> fcn.004764b0, the string 0x4e0c80 — the
# hall, where the front door leads; tutorial_1's `kit`) without a first run, and on
# the third that walk's first update pushes the walk job and its mover with the
# run-now flag 1: his first move from level.xml's point (PCStart) on the third tick
# of play. The walk done, the job pushes his `start` ACTION (PCStart `start`, 10
# ticks) and ends on `normal` — only then does his queue take a command
S1_WOODY_WALK_TICKS = 2
# game.exe's nearobj trigger, the Season 1 floor tricks' notice (fcn.00471bc0:
# the actor in the object's room, not in a hideout — its flag 4, fcn.0043c2b0
# at 0x471cee — and |its x - the object's `neighbor` hotspot x| < 15,
# 0x471e13 `setl`), tested on every level tick wherever he stands
# (fcn.00472390, before the actors' pass) and delivered as the condition turns
# true (the trigger's flag 2: again only once it has turned false, its 0x200)
S1_NEAROBJ_PX = 15
# the mobile's walk-by stations whose tricked object is a nearobj trigger of
# the level's trigger.xml (the floor tricks — groundbanana, groundsoap,
# marbles, skate — are the IsFloor items): kit/microwavedirty, toi/
# toiletstuffed, anc/mum_smeared, bas/electrotrap (`once`: the trigger goes
# once delivered, 0x47254c) and 111's bed/ironingboard_burn (`always`);
# the mobile's Drawing (107), Pig (109) and Airer (111) have none — their
# reactions are the level classes' cases
S1_NEAROBJ_ITEMS = {'Microwave', 'Toilet', 'MumPicture', 'ElectricTrap', 'Iron'}
# Season 2's one nearobj trigger (the levels' trigger.xml; GameLogic.dll tests
# it on every level tick the same way, fcn.1003f573: flag 4, the room,
# |dx| < 15 at 0x1003f7d0): 208's elephant/tap_electricity, `electrify`,
# `always`
S2_NEAROBJ_ITEMS = {'ElectricTap'}
WALK_PX_PER_TICK = {
    # role: (along the floor, up or down the room, up or down the stairs — Season 2's stair
    # gaits; Season 1 has no stairs to walk)
    'Rottweiler': (8, 3, 5),       # neighbor mg1 8 / mg0 3, stair1 8 / stair0 5
    'Mother': (8, 3, 5),           # the same records on mother and olga (Season 2)
    'Olga': (8, 3, 5),
    'Woody': (17, 6, 6),           # woody mg1 17 / mg0 6, stair1 17 / stair0 6
    'Woody_sneak': (5, 2, 2),      # sn1 5 / sn0 2 (no stair record: the room's)
}
# Season 2: the `start` px of the gait records facing right / left (generic objects.xml
# mg1 / mg3, the Mother's and Olga's the same; woody mg1 / mg3 8, sn1 / sn3 2) — a
# movement's first horizontal step from the stand facing its way is that much longer
S2_START_PX = {
    'Rottweiler': (8, 10),
    'Mother': (8, 10),
    'Olga': (8, 10),
    'Woody': (8, 8),
    'Woody_sneak': (2, 2),
}
# The neighbour's gaits, Season 1: the actor's +0x38 indexes the facing tables 0x51b5f0 /
# 0x51b648 (0 mg, 1 sn, 2 mr, 3 mrwc, 4 mgbowling1 in both, 5 skate1 in both, 6 piewalk) and
# fcn.0047c7f0 moves him by that record. The level class sets it before a GoTo and back to 0
# at the next case — directly (+0x38) or by a step (fcn.0045f6b0, the value at +4, run by
# 0x479660): the run (2, and 3 on the toilet runs — ebx = 3 from the classes' prologues) on
# every level's `noise` case (the pets' alarm, 107-114: 0x458e6b, 0x45e43f, 0x46b50e, 0x4615a4,
# 0x4563d3, 0x46508c, 0x454262, 0x46834a), the toilet and first-aid rushes (102 0x470034, 103
# 0x45f3e7, 105 0x46ea8a, 106 0x46d0f5, 108's rinse 0x45d729), the antenna's shout (101
# 0x4710e3, 102 0x46fe74), the extinguisher's fetch and the way back to the burning barbecue
# (110 0x45fffe, reset 0x460339), 113's main valve after the flood and heat valve after the hot
# heater (0x452a1c, 0x452497) and 112's way back in after the skate (0x463335); the skate's
# slide to the window (112 0x46312f, 5) and the bowling ball's carry to the window (105
# 0x46e4d3, 4). generic/objects.xml's mr1 18 / mr0 9 (the mrwc records of level_sofa, bath,
# piano and suntan the same), level_fitness's skate1 18, level_piano's mgbowling1 9.
# Season 2 (GameLogic.dll): the actor's +0x3c indexes 0x100de870 / 0x100de8dc (mg, mg, mr,
# mrwc, mgbowling1, skiwalk, mg_fifi, stair — UTF-16 literals at 0x100ab550-0x100ab5ac); a
# level script sets 2 before a walk (fcn.1000e3e0) and the GoTo step's run flag (+0xd,
# fcn.10007df9: the saved gait restored at its end) does the same — generic/objects.xml's
# neighbor, mother and olga carry mr1 18 / mr0 9, and the stairs keep their stair records.
GAIT_PX_PER_TICK = {
    ('Rottweiler', 'run'): (18, 9),       # (along the floor, up or down the room)
    ('Mother', 'run'): (18, 9),
    ('Olga', 'run'): (18, 9),
    ('Rottweiler', 'bowling'): (9, 9),    # mgbowling1 in both tables
    ('Rottweiler', 'skate'): (18, 18),    # skate1 in both tables
}


def rule(name):
    """the diagnostics' switch: NFH_PC_RULES=walk,doors,sight,durations names the PC rules to keep,
    the others fall back to the mobile's (all on when unset) — for bisecting a plan"""
    keep = os.environ.get('NFH_PC_RULES')
    return keep is None or name in keep.split(',')


def walk_speed(role, sneaking, vx, vy, climbing=False, stairs=False, gait='walk'):
    """The multiplier of the pawn's Velocity that moves it at the PC's pace, divided by the
    velocity's own length (the mobile's force). A plain walk moves at the floor record whatever
    its direction: the PC walks along the room's path and steps a tick or two off it to a
    hotspot, while the mobile scene's depth offsets to its items are the remaster's own (the
    axis-by-axis mix over them made the Season 2 laps 20-30 % longer than the PC video's). A door
    approach — the pawn's DOOR_CLIMB / DESCEND states, the PC's ~50 px up to a back door and down
    from its twin — moves at the room's vertical record (`climbing`), or at Season 2's stair
    record on its stairs (`stairs`); tools/pcref/lap_model.py checks those climbs against the
    video. Another gait of the PC case (`gait`: GAIT_PX_PER_TICK, Season 1 — the run, the
    bowling ball's carry) takes its own records. None for a pawn without a record (the Kid
    keeps the mobile's)."""
    rec = WALK_PX_PER_TICK.get('Woody_sneak' if (role == 'Woody' and sneaking) else role)
    n = math.hypot(vx, vy)
    if rec is None or n == 0.0 or not rule('walk'):
        return None
    h, v, st = (r * TICKS_PER_SECOND / PX_PER_UNIT for r in rec)
    if (role, gait) in GAIT_PX_PER_TICK:
        gh, gv = (r * TICKS_PER_SECOND / PX_PER_UNIT for r in GAIT_PX_PER_TICK[(role, gait)])
        h = gh
        if not stairs:
            v = gv
    pace = (st if stairs else v) if climbing else h
    return pace / n


# -- the door transit (docs/PC_VERIFICATION.md "door transit") ----------------------------
# Every door of Season 1 is a <door> of the level's objects.xml with two actions per actor:
# `enter` on the near door, `leave` on the far one, each `time` ticks long, the same figures
# on every door of a type across the 14 levels — the neighbour 19 + 19 through a side door
# and 11 + 22 through a back door, Woody 15 + 23 (right), 18 + 24 (left), 9 + 25 (back) —
# but the front door's pair for Woody on twelve of them (anc/fro's `enter` 18, fro/anc's
# `leave` 23 or 25), which the overlays carry per door (Door.pc_door_ticks).
# game.exe's door step (vtable 0x4e5370, update 0x474590 -> fcn.004741e0) places the actor
# at the far door's hotspot — its room pointer follows the placement (fcn.00448d70) — and
# pushes ONE ACTION step (fcn.00478030 over fcn.00477ed0, vtable 0x4e546c) of two entries,
# the near door's `enter` and the far door's `leave`; the ACTION update starts every entry
# in its one pass over them (the loop 0x477391-0x47793c) and times the step by the longest
# (the running max at 0x477785-0x4777ab, less the step's +0x20, which the door step leaves
# at 0): the two clips run at once, the pass lasting the longer, the far `leave` on every
# door — its time + 2 (E14's frames at 197.9-199.4 s and 202.6-204.5 s: the kitchen's side
# door 17-18 ticks, the living room's back door ~23; E10's "~3 s" from the neighbour's
# arrival at the bedroom's back door is the climb to its hotspot, 50 px at 3 a tick, and
# the pass). So a walk-up door's two strips play at once too, where the mobile runs them
# one after the other (Door.cs, Pawn._begin_transit), and the pawn is placed at the far
# door as the pass starts (the mobile warps at its end). The mobile strips keep their
# frames (the neighbour's far back-door strip has 13 where the PC's has 22) and play at the
# rate that lasts the PC's ticks; in Season 2, whose doors are not <door> objects, they
# run a frame a tick as before.
DOOR_CLIP_FPS = 12.0
DOOR_CLIP = re.compile(r'^(Woody|Rottweiler|Mother|Olga|Kid)Door(Left|Right|Back)(Enter|Leave)$')
# each clip lasts its ACTION step, the action's time + 2 (its start and its
# timer's time + 1 updates; tools/pcref/lap_model.py job_ticks)
DOOR_TICKS = {                    # (the near door's `enter`, the far door's `leave`): the
                                  # pass lasts the longer, the far door's on every door
    ('Rottweiler', 'Back'): (13, 24), ('Rottweiler', 'Left'): (21, 21), ('Rottweiler', 'Right'): (21, 21),
    ('Woody', 'Back'): (11, 27), ('Woody', 'Left'): (20, 26), ('Woody', 'Right'): (17, 25),
}
SEASON2 = False                   # apply_overlay sets it from the level's name


def door_ticks(role, side, nfh2=None):
    """(near, far) ticks of a pawn's Season 1 door pass; None off the rule, in
    Season 2, and for the pawns without <door> actions (the Mother, Olga)"""
    if not is_pc() or not rule('doors') or (SEASON2 if nfh2 is None else nfh2):
        return None
    return DOOR_TICKS.get((role, side))


# Season 2 (GameLogic.dll): a door pair is one step (vtable 0x100ab1b8, fcn.1000340b /
# 0x10003a19) — the walk up to the near door's `<actor>_in`, then the near door's `enter`
# and the far door's `leave` around the placement at `<actor>_out` when the near door has
# an enter action for the actor (fcn.10003647, fcn.10003236), else a movement straight
# from `<actor>_in` to `<actor>_out` (fcn.100037f8 -> fcn.100090bd); the next walk comes
# down from `<actor>_out` to the far floor (fcn.10009177's first waypoint). A movement
# steps one axis a tick at the gait's records (fcn.10009215), each axis run to its
# waypoint ceil(px / record) ticks. The overlays carry each Transition's pass in px of
# the PC scene per pawn (PCPass, tools/pcref/pc_walks_s2.py): `in` and `out` the
# vertical runs off and back onto the floors, `dx`/`dy` the straight movement or
# `enter`/`leave` the two clips.
def s2_pass_ticks(role, gait, p, sneaking=False):
    """the ticks of a Season 2 door pass `p` (a PCPass entry, or the part of one
    a piece of the hop is timed by: `in`, `dx`/`dy` or `enter`/`leave`, `out`)
    for the pawn's gait. The `in` run splits at `nb`, the near door's `<actor>`
    hotspot the route's movement comes up or down to before the pass's own
    goes on to `<actor>_in` (fcn.1000901b / fcn.10003130); `out` follows the
    run `ox` along x at `<actor>_out`'s y where the far floor line ends short
    of it (fcn.10003454); `jt` adds the job boundaries' ticks of the pieces
    present — [`in`, the straight or the enter/leave, `out`] (each job pushed
    with a first run in the tick the last is done: tools/pcref/lap_model_s2.py
    walk_span)"""
    rec = WALK_PX_PER_TICK.get('Woody_sneak' if (role == 'Woody' and sneaking) else role)
    if rec is None:
        return None
    h, v = rec[0], rec[1]
    if (role, gait) in GAIT_PX_PER_TICK:
        h, v = GAIT_PX_PER_TICK[(role, gait)]

    def run(d, s):
        d = abs(d)
        return -(-d // s) if d else 0
    jt = p.get('jt') or (0, 0, 0)
    t = 0
    if 'in' in p:
        nb = p.get('nb', 0)
        t += run(nb, v) + run(p['in'] - nb, v) + jt[0]
    if 'out' in p:
        ox = p.get('ox', 0)
        tx = run(ox, h)
        if ox and p.get('oxs'):
            # the run along x leaves the stand the straight movement that
            # way ended in (ms1 / ms3): its first step is the gait record's
            # `start` px longer (GameLogic 0x10009332; generic objects.xml:
            # mg1 8 + 8, mg3 8 + 10) — 209's bazaar door on the original:
            # the pass to 385, then 370 in one tick, the 15 px of `ox`
            st = S2_START_PX.get('Woody_sneak' if (role == 'Woody' and sneaking) else role, (0, 0))[0 if ox > 0 else 1]
            tx = 1 + run(max(abs(ox) - h - st, 0), h)
        t += tx + run(p['out'], v) + jt[2]
    if 'enter' in p:
        return t + p['enter'] + p['leave'] + jt[1]
    if 'dx' in p or 'dy' in p:
        dx = p.get('dx', 0)
        tx = run(dx, h)
        if dx and p.get('dxs'):
            # a movement that leaves the stand facing its way (`dxs`: 1
            # right, -1 left): the first step the `start` px longer
            st = S2_START_PX.get('Woody_sneak' if (role == 'Woody' and sneaking) else role, (0, 0))[0 if p['dxs'] > 0 else 1]
            tx = 1 + run(max(abs(dx) - h - st, 0), h)
        t += tx + run(p.get('dy', 0), v) + jt[1]
    return t


# Season 2's walk step (GameLogic.dll fcn.10009889, one a tick): fcn.10009215 computes the
# movement's next place — towards its first waypoint, y before x, each axis by the gait's
# record of that facing (the tables 0x100debe8 down, 0x100de870 up, 0x100de8dc right,
# 0x100de8b0 left), the first step along the floor from the stand facing its way the
# record's `start` px longer (0x10009332, 0x100093e5: the movement's +0x2c and the actor's
# animation `ms1` / `ms3`) — and with no waypoint left fcn.10009177 sets one: off the
# target's x, down or up to the room's floor line first (the room path's first point, the
# movement's +0x20), then along it to the target's x, then to the target's height. Then
# fcn.10009489 tests that place against the room's other actors — the same room pointer
# (fcn.10040a7d), not paused (flag 0x100000, fcn.1000885f), not playing `inv`
# (0x100e1b90) — one after the other: one within 15 px of the place across and 50 along
# (0x10009649, 0x10009659) that the step heads at (0x10009662-0x10009670), the movement's
# target outside that box around him (0x10009676-0x1000969d: with the target inside it
# the step is taken and no other actor looked at), is walked round — the waypoints
# dropped (fcn.10009b7e) and a detour set, the step recomputed at once (fcn.10009215 at
# 0x10009807) and the pass going on over the actors left — when he stands, and stops the
# step when he walks (his flag 0x80000, which the step sets on a move, 0x1000991b, and
# clears on a stop and at the arrival, 0x1000986d, 0x10009a49): a tick with no move, the
# mover's own flag cleared. The detour of a step along the floor (0x100096cf-0x1000975b):
# straight up or down from where the mover stands to 15 px beside the actor's height —
# below him (y + 15) when he stands above the mover or on or above the floor line, else
# above (0x10009706-0x1000971b); on the target's side where the target's x is within 50
# px of his (0x100096ed-0x10009701) — and along there to 50 px past his x, the target's x
# if that comes first (0x10009733-0x10009753); fcn.10009177 then takes the mover back to
# the floor line, or with the target's x reached straight to its height. The detour of a
# step up or down (0x1000975d-0x100097c9): along to 50 px beside his x at the mover's
# height — the side the room's path has the 50 px on (its ends, the movement's +0x1c and
# +0x24), with both the target's side — and on the way up two more waypoints, up there to
# the blocked place's height and back over to it.
S2_CHECK_ACROSS = 15              # px, 0x10009649
S2_CHECK_ALONG = 50               # px, 0x10009659 (and the detour's 50 px past him)


def s2_walk_rec(role, gait='walk', sneaking=False):
    """(along, across, (start right, start left)) px a tick of a Season 2 gait: the
    records the walk step moves by (WALK_PX_PER_TICK, GAIT_PX_PER_TICK, S2_START_PX);
    None for a pawn without one"""
    key = 'Woody_sneak' if (role == 'Woody' and sneaking) else role
    rec = WALK_PX_PER_TICK.get(key)
    if rec is None:
        return None
    h, v = rec[0], rec[1]
    if (role, gait) in GAIT_PX_PER_TICK:
        h, v = GAIT_PX_PER_TICK[(role, gait)]
    return h, v, S2_START_PX.get(key, (0, 0))


def s2_walk_next(cur, wps, target, floor, rec, stand=None):
    """fcn.10009215 with fcn.10009177: the place the movement at `cur` steps to —
    `wps` its waypoints (the list is filled here when empty), `target` its end,
    `floor` the room's floor line, `rec` the gait's records (s2_walk_rec), `stand`
    1 / 3 while the actor still plays the stand facing right / left"""
    x, y = cur
    if not wps:
        if x != target[0]:
            wps.append((x, floor) if y != floor else (target[0], floor))
        else:
            wps.append((target[0], target[1]))
    wx, wy = wps[0]
    h, v, st = rec
    if y < wy:
        return x, min(y + v, wy)
    if y > wy:
        return x, max(y - v, wy)
    if x < wx:
        return min(x + (st[0] if stand == 1 else 0) + h, wx), y
    if x > wx:
        return max(x - (st[1] if stand == 3 else 0) - h, wx), y
    return x, y


def s2_walk_check(cur, nxt, wps, target, floor, bounds, rec, others, stand=None):
    """fcn.10009489 on the step from `cur` to `nxt`: `others` the room's visible
    actors as (x, y, walking, key); returns (place, blocker) — the place the step
    takes (the recomputed one after a detour, which rewrites `wps`) and the key
    of the last actor walked round, or (None, key) where a walking actor stops
    the step (a movement off a route ends there, its target the mover's place,
    0x10009851-0x10009860 — the caller's)"""
    by = None
    for ox, oy, walking, key in others:
        sx, sy = nxt[0] - cur[0], nxt[1] - cur[1]
        if abs(oy - nxt[1]) >= S2_CHECK_ACROSS or abs(ox - nxt[0]) >= S2_CHECK_ALONG:
            continue
        if (ox - nxt[0]) * sx <= 0 and (oy - nxt[1]) * sy <= 0:
            continue                      # not heading at him
        if abs(ox - target[0]) < S2_CHECK_ALONG and abs(oy - target[1]) < S2_CHECK_ACROSS:
            return nxt, by                # the target beside him: the step is taken
        if walking:
            return None, key
        del wps[:]
        if sx:
            if abs(target[0] - ox) < S2_CHECK_ALONG:
                y2 = oy + S2_CHECK_ACROSS if target[1] >= oy else oy - S2_CHECK_ACROSS
            elif oy < cur[1] or oy <= floor:
                y2 = oy + S2_CHECK_ACROSS
            else:
                y2 = oy - S2_CHECK_ACROSS
            wps.append((cur[0], y2))
            x2 = max(ox - S2_CHECK_ALONG, target[0]) if ox - nxt[0] < 0 \
                else min(ox + S2_CHECK_ALONG, target[0])
            wps.append((x2, y2))
        else:
            left, right = ox - S2_CHECK_ALONG, ox + S2_CHECK_ALONG
            if bounds is not None and bounds[0] > left:
                side = right
            elif bounds is not None and bounds[1] < right:
                side = left
            else:
                side = right if target[0] >= cur[0] else left
            wps.append((side, cur[1]))
            if sy < 0:
                wps.append((side, nxt[1]))
                wps.append((nxt[0], nxt[1]))
        by = key
        nxt = s2_walk_next(cur, wps, target, floor, rec, stand)
    return nxt, by


def s2_walk_ticks(cur, target, floor, bounds, rec, others=(), stand=None, wps=None, limit=2000):
    """the ticks of a movement from `cur` to `target` past the standing actors
    `others` (s2_walk_check; a walking one is passed): the steps fcn.10009889
    takes until the place is the target's (0x10009a55-0x10009a66)"""
    wps = list(wps or ())
    others = [o for o in others if not o[2]]
    n = 0
    while cur != tuple(target) and n < limit:
        nxt = s2_walk_next(cur, wps, target, floor, rec, stand)
        nxt, _by = s2_walk_check(cur, nxt, wps, target, floor, bounds, rec, others, stand)
        if nxt != cur:
            stand = None
        cur = nxt
        n += 1
        if wps and cur == wps[0]:
            wps.pop(0)                    # 0x1000999b-0x100099d6
    return n


# Season 1 (game.exe, docs/PC_VERIFICATION.md "the walking speed"): a GOTO's walk job
# (vtable 0x4e53d0, update 0x475c80) pushes a mover a leg — to the near door's standing
# point, after the door step from the far door's, at last to the target's hotspot
# (tools/pcref/pc_walks_s1.py) — and a mover (vtable 0x4e59e8, update 0x47cb50) moves one
# axis a tick at the facing's speed record: while x is off the target's, y first goes to
# the room's floor line (the room's point, fcn.0044bac0 on the actor's room, 0x47cbc6-
# 0x47cc9d), then x — its first move `start` px longer when it leaves the standing
# animation (the mover's +0x14 flag and the `ms` test, 0x47ccc6-0x47cd27: generic/
# objects.xml mg1 8 facing right, mg3 10 facing left, the runs' mr1 / mr3 the same) —
# and once x is the target's, y goes to the target's; clamped at the target, found in
# the update of its last move (0x47cf7f-0x47cfac).
S1_START_PX = {           # the first move's extra px, facing right / left (generic/objects.xml)
    'Rottweiler': (8, 10),    # mg1 / mg3, the runs' mr1 / mr3 the same
    'Woody': (12, 12),        # mg1 / mg3
    'Woody_sneak': (2, 2),    # sn1 / sn3
}


def s1_start_ok(anim, x0, x1):
    """the mover's first horizontal move takes its `start` px from the standing
    animation by name — ms1 to the right, ms3 to the left (game.exe 0x47ccce
    `ms1`, 0x47cd88 `ms3`, against the actor's +0x3c: fcn.00445070,
    fcn.00413780); `anim` None: any standing (the pawns the profile keeps no
    animation for)"""
    return anim is None or anim == ('ms1' if x1 > x0 else 'ms3')


def s1_arrival_anim(x0, y0, x1, y1, floor, anim):
    """the actor's animation as a Season 1 mover arrives: the standing one of
    its last move's facing (0x47cfb7-0x47cfdc: fcn.0047c7f0's facing into
    ms0-ms3, 0x51b610) — y last where the target's height is off the floor
    line it walked along, else x —, `anim` with no move"""
    if x1 != x0:
        y = floor if y0 != floor else y0
        if y1 != y:
            return 'ms0' if y1 < y else 'ms2'
        return 'ms1' if x1 > x0 else 'ms3'
    if y1 != y0:
        return 'ms0' if y1 < y0 else 'ms2'
    return anim


def s1_leg_ticks(role, gait, x0, y0, x1, y1, floor, sneaking=False, anim=None):
    """the ticks of one Season 1 mover from (x0, y0) to (x1, y1), px of the PC scene,
    in a room whose floor line is at `floor`, at the pawn's gait; `anim` the actor's
    animation as it starts (s1_start_ok)"""
    key = 'Woody_sneak' if (role == 'Woody' and sneaking) else role
    rec = WALK_PX_PER_TICK.get(key)
    if rec is None:
        return None
    h, v = rec[0], rec[1]
    if (role, gait) in GAIT_PX_PER_TICK:
        h, v = GAIT_PX_PER_TICK[(role, gait)]
    t = 0
    standing = True
    if x1 != x0:
        if y0 != floor:
            t += -(-abs(floor - y0) // v)
            y0 = floor
            standing = False
        sp = S1_START_PX.get(key)
        start = sp[0 if x1 > x0 else 1] \
            if standing and sp is not None and (role != 'Rottweiler' or gait in ('walk', 'run')) \
            and s1_start_ok(anim, x0, x1) else 0
        a = abs(x1 - x0)
        t += 1 + (-(-(a - h - start) // h) if a > h + start else 0)
    if y1 != y0:
        t += -(-abs(y1 - y0) // v)
    return t


def s1_leg_point(role, gait, x0, y0, x1, y1, floor, n, sneaking=False, anim=None):
    """the PC point a Season 1 mover stands on after n of its ticks from (x0,
    y0) toward (x1, y1) — s1_leg_ticks' moves: off the target's x, y first to
    the room's floor line at the vertical record, then x along it at the
    floor record (its first move `start` px longer from the standing
    animation, s1_start_ok), clamped at the target's x, then y to the
    target's height"""
    key = 'Woody_sneak' if (role == 'Woody' and sneaking) else role
    rec = WALK_PX_PER_TICK.get(key)
    if rec is None or n <= 0:
        return (x0, y0)
    h, v = rec[0], rec[1]
    if (role, gait) in GAIT_PX_PER_TICK:
        h, v = GAIT_PX_PER_TICK[(role, gait)]

    def towards(a, b, k, rate):
        d = abs(b - a)
        return b if k * rate >= d else a + (k * rate if b > a else -k * rate)
    x, y = x0, y0
    standing = True
    if x1 != x0:
        if y != floor:
            k = -(-abs(floor - y) // v)
            y = towards(y, floor, min(n, k), v)
            n -= k
            standing = False
            if n <= 0:
                return (x, y)
        sp = S1_START_PX.get(key)
        start = sp[0 if x1 > x0 else 1] \
            if standing and sp is not None and (role != 'Rottweiler' or gait in ('walk', 'run')) \
            and s1_start_ok(anim, x0, x1) else 0
        a = abs(x1 - x0)
        k = 1 + (-(-(a - h - start) // h) if a > h + start else 0)
        if n < k:
            return (towards(x0, x1, 1, h + start) if n == 1 else
                    towards(x0, x1, 1, h + start + (n - 1) * h), y)
        x = x1
        n -= k
        if n <= 0:
            return (x, y)
    if y1 != y:
        y = towards(y, y1, n, v)
    return (x, y)


def s1_arrive(moves, after=False):
    """the ticks of a Season 1 leg of `moves` mover ticks up to the update that
    reads its arrival — the door step's push, the walk job's end (tools/pcref/
    lap_model.py arrive). The walk job pushes each mover with the run-now flag 1
    (0x4760ad, 0x476148): the first move falls in the tick the leg opens in (the
    GOTO's first update, a leave's or a pass's last tick; an `after` leg — a pass
    before it — counts from the tick after that). The mover reads its arrival in
    the update of its last move (0x47cf93-0x47d00d) and the walk job under it in
    the same tick; a mover of one move is done inside its push, which the walk
    job does not look past (0x4760cc, 0x476167, then 0x4761a6): it reads the
    arrival on its next update. With no move, no mover: the walk job reads it in
    the update itself (0x476004, 0x476136) — after a pass, in its last tick"""
    a = 0 if moves == 0 else (1 if moves == 1 else moves - 1)
    return a - 1 if after else a


# the ticks a Season 1 walk's job adds after the update that reads its arrival, up to
# the next job's first update. A GOTO (vtable 0x4e19e8, update 0x44a7b0) reads it in
# the tick its walk job ends (+0x15, the actor on its point: 0x44a870-0x44a8ef), sets
# +0x14, pushes its follow-up with the run-now flag 1 and returns not done (0x44a961-
# 0x44a99a, 0x44aaac); it is done on its next update (+0x14: 0x44a81b -> 0x44aad8): the
# tick after, and the next job — the next case's, after the level class's switch, or a
# list's next element, pushed with the run-now flag 0 — a tick later: 'goto' 2. A
# GOTOENTER's follow-up is its ENTER step (fcn.00479f10 -> fcn.0044ad10), whose ACTION
# `enter` starts in that tick (0x4739a8-0x4739cb) and the GOTO is done under it: 'enter'
# 0. A room's GoTo (fcn.004764b0, update 0x4762e0) is done under its walk job (+0x10:
# 0x476335 -> 0x476407): 'room' 1. CreateGoToObjXJob's (vtable 0x4e1a48, update
# 0x44b750) reads the point before it walks (0x44b7ac-0x44b82e -> 0x44b8c9) and is done
# on its next update (+0x1c: 0x44b786 -> 0x44b7a4): 'x' 2, with no walk 2 in all. Woody's
# click (fcn.0043f5b0) builds a GOTO whose follow-up is his action, the door step or his
# hideout's ENTER (fcn.0044ad10 at 0x43f90d): 'enter'; on the floor a walk job alone
# (fcn.004757a0 at 0x43fbdf), his walk's end the arrival: 'walk' 0.
S1_GOTO_TAIL = {'goto': 2, 'enter': 0, 'room': 1, 'x': 2, 'walk': 0}


def s1_goto_ticks(kind, moves, after=False, own=False):
    """a Season 1 walk's ticks to the next job's first update: its last leg's
    arrival (s1_arrive) and its job's tail (S1_GOTO_TAIL); `own`: the walk job
    ends inside the GOTO's first update (no door, no move: the GOTO pushes it
    with the run-now flag 1 and returns not done, 0x44a9e6-0x44aa3b) — the
    arrival on the GOTO's second update, a tick on"""
    return s1_arrive(moves, after) + S1_GOTO_TAIL[kind] + (1 if own and kind not in ('x', 'walk') else 0)


def clip_fps(name, fps, frames=0):
    """the rate a door strip plays at: the one that lasts its PC action's ticks
    (Season 1, the neighbour and Woody), else a frame a tick"""
    m = DOOR_CLIP.match(name or '')
    if not m or not rule('doors'):
        return fps
    t = door_ticks(m.group(1), m.group(2))
    if t is None or not frames:
        return DOOR_CLIP_FPS
    return frames * TICKS_PER_SECOND / t[0 if m.group(3) == 'Leave' else 1]


def doors_concurrent(nfh2=None):
    """the near door's `enter` and the far door's `leave` start together, a
    walk-up door's too: one ACTION step of two entries (fcn.004741e0) — Season
    1's (the level's season: the Season 2 pawns but Woody carry no NFH2Path)"""
    return rule('doors') and not (SEASON2 if nfh2 is None else nfh2)


def door_warp_early(nfh2=False):
    """the door step places the pawn at the far door — and flips its zone — as
    the pass starts, before its ACTION step (fcn.004741e0)"""
    return rule('doors') and not nfh2


# -- the catch on sight (docs/PC_VERIFICATION.md "caught on sight", "a busy neighbour") ----
# game.exe: level state 3 when Woody and the neighbour hold the same room object
# ([actor+0x1c], set at the placement and at the door warp through fcn.00448d70's room
# lookup), neither carries flag 4 — inside an object with the hideout flags 0x140: Woody's
# hideouts, the neighbour's `neighbor_hideout` bed of 109 (fcn.004737a0 at 0x473951) — and
# the +0x78 byte is clear, which it always is. No busy, sleeping or blocking-animation window
# (the mobile's IgnoreWoodyWhenUse, IsSleeping and Blocking clauses are the remaster's). The
# neighbour asleep in his hideout is woken by noise 1 in his room: a walking Woody's speed
# record carries noise 1, a sneaking one 0 (generic/objects.xml).
SEES_WHILE_BUSY = True


def sees_while_busy(nfh2=False):
    """Season 1 only: Season 2's catch is GameLogic.dll's watch predicate (s2_sight)"""
    return SEES_WHILE_BUSY and not nfh2 and rule('sight')


# The Season 1 pets (the dog and the parrot share game.exe's class, vtable
# 0x4e3004; its tick fcn.0045bfa0, docs/PC_VERIFICATION.md "The alerters"):
# asleep (2) until a noise of 1 in the room or the whistle wakes it (3: the
# `wakeup` action, the timer set to 72 ticks at 0x45c153), then awake (4): it
# barks while Woody is in its room unhidden, else whines while the
# neighbour is, else idles — the timer counts only there (0x45c45a-0x45c46f)
# and at 0 it falls asleep (1: `fallasleep`, then 2). An action on its queue
# holds the class's step, so the bark and the whine count nothing.
S1_PET_AWAKE_TICKS = 72
# the `wakeup` action of each pet (generic/objects.xml: time auto over
# generic/anims.xml's `wakeup`, a oneshot of 8 frames the dog, 11 the parrot,
# which Loader.dll stores less one — 0x1000a9e6-0x1000aa05 — and its ACTION
# step lasts two more): the first bark — its noise 2 the neighbour's
# `alarm`, the `startle_woody` it posts — comes as it ends (state 3 pushes
# it, state 4 barks on the next free tick)
S1_PET_WAKEUP_TICKS = {'Dog': 9, 'Chili': 12}
# a bark and a whine (generic/objects.xml: the dog's bark1/bark3 time 35
# noise 2 and whine1/whine3 time 23, the parrot's 22 and 29): actions on the
# pet's queue, each holding the class's step to its end — every bark's
# noise 2 the neighbour's `alarm` again, the whine a pose while he is in the
# room; state 4 decides again only as one ends (fcn.0045bfa0). Each is
# (ticks, the remaster's clips it spans): generic/anims.xml's dog bark1 runs
# its 18-frame bark twice in the 35 ticks and poor1 its 12-frame whine twice
# (the remaster's clips are one motion each: the alert pair, two PoorSequence
# clips); the parrot's bark1 is one 22-frame scream (one AlertLeft/Right
# clip), its whine one clip of the remaster's PoorSequence (its idle)
S1_PET_BARK = {'Dog': (37, 2), 'Chili': (24, 1)}      # the steps: the time + 2
S1_PET_WHINE = {'Dog': (25, 2), 'Chili': (31, 1)}


def s1_pets(nfh2=False):
    """Season 1's pets under the profile: the PC class's awake timer and its
    whine at the neighbour (AlerterFSM's PC terms)"""
    return is_pc() and not nfh2 and rule('pets')


# -- the Season 2 catch (docs/PC_VERIFICATION.md "detection", tools/pcref/pc_catch_s2.py) ----
# generic/trigger.xml: the neighbour's and the Mother's `fight` on Woody, position="room"
# type="always" — Loader.dll's trigger parser (0x1000a869-0x1000a936: room 1, nearobj 2,
# house 4; once 0x1000, always 0x2000) into AddObjectTriggerMsg (GameLogic fcn.1004fa5c), the
# level tick's watch walker (fcn.1003fc90) and predicate (fcn.1003f573) under mode 1: both room
# pointers set and equal — none from a pass's `<actor>_in` to its `<actor>_out` (fcn.100037f8,
# fcn.10003647, fcn.10003454) — the target placed (0x20), neither party's flag 4: the enter step
# into a hideout or neighbor_hideout object to the leave step's end (0x100067e9, 0x10006ab7) and
# the level steps' own sets and clears (Item.pc_hideout). No busy, sleep or animation term.
def s2_sight(nfh2=False):
    """the Season 2 catch is the PC's room and flag-4 rule"""
    return nfh2 and rule('sight')


# The Season 2 respawn (docs/PC_VERIFICATION.md "the catch", "the respawn timer"): the catch
# fiber (vtable 0x100ab278, fcn.100061dc) runs on Woody's queue. Case 4 picks the room
# (fcn.10005f58, World._pc_respawn_zone), puts Woody 900 px above the middle of its path
# (0x10006336) and pushes his `respawn` action in front of the fiber (generic/objects.xml: the
# fall of 900 px over its ticks 0-5 and the landing; time auto over the 38 frames of
# generic/anims.xml's `respawn`, 37 by the Loader's rule, a DoActions job of 39 ticks). Case 5,
# once that job is done, clears the catch's flag 0x10000 on Woody and takes the life
# (fcn.10042471): the status' respawn timer gets leveldata.xml's respawntime, 60 ticks
# (0x100424b6), the level update counts it down (0x10044725), and while it runs the `fight`
# and `die` behaviours of generic/trigger.xml refuse Woody (their predicates fcn.1003d526 /
# fcn.1003cd8e read it through fcn.10040123) and GFXEngine draws him outlined (the message of
# 0x10042515 / 0x10044765, visitor slot 80 0x1000ac00: the flag +0x39 of his sprite, which
# draw slot 10 (0x10011c50) turns into four black copies one px off under the frame). On the
# last life (status +0x14 at 1, fcn.1004012a) case 4 skips the fall and case 5 ends the level
# (slot 13 with 0, 0x100424dc).
S2_RESPAWN_ACTION_TICKS = 39
S2_RESPAWN_TICKS = 60
# the `respawn` action's <translation object="true" starttime="0" endtime="5"
# destination="0/900"/> (generic/objects.xml): (start, end, px down), applied by
# the DoActions job on every tick of its count (fcn.100015c4, World._pc_landing_tick)
S2_RESPAWN_FALL = (0, 5, 900)
# the catchers' `fight` on Woody (generic/objects.xml, under Woody's actor): time auto over
# the longer of fight_woody and fly_away_neighbor / fly_away_mother (41 / 44 and 50 / 50
# frames: 43 and 49 by the Loader's rule), a DoActions job of that plus 2 ticks — the
# catch fiber's cases 2-3 wait it out on Woody's fly_away (0x1000647c, 0x10006420) and
# case 4 follows. The animations are the remaster's FightWoody / MotherHitWoody frame
# for frame, a frame a tick (levels/pc/Season2.overlay.json, tools/pcref/pc_respawn_s2.py)
S2_FIGHT_TICKS = {'Rottweiler': 45, 'Mother': 51}


def s2_respawn(nfh2=False):
    """Season 2's respawn is the catch fiber's: the room of fcn.10005f58, the landing, the
    respawn timer"""
    return nfh2 and rule('sight')


def s2_routes(nfh2=False):
    """Season 2's walks between rooms take the PC path finder's route (world.pc_route, the
    GoTo's Dijkstra over the rooms' door hotspots, fcn.1000a421) from wherever they start"""
    return nfh2 and rule('walk')


def gait_speed(role, gait):
    """u/s along the floor of a Season 1 gait record (the skate's slide), None without one"""
    rec = GAIT_PX_PER_TICK.get((role, gait))
    if rec is None or not rule('walk'):
        return None
    return rec[0] * TICKS_PER_SECOND / PX_PER_UNIT
