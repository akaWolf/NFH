#!/usr/bin/env python3
"""The Season 2 neighbour's station durations into the overlays: the code's where
the level script's lap is read, the PC videos' elsewhere.
    python3 tools/pcref/pc_durations_s2.py            # print the pairing
    python3 tools/pcref/pc_durations_s2.py --write    # rewrite the PCUseSeconds patches
On the levels of CODE the stays are GameLogic.dll's (tools/pcref/lap_model_s2.py
code_stays: the parts of the untricked lap — the DoActions' `time` or clips, a
hideout's enter/leave, a bar's ticks — summed per mobile item by its PAIRS); an
item the model leaves untimed (209's fire fakir, whose `spit` is untimed) falls
back to the video.
The video: the PC lap is the HUD bubble's span sequence of docs/PC_LAPS_DETAIL.md
(its second lap, the first starts mid-station); a span runs from the icon's
appearance — the walk to the station — to the next icon, so the stay is the span
less the walk the profile's neighbour takes to that station (the port's idle laps
under the profile: scratchpad s2_idle_visits.json = per visit its `using` stay and
the gap since the previous stay — since 2026-09-23 with the PC's door passes and
station runs, tools/pcref/pc_walks_s2.py, so the walk taken off is the PC's). A PC
span that covers several consecutive mobile uses is split over them in the port's
own proportions. The overlay entry PCUseSeconds carries one value per visit of the
item, cycling (RoutineAction._pc_use_seconds, the Season 1 mechanism).
"""
import json
import os
import re
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCRATCH = os.environ.get('NFH_SCRATCH', '/tmp/claude-1000/-home-akawolf-projects-own-NFH/ac3a80a3-83a6-48a6-96d4-81dc371f54eb/scratchpad')
VISITS = os.path.join(SCRATCH, 's2_idle_visits.json')
VISITS_S1 = os.path.join(SCRATCH, 's1_idle_visits.json')   # runs/idlepc4, the Season 1 idle laps
# a PC bubble name -> the mobile uses it covers, in order
ALIAS = {
    'Puddle/Rail': ['WaterPuddle', 'DeckRail'],
    'Toilet': ['ToiletPaper', 'ToiletFlush'],
    'Gong': ['GongDrumstick'],
    'TableTennis': ['TabbleTennis'],
    'WaterSkis': ['WaterSkiis', 'WaterSkiis'],
    'DeckChair(mum)': ['DeckChair'],
}
# Season 1: the PC bubble names against the mobile's stations (the toilet, the
# phone and the vacuum are PC stations the mobile's routine has not)
ALIAS_S1 = {
    'Sofa/TV': ['Sofa'], 'Cake+Candle': ['Candle', 'BirthdayCake', 'BirthdayCake'],
    'Sink(shave)': ['SinkAftershave', 'SinkDeodrant'], 'Deodorant': ['Deodrant'],
    'Coffee': ['CoffeeMaker'], 'DeckChair': ['Shezlong'], 'Pottery(Diesel)': ['DieselChair', 'DieselGenerator'],
    'MumStatue': ['MumStatueFootStool'], 'Wine': ['SteakWine'],
}
PER_LEVEL = {
    105: {'Plant': ['PlantStink']},
    108: {'Plant': ['Plant']},
    213: {'MechanicalBull': ['MechanicalBullControls', 'MechanicalBullControlsWait', 'MechanicalBullControls']},
    212: {'AztecThrone': ['PreAztecThrone', 'AztecThrone'], 'ParrotLedge': ['PreParrotLedge', 'ParrotLedge']},
    # the PC does the Taj before the shoes (no first shoe visit): the Taj span
    # is the Taj's alone, the shoe span the second shoe visit's
    209: {'TadjMahal': ['TadjMahal'], 'HotShoe': ['HotShoe']},
    210: {'DogBasket#2': ['DogBasketPut']},
}
SKIP = {'Fifi', 'Mother', 'ToiletMen', 'Rake',
        'Toilet', 'Phone', 'Vacuum', 'Towel', 'Candy', 'MagnesiumBottle'}   # other actors' icons, a walk-by without a use; Season 1 stations the mobile routine has not or takes in a second
# stations kept out of the whole-stay pairing per level: 202's swim is timed
# per clip with its wait for Olga's sub (CLIPS, WAITS below). (214's
# neighbour-Mother handshake is the PC's under the profile since 2026-09-23 —
# he polls her at the pistol, GameLogic 0x1003abc9-0x1003ad7d,
# RottweilerMotherBehaviour — and its stays are the code's.)
# 206's pillow errands are the lesson's, which the profile runs by the PC's
# scripts and job ticks (runtime/tutorial.py TutorialPC206)
SKIP_LEVEL = {202: {'Swimming'}, 206: {'DeckChair(mum)', 'Pillows'}}
# a station's clips at the PC's ticks (PCClipSeconds): mobile clip -> the code's
# part — (object, action) of the level data, ('bar', step) the ticks the step's
# fcn.1000e7f2 pushes, ('anim', actor, clip) a clip's frames (a loop's pace).
# 202's swim (GameLogic 0x10022410, 0x10022046, 0x10021d68): he waits at the
# shore, the kid's sub dives and runs ashore, he goes into the sea (its
# `enter`), holds the bar, and the GoTo to the bridge leaves the sea (its
# `leave`); tricked, the shark's bar (0x10021fb9)
CLIPS = {202: {'Swimming': {'WaitSea': ('anim', 'neighbor', 'waitsea'),
                            'EnterSea': ('beachright_theocean', 'enter'),
                            'SeeSub': ('bar', 0x10021d68),
                            # (the shark sea's bar, then its leave step:
                            # the step's own tick under ICON goswim and the
                            # `leave`, 2 ticks, before the SHOUT — the bar
                            # done in 4312, the shout2 built in 4315; the
                            # mobile's tricked set has no clip for the leave)
                            'SeeShark': ('parts', (('bar', 0x10021fb9), ('ticks', 1),
                                                   ('beachright_theocean_shark', 'leave'))),
                            # (the bridge's step runs — its ICON, its GoTo —
                            # and the route's leave of the sea comes the tick
                            # after: ICON bridge in 528, the first move in 550)
                            'LeaveSea': ('parts', (('ticks', 1), ('beachright_theocean', 'leave')))},
               # his mat and beer (the mat step 0x10022c8d: the hideout's `enter`,
               # the bar of 120 ticks over the mobile's seven sleep clips; the
               # beer step 0x1002299f: the `use`, getbeer — tricked the crab's,
               # takecrab — and the `leave`): its flag 4 ends where the PC's does
               # (the lie-down the visit's first clip after his walk: with
               # the step's own ticks, 'step')
               # (the beer step's own tick opens its first clip; the mat's
               # switch back after the `leave` closes its last: 0x1002299f)
               'BeerMat': {'BeachLayDown': ('beachright_mat_hn_guarded', 'enter', 'step'),
                           'BeachPinLayDown': ('beachright_mat_hn_guarded', 'enter', 'step'),
                           'BeachSleep': ('bar', 0x10022c8d, 7),
                           'BeachSleepCrab': ('bar', 0x10022c8d, 7),
                           'BeachGetBeer': ('beachright_mat_hn_guarded', 'use', 'step'),
                           # (tricked, the beer step's list is under the
                           # wrapper: the scene's start a tick before the
                           # crab's `use` — the bar done in 3980, Woody held
                           # from 3981, the record's 21 paid in 4004 — and the
                           # mat's `leave` is an element of that list before
                           # the SHOUT, no switch behind it: from 4020, the
                           # shout2_light in 4026)
                           'BeachCrabGetBeer': ('beachright_mat_hn_guarded_manip', 'use', 'wstep'),
                           'BeachGetUp': ('parts', (('beachright_mat_hn_guarded', 'leave'), ('ticks', 1))),
                           'BeachGetUp@tricked': ('beachright_mat_hn_guarded_manip', 'leave')}},
        # 209's Taj Mahal (the curtain's bar step 0x10020bc6: its own tick at
        # the place of the last, fcn.1000e7f2's 120 ticks behind the curtain;
        # then the take step, 0x10020806, its own tick and the curtain's
        # `leave` under its icon — the slippers, PCIconClips): the mobile's
        # bar ends with the PC's
        209: {'TadjMahal': {'TadjMahalStay': ('parts', (('bar', 0x10020bc6),)),
                            'TadjMahalLeave': ('parts', (('ticks', 1), ('tadj_mahal_curtain', 'leave')))}},
        # 210's deck chair (his chair step 0x100195a4: the hideout's `enter`,
        # the bar of 120 ticks over the mobile's four sun clips; then the
        # chair's `wakeup` and the awake loop he waits in for the Mother's
        # call, 0x10018f4a; the call's step leaves it, 0x1001911e)
        210: {'DeckChair': {'ChairEnter': ('beachleft_deckchair_guarded', 'enter', 'step'),
                            # tricked, the hedgehog chair's (0x1001964b)
                            'ChairHedgehogEnter': ('beachleft_deckchair_hedgehog', 'enter', 'wstep'),
                            # (and the wrapper's end at its place, the
                            # instant before the SHOUT: the leave built in
                            # 5770 on the original, the shout2 in 5801)
                            'ChairHedgeHogLeave': ('parts', (('beachleft_deckchair_hedgehog', 'leave'),
                                                             ('ticks', 1))),
                            # the pole's linked variant: the chair's
                            # `electrify` between the two (0x1001964b's
                            # PRESENT pole_damaged)
                            'ChairElectrify': ('beachleft_deckchair_hedgehog', 'electrify'),
                            'ChairSun': ('bar', 0x100195a4, 4),
                            # (built by the bar's continuation in the bar's
                            # done tick, its first update the tick after:
                            # the bar done in 149 on the original, the
                            # wakeup's five ticks 150-154)
                            'ChairWakeup': ('beachleft_deckchair_guarded', 'wakeup', 'step'),
                            'ChairAwake': ('anim', 'beachleft/deckchair', 'awake'),
                            # the call's step, 0x1001911e, sets its icon and
                            # pushes the hideout's leave (a tick), runs again
                            # in the leave's done tick and names the run's
                            # step, 0x10019270, whose GoTo's first move is
                            # the tick after its own (the original: ICON
                            # mother in 312, the `leave` from 313, the step
                            # again in 331, the goto in 332, the first move
                            # in 333)
                            'ChairLeave': ('parts', (('ticks', 1), ('beachleft_deckchair_guarded', 'leave'),
                                                     ('ticks', 2)))},
              # at her chair he stands for her order: her order step
              # (0x10018682) polls for him at its `neighbor` hotspot
              # (fcn.1000e172) and plays `order`, whose behavior="order"
              # (generic objects.xml), posted as its job ends (state 2,
              # fcn.1004000a at 0x10002708), sends him on to Fifi on the tick
              # after (his handler 0x1001b4f6 -> 0x1001aecc) — the order's push,
              # job and offer over the mobile's three stands
              'CallRTMother': {'Stand_Left': ('job', 'mother', 'order', 'mother', 3)}},
        # 214's pistol (his step 0x1003aa93 polls the Mother in her deck
        # chair every tick, the `wait` clip between the polls; once she sits
        # awake the `use` alone, built in the poll's own tick — the
        # arrival's where she sits already: 597, its first update 598, done
        # in 698 on the original. Tricked, the camera element, the pistol
        # shown on the ground and the manipulated pistol's `use`,
        # 0x1003ac61-0x1003ad3f — no run of the original has it yet)
        214: {'Pistol': {'PistolPlay': ('bottomleft_pistol', 'use', 'step'),
                         'PistolFire': ('parts', (('step',), ('ticks', 2),
                                                  ('bottomleft_pistol_manip', 'use')))}},
        # 205's table (his table step 0x100254d5: `play` on the guarded table
        # once Olga is there)
        205: {'TabbleTennis': {'Tennis': ('beachright_pingpong_guarded', 'play'),
                               # tricked, the egg's table (0x100254d5)
                               'TennisEgg': ('beachright_pingpong_egg_guarded', 'play')}},
        # 207's board (his board step 0x100169c5: the `dive` once the Mother
        # sits in her deck chair — the step's own ticks after his walk
        # first —, the pool's `enter`, 0 ticks by the data and its job's 2,
        # and its `leave` as the bar step walks him out: E07's bar icon
        # 18.50 s in, the model's walk 162 ticks, 2, the dive's 55 and the
        # enter's 2 before the bar step's; the wait before is the Mother's —
        # Level207MotherBehavior holds his WaitWatch)
        207: {'PoolBoard': {'PoolDive': ('parts', (('step',), ('pool_divingboard', 'dive'),
                                                   ('pool_pool', 'enter'))),
                            # the bar's step runs — its ICON, its GoTo —
                            # and the route's leave of the pool comes the
                            # tick after: ICON bar in 223, `leave` from 224,
                            # the first move in 241 on the original
                            'PoolGetOut': ('parts', (('ticks', 1), ('pool_pool', 'leave'))),
                            # (the tricked step's own `leave`, an element of
                            # its list after the pool's `enter`: no step
                            # between them — `enter` in 2841, `leave` from
                            # 2843, the SHOUT in 2860)
                            'PoolGetOut@tricked': ('pool_pool', 'leave'),
                            # tricked, the spring board's (the same step):
                            # its `dive`, the awning's `crash` (the plain one
                            # or the pole), the E2f40 pose's tick and the
                            # pool's `enter`; over the closed awning the
                            # Ef51a's tick, the Mother's deck chair's `enter`
                            # and `leave` (lap_model_s2 SCENE_STEPS)
                            'PoolSpring': ('pool_divingboard_spring', 'dive', 'wstep'),
                            'PoolAwningFall': ('parts', (('pool_awning', 'crash'), ('ticks', 1),
                                                         ('pool_pool', 'enter'))),
                            'CrashMother': ('parts', (('ticks', 1), ('pool_deckchair', 'enter'),
                                                      ('pool_deckchair', 'leave')))}}}
