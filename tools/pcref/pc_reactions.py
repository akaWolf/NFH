"""The Season 1 trick step's own data, per item, into the levels/pc overlays
(2026-09-22): what game.exe does around a trick, read per fire site by
tools/pcref/trick_branches.py (the level class's case chain simulated with
the trick in place: the stand's DoActions before the fire, the five-argument
step's own clip, the actions after it, the repair or clean) and decoded by
tools/pcref/fire_sites.py (the shout's index and the flags). The keys:

  PCShoutIndex        1 = the cold shout is shout2 (the step's index ≠ 0)
  PCShoutSkip         flag 2: the step plays no shout
  PCUseSecondsTricked the tricked stand's seconds: the actions before the
                      fire, the step's own clip, the actions after it
  PCFireAt            the second of that stand at which the step fires when
                      a clip or more actions follow the fire (0 = on arrival)
  PCFixSeconds        the repair or clean after the fire (0 = the PC plays
                      none, the mobile's fix clips are dropped)
  PCSurpriseSeconds   a walk-by's clip before its fire: the doubletake
                      (its ACTION step, 16 ticks), the skate's fall out of
                      the window, the electric shock
  PCFireBefore        the fire before that clip (the slips, the trap)
  PCSlipSeconds       a slip's fall, slip1/slip3 (the ACTION step: 30 + 2 ticks)
  PCGrabSeconds       a fixing tool's take (the mobile's grab), and at the
  PCFixUseSeconds     target the use after the repair (the mobile's redo of
  PCReturnSeconds     the fixing use; 0 = the case plays none) and the give on
                      the way back (0 = the case keeps the tool: no walk back);
  PCToolUseSeconds    a sound tool's use at the target; the tool's tricked
                      use there is PCUseSecondsTricked
  PCToolShout         what the case plays after the sound tool's use: the
  PCToolRepair        state message and the shout, then the check StopMsg,
                      the repair and the switch back (110's extinguish)
  PCEndAfter          where the class's own check StopMsg ends a level whose
                      last step skipped its own (END_AFTER)
  PCRunTo             the case runs to the object (the gait's run, RUNTO):
                      101/102's antenna shout, 110's extinguisher fetch and
                      113's valves — whose station is the switch alone
                      (FIXRUN: PCGrabSeconds; the use and the return none)
  PCAlignX            a look walk-by (the picture, the toilet, the
                      microwave, 111's board): CreateGoToObjXJob before the
                      doubletake (fcn.0047a4a0: the tricked object's hotspot
                      x at the actor's own y)
  PCFixPoint          the tricked object's `neighbor` hotspot [x, y, room],
                      where the repair walks first when he does not stand
                      on it (fcn.0047ae70 over isActorAtObject, fcn.0047aa90)
                      — the look walk-bys and the trap
  PCStopSkip          flag 1: the step's list ends without its StopMsg
  PCReactLead         a reaction handler's ticks before its list's first
                      element (REACT_LEAD: the look walk-bys, the slips, the
                      trap)
  PCReactTail         the message step after its repair or the floor
                      object's removal (REACT_TAIL)
  PCPoseAfter         the neighbour's animation after each part above, by its
                      key: the last record's actornextanim, else its own
                      animation (the ACTION step sets both by name, +0x3c;
                      lap_model.Level.next_anim) — the next mover's first
                      move takes its `start` px from ms1 / ms3 alone
                      (runtime/pcprofile.py s1_start_ok); the stand's is the
                      case's steps before the fire, those queued behind it in
                      its case, then the step's own clip (the fire appends
                      its list behind them)
  PCFireLead          the paced span after an early fire (the use past
                      PCFireAt, the fall, the shock) carries the step's own
                      two ticks (its fire, its list's first update — FIRE_LEAD
                      added to that span); without it the runtime stands them
                      before the shout (runtime/pcprofile.py S1_FIRE_LEAD_TICKS)

The seconds are objects.xml's `time` ticks or the clip's frames at 12 a
second. The pairing mobile item -> PC object is the TABLE below, by hand
from the levels' TrickItems and tricks.xml; the notes name the sites whose
stand the tool cannot cut by itself (a station shared by two tricks, the
normal use that follows a repair). An item not in it keeps the mobile clips.

    python3 tools/pcref/pc_reactions.py [--write] [106 110 ...]
    python3 tools/pcref/pc_reactions.py --runs-s2     # RUNTO_S2 into the Season 2 overlays
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import trick_branches as TB   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
FPS = 12.0
# slip1 / slip3 as the ACTION step of the fall plays them: time="auto" over
# their 31-frame oneshot, less one, + 2 (lap_model.job_ticks; until 2026-10-04
# the frames themselves, a tick short) — read per level (TB.Level.action)
SLIP = 32 / FPS
# the fire step's own two ticks before its list's first element (0x47bd00:
# the fire and the push of its list with the run-now flag 0; the list's first
# update pushes the element, run-now 0 again — runtime/pcprofile.py
# S1_FIRE_LEAD_TICKS)
FIRE_LEAD = 2 / FPS
# a reaction handler (the look fcn.0047d520 / fcn.0047d780 / fcn.0047d9e0 and
# 111's board in Level_Laundry, the slips fcn.0047b6a0 / fcn.0047d0e0 /
# fcn.0047ddc0, the trap fcn.0047b470) builds a list and pushes it with the
# run-now flag 0 as the trigger pass (fcn.00472390, before the actors' pass
# fcn.00439cd0 in the level's update) delivers the behaviour: the list's first
# update in that tick's actors' pass pushes its first element, a StopMsg
# (fcn.0047c6c0, one tick), so the handler's own first element — the look's
# GoToObjX, the slip's or the trap's five-argument step — starts two ticks
# after the trigger; the repair helper (fcn.0047ae70) ends with a message step
# switching the object back (fcn.0047add0 wrapped by fcn.0047c640), a slip's
# list with the floor object's removal (fcn.0047b610, the same wrapper): one
# tick each
REACT_LEAD = 2
REACT_TAIL = 1
DOUBLETAKE = 15 / FPS    # doubletake3, the one of the pair that plays

# the register-valued index and flags of the sites whose call passes a
# register: the level fiber's prologue constant (fire_sites.py --fibers,
# read 2026-09-22; docs/PC_ROUTINES.md "The fire's tail")
REG = {'lir/stickybook': (1, 0), 'lir/bathcandy': (0, 3), 'toi/tub_hair': (0, 3), 'toi/dirtytowel': (0, 3),
       'bal/fuelbeer': (0, 3), 'kit/laxativebeer': (0, 3), 'kit/candlebox_boom': (1, 0),
       'toi/aftershave_glue': (1, 0), 'toi/grease_exchanged': (1, 0), 'anc/stinkflower': (0, 3),
       'bed/medalbox_rat': (0, 3), 'bed/stickyhat': (1, 0), 'bal/dove_free': (0, 0), 'anc/deadflower': (0, 0),
       'wor/book_replaced': (0, 0), 'kit/skate': (0, 3)}


def use(pc, site=None, before=None, after=None, fix=None, own=None, prime=None, fixwalk=False, pre=None,
        redo=None, compound=None):
    """a station use: the tool's stand, or the listed (object, action) parts
    (`own`: the five-argument step's clip where the site passes its actor in a
    register; `prime`: the part the mobile's prime leg plays when tricked;
    `fixwalk`: the case walks to `fix`'s hotspot before its repair; `pre`: the
    station's actions of the cases before the tricked one, which the tricked
    visit plays too; `redo`: a ReuseAfterFix station's tail after the case's
    own actions after the repair — PCRedoSeconds, what the mobile's redo of
    the normal use stands for; `compound`: the PC object of the mobile's
    compound trick, the case's other tricked variant with its own fire site —
    PCUseSecondsCompound, PCFireAtCompound)"""
    return dict(pc=pc, kind='use', site=site, before=before, after=after, fix=fix, own=own, prime=prime,
                fixwalk=fixwalk, pre=pre, redo=redo, compound=compound)


def wb(pc, site=None, fix=None):
    """a walk-by: doubletake3, the fire, the shout, the clean (fcn.0047d520's handlers)"""
    return dict(pc=pc, kind='wb', site=site, fix=fix)


def tool(pc, back=None, use=None, site=None, tail=None):
    """a fixing tool's case (the mobile's RoutineActionUseFixingItem chain): the
    take at the tool is the grab (inside the stand's cut or just before the walk
    to the target), the rest of the stand before the fire with the step's own clip
    the tricked use at the target, the actions after the repair the redo's use (0:
    the case has none), `use` = (object, action) the sound tool's action at the
    target, `back`'s give after the walk back the return (none: the case keeps
    the tool, no walk back), `tail` = ((actor, shout), (object, repair)) what
    the case plays after the sound tool's use: its state message and the
    shout, the check StopMsg, the repair and the switch back (PCToolShout,
    PCToolRepair)"""
    return dict(pc=pc, kind='tool', site=site, back=back, use=use, tail=tail)


TABLE = {
    101: {'Microwave': wb('kit/microwavedirty'), 'Television': use('lir/twistedantenna'),
          'Binoculars': use('kit/binoculars_glue'), 'Sofa': use('lir/sofa_fartbag')},
    102: {'Microwave': wb('kit/microwavedirty'), 'Toilet': wb('toi/toiletstuffed'), 'Television': use('lir/twistedantenna'),
          # the laxative beer's sit: case 5's GOTOENTER, case 1's first round
          # (fcn.0046f4c0 by the round counter +0x14: 0 sit_beer, 1 sit_remo,
          # 4 sit_beer, else sit — pushed with fcn.00479c70), then, the
          # taken beer's flag +0x1c set and the counter still 0 (0x46fa2d-
          # 0x46fa41), case 7: the surprise and the FIRE4
          'Sofa': use('lir/sofa_broken'), 'Beer': use('kit/laxativebeer', pre=[('lir/sofa', 'sit_beer')])},
    103: {'MumPicture': wb('anc/mum_smeared'), 'Toilet': wb('toi/toiletstuffed'), 'Microwave': wb('kit/microwavedirty'),
          # the cake is one PC station (Level_Mail's case 4) the mobile plays
          # as a prime leg and a use: tricked, put_tnt and light_tnt, then
          # celebrate_boom and the fire
          # (the candle's trick plays at the cake's use visit, its DependsOn:
          # the stand there is celebrate_boom, the prime leg's put_tnt and
          # light_tnt the cake's PCPrimeSecondsTricked — the candle's own
          # visit, UseAtOtherPlace, stays untricked)
          'Candle': use('kit/candlebox_boom', before=[('kit/cake', 'celebrate_boom')]),
          'BirthdayCake': use('kit/candlebox_boom', before=[('kit/cake', 'celebrate_boom')],
                              prime=[('kit/cake', 'put_tnt'), ('kit/cake', 'light_tnt')]),
          'LetterBox': use('anc/mailbox_trap')},
    104: {'MumPicture': wb('anc/mum_smeared'), 'Toilet': wb('toi/toiletstuffed'), 'Microwave': use('kit/microwavedirty'),
          # the cream's case is two mobile visits (pc_durations.py PAIRS): the
          # put at the cream — the remaster's UseAtOtherPlace plays it at the
          # normal visit's pace, its trick at the pie's — and the eat, the
          # tricked stand there: the StopMsg after the case's IFTRICKED and
          # eat_foam, then the OBJ2 (put_cream is the cream visit's)
          'WhippedCream': use('kit/foamcream', before=[('neighbor', 'eat_foam')]),
          # the basin stand serves both tricks: each item takes its own action
          'SinkAftershave': use('toi/aftershave_glue', before=[('toi/basin', 'shave_glue')], after=[]),
          'AfterShave': use('toi/aftershave_glue', before=[('toi/basin', 'shave_glue')], after=[]),
          'SinkDeodrant': use('toi/grease_exchanged', before=[('toi/basin', 'grow_hair')], after=[]),
          'Deodrant': use('toi/grease_exchanged', before=[('toi/basin', 'grow_hair')], after=[])},
    105: {'MumPicture': wb('anc/mum_smeared'), 'Toilet': wb('toi/toiletstuffed'), 'Microwave': wb('kit/microwavedirty'),
          'Piano': use('lir/scoresmeared'),
          'Football': use('kit/bowlingball'), 'PlantStink': use('anc/stinkflower'), 'Phone': use('anc/phone')},
    106: {'MumPicture': wb('anc/mum_smeared'), 'Toilet': wb('toi/toiletstuffed'), 'Microwave': wb('kit/microwavedirty'),
          'Pudding': use('kit/foambottle'), 'PhotoAlbum': use('lir/stickybook'), 'Candy': use('lir/bathcandy'),
          'BathTub': use('toi/tub_hair'), 'Towel': use('toi/dirtytowel')},
    107: {# the stool's stand is the potter's wheel's: the seat, the cry, the hurt
          # and the repair are the chair's, the potting after it the wheel's use
          'DieselChair': use('kit/stool_pins', after=[]),
          # Level_Art's case 9 tricked: potter_fast, the LEAVE of the wheel
          # (its ENTER is the DieselChair's visit), the fire, a GoTo to
          # kit/potterswheel_fast's own hotspot (0x45814a — 630/420, the
          # wheel's 490/415) and its repair (fixwalk: PCFixPoint)
          'DieselGenerator': use('kit/potterswheel_fast', fix='kit/potterswheel_fast', fixwalk=True,
                                 before=[('kit/potterswheel_fast', 'potter_fast'),
                                         ('kit/potterswheel_fast', 'leave')]),
          # the dove's case (0x45860d-0x45878f): the free dove's list — its
          # first update, the StopMsg, the GOTO at bal/dove_free in place —
          # before the OBJ2, read by hand into the overlay's own patch (the
          # Dove's PCFireAt 0.333 / PCUseSecondsTricked 0.5 / PCFireLead, its
          # PCWalkPoint and no far look) and the smeared picture's fire on
          # arrival (0x458931) on the Drawing's (its component is not a
          # TrickItem: this writer's patches never reach it)
          'MumStatueFootStool': use('lir/footstool_unlocked'), 'Camera': use('bed/camera_flashy'), 'Dove': use('bal/dove_free')},
    # the brush's redo after the repair is the case's brush_teeth and take3 —
    # the first take3 is the tricked stand's
    108: {'Shezlong': use('bal/foldingchair_pins'), 'ToothBrush': use('toi/shoebrushset', redo=[]),
          'CoffeeMaker': use('kit/coffeebox_soil'),
          'SunLotion': use('bal/suncream_sweet'), 'Plant': use('anc/deadflower')},
    109: {'AlarmClock': use('bed/cactusclock'), 'PigMilk': use('kit/babybottle_nitro'), 'Bed': use('bed/bed_pins'),
          # the chili's stand plays the chips' trick: CornChips pays it
          # (RoutineActionUse.GetTrickedItem, World._pc_trick_item)
          'Chili': use('kit/cookiebox_hot'), 'CornChips': use('kit/cookiebox_hot'),
          'Teeth': use('bed/teeth_tabasco'), 'Pig': wb('anc/pigout')},
    110: {'BBQ': use('bal/fuelbeer'),
          # case 9: take the extinguisher, go to the burning barbecue, extinguish_explo,
          # repair_extinguisher, extinguish, the fire, the barbecue's repair — the
          # extinguisher is not taken back
          # the burning barbecue's case 9, sound branch (0x4605fe-0x46080b):
          # extinguish, the `extinguished` state, shout0_medium, the check
          # StopMsg (0x46076c), repair, the switch back to bal/barbecue
          'FireExtinguisher': tool('bed/extinguisher_knotted', use=('bal/barbecue_burn', 'extinguish'),
                                   tail=(('neighbor', 'shout0_medium'), ('bal/barbecue_burn', 'repair'))),
          'CarnivorPlantSpray': use('bal/growspray'),
          # the table's `give` is its own case before the chair's (the
          # tricked visit plays it); after the repair the case enters and eats
          # again and the walk leaves the table — no second give
          'SteakChair': use('lir/chair_pins', pre=[('lir/table', 'give')], redo=[('lir/table', 'leave')]),
          'SteakWine': use('lir/vinegar')},
    111: {# the machines' give is the mobile's prime leg (PCUseSeconds' first
          # visit, tools/pcref/pc_durations.py): the tricked use is the rest
          'Drier': use('bas/tumbledrier_smashed', before=[('bas/tumbledrier_smashed', 'dry')]),
          'WashingMachine': use('bas/washingmachine_wine', before=[('bas/washingmachine_wine', 'wash'),
                                                                   ('bas/washingmachine_wine', 'get_clothes')]),
          'FishTank': use('wor/fishfood_soap'), 'Airer': use('bal/clothes_food'), 'Iron': wb('bed/ironingboard_burn'),
          # case 22: take the vacuum, go to the carpet, vacuum_hole, the fire before
          # vacuum_explode, repair, vacuum2, back to lir/vacuum and give — the carpet
          # (Neutral) only sends him, the glued vacuum is the tool that pays
          'Vacuum': tool('lir/vacuum_hole', back='lir/vacuum', use=('lir/dirtycarpet', 'vacuum'))},
    112: {'Weights': use('bas/barbell_sawed'), 'GroundSkates': wb('kit/skate'), 'FishTank': use('wor/fishfood_steroid'),
          'Yoga': use('wor/book_replaced'), 'YogaBook': use('wor/book_replaced'), 'Trampoline': use('bed/trampoline_elastic'),
          'Rope': use('anc/skippingrope_knotted'), 'Bicycle': use('lir/hometrainer_tonged'), 'ChestExpander': use('bas/expander_elastic')},
    # kit/heater_hot pays at the radiator the valve heats (the Radiator is
    # tricked itself): its tricked stand, the hot heater's own vent, sits in
    # the overlay's hand-read Radiator patch (PCUseSecondsTricked 3.5,
    # PCShoutIndex) — a rerun must key it on 'Radiator' to keep it
    113: {'ValveHot': use('kit/heater_hot'), 'ChairAssembly': use('lir/stoolkit_pain'), 'ChairAssemblyBook': use('lir/stoolkit_pain'),
          'Sink': use('toi/basin_flooded'), 'ValveMain': use('toi/basin_flooded'), 'FuseBox': use('anc/fuse'),
          'Ladder': use('wor/ladder_cut'), 'AngleGrinder': use('bal/anglegrinder_manipulated')},
    114: {# the hat stand serves the medal box and the hat (Level_Hunter's cases
          # 22-24): the take and takehat (the Hat's first visit), the medals or
          # the rat's dance (the five-argument step fires first, then
          # `ratdance`), the rip and the sticky hat's fire or the putback, the
          # give (the Hat's second visit) — each visit takes its own part; the
          # take and takehat, played at the Hat's first visit, are no part of
          # the tricked visits
          'MedalBox': use('bed/medalbox_rat', before=[], own=[('neighbor', 'ratdance')], after=[]),
          'Hat': use('bed/stickyhat', before=[('neighbor', 'riphat')]),
          'Gramaphone': use('lir/phono_nail'), 'Polish': use('kit/blackpolish'), 'Horn': use('bal/balloonhorn'),
          # the gun's case 20 tests bas/gun_loaded (0x467098), then
          # bas/gun_loaded_plugged (0x46728c): the munition alone shoots
          # (shoot_loaded), with the cork too — the mobile's compound trick,
          # CompoundTrickScore 13 — the gun bursts (shoot_loaded_plugged,
          # 12 frames longer); both arms give the gun back (0x4675ec)
          'Pipe': use('lir/tabacbox_explosive'),
          'Shotgun': use('bas/gun_loaded', compound='bas/gun_loaded_plugged')},
}
# the fixing runs whose tool is the valve itself: Level_DIY's case 5 sets the run
# gait when the basin flooded (game.exe 0x452a1c) and case 6 switches the main
# valve off (bas/valve_on.switch_off, 0x452afe; the valve Woody opened); case 9
# runs to the heat valve after the hot heater's vent (0x452497) and case 10
# switches it off (bas/heatvalve_on.switch_off, 0x45256a) — then the lap goes on
FIXRUN = {113: {'ValveMain': ('bas/valve_on', 'switch_off'), 'ValveHot': ('bas/heatvalve_on', 'switch_off')}}
# the objects the level class runs to — the gait set to 2 before the GoTo
# (runtime/pcprofile.py GAIT_PX_PER_TICK): the twisted antenna's shout (101
# 0x4710e3, 102 0x46fe74 — the mobile's Television notice run), the
# extinguisher's fetch after the fuel beer and the way back to the burning
# barbecue (110 case 8 0x45fffe, reset in case 9 0x460339 — the mobile's
# fixing chain), the valves of FIXRUN
# the antenna's run (101's case at 0x470ffd/0x471083, 102's at 0x46fe1a):
# the case that finds the twisted antenna plays `discover3` (fcn.00479ba0)
# and the next one sets the `shout` icon and pushes its list — the gait's
# message, the GOTO to the antenna, the gait's message back — whose first
# update is a tick before the message and the GOTO's first move two ticks
# on (the move inside the GOTO's first update): the run starts three ticks
# after the icon (PCReactLead); after the arrival the GOTO is done on its
# next update, the message back takes a tick, the list's end hands the
# class its next case, which calls the handler (fcn.0047dc70: its list's
# first update, the StopMsg, the OBJ2) — three ticks before the handler's
# two (PCUseSecondsTricked); the look is `discover3` (PCSurpriseSeconds)
ANTENNA_RUN = {101: 'Television', 102: 'Television'}
# the cases the class runs after a tricked one before the next station's
# walk, where he stands (PCNextCaseSeconds, after the shout): 105's bowling
# ball — case 10's GoTo to kit/bowlingball on its hotspot (in place: done on
# its third update), case 11's list: its first update, take_low, the ball's
# message and the gait's (gait 4; 0x46e355-0x46e528) — (instant ticks,
# actions); the GoTo to the window, the gait back, throw_bowling and case
# 7's shout are the Window's next visit (pc_durations.py WHEN_TRICKED)
NEXT_CASES = {105: {'Football': (3 + 1 + 2, [('neighbor', 'take_low')])}}
# the case a tricked branch hands the class where the mobile's routine goes
# elsewhere (PCNextTricked, the item whose action comes next): 108's dead
# flower — case 16's tricked branch (IFVARIANT, the SWITCH to anc/deadflower,
# the shout) yields fcn.0045c600(ebx, 16, 15) with ebx = 3 (0x45cb2a): the
# coffee's case 3, past the can's return (case 17, the other branch's
# next); the mobile's RemoveActionByItem parks the can for a round and goes
# on to the deck chair (E08: the coffee's icon over his walk from the plant)
# 101's fart bag: case 2's tricked arm ends in the yield to case 1 (`push 1`
# 0x470b46, fcn.004706a0) — ICON sofa and the GOTOENTER again, then the whole
# sit of the untricked arm — where the plain arm goes on to the binoculars'
# case 3 (the original's run past it, armm1: the bag's shout 106.33, ICON
# sofa 115.0, lir/sofa enter 115.33 and the five sits to 128.75)
NEXT_TRICKED = {101: {'Sofa': 'Sofa'}, 108: {'Plant': 'CoffeeMaker'}}
# ... and the case after a station visited as a rush (PCRushNext): 108's
# toothbrush on the soil coffee's jump (case 5's tricked branch -> case 6:
# ICON toothbrush 0x45d722, the GOTO; case 2, both arms -> 3) goes on with
# the coffee — armshade: toothbrush 230.42, its shout, brush_teeth, the
# coffee's icon 258.50, make_coffee 275.17 — where the mobile's rush hands
# the routine back to the action it interrupted
RUSH_NEXT = {108: {'ToothBrush': 'CoffeeMaker'}}
# the ReuseAfterFix stations whose redo runs no ICON case — the repair's
# list goes on with the station's own actions, or the cases after it have
# none — so the fire's `shout` icon stays over the redo (PCRedoShout) until
# a case sets its own: 104's microwave (case 4's tricked branch falls into
# the three kit/microwave actions, 0x461d26-0x461e4f, then case 5's ICON),
# 105's piano (case 2's branch to case 3, no job, and case 4's play,
# 0x46d9ed-0x46db12; E05: the shout 57-71 s, the football's icon at 72),
# 108's deck chair (case 10's branch to 11, an empty case, and 12's
# sunbathing; E08: the shout 166.3-187.5 s over the re-sit and the lotion)
# and toothbrush (case 2's branch brushes again after the SWITCH to
# toi/toothbrushset, 0x45cf0a-0x45cffa), 110's steak chair (case 17's
# branch sits again, 0x461205-0x4612b2, then case 19's ICON; E10: the
# shout 230-242 s, the wine's icon at 243), 113's ladder (case 14's branch
# to case 15, no ICON, 0x45334e-0x45335e); 102's sofa (case 14 to case 6's
# ICON, 0x46f96a) and 109's bed (case 6 to case 7's ICON) and pig (case 17
# again, its ICON) show the station's icon over the redo
REDO_SHOUT = {105: ('Piano',), 108: ('Shezlong', 'ToothBrush'),
              110: ('SteakChair',), 113: ('Ladder',)}
# ... and the one station whose tricked branch queues an ICON of its own behind
# the repair: 104's dirty microwave. Between the repair helper's call
# (0x461ca5) and the three kit/microwave actions the case builds an icon job
# of `applepie` (fcn.004618b0 over the String at 0x51a188, its constructor
# fcn.004795b0 — which has two callers in the whole game, this one and the
# fire's `shout`, 0x47bee4) and appends it (0x461cf2 fcn.0047c640,
# 0x461d0e fcn.004766e0): the pie's bubble from the repair's end to case 5's
# ICON. The original's run of a plan that goes on past the oven's trick
# (armglue: shout 216.58, applepie 226.67 as the repair ends, whippedcream
# 243.42) — the plan's own run wins the level ten seconds earlier
REDO_ICON = {104: {'Microwave': 'bubble_applepie'}}
RUNTO = {101: ('Television',), 102: ('Television',), 110: ('FireExtinguisher',),
         113: ('ValveMain', 'ValveHot')}
# Season 2 (GameLogic.dll): a level script sets the actor's gait (+0x3c) to 2
# before the walk — the co-actor's run to the neighbour after his crash (the
# mobile's hit-pawn of the item's PawnToAffectWhenTricked): 201's Olga at the
# damaged buffet (0x1002ad27), 204's at the rickshaw (0x10033486), 205's at
# the table tennis (0x1002637e), 206's Mother to the ramp on the rabbit's
# crash (0x1002bbd1), 207's Olga to the destroyed sand castle to lift him
# (0x10017606), 210's Mother from her deck chair when Fifi falls off the
# elephant the bat tricked (fifi's `fall`, behavior="crash" on the mother:
# her script's handler, vtable 0x100aca38 slot 4, 0x10018e15 -> 0x10018d76,
# the write 0x10018dd9),
# 214's Olga after the shower and the bouquet (0x1003c035, one handler) and
# its Mother after the pistol (0x1003a27f) — each a gait write then
# fcn.1000eb19's walk to "neighbor"; and 211's neighbour to the ringing cabin
# phone (0x1002fd04, the mobile's alarm)
RUNTO_S2 = {201: ('Buffet',), 204: ('PullKart',), 205: ('TabbleTennis',), 206: ('LaunchPad',),
            207: ('SandCastle',), 210: ('Elephant',), 211: ('CabinPhone',),
            214: ('Shower', 'Bouquet', 'Pistol')}
# the tricked stations whose shout and repair the PC plays back at the item
# after a run (PCTrickReturn, the station's next visit): 205's nailed skis —
# after the ride the script runs him back to the ski (0x10024fde: gait 2),
# where he pants (`pant`), shouts (fcn.1000f977) and repairs it (0x1002512d)
# before the lap goes on (0x10024929); the neighbour's actions, by name
RETURN_S2 = {205: {'WaterSkiis': ('pant',)}}
# the generic handlers: every soap, banana and marbles slip (the fire first,
# one fall clip, index 1; the soap's fcn.0047ddc0 without a clean, the
# marbles' and the banana's with one, SLIP_CLEAN) and the electric trap
# (bas/electrotrap: the fire first, the shock clip, index 1, its repair)
SLIP_NAMES = ('Ground', 'GroundMarbles')
TRAP_NAMES = ('ElectricTrap',)
# the fall's list after the five-argument step: the marbles (fcn.0047b6a0,
# 0x47b838) and the banana (fcn.0047d0e0, 0x47d26c) push the neighbour's
# `clean` of the floor object — 47 ticks the marbles, 11 or 23 the banana by
# its room — before its removal (fcn.0047b610); the soap's (fcn.0047ddc0)
# has none. The mobile's floor item is named Ground (soap, banana) or
# GroundMarbles; the banana's is Ground on the levels whose trigger.xml has
# banana_on_floor
SLIP_CLEAN = {'GroundMarbles': 'marbles'}
BANANA_LEVELS = (107, 108, 109, 110)

KEYS = ('PCShoutIndex', 'PCShoutSkip', 'PCFixSeconds', 'PCUseSecondsTricked', 'PCFireAt', 'PCFireBefore',
        'PCSlipSeconds', 'PCSurpriseSeconds', 'PCGrabSeconds', 'PCFixUseSeconds', 'PCToolUseSeconds',
        'PCReturnSeconds', 'PCRunTo', 'PCTrickReturn', 'PCAlignX', 'PCFixPoint', 'PCBreathSeconds',
        'PCShoutAfter', 'PCPrimeSecondsTricked', 'PCStopSkip', 'PCFireLead', 'PCReactLead', 'PCReactTail',
        'PCRedoSeconds', 'PCFallSeconds', 'PCSlideTo', 'PCEndAfter', 'PCToolShout', 'PCToolRepair',
        'PCPoseAfter', 'PCUseSecondsCompound', 'PCFireAtCompound', 'PCNearDx', 'PCLeaveTricked',
        'PCNextCaseSeconds', 'PCThenLook', 'PCNextTricked', 'PCRushNext', 'PCRedoShout', 'PCRedoIcon', 'PCWakePet', 'PCAfterShout',
        'PCAfterShoutFirst', 'PCAfterShoutCompound', 'PCOwnBeforeShout')
# a step without its StopMsg (flag 1, PCStopSkip) leaves the level's check
# flag +0x8a to the class's own StopMsg further on (push fcn.0047bc90 before
# fcn.0047c6c0), where the success of a last trick falls (fcn.00436bb0):
# 'rush' — the toilet case the rush runs to, its StopMsg after the business
# (102 case 11, 0x470078-0x470427: shit_with_paper, grabpaper, 0x470241; 105
# case 15, 0x46eac8-0x46ebe6: the puke, 0x46eb76; 106 case 17, 0x46d12a-
# 0x46d236: the puke, 0x46d1cf); a station's name — the end of his next use
# of it (106's towel case 15, 0x46ca77-0x46d0cc: the towel, the tub's switch,
# 0x46d06a, after the bath's hair or the dirty towel; 114's hat handler:
# putbackhat, give, the hat's switch, 0x465903, after the medal box's rat);
# 'reaction' — the end of the trick's own reaction (112's skate handler: the
# walk back in, wheeze, the shout, 0x463554); 'tool' — the sound fixing tool's
# shout at the target (110's burning barbecue, case 9: extinguish, the state,
# shout0_medium, 0x46076c, then the repair — the tool's tail, PCToolShout)
END_AFTER = {102: {'Beer': 'rush'}, 105: {'PlantStink': 'rush'},
             106: {'Candy': 'rush', 'BathTub': 'Towel', 'Towel': 'Towel'},
             110: {'BBQ': 'tool'},
             112: {'GroundSkates': 'reaction'}, 114: {'MedalBox': 'Hat'}}


def slip_cleans(n, item, floor, lv):
    """[(zone, seconds, object)] of the `clean` of `<room>/<floor>` in each zone
    the mobile has the item in (the zone's PC room from the overlay's
    PCWalkRoom), in the mobile file's order"""
    d = json.load(open(os.path.join(ROOT, 'levels/s1/Level%d.json' % n)))
    ov = json.load(open(os.path.join(ROOT, 'levels/pc/Level%d.overlay.json' % n)))
    rooms = {e['object']: e['set']['PCWalkRoom']['room'] for e in ov.get('patches', [])
             if e.get('component') == 'Zone' and 'PCWalkRoom' in (e.get('set') or {})}
    out = []
    for o in d['objects'].values():
        dd = o.get('data') or {}
        if o.get('type') != 'TrickItem' or (dd.get('m_GameObject') or {}).get('name') != item:
            continue
        zone = (dd.get('Zone') or {}).get('name')
        room = rooms.get(zone)
        v = lv.action('%s/%s' % (room, floor), 'clean') if room else None
        if v is not None and zone not in [z for z, _, _ in out]:
            out.append((zone, v, '%s/%s' % (room, floor)))
    return out


def icon_lead(n, item):
    """the station's PCIconLead (tools/pcref/pc_durations.py: the leave the
    next case's walk job plays at its end, lap_model.WalkLeave) — its last
    visit's where it has one per visit; 0 none"""
    ov = json.load(open(os.path.join(ROOT, 'levels/pc/Level%d.overlay.json' % n)))
    for e in ov.get('patches', []):
        st = e.get('set') or {}
        if e.get('object') == item and e.get('component') == 'TrickItem' and 'PCIconLead' in st:
            v = st['PCIconLead']
            return float(v[-1] if isinstance(v, list) else v)
    return 0.0


def near_dx(L, name):
    """a floor trick's nearobj point off where Woody laid it: game.exe
    creates the object at his place, its `woody` hotspot on him, and the
    neighbour's trigger tests its `neighbor` hotspot (fcn.00471bc0) — the
    x between the two (the marbles' 25/20 against 0/20; the soap's, the
    banana's and the skate's 0/6 against 0/0), the same in every room"""
    vals = {o['hot']['neighbor'][0] - o['hot']['woody'][0] for nm, o in L.objects.items()
            if nm.split('/')[-1] == name and 'neighbor' in o.get('hot', {}) and 'woody' in o.get('hot', {})}
    if len(vals) > 1:
        raise ValueError('%s: the rooms differ %s' % (name, sorted(vals)))
    return vals.pop() if vals else 0


def fix_point(n, obj):
    """the repair's walk target: fcn.0047ae70 asks isActorAtObject (fcn.0047aa90:
    the same room and the actor's point equal to the tricked object's `neighbor`
    hotspot, fcn.00445aa0) and else goes there first (fcn.0044ac80 to that
    object, x and y) — the tricked object, the helper's fourth argument, in
    every Season 1 reaction (the picture 0x47d6f7, the microwave, the toilet
    0x47dbef, the trap 0x47b584, 111's board 0x45495b); [x, y, room]"""
    import lap_model
    p = lap_model.Level(n).object_point(obj)
    return [p[1], p[2], p[0]] if p else None

_ROWS = None
_LEVELS = None


def rows():
    global _ROWS, _LEVELS
    if _ROWS is None:
        _LEVELS = {n: TB.Level(n) for n in TB.LEVEL_DIR}
        _ROWS = TB.analyse(_LEVELS)
        for r in _ROWS:
            r['summary'] = TB.summarise(r, _LEVELS.get(r['level']) or _LEVELS[106])
    return _ROWS


def site_of(n, pc, site=None, kind='use'):
    """the fire site's row for the level: its own class's, else — for a
    walk-by — the generic handler's (no case chain, fcn.0047d520's family),
    else any of that name"""
    cands = [r for r in rows() if r['name'] == pc and (site is None or r['addr'] == site)]
    own = [r for r in cands if r['level'] == n]
    if own:
        return own[0]
    if kind == 'wb':
        handlers = [r for r in cands if not r.get('group')]
        if handlers:
            return handlers[0]
    if cands:
        return cands[0]
    raise KeyError('%d: no fire site of %s' % (n, pc))


def trick_items(n):
    """the level's trick items, and the ones the mobile uses again after the
    fix (ReuseAfterFix: Rottweiler.cs:707-714 — the PC's actions after the
    fire at those stands are that normal use, which the mobile's redo plays
    at the pace of PCUseSeconds, so they stay out of PCUseSecondsTricked).
    An item the TABLE names is one too whatever its mobile score: 109's
    CornChips pays 0 on the mobile and the chips' 15 under the profile"""
    d = json.load(open(os.path.join(ROOT, 'levels/s1/Level%d.json' % n)))
    out = []; reuse = set()
    for o in d['objects'].values():
        if o.get('type') != 'TrickItem' or not (o['data'].get('TrickScore')
                                                 or o['data']['m_GameObject']['name'] in TABLE.get(n, {})):
            continue
        out.append(o['data']['m_GameObject']['name'])
        if o['data'].get('ReuseAfterFix'):
            reuse.add(o['data']['m_GameObject']['name'])
    return out, reuse


def _sum(lv, parts, sm=None):
    """the seconds of the named (object, action) parts — as the stand counts
    them where it has the action (`sm`: trick_branches.summarise's entries, the
    list's instant steps before an action counted with it), else the record's"""
    pool = list(sm['before'] + sm['after'] + sm['fixes']) if sm else []
    s = 0.0
    for obj, name in parts:
        j = next((j for j, (lbl, _) in enumerate(pool) if lbl.rsplit('.', 1)[-1] == name), None)
        if j is not None:
            s += pool.pop(j)[1]
            continue
        v = lv.action(obj, name)
        if v is None:
            raise KeyError('%s.%s' % (obj, name))
        s += v
    return s


def _parts(labels):
    """(object, action) of trick_branches.summarise's labels (`obj.action`,
    an occupied ENTER's or a ready step's note dropped)"""
    out = []
    for lbl in labels:
        head = lbl.split(' (')[0]
        if '.' not in head or head.startswith('('):
            continue
        obj, name = head.rsplit('.', 1)
        out.append((obj, name))
    return out


def _pose(L, parts, anim=None):
    """the neighbour's animation after the (object, action) parts in order:
    each record's actornextanim, else its own animation (lap_model.Level.
    next_anim — the object's record for him, else his own: a register-valued
    actor's `spit` is the neighbour's); `anim` where none has a record"""
    for obj, name in parts:
        anim = L.next_anim(obj, name, anim)
    return anim


def after_first(row):
    """whether the case's actions after the fire step come before its repair
    (fcn.0047ae70) in the case's order — the gramophone's repair comes first,
    then its `close` (114's case 14)"""
    steps = row.get('steps') or []
    i = next((k for k, st in enumerate(steps) if st.get('fire')), None)
    if i is None:
        return True
    for st in steps[i + 1:]:
        if st.get('kind') == 'REPAIR':
            return False
        if st.get('kind') in ('ACTION', 'ENTER', 'GOTO', 'GOTOENTER', 'LEAVE'):
            return True
    return True


def index_flags(row):
    a = row['args']
    idx, fl = (a[1] if len(a) > 1 else 0), (a[2] if len(a) > 2 else 0)
    if not isinstance(idx, int) or not isinstance(fl, int):
        idx, fl = REG[row['name']]
    return (1 if idx else 0), fl


def specs(n):
    """item -> {key: value} for the level"""
    lv = _LEVELS[n] if _LEVELS else None
    rows()
    lv = _LEVELS[n]
    out = {}
    import lap_model
    L = lap_model.Level(n)
    names, reuse = trick_items(n)
    for name in names:
        base = name.split('@')[0]
        keys = {}
        pose = {}
        if base in SLIP_NAMES:
            # the fall is the five-argument step's own clip: its list's first
            # element, two ticks after the fire (FIRE_LEAD)
            keys = {'PCShoutIndex': 1, 'PCFixSeconds': 0.0, 'PCFireBefore': True,
                    'PCSlipSeconds': round((lv.action('neighbor', 'slip1') or SLIP) + FIRE_LEAD, 3), 'PCFireLead': True,
                    'PCReactLead': REACT_LEAD, 'PCReactTail': REACT_TAIL}
            dx = near_dx(L, 'marbles' if base == 'GroundMarbles'
                         else ('groundbanana' if n in BANANA_LEVELS else 'groundsoap'))
            if dx:
                keys['PCNearDx'] = dx
            toilet = TABLE.get(n, {}).get('Toilet')
            if base == 'Ground' and n not in BANANA_LEVELS and toilet and toilet['pc'] == 'toi/toiletstuffed':
                # the soap's trigger with the bowl stuffed (fcn.0047e120's
                # `soap_on_floor` over toi/groundsoap, the IsVariant of
                # toi/toiletstuffed at 0x47e259): fcn.0047e000's list — the
                # slip's (fcn.0047ddc0), then the bowl's look handler
                # (fcn.0047d9e0) — the bathroom's soap only
                for zone, _, obj in slip_cleans(n, base, 'groundsoap', lv):
                    if obj == 'toi/groundsoap':
                        out.setdefault('%s@%s' % (name, zone), {})['PCThenLook'] = 'Toilet'
            floor = SLIP_CLEAN.get(base) or ('groundbanana' if n in BANANA_LEVELS else None)
            if floor:
                # the clean of the floor object in each of the item's rooms:
                # the level's first as the item's, another as its zone's
                cleans = slip_cleans(n, base, floor, lv)
                if cleans:
                    first = cleans[0][1]
                    keys['PCFixSeconds'] = round(first, 3)
                    fp = _pose(L, [(cleans[0][2], 'clean')])
                    if fp:
                        pose['PCFixSeconds'] = fp
                    for zone, v, obj in cleans[1:]:
                        zp = _pose(L, [(obj, 'clean')])
                        if v != first or zp != fp:
                            zk = out.setdefault('%s@%s' % (name, zone), {})
                            if v != first:
                                zk['PCFixSeconds'] = round(v, 3)
                            if zp != fp and zp:
                                zk['PCPoseAfter'] = {'PCFixSeconds': zp}
        elif base in TRAP_NAMES:
            row = site_of(n, 'bas/electrotrap')
            shock = lv.action('neighbor', 'electroshock')
            keys = {'PCShoutIndex': 1, 'PCFireBefore': True, 'PCSurpriseSeconds': round(shock + FIRE_LEAD, 3),
                    'PCFixSeconds': round(lv.fix('bas/electrotrap')[1], 3), 'PCFireLead': True,
                    'PCReactLead': REACT_LEAD, 'PCReactTail': REACT_TAIL}
            fn = lv.fix('bas/electrotrap')[0]
            if fn:
                pose['PCFixSeconds'] = _pose(L, [('bas/electrotrap', fn)])
            pt = fix_point(n, 'bas/electrotrap')
            if pt and keys['PCFixSeconds']:
                keys['PCFixPoint'] = pt
        else:
            spec = TABLE.get(n, {}).get(base)
            if spec is None:
                continue
            row = site_of(n, spec['pc'], spec.get('site'), spec['kind'])
            sm = row['summary']
            idx, fl = index_flags(row)
            if idx:
                keys['PCShoutIndex'] = 1
            if fl & 2:
                keys['PCShoutSkip'] = True
            if fl & 1:
                keys['PCStopSkip'] = True
                if base in END_AFTER.get(n, {}):
                    keys['PCEndAfter'] = END_AFTER[n][base]
            # the stand's actions before the fire, and the list's instant
            # steps right before it (pre_fire: its start, a StopMsg, a message)
            before = (_sum(lv, spec['before'], sm) if spec.get('before') is not None
                      else sum(v for _, v in sm['before'])) + sm.get('pre_fire', 0.0)
            after = _sum(lv, spec['after'], sm) if spec.get('after') is not None else sum(v for _, v in sm['after'])
            if base in reuse:
                after = 0.0         # the mobile's redo of the normal use (ReuseAfterFix)
            own = _sum(lv, spec['own']) if spec.get('own') is not None \
                else ((sm['own'][1] or 0.0) if sm['own'] else 0.0)
            if spec.get('fix') is not None:
                fix = lv.fix(spec['fix'])[1]
            else:
                fix = sum(v for _, v in sm['fixes'])
            if sm['unknown'] and spec.get('before') is None:
                print('   %s: unresolved %s' % (name, ', '.join(sm['unknown'])), file=sys.stderr)
            # the parts by name, for the poses
            p_before = spec['before'] if spec.get('before') is not None else _parts(l for l, _ in sm['before'])
            p_after = spec['after'] if spec.get('after') is not None else _parts(l for l, _ in sm['after'])
            p_own = spec['own'] if spec.get('own') is not None else (_parts([sm['own'][0]]) if sm['own'] else [])
            if spec.get('fix') is not None:
                fn = lv.fix(spec['fix'])[0]
                p_fix = [(spec['fix'], fn)] if fn else []
            else:
                p_fix = _parts(l for l, _ in sm['fixes'])
            if spec['kind'] == 'wb':
                if row['kind'] == 'OBJ2' and sm['before'] and base == 'GroundSkates':
                    # the skate: the fall out of the window, then the fire —
                    # the fall's own record (the list's instant steps around
                    # the slide, the wait and the walk back are the
                    # RollerSkater's to carry: docs/PC_VERIFICATION.md)
                    keys['PCSurpriseSeconds'] = round(_sum(lv, [('kit/window', 'fallout')]), 3)
                    # the skate's list (Level_Fitness 0x46303e-0x46355a): its
                    # start, a StopMsg, the skate's and the gait's message
                    # steps and a StopMsg before the slide (the case's push a
                    # tick more: the slide's first move six ticks after the
                    # trigger); at the window the `fallout`, the list's timer
                    # of 12 ticks (fcn.0047e520, an element's time + 1) and a
                    # StopMsg before the fire (PCFallSeconds, from the arrival)
                    keys['PCReactLead'] = 6
                    # the element before the slide (0x4631aa: fcn.0047c6c0
                    # over fcn.00462d90) posts `wakeup` from the neighbour to
                    # the kitchen's dog (fcn.004728d0), delivered with the
                    # slide's first move (E12: the dog sits up as he flies
                    # out of the window; tools/pcref/pc_pets_s1.py lays it)
                    keys['PCWakePet'] = ['Dog', keys['PCReactLead']]
                    keys['PCFallSeconds'] = round(_sum(lv, [('kit/window', 'fallout')]) + (12 + 1 + 1) / FPS, 3)
                    # the slide is the list's GoTo to kit/window's hotspot at
                    # the skate gait (skate1, 18 px a tick; fcn.0044ad10)
                    pt = fix_point(n, 'kit/window')
                    if pt:
                        keys['PCSlideTo'] = pt
                    keys['PCFixSeconds'] = round(fix + after, 3)
                    # the list's tail after the run back in (Level_Fitness,
                    # 0x46349f and 0x463507): `wheeze`, then an explicit
                    # `shout2` (the UTF-16 name at 0x4e3d54) — the step
                    # itself shouts nothing (flags 3)
                    keys['PCBreathSeconds'] = round(_sum(lv, [('neighbor', 'wheeze')]), 3)
                    keys['PCShoutAfter'] = round(_sum(lv, [('neighbor', 'shout2')]), 3)
                    pose['PCSurpriseSeconds'] = _pose(L, [('kit/window', 'fallout')])
                    pose['PCBreathSeconds'] = _pose(L, [('neighbor', 'wheeze')])
                    pose['PCShoutAfter'] = _pose(L, [('neighbor', 'shout2')])
                elif base == 'Pig':
                    # the pig's stand: the fire on arrival — after its list's
                    # start and StopMsg — the catch after it
                    keys['PCFixSeconds'] = round(fix + after, 3)
                    pose['PCFixSeconds'] = _pose(L, p_after + p_fix)
                    lead = int(round(sm.get('pre_fire', 0.0) * FPS))
                    if lead:
                        keys['PCReactLead'] = lead
                else:
                    # the look (fcn.0047d520 and its kin): CreateGoToObjXJob
                    # (fcn.0047a4a0 — the object's hotspot x at the actor's own
                    # y), the doubletake as an ACTION step (time + 2), the fire,
                    # the shout, the repair with its walk (fix_point)
                    keys['PCSurpriseSeconds'] = round(lv.action('neighbor', 'doubletake3') or DOUBLETAKE, 3)
                    if own > 0 and not (fl & 2):
                        # a five-argument step's own clip is its list's first
                        # element, before the `shout` icon and the shout (the
                        # list on top of the handler's: 111's burnt board,
                        # look_clothes — E11's shout icon 3.5 s before the
                        # repair-first order had it)
                        keys['PCOwnBeforeShout'] = round(own, 3)
                        keys['PCFixSeconds'] = round(fix + after, 3)
                        pose['PCOwnBeforeShout'] = _pose(L, p_own)
                        pose['PCFixSeconds'] = _pose(L, p_after + p_fix)
                    else:
                        keys['PCFixSeconds'] = round(fix + own + after, 3)
                        pose['PCFixSeconds'] = _pose(L, p_own + p_after + p_fix)
                    pose['PCSurpriseSeconds'] = _pose(L, [('neighbor', 'doubletake3')])
                    keys['PCAlignX'] = True
                    keys['PCReactLead'] = REACT_LEAD
                    keys['PCReactTail'] = REACT_TAIL
                    pt = fix_point(n, spec['pc'])
                    if pt:
                        keys['PCFixPoint'] = pt
            elif spec['kind'] == 'tool':
                inside = sum(v for a, v in sm['before'] if a.startswith(spec['pc'] + '.'))
                grab = inside or _sum(lv, [(spec['pc'], 'take')])
                keys['PCGrabSeconds'] = round(grab, 3)
                p_in = [(o, a) for o, a in p_before if o == spec['pc']] or [(spec['pc'], 'take')]
                pose['PCGrabSeconds'] = _pose(L, p_in)
                pose['PCUseSecondsTricked'] = _pose(L, [(o, a) for o, a in p_before if o != spec['pc']] + p_own)
                if p_fix:
                    pose['PCFixSeconds'] = _pose(L, p_fix)
                if p_after:
                    pose['PCFixUseSeconds'] = _pose(L, p_after)
                if spec.get('use'):
                    pose['PCToolUseSeconds'] = _pose(L, [spec['use']])
                if spec.get('tail'):
                    pose['PCToolShout'] = _pose(L, [spec['tail'][0]])
                    pose['PCToolRepair'] = _pose(L, [spec['tail'][1]])
                if spec.get('back'):
                    pose['PCReturnSeconds'] = _pose(L, [(spec['back'], 'give')])
                # the step's own clip follows its fire two ticks on (FIRE_LEAD)
                keys['PCUseSecondsTricked'] = round(before - inside + FIRE_LEAD + own, 3)
                keys['PCFireAt'] = round(before - inside, 3)
                keys['PCFireLead'] = True
                keys['PCFixSeconds'] = round(fix, 3)
                keys['PCFixUseSeconds'] = round(after, 3)
                if fix and sm.get('repair'):
                    pt = fix_point(n, sm['repair'])
                    if pt:
                        keys['PCFixPoint'] = pt
                if spec.get('use'):
                    keys['PCToolUseSeconds'] = round(_sum(lv, [spec['use']]), 3)
                if spec.get('tail'):
                    # the message step and the shout; the StopMsg, the repair
                    # and the switch (instants a tick each, lap_model.py)
                    (so, sa), (ro, ra) = spec['tail']
                    keys['PCToolShout'] = round(1 / FPS + _sum(lv, [(so, sa)]), 3)
                    keys['PCToolRepair'] = round(2 / FPS + _sum(lv, [(ro, ra)]), 3)
                keys['PCReturnSeconds'] = round(_sum(lv, [(spec['back'], 'give')]), 3) \
                    if spec.get('back') else 0.0
            else:
                pre = _sum(lv, spec['pre']) if spec.get('pre') else 0.0
                # the case's steps after a shouting OBJ2 or five-argument step
                # (a station the mobile does not redo): the fire builds its own
                # list — its clip, the `shout` icon, the shout, the StopMsg —
                # and pushes it onto his queue (0x47c015-0x47c031, fcn.00444d30:
                # the queue's head), above the case's sequence, whose next step
                # comes once the fire's is done: they play after the shout
                # (PCAfterShout; PCAfterShoutFirst where they come before the
                # case's repair). E14: the shout icon 0.4-0.5 s sooner than the
                # stand-first order had it at the hat, the guns, the horn and
                # the gramophone; E12: 0.8 s at the skipping rope
                late = after > 0 and not (fl & 2) and row['kind'] in ('OBJ2', 'FIRE5')
                stand_after = 0.0 if late else after
                if late:
                    keys['PCAfterShout'] = round(after, 3)
                    keys['PCAfterShoutFirst'] = after_first(row)
                    pose['PCAfterShout'] = _pose(L, p_after)
                total = pre + before + own + stand_after
                keys['PCFixSeconds'] = round(fix, 3)
                keys['PCUseSecondsTricked'] = round(total, 3)
                # the stand: the case's steps before the fire, those queued
                # behind it in its case that play before the shout, the step's
                # own clip (its list's)
                pose['PCUseSecondsTricked'] = _pose(L, (spec.get('pre') or []) + p_before
                                                    + ([] if (base in reuse or late) else p_after) + p_own)
                if p_fix:
                    pose['PCFixSeconds'] = _pose(L, p_fix)
                if spec.get('redo') is not None:
                    # a `leave` in the tail is the walk job's, whose last tick
                    # the walk's first move shares (tools/pcref/lap_model.py)
                    shared = sum(1 for _, a in spec['redo'] if a == 'leave') / FPS
                    keys['PCRedoSeconds'] = round(sum(v for _, v in sm['after']) + _sum(lv, spec['redo'])
                                                  - shared, 3)
                    pose['PCRedoSeconds'] = _pose(L, _parts(l for l, _ in sm['after']) + spec['redo'])
                if sm.get('fix') is not None and spec.get('fix') is None:
                    # the repair helper's closing message step (REACT_TAIL)
                    keys['PCReactTail'] = REACT_TAIL
                if spec.get('prime'):
                    # (with the case's instants before them, its list's start
                    # and StopMsg: the prime leg opens the case)
                    keys['PCPrimeSecondsTricked'] = round(_sum(lv, spec['prime'], sm), 3)
                if fix and sm.get('repair') and spec.get('fix') is None:
                    # the repair helper's walk to the tricked object when he
                    # does not stand on it (fix_point)
                    pt = fix_point(n, sm['repair'])
                    if pt:
                        keys['PCFixPoint'] = pt
                elif fix and spec.get('fixwalk'):
                    pt = fix_point(n, spec['fix'])
                    if pt:
                        keys['PCFixPoint'] = pt
                if own + stand_after > 0 or total == 0:
                    # the fire before the step's own clip or more actions,
                    # or on arrival when the stand plays nothing before it
                    keys['PCFireAt'] = round(pre + before, 3)
                if own + stand_after > 0:
                    # what follows the fire in the stand starts two ticks on
                    # (the step's own clip, its list's first element — or
                    # the stand's next step after its list; FIRE_LEAD)
                    keys['PCUseSecondsTricked'] = round(total + FIRE_LEAD, 3)
                    keys['PCFireLead'] = True
                lead = icon_lead(n, base)
                labels = [a for _, a in (spec.get('pre') or []) + p_before + p_after + p_own + p_fix]
                if lead and base not in reuse and 'leave' not in labels:
                    # the tricked case ends inside the object it entered (the
                    # station's visit leaves it as the next case's walk job
                    # starts — its PCIconLead): the leave follows the
                    # reaction, after the next case's ICON (103's mailbox,
                    # 106's towel in the tub)
                    keys['PCLeaveTricked'] = lead
                if spec.get('compound'):
                    # the compound variant's own site, cut the same way (its
                    # shout and flags those of the other arm's step)
                    crow = site_of(n, spec['compound'])
                    if index_flags(crow) != (idx, fl):
                        raise ValueError('%d %s: the compound step shouts otherwise' % (n, name))
                    csm = crow['summary']
                    cb = sum(v for _, v in csm['before']) + csm.get('pre_fire', 0.0)
                    ca = sum(v for _, v in csm['after'])
                    co = (csm['own'][1] or 0.0) if csm['own'] else 0.0
                    # (its steps after the fire after the shout, as the other
                    # arm's: PCAfterShoutCompound)
                    clate = ca > 0 and not (fl & 2) and crow['kind'] in ('OBJ2', 'FIRE5')
                    cstand = 0.0 if clate else ca
                    if clate:
                        keys['PCAfterShoutCompound'] = round(ca, 3)
                        pose['PCAfterShoutCompound'] = _pose(L, _parts(l for l, _ in csm['after']))
                    ctotal = cb + co + cstand
                    keys['PCUseSecondsCompound'] = round(ctotal + (FIRE_LEAD if co + cstand > 0 else 0.0), 3)
                    if co + cstand > 0 or ctotal == 0:
                        keys['PCFireAtCompound'] = round(cb, 3)
                    pose['PCUseSecondsCompound'] = _pose(
                        L, _parts(l for l, _ in csm['before'])
                        + ([] if clate else _parts(l for l, _ in csm['after']))
                        + (_parts([csm['own'][0]]) if csm['own'] else []))
        if base in RUNTO.get(n, ()):
            keys['PCRunTo'] = True
            # the run ends on the object's hotspot: the repair does not walk
            keys.pop('PCFixPoint', None)
        nt = NEXT_TRICKED.get(n, {}).get(base)
        if nt is not None:
            keys['PCNextTricked'] = nt
        rn = RUSH_NEXT.get(n, {}).get(base)
        if rn is not None:
            keys['PCRushNext'] = rn
        if base in REDO_SHOUT.get(n, ()):
            keys['PCRedoShout'] = True
        if base in REDO_ICON.get(n, {}):
            keys['PCRedoIcon'] = REDO_ICON[n][base]
        nc = NEXT_CASES.get(n, {}).get(base)
        if nc is not None:
            keys['PCNextCaseSeconds'] = round(nc[0] / FPS + _sum(lv, nc[1]), 3)
            pose['PCNextCaseSeconds'] = _pose(L, nc[1])
        if ANTENNA_RUN.get(n) == base:
            keys['PCSurpriseSeconds'] = round(lv.action('neighbor', 'discover3'), 3)
            keys['PCReactLead'] = 3
            keys['PCUseSecondsTricked'] = round(keys.get('PCUseSecondsTricked', 0.0) + 3 / FPS, 3)
            pose['PCSurpriseSeconds'] = _pose(L, [('neighbor', 'discover3')])
        run = FIXRUN.get(n, {}).get(base)
        if run is not None:
            keys['PCGrabSeconds'] = round(_sum(lv, [run]), 3)
            keys['PCToolUseSeconds'] = 0.0
            keys['PCReturnSeconds'] = 0.0
            pose['PCGrabSeconds'] = _pose(L, [run])
        pose = {k: v for k, v in pose.items() if v and (k in keys or k == 'PCUseSecondsTricked' and
                                                         'PCUseSecondsTricked' in keys)}
        if pose:
            keys['PCPoseAfter'] = pose
        out.setdefault(name, {}).update(keys)
    return out


def _strip_key(patches, key):
    """drop `key` from this writer's own patches, the TrickItem ones (_set_key's):
    an Alerter's PCSurpriseSeconds is tools/pcref/pc_durations.py's (ALERTERS)"""
    out = []
    for e in patches:
        st = e.get('set')
        if e.get('component') == 'TrickItem' and isinstance(st, dict) and key in st:
            st = dict(st); del st[key]
            if not st:
                continue
            e = dict(e); e['set'] = st
        out.append(e)
    return out


def _set_key(patches, item, key, value):
    """`item` may name one zone's instance, `Name@ZoneNN` (a patch with `zone`)"""
    base, _, zone = item.partition('@')
    for e in patches:
        if e.get('object') == base and e.get('component') == 'TrickItem' and isinstance(e.get('set'), dict) \
                and (e.get('zone') or '') == zone:
            e['set'][key] = value; return
    p = {'object': base, 'component': 'TrickItem'}
    if zone:
        p['zone'] = zone
    p['set'] = {key: value}
    patches.append(p)


def write(n, sp):
    """the keys set in place — a patch keeps its other keys and its place, a key
    no longer wanted is dropped (and a patch left empty), the new ones added;
    the keys another writer sets in a patch it sourced (tools/pcref/
    pc_durations.py's PCSurpriseSeconds of SEARCHES, beside its PCUseSeconds)
    are not this writer's"""
    p = os.path.join(ROOT, 'levels/pc/Level%d.overlay.json' % n)
    ov = json.load(open(p)) if os.path.exists(p) else {'source': '', 'patches': []}
    want = {(item, k): v for item, keys in sp.items() for k, v in keys.items()}
    patches = []
    for e in ov.get('patches', []):
        st = e.get('set')
        if e.get('component') == 'TrickItem' and isinstance(st, dict):
            theirs = ('PCSurpriseSeconds',) if 'pc_durations.py' in (e.get('source') or '') else ()
            who = e.get('object') + ('@' + e['zone'] if e.get('zone') else '')
            for k in [k for k in st if k in KEYS and k not in theirs]:
                v = want.pop((who, k), None)
                if v is None:
                    del st[k]
                else:
                    st[k] = v
            if not st:
                continue
        patches.append(e)
    for (item, k), v in want.items():
        _set_key(patches, item, k, v)
    ov['patches'] = patches
    src = ov.get('source', '')
    note = ("The Season 1 trick step's data per item (tools/pcref/pc_reactions.py over tools/pcref/trick_branches.py: "
            "game.exe's level class simulated with the trick in place, docs/PC_ROUTINES.md \"The fire's tail\"): "
            "PCShoutIndex/PCShoutSkip the step's shout, PCUseSecondsTricked the tricked stand's actions with the "
            "step's own clip, PCFireAt the second of it at which the step fires, PCFixSeconds the repair or clean "
            "after the fire, PCSurpriseSeconds/PCFireBefore/PCSlipSeconds the walk-bys', slips' and trap's clip and fire.")
    if 'trick_branches.py' not in src:
        ov['source'] = (src + ' ' if src else '') + note
    json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')


def write_runs_s2():
    """RUNTO_S2's PCRunTo and RETURN_S2's PCTrickReturn into the Season 2
    overlays (those keys alone)"""
    import lap_model_s2
    for n in sorted(set(RUNTO_S2) | set(RETURN_S2)):
        p = os.path.join(ROOT, 'levels/pc/Level%d.overlay.json' % n)
        ov = json.load(open(p))
        items = RUNTO_S2.get(n, ())
        want = {(item, 'PCRunTo'): True for item in items}
        d = lap_model_s2.Data(n) if n in RETURN_S2 else None
        for item, acts in RETURN_S2.get(n, {}).items():
            ticks = sum(d.action_ticks('neighbor', a) or 0 for a in acts)
            want[(item, 'PCTrickReturn')] = {'pant': round(ticks / FPS, 2)}
            print('== Level%d PCTrickReturn %s: pant %.2f s' % (n, item, ticks / FPS))
        # the keys set in place (a patch's other keys and order kept), the
        # ones no longer wanted dropped, the new ones added
        patches = ov.get('patches', [])
        for e in patches:
            st = e.get('set') or {}
            for key in ('PCRunTo', 'PCTrickReturn'):
                if key in st and e.get('component') == 'TrickItem':
                    v = want.pop((e['object'], key), None)
                    if v is None:
                        st.pop(key)
                    else:
                        st[key] = v
        patches = [e for e in patches if e.get('set') != {}]
        for (item, key), v in want.items():
            _set_key(patches, item, key, v)
        ov['patches'] = patches
        json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1); open(p, 'a').write('\n')
        print('== Level%d PCRunTo %s' % (n, ', '.join(items)))


def main(argv):
    do_write = '--write' in argv
    if '--runs-s2' in argv:
        write_runs_s2()
        return
    levels = [int(a) for a in argv if a.isdigit()] or sorted(TB.LEVEL_DIR)
    for n in levels:
        sp = specs(n)
        print('== Level%d' % n)
        for item, keys in sp.items():
            print('   %-22s %s' % (item, ' '.join('%s=%s' % (k, v) for k, v in keys.items())))
        if do_write:
            write(n, sp)
            print('   written')


if __name__ == '__main__':
    main(sys.argv[1:])