# a clip that opens a visit after his walk ('step'): the step's own tick
# before its first part — its sequence's first update, the tick after the
# arrival's. The step's other tick, between its ICON and its GoTo's first
# move, ends the stay BEFORE the walk: a stay timed per clip stands it out
# under the next station's icon (runtime: Routine._pc_step_tick) — the
# originals' runs, 202's mat: the arrival in 63, the `enter` from 64, the
# bar's null icon in 71 (lap_model_s2.WALK_STEP_TICKS counts both for a
# whole stay)
CLIP_STEP_TICKS = 1
# the items whose per-visit stays stand beside their clips: the clips time a
# visit whose stay is 0
KEEP_STAYS = {}
# the tricked use's clip its record pays inside (PCCreditInClip): the clip
# plays the record's action from its first tick, and fcn.1000140b credits the
# record on the tick its `time` equals the action's count — so many seconds
# into the clip (202's crab on the mat: crayfish 21 ticks into the manipulated
# mat's `use`, BeachCrabGetBeer; 205's egg: pingpong_egg 17 into the egg
# table's `play`, TennisEgg; 202's shark: its 144 clamped by the Loader to
# the shark sea's `enter` of 36, before the 119-tick bar the mobile's
# SeeShark plays — Data.tricks)
CREDIT_IN = {202: {'BeerMat': ('BeachCrabGetBeer', 'beachright_mat_hn_guarded_manip', 'use', 'crayfish'),
                   'Swimming': ('EnterSea', 'beachright_theocean_shark', 'enter', 'shark')},
             205: {'TabbleTennis': ('TennisEgg', 'beachright_pingpong_egg_guarded', 'play', 'pingpong_egg')},
             # 210's hedgehog chair: deckchair_hedgehog 9 ticks into the
             # chair's `enter`, ChairHedgehogEnter (a 'step' clip: the
             # step's own ticks first)
             210: {'DeckChair': ('ChairHedgehogEnter', 'beachleft_deckchair_hedgehog', 'enter',
                                 'deckchair_hedgehog')},
             # 207's spring board: divingboard_spring on the `dive`'s 17 (its 20
             # clamped by the Loader), PoolSpring
             207: {'PoolBoard': ('PoolSpring', 'pool_divingboard_spring', 'dive', 'divingboard_spring')},
             # 214's pistol: pistol 65 ticks into the manipulated pistol's
             # `use`, after the step's tick and the two elements before it
             214: {'Pistol': ('PistolFire', 'bottomleft_pistol_manip', 'use', 'pistol')}}
# the clip-timed stations whose tricked flow is the lap model's all the same
# (code_stays_tricked): its scene, SHOUT, repair and the co-actor's part are
# written, the stand and the credit are the clip's (CLIPS, CREDIT_IN)
CLIP_FLOWS = {214: ('Pistol',)}
# the mobile clip of a part the visit's last row plays on the spot after the
# tricked flow (lap_model_s2: `lead_parts`): {level: {item: {(object,
# action): clip}}} — 210's elephant: the take of the fallen Fifi
# (0x10019ddb, `take1`), the mobile's FifiTakeRight
LEAD_CLIPS = {210: {'Elephant': {('fifi', 'take1'): 'FifiTakeRight'}}}
# the linked trick's own record so far into the clip that plays the linked
# variant's action carrying it (PCLinkedCreditInClip: 210's pole, electrify
# on the chair's `electrify` tick 0, ChairElectrify)
LINKED_CREDIT_IN = {210: {'DeckChair': ('ChairElectrify', 'beachleft_deckchair_hedgehog', 'electrify',
                                        'electrify')},
                    # 207's closed awning: crash_mother 5 ticks into the Mother's
                    # deck chair's `enter`, a tick into CrashMother
                    207: {'PoolBoard': ('CrashMother', 'pool_deckchair', 'enter', 'crash_mother')}}
# a clip held until another role has used an item (PCWaitFor), then `then` —
# the (object, action) parts after it: 202's swim step polls for the `sub`
# (0x100224a8-0x10022563) that Olga's Submarine use switches into the sea,
# and goes on to the dive step at once, which pushes the kid's dive, the
# switch and his run ashore onto the KID's queue (fcn.1000aeb8's sequence,
# fcn.10049216 on the actor fcn.1004ba02 finds for `kid`, 0x100220a1-
# 0x100221e3) and hands over to the sea step (0x10021d68) — he waits for
# none of it (the video: into the sea as the shark's fin shows); until
# 2026-09-25 `then` held him for the dive and the run ashore
# (her use's mark is the tick its switch shows the sub in, PCPutAtRole: the
# poll passes the tick after — the dive step runs in it —, the sea step the
# next, its helper's `enter` the one after that: three ticks. The original:
# the switch in 389, the dive's actions in 390, ICON goswim in 391, the
# `enter` in 392)
WAITS = {202: {'Swimming': {'clip': 'WaitSea', 'role': 'Olga', 'item': 'Submarine',
                            'then': [('ticks', 3)]}},
         # 205's table: his step polls for the guarded table Olga's `pingpong`
         # step shows as she arrives (0x10025d76), then plays; the play's
         # behavior="sun" (cn_b2 objects.xml), posted as its job ends,
         # sends her back to her mat (her step 0x1002621c) — his use's end,
         # the use's PawnToAbortMutexOnFinish
         205: {'TabbleTennis': {'clip': 'Tennis', 'role': 'Olga', 'item': 'TabbleTennis', 'at': 'start',
                                'then': [('step',), ('beachright_pingpong_guarded', 'play')]}},
         # 210's chair: awake until her call — her `callneighbor` carries
         # behavior="call" (generic objects.xml), posted as its job ends,
         # and on the tick after his handler (0x1001b4f6) sends him out of the
         # chair (0x1001911e: its `leave`, then the run to her chair); `at`
         # start: the awaited role's use begun, `then` her call's job and the
         # offer's tick (an (object, action, actor) part)
         210: {'DeckChair': {'clip': 'ChairAwake', 'role': 'Mother', 'item': 'CallRTMother',
                             'at': 'start', 'then': [('mother', 'callneighbor', 'mother')]}},
         # 214's pistol: the `wait` clip while his step's poll fails — the
         # Mother's current object the deck chair and her flag 4 clear
         # (0x1003abc9-0x1003ac19; `at` inside: she sits in it awake, as his
         # step reads it in its turn of the tick) —, then the `use` at once
         214: {'Pistol': {'clip': 'WaitWatch', 'role': 'Mother', 'item': 'DeckChairMother',
                          'at': 'inside', 'then': []}}}
# a clip whose PC action posts a behaviour as its job ends, which the
# mobile raises elsewhere: {level: {item: (clip, object, action, behaviour)}}
# -> PCPostAt {clip: [seconds into the clip, behaviour]}: the job's ticks —
# the post in its done tick — and the tick the handler's list is built in.
# 202's mat: its `leave` carries behavior="kid_cry" behavioractor="olga"
# (cn_b1 objects.xml); the kid cries and Olga's `wakeup` is built the tick
# after (264 / 265 on the original; 4026 / 4027 with the crab's flow, its
# SHOUT and repair still ahead) — the mobile's ActionManager.KidActions
# starts the cry with his next action, the Rake's
POSTS = {202: {'BeerMat': ('BeachGetUp', 'beachright_mat_hn_guarded', 'leave', 'kid_cry')}}
# the stations whose action posts a behaviour another actor's script answers
# early in the stay: the seconds from the use's start to the offer — the
# parts' jobs up to the posting one and the offer's tick (PCBehaviourAt):
# 205's mat, whose `talk` (2 frames) carries behavior="pingpong" for Olga
# (her step 0x10025b2a gets her off the mat); 213's controls, whose step posts
# `bull` to Olga as he arrives, before the controls' `use` (0x10037f5e): the
# offer's tick alone
# (213, on the original's ticks: `bull` in 1122, the ride's action built in
# the offer's tick and its animation from the tick after, 1124 — ('ticks',
# n): so many more)
# (205's `pingpong` is posted in 27 on the original — his arrival at the
# mat in 23 — and Olga's `wakeup` is built the tick after: her handler's
# list starts there, ('ticks', 1))
BEHAVIOUR_AT = {205: {'OlgaMatBeach': [('neighbor', 'talk', 'neighbor'), ('ticks', 1)]},
                213: {'MechanicalBullControls': [('ticks', 1)]}}
# another actor's use whose action posts a behaviour as its job ends: the
# seconds from the use's end (its clip paced to the action's frames) to the
# offer — the job's ticks past the frames and the offer's tick
# (PCBehaviourAtEnd): 213's ride, `leave` to the neighbour, whose controls
# step waits for it (the latch +0x20)
# (213's is the clip's own post since 2026-12-26: pc_durations_others
# POSTS_ROLE — the offer comes a tick before her use's end)
BEHAVIOUR_AT_END = {}
# stays read from the level script where the video's pairing had split a
# span: {item: [the parts of each visit] or None (no stay of its own)} —
# 213's bull (the controls step 0x10037e80: the controls' `use`, activate;
# then the step that waits for Olga's `leave`, a one-tick pass once it is
# set — the pass's tick and the next step's own, its ICON, before the first
# move: the post in 1206 on the original, the pass in 1207, ICON washingtub
# in 1208, the move in 1209; the mobile's wait between them ends on her
# ride's post, no stay)
STAYS_CODE = {213: {'MechanicalBullControls': [[('bottomleft_bullride_controls', 'use')], [('ticks', 2)]],
                    'MechanicalBullControlsWait': None}}
MIN_STAY = 0.5


def _strip_key(patches, key):
    """drop `key` from every patch's set; a patch left empty goes"""
    out = []
    for e in patches:
        st = e.get('set')
        if isinstance(st, dict) and key in st:
            st = dict(st); del st[key]
            if not st:
                continue
            e = dict(e); e['set'] = st
        out.append(e)
    return out


def _strip_item_key(patches, item, key):
    """drop `key` from the item's patches; a patch left empty goes"""
    out = []
    for e in patches:
        st = e.get('set')
        if e.get('object') == item and isinstance(st, dict) and key in st:
            st = dict(st); del st[key]
            if not st:
                continue
            e = dict(e); e['set'] = st
        out.append(e)
    patches[:] = out


def _set_key(patches, item, key, value):
    """set `key` on the item's TrickItem patch — or, for an item of another
    component, on a patch of that component another tool has written (a
    SearchItem's PCApproach: 206's FifiWeightsDrop and FifiWeightsGrab, the
    Fifi put and take at the dumbbell; 202's rake, the Rake subclass) —,
    else add one"""
    for e in patches:
        if e.get('object') == item and e.get('component') == 'TrickItem' and isinstance(e.get('set'), dict):
            e['set'][key] = value; return
    for e in patches:
        if e.get('object') == item and e.get('component') in ('SearchItem', 'HideItem', 'Rake') \
                and isinstance(e.get('set'), dict):
            e['set'][key] = value; return
    patches.append({'object': item, 'component': 'TrickItem', 'set': {key: value}})
# visits of the port's lap the PC never makes — written as a leading 0, a visit
# the PC plays no action at: it ends at once (RoutineAction.pc_zero_visit).
# (209's first shoe was one until 2026-10-03: the shoe step puts the shoes on
# the mat before the curtain, lap_model_s2 PAIRS)
LEAD_MOBILE = {}
# the levels whose stays are the code's (lap_model_s2.code_stays)
CODE = (201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214)
# the stations a tricked flow runs him to, off his lap: the use there lasts
# the level script's action — 211's sweets send him to the toilet
# (0x10030dc2): the women's wc with the sign tricked (wcright's `puke`, whose
# record wcright pays at 27), else the men's (wcleft's)
RUSH = {211: {'ToiletWomen': ('topleft_wcright', 'puke'), 'ToiletMen': ('topleft_wcleft', 'puke')}}
# the level scripts' actor names as the port's roles
ROLE = {'olga': 'Olga', 'mother': 'Mother', 'neighbor': 'Rottweiler'}
# the levels whose tricked visits are the code's too (code_stays_tricked)
TRICKED = CODE


def pc_spans(n):
    """the first PC lap's spans (name, start, end); a station whose first span is
    degenerate (the level's opening frame) takes its next occurrence"""
    doc = open(os.path.join(ROOT, 'docs', 'PC_LAPS_DETAIL.md')).read()
    m = re.search(r'### [^\n]*\(mobile Level%d\)[^\n]*\n\nPC \(bubble[^\n]*: ([^\n]*)' % n, doc)
    allspans = [(a, int(b), int(c)) for a, b, c in re.findall(r'([\w/()+]+) (\d+)-(\d+)', m.group(1))] if m else []
    if not allspans:
        return []
    first = allspans[0][0]
    nxt = [i for i, s in enumerate(allspans) if s[0] == first and i > 0]
    lap = allspans[:nxt[0]] if nxt else allspans
    out = []
    for i, (name, a, b) in enumerate(lap):
        if b <= a:
            later = [s for s in allspans[i + 1:] if s[0] == name and s[2] > s[1]]
            if later:
                out.append(later[0])
            continue
        out.append((name, a, b))
    return out


def port_lap(n):
    """one lap of the port's idle visits: from the first visit to the next of its item"""
    vis = json.load(open(VISITS_S1 if n < 200 else VISITS)).get(str(n), [])
    if not vis:
        return []
    first = vis[0]['item']
    for i in range(1, len(vis)):
        if vis[i]['item'] == first:
            return vis[:i]
    return vis


def pair(n):
    spans = pc_spans(n)
    lap = port_lap(n)
    alias = dict(ALIAS if n >= 200 else ALIAS_S1); alias.update(PER_LEVEL.get(n, {}))
    out = []      # (mobile item, visit index within the lap, stay, pc name, span, walk)
    li = 0
    seen = {}
    occ = {}
    prev_end = None
    for name, a, b in spans:
        gap = (a - prev_end) if prev_end is not None else 0
        prev_end = b
        if name in SKIP or name in SKIP_LEVEL.get(n, ()):
            continue
        occ[name] = occ.get(name, 0) + 1
        group = alias.get('%s#%d' % (name, occ[name]), alias.get(name, [name]))
        # consume the next len(group) port visits that match by name in order
        picked = []
        j = li
        for g in group:
            while j < len(lap) and lap[j]['item'] != g:
                j += 1
            if j >= len(lap):
                break
            picked.append(lap[j]); j += 1
        if len(picked) == len(group) and j - li > len(group) + 2:
            picked = []      # the match skipped most of the lap: not this lap's station
        if len(picked) != len(group):
            out.append((None, None, None, name, b - a, None))
            continue
        li = j
        span = float(b - a)
        # the bubble shows the next icon through the walk when the spans touch;
        # an unlabelled gap before the span is walk already outside it
        walk = max(0.0, picked[0]['walk'] - max(0, gap))
        stay = max(MIN_STAY, span - walk)
        port_total = sum(max(0.1, v['end'] - v['start']) for v in picked)
        for v in picked:
            share = stay * max(0.1, v['end'] - v['start']) / port_total
            k = seen.get(v['item'], 0); seen[v['item']] = k + 1
            out.append((v['item'], k, round(share, 1), name, span, walk))
    return out


# the clips of a stay played under the icon of a step the lap's rows do not
# hold (a handler another actor's behaviour runs): 210's call step 0x1001911e
# sets the Mother's icon, then its route leaves the deck chair
ICON_STEPS = {210: {'DeckChair': {'ChairLeave': 0x1001911e}}}
# a clip over a bar and the step after it: {level: {item: {clip: (the bar's
# step, the step whose icon is up from the bar's end)}}} -> PCIconClipAt
# {clip: [[seconds into the clip, icon]]} — 202's shark sea: the bar's null
# icon, then ICON goswim as its leave step runs (4312 on the original)
ICON_AT = {202: {'Swimming': {'SeeShark': (0x10021fb9, 0x10021df5)}}}


def _bar_ticks(n, step):
    """the ticks of a step's bar (fcn.1000e7f2) from the tick it is made —
    the null icon's — to the continuation's run: its count and the tick
    after it (lap_model_s2._station_parts; 0 where none is read)"""
    import lap_model_s2
    ev, _nxt = lap_model_s2.run_step(lap_model_s2.Level(n), step, {})
    t = next((e[2] for e in ev if e[0] == 'WAITEVENT' and isinstance(e[2], int)), None)
    return t + 1 if t is not None else 0


def clip_secs(n):
    """({item: {clip: seconds}}, {item: wait}) of CLIPS and WAITS, read from the
    level data and the code (tools/pcref/lap_model_s2.py)"""
    if n not in CLIPS and n not in WAITS:
        return {}, {}
    sys.path.insert(0, HERE)
    import lap_model_s2
    d = lap_model_s2.Data(n)
    clips = {}
    for item, table in CLIPS.get(n, {}).items():
        out = {}
        for clip, src in table.items():
            if src[0] == 'bar':
                t = _bar_ticks(n, src[1]) or None
                if t is not None and len(src) > 2:
                    t = t / float(src[2])      # the bar over so many mobile clips
            elif src[0] == 'anim':
                t = d.frames.get((src[1], src[2])) or d.gframes.get((src[1], src[2]))
            elif src[0] == 'none':
                t = 0                          # the PC plays nothing there
            elif src[0] == 'parts':
                # a clip over several of the step's parts in turn (207's
                # PoolAwningFall: the awning's `crash`, a pose's tick, the
                # pool's `enter`)
                t = sum(p[1] if p[0] == 'ticks' else _bar_ticks(n, p[1]) if p[0] == 'bar'
                        else CLIP_STEP_TICKS if p[0] == 'step'
                        else (d.action_ticks(*p) or 0) for p in src[1])
            elif src[0] == 'job':
                # another actor's action whose job posts the behaviour the
                # stand waits for — pushed without a first run as her step
                # finds him there (fcn.10049216 at 0x100187ab), its first
                # update a tick on — and the offer's tick, over so many clips
                # (her step, run after his queue, finds him there in the
                # tick of his last move: the job's first update is the tick
                # his own step runs again in — the stand is the job and the
                # offer's tick, 19 on the original: 392 to ICON fifi in 411)
                t = d.job_ticks(src[1], src[2], src[3])
                if t is not None:
                    t = (t + 1) / float(src[4])
            else:
                t = d.action_ticks(src[0], src[1])
                if t is not None and len(src) > 2 and src[2] == 'step':
                    # the visit's first clip after his walk: the step's own
                    # tick before it (CLIP_STEP_TICKS)
                    t += CLIP_STEP_TICKS
                elif t is not None and len(src) > 2 and src[2] == 'wstep':
                    # ... of a tricked flow under the wrapper (fcn.1000f5c9):
                    # the scene's start is the list's first element, a tick
                    # more (lap_model_s2._flow)
                    t += CLIP_STEP_TICKS + 1
            if t is not None:
                out[clip] = round(t / 12.0, 6)
            if src[0] != 'job' and len(src) > 2 and src[2] == 'wstep' and not clip.endswith('@tricked'):
                # the clip a wrapped step's list opens with: the scene's
                # start is that list's first element (PCSceneClip)
                out['@scene_clip'] = clip
        clips[item] = out
    for key, table in (('@credit_in', CREDIT_IN), ('@linked_credit_in', LINKED_CREDIT_IN)):
        for item, (clip, obj, act, rec) in table.get(n, {}).items():
            t = next((tm for nm, tm in d.tricks(obj, act) if nm == rec), None)
            assert t is not None, (obj, act, rec)
            t += lap_model_s2.RECORD_LAG      # (the record pays a tick after its time)
            src = CLIPS.get(n, {}).get(item, {}).get(clip)
            if src is not None and src[0] == 'parts':
                # the clip's parts before the record's action
                k = next(i for i, p in enumerate(src[1]) if tuple(p[:2]) == (obj, act))
                t += sum(p[1] if p[0] == 'ticks' else CLIP_STEP_TICKS if p[0] == 'step'
                         else (d.action_ticks(*p) or 0) for p in src[1][:k])
            elif src is not None and len(src) > 2 and src[2] == 'step':
                t += CLIP_STEP_TICKS     # the clip opens with the step's tick
            elif src is not None and len(src) > 2 and src[2] == 'wstep':
                t += CLIP_STEP_TICKS + 1
            clips.setdefault(item, {})[key] = {clip: round(t / 12.0, 6)}
    waits = {}

    def part(p):
        # (object, action): the action's ticks; (object, action, actor): an
        # action whose job posts a behaviour, to its offer's tick; ('step',)
        # the polling step's own ticks as it passes (lap_model_s2.
        # WALK_STEP_TICKS: its run that sees the awaited object, the
        # sequence's first update)
        if p == ('step',):
            return lap_model_s2.WALK_STEP_TICKS
        if p[0] == 'ticks':
            return p[1]
        if len(p) == 3:
            return (d.job_ticks(*p) or 0) + 1
        return d.action_ticks(*p) or 0
    for item, w in WAITS.get(n, {}).items():
        then = sum(part(p) for p in w['then'])
        waits[item] = {'clip': w['clip'], 'role': w['role'], 'item': w['item'],
                       'then': round(then / 12.0, 6)}
        for k in ('at', 'abort'):
            if w.get(k):
                waits[item][k] = w[k]
    return clips, waits


def behaviour_at(n):
    """{item: seconds} of BEHAVIOUR_AT, read from the level data"""
    if n not in BEHAVIOUR_AT:
        return {}
    sys.path.insert(0, HERE)
    import lap_model_s2
    d = lap_model_s2.Data(n)
    out = {}
    for item, parts in BEHAVIOUR_AT[n].items():
        t = [p[1] if p[0] == 'ticks' else d.job_ticks(*p) for p in parts]
        if None not in t:
            out[item] = round((sum(t) + 1) / 12.0, 6)
    return out


# a co-actor's fight from the hideout she sits in starts with the route's leave
# of it (lap_model_s2 HIT_FROM, `hit_icon`): the mobile clip of that leave where
# it is the actor's own — the Mother's get-up from her deck chairs (210's pool
# chair on the original: ICON m_hurt_n in 5275, pool/deckchair `leave` built in
# 5276, her first move in 5293). Olga's hideouts show her by the object's clips
HIT_LEAVE_CLIP = {210: {'Elephant': {'Mother': 'MotherGetUpPillow'}},
                  214: {'Pistol': {'Mother': 'MotherGetUpPillow'}}}

# an item the PC makes by an action of another object's and shows as that
# action ends (its own animation `inv` through the job): the item -> the jobs
# from the mobile clip's start to it, (object, name, actor) each — 209's cow
# crap: Woody's `gras` on the cow, whose behaviour posts the cow's `crap` on
# holy_cow/crap (the original's run: `gras` built in 371, `crap` in 388, the
# object on from 433). The mobile primes the cow as his use starts and turns
# the crap's collider on at a frame of her clip (Level208Behaviors)
SHOW_AFTER = {209: {'CowCrap': [('holy_cow_cow', 'gras', 'woody'), ('holy_cow_crap', 'crap', 'holy_cow/cow')]}}


def show_after(n):
    """{item: seconds} of SHOW_AFTER: the jobs' ticks (Data.job_ticks), each
    built the tick after the one before is done"""
    if n not in SHOW_AFTER:
        return {}
    sys.path.insert(0, HERE)
    import lap_model_s2
    d = lap_model_s2.Data(n)
    out = {}
    for item, jobs in SHOW_AFTER[n].items():
        t = [d.job_ticks(obj, act, actor) for obj, act, actor in jobs]
        if None not in t:
            out[item] = round((sum(t) + len(t) - 1) / 12.0, 6)
    return out


def behaviour_at_end(n):
    """{item: seconds} of BEHAVIOUR_AT_END, read from the level data"""
    if n not in BEHAVIOUR_AT_END:
        return {}
    sys.path.insert(0, HERE)
    import lap_model_s2
    d = lap_model_s2.Data(n)
    out = {}
    for item, (obj, act, actor) in BEHAVIOUR_AT_END[n].items():
        j, f = d.job_ticks(obj, act, actor), d.action_ticks(obj, act, actor)
        if None not in (j, f):
            out[item] = round((j - f + 1) / 12.0, 6)
    return out


def stays_code(n):
    """{item: [seconds per visit] or None} of STAYS_CODE, read from the level data"""
    if n not in STAYS_CODE:
        return {}
    sys.path.insert(0, HERE)
    import lap_model_s2
    d = lap_model_s2.Data(n)
    out = {}
    for item, visits in STAYS_CODE[n].items():
        if visits is None:
            out[item] = None
            continue
        vals = []
        for parts in visits:
            t = 0
            for p in parts:
                t += p[1] if p[0] == 'ticks' else (d.action_ticks(*p) or 0)
            vals.append(round(t / 12.0, 6))
        out[item] = vals
    return out


def write_tricked_keys(ov, n, clips):
    """the tricked visits' keys (lap_model_s2.code_stays_tricked) into the
    overlay dict — the --write path's and --code-keys'"""
    if n not in TRICKED:
        return
    # the tricked visit (lap_model_s2.code_stays_tricked: the
    # station's step with the item's trick in the scene): its
    # stand up to the SHOUT, the SHOUT's level with the
    # repair after it (0: none) where the step has a SHOUT of a
    # level the walker reads, and the second its first named
    # record pays at (fcn.1000140b) where no clip carries it;
    # the same for the linked variant (both tricks in the
    # scene, or the script's other step) with the second the
    # linked trick's own record pays at (PCLinkedPaysAt)
    for k in ('PCUseSecondsTricked', 'PCUseSecondsLinked', 'PCShout', 'PCFixSeconds',
              'PCCreditAt', 'PCCreditAtLinked', 'PCShoutLinked', 'PCFixSecondsLinked',
              'PCLinkedPaysAt', 'PCHitSeconds', 'PCHitSecondsLinked', 'PCHitPlaceLinked', 'PCAffectAt', 'PCResumeHeadSeconds',
              'PCExtraCoinLinked', 'PCExtraPaysAfterHit', 'PCExtraPaysAtLinked', 'PCTrickArm', 'PCTrickFire',
              'PCToiletPaysAt', 'PCToiletPostAt', 'PCToiletPlace', 'PCFixDepart', 'PCFixWalk', 'PCNearX', 'PCStandTricked', 'PCFixIcon', 'PCFixIconAt', 'PCShoutTail', 'PCShoutTailLinked', 'PCHitAfter', 'PCHitRun', 'PCHitIconLead', 'PCHitLeaveClip', 'PCHitMad',
              'PCScene', 'PCSceneLinked', 'PCScenePre', 'PCJingleAt', 'PCJingleAtLinked', 'PCHitJinglesLinked',
              'PCUseSecondsCompound', 'PCCreditAtCompound', 'PCJingleAtCompound', 'PCExtraPaysAt',
              'PCSecondTricked', 'PCLinkedAlone', 'PCIconLeadTricked', 'PCIconLeadClip'):
        ov['patches'] = _strip_key(ov['patches'], k)
    sys.path.insert(0, HERE)
    import lap_model_s2
    rage = lap_model_s2.trick_rage(n)
    pre = lap_model_s2.scene_pre(n)
    for item, tr in sorted(lap_model_s2.code_stays_tricked(n).items()):
        timed = item in clips
        if timed and item not in CLIP_FLOWS.get(n, ()):
            continue      # timed per clip (CLIPS)
        if timed:
            # ... the reaction's keys alone: the stand and the credit are
            # the clip's (CLIP_FLOWS)
            tr = dict(tr, tricked=None, credit=None)
        if tr.get('scene') is not None:
            # the reaction's scene, the level's flag +0x6e that holds the
            # completion (lap_model_s2._scene_span): [rise, drop]
            _set_key(ov['patches'], item, 'PCScene', tr['scene'])
            if item in pre:
                # ... its rise in the visit that opens the step in the
                # mobile's routine (lap_model_s2.scene_pre)
                _set_key(ov['patches'], item, 'PCScenePre', pre[item])
        if tr.get('linked_scene') is not None:
            _set_key(ov['patches'], item, 'PCSceneLinked', tr['linked_scene'])
        if tr['tricked'] is not None and (tr['tricked'] > 0 or tr['credit'] is not None):
            # (a variant with no action of its own — 214's
            # captain's door on the bridge — plays nothing to time)
            _set_key(ov['patches'], item, 'PCUseSecondsTricked', tr['tricked'])
        if tr.get('linked') is not None:
            _set_key(ov['patches'], item, 'PCUseSecondsLinked', tr['linked'])
        if tr['shout'] is not None and tr['shout'] >= 0:
            _set_key(ov['patches'], item, 'PCShout', tr['shout'])
            _set_key(ov['patches'], item, 'PCFixSeconds', tr['repair'] or 0)
            if tr.get('tail'):
                # what the SHOUT's step plays after the repair — or after
                # the SHOUT with none — before the next step (the SET and
                # SWITCH, 210's take)
                _set_key(ov['patches'], item, 'PCShoutTail', tr['tail'])
        elif tr['shout'] == -1 and (tr.get('rejoins') or 'cont' in tr):
            # no SHOUT in the tricked flow at all: no reaction
            _set_key(ov['patches'], item, 'PCShout', -1)
            _set_key(ov['patches'], item, 'PCFixSeconds', tr['repair'] or 0)
        if tr.get('lead_after'):
            # the visit's last row played on the spot after the flow, under
            # the icon the next station's step keeps: its ticks and that
            # step's own before the first move (PCIconLeadTricked), and the
            # mobile clip of its part with the part's ticks (LEAD_CLIPS)
            _set_key(ov['patches'], item, 'PCIconLeadTricked', round(tr['lead_after'] / 12.0, 6))
            for o, a, t in tr.get('lead_parts') or ():
                nm = LEAD_CLIPS.get(n, {}).get(item, {}).get((o, a))
                if nm and t:
                    _set_key(ov['patches'], item, 'PCIconLeadClip', [nm, round(t / 12.0, 6)])
                    break
        if tr.get('affect_at'):
            # the co-actor's own action on the behaviour his part posts, its
            # first update into his stand (lap_model_s2.FIGHT_OWN)
            _set_key(ov['patches'], item, 'PCAffectAt', tr['affect_at'])
        if tr.get('hit'):
            # the co-actor's `fight` (the generic action's ticks)
            _set_key(ov['patches'], item, 'PCHitSeconds',
                     {ROLE[a]: v for a, v in tr['hit'].items() if v is not None})
        if tr.get('hit_after') and any(v is not None for v in tr['hit_after'].values()):
            # her own steps and walk between his stand and her fight
            # (lap_model_s2.FIGHT_BEFORE: 213's Olga out of the boat)
            _set_key(ov['patches'], item, 'PCHitAfter',
                     {ROLE[a]: v for a, v in tr['hit_after'].items() if v is not None})
        if tr.get('hit_run'):
            # her run to him from her hideout's leave, the PC's seconds
            # (lap_model_s2.HIT_FROM: 204's Olga out of the rickshaw)
            _set_key(ov['patches'], item, 'PCHitRun',
                     {ROLE[a]: v for a, v in tr['hit_run'].items() if v is not None})
        if tr.get('hit_mad'):
            # her own action before her run to him, played where she waits
            # (lap_model_s2 TRICKED_RUSH: 211's Olga in the wc, `mad`)
            _set_key(ov['patches'], item, 'PCHitMad',
                     {ROLE[a]: v for a, v in tr['hit_mad'].items() if v is not None})
        if tr.get('hit_icon'):
            # her fight step's icon so long before her run's first move (the
            # hideout's leave and the GoTo's tick: lap_model_s2 `hit_icon`)
            _set_key(ov['patches'], item, 'PCHitIconLead',
                     {ROLE[a]: v for a, v in tr['hit_icon'].items() if v is not None})
            lc = {r: c for r, c in HIT_LEAVE_CLIP.get(n, {}).get(item, {}).items()
                  if tr['hit_icon'].get({v: k for k, v in ROLE.items()}.get(r)) is not None}
            if lc:
                # ... and the mobile clip of that leave where it is her own
                _set_key(ov['patches'], item, 'PCHitLeaveClip', lc)
        if tr['credit'] is not None:
            _set_key(ov['patches'], item, 'PCCreditAt', tr['credit'])
            if tr.get('jingles'):
                # the flow's jingle_joke records on the same clock — each
                # jingle="true" record, named or not, on its own tick
                # (fcn.1000140b, 0x10001528-0x1000153f)
                _set_key(ov['patches'], item, 'PCJingleAt', tr['jingles'])
        if tr.get('compound') is not None:
            # the compound-tricked visit (lap_model_s2.COMPOUND_PRESENT):
            # its stand, its first record and jingles, and the second record
            # — the mobile's extra coin — on its own tick; its reaction is
            # the tricked visit's (the same SHOUT, repair and scene)
            if (tr['compound_shout'], tr['compound_repair'], tr['compound_scene']) != \
                    (tr['shout'], tr['repair'], tr['scene']):
                raise ValueError('%d %s: the compound reaction differs' % (n, item))
            _set_key(ov['patches'], item, 'PCUseSecondsCompound', tr['compound'])
            _set_key(ov['patches'], item, 'PCCreditAtCompound', tr['compound_credit'])
            _set_key(ov['patches'], item, 'PCJingleAtCompound', tr['compound_jingles'])
            if tr.get('compound_extra') is not None:
                _set_key(ov['patches'], item, 'PCExtraPaysAt', tr['compound_extra'])
        if tr.get('second') is not None:
            # the second trick's visit (lap_model_s2.SECOND_PRESENT): its
            # own stand, SHOUT, record and jingles — the keys the runtime
            # swaps in with the second tricked set (PCSecondTricked); its
            # scene is the first's
            if tr['second_scene'] != tr['scene']:
                raise ValueError('%d %s: the second trick has another scene' % (n, item))
            sec = {'PCUseSecondsTricked': tr['second'], 'PCShout': tr['second_shout'],
                   'PCFixSeconds': tr['second_repair'] or 0,
                   'PCCreditAt': tr['second_credit'], 'PCJingleAt': tr['second_jingles']}
            if tr.get('second_tail'):
                sec['PCShoutTail'] = tr['second_tail']
            _set_key(ov['patches'], item, 'PCSecondTricked', sec)
        if tr.get('alone') is not None:
            # the linked item's trick with the station's own not laid
            # (lap_model_s2.LINKED_ALONE): the linked flow's keys the runtime
            # plays that visit by (PCLinkedAlone) — the stand, the SHOUT and
            # its tail, the linked record's tick and jingles, the scene; no
            # record of the station's own
            alone = {'PCUseSecondsLinked': tr['alone'], 'PCShoutLinked': tr['alone_shout'],
                     'PCFixSecondsLinked': tr.get('alone_repair') or 0,
                     'PCShoutTailLinked': tr.get('alone_tail') or 0,
                     'PCLinkedPaysAt': tr['alone_pays'], 'PCJingleAtLinked': tr['alone_jingles'],
                     'PCSceneLinked': tr['alone_scene']}
            _set_key(ov['patches'], item, 'PCLinkedAlone', alone)
        if tr.get('linked_jingles') and (tr.get('linked_credit') is not None
                                          or tr.get('linked_pays') is not None):
            _set_key(ov['patches'], item, 'PCJingleAtLinked', tr['linked_jingles'])
        if tr.get('linked_credit') is not None:
            _set_key(ov['patches'], item, 'PCCreditAtLinked', tr['linked_credit'])
        if tr.get('linked_shout') is not None and tr['linked_shout'] >= 0:
            _set_key(ov['patches'], item, 'PCShoutLinked', tr['linked_shout'])
            _set_key(ov['patches'], item, 'PCFixSecondsLinked', tr.get('linked_repair') or 0)
            if tr.get('linked_tail'):
                _set_key(ov['patches'], item, 'PCShoutTailLinked', tr['linked_tail'])
        if tr.get('linked_pays') is not None:
            _set_key(ov['patches'], item, 'PCLinkedPaysAt', tr['linked_pays'])
        if tr.get('linked_hit') is not None:
            # the co-actor's action the linked flow waits on,
            # the rest of the flow's parts after it, and the
            # record they pay — at his resume, the action's end
            # (207's bill: 30 ticks from the lift's start, the
            # lift's job 31)
            _set_key(ov['patches'], item, 'PCHitSecondsLinked', {'Olga': tr['linked_hit']})
            if tr.get('linked_hit_place'):
                _set_key(ov['patches'], item, 'PCHitPlaceLinked',
                         {ROLE[a]: v for a, v in tr['linked_hit_place'].items()})
            hj = {ROLE[a]: v for a, v in (tr.get('linked_hit_jingles') or {}).items() if v}
            if hj:
                # the lift's own jingle records, from its start
                _set_key(ov['patches'], item, 'PCHitJinglesLinked', hj)
            _set_key(ov['patches'], item, 'PCResumeHeadSeconds', tr['linked_after_hit'])
            _set_key(ov['patches'], item, 'PCExtraCoinLinked', rage.get(tr['linked_extra']))
            if tr.get('linked_extra_after_hit'):
                # ... so long after the co-actor's action's end — his
                # resume — where the record's tick falls later
                _set_key(ov['patches'], item, 'PCExtraPaysAfterHit', tr['linked_extra_after_hit'])
        elif tr.get('linked_extra_at') is not None:
            # the linked shot's third record, its own tick
            # (206's rubberrabbit: the ExtraCoin206)
            _set_key(ov['patches'], item, 'PCExtraPaysAtLinked', tr['linked_extra_at'])
        if tr.get('fix_depart') is not None:
            # the repair's walk leaves him at the repaired
            # object: his next walk from its hotspot (x, px)
            _set_key(ov['patches'], item, 'PCFixDepart', list(tr['fix_depart']))
        if tr.get('fix_icon') is not None:
            # the icon of the step the repair is in, over it ('' the
            # bubble hidden: 203's generator) — from the second into the
            # repair that step runs at (PCFixIconAt)
            _set_key(ov['patches'], item, 'PCFixIcon', tr['fix_icon'])
            if tr.get('fix_icon_at'):
                _set_key(ov['patches'], item, 'PCFixIconAt', tr['fix_icon_at'])
        if tr.get('toilet_pays_at') is not None:
            # the rush's own record, its tick into the wc's
            # action (211's wcright, 27 of the puke's 40)
            _set_key(ov['patches'], item, 'PCToiletPaysAt', tr['toilet_pays_at'])
        if tr.get('toilet_post_at'):
            # the co-actor's own action answers the wc's action's post, so far
            # into it — before his flow hands her the fight (211's `mad`)
            _set_key(ov['patches'], item, 'PCToiletPostAt',
                     {ROLE[a]: v for a, v in tr['toilet_post_at'].items() if v is not None})
        if tr.get('toilet_place') is not None:
            # where the rush's flow leaves him (211: the wc's `beat`)
            _set_key(ov['patches'], item, 'PCToiletPlace', list(tr['toilet_place']))
        if tr.get('arm') and tr.get('hit'):
            # the visits the trick arms and fires at (206's
            # load and shoot: lap_model_s2.TRICKED_ARM)
            _set_key(ov['patches'], item, 'PCTrickArm', tr['arm'])
        elif tr.get('arm'):
            # the linked item's own firing visit and the visit
            # that drops it (206's harpoon: the take, the put)
            _set_key(ov['patches'], item, 'PCTrickFire', tr['arm'])
    for item, sc in sorted(lap_model_s2.scene_steps(n).items()):
        # the scene of a tricked flow off the model's lap (SCENE_STEPS)
        _set_key(ov['patches'], item, 'PCScene', sc)
    for item, lead in sorted(lap_model_s2.scene_step_leads(n).items()):
        # the next icon's ticks before the first move after the flow, where
        # steps pass under it (PCIconLeadTricked)
        _set_key(ov['patches'], item, 'PCIconLeadTricked', round(lead / 12.0, 6))
    # the walk a reaction's repair starts with where a GoTo element of its
    # list makes it (PCFixWalk: from where the flow left him to the
    # element's object, the movement's ticks, no tick before its first move)
    for item, walk in sorted(lap_model_s2.scene_step_fix_walks(n).items()):
        _set_key(ov['patches'], item, 'PCFixWalk', walk)
    # the stand a tricked flow leaves him in where it faces along the floor
    # (PCStandTricked: the flow's last action's actornextanim, 1 right / 3
    # left — 202's weeded rake, its repair's ms1)
    for item, ms in sorted(lap_model_s2.scene_step_stands(n).items()):
        _set_key(ov['patches'], item, 'PCStandTricked', ms)
    # a nearobj trigger's object: the PC x its test reads (PCNearX: the
    # object's hotspot of the actor's name — 208's electrified tap, 179)
    for item, x in sorted(lap_model_s2.nearobj_points(n).items()):
        _set_key(ov['patches'], item, 'PCNearX', x)
    departs, icons = {}, {}
    for item, react in sorted(lap_model_s2.scene_step_reactions(n).items()):
        level, repair, tail, dep, icon = react
        # and its SHOUT and repair (the flow's reaction, in the stand-in's
        # record laugh's stead) — a repair in the step the flow hands over
        # to with its walk, where it leaves him and the icon over it (207's
        # board: the spring's)
        _set_key(ov['patches'], item, 'PCShout', level)
        _set_key(ov['patches'], item, 'PCFixSeconds', repair or 0)
        if tail:
            _set_key(ov['patches'], item, 'PCShoutTail', tail)
        if dep is not None:
            departs[item] = dep
            _set_key(ov['patches'], item, 'PCFixDepart', list(dep))
        if icon is not None:
            icons[item] = icon
            _set_key(ov['patches'], item, 'PCFixIcon', icon)
            if getattr(react, 'icon_at', None):
                _set_key(ov['patches'], item, 'PCFixIconAt', react.icon_at)
    ov['patches'] = _strip_key(ov['patches'], 'PCPair')
    ov['patches'] = _strip_key(ov['patches'], 'PCPairNext')
    for item, pair in sorted(lap_model_s2.paired_reactions(n).items()):
        # the reaction of a visit that ends a step two stations share, the
        # partner's trick played in the same visit (203's toilet: SHOUT 2)
        _set_key(ov['patches'], item, 'PCPair', pair)
        for partner in pair:
            # ... and the partner's own trick alone: its SHOUT and repair
            # (its PCShout, PCFixSeconds) end that visit, the step's own
            # part after the partner's (203's chili paper: the flush, then
            # SHOUT 0 and the repair)
            _set_key(ov['patches'], partner, 'PCPairNext', item)
    # a station's stays once Woody has taken an item out of its scene
    # (PCWhenTaken: 206's Fifi without her basket's blanket)
    ov['patches'] = _strip_key(ov['patches'], 'PCWhenTaken')
    for item, (taken, secs) in sorted(lap_model_s2.code_stays_taken(n).items()):
        _set_key(ov['patches'], item, 'PCWhenTaken', {taken: {'PCUseSeconds': secs}})
    # a station's visits of the lap its own trick is in the scene for
    # (PCWhenTricked on itself, PCWhile: the arm taken as the lap's first
    # visit finds the trick laid, Routine._pc_visit_seconds — 206's harpoon
    # put back with the rubber on it, the mobile's item already fixed by
    # then)
    for e in ov['patches']:
        wt = (e.get('set') or {}).get('PCWhenTricked')
        if isinstance(wt, dict) and e.get('object') in wt and wt[e['object']].get('PCWhile'):
            del wt[e['object']]
            if not wt:
                del e['set']['PCWhenTricked']
    ov['patches'] = [e for e in ov['patches'] if e.get('set') != {}]
    for item, secs in sorted(lap_model_s2.code_stays_laid(n).items()):
        _set_key(ov['patches'], item, 'PCWhenTricked', {item: {'PCWhile': True, 'PCUseSeconds': secs}})
    # a trick that plays only once another item is taken, and the station's
    # other arm until then (PCTrickNeedsTaken: 205's chef and his glasses)
    ov['patches'] = _strip_key(ov['patches'], 'PCTrickNeedsTaken')
    for item, kept in sorted(lap_model_s2.code_stays_kept(n).items()):
        _set_key(ov['patches'], item, 'PCTrickNeedsTaken', kept)
    ov['patches'] = _strip_key(ov['patches'], 'PCPlain')
    for item, plain in sorted(lap_model_s2.scene_plain(n).items()):
        # the flow a mobile tricked state plays that is no PC trick (202's
        # laid rake without the weed: `use` and repair, no SHOUT)
        _set_key(ov['patches'], item, 'PCPlain', plain)
    for item, (level, repair, tail, sc, hit, dep, icon) in sorted(lap_model_s2.scene_step_linked_reactions(n).items()):
        if dep is not None and departs.get(item) != dep:
            # (PCFixDepart is the item's: the linked variant's repair
            # leaves him where the plain one's does — 207's spring board)
            raise ValueError('%d %s: the linked repair departs elsewhere' % (n, item))
        if icon is not None and icons.get(item) != icon:
            raise ValueError('%d %s: the linked repair has another icon' % (n, item))
        # the linked variant's (210's hedgehog chair over the damaged pole:
        # the chair's `electrify`, SHOUT 1; 207's board over the closed
        # awning: the Mother's `fight`, then SHOUT 1)
        _set_key(ov['patches'], item, 'PCSceneLinked', sc)
        _set_key(ov['patches'], item, 'PCShoutLinked', level)
        _set_key(ov['patches'], item, 'PCFixSecondsLinked', repair or 0)
        if tail:
            _set_key(ov['patches'], item, 'PCShoutTailLinked', tail)
        if hit:
            # the co-actor's `fight` (the generic action's ticks), where the
            # mobile's affected pawn hits him (PawnToAffectWhenTricked)
            _set_key(ov['patches'], item, 'PCHitSeconds',
                     {ROLE[a]: v for a, v in hit.items() if v is not None})


def write_code_stays(ov, n, clips):
    """the stays the level script times (code_stays, RUSH, STAYS_CODE) into
    the overlay dict in place of those items' — the --write path's for
    them, the visits per item the overlay's own count (the video pairing's
    at the last --write)"""
    if n not in CODE:
        return
    sys.path.insert(0, HERE)
    import lap_model_s2
    lead = LEAD_MOBILE.get(n, {})

    def visits(item):
        for e in ov['patches']:
            st = e.get('set') or {}
            if e.get('object') == item and 'PCUseSeconds' in st:
                v = st['PCUseSeconds']
                return max(1, (len(v) if isinstance(v, list) else 1) - lead.get(item, 0))
        return 1

    def put(item, vals):
        vals = [0] * lead.get(item, 0) + list(vals)
        _strip_item_key(ov['patches'], item, 'PCUseSeconds')
        _set_key(ov['patches'], item, 'PCUseSeconds', vals if len(vals) > 1 else vals[0])
    for item, secs in sorted(lap_model_s2.code_stays(n).items()):
        if item in clips and item not in KEEP_STAYS.get(n, ()):
            continue
        put(item, list(secs) if isinstance(secs, list) else [secs] * visits(item))
    for item, vals in stays_code(n).items():
        if vals:
            put(item, vals)
        else:
            _strip_item_key(ov['patches'], item, 'PCUseSeconds')
    if n in RUSH:
        d = lap_model_s2.Data(n)
        # (the rush step's stand at the wc, from his arrival: its puke and
        # what the step plays after it — lap_model_s2.rush_stands — else
        # the puke's job)
        stands = lap_model_s2.rush_stands(n)
        for item, (obj, act) in RUSH[n].items():
            t = stands.get(obj, d.action_ticks(obj, act))
            if t is not None:
                put(item, [round(t / 12.0, 6)])
    # a station's stay while a priming of Woody's stands in the scene
    # (lap_model_s2.PRIMED_ARMS: 207's bar after the whiskey) — the item's
    # PCWhenPrimed arm of that primed item, other arms left as they are
    for item, (primed, secs) in sorted(lap_model_s2.code_stays_primed(n).items()):
        for e in ov['patches']:
            st = e.get('set') or {}
            if e.get('object') == item and 'PCUseSeconds' in st:
                st.setdefault('PCWhenPrimed', {}).setdefault(primed, {})['PCUseSeconds'] = secs
                break
    # a tricked station's linked flow while another item stands primed
    # (lap_model_s2.PRIMED_FLOWS: 210's basket with the pool drained) — the
    # item's PCWhenPrimed arm: the stand, the SHOUT, the tail with the walk
    # back and the leg after it; its third record's tick (PCExtraPaysAtLinked)
    for item, (primed, fl) in sorted(lap_model_s2.primed_flows(n).items()):
        for e in ov['patches']:
            st = e.get('set') or {}
            if e.get('object') == item and 'PCUseSecondsLinked' in st:
                arm = st.setdefault('PCWhenPrimed', {}).setdefault(primed, {})
                arm['PCUseSecondsLinked'] = fl['linked']
                arm['PCShoutLinked'] = fl['shout']
                arm['PCShoutTailLinked'] = fl['tail']
                # (the walk back inside that tail: where the flow left him
                # and the station's hotspot, the movement's ticks)
                if fl.get('tail_walk'):
                    arm['PCShoutTailWalk'] = fl['tail_walk']
                else:
                    arm.pop('PCShoutTailWalk', None)
                arm['PCPrimeSecondsTricked'] = fl['prime']
                if len(fl['records']) > 2:
                    st['PCExtraPaysAtLinked'] = fl['records'][2][1]
                st.pop('PCShoutTailLinked', None)     # (the arm's own now)
                break
    # a station's stay once its own trick has played (lap_model_s2.
    # FIRED_ARMS: 214's hatch, closed by the carpet flow's end) — the
    # visit's other arm, PCUseSecondsFired
    ov['patches'] = _strip_key(ov['patches'], 'PCUseSecondsFired')
    for item, secs in sorted(lap_model_s2.code_stays_fired(n).items()):
        _set_key(ov['patches'], item, 'PCUseSecondsFired', [secs])
    # the stations of a step the lap reaches only in another state
    # (lap_model_s2.STEP_ARMS: 214's bridge behind the opened door)
    for item, secs in sorted(lap_model_s2.code_stays_arms(n).items()):
        put(item, [secs])
    # a station's stay once another item's trick has played (lap_model_s2.
    # WHEN_FIRED_ARMS: 214's shower with Olga in it after the bouquet) —
    # the item's PCWhenFired arm of that item, other arms left as they are
    for item, (other, secs) in sorted(lap_model_s2.code_stays_when_fired(n).items()):
        for e in ov['patches']:
            st = e.get('set') or {}
            if e.get('object') == item and 'PCUseSeconds' in st:
                st.setdefault('PCWhenFired', {}).setdefault(other, {})['PCUseSeconds'] = secs
                break
    # a station whose step passes in a tick once its trick has played
    # (lap_model_s2.code_passes) — the action the mobile takes out of his
    # list stays as that tick, with or without its icon (PCPassAfter)
    ov['patches'] = _strip_key(ov['patches'], 'PCPassAfter')
    for item, spec in sorted(lap_model_s2.code_passes(n).items()):
        _set_key(ov['patches'], item, 'PCPassAfter', spec)


def mobile_icons(n):
    """{mobile item: its bubble icon (BubbleIconActivePath over
    BubbleIconPath, as the HUD's)}"""
    objs = json.load(open(os.path.join(ROOT, 'levels', 's2', 'Level%d.json' % n)))['objects']
    out = {}
    for o in objs.values():
        d = o.get('data') or {}
        if 'BubbleIconPath' not in d:
            continue
        name = (d.get('m_GameObject') or {}).get('name')
        if name:
            out[name] = d.get('BubbleIconActivePath') or d.get('BubbleIconPath') or None
    return out


# the PC's icon names the remaster ships under another name (its bubble
# textures by their pictures: E06's m_hurt_n is the Mother hitting him,
# being_hit; E04's o_hurt_n Olga at him, olgafight)
REMASTER_ICON = {'m_hurt_n': 'being_hit', 'o_hurt_n': 'olgafight'}


def _texture(icon):
    """the remaster's bubble texture of a PC icon name ('' and None pass)"""
    return not icon or os.path.exists(os.path.join(ROOT, 'textures', 's2', 'textures_nfh2_bubbles_%s.png' % icon))


def _clip_icons(n, item, base, parts):
    """{clip: icon} of a stay timed per clip (CLIPS), where another than
    `base`: a clip's part's icon in the lap (lap_model_s2.part_icons: '' from
    a bar on), a tricked variant's `_manip` object's in the same step, a clip
    over several parts its bar's or its first action's; a clip of a step's
    wait or pose, or of a part the lap does not play, the icon of the clips
    before it (in their order); ICON_STEPS a step off the lap's rows"""
    import lap_model_s2
    cl = {}; prev = base
    tparts = None
    for clip, spec in CLIPS[n][item].items():
        if not isinstance(spec, tuple) or not spec:
            continue
        if clip.endswith('@tricked'):
            # a clip's other seconds in the tricked visit: its icon there
            # where a step of its own sets one (ICON_STEPS), else the clip's
            if clip in ICON_STEPS.get(n, {}).get(item, {}):
                ict = lap_model_s2.step_icon(n, ICON_STEPS[n][item][clip])
                if ict is not None and _texture(ict):
                    cl[clip] = ict
            continue
        ic = None
        if clip in ICON_STEPS.get(n, {}).get(item, {}):
            ic = lap_model_s2.step_icon(n, ICON_STEPS[n][item][clip])
        else:
            if spec[0] == 'parts':
                subs = [q for q in spec[1] if q[0] not in ('ticks', 'step')]
                spec = ('bar',) if any(q[0] == 'bar' for q in subs) else (tuple(subs[0]) if subs else spec)
            if spec[0] == 'bar':
                ic = ''
            elif len(spec) >= 2 and (spec[0], spec[1]) in parts:
                ic = parts[(spec[0], spec[1])]
            elif len(spec) >= 2 and isinstance(spec[0], str) \
                    and (spec[0].replace('_manip', ''), spec[1]) in parts:
                # a tricked variant's clip: the object's `_manip` in the
                # same step (IsVariant's pick — 202's crab beer)
                ic = parts[(spec[0].replace('_manip', ''), spec[1])]
            elif len(spec) >= 2 and isinstance(spec[0], str):
                # a part only a tricked step of the lap plays: the icon in
                # effect there (lap_model_s2.tricked_part_icons — 210's
                # hedgehog chair under the deck chair step's own icon)
                if tparts is None:
                    tparts = lap_model_s2.tricked_part_icons(n)
                ic = tparts.get((spec[0], spec[1]))
        if ic is None:
            ic = prev
        if ic != base and _texture(ic):
            cl[clip] = ic
        prev = ic
    return cl


def icon_keys(n):
    """{item: {PCIcon, PCIconAt, PCIconClips}} — the PC script's bubble where
    it is another than the mobile item's (lap_model_s2.code_icons: the steps'
    fcn.100422a5 icons along the paired visits, a bar hiding the bubble until
    the next; _clip_icons for the clips of a stay timed per clip, CLIPS). A
    PC icon the remaster has no texture of is the mobile's own under another
    name (203's melons, the remaster's splitmelons)"""
    sys.path.insert(0, HERE)
    import lap_model_s2
    mob = mobile_icons(n)
    code = lap_model_s2.code_icons(n)
    parts = lap_model_s2.part_icons(n)
    out = {}
    for item, c in code.items():
        many = isinstance(c['icon'], list)
        icons = c['icon'] if many else [c['icon']]
        ats = c['at'] if many else [c['at']]
        own = mob.get(item)
        vis = [ic if (ic is not None and ic != own and _texture(ic)) else None for ic in icons]
        keys = {}
        if item in CLIPS.get(n, {}):
            # one visit a lap, its clips' icons after its start's
            if vis[0] is not None:
                keys['PCIcon'] = vis[0]
            cl = _clip_icons(n, item, own if vis[0] is None else vis[0], parts)
            if cl:
                keys['PCIconClips'] = cl
            at = _clip_icon_at(n, item)
            if at:
                keys['PCIconClipAt'] = at
        else:
            if any(v is not None for v in vis):
                keys['PCIcon'] = vis if many and len(set(vis)) > 1 else vis[0]
            sched = []
            for k, at in enumerate(ats):
                cur = vis[k] if vis[k] is not None else own
                seg = []
                for secs, ic in (at or []):
                    ic = ic if _texture(ic) else own
                    if ic != cur:
                        seg.append([secs, ic]); cur = ic
                sched.append(seg or None)
            if any(sched):
                keys['PCIconAt'] = sched if many else sched[0]
        if keys:
            out[item] = keys
    # through a co-actor's fight after a trick: the icon he waits under and
    # his SHOUT's (lap_model_s2.code_hurt_icons)
    for item, hi in lap_model_s2.code_hurt_icons(n).items():
        own = mob.get(item)
        hv = {}
        for k in ('wait', 'shout', 'fix'):
            ic = REMASTER_ICON.get(hi.get(k), hi.get(k))
            hv[k] = ic if (ic is not None and ic != own and _texture(ic)) else None
        if any(hv.values()):
            if hv.get('fix') and hi.get('fix_at'):
                # the repair's step runs so much after the SHOUT's end
                hv['fix_at'] = round(hi['fix_at'] / 12.0, 6)
            out.setdefault(item, {})['PCHurtIcon'] = hv
    # the stays timed per clip the pairing has no visit for (202's swim: its
    # bar hides the bubble, and the sea's leave after it; 210's deck chair)
    for item in CLIPS.get(n, {}):
        if item in out or item in code:
            continue
        cl = _clip_icons(n, item, mob.get(item), parts)
        if cl:
            out[item] = {'PCIconClips': cl}
            at = _clip_icon_at(n, item)
            if at:
                out[item]['PCIconClipAt'] = at
    return out


def _clip_icon_at(n, item):
    """{clip: [[seconds, icon]]} of ICON_AT: the icon of the step after a
    clip's bar, from the bar's end"""
    import lap_model_s2
    at = {}
    for clip, (bar, nxt) in ICON_AT.get(n, {}).get(item, {}).items():
        ic = lap_model_s2.step_icon(n, nxt)
        if ic is not None and _texture(ic):
            at[clip] = [[round(_bar_ticks(n, bar) / 12.0, 6), ic]]
    return at


def write_icon_keys(ov, n):
    """the bubble's keys: the next station's icon before a route's leave
    of the hideout a visit ends in (lap_model_s2.code_icon_leads — 208's
    platform until it was timed per clip) or, timed per clip, at the clip
    of that leave (HIDEOUT_AFTER: 207's board, the pool's `leave`); the
    script's own icons where they are not the mobile item's (icon_keys)"""
    sys.path.insert(0, HERE)
    import lap_model_s2
    for k in ('PCIcon', 'PCIconTail', 'PCIconAt', 'PCIconClips', 'PCIconClipAt', 'PCIconLead', 'PCIconClip',
              'PCHurtIcon'):
        ov['patches'] = _strip_key(ov['patches'], k)
    steps = lap_model_s2.code_step_leads(n)
    for item, lead in lap_model_s2.code_icon_leads(n).items():
        if item in CLIPS.get(n, {}):
            # timed per clip: the route's leave is a clip (PCIconClips); a
            # passing step's tick before the walking step's is not — the
            # stay stands it out under the next icon (202's mat: the rake's
            # step sets `goswim` in 265, the swim's runs in 266)
            lead = steps.get(item)
            if isinstance(lead, list):
                lead = lead[-1]           # (one visit of the mobile's: the step the stay ends in)
            if not lead:
                continue
        _set_key(ov['patches'], item, 'PCIconLead', lead)
    for item, hid in lap_model_s2.HIDEOUT_AFTER.get(n, {}).items():
        def leaves(v):
            # the clip of the hideout's leave: the action alone, or with the
            # step's tick before it
            if not isinstance(v, tuple):
                return False
            if tuple(v) == (hid, 'leave'):
                return True
            return len(v) == 2 and v[0] == 'parts' and any(tuple(q) == (hid, 'leave') for q in v[1])
        clip = next((c for c, v in CLIPS.get(n, {}).get(item, {}).items() if leaves(v)), None)
        if clip is not None:
            _set_key(ov['patches'], item, 'PCIconClip', clip)
    keys_all = icon_keys(n)
    for item, keys in keys_all.items():
        for k, v in keys.items():
            _set_key(ov['patches'], item, k, v)
    note = (' The bubble (tools/pcref/pc_durations_s2.py --icons): PCIcon, PCIconAt and'
            ' PCIconClips from the level script\'s icon elements (GameLogic.dll'
            ' fcn.100422a5) along its lap (tools/pcref/lap_model_s2.py code_icons) where'
            ' they are not the mobile items\' — \'\' no bubble: a null icon, and a bar'
            ' (fcn.1000e7f2) until the next icon.')
    if any(k in ('PCIcon', 'PCIconAt', 'PCIconClips', 'PCHurtIcon') for keys in keys_all.values() for k in keys) \
            and note not in ov.get('source', ''):
        ov['source'] = ov.get('source', '') + note


def apply_measured(ov, n):
    """the keys measured on the originals' runs (measured_s2.json) over the
    generated ones — a flow the lap model does not read, or reads another
    branch of; null removes a generated key"""
    tab = json.load(open(os.path.join(HERE, 'measured_s2.json'))).get(str(n), {})
    for item, ks in sorted(tab.items()):
        for key, value in sorted(ks.items()):
            _strip_item_key(ov['patches'], item, key)
            if value is not None:
                _set_key(ov['patches'], item, key, value)


def write_code_keys(n):
    """the keys read from the code and the level data alone (PCClipSeconds,
    PCWaitFor, PCCreditInClip, PCBehaviourAt) into the level's overlay — the
    --write path's, without the video pairing's idle visits"""
    p = os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)
    ov = json.load(open(p))
    clips, waits = clip_secs(n)
    for k in ('PCClipSeconds', 'PCWaitFor', 'PCCreditInClip', 'PCLinkedCreditInClip', 'PCBehaviourAt',
              'PCSceneClip', 'PCPostAt'):
        ov['patches'] = _strip_key(ov['patches'], k)
    for item, (clip, obj, act, beh) in POSTS.get(n, {}).items():
        import lap_model_s2
        dd = lap_model_s2.Data(n)
        rec = dd._record(obj, act, 'neighbor')
        assert rec is not None and rec[1].get('behavior') == beh, (obj, act, beh)
        _set_key(ov['patches'], item, 'PCPostAt',
                 {clip: [round((dd.action_ticks(obj, act) + 1) / 12.0, 6), beh]})
    ov['patches'] = _strip_key(ov['patches'], 'PCClipSecondsTricked')
    for item, cl in clips.items():
        cl = dict(cl)
        credit_in = cl.pop('@credit_in', None)
        linked_in = cl.pop('@linked_credit_in', None)
        scene_clip = cl.pop('@scene_clip', None)
        # a clip's seconds in the tricked visit where they are another figure
        # (`<clip>@tricked` in CLIPS)
        tricked = {c[:-len('@tricked')]: cl.pop(c) for c in list(cl) if c.endswith('@tricked')}
        if tricked:
            _set_key(ov['patches'], item, 'PCClipSecondsTricked', tricked)
        if cl:
            _set_key(ov['patches'], item, 'PCClipSeconds', cl)
        if scene_clip:
            # the tricked step's first clip: its scene starts with it, the
            # visit's clips before it another step's (202's crab beer after
            # the mat's lie-down and bar)
            _set_key(ov['patches'], item, 'PCSceneClip', scene_clip)
        if credit_in:
            _set_key(ov['patches'], item, 'PCCreditInClip', credit_in)
        if linked_in:
            _set_key(ov['patches'], item, 'PCLinkedCreditInClip', linked_in)
    for item, wt in waits.items():
        _set_key(ov['patches'], item, 'PCWaitFor', wt)
    for item, secs in behaviour_at(n).items():
        _set_key(ov['patches'], item, 'PCBehaviourAt', secs)
    ov['patches'] = _strip_key(ov['patches'], 'PCBehaviourAtEnd')
    for item, secs in behaviour_at_end(n).items():
        _set_key(ov['patches'], item, 'PCBehaviourAtEnd', secs)
    ov['patches'] = _strip_key(ov['patches'], 'PCShowAfter')
    for item, secs in show_after(n).items():
        _set_key(ov['patches'], item, 'PCShowAfter', secs)
    write_tricked_keys(ov, n, clips)
    write_code_stays(ov, n, clips)
    write_icon_keys(ov, n)
    apply_measured(ov, n)
    json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')
    print('   written', p)


def write_scene_flags(n):
    """the scene elements' flags alone (lap_model_s2._scene_flags) into the
    level's overlay: the third entry of PCScene / PCSceneLinked where they are
    not the usual 6 — the keys the oracle's stands and the hand patches have
    settled since the last --code-keys stay as they are"""
    import copy
    p = os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)
    ov = json.load(open(p))
    ov2 = copy.deepcopy(ov)
    clips, _waits = clip_secs(n)
    write_tricked_keys(ov2, n, clips)

    def key(e):
        return (e.get('object'), e.get('component'), e.get('zone'),
                json.dumps(e.get('match')) if e.get('match') else None)
    flags, seen = {}, {}
    for e in ov2['patches']:
        k = key(e); i = seen.get(k, 0); seen[k] = i + 1
        for kk in ('PCScene', 'PCSceneLinked'):
            v = (e.get('set') or {}).get(kk)
            if isinstance(v, list) and len(v) == 3:
                flags[(k, i, kk)] = v[2]
    seen = {}
    for e in ov['patches']:
        k = key(e); i = seen.get(k, 0); seen[k] = i + 1
        for kk in ('PCScene', 'PCSceneLinked'):
            v = (e.get('set') or {}).get(kk)
            if isinstance(v, list) and len(v) >= 2:
                fl = flags.get((k, i, kk))
                e['set'][kk] = v[:2] + ([fl] if fl is not None else [])
                if fl is not None:
                    print('   %-22s %-14s flags %d' % (e.get('object'), kk, fl))
    json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')
    print('   written', p)


def main(argv):
    write = '--write' in argv
    if '--scene-flags' in argv:
        for n in [int(a) for a in argv if a.isdigit()] or list(range(202, 215)):
            write_scene_flags(n)
        return
    if '--code-keys' in argv:
        for n in [int(a) for a in argv if a.isdigit()]:
            write_code_keys(n)
        return
    if '--icons' in argv:
        # the icon keys alone: printed, or written with --write
        for n in [int(a) for a in argv if a.isdigit()] or list(range(201, 215)):
            keys = icon_keys(n)
            print(n, json.dumps(keys, ensure_ascii=False))
            if write:
                p = os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)
                ov = json.load(open(p))
                write_icon_keys(ov, n)
                json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')
        return
    levels = [int(a) for a in argv if a.isdigit()] or list(range(201, 215))   # or 101-114 with the Season 1 idle visits
    for n in levels:
        rows = pair(n)
        print('== %d' % n)
        per = {}
        for item, k, stay, name, span, walk in rows:
            if item is None:
                print('   (no port visit for PC %s %ss)' % (name, span)); continue
            print('   %-26s visit %d: %5.1f s  <- PC %s %s s - walk %s' % (item, k, stay, name, span, walk))
            per.setdefault(item, []).append(stay)
        if n in CODE:
            sys.path.insert(0, HERE)
            import lap_model_s2
            code = lap_model_s2.code_stays(n)
            for item, secs in sorted(code.items()):
                if isinstance(secs, list):
                    # one per visit, in the routine's order
                    print('   %-26s code %s s per visit (video %s)' % (item, secs, per.get(item)))
                    per[item] = list(secs)
                    continue
                k = len(per.get(item, [])) or 1
                print('   %-26s code %5.2f s (video %s)' % (item, secs, per.get(item)))
                per[item] = [secs] * k
        for item, vals in stays_code(n).items():
            # the level script's stays over the video's split
            print('   %-26s code %s s per visit (video %s)' % (item, vals, per.get(item)))
            if vals:
                per[item] = list(vals)
            else:
                per.pop(item, None)
        clips, waits = clip_secs(n)
        for item in clips:
            if item not in KEEP_STAYS.get(n, ()):
                per.pop(item, None)        # timed per clip, no whole stay
        for item, cl in sorted(clips.items()):
            print('   %-26s clips %s' % (item, ', '.join('%s %s' % kv for kv in sorted(cl.items()))))
        for item, wt in sorted(waits.items()):
            print('   %-26s holds %s until %s %s %s, then %.2f s' % (
                item, wt['clip'], wt['role'], 'began' if wt.get('at') == 'start' else 'used',
                wt['item'], wt['then']))
        stays = sum(v for vals in per.values() for v in vals)
        lap = port_lap(n); walks = sum(v['walk'] for v in lap)
        print('   sum of stays %.1f + the port lap\'s walks %.1f = %.1f s' % (stays, walks, stays + walks))
        if write:      # (a level with nothing to carry loses its stale patches too)
            p = os.path.join(ROOT, 'levels', 'pc', 'Level%d.overlay.json' % n)
            ov = json.load(open(p))
            if n >= 200:
                ov['patches'] = _strip_key(ov.get('patches', []), 'PCUseSeconds')
                for k in ('PCClipSeconds', 'PCWaitFor'):
                    ov['patches'] = _strip_key(ov['patches'], k)
                ov['patches'] = _strip_key(ov['patches'], 'PCCreditInClip')
                ov['patches'] = _strip_key(ov['patches'], 'PCLinkedCreditInClip')
                ov['patches'] = _strip_key(ov['patches'], 'PCClipSecondsTricked')
                ov['patches'] = _strip_key(ov['patches'], 'PCSceneClip')
                for item, cl in clips.items():
                    cl = dict(cl)
                    credit_in = cl.pop('@credit_in', None)
                    linked_in = cl.pop('@linked_credit_in', None)
                    scene_clip = cl.pop('@scene_clip', None)
                    tricked = {c[:-len('@tricked')]: cl.pop(c) for c in list(cl) if c.endswith('@tricked')}
                    if tricked:
                        _set_key(ov['patches'], item, 'PCClipSecondsTricked', tricked)
                    if cl:
                        _set_key(ov['patches'], item, 'PCClipSeconds', cl)
                    if scene_clip:
                        _set_key(ov['patches'], item, 'PCSceneClip', scene_clip)
                    if credit_in:
                        _set_key(ov['patches'], item, 'PCCreditInClip', credit_in)
                    if linked_in:
                        _set_key(ov['patches'], item, 'PCLinkedCreditInClip', linked_in)
                for item, wt in waits.items():
                    _set_key(ov['patches'], item, 'PCWaitFor', wt)
                ov['patches'] = _strip_key(ov['patches'], 'PCBehaviourAt')
                for item, secs in behaviour_at(n).items():
                    _set_key(ov['patches'], item, 'PCBehaviourAt', secs)
                ov['patches'] = _strip_key(ov['patches'], 'PCBehaviourAtEnd')
                for item, secs in behaviour_at_end(n).items():
                    _set_key(ov['patches'], item, 'PCBehaviourAtEnd', secs)
                ov['patches'] = _strip_key(ov['patches'], 'PCShowAfter')
                for item, secs in show_after(n).items():
                    _set_key(ov['patches'], item, 'PCShowAfter', secs)
                write_tricked_keys(ov, n, clips)
                # the script's icons (write_icon_keys)
                write_icon_keys(ov, n)
            for item, vals in per.items():
                vals = [0] * LEAD_MOBILE.get(n, {}).get(item, 0) + vals
                _set_key(ov['patches'], item, 'PCUseSeconds', vals if len(vals) > 1 else vals[0])
            if n >= 200 and n in RUSH:
                d = lap_model_s2.Data(n)
                stands = lap_model_s2.rush_stands(n)
                for item, (obj, act) in RUSH[n].items():
                    t = stands.get(obj, d.action_ticks(obj, act))
                    if t is not None:
                        _set_key(ov['patches'], item, 'PCUseSeconds', round(t / 12.0, 6))
            note = ' Station durations (tools/pcref/pc_durations_s2.py): the PC video bubble spans of docs/PC_LAPS_DETAIL.md less the walk to each station where the spans touch (an unlabelled gap before a span is walk outside it), PCUseSeconds per visit.'
            if n in CODE:
                note = ' Station durations (tools/pcref/pc_durations_s2.py): GameLogic.dll\'s level script (tools/pcref/lap_model_s2.py code_stays: the untricked lap\'s actions, hideouts and bars per mobile item), the PC video bubble spans of docs/PC_LAPS_DETAIL.md less the walk for the items the model leaves untimed, PCUseSeconds per visit.'
            src = ov['source']
            i = src.find(' Station durations (tools/pcref/pc_durations_s2.py)')
            if i >= 0:
                # the note in its place (its own last words end it)
                end = 'PCUseSeconds per visit.'
                j = src.find(end, i)
                j = j + len(end) if j >= 0 else src.find(' The ', i + 1)
                src = src[:i] + note + (src[j:] if j >= 0 else '')
            else:
                src += note
            ov['source'] = src
            json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')
            print('   written', p)


if __name__ == '__main__':
    main(sys.argv[1:])
