# Getting closer to the PC original — analysis, no changes made

The port's truth is the mobile decompile, and every runtime line cites it.
"Closer to PC" therefore cannot mean editing that runtime: it means an
explicit, switchable overlay — data patches plus a handful of rule switches —
whose every deviation cites a PC source the way the parity code cites
`Assembly-CSharp`. Without the PC data files the PC side is known only from
the 100 % guides and videos (see `docs/PC_VS_MOBILE.md`), so each item below
carries a confidence.

## 1. Five axes, three worth pursuing

| axis | what differs | pursue? |
|---|---|---|
| rules | S2 rating (+10 only for EXACTLY one overflow), no lives | yes — two switches |
| reachability | 114 (no whistle), 211/214 (colliders), 108 (one-off brushing), 206 (double overflow) | yes — data overlays, one small hook |
| routines / timing | laps re-authored by Nordi as ActionManager lists — the PC order everywhere, and without tricks the PC speed (±15 % on 21 of 26, §2.7) | no — measured equal |
| content / UX | dexterity mini-games, IAP gates, tap controls | yes for dexterity (a bypass), no for the rest |
| presentation | re-rendered sprites, cocos menus, HUD | no — assets, not behaviour |

## 2. Item by item

### 2.1 Level114 — the dog whistle (confidence: high on mechanism, medium on timing)

*Corrected 2026-10-11.* The mobile has the whistle: the study's DeskDrawer
gives IT_Dogwhistle with the gunpowder (its DirectUse `Whistle`, WakeAlerter
— Item.OnIconPressed, Item.cs:2176-2199), as the PC's wor/ark holds
`dogwhistle` and `gunpowder` (level_hunter's objects.xml); the hall's chest
(anc/ark) holds the marbles and the shoe polish. The overlay's whistle in the
hall's chest below is gone, and under the profile the icon press is Woody's
`dogwhistle` action (`World._pc_whistle`, runtime/README.md).

PC (guide): "wait for the neighbour to get vinyl, use dog whistle, use rusty
nail with record player, use gunpowder with tobacco tin, go back to the
kitchen". The whistle is an inventory item used from the kitchen; the dog
barks; the neighbour leaves the living room to check the dog and comes back.

Mobile: no whistle. The Dog is an `Alerter` in Zone06 that fires only with
Woody in its zone (Alerter.cs:81-84). The call chain it would need exists
already: `Alerter.WakeUp()` → `CoRoutineRottweilerHearAlerter` →
`Rottweiler.HearAlerter(alerter, triggeredByWoody)` → `StartSurpriseActionFar`
(he walks to the dog, Zone06, and returns to the interrupted action). In the
port: `AlerterFSM.wake_up` (world.py:1821) and `Routine.hear_alerter`
(world.py:4279).

Smallest PC-like change:

- overlay: a SearchItem "DogWhistle" (say in the hall's chest of drawers,
  where the PC keeps it) yielding an inventory type IT_Whistle;
- hook: an inventory use with no target ("use the whistle") that calls the
  Dog's `wake_up()` with `triggered_by_woody = False`, whatever zone Woody
  is in — about 40 lines in the port, behind the profile flag;
- nothing else: the graph already allows Zone03 ↔ Zone02, and the primed
  Gramaphone/Pipe accept Woody as soon as he is out (Item.cs:1520 is about
  `Primed`, not about his presence).

Expected result: 9 of 9 and 100 (57 points + 9 × 3 = 84 … with the two
tens 77 + 27 = 104 → capped). Risk: the length of his dog visit (the
SurpriseActionFar walk Zone02→Zone06→Zone02 ≈ 12-15 s in the port's
geometry) must cover the walk from the kitchen door to the Pipe (x −3.16)
and the Gramaphone (x 0.86) and back — the PC video is the reference for
how tight that was on PC.

### 2.2 Level108 — brushing (confidence: high — MEASURED, see docs/PC_LAPS.md)

Measured on the PC video: the neighbour brushes his teeth ONCE at the
start (5-23 s) and never again in the routine; the toothbrush comes back
only as the rinse after the soil coffee. That is exactly the mobile data
(`RemoveFromRoutineAfterFirstUse` on the ToothBrush, the CoffeeMaker's
RushToToilet with the ToothBrush as his ToiletAction). Nothing to change
here; the earlier claim that "PC brushes every lap" was a misread of the
frame sheets (Woody in the bathroom, not the neighbour).

### 2.3 Level211 rod, Level214 wheel — colliders (confidence: high)

PC: both tricks are ordinary clicks. Mobile: the FishingRod's box lies inside
the door's (x −5.27..−4.42, y 1.91..2.25 within −5.86..−4.06, 1.67..2.93)
and the door is nearer the camera, so the raycast — and the port's z-ordered
stand-in for it — answers "door"; the wheel is the same defect in a smaller
form (the App Store review: "only works if you touch its top").

Two ways, choose the overlay:

- overlay: shrink the door's collider (or lift the rod's z) in
  `levels/pc/Level211.overlay.json` — data only, touches one level;
- code: "a TrickItem beats a Door on overlap" in the hit-test — one rule for
  every level, but it changes what the parity runtime answers on the
  mobile's own bugs, so it must stay behind the profile.

Expected: 211 → 8 of 8, 90 (+10 with the overflow rule below).

### 2.4 Season 2 rating — "fill the gauge" (confidence: high — measured)

PC: points — read off all thirteen end screens as 1000 a coin, 3000
once for any collapse, 5000 for the trophy and ⌊500000 / seconds played⌋
for the clock (docs/PC_VS_MOBILE.md, "The rating rules"; E10's 8000 +
3000 + 5000 + 1398 = 17398); GameLogic.dll's own sum (fcn.10040226,
docs/PC_ROUTINES.md) is 1000 × (coins + lives left) + 5000 when the
gauge overflowed + 6 000 000 / the level's ticks (12 a second — the
500 000 / seconds) — Badinfos' three untouched lives were the "3000 for
a collapse", the overflow the "5000 trophy" (the HUD statue lights with
the last coin, but the points follow the flag). The gauge may fill more
than once — Badinfos' 100 % run fills it twice in 210 and 214 — and the
5000 is paid once. It decays by leveldata's `time`, 30, every 1/12 s
(0.36 %/s; the mobile's 0.37 rounds it); only the "exactly one" is the
remake's.

Switch: `ticks >= 1`. Effect: Level206's two overflows stop costing the
bonus (100), and the arm-the-earliest-last constraint relaxes to "overflow
at all" — 202/205/208/210 still need the meter to cross once, which their
spread does not give (peaks 68-97), so they stay at 90 unless the overlay
also tightens the arming (it should not: that is the runner, not the game).

### 2.5 Lives (confidence: high — checked on video)

PC "On Vacation" gives three attempts (4PDA, 2017); PC Season 1 has none,
like the mobile. What a catch does on PC, read off a let's play of the
PC game (youtube awWiuFm9llc, 5:03-5:10 and 6:05, the counter x3 → x2 →
x1 found with tools/pcref/lives2.py): the neighbour beats Woody for ~4 s,
Woody reappears in the level's start area with his inventory, the anger
gauge and the tricks stay as they were, the neighbour walks back into his
routine and the clock never stops. The profile's `_respawn` did that
with the entrance location; since 2026-09-25 it is the catch fiber's
(docs/PC_VERIFICATION.md "the catch", "the respawn timer", "lives out"):
the room GameLogic picks (fcn.10005f58: rooms with more than one door
pair, a Woody hideout first, none with the neighbour or the Mother out of
their hideouts, the first by name among equals — the video's beach left
room, not his start in the shop), Woody on the middle of its floor after
the landing's 39 ticks — the PC's fall and landing, from the remaster's
unused W_Landing sheet — then 5 s in which neither catches him while he
is drawn outlined; the third catch ends the level (x3, x2, x1). The
beating is the PC's `fight` a frame a tick (3.75 s for the neighbour,
4.25 s for the Mother), where the remaster slowed the same frames to 8
and 9 a second.

### 2.6 Dexterity mini-games (confidence: high — read in GameLogic.dll 2026-09-23)

The PC has them, one a level on 201-214 (the earlier "PC has none" and the
profile's auto-solve are withdrawn): an objects.xml object flagged `game`
whose Woody action (the hairpin, the reed, the tongs, the air pump, the
brailer, the rasp, the crowbar, the beehive, the shards or a bare `use`)
carries a `time` of 240-360, beside a `failed` action (game_failed and a
behaviour: the neighbour's `run` on eleven levels, Olga's `shout` on 203 —
her shout_chinese, whose own behaviour is his `run` — `run` on 201's
invisible `aux`, none on 212 and 213); the level's
combine.xml combination that takes the object names minigame/<tool>.xml
(the field, the alarm field, the tool as the thumb, a vertical progress
bar) and a `startlevel` / `endlevel` (1..4 on 201, 1..5 on 202-205, 1..6 on
206, 2..6 on 207-210, 2..7 on 211 and 214, 3..7 on 212-213). GameLogic's
DoAction step (fcn.10001b2c) advances the action's elapsed count by the
game's rate instead of 1 and hands the game the progress (elapsed x 100 /
time, fcn.100507dd, latching at 10). The game object (vtable 0x100b1a7c,
constructor fcn.100507f4, fcn.100508a1 once a level tick with the mouse,
from 0x1004482b) measures the thumb — the mouse itself — from the field's
middle in 1/10 px, each axis held in -1000..1000 and the pair to a radius of
1000; over its first three ticks it moves the mouse back onto the middle
with the rate left at 0, after them it rates the distance — 4 under 200, 3
under 400, 2 under 600, 1 under 800, beyond it 0 or, once latched,
-(progress x 4 / 10) in -40..-4 — and pushes the mouse by three sinusoids,
amplitudes 20, 10 and 5 times a factor that grows from startlevel to
endlevel with min(progress, 90) / 90, 0.0648 / -0.1461 / 0.3696 rad a tick,
the y a quarter turn ahead, each phase started at rand(8) quarter turns;
the level tick moves the mouse by the push and shows the alarm field while
the rate is negative. The levels reach the game through the object: the
level parser's setter fcn.100452d7 (0x10048b74) stores the object message's
game and the two levels at +0x10/+0x28/+0x2c, and the use_object step
(fcn.10004353) hands them to fcn.10041735 as doubles, which the constructor
keeps at +0x40/+0x48. The count reaching `time` is the object's action (the
use step's progress == 100 at 0x10004c68), below 0 the `failed` one. Held
in the middle the game lasts 3 + time/4 ticks: 5.25 s (210's brailer), 5.9 s
(201, 205, 206, 209), 7.75 s (the 360s); a player who holds still loses it
(the push walks the thumb out, the latched rate turns negative). The `run`
behaviour (GameLogic's registry fcn.1003ef32 maps the UTF-16 `run` at
0x100b21c4 to 0x1003e278; its step 0x1003dec1, vtable 0x100b0f7c) plays the
alarm sound, runs the actor to the object (the running GoTo fcn.100080e1)
and starts `search` there.

The profile plays it on the PC's field with the PC's rules
(PCMinigameTicks, PCMinigameLevels — tools/pcref/pc_minigames.py;
pcprofile.s2_game_rate / s2_game_push; DexterityState._pc_tick): the thumb
follows the mouse one to one with no remaster drift or margins, the first
three ticks centre it, the push and the alarm field are the PC's, the
drawn thumb is the state message's pair (below); a lost game sends
the neighbour onto the object at a run where the `failed` behaviour
reaches him (the mobile's surprise, Routine.pc_run_next — thirteen level
ticks after the loss, the `failed` job's end and the offer,
DexterityState.pc_offer_tick; "The lost game's run" below) and nobody on
201, 212 and 213 (PCMinigameFailed; 201's toolbox loses like the rest, the
mobile's DexterityCannotLose aside). 214's game is the
hatch's shards round (bottomright/hatch_closed, the phase his first fall
leaves: the mobile Hatch's Dexterity set by HatchFixBehavior). The harness
steers the thumb half the way back a frame and counts the game's length
into its gate (use_time): 212's plate now goes before the whip, its take
straight after the game (v2), and 208's rat during his lap-2 shoe
(tests/plans/pc/s2). The order within a level tick is the PC's
(2026-09-23): the DoAction step is Woody's job — the use_object step
makes it (fcn.10002cd5, the action step's vtable 0x100aa19c, its run
0x100020c0 in slot 2) and pushes it on his list with a first run
(fcn.10049246, [actor+0x18]), which only sets it up (state 0 -> 1) — and
his tick runs it (fcn.100492a8, from the actors' pass fcn.10044234 the level update 0x100442b3 calls at 0x100445f8), while
the game's update (fcn.100508a1) comes later in the same level update, at
0x1004482b; the game itself is made in that job pass (fcn.10041735,
[level+0xc]), so its first update is at the end of its first tick. A
tick so adds the rate the last update left, and the update after it rates
the thumb anew (DexterityState._pc_tick / _pc_update: the first update at
the game's start). A game's length is unchanged by it (a thumb in the
middle: 3 + time/4 ticks) — the rate is the thumb's of one tick earlier;
the fourteen Season 2 runs are byte-identical under it. 203's lost game
plays Olga's shout first since 2026-09-24: her `shout` action is
shout_chinese (69 frames, 5.75 s) then eat_chinese (cn_c2's olga record),
and its own behaviour, his `run`, is posted as its job ends — the port's
Olga plays her Shout clip paced to the 69 frames and goes back to her
EatChinese (PCMinigameFailedClip, DexterityState._pc_failed_clip), his
run offered 71 ticks after her shout begins (its job's 70, the Loader's
time 68 + 2, and the offer's tick); 201's reaches the tutorial's director
("201's tutorial"). The field is GFXEngine.dll's since 2026-09-24 (read that day). Its middle
is Woody's `minigame` hotspot, `<hotspot name="minigame" offset="0/-150"/>`
in generic/objects.xml: the use_object step (fcn.10041735) reads it as the
actor's +0x2c/+0x30 plus the offset (fcn.10049e01) into the game's middle
(the constructor's +0xc/+0x10, from which fcn.100508a1 measures the mouse)
and into the create message (vtable 0x100b1444, slot 79 of the GFX
visitor 0x10042100: the object's name at +4, the minigame file at +8, the
point at +0xc/+0x10); GFXEngine's handler 0x1000aa80 makes the field round
it (fcn.10004b00 -> fcn.10004540 -> fcn.1000fb30: +0x24/+0x28, the
progress bar from createProgressBar), scrolls the camera to put it at
(400, 256), the middle of the 800 x 512 scene, held within the level
(0x1000ab08-0x1000ab7e), and puts the mouse there (0x1000ab81-0x1000abb8).
The draw (fcn.1000fcf0, from the scene's render while it holds one) puts
the field — the alarm field while the message's alarm byte is up — with its
corner at the middle less half its size, the progress bar from that corner,
the icon centred in the field and the thumb at the corner plus the thumb
setter's offset (fcn.1000fa00): (x + 1000) x (field - thumb) / 2000 on
each axis, x and y the pair of the state message (vtable 0x100b1450, slot
78: the game's +4/+8 at 0x10044864-0x1004486f — each axis held, past the
first three ticks the pair to the radius — the progress at +0xc, rate < 0
at +0x11, sent before the push), so the thumb's edge meets the field's at
the radius, a picture at the level tick's rate rather than the mouse; each
texture keeps its own size (fcn.1000ff70 / fcn.10010000 / fcn.10010090 /
fcn.10010120). Badinfos' E04 (759 s, the toy dispenser) shows the middle
at (640, 305) of the 1280 x 720 stretch — (400, 254) PC px — with Woody's
shoes 150-154 px below it, E01 (176 s, the toolbox) the same (400, 254).
The profile carries it (hud._draw_pc_game, World.dexterity_focus,
pcprofile.S2_GAME_HOTSPOT / s2_game_thumb / s2_thumb_corner): the middle
150 level px above Woody's point, the camera held on it, the field, the
alarm field, the icon and the thumb at their textures' sizes in level px
(PX_PER_UNIT, in which the game measures the mouse as well — where the
port's screen fraction of an 800 x 600 screen had stood in), the thumb
from the pair. The textures are the remaster's by name and size: the PC
data copy holds no images, and textures/s2 carries minigame/<tool>.xml's
gui/game names — field, field_alarm, <tool>_cursor, <tool>_white, 211's
hornhautraspel the remaster's rasp — at 138 x 138 and 75 x 57, the
field's disk 86 px wide as on the videos. The progress bar (every
minigame/<tool>.xml: vertical="true", front="gui/ingame/
minigame_progress_front.tga", offset="28/28"), drawn from the field's
corner (fcn.1000fcf0, slot 9 of the game's +4), is the field's disk
inside its ring: the ring of the 138 px field lies at 26-27 and 110-111,
so the front's 82 px are the disk's own; the PC data copy holds no
images and the remaster's full field carries that disk at those px — the
port draws its rows from the bottom up to the progress, 28 px in
(pcprofile.S2_GAME_BAR, Hud._draw_pc_game_bar; the videos fill the disk
from below up to the ring; since 2026-09-25 — the remaster's whole
138 px fill stood in before). The rows are GFXEngine's progress widget's
(vtable 0x100422b8, made by fcn.100103f0 into the game's +4 with its
maximum 100): its draw (slot 9, 0x10010e90) fills the vertical bar from
the bottom by value x height / maximum in unsigned integers
(0x10010f13-0x10010f1e), the port the same since 2026-09-26. Woody plays
the game where the use put him — the object's `woody` hotspot, its
level.xml position plus the offset — which lies off the room's floor line
on thirteen levels: 24 px above it at 204's dispenser (whose `use` hides
him, actoranim `inv`, and draws him in the object's play_toyomat), 84 at
214's hatch, 92 below it at 211's boat, level with it only at 209's coal
(PCMinigameLift, tools/pcref/pc_minigames.py). The middle is 150 px above
that place. The port keeps Woody's point on its walking line or the
remaster's use height and draws him from it by the clip's offset
(204's GetToyMachineDexterity raised 37 px), so the middle is taken from
the walking line plus the lift (2026-09-24, later): the field of 204 shows
150 px above the drawn shoes as on the video, 127 px while it stood on his
point. The moment of his run is the PC's (below, "the lost game's
run").

The lost game's run (read 2026-09-24, corrected 2026-09-25). The game's
DoActions job ends on the tick after its count drops below 0 (fcn.10001b2c
returns done at once, the job's state 2 a tick later); the use_object step
behind it (fcn.10004526) then reads the game's result (fcn.100507f0 not
100) and pushes the object's `failed` job in front of itself
(fcn.10002cd5 and fcn.10049216, whose insert is the queue's front,
0x100082fe; 0x10004d51-0x10004d69), returning 0, so the job's first
update is on the tick after. The job posts the action's behaviour as it
ends (state 2, fcn.1004000a at 0x10002708): Woody's game_failed is 9
frames, the Loader's time 8 (time="auto": the longer of the actor's and
the object's oneshot animation less one — 205's duck cage `ms`, a
179-frame loop, counts for nothing), the job's end 10 ticks after its
first update (PCMinigameFailedTicks, tools/pcref/pc_minigames.py). The
level update's walker (fcn.1003fc90 at 0x100445f1, before the actors'
pass at 0x100445f8) makes the behaviour by name on the next tick
(fcn.1003e769 over the registry) and offers it to the actor
(fcn.1004b27f -> fcn.1004abcf), again every tick until it is taken — the
offer thirteen ticks after the loss. His jobs vote front to back through
slot 5 — 1 passes (the walk and action steps, 0x10034d8e), 0 takes it (a
runner under them: the classes with the never-finishing update
0x10013f16 / 0x1002f45d vote 0x10013f1b) — and a passing job whose +4
byte is 0 refuses the offer. A taker aborts the jobs in front of it
through their slot 3 and hands the behaviour over (slot 4, which runs its
update: `run` pushes the running GoTo). The level scripts make the
neighbour's walks with +4 = 1 (fcn.1000e3e0 -> fcn.10007a10 -> the GoTo
job, vtable 0x100ab3d8, whose base constructor stores the flag at
0x10007350) and his actions with 0 (the builder fcn.1000efcd pushes 0,
and 229 of fcn.10002cd5's 287 call sites push two zeros, 203 of them a
zeroed ebx; the use_object job, whose base constructor sets 1 at
0x100042a1, is Woody's use); the co-actor's `fight` is made with 0 as
well (fcn.1000eb19). So the run cuts a walk on the offer and waits out an
action, taken as his next walk begins. The profile carries the ticks
(DexterityState.pc_offer_tick): the offer thirteen level ticks after the
loss and every tick after it until he walks, 203's Olga shouting on that
tick (her eat_chinese is her actions' next animation, no job; her
handler's update pushes the shout, whose job starts in that tick's pass)
and his run offered 71 ticks later, 201's `aux` latched on the offer. On
the twelve levels whose lost game sends him (the plans run with
NFH_DEX_LOSE) his run starts about a second after the mobile moment — the
reading of 2026-09-24 had the behaviour posted at the job's start
(fcn.100018a6, which carries a text, "Behaviours are posted as the action
ends") and the offer a tick after the loss.

### 2.7 Routines and timings (confidence: high — MEASURED, docs/PC_LAPS.md)

Measured for all 28 episodes from the PC videos' HUD bubble: the ORDER of
the neighbour's activities is the PC's in every episode. The periods were
first compared against the port's plan runs, which read "mobile slower by
20-80 % on nine levels" — wrong: those laps carried the tricks' angry
sequences (a 41 s "shotgun aim" in 114 was ElectricShock + AngryHard +
FixMid; the aim itself is 3 s of animation). Measured again on idle runs
(`tools/pcref/laps_natural.py`: the harness with a wait-only plan, nothing
armed) the natural laps are the PC's within ±15 % on 21 of 26 comparable
levels (docs/PC_LAPS.md, "Natural laps"). What differs is not speed but
single scripted scenes: 210's deck chair (54 s against 25 — he sits until
the Mother's call, her cycle sets it), 101's sofa (+6 s), 108's walks
between the coffee and the deck chair, 205's Olga-mat scene (the PC has no
mat); and 106/111/113/213 run 12-19 % FASTER on mobile. No duration overlay
is warranted; 210's chair is tied to the Mother's cycle that the profile's
100 plan is timed against.

### 2.8 Not worth it

Art, menus, HUD, tap controls (the port is already mouse-driven), IAP gates
(the port has none), Olga/Mother as catchers (the PC NFH2 mum catches too —
"avoid mum or else you will get beaten").

## 3. Shape of a PC profile in the port

- `--profile pc` (the default since 2026-09-09; `--profile mobile` is the
  mobile-parity runtime, untouched).
- `levels/pc/<Level>.overlay.json`: JSON merge patches applied after the
  mobile load — flags (108), collider rects (211/214), added objects (114's
  whistle). Each entry carries a `"source"` string (guide URL / video
  timestamp), the PC analogue of the runtime's `// cs:` citations.
- `Game.rules`: `overflow_bonus = 'exactly_one' | 'at_least_one'`,
  `dexterity = 'minigame' | 'auto'`, `lives = 0 | 3` (the sketch; the
  dexterity became the PC's own game, §2.6).
- The whistle hook is the only new mechanism; it lives in the profile
  branch and is inert in `mobile`.
- `tests/plans/pc/`: the plans that differ (114 with the whistle, 211 with
  the rod, 206 unchanged but expected 100); the summary table gains a
  profile column. The bench stays mobile-only: the emulator cannot validate
  PC claims.

## 4. Validation

1. Plans: the same harness, `--profile pc`; expected: 114 → 9/9 100,
   211 → 8/8 100, 206 → 100, 108 unchanged, everything else identical to
   the mobile profile (a regression that must hold — the profile must not
   move a single mobile number).
2. PC references: for 114 and 211 the Badinfos / Steam-guide videos give the
   sequence; if frame timing matters (the whistle window), the storyboard
   frames are too coarse (10 s) — a full download needs YouTube cookies
   from a logged-in browser (this machine's IP is bot-checked without them).
3. If the PC data ever arrives: diff its routines against
   `levels/*.json` ActionManager lists and turn §2.7 into overlays too.

## 5. Order of work

| item | gains | effort | risk to parity | needs PC data |
|---|---|---|---|---|
| S2 overflow rule `>= 1` | 206 → 100 | trivial | none (switch) | no |
| 211 / 214 collider overlays | 211 → 100 | small | none (profile data) | no |
| 114 whistle | 114 → 100 | small-medium (one hook) | low (profile-only code) | timing only |
| dexterity auto | fidelity | trivial | none | no |
| 108 brushing flag | fidelity | trivial | none | no |
| lives | fidelity | medium | low | video |
| PC laps | none — measured equal without tricks (§2.7) | done | — | had |

With the first three, every level the mobile machinery blocks reaches 100
under the profile; the levels that then sat at 90 (202/205/208/210) were
the runner's arming pace against the neighbour's lap — the same problem as
on PC, not a fidelity question — and each yielded to an arming order (§7).

## 6. PC references on disk

`~/nfh-bench/pcref/` (outside /tmp, survives the nightly reboot; index in
its README.txt): Badinfos' two full 100 % runs (PC episodes 1-14 and
On Vacation 1-14, 360p) and TheMusician05's episodes 1-6 / 7-10 (the
latter 720p). Fetched with `yt-dlp -4`: pcnew's IPv6 route exits through
BlueVPS (Madrid) and gets YouTube's bot check, the IPv4 route does not —
no cookies needed.

Reading them: `ffmpeg -ss <s> -t 60 -i x.mp4 -vf "fps=1/2,scale=384:-1,
tile=5x6" -frames:v 1 t.png` gives a minute per sheet; the PC HUD clock
(top right, counting down from the episode's 7:00) is the time base, and
the episode title card marks the start (A Sunny Morning: 5:08 into
pc_ep7-10_tm05.mp4).

The frame-sheet reading of A Sunny Morning that first stood here
("a bathroom visit every lap") was wrong — it counted Woody. The
measurement that holds is the HUD bubble method of `tools/pcref/` and
its results in `docs/PC_LAPS.md`: 108's PC lap is 95-97 s, the mobile's
95, the order identical, the toothbrush once at the start on both.

## 7. Implemented (2026-09-06): `NFH_PROFILE=pc`, the default since 2026-09-09

- Switch: the profile is the default — `runtime/pcprofile.is_pc()` is true
  unless `NFH_PROFILE=mobile`; `python3 runtime/app.py --profile=mobile …`
  for the game and `tests/run_tricks.py … --profile=mobile` for the harness
  select the mobile-parity runtime (both set `NFH_PROFILE`; pcprofile reads
  it live). Every mobile-profile number in `tools/livediff/README.md` is
  unchanged under it (the full 54-plan regression, `--all --profile=mobile`).
- Overlays: `levels/pc/<Level>.overlay.json`, applied to the raw objects
  after the mobile load (`scene.Level.__init__`), each with a `source`.
  Ops: `set` fields, `append` list fields, `anim`/`anim_set` on a
  controller's animation, `actions` to rebuild an ActionManager's list by
  item names (addressed by `owner`). Shipped: Level113 (the electric trap
  lifted to the depth it has in L111/L114, so the click ray reaches it),
  Level114 (until 2026-10-11 a dog whistle added to the hall's chest of
  drawers — the whistle is the mobile's own, the study's DeskDrawer, §2.1;
  since 2026-09-17 the pipe's tin without the remaster's priming and the
  phonograph unlocked for good by the neighbour's first `open`, as
  level_hunter's objects.xml has them — the catch-on-sight rule leaves no
  window for a trick that needs him in the room), and every
  Season 2 level's PC trick amounts off the gauge of Badinfos' run
  (`tools/pcref/amounts.py`: the jump per second labelled with the bubble's
  activity, scaled to the full bar; a jump on the full bar keeps the
  mobile value where that is higher, a shared jump is split in the mobile
  proportions, an unmeasured coin keeps the mobile value). The amounts sit
  near the mobile's — the common coin is 25 against the mobile's 20, the
  big ones 38-51 against 30-45 — and all fourteen plans still rate 100
  (205 re-timed: the chef is one 51, not the mobile's chef + eels).
- Rules (`world.py`, all behind `pcprofile.is_pc()`): the PC scores
  themselves (`GameState.calculate_score`): Season 1's viewer rating =
  the tricks' TrickScores + 3 per angry tick (the HUD shows it live
  beside the tick counter), Season 2's COLLAPSE! board = 1000 a coin +
  3000 for a collapse + 5000 for every coin + ⌊500000 / seconds⌋ (the
  score screen lists the rows; the harness prints `PC N pts` and keeps
  `pc_points`/`pc_lines` in rating.json) — measured in §2.4 and
  docs/PC_VS_MOBILE.md; the HUD statue lights with the last coin, not at
  the overflow; the Season 2 HUD shows the PC's clock — the seconds
  played, counting up, in the TimeRect the mobile data carries but its
  DrawTime never uses on NFH2; the Season 2 bonus for ANY overflow, three lives on Season 2
  levels (`_catch` → `_respawn`: the beating plays, Woody reappears at the
  level entrance — since 2026-09-25 in the room of the catch fiber's case 4,
  §2.5 —, the neighbour resumes his routine), no dexterity
  mini-games (`_dexterity_gate` runs WinDexterity's side effects on the
  first click), `World.blow_whistle()` — the whistle's icon pressed (the
  W key in the viewer, the `whistle` plan leg), under the profile Woody's
  `dogwhistle` action (§2.1; the icon is the PC's own, cropped from the
  video).
- Verified against the binaries (2026-09-16, `docs/PC_VERIFICATION.md`,
  rule by rule with the addresses): the Season 1 level-end state machine
  (fcn.00436bb0 — success at a rating of 100 or every trick, time's up
  by minquota, a catch with the quota reached still a success), the
  result captions of the game-over dialog (GFXEngine 0x1000e0f9: BRILLIANT!
  from a rating of 90, SUCCESS!, TIME'S UP!, FAILED! — `pcprofile.s1_result`
  under the profile, and the map's perfect episode at 90 — `s1_perfect`;
  the Season 2 board's caption from GUIEngine 0x10001536: FAILURE,
  COLLAPSE! on an overflow, GOOD JOB! with every coin, SUCCESS! —
  `s2_result`),
  the catch's per-tick rule and cutscene, the Season 2 completion check
  (fcn.10041086: every reachable trick, or coins ≥ mincoins on the
  menu's exit), the catch fiber with its respawn 900 px above the middle
  of the room fcn.10005f58 picks (§2.5), and the data (time limits, minquota, reachable/mincoins, trick
  values, angrytime) — the open items are listed there.
- The walk, the doors and the sight (2026-09-17, from the binaries and
  the data — docs/PC_VERIFICATION.md "the walking speed", "door
  transit", "a busy neighbour"): every pawn moves at its PC speed record
  (`pcprofile.walk_speed`: the neighbour, the Mother and Olga 8 px a tick
  along the floor, Woody 17, sneaking 5 — 12 ticks a second at the
  scene's 96 px a unit, whatever the direction of a walk to an item, the
  mobile scene's depth offsets being the remaster's; a door approach —
  the DOOR_CLIMB / DESCEND states, the PC's ~50 px up to a back door —
  at the room's vertical record, 3/6/2, Season 2's stairs at 5/6), the
  pawns' door clips run a frame a tick (`clip_fps`, 12 a
  second), and the neighbour sees Woody in his room whatever he is doing
  except from inside a `neighbor_hideout` (`sees_while_busy`: 109's bed,
  where a walking Woody's noise 1 wakes him and a sneaking one's 0 does
  not; since 2026-09-25 the wake is the pig class's: he leaves the bed —
  BedOut at the `leave`'s 16 ticks (2026-09-26) — skips the alarm clock
  and catches from the room after) — no IgnoreWoodyWhenUse, IsSleeping or blocking-animation windows
  (Season 1; Season 2 kept the mobile's windows until GameLogic's watch
  predicate was read — since carried: pcprofile.s2_sight, fcn.1003f573's
  room and flag-4 rule, docs/PC_VERIFICATION.md "the catch"). The harness's dodging reads the same paces (`_speed`, `woody_speed`,
  `door_time`, and `_door_climb` — the ~0.65 u climb to a back door, one
  axis a tick: 1.7 s for the neighbour, 0.9 for a walking Woody, 2.6
  sneaking; a catcher is in the far room once the Leave/Enter pair has
  played at once after his climb, the descent happens inside it) and the
  same windows
  (`_asleep_safe`, `_ignoring_safe`); `NFH_PC_RULES=walk,doors,sight`
  keeps a subset for bisecting a plan.
- The door pass (2026-09-17, `pcprofile.door_ticks` / `door_warp_early`,
  docs/PC_VERIFICATION.md "door transit"): the near door's `enter` and the
  far door's `leave`, each `time` ticks long — the neighbour 19 + 19 by a
  side door and 11 + 22 by a back door, Woody 15 + 23 / 18 + 24 / 9 + 25 —
  so the mobile strips play at the rate that lasts those ticks; and the
  door step places the pawn at the far door, zone and all, as the pass
  starts, where the PC's room pointer changes (the mobile warps at the
  clip's end). The two ran one after the other through every door from
  that day's reading of E10 until 2026-09-26, when game.exe's door step
  was read to its ACTION (one step of two entries, started together, the
  longer timing it — docs/PC_VERIFICATION.md "door transit") and E14's
  frames confirmed it: they run together (`pcprofile.doors_concurrent`), a
  walk-up door's too, the pass as long as the far door's `leave`. Season
  2's doors are not `<door>` objects and keep the mobile's pass at a frame
  a tick. Since 2026-09-27 a door whose own records differ from its type's
  paces its strip to them (`PCDoorTicks`, tools/pcref/pc_walks_s1.py):
  the front door's pair for Woody on twelve levels — anc/fro's `enter` 18
  where a right door has 15, fro/anc's `leave` 23 (101-106, 109) or 25
  (108, 110, 111, 113, 114) where a left door has 24 — so his way out
  lasts 25 or 27 ticks (26 on 107 and 112, the type's); his way in is the
  type's everywhere.
- The instant steps, the fire step and the walk's boundaries (2026-09-27,
  docs/PC_VERIFICATION.md "the instant steps and the fire step"): a Season 1
  list's own first update, its message steps and StopMsgs take a tick each
  — a case pushes its list with the run-now flag 0 and the list pushes one
  element a call — and the fire is a step of its own: it scores on its
  first update and pushes a list of the step's own clip, the `shout` icon,
  the shout and a StopMsg (flag 2 drops the icon and the shout, flag 1 the
  StopMsg), so the shout starts three ticks after the fire and the stand
  goes on four ticks after the shout's end; a reaction handler's list (the
  looks, the slips, the trap) starts two ticks after its trigger with a
  StopMsg and ends with a message step after the repair or the removal.
  The walk's segments share their boundary ticks the other way: the
  mover, the walk job and the GOTO are all done in the tick of the last
  move, and a door's pass (or the walk job's own LEAVE of an occupied
  object) starts in the last move's tick before it — the port and the lap
  model had counted a tick more a walk and one more a door. The port
  counted the ACTION steps alone; now World.play_angry stands the fire's
  ticks (`_s1_fire_stands`, PCStopSkip, PCFireLead where the early fire's
  paced span carries them), the surprise stands the handler's (PCReactLead,
  PCReactTail), tools/pcref/lap_model.py and trick_branches.py count the
  instants into the stations' PCUseSeconds and the tricked stands, the
  walk legs and pc1_goto_ticks share the boundaries, and the profile's
  waits and paced clips end on the frame their whole ticks are reached
  (pcprofile.TIMER_EPS: k/12 s counted down in 1/60 s steps had cost a
  frame more on 50 of the first 60 k). Two more reads of the same pass: a
  ReuseAfterFix station's redo stands for the case's own actions after the
  repair (PCRedoSeconds: 110's table re-enters and eats — its `give` comes
  before the chair's case — and 108's brush brushes and puts the brush
  back), and a floor trick lies where Woody lays it (game.exe creates
  toi/groundsoap and its kin at his position): under the profile the floor
  click's point is the trick's (Item.pc_drop_x / pc_drop_dx; the harness
  lays at the mobile's spot unless a leg says `x=`). With the walks a tick
  shorter, a walk could reach its target without a frame inside the notice
  distance: under the profile the arrival's frame notices too (game.exe
  tests its nearobj triggers every tick wherever he stands; 102's rush had
  sat down on the stuffed toilet unnoticed). Against Badinfos'
  thermometers the order-comparable chain pairs had run 0.40 s short of the
  PC's on average (n = 45); with all of it they average −0.03 s, their
  mean distance 0.38 s against 0.52 (runs/fin_s1).
- The stations' durations (2026-09-17, `tools/pcref/pc_durations.py`):
  every Season 1 overlay carries `PCUseSeconds` per routine item — the
  PC station's DoActions at 12 ticks a second, from the lap model's
  tokens of the level class, one value per visit — and the neighbour's
  use plays the mobile clips at the pace that lasts it
  (`RoutineAction._pc_use_seconds`, `AnimPlayer.time_scale`), or holds a
  walk-by stand for it where the remaster only passes (the shout at
  105's window, 112's yoga). 111's machines are split by the case's
  actions (2026-09-23), and since 2026-09-25 every routine item has its
  PC seconds: 104's shaving chain (the basin's two takes, shave,
  grease_hair, two gives) and the pie's second visit (the neighbour's own
  `eat` after the cream), 106's two-lap cycle (the tub's fill, the bath —
  the shower's `enter` — and the towel), 107's drawing, 113's Ladder (the
  climb) and LadderDrill (drill, touch, climb_down), 114's Hat (take and
  takehat; putbackhat and give) and MedalBox (wearmedals), 112's mixer by
  its two actions (mix, drink) — docs/PC_VERIFICATION.md.
- The plans under the door rule (2026-09-17, tests/plans/pc): the catch
  reads the room pointer, door clips included, so a Woody still in his near
  clip is caught by a neighbour who is (or wakes) in that room, and a walk
  THROUGH a room he sits in is a catch — 106's pudding is armed from the
  living room once his lap-3 pour is over (2026-09-22: the PC's own order,
  94); 110's bedroom banana is dropped from the bed hideout while he fights
  the fire (the same day, 97); 111's airer, primed by his own balcony use
  and un-primed by the next, is dropped and its errands split over his
  descents (70). Every other Season 1 level
  is re-timed to runs/idlepc4's laps and won: 101/102/107 100, 103/104/105
  97, 114 94 and, after the chain pass below, 113 96, 108/109/112 94. The 100 on a Season 1 level is the
  score plus 3 per trick that lands while he is still angry
  (World.calculate_score under the profile; the run's rating.json lists
  every payment with its hot/cold mark): a trick's window is the level's
  angrytime plus the 60 ticks of hold (18-28 s) and his own tantrum after
  each trick stretches the lap by ~10 s, so the chains are set by the
  stations' order — 102 chains its six once the television is armed on the
  loo trip; 103, 104 and 105 keep one cold trick by a second or two (the
  kitchen three a lap after the mailbox rush, the dirty microwave 26 s after
  the cream at the eat, the phone answered 23 s after the loo); 114 chains
  six of its eight once the pipe and the gramophone are armed on his first
  basement trip (97 — the cup's tin 52 s after the horn and the pipe 43 s
  after the tin stay cold); 112 spreads ten tricks over a lap of 143 s (94).
  The chain pass of 2026-09-17 (runs/chain1, the pay logs; a window is the
  60-tick hold plus the trick's own angrytime where tricks.xml gives one —
  the marbles 27-29 s, the skates 30, a banana 26-30 — else the level's):
  108 — the pins, the lotion at his re-sit 10 s later (a tick), the banana
  on the bedroom floor as he leaves the balcony 20.0 s after the lotion (the
  level's 20: cold by no margin at all), the plant 23 s after the slip
  inside the banana's 30 (a tick); the coffee's brush rush is 24 s, and a
  banana laid on the rush's hall path slips him 6 s after the coffee but
  its tantrum pushes the brushing 32 s past the slip (runs/chain2), so
  the rush stays cold either way (94).
  109 — the milk's blast at the pig, the banana in the living room 27.7 s
  later (the milk's 25: cold), the chili's chips 14.6 s after the slip (a
  tick), the tabasco brushing 1.3 s after the cactus alarm on his third
  waking (a tick — the tabasco goes in on the third sleep, after the pins'
  jump and his second lie-down); the bed's sleep is 37 s (94). 112 — the
  fish to the yoga book 26.0 s (25: cold); the one marbles set bridges the
  skates to the chest expander (27.6 s inside the skates' 30) and cannot
  also bridge the yoga book to the trampoline (36 s): six ticks (94). 113 —
  the trap, the hall marbles 19.4 s later (the spot between the basement
  door and the kitchen door, `GroundMarbles@Zone01:2`; it pays 7 where the
  kitchen's pays 8), the sink 21.5 s after the slip, the ladder's tongs and
  the fuse at the drill 18.3 s later (three ticks); the hot valve is armed
  before his first basement trip, and the marbles' surprise then drops his
  tricked radiator (ActionManager.cs:614-619, the interrupted action of a
  GotTricked item), so it pays alone a lap later (96). The 108 and 112
  ceilings are a second of his lap each; 109's and 113's are the routine's. Season 2 (the
  mobile predicates): thirteen levels at 100 — 209 with its hot shoe used
  inside his Taj Mahal stay, where the mobile predicate is blind; 202 with
  the PC coins of cn_b1's tricks.xml (the mat 20, the shark 35 on the
  Swimming item, the rake 20 — two overlay patches had missed their
  items) and its four coins in one lap, armed from the ring's far side;
  205 with the tennis armed after his lap-2 tennis so it lands last; 207
  with the awning on his lap-3 bar visit from the beach side. 210 is won
  (v18, 2026-09-17: 8/8, no restart, 90): the pool is the Mother's, who
  sleeps 19 s and looks around 15 s in turn on her own clock — and keeps
  doing so after her last call (v14 met her looking at 310; the idle
  reading of one long sleep from 246 was wrong) — the four rooms are a
  ring (beach - pool - elephant - shop - beach) he takes one after another
  every 90 s, and each paid trick shifts him ~10 s against her clock, so
  the crossings Woody needs go through the pool on her naps: the plan waits
  for them with the harness's `whenanim Mother MotherSleepSingle` (after a
  `MotherLookLoop`, so the nap is a fresh one) instead of his room entries
  (v13's crossing on his shop entry met her looking; v17, with no early
  coin and so no tantrum, met him at the elephant before her nap — the
  crossing at 191 needs the ~10 s his basket and shop tantrums add). The
  overflow does not come: the shop takes one trick at a time (the octopus
  refused on the armed hedgehog), the basket pays 20 at his lap-2 call
  and 30 at his lap-3 call where the PC's E10 lands the 70 at once, and
  the coins fall 35-60 s apart on his tantrum-stretched laps (the gauge
  peaks at 63 in runs/chain2/s2_Level210f), so the level rates 90. The
  overlay's Elephant is 30 (dogattack_bat — in_b2/objects.xml the bat's
  attack is `bar/elefant`'s action, Fifi the actor), not the octopus's 27.
  The PC's own triple is the board's: `pool/divingboard_oil` fires three
  trick records in one `fall_empty` action (fifi_bone, fall_water,
  fall_empty — 20 each in tricks.xml, the drained pool) and two in
  `fall_water`; GameLogic.dll's accounting (fcn.1000140b, the "Season 2
  compound coins" entry below) credits each named record once. The
  profile pays that (the basket's extra 20, PCExtraCoin), and with the PC
  station stays (the entry below) his lap is the
  Mother's call cycle of ~125 s: the plan (v23) lays the pylon and the
  chair while he shops on lap 1, the oil and then the bone on her nap at
  128 while he sits on the beach, so lap 2 piles the chair (20), the
  basket's three (60), the shop's hedgehog (27) and the elephant (30) —
  the overflow at 234, 100; under the PC reactions the lap-1 arming
  alone tops the gauge, so v21's lap-2 crossings of the pool room on her
  naps (his beach stay shrank to 2 s and they met in the shop) are gone
  and the octopus goes in gated once the hedgehog has paid.
- Harness: `whistle`, `whenusing <Item>` and `whenzone <Zone>` legs (the
  neighbour's lap landmarks a plan can wait for); `unlock` on a dexterity
  search takes the item outright under the profile.
- Plans: `tests/plans/pc/` holds the ones that differ — since 2026-09-17
  the Season 1 plans re-timed to the PC paces and the catch on sight (102,
  105, 106, 107, 108, 109, 110, 113, 114, from the idle runs under the
  profile: `runs/idlepc`) and the Season 2 nine (202, 205, 206, 208, 210,
  211, 214 and the amounts' re-chains); the rest run the standard plans
  under the profile. A plan's `whenzone` fires on any visit of the zone,
  so a landmark names the wanted moment (`whenusing <station>`).

### Results under the profile (the final run, 2026-09-06)

The 2026-09-17 state, under the PC walk, doors and catch rules and the
re-timed plans: Season 1 — 101, 104, 105, 107 at 100; 102, 103, 109, 111
at 97; 112 and 114 at 94; 113 at 91; 106 at 80, 108 at 81, 110 at 78
(won, a trick or the anger chain short). Season 2 — 201, 203, 204,
206, 208, 211, 212, 213, 214 at 100; 202, 205 at 90 (all coins, no
overflow); 207, 209 at 64 (a trick each behind a window the PC rules
close); 210 lost. The section below is the 2026-09-06 run.

Every level pays every trick. Under the PC's own scores (the COLLAPSE!
board on Season 2, the viewer rating's 3 a tick on Season 1 — §2.4,
docs/PC_VS_MOBILE.md) all twenty-eight levels rated 100 under the
mobile's tick meter. Since the anger rule moved to game.exe's
(2026-09-16: the 12 Hz tick, the 60-tick hold, the window 5 s + the
trick's angrytime over 12, no pause for the tantrum) the same plans
rated 100 on Season 2 and on 101 and 104, and 91-97 on the other twelve
Season 1 levels — their chains leaned on the mobile's 23.6 s plus the
angry latch (a gap of 24-33 s still paid). Re-chained to the PC's
windows (the same day): 102 (the beer first, the microwave on his next
beer run, the TV after the sofa), 109 (the banana on the kitchen floor
only once he is down at the pig, so it pays on his second kitchen
round) and 110 (the banana on the bedroom floor after the extinguisher
fetch, on his walk to the chair) are back at 100 — 19 of 28. The rest
sit where one of his walks outlasts the window the trick before it
carries, measured on the run (the fire-to-fire gap against 5 s + the
trick's angrytime over 12): 103 at 97 (the hall to the candle after the
picture, 21.7 s against 20), 105 at 97 (the toilet to the phone, 22.3
against 22), 107 at 97 (the statue to the balcony, 21.8 against 20; the
kitchen banana moved to the living-room floor, where it no longer sends
him out of the kitchen and back), 111 at 97 (the drier to the vacuum,
32.7 against 27.5 — the marbles can bridge that walk or the iron-to-tank
stretch, not both; the PC video pays both with a 26 s drier-to-vacuum),
114 at 97 (the pipe to the trap down the stairs, 29.7 against 25 — the
PC video's neighbour is quicker down), 112 at 94 (three walks of 29-34 s
against 25-29), 106 at 94 in the PC's own order (Badinfos' E06 chain read
off the thermometer, tools/pcref/thermo_jumps.py: microwave > pudding >
picture > the bathroom-door soap > hair > towel > album > sweets > the loo on
the sweets rush, nine tricks and eight bonuses at 15.0, 22.0, 17.5, 15.5,
7.0, 18.0, 12.0 and 8.5 s; the port's plan pays the same nine with two
cold links — microwave to pudding 18.7 s against the PC's 15.0, the port
stretching the tricked pour to the NORMAL station's 8.0 s where the PC's
make_foampudding is 38 frames = 3.17 s, and picture to soap 21.0 against
17.5, the port paying a walk-by after its surprise clip (SlipRight 3.3 s,
FindRight 1.5 s) where game.exe fires the trick before the animation, and
cleaning the picture in the mobile's 3.4 s against the PC's 2.0 —
tools/pcref/pc_tricked_actions.py tabulates the tricked actions), 110 at 97
in the PC's own order too (Badinfos' E10: fire > extinguisher > spray > the
bedroom banana > chair > wine at 14.9, 15.5, 16.6, 24.5 and 18.7 s; the
port's banana lies on the bedroom floor again, dropped from the bed hideout
while he fights the fire, and pays the slip, the chair and the wine hot —
the fire to the extinguisher stays cold at 23.2 s against the PC's 14.9
and the 20 s window: his fetch through the bedroom costs two door passes
of 2.7 s each, and the port pays the extinguisher after its 3.8 s clip
where game.exe fires it first), 108 at 94 (the
toothbrush to the deck chair 31.6 s, the lotion to the plant 33, against
20), 113 at 91 (the raid's long waits; one gap of 24.3 against 24).
Every one of these is a routine-timing difference between the port's
neighbour and the PC's, not a scoring one: the walks are the mobile
data's, the windows game.exe's. On Season 2 the lever
on the levels that sat at 90 was the same every time: arm each coin right after
the neighbour's previous visit to it — the `whenusing` leg — so the whole
set pays on ONE lap, and put the biggest coin (or the walk-by ones, 208's
Fifi + rake) last. Level210 was the last to yield (twenty-two orderings).
Compared with the PC run (Badinfos' E10, the gauge against the bubble):
the PC player paid the shop +26 (170 s), the elephant +35 (191), the
chair +11.5 and the pylon +11.2 (238-239), then the dog basket +23, the
diving board +23 and the drained pool +15 (297-299 — the gauge full), the
second shop coin capped (342). The mobile shop pays one coin per visit as
well (the octopus is accepted only after the urchin's coin). With the PC
amounts (levels/pc/Level210.overlay.json) the plan that works arms
EVERYTHING on his lap 1 and lets his lap 2 pay three coins in a row:
the basket with its board and the drained pool (62 at 162-178 s), the
shop (28 at 214: meter 77), the elephant (37 at 245: 100, the overflow);
the chair with its pylon pays on his lap-3 chair (290, a second
overflow), the octopus coin a lap later (three ticks in all, no
restart). The lap-1 arming is a timetable, not a gate question: Olga's
bra in her first shower while he sleeps in the chair (5-16 s), the melons
and the bowl, the net during his basket (the Mother asleep 66-86), then
Zone01 from 80.5 — `whenzone! Zone02` (his door pass into the shop's
zone, no dodging meanwhile: the runner's flight from the waking Mother
went up to Zone03 in two runs out of three) — for the bat, the oil, the
belt, the valve and the puddle by 97, the board and the basket in the
Mother's second sleep (101-120, he is at the elephant) by 107, down
before he comes up (116), the shop, the second urchin and the elephant
by 126, the chair and pylon once he has left the chair for the Mother's
call (`whenzone Zone04`, 156) by 165. The Mother sleeps 19 s at a time
(66-86, 101-120, 164-184, 199-218, ...), shorter than the gate's escape
margin, so her room is entered by rushes timed to those windows.

| S1 | tricks | rating | S2 | tricks | rating |
|---|---|---|---|---|---|
| 101 | 4/4 | 100 (3 ticks) | 201 | 4/4 | 100 |
| 102 | 6/6 | 100 (7) | 202 | 5/5 | 100 (the mat armed after his lap-2 visit) |
| 103 | 6/6 | 100 (5) | 203 | 5/5 | 100 |
| 104 | 7/7 | 100 (6: E04's chain — the cream's eat, the bathroom four, the picture, the dirty oven on the next lap) | 204 | 6/6 | 100 |
| 105 | 8/8 | 100 (7) | 205 | 5/5 | 100 (the PC amounts: tennis, skis, chef, rockets on one lap) |
| 106 | 9/9 | 100 (8: the whole set on [2]-[8] of one lap, Woody in the hall's wardrobe between the raids) | 206 | 6/6 | 100 (the PC payment order: weights, dynamite, then the pad) |
| 107 | 7/7 | 100 (6: armed behind him, the lap pays all seven) | 207 | 7/7 | 100 |
| 108 | 6/6 | 100 (5: the balcony raid first, the kitchen and the balcony armed behind him) | 208 | 7/7 | 100 (armed in his lap order after each lap-2 visit; Fifi and the rake last) |
| 109 | 7/7 | 100 (5: the PC's scores — the milk 10, the chips 15 — read off the live rating, levels/pc/Level109.overlay.json) | 209 | 7/7 | 100 |
| 110 | 6/6 | 100 (5: the bed hide, the balcony and the bedroom rushed as he sits) | 210 | 8/8 | 100 (the PC amounts; basket triple, shop and elephant on his lap 2) |
| 111 | 8/8 | 100 (5) | 211 | 8/8 | 100 (the rod) |
| 112 | 10/10 | 100 (8, the PC run's eight: the walk-bys send him for the tool and back to the expander and the weights) | 212 | 9/9 | 100 |
| 113 | 8/8 | 100 (4, the electric trap's depth) | 213 | 9/9 | 100 |
| 114 | 9/9 | 100 (7, the PC run's seven: pipe > the trap on his way down > shotgun > the marbles laid while he is down there, on his way up > hat > medals > horn) | 214 | 6/6 | 100 (no wait before the pistol) |

Season 1 under the PC rule is a chaining problem: the tricks' scores
sum to 76-91, so four to eight of a level's payments must land while he
is still hot (23.6 s of decay from the last angry, the angries themselves
not counting). The plans in tests/plans/pc/s1 arm everything for ONE lap,
each item right after his previous visit, timed by `whenusing`/`whenzone`
landmarks and rushes where the gate's escape margin would wait a window
out (108, 110, 106). Where the mobile routine itself stood in the way, the profile copies
the PC's (levels/pc, each overlay with its source): 109 pays the
PC's scores (the milk 10, the chips 15 — the mobile routes the chili's
15 through a CornChips whose score is 0) and needs four ticks, not six.
104's lap had been put in an order read off E04's thermometer (the
microwave after the eat, no second use of the oven after the egg) until
2026-09-26: game.exe's level_pie runs the mobile's order — the pie, the
oven (put_apple_pie, cook, take_apple_pie, after the dirty oven's trick
step as well), the cream and the eat, the basin — and E04's frames pay
the cream's eat first (114.6 s, cold), the bathroom soap, toilet,
aftershave and deodorant, the picture on his walk back and the dirty
oven on that lap's visit last (225.7), which the plan now arms.
One rule of the mobile ActionManager looked like the next obstacle:
after an urgent action it skips the interrupted routine action when that
item's GotTricked is set (ActionManager.cs:614-619 — the marbles'
surprise seemed to cost the expander, the trap's the weights, while the
PC neighbour, on the videos, walks on to both: E12 chains eight of ten).
It is not: GotTricked is the sticky "its trick has fired on him" mark of
Item.Use (Item.cs:836-838), not the armed state, and the expander, the
weights and E14's shotgun are unfired at those walk-bys (the port's
routine log shows got_tricked False at both urgent ends of 112), so the
rule never fires there — the profile ran without it for a while, which
cost Level106 (the pudding, fired at [2], must be skipped at [6] after
the candy's toilet rush or the chain runs past the six minutes), and it
is back on both profiles — and on 2026-09-27 read in game.exe for the
walk-bys: a walk-by is a trigger, whose handleTrigger sets the level
class's case back to the one last run (Level_Laundry 0x454726, Level_Pig
0x4689fc) before the reaction, so the interrupted station's case runs
again and decides on its own objects; under the profile a SurpriseNear
no longer takes the GotTricked skip (the toilet rushes and the other
urgents keep it): 109's key board, emptied by Woody, is walked to again
after the bedroom banana and plays its case's `surprise` (E09: the banana
to the bed's pins 22.4 s against 23.2, 16.5 before), and 101's plan, whose
microwave had skipped him past the tricked binoculars, pays the
binoculars, the TV, the sofa and then the microwave. The two skips
actually seen were port faults,
fixed for both profiles:
the roller-skater scene (Level112's skates) ended without closing its
SurpriseNear urgent, so the next surprise inherited its OriginalAction —
the mixer — and sent him back to it, past the expander (`abandon_urgent`
at the scene's end); and the nailed record player's skip
(ActionManager.cs:200-204, NextActionAfterGramaphoneTricked, two actions
after its fix) moved the index past the player's second use but kept
starting the entry already fetched, so the port played the broken player
and lost the shotgun instead — the original's StartAction(Actions[
ActiveActionIndex]) starts the shotgun, as Badinfos' E14 shows (pipe
301-313 > shotgun 319, no second listen). The mobile runs of 112 and 114
are unchanged (the skates never fire there, the shotgun was never armed).
Level114's chain then reads like the video, frame by frame (220-460 s):
the polish at the cup and the gramophone cold, then pipe > the trap on
his way down > shotgun > the marbles — laid in the hall while he is at
the shotgun — on his way up > hat > medals > horn, seven ticks. The
bedroom door stands beside the Zone02 door (in his sight while he
reads), so the bedroom and the balcony are armed while he is down there
(`whenzone Zone09`: his routine's item reads `Shotgun` from the hall on)
and Woody waits out his slip, hat, medals and horn in the bed. (The
routine's turns are visible with `NFH_ROUTINE_LOG=1`: the ActionManager
prints its urgent starts and ends with the interrupted action, the
surprise stashes and the inactive-item skips to stderr — the runner's
single-plan runs pass it through.) The runner seeds the world's random
draws per level (`NFH_SEED`, default 0; Woody's idle animations, the
catch sequence, the dexterity sway) so a plan's result is repeatable: the
seeded regression of 2026-09-09 rates all 54 mobile plans exactly as the
unseeded reference (33 PERFECT, the same 21 non-perfect ratings, end
times within half a second) and all 28 PC plans at 100 — under the
cs:614-619 skip on both profiles; the profile's earlier exception to it
had rated Level106 at 82 in the same seeded sweep (the pudding [6]
played, the towel [8] past the six minutes). The PC
thermometer (the S1 HUD's bottom-left tube; tools/pcref/thermo.py reads
the mercury column at 10 Hz, 93 px from y 592 to the bulb's neck, a full
tube reading 89 on that scale) is two things at once. Its mercury jumps
to full on every trick (Rottweiler.cs:611 on mobile — no gradual fill),
stays full while the angry plays (7.0-7.5 s on E03/E06-E10, 8.1-8.9 s
on E01/E02/E11-E14 for the plain angries, 11-24 s for the rushes; the
port's plain hard angry holds 10.5 s, its easy one 2.3-3.8 s) and then
drains to empty in a time that is a constant of the level: 7.8 s on
E06, 8.9-9.6 s on E03/E07-E10, 10.1-10.3 s on E04/E05, 11.3-12.2 s on
E02/E11-E14, ~16 s on E01 — 8.3-12.9 %/s, two to three times the mobile
data's 4.23 %/s. The tick counter beside it follows a
different clock, and game.exe says which (docs/PC_ROUTINES.md, "The
anger and the bonus"): a trick sets the rage current to max(current,
its angrytime — the level's when it has none), holds it for 60 ticks
and then counts it down by one per tick at 20 Hz; the mercury is
current × 100 / the level's angrytime clipped at 100, so it pins at full
for 60 + (amount − level) ticks and drains over the level's value —
the drains above are those values over 20 (bath 156 = 7.8 s, laundry
240 = 12 s) — and the bonus of the next trick is paid iff the current
is still above zero, +3 on the rating. The window is 3 s plus the
amount over 20: 10.8 s after a bath trick with no own value, 15 s after
its foam pudding (240), 21 s after the hunter's marbles (360). The
HUD digit read one second before and five after every trick of
Badinfos' fourteen runs agrees with the bracket that reading gives
(ticks for every gap whose decay is 18 s or shorter, never for 25 s or
longer). The tick is 12 Hz, not 20 (docs/PC_ROUTINES.md: the clock
unit, the HUD's division by 12, the raw column) — 83 ms a tick, the
pacer's `1000 / 12` in whole ms (docs/PC_VERIFICATION.md, "The frame
pacer"; since 2026-10-10 the profile's game clock runs 1000/996 of the
frames', `pcprofile.GameClock`) — so the hold is 5 s
and the window 5 s + the amount over 12 — 18 s on the bath, 20 s on
the 180 levels, 25 s on the 240 ones, 35 s after the hunter's marbles
— and the drains above are the red-only reader's artifact: the column's
white-hot top is not red, and the tube shows the top ~70 % of the bar
(tools/pcref/thermo_rows.py reads the first non-blue row: the fill
holds 5.4-5.8 s and falls 0.7 × angrytime ticks over the tube, 10.6 s
on E03, 11.7 on E04). The profile carries that rule since 2026-09-16
(pcprofile.s1_rage_fire / s1_rage_tick / s1_rage_percent, run by
Pawn.tick and World.play_angry's PC branch; the data as PCAngryTime in
ticks — the level's on the neighbour, a trick's own on the item): the
meter the HUD draws is the state's percentage and the +3 is paid off the
current, so the mobile's tick meter (4.23 %/s, 23.6 s after any trick)
is the mobile profile's alone — an earlier attempt to put the mercury
rates into AngryMeterDecay under the mobile rule had lost ticks on
thirteen levels, 88-98 %, and 113 outright, which is why the drawing
and the rule had to move together. (An earlier reading of 3.7-4.6
%/s here came from an uncalibrated crop and is withdrawn.) The percentage beside the tick counter is
counted up the PC's way, too: a trick's score arrives as a yellow "+N %"
popup above the figure, a tick's 3 as an orange one; the popup sits for
a second (1.0 s for the score, 1.2 s for the tick, E06 304-318 at five
frames a second), then the figure climbs by the amount over 0.9 s while
the popup shows what is left, and the next popup follows 0.2 s later
(HUD._pc_rating_step). The end-of-level score is the game's own value,
untouched by the drawing.

The angry itself is the last piece of the tick window. The mobile plays
its anger levels (Rottweiler.cs:597-607): AngryEasyUp alone, 2.5 s, on an
empty meter, and AngryEasyDown before AngryHard, 2.5 + 6.7 s, on a full
one — the meter holds full for the sequence plus the fix (10.7 s with
FixMid), so the port's window after a first trick was 4 s + 23.6 and
after a chained one 10.7 s + 23.6. The PC neighbour has one tantrum: on
every angry of Badinfos' runs, first tricks included, the mercury holds
7.0-7.5 s (E03, E06-E10) or 8.1-8.9 s (E01, E02, E11-E14) — AngryHard's
6.7 s plus the item's fix. Under the profile the sequence is AngryHard
alone for both cases (World.play_angry's Classic branch); the tick, the
HUD face level and the audience laugh keep the mobile's rule; the
port's meter now holds 6.7-8.2 s on the plain angries (the S1 set stays
14/14 once 113's hot valve is gated on his sink visit — the 5 s the
longer first angry moved his lap by had put the ungated leg in the hall
with him). (The
HUD arithmetic of the profile — the count-up queue and the drawn drain —
has a window-less test: `python3 -m unittest tests.test_hud_pc` inside
the project's nix-shell.)

Two of the natural laps that sat outside ±15 % of the PC's
(docs/PC_LAPS.md) are activity lengths the data can carry: E01's sofa
spell is 15 s against the mobile's 21, E06's album 19 against 12, both
plain sequences of loop entries in the item's RottweilerUseAnimation —
the overlays give the sofa one SitRemote fewer and one SitLoop more
(12.6 s of sitting, 15 with the walk) and the album eighteen 0.54 s
PhotoAlbumLoop entries instead of five (a 9.7 s read, 19 with the
walk); the idle laps under the profile come to +11 % (101) and −6 %
(106), no activity off by five seconds. The other three were open then
and are the code's since: 111 (−17 %) is a routine of three washer and
three drier visits against the PC's one long visit each (47 s and 26 s)
— one station each in the level class, its DoActions timed (the
laundry's give, wash, get_clothes; give, dry, take — "111's washer and
drier" below); 213 (−17 %) a cement bath whose PC spell is twice the
mobile's two animations — the level script's stay, 9.25 s, the video's
spell holding a wait (tools/pcref/lap_model_s2.py, "Season 2 station
durations"); 210 (+16 %) a deck chair he leaves on the Mother's call —
her cycle and her call's behaviour ("210's call"). None was a loop count.
(Tried
anyway on 2026-09-09: with her nap cut to one MotherSleepSingle his
spell fell only from 54 to 45 s — his ChairAwake runs 27 s after her
call, so the wait is not her nap alone — and both levels' plans, tuned
to the mobile laps, lost; the overlays were withdrawn. The PC original's
own data, `data/gamedata.bnd` — a plain ZIP of the levels' XML,
tools/pcref/gamedata.py — is the way to settle these three and the tick
window alike, once a copy is at hand.) A catch under the profile puts
Woody back at the entrance in one frame (since 2026-09-25 in the room
of the catch fiber, §2.5); the respawn now marks that
frame as a snap for the continuity invariant (`pos_snap`), which had
flagged it as a teleport.

**The PC's own data (2026-09-10).** The user's Steam installs of both
PC games are on the Windows partition; `data/gamedata.bnd` (a ZIP) holds
per level `level.xml`, `objects.xml`, `tricks.xml`, `anims.xml`,
`trigger.xml`, `combine.xml`, `strings.xml` — tools/pcref/gamedata.py
reads it, copies live in ~/nfh-bench/pcref/pc. What it settled:

- *Season 1 scores.* `tricks.xml`'s `quota1` per trick is the mobile
  TrickScore on every level but three: 109 pays the nitro milk 20 and the
  pig 10 (the video reading had them the other way round — the overlay
  now sets Pig 10 and leaves PigMilk), 111 pays the vacuum 13, the airer
  12 and the trap 7 (mobile 15/13/11 — 79 for the eight, so the PC's 100
  takes all seven ticks — see below), 112 pays the skates 8 (mobile
  14 — 76 for the ten, eight ticks). Every episode's
  100 in Badinfos' runs is exactly Σ quota + 3 × ticks (E04 82 + 18, E07
  82 + 18, E11 79 + 21, E12 76 + 24, E14 79 + 21), which is the rule.
  The mobile's extra rated items (103's magnesium cake, the sink/shelf
  pairs of 104, the valve/radiator pairs of 113) are not paid by the
  plans and not counted by the HUD's total, so nothing to zero.
- *The thermometer.* `level.xml`'s `angrytime` (1/12 s ticks: 156 on
  the bath, 280 on the first trick, 240 on the laundry, fitness and
  hunter) is the mercury's full scale and its drain — the fourteen
  values sit on the neighbour as PCAngryTime, in ticks. Some tricks
  carry their own `angrytime` (the foam pudding 240, the dirty towel
  216): per game.exe (docs/PC_ROUTINES.md) that is the amount the rage
  current is set to, the level's value both the amount of a trick
  without one and the mercury's full scale — the foam pudding pins the
  column 60 + 84 ticks (12 s) before the level's 13 s drain. The bonus
  window is 60 + amount ticks at 12 Hz, and the profile runs exactly
  that (pcprofile.s1_rage_*).
- *Season 2 amounts.* `tricks.xml`'s `rage` per trick, in thousandths,
  is the mobile AngerAmount on all but seven items (202: rake 20, shark
  35, the electrified rail 30; 203: the chilli paper 30; 204: the jade
  17; 208: the snake statue 15; 210: the hedgehog 27, the octopus 27;
  206's "fleas 30" was a Pillows 30 — the mobile Weights is the fleas'
  30 already, and the pillows pay no record on the PC: the fartbag's
  45000 is the chair's `fart`, withdrawn 2026-10-03 with the PC's lesson)
  — the amounts read off the gauge on 2026-09-08 were
  read 1.25× the data and are withdrawn — the reader (tools/pcref/
  gauge.py) counts the bar's orange and yellow rows and the bar's top is
  red, so it saturates at ~74 % of the gauge: a jump reads 1/0.74 of its
  size, a trick-free plateau falls 0.42-0.46 %/s for the true 0.36, and a
  "capped" plateau (213's tortilla at 186 s, E10's triple) is a fill in
  the red zone, not the collapse (2026-09-18). The gauge is 100 000 rage
  long, the mobile's AngryMeterMaximum 100: the PC dialog gives the
  `rageometer` a range of 0..100000 (nfh2 dialogs/*/menuleft_bar.xml),
  GameLogic.dll's trick accounting flags 100000 (docs/PC_ROUTINES.md),
  and the bar itself says so on E10 — the shop's 27 000 reads +26, and
  the basket triple's 30 + 20 + 20 on top of 31 pins the bar for 21 s
  before it falls again, which is 101 capped at 100 and 8 % of decay
  spent invisibly (tools/pcref/gauge.py at 160 s for 190 s). The decay
  is continuous and the mobile's 0.37 %/s within the reader's noise
  (0.40-0.43 %/s on every trick-free plateau: 26 → 18 over 20 s, 52 →
  33 over 46, 55 → 31 over 58 on E10; 41 → 11 over 70 on E01), and
  GameLogic.dll's level tick says exactly what it is: leveldata.xml's
  `time` (30 on every level) off the rage every 1/12 s — 0.36 %/s,
  carried as PCRageDecay (docs/PC_ROUTINES.md). A profile of
  80 (2026-09-09 to 2026-09-16) was that video reading taken for the
  bar; withdrawn with this. (The Season 2 neighbour's GameObject is
  `Rottweiler2`; the first overlay addressed `Rottweiler` and matched
  nothing, silently — `pcprofile.apply_overlay` now reports every patch
  that touches no component.) With the data's amounts and the 100 gauge
  the Season 2 set is 12/14 at COLLAPSE!: 204 re-chained (the karate's
  bricks and the gong's sunshade laid after his lap-2 visits, so both
  pay on lap 3 on top of the kart — 30 on 72 at the gong, 101.7); 205
  and 210 pay every coin but never overflow (90): 205's chain peaks at
  96 (the sculpture's 20 on 76) and the table's egg cannot move last —
  Olga sits on the rockets until it fires; 210's basket toggles its
  prime at his every visit (RottweilerUseTogglesPrime), so the bone goes
  in before his lap-2 basket only and the 70-point triple lands first
  (peak 97 at the chair), while the PC's E10 lands it last on a bar
  still at 31.
  Under the 80 gauge the Season 2 set had been 14/14, the Season 1 set 14/14 — 111 on its PC plan
  (below).
- *Season 2 compound coins.* GameLogic.dll pays coins per `<trick
  name=...>` record of the action that plays (fcn.1000140b, from the
  action-play code at 0x1000254d / 0x100025bf): each record is looked up
  in the level's tricks.xml table by name (fcn.10052345), its use count at
  +0x10 is raised (fcn.100522e6, capped at 3), and coins and rage are added
  only on the first use — so a record credited by several actions pays
  once, and an action listing three records pays three coins at one
  moment. The mobile's ladder (Rottweiler.cs:613-693) pays its compounds
  as one item plus hard-coded extras (+20, +15, +10) and linked items;
  the profile keeps the ladder's events and takes the amounts from the PC
  records (tools/pcref/coins.py lays the mobile items next to the PC
  combinations, variant objects and their records): 210's basket extra 20
  (fall_empty), 213's Tortilla 15 + 20 (tortilla_sharp, tortilla_tequila)
  and PlantCarnivore 15 + 20 (carnivore_big, carnivore_bigmanip), 211's
  OlgaChild 20 (phone_loud, with phone_normal 10), 206's pad 30 + harpoon
  20 + one extra of 30 (rubberrabbit, harpoon_rubber, harpoon_fifi — the
  mobile's 30 + 20 + 20 + 15 were 85 for the PC's 80). Every other linked
  pair already matched the PC's records (201's puddle 40 + rail 50 = auweh
  + owe, 204's jade 17 + vase 25, 208's platform 20 + seesaw 30, 209's
  coal 20 + trough 20 and shoe 20 + drain 20, 212's whip 20 + spikes 20,
  hands 10 + 10, ledge 15 + boat 15, 214's hatch 40 + 40). The record's
  `time` is the tick into the action at which the coin lands (the boat 21,
  the jacket 25, the gear 10, the rod 15, the phone 26 and 31, the fall's
  bone 2 / water 20 / empty 25, the tortilla 20 and 30, the pinata 11 …),
  — a frame of the record's own action, not a credit tick: the PC's bar
  jumps 4-12 s BEFORE the neighbour leaves a tricked station, at the
  reaction's start (tools/pcref/amounts.py's jump times against the
  bubble spans of docs/PC_LAPS_DETAIL.md — 213's plant at 22 s of its 26,
  the tortilla at 6 of 11, the picnic at 21 of 28, the pinata at 18 of
  25; 212's throne at 30 of 38, the whip at 15 of 25), which is where the
  mobile pays too. A carry that credited the coin `time` ticks into the
  use (PCCoinTicks, 2026-09-17) is withdrawn on 2026-09-18: it decayed
  every coin from too early a moment.
- *Season 2 reactions.* After a trick the PC neighbour plays one short
  clip, the level script's SHOUT (GameLogic.dll fcn.1000f977): its last
  parameter picks the action from one of four tables the DLL's static
  initializers fill (0x1007b54b-0x1007b61d) — 0 [shout2_light]
  (0x100df45c), 1 [shout2, shout2] (0x100df434), 2 [shout2_hard] three
  times (0x100df450), 3 [shout2_high] (0x100df41c) — and it always picks
  one of [freakout1, freakout2, freakout3] (0x100df43c) first, which the
  SHOUT element (vtable 0x100ab99c, update 0x1000d751) plays instead once
  the level's status byte +0x28 is set: the trick credit fcn.1000140b sets
  it as the rage reaches 100 000 (0x10001500) and the level tick never
  clears it (0x10044710-0x100447f1), so every shout after the gauge's
  first overflow is a freakout. The actions (generic/objects.xml) play the
  neighbour's animations of their names — shout2_light the shout2 one —
  for their frames (time="auto", which the Loader stores less one), and
  the SHOUT element lasts the action's DoActions job — the time + 2 — and
  its own two updates (2026-09-25): 2.42 s for shout2 and shout2_high,
  7.33 for shout2_hard, 3.33/3.42/5.5 for the freakouts (the frames at 12
  a second before: 2.17, 7.08, 3.08/3.17/5.25) — where the mobile plays
  AngryEasyUp and AngryHard, ~7.6 s, after every trick. The tricked bubble spans agree (213's tortilla is 11
  s for a 4-s stay and a 3.5-s trick action). The profile paces the
  mobile's angry set to the PC clip: the step's own SHOUT level where the
  lap model reads it (PCShout, "the tricked visits" below), else the
  trick record's `laugh` level standing in for it (PCLaugh from
  tools/pcref/coins.py --write-laugh, the level's commonest where the
  pairing does not reach a record) — pcprofile.s2_reaction_seconds,
  World.play_angry, the freakout once Pawn.pc_rage_full. (Read until
  2026-09-24 as a seeded random over mixed tables — 1: shout2 or
  shout2_hard, 2: shout2_hard or shout2, 3: the freakouts; the static
  initializers settle each level to one clip.) This is what the PC's
  overflows rest on: with the same coins, decay and lap the port's 7.6-s
  tantrums spread six coins ~25 s further apart than the PC's reactions,
  a tenth of the gauge in decay — 204, 211 and 213 sat at 90 for it.
- *Season 1 reactions (read 2026-09-22, carried the same day).* game.exe's
  trick step (docs/PC_ROUTINES.md, "The fire's tail" and "The stands")
  pays after the tricked object's OWN action (kit/foambottle's
  make_foampudding 3.17 s, lir/stickybook's read_stickybook 3.92 — where the
  port stretched the mobile's tricked clip to the NORMAL station's stay,
  8.0 and 9.42 s), after the doubletake for a walk-by, or BEFORE its own
  clip at the five-argument sites (the soap slip: the fire, then slip1
  2.58 s; the tub's hair after the 2.83 s shower clip, the dirty towel), then
  plays a shout whose length hangs on the bonus — shout2_extra 7.58 s after
  a bonus trick, 2.0–3.67 s after a cold one (shout2 2.08 at the index-1
  sites; the Loader's times, the frames less one, since 2026-09-25 — 7.67,
  2.08–3.75 and 2.17 before) and none where the step carries flag 2 (the tub's hair, the dirty
  towel and the bath candy at flags 3, 110's fuel beer, the laxative beer,
  the coffee soil, the broken sofa, the cactus clock) — where the port
  played AngryHard, 6.8 s, after every trick; and the repair is the tricked
  object's `repair`/`clean` action (the picture 2.0 s, the microwave and the
  soap 1.9, the loo 3.9, the foam pudding 1.9) where the port played the
  mobile's fix clips (MumPictureClean ×3 3.4 s, FixMid 1.4). The port's cold
  links on 106 and 110 were these numbers: microwave to pudding 18.7 s (the
  PC 15.0 — a 3.75 s shout and a 3.17 s pour against 6.8 and 8.0), picture
  to soap 21.0 (17.5 — the 3.4 s clean and the pay after SlipRight's 3.3 s
  against 2.0 and the pay before slip1), fire to extinguisher 23.2 (14.9 —
  the fuel beer's step carries flags 3, no shout at all, against the port's
  6.8 s AngryHard, plus the two door passes). The profile carries them on
  every Season 1 level: `World.s1_fire` is the step's fire (the bonus test,
  the score, the rage, the face, the shout's choice), called by
  `play_angry` after the tricked stand (an OBJ2 station, a doubletake), by
  the routine's use PCFireAt seconds into it (the five-argument stations,
  the stands with actions after the fire — 0 = on arrival, the dirty
  microwave of 104 before its 16.4 s of cooking) and by the near surprise
  before the fall (PCFireBefore: the slips, the electric trap) — a rush's
  use (108's toothbrush on the coffee rush, an AlarmAction) fires and paces
  the same way; where the step plays nothing at all (a flag-3 step with
  no repair: 112's skates) the angry sequence still ends for the behaviours
  (Rottweiler.cs:448 — the RollerSkater's SHOUT state waits for it), and the
  skates fire as the PC's site does, after the fall out of the window and
  before the way back in (RollerSkaterBehavior's comeback); the mobile's
  tricked clips play at the pace that lasts the PC stand
  (PCUseSecondsTricked: the actions before the fire, the step's own clip,
  the actions after it — less the normal use the mobile redoes after the
  fix at a ReuseAfterFix item), AngryHard at the pace of the PC shout (none at
  flags 2), the fix clips at the pace of the PC repair or clean
  (PCFixSeconds, dropped at 0), the doubletake, the fall and the shock at
  theirs (PCSurpriseSeconds, PCSlipSeconds). Since 2026-09-27 the walks
  inside a reaction as well: a look walk-by's list (the picture's
  fcn.0047d520, the microwave's, the toilet's, 111's board) opens with
  CreateGoToObjXJob (fcn.0047a4a0: a GOTO to the tricked object's hotspot
  x at his own y) before the doubletake, an ACTION step of 16 ticks (the
  frames' 15 before), and the repair helper (fcn.0047ae70) walks to the
  tricked object's `neighbor` hotspot first whenever he does not stand on
  it (isActorAtObject, fcn.0047aa90 — the picture's 435/390 lies 30 px
  above the hall's floor line, so he climbs to clean it and the next walk
  comes down first); the port stands those GOTOs' mover ticks (PCAlignX,
  PCFixPoint; `Pawn.pc1_goto_ticks`) and leaves from the hotspot. The
  marbles' and the banana's falls push the floor object's `clean` after
  the fall (fcn.0047b6a0, fcn.0047d0e0: 49 ticks the marbles, 13 or 25 the
  banana by its room; the soap's fcn.0047ddc0 has none), which the port
  had dropped (PCFixSeconds 0 on every slip) — E11's marbles to the board
  28.6 s against Badinfos' 29.4 (24.5 without it). 114's hat stand
  (Level_Hunter's cases 22-24) is one PC station the port plays in three
  visits — the take and takehat (the Hat), the medals or the rat's dance
  (the MedalBox: its five-argument step fires first, then `ratdance`, 51
  ticks), the rip and the sticky hat's fire or the putback, and the give
  (the Hat again); the tricked visits had replayed the take and takehat
  (4.7 s): the marbles to the medal box 33.2 s, the box to the hat 8.1 and
  the hat to the horn 19.4 against E14's 33.7, ~8.1 and ~20.4 (37.9, 9.6
  and 19.4 before, the box's bonus lost once the clean went in). 103's
  letter box is AngryWithoutAnimations on the mobile, whose early return
  had skipped the PC shout of anc/mailbox_trap's five-argument step
  (flags 0: shout2, shout2_extra on a bonus); the shout now plays, and
  the mobile's rush to the first aid follows it as Level_Mail's case 7
  does (the first_aid icon, gait 2, toi/firstaid; take3 and put_plaster)
  — E03's letter box to the picture 12.7 s against 13.4 (5.0 before). The
  skates' list ends with the run back in, `wheeze` (30 ticks) and an
  explicit `shout2` (27; the step itself shouts nothing), where the port
  played the mobile's Breath at its own 2.2 s and no shout (PCBreathSeconds,
  PCShoutAfter; RollerSkaterBehavior) — E12's skates to the marbles 26.9 s
  against 27.7 (24.3 before). 103's cake is one PC station (Level_Mail's
  case 4) the mobile plays as a prime leg and a use: tricked through its
  candle, put_tnt and light_tnt (0.83 s) then celebrate_boom (2.83) and the
  fire, where the prime leg had stood its normal 3.04 s
  (PCPrimeSecondsTricked) — E03's microwave to the cake 16.6 s against
  16.4 (18.8 before). The stands come out of the
  level classes' case chains simulated with the trick in place
  (tools/pcref/trick_branches.py, the keys through tools/pcref/
  pc_reactions.py, the shout index and flags through tools/pcref/
  fire_sites.py); the pairings and the stands two tricks share (104's basin,
  107's stool on the potter's wheel, 114's hat and medal box) are by hand in
  pc_reactions.py's TABLE. With the carry 106 and 110 rate 100 in the PC's
  own chain order (runs pcreact1: 106's gaps 11.7/19.1/17.2/13.6/6.3/17.2/
  10.8/10.1 s, all hot; 110's 16.5/16.3/17.4/24.0/16.3), and the other
  plans re-timed to the PC stands (runs pcreactS1c and pcfix5): 104, 105,
  108, 109 and 112 rate 100 as well — 105 with the piano opening its chain
  (the phone answered 26 s after the loo under the PC's loo stand, so it
  rings after the kick instead), 108 with the toothbrush firing 1.9 s into
  the coffee rush's use, 109 with the tabasco going in as the PC's 1.6-s
  pins jump lets him lie down again, 112 with the skates firing at the
  fall. 103 and 114 stayed 97 and 113 96 on those plans; re-planned on
  2026-09-23 in Badinfos' own chains (his HUD and thermometer,
  tools/pcref/thermo_jumps.py) they rate 100 — 103 with the microwave's
  egg cold at the head of the candle, the letter box, the picture, the
  soap and the loo; 113 with the sink first, the trap on his rush to the
  main valve, the cut ladder, the fuse at his drill, the pain book, the
  bedroom marbles, the grinder and the hot radiator (Woody leaves the
  study through the living room's side door to the kitchen while he takes
  the fuse); 114 with the polish and the phonograph cold, then the pipe,
  the trap, the shotgun, the hall marbles, the medal box, the hat and the
  horn, the whistle calling him down between the phonograph and the pipe
  — and the mobile profile keeps its own clips and order (the 54-plan
  regression is byte-identical to regmob4).
- *The playing trick (2026-09-23).* A station tricked through its
  DependsOn plays the dependency's trick — its stand, its fire and its pay
  — the item RoutineActionUse.GetTrickedItem hands the angry
  (`World._pc_trick_item`). The carry had fired the host's own score at
  the host's PCFireAt and let the angry pay the dependency after it: 113's
  chair kit paid the mobile's honey 10 and then the pain book's 10 (the
  PC's lir/stoolkit_pain pays once), 109's chili its mobile 15 and then
  the chips' 15 (kit/cookiebox_hot once), 102's sofa its 25 at the beer
  visit under the broken sofa's 7.1-s stand where the laxative beer's is
  3.2 s — 109's 100 stood on the double pay (97 without it) and 113's
  level ended on the pair before the radiator. The chips carry
  cookiebox_hot's keys beside the chili (pc_reactions.py), and with the
  playing trick's stand 104 rates 100 too (the whipped cream's 5.9 s at
  the pie; since 2026-10-11 the eat's alone, 3.58 s — the case's put is
  the cream visit's, which the remaster's UseAtOtherPlace plays at the
  normal pace before the pie's visit takes the trick: the stand at the pie
  had counted the put twice, the cream's fire 2.8 s after E04's, the
  chain after it 2.9; now +0.07 s and +0.2-0.6 with the soap laid by the
  bathroom door as E04 lays it, tests/plans/pc/s1/Level104.txt v9; 103's
  candle the same way: its trick plays at the cake's use visit after the
  cake's prime leg, the stand there celebrate_boom alone, 2.83 s for the
  case's 3.83, and the prime leg the case's instants with put_tnt and
  light_tnt, 1.0 s for 0.83 — the microwave to the candle 16.25 s against
  E03's 16.4, 17.08 before). A
  fixing tool plays its own case: 111's glued vacuum
  (Level_Laundry's case 22) is the take (PCGrabSeconds 0.33), the stand at
  the carpet with the fire before the explode clip (vacuum_hole 2.92, then
  FIRE5's vacuum_explode 2.58: PCUseSecondsTricked 5.5, PCFireAt 2.92),
  the repair, vacuum2 after it (PCFixUseSeconds 2.92) and the give on the
  way back (PCReturnSeconds) — where the port paid after the mobile's
  VacuumLoop and explosion clips, 12.9 s after his living-room entry
  against the PC's 6.8 (Badinfos' vacuum icon at 215, the fire at 221.8)
  — and the carpet's room trigger runs case 20 first, the neighbour's
  `search` (fcn.00479ba0 at 0x4564ee, 26 ticks: the carpet's SurpriseFar,
  the remaster's Search, at that pace since 2026-09-27 — the earlier
  reading had cases 20-22 at once, the search missed), then case 21's
  vacuum icon and walk and case 22. 109's pig visit is one station: Level_Pig's case 18 fires the
  pigout, catches the pig and returns to case 17, which feeds it (case
  20: shake_bottle, the nitro bottle's fire) — ReuseAfterFix on the Pig
  restarts the station after the catch, and the PigMilk's trick plays in
  the same visit (Badinfos' E09: the pig +10 cold at 192.8, the bottle +20
  hot at 204.0). 111's washer and drier are one station each (give, wash,
  get_clothes; give, dry, take — the two branches of the case, not two
  cycles), the mobile's three phases kept and a tricked use ending the
  station at the case's yield (0x455639; PCStationEndsOnTrick,
  `Routine._end_pc_station`); the 2026-09-16 patch that kept two of the
  three entries read the two branches as two cycles and is withdrawn.
- *Season 2 station durations.* The PC videos' HUD bubble (docs/
  PC_LAPS_DETAIL.md, the first lap of each episode) gives the neighbour's
  stay at each station once the walk to it is taken off (the icon shows
  through the walk where the spans touch; an unlabelled gap before a span
  is walk outside it — tools/pcref/pc_durations_s2.py), and the profile
  plays the mobile use clips at the pace that lasts it (PCUseSeconds, the
  Season 1 mechanism) — first (2026-09-17) on the four episodes whose
  natural laps sat more than 15 % off the PC's: 210 (the deck chair 10.5 s for the mobile's
  50-s sleep, the shop 11.7, the elephant 8.0, the basket put 13.7 — a lap
  of ~90 s for the PC's 102-120), 211 (the boat 17.3, the jacket 10.2, the
  rod 8.2, the gear 7.0, the sweets 0.5), 212 (the throne 2.9 + 7.0, the
  whip 6.7, the cigars 14.0, the bull 19.0, the ledge 5.3 + 9.9) and 213
  (the bull 3.5, the plant 12.8, the tortilla 4.0, the boat 21.5, the
  pinata 12.5, the bull ride 0.9 + 8.2 + 1.1, the cement 28.5 — 135 s for
  the PC's 136), and since 2026-09-18 on every Season 2 episode (the
  canon rule: the PC profile carries the PC's trick logic and timing
  wherever the data gives it), 202-209 and 214 included — with the coin
  ticks of their records (the "compound coins" entry). Three rules of the
  pairing: a PC bubble the port has no station for is skipped (214's
  CaptainWheel — the door's stay was the mobile's until 214's became the
  code's), a port visit the PC
  never makes keeps the mobile length as a leading 0 in the per-visit
  list (209's first shoe: the PC does the Taj before the shoes, so the
  Taj span is the Taj's alone, 10 s, and the shoe span the second
  visit's, 2 s), and a lap that is a two-actor handshake kept the
  mobile pace as a whole until the handshake was read (214: his pistol
  sequence fires mother_sleep, the Mother's sit fires mother_sit and
  releases his WaitWatch at the second pistol — the Level214 behaviour,
  cs:62-65 and 130-147; with the PC stays he reached the pistol after her
  sit and the two waited for each other for good — carried by code since
  2026-09-23, "214's handshake" below). Under the carry 202-209 rate 100 as before
  (209 once the Taj/shoe pairing was the PC's order; a Taj of 3.2 s had
  him turn on Woody at the shoe).
  The overlay writers (tools/pcref/pc_durations_s2.py, coins.py,
  pc_durations_others.py) used to drop a whole patch to replace one key
  in it, so a stay sharing a patch with a coin tick or an amount went
  with it: the committed 212 lacked the whip, cigars and bull stays and
  213 the boat, controls and cement ones until 2026-09-18, when the
  writers became key-precise and the overlays were rebuilt from the
  tools — the numbers above are the files' now. Under the stays, the PC
  reactions and the Mother's stands 212 rates 100 and 213 stays at 90
  with every trick: the PC's own order of coins — Badinfos pays the
  cement at the end of lap 1 and then lap 2 in station order, bull,
  plant, tortilla, picnic, pinata, and the gauge tops at the bull ride —
  needs the picnic armed before his lap-2 picnic, and Olga sits in that
  room from 102 to 200 s; the flowers-and-hand trip into Zone05 (19 s,
  two door climbs) runs half a second past the Mother's 19-s absence
  from Zone03, and the room's hideout is in Zone03 on the mobile. Twelve
  plans were tried on 2026-09-18; 213's pile peaked at 90. The picnic's
  window is before Olga comes back, not after (2026-09-23, v7): the living
  room is empty from his lap-1 picnic to her return (70-104 s — the Mother
  in Zone05, Olga on the bull, he at the pinata and the controls), and her
  own lap-2 picnic only seats her in the boat (OlgaUseTrickedAnimation
  PicnicEnter/PicnicWait; the crash is his use, PawnToAffectWhenTricked
  Olga); with the bull and the cement armed right after the flowers-and-hand
  trip, the plant and the tortilla while the Mother stands in Zone02 and
  he is at the cement (Woody in the statue in between), and the wasp, the
  pinata and the controls once he has left the plant, the pile is
  Badinfos' own: the cement 140.5, the bull 149.5, the plant 163.7/176.3,
  the tortilla 180.7/184.7 (89 %), the picnic 216.0 (92.8), the pinata
  245.2 — the collapse — 100. On 212 the one-lap
  pile was tried seven ways (2026-09-18): the throne room is entered only
  through his whip room, the Mother sits in the cigar room and steps out
  for 12 s every ~45 s — on his lap-2 cigars — and the pair's second ruby
  must follow the plate before one sit, so the six coins cannot all be
  armed between two of his throne sits. What lifts 212 to 100 is the
  Mother's PC stands (the entry below): with her 8.3 s at the statue
  hideout for the mobile's 19.9 the cigar room opens more often, and the
  mobile plan under the profile overflows at 279 s.
  The source is the video, not the code — open, and read as far as it
  goes (2026-09-23): tools/pcref/lap_model_s2.py walks each level script
  of GameLogic.dll along the untricked path and times its sequences from
  the data (a DoAction's `time` or its animation's frames, a hideout's
  enter/leave, the message elements at once). On the seven levels whose
  laps it closes the actions are shorter than the video's stays at most
  stations — 212's bull ride 5.0 s (the `ride` clip, 60 frames) against
  19.0, the cigars 7.25 (`smoke`, 87) against 14.0, the whip 4.9 against
  6.7, 213's cement bath 9.25 against 28.5, its tortilla 1.5 against 4.0,
  211's life boat 8.8 against 17.3 — and the lap's actions sum to 29.6 s
  (211), 38.1 (212) and 42.7 (213) against video laps of 68-117, 113 and
  136 s: the rest is the walks and the waits the model does not time yet
  (212's bench `sleep` event, 209's curtain `inactive`, 213's polls on
  Olga's picnic and bull ride, 208's fakir). Until those are read the
  video's stays stay: the code's actions alone would make every Season 2
  lap shorter than the PC's.
  Read further (2026-09-23, later): the bars are timed — fcn.1000e7f2's
  object counts a level tick at a time up to its pushed ticks (212's
  bench `sleep` 60, 209's curtain 120, 208's platform 60, 202's mat and
  207's and 210's deck chairs 120) after the hideout's `enter`; the
  code's stays against the video's, per mobile item (lap_model_s2.py
  code_stays): 203 Microphone 15.1 / 11.8, ToiletPaper 11.0 / 12.6,
  ToiletFlush 4.9 / 6.1, Watermelon 3.6 / 14.7, Bicycle 8.5 / 12.5; 208
  ArmsBowl 4.9 / 12.0, IndianPlatform 12.1 / 0.5, ShoeMachine 4.25 / 23.2,
  AngryElephant 5.6 / 7.2; 211 Sweets 1.75 / 0.5, FishingRod 6.75 / 8.2,
  LifeBoat 8.8 / 17.3, LifeJacket 6.6 / 10.2, DivingGear 5.7 / 7.0; 212
  PreAztecThrone 3.6 / 2.9, AztecThrone 6.75 / 7.0, Whip 4.9 / 6.7,
  CigarBox 7.25 / 14.0, SleepBench 12.5 / the mobile's, MechanicalBull
  5.0 / 19.0, PreParrotLedge 1.9 / 5.3, ParrotLedge 8.7 / 9.9; 213 LiveBull
  3.5 / 3.5, PlantCarnivore 8.2 / 12.8, Tortilla 1.5 / 4.0, Pinata 6.8 /
  12.5, CementBath 9.25 / 28.5. The video's spans put a station's time on
  its neighbour (208's platform in the shoe machine's span) and hold the
  walk the port's geometry does not have: the PC's walk step
  (fcn.10009215, one axis a tick, the vertical first at mg0 / mg2 3 px)
  runs over the level.xml geometry through door pairs whose points the
  path builder fcn.10009489 lays and which is not read yet (read
  2026-09-30: fcn.10009489 is the walk step's check against the room's
  other actors, the door pairs the route's, fcn.1000a421 — "207's
  shell" below). The switch to
  the code's stays waits for that walk: carried alone they would shorten
  every Season 2 lap by about a fifth. — Done 2026-09-23 with the walk
  (the entry below): the profile takes the code's stays on 203, 208, 209,
  211, 212 and 213 (pc_durations_s2.py's CODE; an item the model leaves
  untimed — 209's fire fakir behind its untimed `spit`, 213's picnic
  behind its polls — and the other levels keep the video's), and the
  video's are re-derived against the port's idle laps with the PC walk,
  so the walk they take off is the PC's. Against the code they now agree
  within about a second where both exist: 203 bicycle 8.3 / 8.5, melon
  3.2 / 3.6; 208 elephant 5.7 / 5.6, bowl 4.7 / 4.9; 209 coal 3.8 / 4.1,
  ice cream 9.5 / 9.9, second shoe 2.0 / 1.8, Taj 10.0 / 11.7, cow 13.0 /
  15.4; 211 rod 6.3 / 6.75, boat 8.5 / 8.8, jacket 5.7 / 6.6, gear 6.8 /
  5.7; 212 throne 7.0 / 6.75, whip 5.2 / 4.9; 213 plant 7.3 / 8.2,
  tortilla 1.3 / 1.5, pinata 5.8 / 6.8 — what is left apart is where a
  span holds its neighbour's time (208's platform 0.5 + shoe 10.7 against
  12.1 + 4.25, 212's bull 19.0 holding the bench's 12.5 and its own 5.0)
  or a wait the video's lap carries (213's cement 18.8 / 9.25).
- *Season 2 walks (2026-09-23, read in GameLogic.dll and carried).* The
  GoTo (fcn.1000a711) routes over the rooms with the path finder
  fcn.1000a421 / fcn.1000a12d: a Dijkstra whose hop costs the Manhattan
  distance from the node's point to the near door's `<actor>` hotspot
  (fcn.10049e01) plus the <neighbor> record's `costs` (500 on all 125
  records), the hop into the target room the far door's distance to the
  target as well; a room is entered at the far door's hotspot, the open
  list is kept sorted with a new node before the equal ones
  (fcn.1000a097), and the door between two rooms is the first record that
  names the next (fcn.1004ca13). A door pair is one step (vtable
  0x100ab1b8, 0x10003a19): the walk to the near door's `<actor>_in` in the
  near room (fcn.10003130), then — out of every room (fcn.10049467 and
  fcn.10041ad0 with none) — a movement straight to the far door's
  `<actor>_out` (fcn.100037f8 → fcn.100090bd), or where the near door has
  an `enter` action for the actor (211's cabin, 212's and 213's
  topright/midright, 214's bridge: the mobile's back doors) its `enter`,
  the placement and the far door's `leave` (fcn.10003647, fcn.10003236);
  the far room is set at `<actor>_out` (fcn.10003454) and the step's last
  movement brings the actor down to its floor. A movement steps one axis
  a tick at the gait's records (fcn.10009215: mg0 / mg2 3 px up and down,
  mg1 / mg3 8 px along for the neighbour, the Mother and Olga, Woody 6 /
  17; nothing writes the stair gait 7) through the waypoints of
  fcn.10009177: off the floor line and off the target's x down or up to
  the floor, along it, then straight to the target — so every station
  whose `<actor>` hotspot sits off the floor costs a run each way (213's
  picnic 85 px, 29 ticks), and a stair pass is 285-395 px at 3 px a tick
  (208's bazar to the Taj 132 ticks, 11 s, where the mobile's climb took
  ~3 s). tools/pcref/lap_model_s2.py times the untricked laps with it:
  203 105 s, 208 85.5, 209 104, 211 85, 212 124, 213 123 against the
  video's 84-112, 86, 97, 85, 113, 136. Carried (tools/pcref/
  pc_walks_s2.py; `Pawn._pc_pass_pace`, `_pc_hop_steps`,
  `_pc_departure_step`, `_pc_station_route`): each Transition and back
  door carries its pair's PC pass per pawn (PCPass: the `in` run, the
  straight movement or the two clips, the `out` run, in px of the PC
  scene; the room map is the geometric one the door graph confirms on all
  14 levels), and the port's hop stands the `in` run at the near door,
  walks its complex steps through the transfer at the pace that lasts the
  straight movement (the zone flips there, at `<actor>_out`) and stands
  the `out` run beyond it; a back door's climb, strips and descent last
  the `in` run, the two clips and the `out` run. Each routine station of
  the neighbour, the Mother and Olga carries its PC object's hotspot
  height (PCApproach, 112 by the level scripts' GoTo / DoAction
  targets): the mobile's climb to the item lasts the run up or down, a
  station the mobile scene keeps on the floor stands it out before the
  use, and the walk away takes the run down first (the floor step
  BuildPathToTarget inserts, or a stand) — none between two stations at
  the same PC x. A walk from one station to another takes the PC's
  route (the Dijkstra from hotspot to hotspot, precomputed per pair): the
  mobile's Helpers.GetShortestPath (1 a hop, ties to Mono's qsort) takes
  39 of the 338 legs through the other side of a ring — 210's basket to
  the shop went through the beach (24.7 s) where the PC goes through the
  bar (17.3). (Woody's own runs, the routes of the other walks and the
  detection over a pass: the entries below.)
  2026-09-24: the `out` run had never been stood — `Pawn._next_step` read
  the hand-over (`pc_after_run`) from the step it had already cleared —
  and the floor between the doors and the stations was the mobile scene's
  length at the floor record, the passes capped at that record ("no pace
  beats the gait's floor record"); where the mobile's complex steps dip to
  a corridor and back (208's Zone02 door: 3.8 u for the PC's 230 px, 29
  ticks) the cap made the pass 1.4 s long. All three are the PC's now: the
  hop stands the `out` run; the straight movement lasts its ticks whatever
  the mobile path's length; and a stretch of floor between two points the
  PC data places — the station the walk leaves or goes to (PCApproach
  `x`), a door's `<actor>_in` it walks to or the far door's `<actor>_out`
  it comes from (PCPass `xi` / `xo`) — lasts the PC's |dx| at the gait's
  record over the mobile steps between them (`Pawn._pc_floor_marks`, the
  PC px per stretch; 205's mat to the table is 359 px, 3.75 s, where the
  mobile scene has 2.1 u; 208's elephant to the shoe machine 121 px for
  1.8 u). A station is left from its hotspot, whatever the mobile clip did
  to the pawn's spot (205's table +0.4 u, 212's bench), or from where its
  actions' `<translation>`s leave the actor when a GoTo follows them
  (PCApproach `tx`, lap_model_s2.code_moves: 205's skiing 400 px left of
  the skis, 4.2 s back to put them away; 209's coal walk 190 px on — not
  where the step's parts go on without a GoTo, nor after a `leave`). A
  station is the object its step's GoTo goes to (pc_walks_s2.py
  STATIONS, checked against the lap model's GoTo targets): 212's ledge
  step walks to the cliff (0x100353d2-0x100353f5; the parrot until
  2026-09-27, when the GoTo's target was first read — below) and plays
  the cliff's `enter` and `use`, the water's and the water exit's from
  there, so both mobile ledge stations are the cliff's (the same-object
  snap between them); 209's shoe step
  puts the shoes on the mat and enters the curtain from it, so the Taj
  is the shoe mat's; 204's jade step walks to the jade, not its dummy
  (67 px).
  2026-10-10: the pieces' time. Each piece — the hop's straight part, a
  floor stretch, a timed step (the run down from a station) — had walked
  one pace over its whole mobile length, so it ended where its last
  step's arrival test passed (`mag <= _min_dist`: 0.03 u at a point, an
  item's use distance or a walk-up item's use height) and spent a frame
  with no move on each step's test: a frame or so a piece either way
  where the scene's path is long, most of the ticks of a stretch it has
  little length for. The pieces walk the path still left to their end's
  test over their PC time still to run (counted on their walking frames),
  a frame a step early, and hold the rest at their end (`Pawn._pc_aim`,
  `_pc_rest`; Season 1's legs the same way, `_pc1_pace`): 210's run to her
  chair is walk_span's 59 ticks piece by piece (2 + 13, the door's `in`
  run 7 + 2, the stairs 22, the `out` run 3, 9 + 1) where it had been 56.8
  — its last stretch, 147 px over 0.034 u, cut by the call's 0.01 u use
  distance to 6.4 of its 9 ticks —, and 213's last stretch to the picnic
  (55 px over 0.065 u at the item's 0.04 u) its 7 ticks where it had
  walked 3. E13's piñata, bull ride and tub -0.17, -0.12, -0.19 s since
  (-0.40, -0.34, -0.39), E10's spans after the call -0.25..-0.40
  (-0.48..-0.65); the other levels within 0.05 s of before (a timed
  step's frame: 208's first two icons 0.05 earlier, 209's 0.03-0.08
  nearer).
  The idle laps against the model's walks (walk_ticks, the translations
  in) per leg: 203 +0.1..+0.3 s, 205 +0.1..+0.3, 208 +0.1..+0.2, 211
  +0.1..+0.2, 212 +0.1..+0.3 — and three exceptions with their reasons:
  209's shoe mat and curtain are one spot of the mobile scene and 52 px
  with the runs up and down on the PC (3.1 s each way the port does not
  walk; the lap agrees within 0.7 s all the same), 212's whip to the
  cigars +2.5 s where he stood at the door while the Mother passed it
  (the mobile's IsOtherPawnPassing wait — the PC's own claim below),
  213's bull controls' poll on Olga (not modelled).
  The door claim (read the same day): the door-pass step waits in its
  first state while its door carries flag 8 (0x10003c54, fcn.100450dc),
  sets flag 8 on both doors of the pair as it starts (0x1000339d) — the
  walk to the near door's `<actor>_in` comes after — and clears it when
  the far room is set at `<actor>_out` (fcn.10003454 -> 0x100033d4; the
  step's cleanup 0x10004169 too). So a pair is held from the moment an
  actor's pass starts — at the near door: the route pushes the pass only
  once its movement to the door's `<actor>` hotspot is done (0x1000aac2
  tests the point; fcn.1000901b at 0x1000ab8d, else fcn.10003d50 at
  0x1000ab17) — and the next actor stands at the door until it is free;
  every actor's GoTo, Woody's included. (Read until 2026-10-04 as held
  from the moment an actor sets off, the next standing where it was: E12
  has him walk from the whip to midright's door and stand behind the
  Mother there, 180.5-185.25, and E13 has him follow Olga from the picnic
  to the bottom door.)
  Carried (`Pawn._pc_claim_marks`, `_pc_claim_pair`, `_pc_release`;
  `Door.pc_claim`): the step that brings the pawn to a door with a PC
  pass claims its pair at its arrival or stands there (the stretch's first
  step did until 2026-10-04), the transfer (a back door's
  placement) lets it go, a new path aborts it, and a pair whose holder
  has dropped its path is free; the mobile's IsOtherPawnPassing waits
  (Door.PassingPawnTransitionNFH2, Door.PassingPawn) give way to it on
  the doors with a PC pass. The harness reads the same (the floor
  stretches in its ETAs, a held pair in its gate and its flee). The plans
  of 207 (v8: the pile leads with the board), 209 (v2), 211, 212 (v6)
  and 214 (v3) were re-timed to the walk; all 28 levels rate 100 again,
  Season 1 and the mobile regression byte-identical. The laps:
  203 106.8 s (model 105.2), 205 112.5, 208 86.6 (85.5), 209 107.4
  (106.7), 211 85.2 (85.3), 212 127.2 (123.8), 204 92.5, 207 105.5, 210
  99.7. The translations of the tricked actions are carried since
  2026-09-24 (PCApproach `txt`, lap_model_s2.code_moves_tricked: the
  station's step run again with the tricked variants of its IsVariant
  pairs shown): 207's crayfish splash -154, 214's manipulated pistol +95,
  209's hot coal a placement (its walk_fuel +110 then the coal's enter
  and leave: 0); 201's puddle, a two-way station, takes its slip's
  hotspot per visit (`neighbor` 1020 for the slip, +80; `neighborleft`
  1130 for the left slip, -100 — PCApproach `x` and `tx` per visit,
  pc_walks_s2.VISIT_HOTSPOTS; the tutorial sets the visit by the prime
  the mobile's toggle plays next). A two-way station's tricked
  visit takes its side's tricked move (code_moves_tricked per visit, `txt`
  per visit: 201's soaped puddle [200, -100] where the slips move [80,
  -100]; 2026-09-24). 203's stage crash moves him +30/+10 inside the
  stage, whose `leave` then places him at its hotspot as the untricked
  speech's does: no move to carry. Woody's own: his action's
  translation on the object, the action the inventory the mobile item
  takes (208's chalk_sponge on the elephant's line, -45 px over its first
  tick) — PCApproach `tx` on his side (pc_walks_s2), his next walk leaving
  from there (`Pawn._pc_arrived`, the same departure as the neighbour's);
  the only one the data has (201's soap and 214's swiffer had been read
  across a self-closing object's end).
  The walk's job boundaries (2026-09-27, read in GameLogic.dll and
  carried). The actor's queue is a stack (the list's front, fcn.100082d8 /
  fcn.100081c6) whose runner (fcn.100492a8) updates the top and goes on
  past every job that is done in the same tick (0x10049338-0x10049386),
  and every job of a walk is pushed with a first run (fcn.10049246, push
  1): the step returns once fcn.1000e3e0 has pushed the GoTo
  (0x1001e0ce-0x1001e0d5, no first run) and runs again when it is done;
  the GoTo's first update pushes the route (fcn.1000a4aa, vtable
  0x100ab688, update 0x1000a80c; 0x10007504), the route its movements
  (fcn.1000901b: to the near door's `<actor>` hotspot, 0x1000ab8d, and to
  the target, 0x1000ac45) and the door pass (fcn.10003d50, 0x1000ab17),
  the pass its own (states 0 and 2: the walk to `<actor>_in`, fcn.10003130,
  and the straight movement, fcn.100037f8, or the enter and — state 3,
  fcn.10003236 — the leave). A movement (vtable 0x100ab4f0, update
  0x10009a90) steps on every update, its first included (fcn.10009889 ->
  fcn.10009215), and is done in the update of its last step (the target
  tested after the step, 0x10009a55): the next job's first step shares
  that tick. State 4 (fcn.10003454) sets the far room and pushes, without
  a first run, a movement back to the far floor line with x kept within
  it (0x10003544-0x100035ba, +0x31 set: x first at `<actor>_out`'s y,
  then y — fcn.10009177; its test against L"fro" matches no room), and
  the pass is done in the tick that movement is; the route's arrival makes
  the GoTo set +0x14 in its tick (0x10007670), the GoTo is done on its next
  update (0x10007409) and the step, run again, pushes its sequence without
  a first run. So a walk's first step is the GoTo's first tick, and the
  element after it starts two ticks after the arrival — `step_ticks` had
  a GoTo tick before the walk (3, now 2) —, the walk to `<actor>_in` and
  the straight movement start in the ticks the movements before them end
  (-1 each), and the next movement in the tick the run back ends (-1):
  a pass is 3 ticks shorter than its runs (2 where `<actor>_out` is on the
  far floor, 1 where the near `<actor>` hotspot is `<actor>_in`; a back
  door's with its enter and leave 2, or none), and the run back goes along
  x first where `<actor>_out` lies beyond the far floor line (25 passes of
  212's and 213's bottom doors: 10 px at 8 before the climb, the far floor
  starting there). Carried: PCPass `jt` [`in`, straight, `out`] per pawn,
  `nb` (the `in` run split at the near `<actor>` hotspot, each part its own
  ceiling), `ox` and the clamped `xo` (tools/pcref/pc_walks_s2.py;
  pcprofile.s2_pass_ticks, world.pc_pass_piece), the lap model's walks by
  `walk_span`; the stays one tick shorter per walking step
  (lap_model_s2 step_ticks), the model's laps 0.6-2.3 s shorter (203 105.6
  s, 208 85.7, 209 107.6, 211 85.7, 212 126.2, 213 124.3, 214 90.8, 202
  88.3). With them the idle visits the video's stays are paired against
  were re-measured (scratchpad s2_idle_visits.json, the 2026-09-23 file
  had outlived the walks since): 213's picnic stay 12.8 -> 10.8 s (the
  port's walk to it 18.2 s, not the file's 16.2; the code's 12.83 since the
  same night, "213's picnic" below: 18.2 s is the port's first lap's walk,
  its later laps' 16.3), 206's chair and pillows
  +0.1 and +0.5 s. And the tricked flows are on the lap's clock
  (lap_model_s2 `_flow`): `_step_parts_split` ran station_ticks on each
  event alone since the elements' ticks came in (2026-09-25), so each
  part took a step's tick of its own and the instant elements and the
  steps' starts none; now the flow's step takes its start (2 where the
  row's step walks, `LAP_WALKS`), the instants a tick each, a step of a
  continuation its own start (a ('STEP',) mark where the flows are
  joined), the repair runs to the instants right after it (the trailing
  SWITCH): the stands and credits move by 1-5 ticks, the repairs by one.
  What the SHOUT's step plays after its repair and the instants right
  after it — or after the SHOUT where it has none — before its next step
  takes over is stood (lap_model_s2 `_shout_tail` -> PCShoutTail,
  PCShoutTailLinked; World's S2 reaction, `tail_s2`): the SET of most
  SHOUTs, 1 tick, the SET and SWITCH of 203's melons, 204's hot dog and
  212's cigars, 2, 212's ledge 3 and 4, 210's turban shop's take3, 1.25 s,
  and the kid's `laugh` after 205's sand lion's repair, a DoActions job
  in the neighbour's sequence, 7.58 s — the port had gone on after the
  shout or the repair. (The laugh is the kid's: read 2026-10-03, the step
  pushes it onto the kid's queue, 0x10024426-0x1002443e, and his own
  sequence onto his, 0x100244c4 — no tail; "Other actors' jobs" below.)
  The GoTo's own argument (2026-09-27): the lap model's walker took the
  step object loaded into ecx for the thiscall (`mov ecx, [ebp-X]` right
  before `call fcn.1000e3e0`) for the object's name, so nearly every
  step's GoTo read `$0x..` and the lap's walks fell back on the step's
  IsVariant pick or its DoActions' object — 203's toilet step walked to
  the toilet paper, 85 px short of the toilet it goes to
  (0x10033e6e-0x10033e8e: groundleft_toilet), 212's ledge step to the
  parrot, 211 px short of the cliff (0x100353d2-0x100353f5) —, and
  step_ticks compared those names: two steps whose GoTos took their names
  from the same stack offset counted as one place (a tick short). Read
  since (`this_k`; a name put in its slot through edx too, 205's put
  step: beachleft_waterski_guarded, 5 px above the ride's
  beachleft/waterski — PCApproach `x`/`px` per visit, pc_walks_s2
  VISIT_OBJECTS): the model's laps 203 107.5 s and 208 87.2, the port's
  idle laps' own (107.5, 87.2), 212 130.3 with the cliff (the ledge's
  stations the cliff's, pc_walks_s2 STATIONS), 209 107.6 (the port
  108.2); a tick more on the stays of 203's microphone, 205's rockets and
  sand lion, 212's whip and cigars, 213's tortilla, one less on 210's
  basket and elephant.
  A hideout's leave places the actor (2026-09-27): fcn.10006c2e's job
  (vtable 0x100ab334, update 0x1000690a) joins the actor's name and "out"
  (fcn.10049057), looks the hotspot up on the hideout (fcn.10049e01) and
  sets his position there (fcn.100418f6) before its `leave` DoAction plays
  (0x1000699c-0x10006a8e) — the next walk leaves from the hideout's
  `<actor>_out`, not from the station's hotspot (a hideout without one
  would place him at its own position, fcn.10049a08's (0, 0): none of the
  neighbour's in a lap). Carried (lap_model_s2 `_leave_place`,
  `code_places`, `code_places_tricked`, `code_places_linked`,
  `TRICKED_PLACES` -> PCApproach `tx`/`dpx`, `txt`/`dpxt`, `txtl`/`dpxtl`;
  world `_pc_arrived`): 212's ledge leaves the
  water exit at 1155/1094, 265 px left of the cliff and 44 below the floor
  (the model's lap 128.2 s); 209's hot coal's tricked visit 293 px right
  of the coal (read as 0 until then); 212's tricked bench 75 px right of
  the bench; 210's hedgehog chair 47 px left (back at the chair since
  2026-10-04: the GoTo element before its repair); 209's curtain puts him 1 px
  off the shoe mat, 213's picnic 5 px left and 10 up (the model's lap
  124.0 s). 213's tricked picnic was left out until the picnic was read
  (the entry below): out of the water at its `beat`, 200 px right.
- *213's picnic (2026-09-27, read in GameLogic.dll and carried).* The
  picnic is a meeting: his tortilla step posts `boat` to Olga as he
  arrives there (0x100386ad, fcn.1004000a), her script's latch (+0xc,
  polled by 0x100393ee) sends her to the picnic (0x100392f2: its GoTo and
  her `enter`), and her `enter` carries behavior="boat" for him (me_c2
  objects.xml); his picnic step, at the picnic, polls its own latch (+0x18,
  named `boat` by the constructor 0x10038ccf; fcn.10013269 reads and
  clears the byte fcn.10013319 sets when a behaviour of the latch's name
  arrives) before its `enter` and `leave`, and his `leave` carries
  behavior="leave" for her, on which she leaves the boat (0x100391cc,
  latch +0x14). The latch keeps a behaviour that comes early: on the
  video's laps she is in the boat before he is there (the spans 37-65 and
  192-220 s, 29 s each, are the model's walk from the tortilla, 16.4 s,
  and his `enter` and `leave`, 111 + 41 ticks with the step's 2: 12.83 s),
  so the stay is the code's 12.83 s — the video's 10.8 of the same day had
  taken the port's first-lap walk, 18.2 s, for the PC's. The tricked
  picnic (picnic_manip shown by the termites) plays the camera, the crash
  (`enter`, 103 + 2 ticks; the record `picnic` at 46), the `leave` (no
  clip: 2 ticks), the water's `enter` and `leave` (2 and 19: out at its
  `neighbor_out`), hides the manipulated picnic, walks to the water's
  `beat` hotspot — a GoTo the step appends to its sequence itself
  (fcn.10007a10 over fcn.1000ef28, 0x10038516; the GoTo's +0xc names the
  hotspot, its update looking it up by that name, 0x1000741c-0x1000744d),
  10 ticks up — and plays `fear`: 143 ticks from his arrival. The step
  after it (0x10038221) shows `o_hurt_n` and waits for `olga_fight` (its
  latch +0x10), then SHOUT 1 and the camera back. Olga, on his `leave`:
  her own `leave` (2), the second water's `enter` and `leave` (2 and 39),
  then fcn.1000eb19 -> fcn.1000e601 walks her to his x less 50 px
  ([0x100cc814]) on her side — from water2's `olga_out` to 1125/1072, 54
  ticks — and pushes the generic `fight` (43): its first update 68 ticks
  after the end of his flow (the offer's tick, her step's own, her 43
  ticks of parts, the GoTo pushed and done without a first run). Carried
  (lap_model_s2: PAIRS, TRICKED_CONT 'fight', FIGHT_BEFORE, run_step
  `latch` for the rows the lap passes as polls, the GOEL element timed by
  `walk_span` from the position the flow tracks — the GO's hotspot, the
  leaves' `<actor>_out`, the translations): PCUseSeconds 12.83,
  PCUseSecondsTricked 11.92, PCCreditAt 4.08, PCShout 1, PCShoutTail 0.08,
  PCHitSeconds 3.58 and PCHitAfter 5.67 (World.play_angry calls her run
  after it), PCApproach `tx` -5 / `dpx` 75 and `txt` 200 / `dpxt` 22. The
  port's tricked picnic then leaves him for the pinata 23.67 s after his
  arrival, the code's 23.75 (the SHOUT's first update two ticks after the
  fight's end, the shout2 28, the camera 1); the remaster's crash stays at
  the picnic and her walk is the port's (from the boat, 0.2 u: within
  reach at once on the plan's run, runs/p213picnic2).
- *Other actors' jobs, a walk out of a hideout (2026-10-03, read in
  GameLogic.dll and carried).* A step can build a job for another actor:
  it finds the actor by its name (fcn.1004ba02) and pushes the DoActions
  job, or a sequence it has built for it (fcn.1000aeb8, its elements
  appended by fcn.1000ae19), onto that actor's queue (fcn.10049216 with
  the actor for `this`) — and its own steps go on. 208's platform step
  pushes the fakir's `play` onto the fakir (0x1001ef75-0x1001efc4) and
  runs its next step itself in the same tick (0x1001eff3), the stop step
  his `stop` (0x1001e8d5); 202's dive step the kid's dive, switch and run
  ashore (0x100220a1-0x100221e3); 205's sand lion step the kid's `dirt`
  or `laugh` (0x10024426-0x1002443e) and the next step his rebuilding
  (`build`, 290 ticks, 0x10023e2c-0x10023e81); 204's gong step the
  Elvis's camera and `use` of the gong (0x10031efb-0x10031ff9). The lap
  model had counted these jobs as the neighbour's: the fakir's 4.25 s at
  the platform, the kid's 16.8 s dive, the kid's 24.2 s rebuilding and
  8.5 s dirt at the sand lion, the kid's 7.58 s laugh after its tricked
  repair (PCShoutTail). Where the job's record posts him a behaviour he
  waits for it: the gong's `use` is the Elvis's with behavior="gong"
  behavioractor="neighbor" (cn_c1 objects.xml), and the idle step after
  it (0x10031b70) waits on its latch — its camera tick and its 44 ticks
  stay his. A step can also build a sequence for another actor with the
  builder API: fcn.1000ee93 set up with the actor fcn.1004ba02 found, its
  elements appended by the builder's calls and pushed onto that actor's
  queue by fcn.1000eec6 — 214's pistol step builds the Mother's the deck
  chair's `die` (the `shot` of her in it, 125 ticks; 0x1003ab70-
  0x1003ab98, 0x1003ad04-0x1003ad3f): his tricked stand is the pistol's
  crash alone, 8.42 s where it had been 18.83. A co-actor's fight starts
  with her first move two ticks after his part posts her behaviour (the
  offer's tick; her step pushes the GoTo without a first run), where the
  port had started her run at his stand's end: PCHitAfter 0.08 s for 204's
  rickshaw and 214's shower and bouquet, 0.17 for 214's pistol (the post
  the crash's end, the stand's own). A walk that starts inside a hideout leaves it first: the
  route's first update finds the actor's hideout (fcn.10049190) and
  pushes the hideout's leave with a first run (fcn.10006c2e,
  0x1000a840-0x1000a87e), the path from its next update — the leave's job
  and its `<actor>_out` before the walk (208's platform, 35 ticks, left on
  the way to the shoe cleaner; 202's sea, 21, on the way to the bridge,
  whose clips had it already). The two steps that call their next one
  themselves (208's 0x1001eff3, 210's 0x100197ac) build no sequence of
  their own: a tick less. 208's lap by code 86.0 s (the video's shoe
  machine to shoe machine, 9 -> 95 s: 86; its 35-s shoe span is the walk
  from the platform, 27.9 s, the platform's leave, 2.9, and the use, 4.5);
  IndianPlatform 11.42 s (was 12.67 with the fakir's and no leave),
  ShoeMachine 4.58; 205's OlgaMatBeach 6.5 (the rebuilding step's own
  tick), its sand lion's PCShoutTail gone; 202's lap 73.2 s (the video's
  70-94, his wait for Olga's sub not modelled), its stays per clip as
  before.
- *A tricked visit over two steps (2026-10-03).* The tricked stand is
  the flow from the visit's arrival to its SHOUT; where the visit's first
  step plays the same with the trick in place and its next one does not,
  the first leads the flow (lap_model_s2 code_stays_tricked): 212's bench
  — the manipulated bench's `enter` and the 60-tick `sleep` bar, then the
  leave step (0x1003613a) with the red bull woken, the bench's `leave`
  (25 ticks), the bull's `crash` (31, its record `red_bull` at 21), SHOUT
  1 — stands 10.92 s with its credit at 10.08 (the leave had been
  nameless and the stand unknown: the port had paced the remaster's
  clip). A continuation's own parts before its SHOUT stand with the
  tricked stand where the port has no mechanism for them (TRICKED_CONT's
  'stand'): 204's gong, the gong's `leave` in 0x10032f52 before SHOUT 3,
  5.5 s where it had been 5.25. 210's elephant pays in Fifi's own
  job — bar/elefant's `dogattack_bat`, actor fifi, its record at 5 ticks
  (in_b2 objects.xml) — which her script starts (the step round
  0x10018239 tests her animation against `inv`), not his flow (his
  `put1`, the camera and his `fifi_bat`, 9.5 s to the Mother's fight):
  its PCCreditAt was the remaster's until her script was read — read the
  same night: her step waits while she is `inv`, his `put1` shows her, and
  her sequence's first element is the attack, the tick after the offer's
  (lap_model_s2 CREDIT_BY): PCCreditAt 1.83 s. The same sequence's `fall`
  posts `crash` to the Mother as its job ends, 98 ticks after his `put1`'s
  end: her first move a tick after his stand's (POST_BY, PCHitAfter 0.08).
- *206's lap by code (2026-10-03, read in GameLogic.dll and carried).* The
  level script's constructor (fcn.1002f1bb) starts at 0x1002f15a: the
  camera on him, then 0x1002f11d waits for the Mother's `call` (the latch
  +0x14) — the pillow lesson (0x1002f082-0x1002e926, the latches `call`,
  `order`, `mother_fight` and `tutorial`: the pillows fetched for her deck
  chair until the fart-bag pillow hurts her, SHOUT 1) —, and 0x1002e926
  goes on to the lap from 0x1002e63c. That lap is the mobile's loop from
  its selected index (Level206's ActionSelectedIndex 4, LoopFromSelectedIndex;
  the deck chair and the pillows before it are the lesson's), station for
  station: Fifi off her used blanket, onto the ramp and loaded, the harpoon
  taken, the bear shot, the harpoon put back, Fifi taken at the ramp, put
  down at the dumbbell for Olga's marvel at his workout and taken again,
  put back on her blanket, the dynamite — the bag's `take` (0x1002caa1)
  and the next step's reling (0x1002c674: its GoTo walks him on, 86 px,
  12 ticks, then the lookaround and the fishing). The profile had timed
  the lap's stations by the mobile's clips — the video's bubble spans are
  the lesson's there — and the port's lap ran 105.3 s; by code 118.5 s
  (lap_model_s2 PAIRS, per visit: DogFifi 1.5 / 1.58, LaunchPad 2.42 /
  6.0 / 1.17, Harpoon 1.58 / 0.58, FifiWeightsDrop 1.25, Weights 6.92,
  FifiWeightsGrab 1.0, DynamiteBox 16.17 with the walk between its steps,
  `_visit_walks`), and his next walk leaves from the reling (`tx` 86,
  lap_model_s2 code_places); Fifi's take at the ramp walks to
  bottomleft/fifi, 5 px left and 5 higher (pc_walks_s2 VISIT_OBJECTS). The
  tricked dynamite (the adhesive's: 0x1002c550, the reling's `explode`,
  SHOUT 1) walks there too — 15.5 s, credited at 10.08 (14.5 and 9.08
  without the walk). The lesson stays the mobile's: its opening DogFifi
  visit (Level206's action 0, where the PC's neighbour stands waiting for
  the call) keeps its own length ahead of the cycle of the lap's values
  (PCUseSecondsLead, pc_durations_s2 LEAD_OWN — gone the same day with the
  PC's own lesson, below).
- *206's lesson (2026-10-03, read in GameLogic.dll and carried).* The PC's
  206 opens with a lesson of its own, which the remaster retold:
  GameLogic.dll runs three scripts over it — the invisible `aux` actor's
  director (fcn.1002b64d: its steps 0x1002b5e7 ... 0x1002afee, run once a
  level tick until one stores the next), the Mother's (0x1002c3af ...
  0x1002bb39) and the neighbour's (0x1002f15a ... 0x1002e926) —, which
  hand each other `call` and `order` (generic/objects.xml: the Mother's
  callneighbor and order, behavior= on him), `mother_pillow` (the chair's
  give, on her), `mother_fight` (the fight) and `tutorial` (fcn.1004000a),
  each waited for on its latch (fcn.10013269). The level starts him
  laughing at Fifi (level.xml: `laughleft` at topleft/fifi's 550/340) and
  her by her chair (220/380), and the director shows step1. Her first step
  walks her to the chair's `mother` hotspot (26 px up at 3 a tick), the
  next one's builder pushes the chair's leave — done at its first update,
  she is not in it (0x10006945 -> 0x10006ab7) —, pillow_slip (61 ticks)
  and callneighbor (21). His 0x1002f11d waits for the call, 0x1002f082
  runs him to the chair (gait 2) to wait for her order, which her
  0x1002c1d9 plays once he stands there (fcn.1000e172; 18 ticks);
  0x1002ef9e runs him to the pillows (take, 17), 0x1002ee4d back to the
  chair (give, 17: `mother_pillow`) and the camera off, 0x1002ed50 walks
  him to Fifi to wait (his `wait`). Her 0x1002c183 waits for the pillow,
  0x1002c09b tells the director and sits in the chair (fcn.1000ea30: the
  enter, 18; 0x1002bf25 its `look`) until the director's `tutorial`. The
  director: step2 and the toy box marked; the fart bag held (fcn.1002b0d9
  -> fcn.10049cec) -> step2a and the pillows; pillows_manip present
  (fcn.1000ec67) -> step3 and the vent pipe; Woody in the lower deck
  (fcn.1000ed06) -> step3a; Woody in a hideout (the level's slot 0x18,
  fcn.10040946 -> fcn.100450dc: the actor's flag 4) -> `tutorial` to her
  and to him, step4; her `tutorial` after the fight -> step5, until Woody
  leaves the hideout (0x1002afee closes the box). Her second call: the
  leave (22 — she is in the chair now), pillow_slip, callneighbor; his
  errand to pillows_manip (the take, the switch back, 0x1002ec4c) and the
  give; her `fart` in the chair (41 ticks, the fartbag record at 15: the
  coin), her fight on him (fcn.1000eb19: to his x less or plus 50,
  fight_neighbor 40, `mother_fight`), his 0x1002e926: SHOUT 1, the camera
  off, the lap from 0x1002e63c. The remaster's lesson is another: Woody
  frozen until the neighbour's opening errand ends; that errand the
  stations' own Urgent visits, without her call, her order after his
  give; his hold an in-game MoveOnly to Zone04; the fart bag paid at his
  tricked chair visit and her fight before any fart; no step3 or step3a
  (the hiding place's text). Carried under the profile
  (runtime/tutorial.py TutorialPC206, the overlay's PCTutorial from
  tools/pcref/pc_tutorial206.py): the three scripts step by step on the
  level's ticks, their jobs the mobile pawns' clips paced to the PC's job
  ticks, their GoTos the pawns' walks to the stations' PC hotspots, a post
  offered on the tick after; the bubbles' icons (the routines'
  `pc_bubble`, fcn.100422a5: `mother`, `get_pillow`, `bring_pillow` —
  m_hurt_n has no remaster texture); the camera on him from 0x1002f15a to
  his give and from the director's `tutorial` to his shout; DogFifi primed
  at the start (the mobile's opening visit is its prime leg, LaughLeft —
  the PC's start pose —, and its first prime's DogFifi arm swaps the later
  primes to FifiPutLeft); the routines frozen until the lap — his from the
  mobile's selected index (DogFifi's take), hers the mobile End1's with
  its Hold2 surgery (the chair's look a single: her loop after the lesson
  the mobile's, as before). The director's gate on the fart bag held is
  the PC's own: a bag put on the pillows before step2 leaves it waiting at
  0x1002b51c for good.
- *Season 1 walks (2026-09-26, read in game.exe and carried).* The GOTO
  step (vtable 0x4e19e8, update 0x44a7b0) pushes the walk job (vtable
  0x4e53d0, update 0x475c80) with the run-now flag 1 (0x44a970), which
  leaves the object the actor stands at first and then, over the room list
  of the path (fcn.00475b30), for each next room pushes a mover to the
  near door's standing point — the door's entity position plus the door
  type's `neighbor` hotspot (fcn.00445aa0) — and the door step (vtable
  0x4e5370, update 0x474590: the pair claimed by its flag 8, the actor
  placed at the far door's point, and one ACTION step of the near door's
  `enter` and the far door's `leave` started together, the longer timing
  it — fcn.004741e0 over fcn.00478030), and at the end a mover to the
  target's hotspot, each with the run-now flag 1: a leg's first move falls
  in the tick the one before it ends (0x4760ad). A mover (vtable 0x4e59e8,
  update 0x47cb50) moves one axis a tick at the facing's speed record:
  while x is off the target's, y first goes to the room's floor line (the
  room's point, fcn.0044bac0 on the actor's room: its path's y; the up and
  down records, 0x47cbc6-0x47cc9d), then x along it — its first move the
  record's `start` px longer when it leaves the standing animation of its
  facing (the mover's +0x14 and the name test, 0x47ccc6-0x47cd27: the
  actor's +0x3c, fcn.00445070, against `ms1` moving right and `ms3`
  moving left, fcn.00413780 — read on 2026-10-11, any standing before;
  the neighbour's mg1 8 + 8 facing right, mg3 8 + 10 facing left, mg0 /
  mg2 3 up and down with none; the runs' mr records 18 / 9) — and once x is the target's, y goes
  to the target's; clamped at the target, the arrival read in the update
  of its last move (0x47cf7f-0x47cfac); the walk job finds the path's end in the same update (0x476112 ->
  0x4761aa, done) — a mover of one move is done inside its push, which the
  walk job does not look past, and it finds the end on its next update —
  and the GOTO under it reads the arrival there (+0x15 its started flag),
  sets +0x14, pushes its follow-up with the run-now flag 1 and returns not
  done (0x44a961-0x44a99a, 0x44aaac): it is done on its next update
  (0x44a81b -> 0x44aad8) and the next case's first job runs a tick after
  that — two ticks on the arrival, three with no move (the walk job ends
  inside the GOTO's first update); a GOTOENTER's ENTER, its follow-up,
  starts in the arrival's tick (`pcprofile.s1_goto_ticks`); the
  walk job pushes a door step with the run-now flag 1 in the update its
  mover arrives in (0x476004-0x476070) and the step its ACTION likewise
  (0x474480-0x474496), so the pass starts in the last move's tick, and its
  own LEAVE of an occupied object (0x475ce6, run-now 1) lends its last tick
  to the first move (the door and the leave read so on 2026-09-27, the
  GOTO's done tick on 2026-10-01: the reading of 2026-09-27 had +0x14 for
  its started flag and the GOTO done in the arrival's tick). A walk between two raised points — two back doors' hotspots 50
  px above the floor, two stations' 30 — so goes down to the floor and up
  again, as the mobile scene's paths do on their own geometry: read on
  2026-09-27, when E13's frames put the living room's leg between its two
  back doors at ~4 s and the hall's at ~7.5 where straight lines gave 1.2
  and 4.3 (the reading of 2026-09-26 had the mover x before y, its
  comparison with the room's floor line missed). tools/pcref/lap_model.py
  times the laps with it (the steady lap, the steps at time + 2, the
  walker's arguments read along its path — the entry "The walker's
  arguments" below — the door pass as one step of its two clips,
  docs/PC_VERIFICATION.md "door transit"): 101 30.8 s (video 32), 102 25.6
  (28), 103 32.8 (42), 104 75.9, 105 48.8 (40), 106 116.8, 107 58.2 (54),
  108 92.9 (94), 109 117.8 (113), 110 55.7 (59), 111 116.2 (122), 112
  151.5 (155), 113 177.5 (191), 114 178.6 (168) — and station by station
  against the videos' bubbles within about a second on the four episodes
  read so (docs/PC_LAPS.md): E08's coffee 25.4 s against 24-25, the deck
  chair 22.1 against 21-22, the plant 22.4 against 22-23; E09's pig key
  5.2 against 5-6, the milk 18.9 against 18-19, the pig 15.1 against
  14-15, the parrot 12.7 against 12-13, the key back 14.0 against 13-14;
  E13's grinder 20.6 against 19-20, main valve 29.6 against 29-30,
  radiator 20.2, basin 20.4, second valve 14.6 against 14-15, fuse box 9.1
  against 8-9, ladder 25.1 against 24-25; E14's cups 19.9 against 19-20,
  polish 19.2 against 18-19, smoke 10.4, gun 25.2 against 24-25, hat 35.0
  against 34-35, horn 12.8 against 12-13. The laps of the videos' table
  carry Woody's doings (tricks, the pets' alarms). Carried for the
  neighbour (tools/pcref/pc_walks_s1.py; `Pawn._pc1_marks`, `_pc1_close`,
  `_pc1_leg`, `_pc1_here`, `_pc1_map`, `_pc1_item_point`, `_pc1_arrived`):
  each zone carries its PC room (PCWalkRoom: the room, its path's x range
  and floor line — the zones mapped onto the rooms geometrically, the
  house at 96 px a unit), each door its pair's two standing points
  (PCWalkDoor: the near door's, the far door's), each station item the
  hotspot its station's GOTO walks to (PCWalkPoint: the last GOTO before
  the paired actions in the lap model's first lap of the station
  tools/pcref/pc_durations.py pairs with the item — a list where the
  visits walk to different objects, 107's camera) and the points that
  walk passes through first (PCWalkVia, since 2026-10-03: the level
  class's GOTOs in the station's room with no action between them and the
  station's own — 107's statue case walks him to lir/statue before the
  footstool (its dove case, to bal/dove_free before the painting's, only
  once Woody has freed the dove: case 15 skips it while the tied dove
  `aux` sits on the balcony — read on 2026-10-11, every lap until then);
  `station_vias`, the route's point
  steps ending legs of their own, `Pawn._pc1_vias`). A walk of the port is
  cut into the PC's legs at its door steps and its item; each leg lasts
  the mover's ticks between the PC's points (`pcprofile.s1_leg_ticks`; a
  leg after a door a tick less, the last one a tick more, three with no
  move) and its mobile steps — the floor, a back door's climb and the
  descent after it, an item's climb — run at the one pace that lasts it,
  from the PC point the pawn stood at (the station it came to, the door it
  came through) or its place mapped into the room; the pace is spread over
  the mobile path as walked (since 2026-10-10: each step ends within its
  MinDistToNextMove, a back door's descent comes down at the near door's
  x where the placement lies past it — 103's mailbox leg ran 0.5 s fast and
  its bedroom leg 0.3 s slow before) and set each frame from the path
  still to walk over the leg's time still to run, so the frames the mobile
  step machine stands (a step's arrival) come out of it: the legs last
  their ticks to the frame (2-4 frames over before). A walk through the
  front door keeps the mobile's pace: the porch is the PC's `fro`, the
  street's whole path, and anc/fro has no `neighbor` hotspot. The port's
  idle laps (the neighbour alone, runs/idlefloor1, 108 with Woody in the
  wardrobe): 101 30.3 s, 102 25.7, 103 32.3, 104 77.2, 105 48.7, 106
  117.3, 107 56.8, 108 93.2, 109 118.3, 110 54.8, 111 116.5, 112 151.7,
  113 178.0, 114 179.8 — within 1.4 s of the model on every level. Woody's
  walk is carried the same way since 2026-09-27: his clicks reach the same
  GOTO (the level's command handlers at 0x440088 / 0x44014f / 0x4401fd
  call fcn.004364f0 / fcn.004368d0, which build it through fcn.0044ad10 ->
  fcn.0044abe0, vtable 0x4e19e8; the target they compute is not read
  instruction by instruction), so his legs are the movers at his records
  (mg1 / mg3 17 px a tick with `start` 12, mg0 / mg2 6; sneaking sn1 / sn3
  5 with 2, sn0 / sn2 2 — `pcprofile.S1_START_PX`) between the door types'
  `woody` / `woody_out` hotspots and the `woody` hotspot of the object his
  action takes place at (PCWalkPoint `Woody`, pc_walks_s1.py
  `woody_targets`: the trick combination's base object, the one container
  holding the item's inventory, the hideout), a floor click's point mapped
  into its room, the far door placing him at its exit offset; a sneak
  toggled inside a leg keeps the leg's pace factor, so the rest of it runs
  at the new record over the same geometry. 107's plan was re-timed to it
  (the bed from his lap-1 kitchen through his lap-2 crossing, drawing and
  camera; the upstairs pair of tricks while he is in the kitchen and at
  the statue, the bed again before he comes up): the old plan had rested
  on an alarm of the living room's pet that Woody's slower crossing set
  off and his faster one does not.
- *Season 2 routes and Woody's runs (2026-09-23, carried).* Every GoTo
  routes with the path finder (fcn.1000a711 -> fcn.1000a421), not only the
  walks between two stations: `world.pc_route` runs the Dijkstra at the
  port's walk — from the station the pawn stands at (its hotspot) or its x
  on the room's floor line, to the last step's hotspot or x — over each
  zone's PC room (PCRoom: the floor line, the <neighbor> records in
  level.xml's order with the doors' `<actor>` hotspots per pawn and the
  `costs`); on the 338 station pairs it gives the precomputed routes
  exactly. Each of the 14 levels' zone graphs has one ring, so a walk to
  the far side of it — a run after a trick, a chase, a fetch of the fixing
  tool, Woody's own clicks — now goes the way the PC's distances pick, not
  the mobile's hop count. Woody's items carry his PC object's `woody`
  hotspot (PCApproach `Woody`, 204 items: a search item by its
  InventoryItems type against the PC container's <content>, a trick item by
  the inventory it takes against the PC action of that name, a hide item
  by the `hideout` object, in the room its zone maps to — tools/pcref/
  pc_walks_s2.py WOODY, seven by hand: 212's parrot nest holds `ruby_2`,
  202's and 207's crayfish share the game object's hotspot, 208's rake and
  Fifi are the primary objects' `use`, 210's octopus is spelled so, 204's
  gong grease stands at the gong; 208's Indian magician and 209's cow have
  no PC object), so his walk to an item stands the run up to it (6 px a
  tick, 8 on average for the hotspots off the floor, to 25 for 213's
  skeleton) and his next walk the run down, as the stations' do.
- *The Season 2 catch (2026-09-23, read in GameLogic.dll and Loader.dll,
  carried).* The catch is data: generic/trigger.xml gives the neighbour
  and the Mother a `fight` behaviour on Woody, `<trigger object="woody"
  position="room" type="always"/>`, and Woody a `die` one on either; Olga
  and the other actors have none. Loader.dll's trigger parser
  (0x1000a869-0x1000a936) makes `position` room / nearobj / house the
  mode bits 1 / 2 / 4 and `type` once / always 0x1000 / 0x2000 of the
  AddObjectTriggerMsg's `flag`; GameLogic.dll files the message
  (fcn.1004fa5c: actor, actionactor, behavior, flag, object) in the watch
  table the level tick walks (fcn.1003fc90), and a firing entry starts
  the behaviour (fcn.1003f086 -> fcn.10005b94: Woody's fear, the fight,
  the respawn). Mode 1 of the predicate fcn.1003f573 is the whole rule:
  both room pointers set and equal — a pass holds none from `<actor>_in`
  to `<actor>_out` — the target placed (flag 0x20) and neither party's
  flag 4; no busy, sleep, sneak or animation term. Flag 4 is the hideout:
  the enter step (vtable 0x100ab2ec) sets it when the entered object
  carries hideout or neighbor_hideout (0x100067d4), the leave step
  clears it once its `leave` has played (0x10006ab7), and nine level
  steps — every other mask-4 call of the flag setter — set or clear it
  themselves: 202's neighbour from his arrival at the sea (0x1002248d)
  and awake on his mat at the beer (0x10022a5b), 206's, 210's and 214's
  Mother asleep and awake in her deck chair (0x1002b77b / 0x1002b9e3,
  0x10018d60 / 0x1001866f, 0x1003a1c5 / 0x10039efa), 209's neighbour from
  the shoe mat on to the curtain's leave (0x10020d0e). The catchers'
  neighbor_hideout stations — the ones the level scripts enter
  (fcn.1000ea30, fcn.1000e7f2, fcn.10006bd4) — are the ones the mobile's
  ProgressBar sleep windows sit on (202's mat, 207's towel, 208's
  platform, 209's Taj, 210's chair, 212's bench, the Mothers' deck chairs,
  pool and dressing rooms) and 202's sea; the mobile's windows are the
  bars' sequence spans and its catch had its own terms (IgnoreWoodyWhenUse,
  the blocking animations, IsSleeping, PassingComplexMove,
  DonePassingToOtherZone). Carried (tools/pcref/pc_catch_s2.py,
  `pcprofile.s2_sight`, `World._pc_s2_sees` / `_pc_flag4_tick`,
  `Pawn.pc_room`): PCHideout on 16 stations, per role the flag's span —
  the whole use, less the clips from a level step's clear on
  (BeachGetBeer, MotherLook / MotherLookLoop) and back from a `set` clip
  (MotherSleep*), 209's shoe mat kept through the Taj's use; Woody hidden
  while hiding and through his hideout's leave clip; a pawn in no room on
  a hop's steps up to the transfer (less the `out` run stood before one)
  and inside a back door's clips; the crossing check reads the same
  predicate. The driver's dodge counts the `in` run into Woody's way out
  (on the mobile he was safe from the step that heads for the stairs:
  212's Mother walked in on him there).
- *The other actors' stands.* The PC level data times an actor's action in
  ticks (`<action actor="mother" … time="120">` in objects.xml, 12 per
  second) or `auto` (its clip: the enter/leave stretches of a stand, a
  second or two — a loop's length is not in the data), so the explicit
  waits are the stands the profile can carry for the Mother, Olga and the
  rest: 212's Mother waits 11.7 s at the red bull and 8.3 s at the statue
  hideout (the mobile's MumWaitZone3/Zone4 stand 13.2 and 19.9 s) — her
  cycle becomes ~33 s and the cigar room opens more often, which is what
  takes 212 to 100 on the mobile plan. PCUseSecondsRole carries them per
  role (tools/pcref/pc_durations_others.py pairs the PC actions with the
  idle runs' stands per level by hand; RoutineAction._pc_use_seconds
  cycles per role and visit). 213's Mother keeps the mobile stands: the
  PC's 12.5 s at the water and 5.0 + 16.7 s at the statue and the flowers
  are within 3 s of the mobile's 15.6 and 18.8 (the port's one Zone05
  stand covers both PC stations), and a paced stand that Woody's trip
  interrupts restarts whole — under the carry her Zone02 visit ran 26 s
  and caught the hand trip. 208/209's dressing room, 207/210/211's pool,
  nap and sea-view loops have no explicit time and keep the mobile clips;
  214's Mother takes her script's (the reling's 80 ticks, her bar in the
  chair — "214's handshake"). (207's, 210's and 206's Mother have taken
  their scripts' since, and 208's, 209's and 211's — below.)
  By code since 2026-10-03 (tools/pcref/pc_durations_others.py ROLE_LAPS
  over lap_model_s2.role_lap): her script's lap is walked as the
  neighbour's — each station a step, its GoTo, the DoActions `use` of the
  Loader's time + 2 and the step's own two ticks (the GoTo's done tick,
  the sequence's first) — so 212's statue 104 ticks and red bull 144
  (8.67 and 12.0 s, the data's 8.3 and 11.7 before), 213's water 154 and
  flowers 204 (12.83 and 17.0 s), 214's reling 84 (7.0) and her chair's
  sit 12 (1.0 s, the step's two with the `enter`'s ten) before the bar's
  600 and the `leave` the route of her walk to the reling plays (17). Her
  213 lap is the water and the flowers alone (0x100372f0 <-> 0x100374a6):
  me_c2's statue_hideout `use` for her is data no step of hers plays, and
  the Zone05 stand had summed it with the flowers' less a 2-s walk (19.7
  s). A stand timed per clip (CLIPS, CLIPS_ROLE, ITEM_CLIPS) takes the
  step's two ticks with its first clip after the walk (the 'step' mark,
  lap_model_s2.WALK_STEP_TICKS): 202's lie-down on the mat and Olga's, her
  sub's take, 205's mat under Olga, 207's and 210's Mother into the chair
  and the pool, 210's chair under him, 213's Olga on the bull — 0.17 s a
  visit, the job's alone before; 202's swim holds its wait clip until the
  sub (its step's own ticks inside the hold).
  208's, 209's and 211's Mother by her script (2026-10-03). GameLogic.dll
  keeps a registry of each level folder's actors and their scripts'
  factories (0x10011000-0x10013fff: in_c1's `mother` 0x1001d2ec, in_c2's
  0x1001f87a, ship3's 0x1002f92e; the factory's constructor stores her
  first step). 208's are the dressing room (0x1001d1b2: the GoTo, then
  fcn.1000e7f2's 360-tick bar inside — the room's `enter`, 10 ticks,
  before it and its `leave`, 10, as her next walk starts) and Fifi
  (0x1001d030: a GoTo to the IsVariant's pick of bazar/fifi_primary,
  fifi_secondary and fifi_gone, all three at one spot, and back — the
  step's own two ticks while Fifi is there); 209's the fakir's shop
  (0x1001f729: its `use`, 120 ticks) and the dressing room (0x1001f564,
  the same bar) — the shop first, where the mobile list starts at the
  dressing room (ROLE_START: her ActionManager starts at MotherStart and
  wraps to 0); 211's her deck chair (0x1002f83f: `enter` 10, the 240-tick
  bar, `leave` 17) and the kid (0x1002f570: his `shout` for her, 14). The
  stands per clip (CLIPS_ROLE: Hide_In, the thirty MotherRoomIdle, Hide_Out;
  the Fifi stand the step's ticks; 211's sit, the three sleeps, the
  get-up and the bawl) and the stations at the scripts' objects
  (PCApproach: bazar/fifi_primary, bazar/shop, the kid's `mother`
  hotspot). Her cycles: 208 43.8-44.0 s, 209 54.3, 211 38.7-38.8 (the
  mobile stands' 41.5, 41.2 and 33.8) — the video's 43.7-43.8, 54.2 and
  38.6-38.7 (docs/PC_VERIFICATION.md).
  The go-and-enter helper (fcn.1000ea30: the GoTo, then on the arrival the
  hideout's `enter` job unless the actor is in it already, 0x1000ea90-
  0x1000eac2) had been read as neither — the lap model walks it since
  2026-10-03 (lap_model_s2 `EA30`): 204's gong step goes to the gong and
  enters it (time 0, its job two ticks) before the strike — his stand 3.92 s
  (3.67 before), the tricked one 5.75 (5.5), its credit at 3.58 (3.33);
  202's beer step finds him on the mat already (no second enter). A
  co-actor's lap is walked as a cycle, a first round setting where the last
  step leaves her (lap_model_s2.role_lap): 214's chair entered by the
  go-and-enter step 0x10039e6c before the bar step finds her in it, 210's
  and 206's Mother never leaving hers between two bars.
  210's Olga by her script (in_b2's `olga`, 0x1001bea9): the mat first
  (0x1001bced: its `enter`, fcn.1000e7f2's 120-tick bar asleep, the `leave`
  of 0x1001bb8d — 11.83 s), then the shower (0x1001ba35's go-and-enter, the
  bra put, a 120-tick wait with the bra on the rail, the bra taken, the
  `leave` — 14.42 s), 25-tick walks between: a 30.4-s cycle where the
  mobile's was 36.3 (its shower 21.2 s with a 16-s water loop, the mat's
  own sun loop 13.3) — ITEM_CLIPS the mat's own clips, CLIPS_ROLE her
  shower's, her list started at the mat (ROLE_START). The bra's window is
  the wait's 10 s: her first one falls after his wake in the chair (flag 4
  off at 14.8 s), so plan 210 takes it at her second and its chain pays a
  lap later (100 at 407.7 s).
  211's Olga by her script (ship3's `olga` 0x10031ae1): her first step
  0x10031591 goes to topleft/wcright and enters it, and the handler
  0x10031888 moves her on the behaviours his actions post as their jobs
  end (objects.xml): `bonbons` from the dish's `use` — wcright's `leave`,
  then 0x10031680 to the kid and its `look`; `roddone` from the rod's —
  0x10031770 to the reling and its `look`; `goup` from the diving gear's —
  0x10031591 again (`rodhook` from the tricked rod makes her laugh at the
  kid, `puke` from his tricked visit sends her `mad` into the fight). The
  mobile times her three stands by ActionManager.OlgaExtraAnimations,
  which clears her loops' InfiniteLoop as his routine starts the next
  action and, its first-lap capture taking the enter clip for the toilet's
  loop, loops OlgaWCEnter through every later toilet visit. Under the
  profile her stands hold on his use ends (WAITS_ROLE -> PCWaitForRole:
  OlgaWCUse until Sweets, OlgaStandUpInfinite until FishingRod,
  OlgaStandLeftInfinite until DivingGear), the juggling's three arms stand
  down, and the toilet's enter and leave take the PC's ticks (1.75 and
  2.25 s, the mobile's 2.25 and 3.25). Idle (runs/o211idle): off 0.17 s
  after each of his use ends, the leave 2.33 s, the walks to the kid 2.67
  and to the reling 2.5 (the PC's 32 and 30 ticks), from the reling to the
  toilet 4.33 (52), its enter 1.67 (21).
  213's Olga likewise (me_c2's `olga`: the constructor 0x10039439 arms
  three latches, `boat`, `leave` and `bull`, and her idle step 0x100393ee
  polls them): `boat` comes as he arrives at the tortilla (his step posts
  it on the GoTo's done, 0x10038696) — 0x100392f2 walks her to the picnic
  and enters it (olga_enter, whose record posts `boat` back to his picnic
  step's poll); his picnic `leave` posts `leave` — 0x100391cc plays hers
  (olga_leave) and 0x10039073 walks her to the bull; `bull` comes as he
  arrives at its controls (0x10037f5e) — the ride, whose record posts
  `leave` to him; then 0x10038de2 walks her to bottomright/water for
  olga_workout (where level.xml starts her) until the next `boat`. The
  mobile's juggling (the Tortilla arm clears her workout loop as his
  routine starts the tortilla — a round later —, the Pinata arm her picnic
  loop, the Olga-role arms at BoatPicnic and MechanicalBullWait) drifted
  under the profile's lap: in lap 1 she sat in the picnic from 14 s, left it
  as he walked to the tortilla and waited at the bull through his picnic;
  in lap 2 she rode at his tortilla. The profile holds her on his uses
  (Workout until his Tortilla begins, PicnicWait until his BoatPicnic
  ends, OlgaStandUpInfinite until his first MechanicalBullControls begins
  — a wait's `index`, the routine index of that visit, lets his second
  visit's mark go by), the arms stand down, the picnic's enter and leave
  take the PC's 24 ticks each (2.0 s; the mobile's 2.62 and 2.88), and her
  workout is at the water (STATIONS; the picnic before, which made her
  walk to it take no time): the walk to the picnic 5.17 s (the PC's 63
  ticks, 5.25), the bull to the water 15.33 (184).
  214's Olga (ship4's `olga` 0x1003c4e3): her first step 0x1003c19e walks
  her to topleft/bouquet (`ms2`) and waits; his `use` of the bouquet posts
  `flowers` — her handler 0x1003c37a pushes her own `wait` (30 ticks, the
  job 32) and 0x1003c2a0 then walks her to topleft/pillar for another,
  back to the bouquet after it; bouquet_manip's `use` posts `crash`, which
  sends her into the fight and the shower at once (0x1003bf93). The mobile's
  Glass and BirdPerch are those stands: the Glass loop released by the
  CaptainDoor arm (his next action's start, a round later), the perch's
  five OlgaStandDownInfinite rounds (5.8 s). The profile holds the Glass
  until his Bouquet use ends and the wait's 2.67 s more — none after a
  tricked use (`then_tricked`: a use's end mark carries whether it was
  tricked) —, times the perch as the pillar step (the walking step's two
  ticks and the wait: 0.57 s a round), and walks both at the PC's hotspots
  (STATIONS: the bouquet's and the pillar's `olga`). A held use that an
  interruption restarts — her fight on the tricked bouquet — does not wait
  again for the event that released it (`Routine._pc_wait_spent`).
  The rest of Olga's scripts stand still after one action: 201's eats at
  the buffet over and over (0x1002abfa stores no next step, so the step runs
  again as each `eat` ends — the job's 49 ticks and the step's one, 4.17 s a
  bite where the mobile's BuffetEat lasts 7.11; her `crash` on his flirt at
  the damaged buffet 2.58 s, the mobile's 4.8), 204's gets into the
  rickshaw (the go-and-enter, 2.0 s; RickshawEnter 2.5) and waits there,
  207's lies down on her mat (0.92 s; BeachLayDown 0.8) and sleeps — each
  clip at the PC's ticks (CLIPS_ROLE); 203's is frozen on both.
- *The Season 2 start (2026-10-03).* GameLogic.dll's level scripts run from
  the first tick of play: in Badinfos' run the intro card gives way to the
  level and the clock's 0:00 with the first steps' icons already up — 209's
  neighbour's fakir and the Mother's Ramschid's at 2088.47 s of
  pc_nfh2_all_720, 211's Mother's portrait at 2647.20 and her bar's green a
  second later (her chair's `enter`, 12 ticks, from the chair's hotspot she
  starts at). The mobile holds every scripted pawn 1.5 s (DelayStart,
  Rottweiler.cs:153, Mother.cs:18, Olga.cs:8) and starts it at its
  LevelLocations, up to 280 px of the PC scene from level.xml's position
  (213's neighbour), and in 206's case in another room. Under the profile
  the delay is gone and the actors start where level.xml puts them (PCStart,
  tools/pcref/pc_walks_s2.py: the zone of the room, the x, the height
  against the floor the first walk comes down from) — but 201's neighbour,
  whom the lesson's director places, and 206's Olga, a PC object with no
  script. 209's Mother reaches the dressing room's icon 12.98 s in (the
  video 12.76, the model's 154 ticks 12.83; 13.98 before), 211's sleeps
  from 1.32 s (the video 1.0; 3.32 before). Plan 208 takes its chalk before
  the cable and rushes its first rat (v3): he crosses the bazar 1.5 s
  sooner. Woody too starts at level.xml's x of his room (up to 190 px of the
  PC scene from the mobile's StartLocation: 202's shop 480 against 294,
  212's 300 against 414, 214's 1074 against 1200); the mobile's greeting
  (HelloAnimationNFH2, a second with the input locked) stays — the video
  does not show his first frames.
- *The Season 1 tutorials by the PC's code (2026-10-03, carried).* The
  remaster's Intro101-103 are the PC's tutorial_1-3 — the same rooms,
  signs, doors, items and slips — but game.exe runs each as a level class
  of its own, not as the remaster's LevelScript actions and camera
  scripts: Level_Tutorial1 (vtable 0x4e2ec8, its run 0x45b600, its trigger
  handler 0x45b4a0) and, for tutorial_2 and tutorial_3, a director on the
  invisible HAL (0x45a550 / 0x459520, their handlers 0x45a3d0 / 0x459370
  and filters 0x45a4d0 / 0x4594a0) and a script on the neighbour (0x45acd0
  / 0x459b10, handlers 0x45ae00 / 0x459eb0). Each update is a switch on the
  state at +0xc, once a level tick; a director opens with a count of 12
  (its first message on tick 15, 1.17 s — the video's 74.17 and 149.92
  against the ticking's start as the title card goes, 73.0 and 148.75),
  and a waiting state stores the next in +0x14 and moves on when the
  behaviour it waits for arrives: trigger.xml's (nearobj ones as their
  condition turns true — the same room, |dx| < 15 px —, room ones on every
  tick they hold, the filter dropping what the script does not wait for),
  the actions' `behavior` records (`take`, `marker`, `hide`: posted as
  the action ends — 102's marker box follows the 25-tick use, 92.17 s) and
  the scripts' messages (`start`, `target`, the dog's `whistle`: the next
  tick's pass). The port had run the remaster's flow: the first box at
  once, tutorial_2's neighbour back and forth between the signs without
  stopping (the PC's script counts 96 updates at sign 1 — 97 ticks, 8.08 s:
  the video's sign2 icon at 121.25, his arrival at 113.2), his reactions
  at the mobile pace (a 6.7 s AngryHard; the PC's doubletake 16 ticks, the
  tut_laugh1 message step, the fire, shout0, the walk to the picture and
  its 25-tick clean), the level won at the location action and tutorial_3's
  dog barking on AlertOnStartTimer. Under the profile TutorialPC101-103 run
  the PC's scripts (runtime/tutorial.py; data PCTutorial,
  tools/pcref/pc_tutorial_s1.py): the messages, the markers, the signs and
  the doors by the states; tutorial_1's triggers stop a walking Woody
  where the byte +0x18 says so, and the porch scores its `trick` (100);
  tutorial_2's neighbour starts at `start`, walks to lir_sign1 (the icon
  sign1: the MoveOnly step's zone bubble, bubble_tafel1), waits his 96
  updates, walks to kit_sign2 and round again, his `mum_smeared` the
  profile's look walk-by with the handler's tut_laugh1 message step a tick
  before the fire (PCFireWait), his slip the profile's with FIRE4's list
  (PCReactLead 0, the ready list's instants in PCSlipSeconds); the camera
  follows him from `start` to the picture's clean and for the slip;
  tutorial_3's director whistles the dog awake, the neighbour's alarm (the
  profile's pet alarm) is followed by the GoTo to sign 1 and `target`,
  then `start` closes lir/kit and sends him to kit_sign2 through anc — the
  PC's path finder leaves out a link whose door is not present (fcn.004471a0,
  the flag 0x20 test at 0x4472a7-0x4472cc), where the mobile's refuses the
  shortest hops across a locked door outright (Level.find_path_open under
  the Season 1 profile) — and his slip shows "Ha, ha!" 4 ticks after the
  fire and an empty box 37 ticks after it (the fire's ready list: StopMsg,
  the message, the fall, the empty message; the video 210.08 to 212.83,
  the port 0.33 to 3.08 s after its fire). The levels' S1 walk data
  (PCWalkRoom, PCWalkDoor, PCDoorTicks; tools/pcref/pc_walks_s1.py on the
  Intro scenes) and Woody's points (PCWalkPoint: the flower, the chest, the
  picture, the wardrobe) came with it. Against the video, tutorial_2's
  neighbour from `start`: the doubletake +5.85 s (the PC's +6.0 by the
  message box: 104.00 less its 16 ticks), tut_laugh1 +7.17 (+7.33), the
  picture back +12.8 (+12.91), parked at sign 1 +16.38 (+16.5), off to
  sign 2 +24.42 (+24.58). The dog's alarm reaches him 12 ticks after its
  wake-up ends on the PC (the neighbour's noise icon at 151.92, tick 39;
  the whistle's bark is the pet class's +0x1d flag in state 4, 0x45c2ae),
  where E11's dog, woken by Woody, has him answer on the wake-up's end
  (2707.63 / 2708.42, 9.5 ticks) as the model does: the tutorial's wait is
  his start job's (below, "The Season 1 start") — his script's first
  update on tick 38, the alarm pending until the pass after it. Carried
  2026-10-04 (TutorialPCS1._level_tick and pc_nb_wait, World's
  hear_alerter deferring to it): his run from tick 39, 2.02 s after the
  whistle (the video's 2.0; 0.83 before); the neighbour's scripts of
  tutorial_2 and tutorial_3 take nothing before it.
- *The Season 1 start (2026-10-04, carried).* The neighbour's bubble stays
  empty for 3.07-3.10 s after the level card gives way on E01-E06 (102:
  370.57 to the sofa sliding in at 373.633) while the clock runs. The card
  (GFXEngine's title object, fcn.10011ff0: its limit the GetTickCount plus
  8000 ms, a key or a click sooner) ends in the start message that sets the
  level's running byte +0x88, which the level update needs for its actors'
  pass (0x43b2d0) — the first tick of play. The wait is the neighbour's:
  the AddActor handler pushes his level class's job and then, at the
  queue's head, the start job fcn.004718b0 (0x43a7cb, vtable 0x4e5260),
  whose step for anyone but Woody (fcn.004715c0) pushes a wait of 36 on its
  first tick (fcn.00471410 -> fcn.0047e520) and posts `normal` when it
  ends; the wait's step (0x47e500) ends on the count 0 — 37 steps, not
  breakable — so the class's case 0, its SetIcon first, runs 37 ticks
  after the first tick: 3.08 s (pcprofile.S1_START_TICKS). The port held
  the mobile's DelayStart (1.5 s) with the first icon up from the first
  frame; under the profile his first action starts on the 37th tick (the
  first move 3.117 s, 1.517 before), the bubble is empty until then, and
  the catch no longer waits for his script — the state function's test is
  the rooms, the pause byte and flag 4 (fcn.00436bb0, 0x436cc7-0x436d31).
  The 28 plans hold at 100. Woody's start job (the same fcn.004718b0 at
  his queue's head, 0x43a207; its Woody branch fcn.00471960) idles a tick,
  pushes the walk to the room `anc` (the string 0x4e0c80, written into the
  handler's dead third argument; tutorial_1's `kit`) and moves on the
  third tick from level.xml's point — the street, fro 380/218, 324 px from
  the front door's standing point: 19 moves, the pass (25 ticks) — then
  plays `start` (the triumph's last nine frames: `auto` 8, a job of 10) and
  ends on `normal`, his queue taking commands from tick 55 (4.58 s). E01:
  Woody on the porch from the view's edge at 231.87, the door at 232.5, the
  pass to ~234.6, his first walk to the chest at 235.4 — 4.57 s after the
  card. The port walked the mobile's entrance (0.5 s, the porch's last
  0.8 u, the Hello 0.7 s: input at 3.65 s); under the profile (PCStart on
  Player, tools/pcref/pc_walks_s1.py) the walk moves on the third tick, the
  porch leg lasts the PC's 18 ticks from the stood PC point, the pass the
  PC's, the greeting the `start`'s 10 ticks — input 4.55 s on 101.
- *A click in a door's pass (2026-10-04, fixed).* The profile's pass puts
  the pawn in the far room as its clips start (the door step's placement,
  game.exe 0x474590; `Pawn._warp_through` at the clip's start), so a path
  Woody was given in mid-pass started in the far room and replaced the door
  step: he walked on hidden, with the pass never closed — `is_warping` stood
  for good and the catch never saw him again (Level101's porch door: the
  click at 2.10 s, Woody idle at the target, still passing and hidden). A
  path built in the pass now waits for it: the pass completes and its enter
  clip's end walks the new path (`Pawn._route`); the mobile keeps the pawn
  in the near room until the clip ends and walks the door again, which it
  still does. The PC tutorials' trigger stop in a pass drops the path after
  it (he stands at the far door as it ends), as the PC's stop replaces
  Woody's jobs.
- *The slips' fall (2026-10-04, fixed).* The levels' PCSlipSeconds had the
  fall at slip1/slip3's 31 frames; as an ACTION step it lasts the Loader's
  time (`auto`: the frames less one, 30) + 2 — 32 ticks, as the doubletake's
  16 already did: PCSlipSeconds 2.833 (2.75) on the twelve levels' floor
  tricks (tools/pcref/pc_reactions.py SLIP).
- *The Season 1 level's end (2026-10-03, carried).* game.exe's state
  function (fcn.00436bb0) turns the level to success (state 5) on the tick
  a StopMsg sets its check flag +0x8a with every trick fired: the StopMsg
  closing the fire's list, after the trick's shout (fcn.0047bc90 through
  the StopMsg message's slot 2, 0x47c4a0; 0x47bfdd). The port started the
  mobile's 2.5 s wait at the pay (WinGameOnCompleteAllTricks, the catches
  dead from the pay): E01 — the TV's fire at 350.0, a bonus, shout2_extra
  to 358.0, Woody's win at 358.5, the board at 360.67 — ended 5.5 s early
  in the port. Under the profile the level runs on after the last pay
  (the catch on sight still tested first) until that StopMsg, and the win
  plays on its tick (World._pc_s1_success); tutorial_3: the win 5.50 s
  after the fire and the board 9.7 s (the video 5.5 and 9.75). A last
  trick whose step skips its StopMsg (flag 1, PCStopSkip) ends through its
  level class's own (2026-10-04, PCEndAfter; pc_reactions.py END_AFTER):
  the toilet case the rush runs to, its StopMsg after the business (102's
  case 11: shit_with_paper, grabpaper, 0x470241; 105's case 15 and 106's
  case 17: the puke, 0x46eb76, 0x46d1cf), 106's towel case after the
  bath's hair or the dirty towel (the towel, the tub's switch, 0x46d06a),
  114's hat handler after the medal box (putbackhat, give, 0x465903), 112's
  skate handler after the fall (back in, wheeze, the shout, 0x463554) —
  World.pc_end_after on the rush's end, his next use of the station, the
  reaction's end. Forced last in the plans: 105's plant with the toilet
  untricked ends as the puke ends (3.63 s after the arrival), 114's medal
  box as the hat's put-back and give end (1.75 s, the PC's 1.167 + 0.583),
  106's towel and bath with the towel's end, 112's skate with the shout's.
  110's fuel beer: the burning barbecue's case 9 — its sound branch plays
  the extinguish, the `extinguished` state, shout0_medium, the check
  StopMsg (0x46076c), the repair and the switch back, where the port's
  sound extinguisher ended with the extinguish; the tool now carries the
  case's shout and repair (PCToolShout 3.917 s, PCToolRepair 2.25 s: the
  message, shout0_medium's 46 ticks; the StopMsg, the repair's 25, the
  switch) and the level ends between them (forced last with the
  extinguisher sound: the shout's end, 7.25 s after the arrival at the
  barbecue).
- *The Season 2 level's end (2026-10-04, carried).* GameLogic's level
  update calls the completion check (fcn.10041086, 0x100447f8) on every
  tick, and it tests done == reachable (status +0xc / +0x10, the credits'
  count) only while the level's byte +0x6e is clear. That byte is the
  scene flag of the camera callbacks (the class SwitchObjectsJobCallback's
  slot 0x1000d70b): a start (fcn.1000d31a) sets it and an end
  (fcn.1000d559) clears it before anything else (fcn.10040137(1) at
  0x1000d338, (0) at 0x1000d57a) — the camera on the neighbour, Woody and
  the Mother frozen (flags 8 and 2) come after and only with the options'
  "Trick Camera" (autoscroll, the level's +0x28 byte +4). The level scripts
  wrap each reaction's list in a start and an end (fcn.1000f5c9, 52 sites,
  or fcn.1000f51a / fcn.1000ebbf by hand): every flow the lap model reads
  closes its scene right after its SHOUT, before the repair
  (lap_model_s2._scene_span). So the level completes as the last
  reaction's SHOUT ends, not at the last credit; the success sets the
  camera to Woody (the level's slot 0x40), freezes the neighbour and the
  Mother (fcn.100450bf(0x100000)) and hands Woody `won`, whose step plays
  `triumph` (24 ticks) and ends the level (slot 0x34, fcn.1004256d) — the
  board, its time read then. The video: E02's last coin (the electrified
  rail, the statue lit at 496.5) to the cut to Woody 502.636 and the board
  504.705; E03's bicycle, 729.3 to 734.603 and 736.671 — each the stand's
  rest and a freakout (39-40 ticks) after the credit, then 25 ticks (E01
  328.505 -> 330.608, E04 955.302 -> 957.404, E05 1221.870 -> 1223.972,
  E06 1489.703 -> 1491.771: 2.07-2.10 s; where Woody sits in a hideout his
  won step plays its `leave` first, fcn.1000f0f4 — E08's basket, 2074.802
  -> 2077.805; E13's mine cart, 3467.936 -> 3471.106). The
  port started the mobile's 2.5 s wait at the last credit (the clock and
  the catches dead from it) and scored the time there. Under the profile
  the reaction's scene is PCScene ([its rise into the tricked stand, the
  SHOUT's end, or the stand's end for a flow with none and no co-actor
  after it — 210's dog basket alone; 213's bull controls until
  2026-10-04, whose flow waits for Olga's fight];
  tools/pcref/pc_durations_s2.py from the model, SCENE_STEPS for four
  flows off its lap; the Season 2 tutorials' neighbour camera — 201's, 206's
  lesson — writes it with its own Ef51a and Eebbf), the level runs on until
  it drops (World.pc_scene_start, _pc_s2_success), Woody's win clip lasts the 25 ticks and the score is
  read at the board (pcprofile.S2_WON_TICKS): 202's plan ends 6.2 s after
  its last credit and boards 2.08 s later (the video 6.1 and 2.07). The
  Trick Camera itself — with the option on the camera goes to the
  neighbour at a scene's start and Woody and the Mother stand frozen
  through it — was off in the reference run: GFXEngine draws the new
  target's `camera` string on every change (fcn.10003df0 drops the old
  label, fcn.10004e90 draws it, its gate +0x131 set by the reset
  fcn.10008dd0 and never cleared); 201's tutorial forces its camera — its
  Ef51a push the bool 1 with flags 0, no freeze (0x10029982, 0x10029fb2,
  0x1002a41f, 0x1002aa85) — and shows `Neighbor camera` at 79.3, 105.6,
  118, 142.6 and 199.6 s, while a regular level passes the option's byte
  (fcn.1000e116: 202's shark, 0x100224ff) and no scene of one shows a
  label (E02 393-423 s — the first two tricks' scene ends and the second's
  start — and 470-500 s, the rail's start; E03's bicycle 706-734 s: the
  view stays where the player scrolled or jumped with the focus keys, and
  the one label is the success's `Woody camera`). The profile plays it
  off. The items the model reads no tricked flow of (PCLaugh's stand-ins)
  hold their scene over the stand-in reaction; the flows read by hand
  besides SCENE_STEPS — 207's awning dive, 208's elephant, tap, platform
  and seesaw, 211's lifeboat (its ladder step's SHOUT and Eebbf,
  0x1003059d), 205's chef — close it after the SHOUT, as the default has.
  Read on 2026-10-04 by the steps that name the items' objects (the model
  run on each with the trick in the scene): 202's beer mat (0x1002299f),
  212's boat coin slot (0x10035388) and empty throne (0x10036bb2), 209's
  fire fakir (0x10020e3e, the fuelled groove's `burn`) and 213's piñata
  (0x1003809b, its beehive combination) close it after their SHOUT too,
  rising two ticks in (the wrapper's list's first element) — SCENE_STEPS
  now, PCScene [0.17, shout]; 201's rail and 206's deck chair are the
  tutorials' (their camera writes the flag); 204's vase, 207's and 210's
  diving board, 209's coal, gully and trough, 210's pole and 211's kid
  (their tricked variants' `crash_long`, `dive`, `walk_fuel`, `jump`,
  `fall_water`, `shout`) were not reached by the model from the steps naming
  their objects or those steps' successors. Since the same morning 209's
  coal and trough are the coal station's own flow and its linked variant
  (PRESENT: their scene named), and 204's vase, 209's gully and 210's
  diving board pay in their partner's linked flow (the jade's, the hot
  shoe's, the dog basket's), whose scene is the partner's; 207's diving
  board (its step 0x100169c5 polls for the Mother) and 210's pole (the
  hedgehog chair's linked variant, a visit timed per clip) had stayed
  unread, the default standing — since the same afternoon 211's kid pays
  in the cabin phone's linked `crash` (below), 210's pole in the chair's
  linked variant and 207's board and awning by the board's step (above).
  208's platform, read the same day: its trick is the fakir's balloon
  (combine.xml amusement/fakir_balloon; the mobile's chips are no PC
  ingredient — PRESENT), and the platform step (0x1001ea59) plays the
  platform's `crash` (platform_crash on its tick 39 — its record's 39
  clamped to the crash's 38 —, with its jingle),
  then the seesaw's `crash` — its object the IsVariant pick of the seesaw
  (0x1001ebc3), the shovel's variant or the plain one — and holds the pick
  against the plain seesaw's name (0x1001ec34): SHOUT 1 for the plain
  one, SHOUT 3 and the shovel seesaw's repair for the shovel's
  (seesaw_shovel on its tick 57). The walker had lost that object:
  radare2 names this function's stack slots (var_20h_5 for the IsVariant's
  out, var_20h_4 for the crash's object, both [ebp - 0x14]), and the
  walker now reads the displacement from the instruction's ModRM byte —
  no other flow of the fourteen levels changes (the carried keys stay as
  they were). The platform alone: 7.75 s, SHOUT 1, its record 3.25 s in
  (3.33 until the record's clamp);
  with the shovel (the linked variant, SeeSaw): 10.17 s, SHOUT 3, the
  1.83-s repair, seesaw_shovel at 4.75 (PCLinkedPaysAt). 208's plan ends
  2.5 s earlier, at 100.
- *209's fire fakir and 213's piñata (2026-10-04, carried).* Of the
  stand-ins whose flow SCENE_STEPS reads (the scene alone until now), two
  are their station's own tricked step whole: 209's fuelled groove
  (0x10020e3e: `burn` 50 ticks, SHOUT 0, the repair 22 ticks, the record
  fire_fakir/burn on its tick 8) and 213's beehive over the piñata
  (0x1003809b: the manipulated piñata's `use` 81 ticks, SHOUT 1, the
  record pinata on its tick 11). They are read as the lap's tricked visits
  are (lap_model_s2 TRICKED_SCENE -> PCUseSecondsTricked, PCShout,
  PCFixSeconds, PCCreditAt, PCJingleAt): the fakir's tricked stand 4.33 s
  where the port had played the untricked 1.33 over FireChannelBurn, the
  record paid 0.83 s in, the shout2_light and the 1.83-s repair; the
  piñata's 6.92 s with its record 1.08 s in and the SHOUT's level 1 (shout2)
  where the stand-in reaction had been the record's laugh 3 (shout2_high); the
  credits no longer wait for the tantrum. 209's plan ends 4.9 s later
  (444.5 s), 213's where it did; both at 100. The same morning, by the
  steps that name their variants (the objects' globals in the code, run
  with the variant shown and no poll rule): 208's elephant line
  (0x1001e000: the lookaround and the line's `fool` — the tricked stand
  8.58 s where the untricked is 5.92, SHOUT 1, the 1.92-s repair,
  elephant_line 4.58 s in with its jingle; the cable's combinations had
  given it the tap's scene) and 211's cork-less boat (0x100306eb and the
  ladder step 0x1003059d: the lookaround, the boat's `use`, the `climb`,
  SHOUT 1 at 13.83 s where the untricked stay is 9.17, boat_manip 5.75 s
  in) as tricked visits; 210's hedgehog chair (0x1001964b: `enter` and
  `leave`, SHOUT 0, the 1.25-s repair) for its reaction, scene [0.17,
  3.75] and its tricked clips at the PC's (ChairHedgehogEnter 1.25 s with
  the step's own ticks, ChairHedgeHogLeave 2.5 — the visit is timed per
  clip). 208's plan ends 4.6 s later, 211's 1.8, 210's where it did.
  Since the same afternoon its linked variant over the damaged pole too
  (the step's PRESENT pole_damaged: the chair's `electrify` between the
  `enter` and the `leave`, SHOUT 1; lap_model_s2.scene_step_linked_reactions
  -> PCSceneLinked [0.17, 4.83], PCShoutLinked, PCFixSecondsLinked):
  ChairElectrify at the PC's 1.08 s, shout2 and the 1.25-s repair; the
  chair's deckchair_hedgehog pays 0.92 s into ChairHedgehogEnter with its
  jingle (PCCreditInClip: the step's two ticks and the record's 9) and the
  pole's electrify as ChairElectrify starts (PCLinkedCreditInClip,
  pc_durations_s2 LINKED_CREDIT_IN: the record on the `electrify`'s tick
  0), where both had paid at the tantrum; 210's plan ends 0.4 s earlier,
  at 100. 207's spring board the same way (0x100169c5, a visit timed per
  clip): the step asks whether the Mother sits in her deck chair (her
  place against pool_deckchair, fcn.100585c0 — the poll the port's
  WaitWatch stands for, taken as passed: SCENE_STEPS' fifth element,
  run_step's `streq`), then the spring's `dive` and the awning's variant
  — the plain awning or the pole the first dive breaks it to: its
  `crash`, a pose's tick and the pool's `enter` and `leave`, SHOUT 1, no
  repair; the closed awning (the pedal on the pole, combine.xml
  pool/awning_closed, the plain awning gone: LINKED_PRESENT): the
  camera's tick and the Mother's deck chair's `enter` — crash_mother on
  its tick 5, her `crash` behaviour posted as it ends — and `leave`, the
  m_hurt_n icon; her `fight` (40 ticks) posts mother_fight, whose branch
  of his handler (0x10017321) picks 0x100171ee: SHOUT 1, the camera back
  (SCENE_LINKED_CONT, scene_step_linked_reactions). The port's clips at
  the PC's (pc_durations_s2 CLIPS, a clip over several parts): PoolSpring
  1.58 s with divingboard_spring 1.42 s in (its 20 clamped to the dive's
  17; PCCreditInClip, the jingle with it), PoolAwningFall 2.92,
  PoolGetOut 1.42, shout2 and no repair; linked, CrashMother 2.67 with
  crash_mother 0.5 s in (PCLinkedCreditInClip), the Mother's hit at her
  `fight`'s 3.33 s (PCHitSeconds; the mobile's PawnToAffectWhenTricked,
  only when linked), then shout2 — where the mobile's clips and the
  stand-ins' reactions had played and both had paid at the tantrum;
  207's plan ends 4.9 s earlier, at 100. The scene of a visit that opens
  on a poll clip (202's WaitSea, the PCWaitFor clip; 207's WaitWatch, a
  clip its per-clip table leaves untimed) had risen from the visit's
  start; the PC's step builds its list — and the wrapper that raises the
  scene — only once the poll passes, and since the same afternoon the
  scene waits for the poll clip's end (`Routine._pc_s2_arm`,
  `_pc_scene_defer`); no plan's last credit falls in such a wait.
  213's manipulated bull controls likewise, a tricked flow with a
  continuation (lap_model_s2 TRICKED_SCENE, SCENE_CONT): the controls'
  step (0x10037de6: the poll for Olga on the bull passed, the camera's
  tick and the controls' `use`, bullride on its count 27 — its 43 clamped
  by the Loader) and the hurt step (0x10037d3b: the o_hurt_n icon, the
  step waiting on its olga_fight latch while Olga, thrown off, runs to
  him and fights, then the camera back — no SHOUT). The tricked stand is
  the controls' step's 2.67 s where the untricked visit's seconds (1.0 or
  0.08) had paced it, bullride and its jingle 2.5 s in where they had
  waited for the tantrum, Olga's hit at her `fight`'s 3.58 s (PCHitSeconds;
  the mobile's PawnToAffectWhenTricked), no reaction (PCShout -1), and the
  scene held until her fight's end ([0.17, shout]) where it had dropped
  with the stand: 213's plan ends 7.5 s later, at 100.
  209's hot coals likewise, by the lap's own step (0x10020124) once their
  scene is named (lap_model_s2 PRESENT: the mobile's tongs are no PC
  ingredient — the hot coal is the coal and the air pump — and the fuel
  is the fakir's groove's as well as the trough's): the walk over them
  6.58 s where the untricked is 4.5, SHOUT 1, hot_coal 2.5 s in with its
  jingle; with the trough's fuel the linked `walk_fuel` 8.25 s, SHOUT 2,
  the trough's 1.92-s repair and hot_coal_fuel at 4.25 (the trough's
  record, its jingle hot_coal's). 209's plan, whose gauge window the
  longer visit broke (90), puts the fire channel in after the shoe
  (tests/plans/pc/s2 v4): 100 at 360.2 s. 205's blind chef (0x10024929:
  the tube in the eel basket — combine.xml shop/tube, the mobile's fuel
  no PC ingredient — his `cut_tyre` and the neighbour's `eat_tyre`, SHOUT
  2): the tricked stand 14.08 s, eat_tyre 4.17 s in with its jingle,
  shout2_hard where the record laugh had stood in with shout2_light;
  205's plan ends 12 s later, at 100. 202's weeded rake on his walk-by
  likewise (0x10022589; combine.xml's trick is the weed on the laid rake,
  pond/rake_ground_weed — the laid rake alone, pond/rake_ground, is
  trick="false"): the rake's `crash` (its jingle on the action's tick 0,
  rake_ground on 4), SHOUT 0 and the repair — the tricked stand 2.25 s
  over the mobile's RakeCrash, rake_ground 0.5 s in, the jingle 0.17 s
  in, shout2_light and the 1.83-s repair where the mobile's angry had
  stood at its own pace (AngryEasyUp, AngryHard, FixMid; the credit at the
  tantrum); 202's plan ends 4.9 s earlier, at 100. The laid rake alone is
  the step's other branch — its `use` (the neighbour's `search`) and
  repair, no SHOUT and no record, the rake switched back — and plays it
  since the same afternoon (lap_model_s2.SCENE_PLAIN -> PCPlain; the Rake
  subclass's stop path under the profile, the reaction with no SHOUT in
  `World.play_angry`): the remaster's SearchNFH2 (the same N_Search sheet)
  to the repair's 2.33 s, FixMid at its 1.67 s and the switch back's 0.17
  — where the mobile's DontGetAngry angry (AngryEasyUp 2.5 s, FixMid) had
  played; no plan leaves the rake laid without the weed. 208's
  electrified tap likewise, a walk-by the mobile plays as a surprise
  (NoticeWhenWalkNearby, ElectricShockGeneric 3.0 s) and the PC as a
  behaviour: trigger.xml gives him `electrify` near
  elephant/tap_electricity (position nearobj), whose handler — the level
  class's slot 2, 0x1001e50f — runs the tap's step 0x1001d608 in his
  step's place: the tap's `electrify` (its jingle on the action's tick 0,
  the record electrify on 4), SHOUT 0, the repair and the switch back to
  the plain tap. The surprise plays at that stand's 1.25 s, electrify 0.42
  s in and the jingle 0.08 s in, then shout2_light and the 1.33-s repair
  (`Routine._on_surprise_near` arms a tricked walk-by's records, jingles
  and scene as `_use` arms a stand's); a tricked walk-by's scene is held
  over its SHOUT since (World.pc_scene_start), so 208's rake on the
  Mother's call keeps it through its freakout and 208's plan ends 3.0 s
  later, at 100. The trigger's moment is the PC's: nearobj is the same
  room, the actor on the floor's y and less than 15 px across from the
  object's hotspot (fcn.1003f573 at 0x1003f77f-0x1003f7d3, fcn.10049e01:
  the object's position plus its named hotspot) — the port's walk-by at
  15 px from the tap (pcprofile.S2_NEAROBJ_ITEMS, since 2026-10-03) —,
  the walk cut as the behaviour arrives: E08 (pc_nfh2_all_720 1939-1946 s,
  the level clock's 2:03-2:09) has him walk up to the tap and take the
  shock standing at it, the coin flying at 2:09. 208's rake on the
  Mother's call likewise
  (the handler's `call` branch runs 0x1001d828: the laid rake tested —
  combine.xml bazar/rake_ground, the trick —, the walk to it, its `crash`
  with rake_ground and its jingle on tick 4, SHOUT 0, the 1.33-s repair,
  the switch back): the port's walk-by surprise (RakeBazarCrash on the
  MotherRott run) at the stand's 2.25 s where the mobile's 2.83 had
  played, the record and jingle 0.5 s in where they had waited for the
  tantrum; 208's plan ends 0.6 s earlier, at 100. 211's cabin phone
  likewise, with its linked variant: the `phone` behaviour's step
  (0x1002fcbe) walks him to the phone and tests kid_manip — the kid's
  tank on (the mobile's linked
  OlgaChild), the phone's `crash`: 5.92 s to SHOUT 1, phone_normal and its
  jingle 2.33 s in, the kid's phone_loud at 2.75; alone its `use`: 7.25
  s to SHOUT 0, phone_normal and its jingle 3.42 s in; no repair, the
  manipulated phone switched back (lap_model_s2: the TRICKED_SCENE
  item's steps run with the mobile linked trick's scene too, the
  linked keys as the lap's linked variants have them; the table's poll
  rule had taken the absent kid as there and read SHOUT 1 for both).
  The mobile runs him to it as an alarm (the pay phone's CauseAlarm):
  that use now arms the flow's records, jingles and scene as a use does
  (`Routine._pc_s2_arm`, the toilet rush left to the sweets' flow), where
  both had paid at the tantrum; the linked `crash` at the paced
  AnswerPhoneNFH2TrickedNFH2, the kid's coin overflowing the gauge 2.75 s
  in and the freakout held in the scene: 211's plan ends 5.2 s later, at
  100. The other SCENE_STEPS
  items keep their stand-in stands and credits — 202's beer mat and 205's
  table are timed per clip (the flow read is the beer's and the table's
  step, not the visit), 212's boat coin slot is an alarm with no tricked
  use of the mobile's to pace — but their reaction is
  their flow's since the same morning (lap_model_s2.scene_step_reactions
  -> PCShout, PCFixSeconds, PCShoutTail in the record laugh's stead): the
  beer mat SHOUT 0 and the mat's 1.83-s repair (202's plan ends 1.8 s
  later), the table 0, 208's rake 0 and its 1.33-s repair (a tricked
  walk-by since, above), the cabin
  phone 1 (a tricked flow since, above), the boat coin slot 2
  (shout2_hard), the bull controls none (-1; a tricked flow since, above)
  — all at 100. The two timed per clip pay inside the clip that
  plays their record's action since (PCCreditInClip, pc_durations_s2
  CREDIT_IN; `Routine` counts the clip's seconds): crayfish 1.75 s into
  the crab's BeachCrabGetBeer (the manipulated mat's `use`, 21 ticks),
  pingpong_egg 1.42 s into TennisEgg (the egg table's `play`, 17 ticks),
  which plays at the PC's 3.33 s since (CLIPS; the mobile's pace before)
  — their credits and jingles 1.95 and 2.4 s earlier, both plans at 100. 212's second throne is no station of its own: the
  mobile's AztecThrone2 is AztecThrone's linked trick, and the throne's
  step (0x10036bb2) checks throne_half, throne_half_2 and throne_full
  (0x10036c42-0x10036c9d; half_right's result is dropped) — a half plays
  the hands' `miss` (hand1 on 48), the full throne their `hit` (hand1 on
  56, hand2 on 61), neither `sit` — where each ruby's combinations
  (combine.xml: a half from the empty throne, the full from the other
  half) had put a half and the full throne in both items' scenes, and
  SCENE_STEPS's poll rule (an absent object taken as shown) had read
  `miss` whatever the throne: the linked variant is the full throne
  (lap_model_s2 LINKED_PRESENT) — the hands' `hit` 9.67 s, SHOUT 1, the
  2.33-s repair, hand1 4.83 s in with its jingle, hand2 at 5.25
  (PCUseSecondsLinked, PCShoutLinked, PCFixSecondsLinked,
  PCCreditAtLinked, PCLinkedPaysAt, PCJingleAtLinked); 212's plan ends
  1.9 s later, at 100.
- *Season 1's chains against Badinfos' thermometer (2026-10-11).* The
  plans' pays (the game clock, x 0.996 for the frames') against the
  mercury's jumps of the episode (tools/pcref/thermo_jumps.py; the jump
  read at 10 fps lags the fire by up to ~0.3 s: E04's toilet shout at
  ~145.0 s by the frames, its jump at 144.6) where a plan pays the run's
  chain in its order: 104 within 0.6 s after the cream's stand and the
  soap's place (above, "The playing trick"; since 2026-10-11, the floor
  tricks' trigger the PC's and the soap 36 px into the bathroom as E04's
  frames have it, the cream +0.07 and the six others -0.02 to -0.13);
  103's spans within 0.15 s but the soap to the toilet, 11.1 s against
  12.5 (the soap's place, the plan's); 112 +0.2 s to the bicycle, +0.4
  from the skates on since 2026-10-11 (+0.9 before: the PC trigger and
  the skate where E12's frames have him stop, 423 — the kitchen door to
  the skates and the slide had read 0.4 and 0.5 s quicker on the frames
  than the port's, the mobile test's place 18 px short of the PC door's);
  109's parrot wakes as the neighbour comes to feed it since 2026-10-11
  (Level_Pig's cases 26-28 post it `wakeup`, `pause` and `resume`; E09's
  parrot awake 101-110 s, the remaster's asleep throughout): it whines while
  he is in the living room and sleeps 6 s after he leaves (the plan's 117.9
  and 257.9 s), a bark at Woody there meanwhile.
  112's dog sleeps in the kitchen since 2026-10-11 as level_fitness has it
  (E12's frames: there from the start, sitting up as the skate takes him out
  of the window — the skate list's `wakeup` to it), where the remaster's
  Dog is dead content; the plan rates 100 with it (Woody tiptoes in the
  kitchen) and its chain holds.
  114 +0.2 s at the polish and +0.2-0.28 to the end since 2026-10-11 (the
  alarm's GoTo to the dog from the bedroom door's far point, where the
  room walk ends; +0.6 before) — the whistle Woody's
  22-tick action, its noise waking the dog and its behaviour making it
  bark as it ends (E14's `?!` 1.84 s after the whistle's start, the
  port's 1.81), the shotgun with the cork the case's other arm (below);
  it had paid the gramophone 1.0 s late and the shotgun 0.94 s early.
  101 pays E01's order since 2026-10-11 — the microwave, the binoculars,
  the TV, the sofa at +0.10, +0.14, +0.19 and -0.03 s — once the antenna
  run is the level class's (`discover3`, the case's `shout` icon, the run
  three ticks after it, the handler's ticks on arrival: runtime/README.md,
  "The PC profile's Season 1 antenna run"; the TV -0.58 and the sofa -0.80
  before). 102 pays E02's order since 2026-10-11 too — the laxative beer,
  the paper, the stuffed toilet, the microwave, the TV, the sawn sofa at
  -0.24, -0.21, (the toilet under the paper's rage, no jump: its `shout`
  icon -0.17), -0.25, -0.26 and -0.53 s — once the laxative's sit plays
  Level_Sofa's case 1 first (the round counter's sit_beer, fcn.0046f4c0,
  before case 7's surprise and FIRE4: the fire 4.17 s into the sit, 1.42
  before, -2.6 s), the stuffed bowl fires without the look on its hotspot
  (isActorAtObject) and the rush's end goes back to the beer (case 13 ->
  2; the mobile advances to the sofa: the sawn sofa had paid 37 s early
  and the laxative's sit had looped). 107's spans against E07's
  thermometer (its chain a lap's 7.7 s later than Badinfos'): the dove to
  the picture 5.16 s (E07 ~4.95, the picture's jump merged — its `shout`
  icon), the picture to the camera 20.66 (20.79) since the dove-cut arm
  plays (paint_nonsense, `world.pc_branch` by name; 18.58 before), then
  18.58, 19.40, 15.49 and 21.34 against 18.08, 19.85, 15.62 and 21.22
  (the banana's slip half a second later along his walk, the plan's lay).
  105 pays E05's order since 2026-10-11 — the piano, the microwave, the
  bowling ball, the picture, the phone, the plant, the soap, the loo at
  -0.21, -0.52, -0.55, -0.52, -0.63, (-0.49 by the bubble), (-0.37 by the
  slip's shout icon), -0.81 s: the bowling ball's cases 10 and 11 before
  the window's shout (the window 3.2 s short before), the phone answered
  on the way to the plant (its behaviour pending through the picture's
  reaction; the port's had come after the loo, 63 s later) and walked to on
  the PC's path, the soap by the stuffed toilet slipping him into the
  bowl's look (fcn.0047e000; 104's toilet so too, 0.1 s sooner: -0.23
  against E04). 113's E13 spans since 2026-10-11, the marbles laid where
  E13's frames have them (PC 690 by the bed's foot, the balcony door's 813
  before): the chair to the marbles 17.10 s (17.17), the marbles to the
  grinder 26.59 (26.53), the ladder to the fuse 13.74 (14.03), the sink to
  the trap 10.19 (10.61: the run from the bathroom to the basement 0.6 s
  short, its doors' passes not read on the frames). 108 pays E08's order
  since 2026-10-11 — the deck chair, the lotion, the plant, the banana in
  the hall, the coffee, the toothbrush at -0.40, -0.69, -0.72, -0.65,
  -0.67 and -0.87 s from E08's HUD counter (166.1, 179.6, 212.1, 219.1,
  246.1, 259.4) — once the dead flower sends him to the coffee (Level_
  Suntan's case 16 to case 3, PCNextTricked; the mobile's routine had gone
  on to the deck chair and slipped him on the banana on the toothbrush
  rush, 52 s late); its bubble from the parrot's alarm on 0.25-0.44 s
  early (the `?!` 0.69 s, Woody's crossing the plan's). The other plans
  pay their own orders.
  Since 2026-10-11 too 106's
  toilet pays 8.6 s after the candy as in E06 (the rush walks to the
  toilet's hotspot, 12.6 s before) and the album within 0.1 s of the
  towel's offset (the tub's leave after the tricked towel); 109's nitro
  milk 11.13 s after the pig against E09's 11.2 (the redo walks the pig
  case's GoTo anc/pig again; 10.53 before) — E06's nine and E09's six
  within +0.05 to +0.36 of the video, flat.
  Every tricked stand of the fourteen plans fires at its PCFireAt or
  after its PCUseSecondsTricked within 0.05 s (the routine log against
  the pays), every slip and trap two ticks after its trigger and every
  look 1.6-1.8 s after it (the lead, the x alignment, the doubletake).
- *114's whistle and shotgun (2026-10-11).* The dog whistle is the
  study's (the PC's wor/ark, the mobile's DeskDrawer: IT_Dogwhistle with the
  gunpowder — the overlay's whistle in the hall's chest was an invention),
  and blowing it is Woody's `dogwhistle`, the `dog` actor's record: the
  whistle clip, time auto 20, an ACTION step of 22 ticks. Its noise 1 is
  located at the action's object, the dog (the step's first update,
  fcn.004729c0 at 0x477724 over the object's name), so the pet's `wakeup`
  trigger in its own room fires the next tick: the `wakeup` action (9
  ticks) and its awake idle, no bark with Woody away; its behaviour
  `whistle` is posted to the dog as the step ends (fcn.004728d0 at
  0x4778e7, the update's branch for a started step) and delivered the tick
  after, and the pet class's flag +0x1d makes its free step bark
  (0x45c2ae): noise 2, the neighbour's alarm — E14's whistle tone (its
  frame 5) at 253.85 s, the `?!` at 255.27, 1.84 s after the clip's
  start; the port 1.81 (`World._pc_whistle`, `AlerterFSM.pc_noise_wake`,
  `pc_whistle_heard`, the plan's whistle 0.7 s into his gramophone as
  Badinfos blew it), where the instant wake had answered after the
  wake-up alone. The shotgun the plan loads with the munition and the
  cork (the mobile's compound trick, CompoundTrickScore 13) is the gun
  case's other arm: case 20 tests bas/gun_loaded (0x467098), then
  bas/gun_loaded_plugged (0x46728c) — take, shoot_loaded_plugged
  (rifle_explode, 68 frames against shoot_rifle's 56), the OBJ2, and the
  give both arms share (0x4675ec): the fire at 6.417 s of a 7.083-s stand
  (PCFireAtCompound, PCUseSecondsCompound; the munition alone 5.417 of
  6.083), the trap to the shotgun 25.35 s against E14's 25.3 (24.4
  before). trick_branches' twin rule (a variant's name in a register,
  kit/stool of kit/stool_pins) had sent the plugged gun down the loaded
  arm: a variant the class tests by its own name is no twin. Woody's cork
  is bas/gun's `cork`, 25 ticks (PCWoodySeconds IT_Cork). The dog's whine
  (DogPoorRight, an InfiniteLoop clip) had held the pet's step for good
  after the alarm: a PC action ends with its timer whatever its clip's
  loop flag (`AlerterFSM._play`), so the dog whines every 25 ticks while
  he is in the bedroom and sleeps 6 s after he leaves.
- *Season 2's chains against the gauge, 2026-10-11 snapshot* (runs/
  v1011e_pc, the credits' frames against the gauge's jumps at 4 fps, the
  spans of the pairs both orders share): 202 -0.2, -0.2, -0.6, +0.2; 203
  -0.2, +0.3, +0.1; 204 -0.1, +0.1, -0.1, +0.1, -0.5; 205 -0.3, -0.3; 206
  -1.1, +0.5 (the errands' ticks, below); 207 -0.1, -0.2, +0.3, -0.1 and
  the extra coin to the board -3.0 (the board's dive waits for the Mother
  in her deck chair, and the plan pays it two laps after E07's: her phase,
  not read); 208 -0.1, -0.6, 0.0, -0.1; 209 -0.2, -0.2, 0.0, 0.0; 211 0.0,
  +0.2, -0.1, +0.2; 212 -1.1, -0.1, -0.4; 213 -0.1, -0.1, -0.3, +0.3
  (210 and 214 pay other orders).
- *Season 2's chains against Badinfos' gauge (2026-10-04, read and
  carried).* The anger gauge's jumps (the bar at the frame's left,
  tools/pcref/gauge.py at 4 fps) against the port's credits where the
  plan's order is the run's showed two reactions the port had not read:
  202's shark and 203's toilet pair. The shark's sea is the swim chain
  (the swim step 0x10022410 finds the shark in the sea and raises the
  scene, the dive step 0x10022046 shows the shark sea, 0x10021fb9 its
  `enter` and 119-tick bar, 0x10021df5 its `leave`, SHOUT 1, the camera
  back): SCENE_STEPS reads it (the swim timed per clip) -> PCShout 1,
  PCShoutTail 0.17, PCScene [0.17, shout], where the mobile's angry had
  played 7.5 s; E02's bubble turns to the bridge 13 s after the shark's
  jump, the port's walk to the bridge now 12.7 s after its credit (15.9
  before), and the shark to the pair's last record 33.5 s in both. 203's
  toilet is one PC step for the mobile's two stations (0x10033e20: the
  chili paper's `shit_chili` and the rice chute's `flush_rice`), SHOUT 0
  for either alone and SHOUT 2 — shout2_hard, 7.08 s — with both
  (lap_model_s2 PAIRED_STEP -> the flush's PCPair {ToiletPaper: shout 2,
  repair 1.92}: `World.play_angry` takes it when his use before this one
  was the tricked paper); the flush to the melon 35.0 s against E03's
  34.75 (30.0 before), the melon to the bicycle 17.5 against 17.2. 202's
  plan ends 5.0 s earlier, 203's 5.0 later, both at 100. The paper alone
  (carried 2026-09-30): its step plays the flush after the chili paper and
  then SHOUT 0 and the repair (22 ticks), where the port's paper,
  AngryWithoutAnimations, paid silently and its untricked flush visit
  played no reaction — the paper now pays at its record and its reaction
  waits for the flush's visit (PCPairNext, `Routine._pc_pair_defer`: its
  angry set at SHOUT 0's pace, FixMid for the repair; the flush tricked
  meanwhile plays the pair's). No plan of the sweep leaves the rice chute
  untricked; the 203 plan without its flush trick shows the paper's stand
  (15.1 s, the coin at 11.2), the flush (5.0) and the reaction. The same evening E12 (212): the whip
  pays with the spikes open (the crowbar's game, the mobile's linked
  WhipStonePlate — a SearchItem, so no combination named its scene):
  the whip step (0x100367f9) tests midright_spikes_open and plays the
  dagger's whip_manip `crash` (swing_spikes: whip and spikes on its tick
  47), SHOUT 2 and the repair where the spikes shut play its `use`, SHOUT
  0 — LINKED_PRESENT names the scene, the linked loop takes a partner
  without a trick of its own (-> PCUseSecondsLinked 6.17, PCShoutLinked
  2, PCLinkedPaysAt 4.08): the whip's credit to his next station 11.2 s
  in both (the port's 6.7 before), 212's plan ends 4.6 s later, at 100.
  Then 212's bench after its credit: the leave step (0x1003613a: the
  bench's `leave` to its neighbor_out, 643 px and 64 above the floor
  line at 730, the red bull's `crash`, SHOUT 1 pushed as a constant)
  hands on to 0x10035fdf, whose GoTo takes him back to the bench's
  `neighbor` hotspot (568 px, the same height) before its `repair` — by
  fcn.10009177's waypoints down to the floor (64 px at mg2's 3 a tick,
  22 ticks), 75 px along it (10) and up (22): 54 ticks, where the port
  had repaired where he stood. `_repair_walk` starts a repair's walk from
  where a hideout's leave put him (-> PCFixSeconds 6.42, PCFixDepart
  [568, -64]). E12 at 4 fps (pc_nfh2_all_720 3107-3117 s): the SHOUT,
  him sinking to the floor, the walk left, rising at the bench and the
  repair, the bench back to black at 221.1 on the episode's clock — the
  model's 220.9-221.0. The bench's credit to the bull's 27.7 s against
  E12's gauge 28.0 (23.2 before); 212's plan ends 4.5 s later, at 100.
  And a GoTo element the walker had not read: fcn.10007950 builds the
  same GoTo as fcn.10007a10 (vtable 0x100ab3b4, its job fcn.10007718's)
  with the hotspot's name empty — the actor's — and two level steps
  append it before a repair. 208's tap (0x1001d608, the `electrify`
  behaviour's handler step, trigger.xml's nearobj within 15 px of the
  electrified tap's hotspot at 179 px, which only his walk to the statue
  passes — at 188 px from the elephant door): the `electrify`, SHOUT 0,
  then the GoTo to the plain tap (0x1001d71b, elephant/tap's hotspot at
  249 px and 59 above the floor: 8 ticks along, 20 up), its `repair`, the
  switch back, and his saved step's GoTo down to the statue; the port had
  repaired where he stood. SCENE_AT starts the flow at the statue (the
  same 8 ticks as from 188) -> PCFixSeconds 3.67 (1.33), PCFixDepart
  [249, -59]. E08 at 4 fps: the shock at 162.6 on the episode's clock,
  the SHOUT to ~166, the walk right and up to the tap, its repair facing
  the wall (~168.3-169.5), the walk back, the lookaround and the snake
  taken, its coin at 177.0 — the model's 176.8 (the tap's coin to the
  snake's 13.9 s against the gauge's 13.75; the port's 9.3 before). 210's
  hedgehog chair (0x10019a0f): after the `leave` (47 px left of the
  chair) and the SHOUT, the GoTo back into the chair (15 ticks) before
  its repair -> PCFixSeconds and PCFixSecondsLinked 2.5 (1.25), PCApproach
  `txt` 0 and `dpxt` -10 (-47, -15: he leaves from the chair); E10's
  linked visit (the electrified chair's coin at 238.25 on the gauge) has
  the bubble leave the chair at 246.9, 8.6-8.75 s on, the model 8.67 (the
  credit on the electrify's ticks to the next step), 7.42 without the
  walk.
  And 213's compound tricks: the port paid the mobile's extra coin
  (Item.ExtraCoinCompound, as the compound use starts) on his arrival at
  the plant and the tortilla, 5.2 and 1.8 s before their records, and
  timed the visit by the first combination's action. The PC's second
  combination names both records in one action — carnivore_bigmanip's
  `use` (bite_hard, 54 ticks) carnivore_big on tick 13 and
  carnivore_bigmanip on 17, tortilla_sharp_tequila's (72 ticks)
  tortilla_sharp on 20 and tortilla_tequila on 30; the tequila alone names
  none (lap_model_s2.COMPOUND_PRESENT -> PCUseSecondsCompound 8.42 and
  6.25, PCCreditAtCompound 4.92 and 1.83, PCJingleAtCompound,
  PCExtraPaysAt 5.25 and 2.67: the extra's coin and rage on its record's
  tick, World.pc_s2_extra_credit). E13's gauge: the bull to the plant
  27.0 s (the port's 27.0, 22.2 before), the plant to the tortilla 10.75
  (11.0), the tortilla to the picnic 27.5 (27.2); 213's plan ends 1.7 s
  later, at 100. Open (2026-09-30, the port's 27.0 there since): the
  picnic to the pinata 37.2 s against the port's 38.5 — after Olga's fight
  both walk to the beach door (her bull, his pinata); in the port she goes
  as her fight ends and he after his SHOUT 1 (2.2 s), so she takes the pair
  first (365.5), stands her `in` run and has it till her `<actor>_out`
  (371.0), and he stands at the door from 368.5 and then his own `in` run
  (to 373.2) — the PC's claim order as carried (0x1000339d, fcn.10003454);
  E13's frames (2 fps, the camera on Woody) do not settle their order.
  Closed the same day: at 4 fps E13 has her go first too — along the beach
  to the transition from 17.5 s after the picnic's coin, down it at ~20.3,
  in the pinata's room from ~22.5 — and him wait at its jetty post from
  ~23 to ~25.5 and pass; the pinata's `crash` (the stick taken, the swing,
  the bees on its record's tick 11) from ~36.2. By the code the waiting
  actor has come down to the door's `<actor>` hotspot before its pass
  waits (the route's movement, fcn.1000901b at 0x1000ab8d; the pass
  pushed after it, 0x1000ab17), where the port stood the whole `in` run
  after the wait — 10 ticks more (the hotspot 30 px below bottomright's
  floor). The model's chain (walk_span: her walk 49 ticks, her pass held
  ~56 to her `olga_out`, his SHOUT — 2.33 s in the port — and walk 56,
  his pass 65, the room to the pinata 60, the credit 13 ticks into the
  stand) puts the pinata's coin ~37.4 s after the picnic's; the port's `in` run now splits at `nb` (`Pawn._pc_run_secs`
  nb_only: the part to the hotspot before the claim, the rest after it):
  37.7 s against E13's 37.2 (38.5 before). The claim moves with it — taken
  at the hotspot, `nb` later than at the stretch's end — and so does
  every lap where one waits (213's first lap: Olga behind him from the
  picnic, the bull 0.83 s sooner).
  And 204's rickshaw: the reaction Olga's fight hands to (0x10032b6f: the
  rickshaw icon, SHOUT 0, the camera back) goes on to 0x1003250a — the
  GoTo to the manipulated rickshaw, its `repair` (20 ticks) and the switch
  back — before the head-banging; the port had no repair there
  (PCFixSeconds 0). The continuation's next step's repair is read as a
  tricked step's off-lap one is (-> PCFixSeconds 2.0: the camera's tick,
  the step's 2, the repair, the switch); and both on the flow's clock
  from the SHOUT, where the off-lap repair had taken its step's ticks
  alone, the SHOUT's step's elements after it lost (203's generator 4.58
  -> 4.75, 212's bench 6.42 -> 6.5, 213's washing tub 1.92 -> 2.0). E04:
  the bubble on the rickshaw again 104.0-108.3 after the fight's icon
  (98.3-104.0); the kart's coin to the karate's 18.0 s against the
  gauge's 19.25 (16.2 before). The fight's icon lasted 5.7 s in E04
  against the port's 4.5: Olga's way out of the rickshaw to him — her
  step 0x1003340b takes the manipulated rickshaw for her hideout
  (fcn.10049168), sets her gait to 2 (0x10033486) and runs fcn.1000eb19,
  whose GoTo's route leaves the hideout first (0x1000a840: fcn.10006c2e,
  the rickshaw_manip's `leave`, 2 ticks, placing her at its olga_out, 38
  px — 170 left of her seat, where E04 has her thrown out at the crash and
  back in sight at 98.5) and runs her down to the floor, 230 px along it
  and up to the point beside him (21 ticks at mr), the fight two ticks
  after her arrival. Carried (lap_model_s2.HIT_FROM, _hit_run ->
  PCHitAfter 0.25, PCHitRun 1.92; Pawn.pc_time_path times her run's path
  to it up to the hit's stopping distance, the walk's own stands — the
  run down from her station, a hop's `in` and `out` runs — inside it):
  her fight from his stand's end 5.92 s against E04's 5.7 (the port's 4.5
  before), the kart's coin to the karate's 19.5 against 19.25.
  And 207's castle over the hedgehog's towel: the destroyed castle's
  `fall` carries behavior="kid_cry" for Olga (in_b1 objects.xml); her
  handler (0x10017b44) runs 0x10017960 — asleep on her mat, its `wakeup`
  (35 ticks) and `leave` (9, to its olga_out) — and 0x100175f0 sets her
  gait to 2 (0x10017606) and runs her across the pass to the castle (65
  ticks at mr) for its n_lift, which his poll step waits for before the
  billboard's `enter` (its record `bill` on tick 30). The port ran her at
  once from her station (5.3 s to the lift). Carried
  (lap_model_s2.HIT_STEPS, _hit_steps_run -> PCHitAfter 3.92, PCHitRun
  5.58): E07's castle coin to the bill's 17.25 s on the gauge (221.25,
  238.5 — the jump the amounts' note had put on the awning; the bubble
  shows the fight's icon from 226.2 on, Olga coming into sight from the
  right at 234 and lifting him), the port's 17.5 (13.2 before).
  And 210's elephant: the Mother's step 0x10018d76 sets her gait to 2
  (0x10018dd9) and runs fcn.1000eb19 from her deck chair, so her route
  leaves it first (its `leave`, 17 ticks, to its mother_out) — HIT_FROM
  -> PCHitAfter 1.5 (0.08), PCHitRun 5.0: E10's fight icon (197.5) to the
  Fifi icon of his next station (210.7) 13.2 s, the port's 13.5 (11.8
  before). And 214's pistol: his tricked step builds the Mother's deck
  chair `die` (125 ticks) with his own sequence and pushes both as it
  ends, so her queue is busy until 26 ticks after his stand; the `crash`
  his `use` posts her runs 0x1003a21c after it — gait 2 (0x1003a27f), the
  chair's `leave` (17 ticks) and her run to him (_busy_until, HIT_FROM ->
  PCHitAfter 3.67, PCHitRun 1.42). After his SHOUT (0x1003b328) the steps
  off the lap restore the station before the hatch's (0x1003a4fe): the
  walk to the pistol on the ground and its `use` (0x1003b0b5, the
  Mother's `standup`), back to the stand, its `give` and the switch back
  (0x1003adf2) — lap_model_s2._restore reads the steps a reaction hands
  on to until the lap resumes, 204's rickshaw repair among them ->
  PCFixSeconds 6.08. E14 at 1 fps: her `die` in the chair to ~259.6, up
  at ~261, the fight ~262-265.5, the bubble back on the pistol at 268.5
  (the model's 268.4) and on the shower at 274.5 (274.4); the port had
  gone on 5.9 s sooner. 214's plan ends 2.8 s later, at 100. And 214's
  shower: the bucket's crash posts Olga her fight in the guarded shower,
  whose `leave` (39 ticks) her route plays first; her step 0x1003bf93 sets
  gait 2 (0x1003c035) and runs her 40 px to the point beside him — HIT_FROM
  -> PCHitAfter 3.33, PCHitRun 1.75, the hit waiting the run's seconds
  where the mobile scene has her in reach already (Routine.run_to_hit_pawn):
  E14's fight icon 398.0 to the wheel's 409.0, 11.0 s; the port's 11.3 (6.3
  before). And 209's hot shoe: the take step 0x10020806 leaves the curtain
  and, with the coal in the shoes (its PRESENT test's other branch), plays
  the `burn` (+70/-15) and the gully's `jump` — 0/0 alone, +30 into the
  open gully (its IsVariant, the drain's linked trick) — so his walk to
  the coal leaves 874/422 or 874/452, not the shoe mat's 804/437
  (code_places_tricked through the trick's own objects, code_places_linked
  -> PCApproach `txt`/`dpxt` per visit, `txtl`/`dpxtl`). The port had it
  twice off: the mobile takes the shoes where he stands (no arrival, the
  put's departure kept) and reads the shoes untricked until RottweilerUse
  clears the put's WasPriming (Item.cs:835) — the in-place use now arrives
  at its station and the use re-reads the tricked departure. E09's coal
  icon 152.0 to the coal's coin 160.25, 8.25 s; the port's 8.17 (9.17
  before); 209's plan ends 1.1 s sooner, at 100. The same two readings
  carry 201: Olga eats at the buffet where she stands (her step 0x1002abfa
  GoTo's the buffet over and over), so her run to the fight leaves its
  hotspot (585/-35), not her level.xml start (633/+13) — 201's plan 0.2 s
  later, at 100 —, and the soaped puddle's crash_short leaves him at its
  `txt` +200 (read as the untricked +80 until then). And the tricked
  visits whose step's IsVariant sends its GoTo to the trick's own object
  where that object's hotspot is another: 214's hatch_open_manip 5 px
  above the open hatch's, the bouquet_manip 8 right and 5 down, the bridge
  behind the opened captain door 20 up (lap_model_s2.code_targets_tricked
  -> PCApproach `xt`/`pxt`, world.pc_ap_tricked: the walk there and the
  departure from there; the mobile never visits the opened door, its next
  station is the wheel) — 214's plan 0.3 s later, at 100. And 111's
  glued vacuum: after the carpet room's `search` (case 20) Level_Laundry's
  case 21 sets the vacuum icon and GOTOs lir/vacuum (0x45654d), case 22
  takes it and GOTOs lir/dirtycarpet (0x456704 — fcn.0044ac80, the GOTO
  step itself, which fcn.00479da0 builds and pushes: tools/pcref/
  exe_scripts.py had not read it) before its vacuum_hole; the mobile runs
  to the carpet first and dispatches the fetch there, and the port's walks
  kept the mobile's geometry (the stations had no PC points). Now the
  search dispatches the fetch (the carpet's case, `Routine.on_zone_changed`),
  the vacuum and the carpet carry their hotspots (pc_walks_s1
  REACTION_TARGETS -> PCWalkPoint: 380/420 and 310/420), and a walk that
  starts where a door's pass left him — the pass taken over by the room's
  handler, or the path ending at the door — leaves the far door's standing
  point (`_enter_played` -> `_pc1_at`: 463/370 in lir, 50 px over the
  floor; 107's walk to the dove from the balcony's door, 402 px, where the
  mobile place mapped to 244) — his walk to the vacuum 28 ticks, to the
  carpet 8. The drier's fire to the vacuum's 25.9 s against E11's 26.3
  (25.4 before), the vacuum to the marbles 27.4 against 27.6 (27.2); 107's
  plan 0.8 s sooner, 111's 0.8 s later, both at 100. And 110's
  extinguisher the same way: the fuel beer's case 8 list goes on after the
  fire with the GOTO to bed/extinguisher (0x460083) and case 9 walks back
  with it to bal/barbecue_burn (0x4602f6: 485/420, 20 px below the
  barbecue's own hotspot) — pc_walks_s1 REACTION_TARGETS and TOOL_TARGETS
  -> PCWalkPoint, PCToolPoint (the point a carried tool's use walks to,
  `Pawn._pc1_item_point`; the mobile's walk goes to the item it fixes, the
  fuel beer) —; and the plant spray after it, used where the mobile stands
  him, is case 12's GOTO to bal/plant (0x4609e2) from the burnt barbecue's
  point, 3 px along and 20 up, 8 ticks (`Routine._pc1_inplace_walk`: a
  station used in place whose PC point is off his; a station's own visit
  again stays — 105's piano replayed after its repair, case 4's ENTER finds
  him seated). E10: the fuel beer to the extinguisher 14.7 s against 14.9
  (14.35 before), the extinguisher to the spray 15.5 against 15.5 (14.8);
  the spray to the slip 17.1 against 16.6 — the slip's place the player's
  banana. A station used in place whose visit opens its PC case (its
  ICON and GOTO) stands that GOTO's no-move ticks where the points
  agree — three: the walk job done inside its first update, the arrival
  read on its second, the GOTO done on its third (two before 2026-10-01,
  the GOTO's done tick unread): 110's barbecue after the plant, 22.3 ticks
  from its icon to the table's against E10's 22.0 (21.1 with two; the
  frames at 12 fps: up from the plant's
  shout at 199.33, off to the table at ~201.1) — pc_durations PCCaseGoto
  per visit (False on a split case's later visits and on another item's
  share of a case: 111's machines, 113's drill after the ladder, 107's
  generator after the chair). And 207's shell (carried 2026-09-30): the `shell_crayfish` on
  her mat posts `crayfish` to Olga, whose step 0x100176b2 leaves the mat
  (9 ticks, to its olga_out 1317/519, right above his point) and runs
  fcn.1000eb19 at her walk; fcn.1000e601 takes the point 50 px beside him at his y (1267/575,
  the left side for an equal x, 0x1000e6fe-0x1000e714 — the model had
  taken the right) and walks her there. The walk step checks the place it
  computes against the room's other actors (fcn.10009889 -> fcn.10009489):
  a step heading at a standing actor within 15 px across and 50 along,
  the movement's target outside that box (0x10009676-0x1000969d: a target
  inside it walks on), sets the movement a detour — a vertical one to 50
  px beside him at the mover's height, the side the room's path allows
  and else the target's (0x1000975d-0x100097c9; on the way up with the
  way back over to the blocked place, 0x100097a5-0x100097c6) — and takes
  the step it recomputes at once (fcn.10009215 at 0x10009807, the check
  returning 0); a walking actor (the flag 0x80000 the step sets on each
  move, 0x1000991b, and the arrival clears, 0x10009a49) stops the step
  instead: a tick without a move, and a movement off a route (+0x2f
  clear) ends there, its target the mover's place (0x10009851-0x1000986d).
  So her descent to the floor line stops at 558, 17 px above him, and
  goes round him to his left and down to the point: 26 ticks where the
  floor route is 43 (lap_model_s2 Geometry.leg_avoid, walk_span's
  `avoid`, HIT_FROM 207 -> PCHitAfter 0.75, PCHitRun 2.33; the same day's
  first reading had taken the detour's tick for a stop: 27, 2.42). E07 at
  30 fps: she is put behind him at 194.25, goes down behind him ~13
  ticks, along to his left from ~195.47, faces the camera from 196.07,
  the fight's cloud at 196.67 — 3.25 s after his stand; the port's 3.08
  (0 before), the video's legs 1-2 ticks behind the model's from the
  leave on (the side step from 195.47 against 195.33, the descent from
  196.07 against 195.92) — the frame pacer's open question ("The frame
  pacer", docs/PC_VERIFICATION.md). The 207 plan's pile fell 0.3 short
  of the collapse with the 3.2 s; v9 moves the second spring after the
  castle (the board on his lap 5): 100 at 497.0 s. The check applies to
  every walk past a visible actor of the room (one in a hideout plays
  `inv`, which the check skips); the lap model applies it on the
  co-actors' runs to him only — his own walks past a standing Olga or
  Mother are not modelled. Their scope, read off the port's own runs
  (case1v, the mobile scene's places, 15 px and 50 px as 0.16 and 0.52 of
  its units): frames of his walks heading at a visible co-actor within the
  box — 201 4, 204 10, 205 12, 207 1, 211 21, 212 37, 213 40, 214 56, the
  rest 0; the chains of 212, 213 and 214 against the gauges stay within
  0.5 s where comparable (213's picnic to the pinata aside, above), so a
  run the check would lengthen has not shown in them. What a detour costs
  by the code: a floor walk heading at a standing actor d px off its floor
  line (|d| < 15) steps off the line to her y + 15 — when she is above
  the walker or on the room path's top edge ([+0x20]) — else to her y - 15
  (0x10009706-0x1000971b; to the target's side where the target is within
  50 px of her x, 0x100096ed-0x10009701), along to her x ± 50 and back to
  the line: |d ± 15| px each way at 3 px a tick, 10 ticks for an actor on
  the line, 2 for one 13 px above it; a walking actor costs the walker a
  tick a step — the route's and the pass's straight movements keep their
  target (+0x2f set by fcn.1000901b and fcn.100090bd through fcn.10008ef4
  -> fcn.10008e19), a direct one ends where it stands (fcn.10008f6a: the
  pass's run to `<actor>_in` and back to the floor). The co-actors' PC stations within 15 px of
  their floor line (PCApproach): 207's Mother at the pool ladder (-4) and
  her deck chair (-13), 211's Olga at the rail (0) and by the kid (-13)
  and its Mother by the kid (-13) and at her deck chair (-2), 212's
  Mother at the red bull (6) and the statue hideout (-1, inside it: `inv`).
  And 210's elephant (carried 2026-09-30): E10's idle first lap against
  the port's, bubble by bubble — the call 25 / 27.5, the basket 33 / 33.8,
  the shop 41 / 42.0, the elephant 68 / 69.0, then his chair 102 against
  94.2 and the next call 132 against 129.7: E10 at 1 fps has him at the
  elephant from ~81 to ~92 — Fifi put down, off to the elephant, its
  trunk up, back to him — where the port stood 2.5 s. By the code his step
  0x10019ddb (after the `put1` of 0x1001a052) polls her at his `fifi_1`
  hotspot and the `help` object's flag (fcn.1000e172, fcn.1000ec67) before
  its `take1`; hers 0x10018239 waits until she is no longer `inv` (the
  `put1`'s objnextanim ms3), walks her to the elephant's `fifi` hotspot
  (60 px, 10 ticks) and plays `dogattack` (80 frames: 82 ticks), and
  0x10017f4a walks her back to his `fifi_1` (the "1" at 0x100ac45c) and
  sets `help` (fcn.10043d66): 104 ticks between his two jobs, 11.17 s for
  the visit (lap_model_s2 CO_CYCLE / co_cycle_ticks, a level's own actors'
  speed records in Geometry). The idle lap: his chair at 102.8, the next
  call at 133.7 (E10 102, 132), call to call 106.2 s against the video's
  107 (102.2 before). The 210 plan's tool belt waited for a window the
  later lap closes: v27 has it wait for him at her chair (~138) and go to
  the beach before his way to the shop — 100 at 428.4 s.
  And 207's board to the bar, frame by frame (carried 2026-09-30): E07's
  icons against the port's idle run (tools/pcref/bubble_changes.py --s2)
  had the bar's span 18.1 s where the port walked 15.8 — the pool board's
  step 0x100169c5 dives past its poll on the Mother in her chair and
  leaves him in the pool (neighbor_hideout), whose `leave` (n_leave, 17
  ticks) the bar step's route plays after its icon and whose
  neighbor_out, 432/286, the walk leaves from — 104 ticks to the bar
  keeper, not the diving board's 93 (lap_model_s2.HIDEOUT_AFTER ->
  PCApproach `tx` -217, `dpx` -4). And the level's first walk, from
  level.xml's 362/583 to the stairs' hotspot 78 px on, ended at once:
  the mobile start sits 0.04 u from the stairs' point, under the walk's
  arrival test (0.03), so the stretch's 10 ticks were lost — a stretch the
  scene has next to no length for now stands its PC ticks out
  (`Pawn._pc_floor_pace`, pc_secs). The idle lap against E07 since: the
  elephant 36.3 / 36.5, the shell 50.6 / 50.8, the towel 92.5 / 92.3, the
  board 108.0 / 107.8 (the bar's icon 1.42 s before the port's: it comes
  before the pool's leave, as Season 1's before a walk's own leave).
  Season 2's idle laps against the icons otherwise: 204, 212, 213 and 214
  within 0.2-0.3 s of the first icon at every station, 205, 211 and 203
  drifting by up to 0.5-0.8 s over 90-100 s, 208's shoe machine and 209's
  Taj and hot shoe splitting a station's time differently (the totals
  agree), 210's call icon 1.1-1.6 s ahead of the port's (the chair's
  leave after it) — read again on the level's clock and the bubble's
  other states in "The Season 2 bubble by the script's icons".
  On the PC's 83 ms tick (since 2026-10-10: the videos' seconds against
  the port's frames, no scale — scratchpad survey tools over idle runs):
  Season 2's first laps (since 2026-10-11 with the scripts' first move
  two ticks after the clock's origin, pcprofile.S2_START_TICKS — runtime/
  README.md "The Season 1 start" —: the first events within 0.08 s of
  the videos, 203 0.00..+0.10 over 86 s, 205 -0.05..+0.17, 207 -0.03..
  +0.16, 208 -0.13..+0.22, 211 0.00..+0.18 to the second rod, 212 -0.14..
  +0.01, 213 -0.06..+0.02, 214 -0.01..+0.01; until then 0.15 s sooner
  throughout:) 203 -0.10..+0.03 s over 86 s, 205 -0.19..+0.15,
  207 -0.14..+0.08, 208 -0.24..+0.23, 211 -0.13..+0.06, 212 -0.15..-0.03,
  213 -0.32..-0.03, 214 -0.16..-0.15, the station to station spans within
  0.1-0.2 s with no drift; 204 -0.39 at the hot dog (41.6 s); 209 +0.15..
  +0.33 by the ice (45 s); 210 -0.20 at the call, -0.54 at Fifi (her
  call to his Fifi 0.32 s short; on the world's steps five a tick and her
  order's push tick, 2026-10-01: -0.19, -0.49, -0.79 by 117 s), -0.69
  by 117 s; 206's lesson -0.35 at
  the call (8.8 s), each errand after it two ticks short (the order, the
  pillows, the give: 41, 70, 70 ticks in E06 against 39, 68, 68), -0.82
  by the hide (23.8 s); 202 -0.21..-0.37 before the player's swim. With
  the walk's pieces timed to their ends (2026-10-10, "Season 2 walks"):
  210 -0.24 at the call, -0.36 at Fifi, -0.25..-0.40 to the deck chair
  (102.5 s), -0.64 by 117 s; 213 -0.12..-0.19 at every icon to the tub
  (100 s); 206's errands three ticks short each (39, 67, 67 — the walks
  walk_span's 50 where they had run a tick over), -0.99 by the hide; the
  rest within 0.05 s of the above. 206's lesson steps go on at the GoTo's
  done tick since (TutorialPC206._goto: the GoTo, pushed without a first
  run, is done on its update after the walk's last move, 0x10007409, and
  the step pushes its sequence there — the take and the give a tick
  later): -0.27 at the call, -0.43, -0.59, -0.74 by the hide, the errands
  39, 68, 68 against E06's 41, 70, 70 — the two ticks each by no reading
  of the code so far (the runner goes on past a done job in its tick,
  fcn.100492a8; the walk step, fcn.10009215, has no tick of its own for
  the run's records), and 210's call to Fifi 0.12 s short the same way.
  Season 1's: 101, 102 and 114 within 0.1-0.4 s over 120 s; 103, 106,
  109, 110, 112 and 113 ahead by 0.3-0.6 s at 100-140 s, a tick a case —
  read on 2026-10-01 as the GOTO's done tick (runtime/README.md, "The
  Season 1 GOTO's done tick"): with it and the world's steps five a tick
  the bubble segments of the idle laps run 0.18 tick short of the
  videos' a segment (32 segments, mean |d| 0.75; 0.64 and 1.00 before;
  since 2026-10-11, the mover's `start` by the animation's name — runtime/
  README.md "The PC profile's Season 1 mover start" —, 38 segments of
  runs/fineQ1 0.21 tick long a segment on average, |d| 0.44 tick, against
  0.24 short and 0.68: the fit's walk and door terms, -1.15 and +1.33
  ticks a walk and a door, are -0.08 and -0.02 — 113's valve +1.8 -> -0.2
  ticks and basin +1.6 -> -0.5, 109's teeth +1.3 -> +0.4, 110's meat bowl
  +1.0 -> 0.0);
  107's potter's wheel and statue had run 5.9 and 4.6 ticks short — the
  case's ENTER enters the wheel (fcn.0047a0b0's variant name at 0x457c7a,
  ENTER 0x457d22 / 0x457ec3: `sit_down` 6 ticks and its leave `get_up`
  6, the model had taken the stool of the IsVariant before it, 2 and 1),
  0.8 and 2.0 since — and its painting 4.6-6.5 long (the model's 216
  ticks from the painting's icon to the camera's against E07's 208),
  +1.7 and +0.6 since 2026-10-11: case 15 tests the tied dove `aux`
  (0x45866d; the lookup finds the level's actors — a name it missed would
  throw core::AssertionException, which only fcn.004130d0's "Problem" box
  catches) and goes to the painting while it sits tied, as E07's laps
  walk from the balcony's door to the easel (68.0-69.1 s) — the dove
  case's walk to bal/dove_free was the freed dove's; and case 18 paints
  the pictures it counts ([this+0x1c] against 3, 0x458bca): the first
  lap's on the empty easel (the SWITCH, a MsgStep, paint1), then paint2,
  paint3 and the clean with paint1, round (`time` 47: 4.17 s, the clean
  lap 6.25; PCVisitFrom 1) where the model had painted nonsense, 42
  ticks (tools/pcref/routine_order.py: the level's actors present, a
  class dword field counted along the walk). And the freed dove's arms:
  Woody's scissors are combine.xml's `bal/dove_free` combination, `aux`
  and the scissors removed, so with the dove cut loose case 15 walks to
  it (the trick's visit, PCWalkPoint 530/420) and case 18 takes its other
  arm — the smeared picture fires (StopMsg, OBJ2 0x458ac4) and he paints
  nonsense on it, 42 ticks, with no clean and no SWITCH, the picture left
  smeared; an unsmeared one is painted nonsense on too (0x458d46, the
  IsVariant of bal/picture_empty and bal/picture), 3.58 s a visit. The
  tied dove's arm (the fire at 0x458931, the clean 1.5 s) had stood for
  both; 107's plan, the dove cut before the picture is smeared, takes the
  other (PCWhenTricked, `world.pc_branch`: its dove 135.25 s, the picture
  140.27, at 100); 105's first
  span +0.9 s (the piano from the start to the football's icon: 11.63 s
  against E05's 10.76), its later spans within 0.1 s — the football's
  `inv` and `fly_into_kitchen` are the football actor's own list, pushed
  by the piano's case beside his (0x46dd16-0x46de40) and polled for by
  the next case before his `look_angry` (fcn.00445040, 0x46ded6-
  0x46df98): 6 ticks of wait after his play where the model had 19 of the
  football's in his own line, the piano's stay 8.75 s (9.83), the span
  10.64 s since (2026-10-01); 104, 107, 108 and
  111 the player's from their second station on, the first within 0.2 s.
  And the linked pairs' coins: the level's done count is its trick
  table's credited records (fcn.1000140b -> fcn.100522e6), so each record
  shows its coin on its own tick — E09's coin bar takes the hot shoe's
  coin at ~142.75 and the drain's at ~144.25, 1.5 s apart as their
  records (the gauge's 142.0 and 143.5), E04's necklace and vase 3 s
  apart. The port booked a fresh pair's two coins at its last record;
  under the profile the first record's coin now comes on its tick
  (Game.pc_record_coin, pc_s2_credit) and the pair's TrickDone books the
  other — the rage was per record already (PCCreditAtLinked,
  PCLinkedPaysAt). The twelve pairs with a later linked record (202's
  rail, 204's necklace, 206's pad, 207's castle, 208's platform, 209's
  shoe and coal, 210's basket, 211's phone, 212's thrones, whip and
  ledge) show their first coin 0-3.5 s sooner; no rating or end moves.
  The whip's credit to the cigars' stays 26.2 s against E12's 29.8, and
  the 3.6 s are the door: the icon moves to the cigars 11.2 s after the
  whip's credit in both, and in E12 the Mother takes the midright/midleft
  pair just ahead of him (her pass from ~182.5 on the episode's clock,
  out in the bench's room at 185.25) while he stands at its near door
  behind her — the pass step's flag 8 (0x10003c54, carried); the port's
  Mother is elsewhere at that point of its plan, and his walk there is
  the model's 135 ticks.
- *The sofa's five sits (2026-09-30, carried).* 101's and 102's sofa
  case plays its sit and runs again while a counter of the class's (+0x14,
  reset to 0 as the sofa is entered) is at most 4 — it returns without a
  yield (101 0x470b7e-0x470b93, 102 0x46fa46-0x46fa5c) — so the ACTION
  plays five times, its name by the counter (101's picker fcn.004707e0:
  sit_remo on 1 and 3, sit on the rest; 102's fcn.0046f4c0: sit_beer on 0
  and 4, sit_remo on 1, sit on 2 and 3; sit 32 frames, sit_remo 27,
  sit_beer 32). The walker had taken the case once (a case returning
  without a yield read as a poll), and the lap model sat him one sit —
  3.8 s where he sits 14.0 (101) and 14.4 (102) with the enter and the
  leave (lap_model.CASE_ROUNDS -> PCUseSeconds). The videos had agreed
  with the short laps by chance: their "32" and "28" were the Sofa icon's
  first span from the level start, where he walks to no sofa; the full
  laps are 41 (E01: the binoculars at 19 and 60, the sofa 36-60 — the walk
  back and ~14 s sat) and 36 s (E02: the beer at 20 and 56), the model's
  now 40.6 and 35.8, the port's idle laps 40.2 and 35.7. 102's broken
  sofa goes back through the sofa's case (case 14 -> 6: the enter again,
  the counter reset) into the five sits: the mobile's redo at the stay's
  PCUseSeconds is the PC's within 0.2 s. Plan 102 v7 waits for his second
  sit after his first beer (100 at 189.1 s); 101 unchanged (100 at 129.5).
  The walker found no other counter of the kind in the level classes
  (0x450000-0x472000: an increment compared against a bound). At 30 fps
  (the bubble's icon changes, tools/pcref/bubble_changes.py): E01's laps
  249.30 -> 289.90, 40.6 s, the model's 40.6; E02's 389.53 -> 425.20,
  35.67, the model's 35.83; 103's cake span 9.80 against the model's 9.75
  (four ACTION steps of their time + 2: the rule holds). Split by icons,
  the sofa's span reads ~0.55 s under the model and the station before it
  as much over (E01: the binoculars 16.90 / 16.33, the sofa 23.70 / 24.25;
  E02: the beer 11.94 / 11.42, the sofa 23.73 / 24.42): the next case's
  ICON is set before the leave its GOTO's walk job pushes (0x475ce6), and
  the model hands the implicit leave (6 ticks) to the station it closes.
  The port pairs it the same way (the sofa's PCUseSeconds ends with the
  get-up), and since the same day its bubble takes the next station's icon
  that far before the stay's end (PCIconLead from pc_durations.py: the
  closing leave the model's legs mark as the walk's, lap_model.WalkLeave;
  Routine.pc_icon_at / pc_bubble_next, the HUD's bubble): 101's and 102's
  sofa 0.5 s, 103's mailbox 0.25, 106's towel 0.58, 110's table 0.92, a
  tick at 105's piano, 107's wheel and 113's ladder — 101's binoculars
  icon at 18.58 s against E01's 18.47. Season 2 the same way where the
  next step's route plays the leave (the step's icon, fcn.100422a5,
  before its GoTo): lap_model_s2.ROUTE_LEAVES / code_icon_leads — in the
  walked laps 208's platform alone, 2.92 s (its second visit's shoe
  machine icon at 96.5 s against E08's 96.0, the level's clock) — and
  207's pool, timed per clip, from its leave's clip on (PCIconClip
  PoolGetOut: the bar icon at 18.13 against E07's 18.50); a step that plays its own leave (E6c2e: 212's
  bench, 213's picnic) shows the next icon after it, as the port did.
  (The two opens left here — 208's first platform visit and 209's Taj
  Mahal against the hot shoe — were the bubble's other states: "The
  Season 2 bubble by the script's icons" below.)
- *The Season 2 bubble by the script's icons (2026-09-30, carried).*
  GameLogic.dll's icon element fcn.100422a5(actor, icon) posts the GUI
  message that sets an actor's bubble — the actor's name at the
  message's +8, the icon resolved (fcn.1004bc95) at +4; the icon is the
  argument pushed first. A step that pushes a null one (`mov [eax], ebx`
  with the prologue's zeroed ebx, or `and [eax], 0`) clears it, and the
  PC shows no bubble at all: E12 none from the bench on to the bull
  ride's icon, E06's neighbour none until the Mother's call. A bar
  (fcn.1000e7f2's object, vtable 0x100ab710, update 0x1000b312: a
  progress message, counter x 100 / ticks, a level tick at a time up to
  its ticks) puts the portrait's progress bar in the bubble's place
  (menuleft.xml's `neighbor_sleep`, HN_dis_001 drained top-down; the
  green is gone some 0.6 s before the end), and the bubble stays away
  after it until a step sets an icon again: E10's awake wait after the
  deck chair's bar (14 s, until the call step 0x1001911e sets the
  Mother's), E02's sea leave after the swim's bar (the rail step's
  route plays it under the bridge's icon). The steps' icons
  (lap_model_s2 LAP_ICONS: the walk's — the step's first run, its GoTo
  under way, run_step(walking=1) — and the arrival's) along the paired
  visits against the mobile items' (code_icons, part_icons): 209's shoe
  step shows the Taj Mahal's (0x10020c72; the mobile's first shoe visit
  showed the slippers — E09's Taj icon 9.13 s in, the port's 9.15), its
  bar step hides the bubble and the take step sets the slippers before
  the curtain's leave (0x10020806); 212's bench step, at the cigars'
  spot, clears it on the arrival (0x10036504) and its leave step again
  (0x1003613a); 213's limberwall step shows the limberwall (the
  mobile's LiveBull the bull's head); 201's second slip runs in the cap
  step (captncap); 202's mat step shows the mat before the beer step's
  beer; 206's harpoon put clears it (0x1002d597), the Fifi take after
  the shot shows fifi and the one after the weights the workout; 208's
  platform bar hides it until the shoe cleaner's step sets its icon;
  210's chair step clears it (0x100195bc) through the `enter`, the bar
  and the awake wait, the call step sets the Mother's before the chair's
  leave, and the elephant's Fifi round runs in a fifi step (0x10019ddb).
  Carried under the profile (tools/pcref/pc_durations_s2.py --icons):
  PCIcon per visit (the icon from the visit's start, '' none), PCIconAt
  (its changes so far into a stay timed in seconds: 207's towel none from
  its bar on, 208's platform none over its bar and the shoe cleaner's
  over the leave, 210's elephant fifi after the put) and PCIconClips (per
  clip of a stay timed per clip: 202's mat and swim, 210's deck chair —
  ICON_STEPS its leave under the call step's icon —, 209's Taj Mahal,
  timed per clip since: its bar's 121 ticks, the leave's 12);
  Routine.pc_think_icon; the Season 2 bubble goes by these alone, the
  mobile sleep bars' think-bubble disable aside (202's mobile bar starts
  on the second visit's lay-down, the PC's with its bar). 203's `melons`
  has no remaster texture — the remaster's splitmelons stands for it.
  The videos' clocks: the HUD clock's second ticks (the last digit's
  white mask) put the level's zero 0.10 s before the HUD shows — level
  time = episode time + 1.37 (E02), 1.57 (E03), 1.40 (E04), 1.17 (E05),
  1.57 (E06), 0.97 (E07), 1.30 (E08), 1.55 (E09), 1.07 (E10), 1.28
  (E11), 0.00 (E12), 0.60 (E13), 0.97 (E14); E01's clock stands at 0:00
  for 5.2 s after the HUD shows (its tutorial box), -3.30. The frame
  comparisons before took the HUD's appearance for the zero (0.10 s
  off). The first lap's bubble events since, port against video (the
  show, the icon changes, the hide): 203 -0.02..+0.37, 204 -0.27..0,
  205 -0.30..+0.36, 207 -0.37 (the bar's icon 18.13 / 18.50) back to
  +0.05 at the towel, 208 -0.19..+0.48, 209 0..+0.43, 210 -0.09..-0.46,
  211 -0.11..+0.37, 212 -0.10..+0.28, 213 -0.13..+0.11, 214 -0.04..+0.10;
  208's shoe machine icon at 5.4 s was the bar's hide (5.53 against the
  port's 5.38, the shoe cleaner's icon 10.57 / 10.38), 209's Taj span
  the Taj's icon over the shoe visit. 202's swim — the rake's icon to
  the sea's bar 14.5 s against the port's 13.4 — is the player's: E02's
  Woody walks through Olga's way to the sub at 26.5-27.5 s (a walking
  actor in her box: her step not taken, fcn.10009489), her walk 5.5 s
  where the model's is 56 ticks; the port's idle has him elsewhere.
  Two tick counts since (2026-09-30): 207's dive clip takes the board
  step's own two ticks after his walk and the pool's `enter` (its job's
  2, the data's 0) — E07's bar icon 18.50 s in, the port's 18.48 (18.13
  before; his walk from level.xml's 362/583 is the model's 162 ticks, the
  door pass's stand the `in` run, not a wait for the Mother) —, and a
  prime leg of a stay timed per clip plays at its PC seconds (202's mat:
  the lay-down, the mobile's prime, 0.75 s where the mobile's 0.5 played
  — the hide 5.75 against E02's 5.94, 5.50 before).
  The fights after a trick (2026-09-30): the step his tricked station
  hands over to sets the icon he waits for the co-actor under — o_hurt_n
  for Olga's (204's 0x10031b2c, 207's 0x10014937, 213's 0x10038221,
  214's bouquet 0x1003a413), m_hurt_n for the Mother's (210's
  0x100192b0, 214's pistol 0x1003a49c), 214's shower the bouquet's step
  it walks on to — and the fight's handler the one of his SHOUT (its
  own, or the wait's where it sets none; 204's 0x10032b6f the
  rickshaw's again, its repair under it): E04's fight icon 5.7 s
  between two rickshaw spans, the port's 5.84 (plan 204, 303.98-
  309.82 s; the station's icon throughout before). The same in the
  flows read elsewhere (lap_model_s2.HURT_STEPS): 213's bull controls
  (0x10037d3b, no SHOUT), 207's board over the closed awning
  (0x100148d5, then 0x100171ee's SHOUT 1), its castle over the towel
  (0x1001513f: o_hurt_n from the castle's fall to the billboard's SHOUT
  2), 206's rabbit shot (0x1002de6a: being_hit, the ramp's repair under
  it), 211's sweets in the women's wc (0x10030d0f's SHOUT after Olga's
  fight, the toilet's icon over the wait and the sign's repair,
  0x10030b9d). The icons: generic/objects.xml's m_hurt_n and o_hurt_n
  (icons/m_hurt_n.tga, o_hurt_n.tga), ship2's being_hit and ship3's
  olgafight; the remaster ships the last two alone, unused by the
  mobile, and the videos show their pictures where the code sets the
  first two (E04's fight at 100-104 s, olgafight's Olga at him; E06's
  Mother at 73 s, being_hit's): PCHurtIcon {'wait', 'shout', 'fix'}
  from lap_model_s2.code_hurt_icons (pc_durations_s2.REMASTER_ICON), the
  port's wait in fear, its angry and a fix clip (Routine.pc_hurt), and
  the 206 lesson's two m_hurt_n icons show being_hit (an empty bubble
  before).
  The repairs a tricked flow hands over to (2026-10-11): the repair's
  step sets its own icon over its walk and repair — 203's generator step
  0x100343a5 a null one, and E03 shows no bubble 127.0-132.0 s where the
  port had kept the microphone's (PCFixIcon ''; the tail to the next
  icon 8.80 s against 8.87) —, and 207's board, a scene step's flow, hands
  over to the spring's repair (0x1001665a after the awning's crash and
  the pool's leave, 0x1001683b after the Mother's fight): the walk back
  to the spring board and its `repair` under the board's icon before the
  bar's step, which the profile had not played — E07 holds the board's
  icon 12.83 s past the credit (123.5 s) while he walks back to it, and
  the spring lies on the floor as he goes (the Ef779 show); the port's
  bar icon came 6.97 s after it, now 12.95 (PCFixSeconds 6.08, linked
  7.17; lap_model_s2._scene_handover).
  Season 1's shout the same way (2026-09-30): the fire's list pushes the
  `shout` icon before the shout (fcn.0047bd00; generic/objects.xml's
  icon `shout`, gui/bubbles/bubble_wut — the remaster's bubble_wut,
  unused by the mobile), which stays until the next case sets its own:
  E01's four tricks show it 5.3, 7.9, 13.4 and 7.9 s where the port
  kept the station's icon; the port shows it from its shout (a step
  with one) to the routine's next action or urgent
  (Routine.pc_shout_icon) — plan 101: 77.15, 88.32, 104.48, 120.82.
  The shout icon's runs — from the `wut` icon (found by template in the
  videos) to the next icon, the tricked reaction's tail — against the
  port's since 2026-10-11, every trick of the fourteen plans that the
  video shows too: within 0.2 s (111's burnt board 9.46 / 9.40 once its
  own clip comes before the shout, its vacuum 13.28 / 13.37 once the walk
  back keeps the shout's icon; 113's chair kit 7.97 / 7.73 and grinder
  9.79 / 9.83 with the steps after the fire after the shout, 5.15 and 9.13
  before).
  Since 2026-10-11 the case's steps after a shouting fire play after the
  shout (the fire's list goes onto his queue above the case's sequence,
  PCAfterShout): the shout icon 0.4-0.5 s sooner at 114's hat, guns, horn
  and gramophone and 0.8 s at 112's rope, as in E14 and E12 — every
  icon of the two levels now within 0.2-0.4 s of the videos' bubble,
  flat.
  Since 2026-10-11 it stays over a ReuseAfterFix redo whose cases set no
  ICON and over a split case's later share (PCRedoShout, PCNoIcon):
  E05's 14 s over the piano's replay (the port's 14.3, the piano's icon
  over the last 8.6 before), E08's 21.2 s over the deck chair's re-sit
  and the lotion (21.1; the chair's icon 8.1 s before), E10's 12.5 s over
  the steak chair's (13.4).
  Its `noise` icon is the mobile's bubble_what already; since 2026-10-11
  it shows from the level class's `noise` case over his run to the pet's
  room, and the alarm's list sets the pet's shout icon as it starts
  there with his search (fcn.0047a690: fcn.00437f70 with dog_shout, else
  chili_shout, 0x47a7d4-0x47a816), where the port had shown the Alerter's
  mad icon from the run's start (Routine.pc_think_icon): E14's dog `?!`
  at 255.27 s and its shout icon at 257.87, the plan's 255.14 and 257.96
  since the whistle is Woody's action (2026-10-11; 256.12 and 258.78
  before; the run 2.82 s against 2.6).
  The Mother's own fight steps set her m_hurt_n as she runs to him and
  hits (207's 0x1001452c, 210's 0x10018d76, 214's 0x1003a21c): her
  bubble being_hit over her hit run (Routine.pc_think_icon, the
  hit_pawn urgent) — plan 210's elephant 332.98-336.32, plan 214's
  pistol 739.32-743.98, her station's icon before. And 205's table:
  his step polls for the guarded table Olga's step shows, then plays —
  its run that sees it and the sequence's first update before the
  `play` (PCWaitFor's `then` 4.5 s, 4.33 before): the waterski icon
  16.43 against E05's 16.57 (16.27); his waterski span stays 0.35 s
  over E05's (the walk back after the skiing: the model's 50 ticks
  along, 3 down and 1 up, where E05 reads ~4.2 s).
  The Mother's bubble the same way (her HUD portrait's cloud against
  hud.think_m, 2026-09-30): her scripts' icons where they are not the
  mobile items' (tools/pcref/pc_durations_others.py ICON_ROLE,
  ICON_CLIPS_ROLE -> PCIconRole, PCIconClipsRole): 209's shop step sets
  the fakir's shop (E09: Ramschid's over her first 13 s; the mobile's
  MotherStart the shoe cleaner), 208's and 209's dressing room is left
  under the next step's icon (Fifi's, E08 36.47 / the port's 36.72; the
  shop's, E09 49.98 / 49.88), 210's check step gets her up under the
  neighbour's icon (its call branch, 0x10018a93 — E10 22.34 / 22.57) and
  keeps none through her awake wait (0x100187d8 clears it), 207's chair
  step leads her out of the pool under the chair's (E07 47.87 / 48.00),
  214's reling step out of her chair under `water` (213's water step's
  too; the mobile's goswim), 211's script sets her none at all and 206's
  none after the lesson (0x1002b9fe). 212's two waits were paired the
  wrong way round (pc_durations_others ALIAS: MumWaitZone4 is the midleft
  room's red bull by its PCApproach, the mobile's bull icon and its
  longer mobile wait) — the red bull's 12.0 s and the statue's 8.67
  swapped since: her bull icon to the whip 15.18 s against E12's 15.30
  (11.88 before), the whip to the bull 17.0 against 17.0, lap for lap
  within 0.2 s.
- *A trick record past its action's end (2026-10-04, carried).*
  Loader.dll stores a `<trick>` record's `time` clamped to its action's:
  the trick parser reads the attribute by name (its global 0x1003c14c
  holds "time", 0x10024e84) and keeps clamp(time, 0, the action's time)
  (0x10009bc9-0x10009c0a; 0x100080d8 is max, then min; the action's time
  at [ebx+0x1c], from its record's +0x28, 0x10009866), so a record written
  past its action's end pays — and plays its jingle — on the action's
  last count (fcn.1000140b's equality with the job's count, fcn.100011f2).
  Four records are: 202's shark (144 on the shark sea's `enter` of 36),
  207's divingboard_spring (20 on the dive's 17), 208's platform_crash
  (39 on the crash's 38) and 213's bullride (43 on the manipulated
  controls' `use` of 27). The lap model reads them clamped
  (lap_model_s2.Data.tricks / jingles, `_records`): 208's platform pays
  and plays its jingle 3.25 s into its stand where 3.33 had stood
  (PCCreditAt, PCJingleAt and the linked variant's); 202's shark 3.0 s
  into EnterSea (PCCreditInClip, pc_durations_s2 CREDIT_IN) where the
  clip's end, 3.17 s, had stood — PCCreditAfter (the record paid as its
  clip ended) is withdrawn from the runtime and the tools. 207's spring
  and 213's bullride stay stand-ins, their flows unread and their credit
  at the tantrum.
- *The trick's jingle (2026-10-04, carried).* The
  PC plays music/jingle_joke.mp3 on its tricks. Season 1: the fire posts
  it through the jingle message after the face when it scores (game.exe
  fcn.00438690 at 0x47be4f; a fire of no points leaves at 0x47bdcf).
  Season 2: an action's record list plays it on the tick of each `<trick>`
  record flagged jingle="true", named or not and credited or not
  (GameLogic.dll fcn.1000140b: the credit block, then the flag +0xc at
  0x10001528, fcn.10041ffb); Loader.dll reads each record's attributes by
  name (0x10009b8f-0x10009c9f: `jingle` a bool, false unless set — 211's
  phone_normal carries it before `time`, which the lap model's record
  regex had skipped; no stand changed). 87 of the 175 records carry it:
  most on the tick of the named record beside them, some on the action's
  tick 0 before it (201's cap and buffet, 202's rail and weeded rake,
  208's tap). SFXEngine.dll plays a jingle as an intermezzo: the start
  closes the music streams with their places kept (0x10003d70), the end
  callback (`restoreVolumes`, 0x10002e10) reopens them there, and an
  intermezzo while one plays is refused (0x10002fa4). The remaster ships
  the clip (MusicPlayer.Joke) and never plays it (PlayJokeMusic has no
  caller). Under the profile `World.pc_trick_jingle` plays it as that
  intermezzo (`SoundBank.play_intermezzo` on a reserved channel, the level
  track paused under it and resumed where it stood, a second refused):
  Season 1 from `s1_fire` when it pays; Season 2 on the read flows' clock
  — the tricked flow's jingle records in the seconds of the stand
  (PCJingleAt, the linked variant's PCJingleAtLinked: lap_model_s2.
  _step_jingles on PCCreditAt's clock, 70 seconds over 56 items and 11
  linked variants; `Routine.pc_jingles` counts them down as the credits),
  207's lift from its start (PCHitJinglesLinked: n_lift's tick 0) —, and
  on the credit of the stand-ins (the flows not read, their credit at the
  tantrum) whose record carries the jingle on its own tick (PCJingle, 9
  items: tools/pcref/coins.py STAND_IN, each item's tricks.xml record and
  the action it sits in). 202's plan: the beer mat's and the shark's with
  their credits (251.28, 271.65), the weeded rake's 0.33 s before
  rake_ground (260.40), the linked rail's 0.67 s before bridge_crash and
  0.42 s before bridge_electrify (307.23, 309.42).
  204's vase, 209's trough, 210's diving board and 212's second throne
  pay in their partner's linked flow (PCLinkedPaysAt: vase_manip's
  `crash_long`, hot_coal's `walk_fuel`, divingboard_oil's `fall_water`,
  the hands' `hit`), whose jingle PCJingleAtLinked plays; 202's weeded
  rake (rake_ground_weed `crash`: the jingle on tick 0, rake_ground on 4)
  and 208's tap (tap_electricity `electrify`: 0, electrify on 4) are
  tricked flows read since (PCJingleAt), and 211's Olga's child pays in
  the cabin phone's linked `crash`, whose jingle rides phone_normal's
  tick (26, phone_loud on 31: PCJingleAtLinked, PCLinkedPaysAt).
  The variants no plan plays (210's octopus turban, 212's whip with the
  spikes, 213's tequila tortilla and manipulated plant, 214's closed
  hatch) have no flow read either.
- *The Season 1 music (2026-10-04, carried).* game.exe keeps a mood
  (+0x3c) and an override (+0x40) on the level state (vf20(name, 0 / 1),
  0x436b20): the mood `normal` at the start, `slow` as the player's walk
  step starts with the job's sneak flag (0x472e90: the actor's gait 1,
  0x472ef2), `normal` as a walk of his stops (fcn.00472cb0, 0x472d8c) —
  the step's jobs are the input handlers' (fcn.0043ef40, fcn.004410b0) —;
  the override `fast` from each pet class's `noise` case, set with the
  noise icon before the run to the pet, cleared as the next case comes at
  the pet (the alarm's list fcn.0047a690 at 0x47a6d5; 105's own at
  0x46ed53). Every 12 ticks the level update posts the override, else the
  mood (fcn.00438280, +8 = 500 ms) to the app's music listener, which maps
  it to the level's set — ingame1 or ingame2 at random (fcn.0040eef0(2),
  fcn.0040ef50) — and SFXEngine crossfades (fcn.10002e90): the same clip
  plays on, another opens on the free slot at the playing one's place
  (fcn.100041d0 -> fcn.100041a0, the three moods one piece at three
  tempos) and fades in over 500 ms while the old fades out, the first from
  its top without a fade (0x1000344f); under an intermezzo the slot takes
  the new clip closed (0x10003129) and it opens at the kept place as the
  intermezzo ends (fcn.10004400 -> fcn.10003d70(1)). The level's first
  update stops the music and posts jingle_levelstart as a jingle
  (0x43b245-0x43b259), so the track opens from its top as that
  intermezzo ends. The reference (tools/pcref/music_tracks.py over the
  fourteen episodes' audio): each level one set (ingame1: E01, E04, E06,
  E07, E08, E13; ingame2: E02, E03, E05, E09-E12, E14), the slow clip at
  the normal clip's place through E08-E14's sneaking walks (E09: normal
  @11.5 -> slow @17.5, @20.5 -> normal @29.5), the fast clip in E11 and
  E13's alarms, the track's top as the clap's 15.0 s end (E09 15.04, E10
  15.02, E11 14.87, E13 15.03 s after its start), each trick's jingle
  holding the track 2.4-2.6 s (E02's five). The options' `dynamicmusic`
  (+0x12, 0 in their reset, gameoptions.xml, copied into the options
  message 0x4e8c94 at +0x15 by fcn.00401840) has no reader located and the
  reference plays the moods. Under the profile's Season 1: `World.
  play_clap` plays the clap as the intermezzo, `World._pc_music_tick` posts
  every 12 ticks from StartGame (the override, `World.pc_music_override`
  from `Routine.start_urgent`'s pet run to `_urgent_arrived`; the mood,
  `slow` while Woody's walk sneaks), `SoundBank.pc_track` crossfades on
  the MusicPlayer channel and a second reserved one with the place kept
  by the track's clock (a clip started mid-way plays its rest, then loops
  whole), and an intermezzo closes the track with its place and opens it —
  or the clip asked for meanwhile — there; the set drawn on a generator of
  the port's own. Season 2's levels have one track each (leveldata.xml
  `music`, the remaster's LevelSounds[1]) and keep the mobile's. Open:
  E02 opened its clip 5.6 s in at the clap's end — a slot's stale kept
  place (fcn.10003d70(1) opens at +0x40), not carried; the PC's
  jingle_joke.mp3 is not in the copy — the reference holds the track
  2.4-2.6 s a jingle where the remaster's clip is 3.68 s (its last 1.58 s
  silence), which the port holds.
- *The Season 2 catcher's approach (2026-10-04, carried).* Of the 23 gait-2
  writes in GameLogic's scripts (the run before a walk), 21 were carried
  (below, "Season 2's runs"); the other two are the engine's: the `fight`
  behaviour's start (0x1003d4d3 -> fcn.10007238) pushes a fiber on the
  catcher (vtable 0x100ab36c, its step 0x10006e9f) whose case 0 keeps his
  gait and walks him (fcn.10006d0a) to 70 px short of Woody on the side he
  comes from, inside the room's path — on gait 2 (0x10006df6) when that
  point lies more than 80 px off and he was walking — and whose case 1
  puts the gait back and plays the fight. The second (0x10007f07) is a
  walk job's own: its first update keeps the gait and, with its flag +0xd
  set, writes 2 before its walk (the step at 0x10007ea1, the constructor
  fcn.10007df9: +0xd its second argument, +4 its third). fcn.1000807f makes
  it with the flag clear — the scripts' walks to an actor (fcn.1000eb19 ->
  fcn.1000e601), 0x1003c61f, 0x1003db6c — and fcn.100080e1 with it set, its
  one caller the player's walk: GoToPosMsg (by name from the input or
  the log, fcn.1004f5cc: position, room, sneaking, door; the handler
  0x10046adc -> fcn.1003de33) makes a job whose step (0x1003dec1) builds
  the leave of a hideout and the walk at 0x1003e007 — so Woody's commanded
  walks write gait 2, `mr`, which he has no record of (generic/objects.xml:
  mg, sn, stair); the mover's lookup fcn.1004999f copies a record only
  where the actor has one (0x100499ea), and the reference's Woody walks at
  mg1's 17 px a tick (the walking speed) — no run of his (read
  2026-10-04). The port walked the
  catcher over at the walk until the mobile's 0.8 u; under the profile he
  runs to the PC's point (`World._pc_catch_approach`: 202's neighbour
  forced from 3 u reaches the hit 1.25 s after the catch, 2.3 s before).
- *The Season 2 end against a catch (2026-10-04, carried).* The level
  update runs its watch walker (fcn.1003fc90 at 0x100445f1: the sights,
  the catch) and then, on its own, the completion check (0x100447f8) —
  a sight or a catch on the tick does not hold it, where the mobile's
  chain (GameInfo.cs:212-236) reaches the win only past both sights. The
  check's success looks at Woody first: with the catch's flag 0x10000 on
  him (the catch's start to the fiber's case 5) it ends the level there
  and then — vf34(1), 0x10041159-0x10041162, past the freeze and the
  `won` step: the board, the beating's and the respawn's rest unrun, no
  life taken; either way the level ends a success (vf34's byte, the end
  message's +4 in fcn.1004256d), a catch before it or not. The last life
  runs the same fiber: case 4 skips the fall (fcn.1004012a at 0x1000634d)
  and sets state 5 without finishing, and case 5 a tick later takes the
  life and ends the level a failure (fcn.10042471: vf34(0),
  0x100424d8-0x100424dc) — the level, its clock and its check run on
  through the beating. The port checked the win only without a sight (a
  seen Woody at the last scene's drop was caught instead), played the
  triumph over the beating when the scene dropped during one (then the
  respawn under it), showed FAILURE after a catch that had cleared its
  won, and ended a last-life catch at the catch (FinishGame there). Under
  the profile now: `World._pc_s2_check` after either catch, the success
  under a catch straight to the board (`_pc_s2_success`), won set at every
  success, and a last-life catch on the fiber to case 5
  (`_catch`, `_after_hit`, `_pc_lives_out`). A forced catch by the
  Mother at 207's last credit (probe: the plan, lives 3 or 1): the hit
  454.567, the scene's drop 454.767 the board, a success, no life gone;
  a last-life catch at 300 s: the hit 306.567, the fight's 51 ticks, case
  5 at 310.900 — FAILURE, no lives.
- *209's fakir and shoes by code (2026-10-03).* The fakir's step pushes
  the fakir's `spit` (actor="fire_fakir/fakir": its own queue — his steps go
  on without it) and his own `burn` (time 12): his stand the burn's job and
  the step's ticks, 16 (1.33 s; the video-read 0.5 before, the model had
  counted the spit as his). The shoe step puts the shoes on the mat and
  enters the curtain (23 + 12 ticks): the mobile's first shoe visit (ShoeOff,
  TadjMahalEnter) 2.92 s — the leading 0 of 2026-09-23 had it end at once
  and left the enter in the Taj's stand, which is now the bar and the leave
  (11.08; 12.08 before). Idle lap 106.8-107.0 s (runs/ff209bidle; the model
  106.0, the port 109.0 before). The level's first walk and the fakir: his
  next icon 9.15 s in (the video's 8.76).
- *111 under the PC scores.* Badinfos' E11 chains the eight in one lap
  (the thermometer's jumps, tools/pcref/thermo_jumps.py, and his bubbles:
  the trap on the basement walk-in 155.8, the washer 179.5, the drier
  195.5, the glued vacuum 221.8 — his vacuum icon from 215 — the marbles
  249.4 by the bed on his walk from the board to the balcony, the ironing
  board 278.8 as he passes it on his way to the tank, the fish tank 301.3,
  the airer 322.2 on his arrival at the rack — the order read off the
  frames on 2026-09-26, the earlier reading had the tank and the board
  swapped), every gap 16-29 s, seven ticks: the PC data's 79 points make
  the 100. The drier-to-vacuum link is a run: Woody walks through the
  living room, the dog wakes and barks, and the `noise` alarm — the `?!`
  bubble from 205, 9.5 s after the drier's fire, as its shout and repair
  end — runs him up from the basement into the carpet's room (26.3 s;
  his walk there takes the port 27.6, past the drier's 27.5 s window). The PC rules the port had to take from game.exe
  and the data: the dirty carpet is a room trigger
  (`level_laundry/trigger.xml`: `position="room" type="always"`; the
  mobile's OnChangeZone skips the carpet, Rottweiler.cs:188, and only the
  dog's yell sends him, cs:485-510) that runs Level_Laundry's case 20 —
  his `search` — then cases 21 and 22, and the glued vacuum is that case's tool (the playing trick,
  above); the board burns only between his give and his ironing (case 8's
  give switches in bed/ironingboard_clothes, the one variant Woody's use
  burns, and case 16 irons it, 71 ticks — the mobile's phase; the
  `Primed: true` of 2026-09-11 put the port in the other half of the lap
  and is withdrawn); the washer and the drier are one station each, a
  tricked one ending it; and the stations last the PC's actions (the
  detergent 1.33 s, the give 0.33 and the ironing 5.92, the rack's
  putclothes 1.5 and take 0.33, the feed 1.92, and since the same evening
  the machines' legs — tools/pcref/pc_durations.py). Under the
  room-pointer catch the balcony and the study are reached only through
  the bedroom, so the bed hides Woody: the board goes in while he is on
  the balcony, the airer's bird food while he is at the tank. The plan
  (v17) arms the rest over two laps — the shovel on his first kitchen,
  the paperknife on his second, the machines and the trap while he is
  upstairs, the carpet, the vacuum, the tank and the bedroom marbles on
  his third descent — and plays his third lap: the trap 261.4, the washer
  283.0, the drier 297.7, the vacuum 324.4, the marbles 349.5 (Badinfos'
  are the bedroom's too, 2.4 s after he leaves the board — on the balcony
  they came 30.2 s after the vacuum, its window 30), the board 375.7, the
  tank 397.4, the airer 421.7: 8/8, 79 points, seven ticks, 100.
- *The neighbour's gaits (2026-09-23).* game.exe moves an actor by the
  speed record of his gait (+0x38: mg, sn, mr, mrwc, mgbowling1, skate1,
  piewalk — the facing tables 0x51b5f0 / 0x51b648), and the level classes
  set it before a GoTo — directly or by a step (fcn.0045f6b0) — and back
  to mg at the next case. The Season 1 neighbour runs (mr/mrwc 18 px a
  tick along the floor, 9 up and down, against his walk's 8/3) on every
  `noise` case (the pets' bark, 107-114), the toilet and first-aid rushes
  (102, 103, 105, 106, 108's rinse), the twisted antenna's shout (101,
  102), the extinguisher's fetch and the way back to the burning barbecue
  (110), 113's main valve after the flood and heat valve after the hot
  heater, and 112's way back in after the skate; the skate slides at
  skate1's 18 and the bowling ball goes to the window at mgbowling1's 9.
  The profile had walked every urgent at the floor record; it now runs
  those (`Routine._pc_runs`, the overlays' PCRunTo, `Pawn._pc_gait`,
  `pcprofile.GAIT_PX_PER_TICK`) and shows the walk set on the urgents the
  PC walks (111's vacuum and carpet). 113's valve station after the flood
  and the hot heater is the switch alone (bas/valve_on.switch_off, 0.33 s,
  for the mobile's grab and FixMid), and the lap's own valve and fuse
  visits are the switches and the take (0.33 s each, where the walker's
  false branch had put 2-s surprises): the run and the stations bring
  him to the fuse box ~11 s earlier than the plan of the day before, and
  Woody can no longer put the fuse back between his lap-1 take and his
  drill — the plan (v9) cuts the ladder and puts the fuse on his second
  lap, after the chair, the bedroom marbles and the grinder.
- *Season 2's runs (2026-09-23).* GameLogic.dll keeps the gait at the
  actor's +0x3c (the tables 0x100de870 / 0x100de8dc: mg, mg, mr, mrwc,
  mgbowling1, skiwalk, mg_fifi, stair); a level script sets it to 2 before
  a walk (fcn.1000e3e0), and generic/objects.xml gives the neighbour, the
  Mother and Olga mr1 18 / mr0 9. Carried where the mobile has the same
  moment: 206's pillow errands (six writes 0x1002ea9b-0x1002f0c4 — the
  mobile's Urgent DeckChair / Pillows / DeckChair); the neighbour's runs
  to the Mother's `call` — her callneighbor action (generic/objects.xml,
  behavior="call" on the neighbour), whose handler in his script sets the
  gait to 2 — on 210 from his beach deck chair to hers (the handler
  0x1001b4f6 -> 0x1001911e, the write 0x10019270; the Urgent CallRTMother)
  and on 208 when she finds Fifi gone (0x1001e50f -> 0x1001d828, the write
  0x1001d889: to the rake if it is tricked, where he crashes, else to the
  blades; the Urgent MotherRott the tricked Fifi injects, the rake
  crashing him on the way by NoticeWhenWalkNearby) — every Season 2 Urgent
  runs under the profile (Routine: pc_run); 211's run to the ringing cabin
  phone (0x1002fd04 — the alarm, CabinPhone's PCRunTo) and to the WC after
  the sweets (0x10030e07 — the toilet run); and the co-actors' runs to him
  after his crash, each a gait write before fcn.1000eb19's walk to
  "neighbor" — the mobile's hit-pawn of the trick item's
  PawnToAffectWhenTricked, run where the item carries PCRunTo
  (World.play_angry; pc_reactions.py RUNTO_S2): 201's Olga at the damaged
  buffet (0x1002ad27), 204's at the rickshaw (0x10033486), 205's at the
  table tennis (0x1002637e), 206's Mother to the ramp on the rabbit's crash
  (0x1002bbd1), 207's Olga to the destroyed sand castle to lift him
  (0x10017606), 210's Mother from her deck chair when Fifi falls off the
  elephant the bat tricked (fifi's `fall` is behavior="crash" on the
  mother; her script's handler, vtable 0x100aca38 slot 4, 0x10018e15 ->
  0x10018d76, the write 0x10018dd9 — since 2026-09-23; the mobile's
  Elephant hit on her, which had walked), 214's Olga after the shower and
  the bouquet (0x1003c035, one handler) and its Mother after the pistol
  (0x1003a27f); the stairs keep their records. Their other walks to him
  the PC walks. 201's tutorial is the PC's own since 2026-09-24 (below,
  "201's tutorial": after the combo's crash_long the script puts him at
  the entry, runs him to the shout spot, wheezes and shouts). 205's
  nailed water ski is carried since 2026-09-24: after
  the ride — whose record pays as it ends — the script runs him back to the
  ski (0x10024fde: gait 2), he pants there (`pant`, 34 ticks), shouts and
  repairs it (0x1002512d) before the lap goes on (0x10024929), where the
  mobile plays the anger and the fix at the ride's end and walks back on
  the skates to put them (SkiWalk, 8.5 s from x -5.8 to -3.7 on the 205
  run); under the profile the tricked ride pays at its end and its anger
  and fix wait for the station's next visit, reached at a run, after the
  pant standing (PCTrickReturn, tools/pcref/pc_reactions.py RETURN_S2;
  `Routine._pc_defer_angry`, `_pc_return_use`) — the scene 25 s from the
  ride's start where it had been 29.5.
  A PC mechanic the mobile lacks — the `failed` action of
  every level's game object (§2.6) dispatches the neighbour's `run`
  behaviour (0x1003e278: the alarm sound, a running GoTo fcn.100080e1,
  `search`) — carried: a lost game's surprise onto the object runs
  (Routine.pc_run_next); on 201 the `run` reaches the tutorial's
  director, which relays it to him with the toolbox as the object
  (0x10027407, TutorialPC201.on_behaviour / _nb_run); nobody comes on
  212 and 213. The `fight`
  step (0x1003d8a3: gait 2, the walk to Woody, `fight_woody`) is the
  registry's other generic behaviour. The catch fiber itself (0x100061dc)
  sets no gait.
- *201's tutorial (2026-09-24, carried).* The PC's 201 is not the
  remaster's lesson: GameLogic.dll runs it as two scripts, the invisible
  `aux` actor's director (steps 0x1002818c ... 0x10026640, one a level
  tick until it stores the next) and the neighbour's (0x1002aac8 ...),
  which hand each other the `tutorial` behaviour (fcn.1004000a) and wait
  on it (fcn.10013269). The director opens with the welcome box
  (fcn.1001029b: the level waits for its button), then the messages
  (fcn.100101f3, ship1/strings.xml) and their gates: waypoint1 (bottomleft
  450) and waypoint2 (bottomright 1000) reached — fcn.1000e2bd, the
  actor's y the sign's and |dx| within the dword at 0x100cc814, 50 px;
  each MSG step first waits for Woody to move, fcn.10008874 = his flag
  0x80000, set through a movement (fcn.10009489; the walk step sets it on
  each move, 0x1000991b, and clears it on arrival, 0x10009a49) — the chest opened
  (soapchest_closed hidden, 0x10027df6), the soap taken (fcn.10049cec),
  waypoint3 (1200) reached: TUTENTRY(neighbor) — his demo lap from the
  bridge (the entry's neighbor_entry, -150): the hat (lookaround 43 +
  use 73 ticks), the buffet's flirt (59), the closed puddle's slip (11,
  +80 px), the rail's look (48), the left slip (11, -100 px, from the
  puddle's neighborleft hotspot) — its step tells the director as it
  starts (0x1002a4ea), the trickable puddle is shown (0x10027ac5) — and to
  the hat to wait. The soap on the puddle, then Woody in the lower deck
  (either bottom room, 0x1002791d) sends him: the soaped puddle's
  crash_short (41, +200 px), SHOUT 1, the rail's look, the wait there;
  the vanity bag opens (0x10027820); the hairpin taken, waypoint4 (430)
  reached, the toolbox marked (0x10027581), the game on (the level's slot
  0x50), the knife (0x10027407) — or the lost game's `run`, relayed with
  the toolbox as the object (the hurry / auweia / wait1 / wait2 / goback
  steps: Woody and the neighbour in bottomleft is the thrashing, Woody in
  topleft escaped, then the neighbour out of bottomleft, then Woody at
  the toolbox again); the buffet cut, Woody down again (0x1002725b): the
  left slip, the hat, the damaged buffet (the flirt sends Olga's
  buffet_crash, his crash 44, her fight; then 0x10029a6c's SHOUT 1 — its
  level the ebx the step sets to 1, `xor ebx, ebx; inc ebx`), the
  repair (19), the wait at the buffet; then the combo (the chest marked
  unless he holds soap, the rail and the puddle marked; combo2 / combo3
  for the half done), combo4 and Woody down (0x10026d08): the crash_long
  by the open rail (75 ticks, `auweh` and `owe`), the entry
  (0x1002968d: fcn.100418f6 at neighbor_entry, the gait 2), the run to
  neighbor_shout (240), the wheeze (30 frames), SHOUT 2 (0x100294fc),
  then danke (the spaghetti pot opens) and the free lap from the puddle
  (0x100291cf -> 0x10029063: the rail still open is repaired, 19 ticks,
  before the look). The neighbour camera (0x1000f51a on, 0x1000ebbf off)
  follows him from each of his latches to its end. Carried under the
  profile (runtime/tutorial.py TutorialPC201, the overlay's PCTutorial,
  tools/pcref/pc_tutorial201.py; the plan tests/plans/pc/s2/Level201.txt):
  the director's steps by address, its texts, markers and signs over the
  remaster's arrow and sign strips, the welcome box; Woody starting at
  level.xml's 300 in bottomleft (the respawn's point until 2026-09-25; the
  PC's is topleft, the virtual hideout's room, §2.5), the neighbour at
  the bridge; the doors open (the remaster's stair locks are its lesson's);
  the chest, the puddle, the vanity bag and the spaghetti pot the mobile
  items locked until the director shows their open twins, the rail and
  the hat open from the start; his script on the mobile routine — the same
  five stations — by phase (`_nb_demo`, `_nb_slip`, `_nb_buffet`,
  `_nb_combo`: the action list set, the waits as the stations'
  FreezeAfterCompletion), the aftermath in Routine._finish's tricked stop
  (`pc_trick_hook`: the credit as the crash ends, the placement, the run,
  a stand for the wheeze — the remaster has no wheeze clip —, the shout);
  the shout after the wheeze (`pc_shout`, World.play_angry: SHOUT 2
  where the lap's puddle step shouts 1; the other shouts are the items'
  own, "the tricked visits" below);
  the free lap's first rail visit plays the repair (FixMid) and the look
  at their ticks with the rail shown open until then; the stays and moves
  of the free lap by code (lap_model_s2 LAP_START 201 = 0x10028f86: the hat
  9.67 s, the flirt 4.92, the look 4.0, the slips 0.92 at +80 / -100 px,
  the left slip from `neighborleft` — PCApproach `x` per visit,
  pc_walks_s2.VISIT_HOTSPOTS), the tricked stands (code_stays_tricked:
  crash_short 3.42, crash_long 6.25 — PCUseSecondsLinked —, the damaged
  buffet 3.67, the sauced hat 8.08). The plan reaches every message and
  rates 100 (4/4, 244.6 s). Against Badinfos' E01 (the level clock):
  the demo's walk from the bridge to the hat 4.2 s from the TUTENTRY
  (the video ~5.5 ± 0.5 s: the camera cut at 0:12, at the hook 0:17.5),
  moveaway's TUTENTRY to the crash_short 10.9 s (video 9-12 s), moveaway2's
  to the buffet crash 25.8 s (video ~25 s), combo4's to the crash_long
  11.3 s (video ~12 s); the crash_short's coin on the video ~0.9 s into
  the crash (4 fps frames 1:23.1 -> 1:24.0), the port's at its end —
  the credit moment is Season 2-wide (below, "the tricked visits").
- *201 on the original's ticks (2026-12-26).* The plan runs on the
  original (tools/pcoracle: the welcome box clicked by the runner, the
  `tutorial` legs waiting on the director's boxes; 3222 ticks) and the
  port's replay is on its ticks throughout — the director's 21 messages
  (waypoint1 in tick 2 ... danke in 2620, the box cleared in 2719), the
  camera's five pauses of Woody (129-648, 868-1079, 1485-1933, 2261-2617,
  3030-3196), the neighbour's 15 icons and four records (1014, 1812, 2408,
  3086; `auweh` is called again in 2403 and adds nothing) and Woody's 21
  walks. The times in the entry above are the records' Loader times; a
  job on the queue is two ticks more (the crash_long 77: 2397-2474, the
  wheeze 31: 2499-2530, the buffet's repair 21: 1934-1955, the rail's 20:
  2788-2808) and the steps' own ticks come on top (runtime/README.md "The PC profile's
  Season 2, tick for tick": the lesson's conventions, Woody's handler
  steps, the mini-game made the tick after his arrival). The level's
  random(n) is a Mersenne Twister seeded with the app's GetTickCount and
  logged in the gamelog (§ the same section, "The level's generator"):
  seeded with the run's own, the port ends the level on the run's
  freakout3.
- *The tricked visits (2026-09-24, carried).* A Season 2 station's
  tricked visit is its step with the trick in the scene — the combine.xml
  combination the mobile item's inventory makes: its object shown, its
  ingredients with remove="true" hidden (201's soap: soappuddle for the
  waterpuddle) — and the step then plays the variant's DoActions, a SHOUT
  (fcn.1000f977 or the builder's fcn.1000fede), often a `repair` and the
  switch back. Four things in it were the mobile's under the profile: the
  tricked use lasted the untricked stay (the whole use paced to
  PCUseSeconds); the reaction clip came from the trick record's `laugh`
  (PCLaugh), where fcn.1000f977's action is picked by the SHOUT's own
  last parameter, the step's constant (0 shout2_light 2.17 s, 1 shout2
  2.17, 2 shout2_hard 7.08, 3 shout2_high 2.17 — "Season 2 reactions"
  above; 204's gong pushes 3) — often a register the step sets: 208's shoe machine pushes
  the zeroed ebx, 201's buffet `xor ebx, ebx; inc ebx`, 212's bull `xor
  edi, edi` and more, 203's toilet 2 with both its paper and its flush
  tricked and 0 with one (`push 2; pop eax` or `xor eax, eax` by the step's
  bytes); the repair was folded into that clip's pace; and the coin came
  as the tricked use ended, where fcn.1000140b credits a record on the
  level tick its `time` equals the action's elapsed count (the cmp at
  0x10001455, from the action step's playing state at 0x1000254d) — 201's
  crash_short pays 5 ticks in (the video: the crash from 1:23.1, the coin
  flying at 1:24.0 on 4 fps frames of E01), not 41. Carried per item from
  the lap model (tools/pcref/lap_model_s2.py code_stays_tricked:
  `tricked_presence`, the station's own parts where two mobile stations
  share a step, TRICKED_STEP / LINKED_STEP for 201's tutorial steps;
  pc_durations_s2.py): PCUseSecondsTricked (the parts up to the SHOUT),
  PCShout, PCFixSeconds (the repair, 0 none), PCCreditAt (the record's
  second into the stand) — Routine._use paces the tricked use and times the
  credit (`pc_credit_timer`, World.pc_s2_credit), World.play_angry plays the
  mobile's angry clips at the SHOUT's pace and then its fix clips at the
  repair's (none where the step has none). The linked trick is the same
  step with both tricks in the scene (mobile_linked: the TrickItem's
  LinkedItemTrick) where that changes its DoActions — 202's damaged rail
  over the eels' pond plays crash, electrify and leave, SHOUT 2, where the
  crash alone plays crash and leave, SHOUT 1 — or another step of the script
  (201's crash_long, LINKED_STEP); its stand, SHOUT and repair
  (PCUseSecondsLinked, PCShoutLinked, PCFixSecondsLinked), the item's own
  record's second (PCCreditAtLinked) and the second the linked trick's own
  record pays (PCLinkedPaysAt: the first record the item-only variant does
  not play) — fcn.1000140b credits each named record at its own `time`,
  so the ladder's linked arm pays apart (`pc_credit2_timer`,
  World.pc_s2_linked_credit; `_s2_credit(part=)`, the arm's amount settled
  by the first part, before the trick's OnTrickDone marks the pair), and
  the pair is done with its last record: the level's done count is its
  trick table's credited records (fcn.1000140b -> fcn.100522e6, the count
  fcn.1005225b against the reachable fcn.10052272), so 202's level ends on
  bridge_electrify after its rage, not on bridge_crash. Linked stand / SHOUT /
  repair / own credit / linked credit, s: 202 bridge rail
  8.75/2/1.58/4.25/6.08 (bridge_crash, bridge_electrify); 204 jade
  6.58/2/1.0/1.0/4.17 (jade, vase); 210 dog basket 7.42/1/-/1.75/3.25
  (fifi_bone, fall_water); 212 parrot ledge 10.67/0/-/-/4.17 (boat, the
  ledge alone has no record). Two script elements the model had taken for
  timed are done on their first update (the element returns 1 at once):
  Ef82b hides an object (vtable 0x100ab984, update 0x1000cf2a) and Efac4
  sets an actor's flag (vtable 0x100ab9a8, update 0x1000d037) — which
  times 205's tricked rockets (3.08 s) and 210's linked dog basket. Stand / SHOUT / repair /
  credit, s: 201 buffet 3.67/1/1.58/0.42, hat 8.08/1/-/4.42, puddle
  3.42/1/-/0.42 (linked 6.25); 202 bridge rail 6.42/1/1.58/4.25; 203
  bicycle 5.33/0/1.58/3.5, flush 5.25/0/1.58/1.5, paper 14.67/0/1.58/10.92,
  watermelon 5.5/1/-/3.0; 204 hot dogs 9.75/1/-/9.0, jade 4.75/0/1.0/1.0,
  karate 3.25/1/1.58/1.17; 205 sand lion 5.92/0/1.58/4.75; 207 towel
  1.17/0/1.58/0.42, sand castle 8.25/0/-/4.25; 208 arms bowl 7.0/0/-/4.33,
  shoe machine 4.08/0/1.58/1.42; 209 cow 9.92/1/1.58/4.92, ice cream
  4.42/0/1.58/2.67; 210 dog basket 5.17 (no SHOUT)/1.75, turban shop
  3.83/0/-/1.92; 211 diving gear 6.83/1/1.58/0.83, rod 3.42/1/-/1.25, life
  jacket 5.33/1/1.58/2.08; 212 throne 6.25/0/2.0/4.0, cigars 6.0/0/-/3.58,
  bull 6.75/1/1.58/3.67, whip 6.25/0/1.58/3.92, parrot ledge 8.67 (no
  SHOUT), bench -/1; 213 cement bath 14.67/1/-/5.83, live bull 4.0 (a look,
  no SHOUT), carnivore 7.75/1/-/4.92, tortilla 4.5/1/-/1.67; 214 hatch
  10.83/0/-/0.83; 205 rockets 3.08/1/-/2.33; the other partial rows (a
  part of unknown length: 204's rickshaw credit 2.0, 207's elephant SHOUT 1
  credit 13.08). The rest carried on 2026-09-24 (later), the flow past the
  station's step read where the step itself has no SHOUT
  (lap_model_s2 TRICKED_CONT, CONT_SCENE, TRICKED_VIA, TRICKED_ROWS):
  the model had also taken three script elements for timed — the camera
  on the neighbour (Ef51a: the builder fcn.1000f51a sets the flag 8 only
  for a nonzero last argument, and with it the update fcn.1000d31a waits
  while the level's slot 0x50 answers [level+0xc] != 0, the mini-game
  object the level update runs at 0x10044816-0x1004482b: Woody's game
  running; else done at once), 207's pose element (E2f40 appending
  fcn.10014c5c's, vtable 0x100ab990, update 0x1000cfaa: the actor's
  animation set, 1 at once) and an object shown (Ef779: vtable 0x100ab978,
  update 0x1000ce9c) — and the tricked run starts from the scene the
  lap's walk has at the row (lap_state: 209's shoe mat holds his shoes as
  he leaves the curtain; the opening scene had sent the model down the
  coal path). Stand / SHOUT / repair / credit, s: 204 gong 5.0/3/1.58/3.17
  — the elvis hits him, the action's behavior `gong` sends his script to
  0x10032f52, whose tricked branch is the leave, SHOUT 3 (the one Season 2
  step that pushes 3), the camera off and the repair; 205 skis
  17.33/1/1.58/6.0 — the run back and the pant (2.83, PCTrickReturn) before
  the SHOUT; 209 hot shoe 2.75/0/-/1.42 (with the drain open 8.83/1/-/1.42,
  gully_open at 2.75); 207 elephant 15.5/1/-/13.08; 211 sweets
  2.08/1/2.0/1.25 — the run to the toilet, wcright's puke (40 ticks, the
  toilets' PCUseSeconds: ToiletWomen 3.33, ToiletMen 3.08; its record
  wcright at 27), SHOUT 1, the sign's repair; 214 wheel 12.5/2/-/4.58, up
  on the bridge from the opened door with the captain drugged; 206 weights
  13.0/1/-/8.33 (the flea blanket: Olga's laugh on the manipulated
  dumbbell) and dynamite 13.83/1/-/8.5 (the adhesive's bag taken, then
  0x1002c550's lookaround and the reling's explode); 210's dog basket
  alone plays no SHOUT anywhere in its flow (PCShout -1: no reaction);
  203's stage is broken by the generator's tights alone in the PC (cn_c2
  combine.xml has no microphone trick; the stage step asks for
  generator_manip, 0x1003450b) — the mobile's DieselGenerator activates
  the Microphone's trick: the stage's crash (enter, the image's crash, the
  stage's `crash` with its record stage at 8, leave) 13.25/1/1.58/6.92
  (lap_model_s2 TRICKED_BY); a SHOUT with no repair after it in a step
  that hands over off the lap takes the repair of the step it hands over
  to (203's generator 0x100343a5, 212's bench 0x10035fdf, 213's washing
  tub 0x1003761c: 1.58 each, 0 before);
  214's captain's door is visited tricked in neither game (the mobile's
  CaptainDoorBehavior swaps his routine's door for its ExtraItem,
  Item.cs:2606-2623; the PC's door step goes on up to the wheel) and its
  40 is paid nowhere. Two flows the walker had read short (later the same
  day): 213's live bull — the limberwall step tests its own byte +0x28
  through the step object reloaded into eax (0x10038ab1; the constructor
  clears it, 0x10038cf4, the charge sets it, 0x10038c18), which the walker
  had left unknown: the first visit with the flowered bull charges him into
  the wall (the horseshoe's and the bull's `inv`, the limberwall's `crash`
  with its record limberwall at 66, the beehive shown, SHOUT 3), 8.58/3/-/
  5.5, the mobile's 20 the record's; 212's parrot ledge — the level's aux
  script (me_c1's `aux`: the factory 0x10034dba registered at 0x1001265b,
  its update 0x10034fec) has the fed parrot eat (parrot_manip's `use`,
  actor aux) and shows its shit on the ledge (fcn.10034e05; the show
  element built at 0x10034f09 by fcn.10014cf7, vtable 0x100ab978) before
  his visit finds it (0x10035577): the crash on it (cliffcrash, the record
  shit at 5), 7.75/0/-/0.42, and with the boat 9.75/2, the boat's record
  at 3.25 (lap_model_s2 AUX_UPDATE; 208's and 210's aux updates leave the
  tricked scenes as they are — 210's drains the pool after the valve's
  tongs, a combination with trick="false" the mobile has no item for).
  206's rabbit on the launch pad (lap_model_s2 TRICKED_ARM): the load step
  0x1002e3df asks IfVariant ramp / ramp_manip — the rabbit on the ramp at
  the load arms the shot, which follows the harpoon's take (0x1002e27f,
  whose IfVariant harpoon / harpoon_manip picks shootrabbit, 81 ticks,
  harpoon_fifi at 49, or with the rubber rubberrabbit, 73: harpoon_fifi
  40, harpoon_rubber 45, rubberrabbit 50); the shot's behavior fifi_crash
  sends the Mother to him and his being_hit step 0x1002de6a waits for her
  fight's latch ([step+0x24], fcn.10013269) before SHOUT 1 and the ramp's
  repair (19 ticks, 0x1002dbc4). The lap's shoot step 0x1002d948 asks
  nothing, so a rabbit put on after the load waits for the next load;
  without it the take step's rubber branch shoots the rubber bear at once
  (0x1002da29: 69 ticks, harpoon_rubber at 40, SHOUT 1) and goes on to the
  put past the shoot step, and the put step switches a manipulated harpoon
  back (0x1002d578: a rubber put on after the take is gone). The mobile
  fires the pad at its first visit after the trick and lets the plain pad
  shoot the tricked harpoon (harpoonAux, TrickItem.cs:896-902). Carried:
  Level206RoutineBehavior's PC arm counts the pad's and the harpoon's
  visits of the lap round (the mobile's LaunchPad, Harpoon, LaunchPad,
  Harpoon, LaunchPad are the rows load, take, shoot, put and Fifi's take)
  and plays the pad's other visits and the harpoon's take under an armed
  pad plain (Item.pc_masked); the pad fires at the shoot after an armed
  load (PCTrickArm [1, 2]: 6.75/1/1.58/4.08, linked 6.08 with the records
  at 3.33, 3.75 and 4.17 — PCExtraPaysAtLinked, the ExtraCoin206 and its
  completion at its own tick — and the Mother's fight, PCHitSeconds 3.25),
  the harpoon's rubber alone at the shoot — the mobile's structure has
  it there: the pad toggles prime three ways (load, shoot, Fifi's take:
  its prime leg, its use, its unprime leg), the harpoon two (take, put),
  and the harpoon's rubber (UseAtOtherPlace) fires through the pad's
  DependsOn at the pad's use, the PC's order (the take, the walk to the
  ramp, the rubber bear, SHOUT 1, the walk back, the put); the PC decides
  it at the take, so the take marks the harpoon's GotTricked (the mobile
  marks it only at the put, a lap late for the DependsOn), a rubber put
  on after the take leaves the shoot the bear's and is dropped at the put
  (PCTrickFire [1, 2]: the rubber bear 5.75/1/-/3.33, the walks the
  port's own between the stations). harpoonAux is off under the profile.
  206's plan awaits the count 6.
  The co-actor's hit: 204's rickshaw 3.67/0, 207's shell 4.67/0, 214's
  shower 4.0/1, bouquet 4.17/1 and pistol 18.33/0 (the shot and the
  Mother's `die`), 210's elephant 9.08/1 — his action's behavior (204's
  hurt_neighbor on Olga …) is posted as its job ends and her script runs
  her to him (gait 2) and plays the generic `fight` (fcn.1000eb19: Olga 42 ticks,
  the Mother 39; the action's behavior olga_fight / mother_fight on him),
  his behaviour handler then sets the step with the SHOUT and no repair
  (204 0x10032b6f, 207 0x1001596a, 210 0x1001a379, 214 0x1003ba90 /
  0x1003b677 / 0x1003b328). When his SHOUT comes, read on 2026-09-24
  (late) and corrected on 2026-09-25: DoAction (fcn.10002cd5) builds a job
  (vtable 0x100aa19c) with its participants and the caller queues it on
  the acting actor alone (fcn.10049216); an actor's queue (fcn.100492a8)
  runs its head job each tick and asks nothing of any other actor (only
  its own flag 0x100000, the camera's freeze); the job (update
  0x100020c0) sets its participants' animations in its states 0 and 2
  only (0x10002301-0x100024e9: the object's `inv` once at the start, `ms2`
  at the end), ends by its ticks (+0x28 up to +0x24, fcn.100011f2) and
  posts its behavior as it ends — state 2, fcn.1004000a at 0x10002708
  with the action record's +0x1c / +0x20, the behavior and its actor (the
  start's message, fcn.100018a6, carries the job's +0x14 / +0x18, a text
  the GFX shows: "string" / "alreadyininv" of fcn.10002d71's callers;
  "Behaviours are posted as the action ends" below). So he waits in his
  fear pose through his action's end and her walk, is `inv` through her
  fight (its object is he), shows `ms2` as it ends, and its olga_fight /
  mother_fight sets his step's latch on the tick after: his SHOUT follows
  her fight — the mobile's order (RoutineActionHitPawn: the target hidden,
  its parked angry resumed at the hit's end). Carried since 2026-09-25
  (Routine._hit_begin / _hit_pawn_done, play_angry's affect, the mobile's
  flow): she sets off as his tricked use ends, her hit hides him and lasts
  the fight's ticks (PCHitSeconds), his angry resumes at its end; the
  early set-off of 2026-09-24 (World.pc_affect_early) and its two kept
  hand-offs (214's StopOlgaInfiniteLoop sent to her next pose, 207's
  linked lift) are gone with the reading. 207's sand castle with the hedgehog on the
  towel: its linked step (lookaround, the hedgehog's splash 45, the
  castle's fall 22 — its behavior kid_cry on Olga) hands over to
  0x1001513f, which re-runs until the destroyed castle shows Olga's
  `n_lift` (fcn.1004948f, the object's animation, against the global
  n_lift; her script runs her there, 0x100175f0) and then plays his
  billboard (`bill`'s enter, 56 ticks, the record bill at 30), SHOUT 2
  and the camera off (LINKED_CONT): PCUseSecondsLinked 9.17,
  PCCreditAtLinked 4.25 (splash_crayfish), PCLinkedPaysAt 7.33
  (mat_hedgehog), PCHitSecondsLinked {Olga: 2.5} (the lift),
  PCResumeHeadSeconds 2.17 (the billboard from the lift's start: the poll
  sees her `n_lift` as it begins) and
  PCExtraCoinLinked 30 (bill, paid and done at his resume: the level's
  done count is its records, so the level ends there — 207's plan awaits
  the count 7), PCShoutLinked 2; the castle's own amount is the PC's 20
  (the mobile's 40 was its linked total's share). 211's sweets with the
  sign swapped (lap_model_s2 TRICKED_RUSH): the puke at the women's wc
  carries the wcright record at 27 of its 40 ticks and the behavior
  `puke` on Olga, whose handler (0x100318ce) queues her wc `mad` (34
  ticks) and makes her fight step 0x1003183a her next (the generic
  `fight`, 42); its olga_fight sets his step's latch +0xd (0x100301fb),
  on which 0x10030d0f plays SHOUT 1, then the sign's repair (the walk to
  it, 34 ticks, and its `repair`, 24). The mobile loses the after-toilet
  angry — StopUrgentAction reads the interrupted action's item
  (ActionManager.cs:597), the fishing rod by then — and pays the extra
  with the sweets' own. Carried: the after-toilet angry is the rush's own
  item under the profile; the puke's job posts `puke` as it ends, her mad
  starts on the offer and her fight follows it, so his SHOUT follows the
  puke by her mad and fight (76 ticks, PCHitSeconds 6.33: the mobile's
  HitPawnSequence OlgaWCMad, HitPawn — 3.0 until 2026-09-25, the mad and
  fight less the puke under the start reading); the
  wcright record — the Toilet211 extra coin and its completion — pays
  2.25 s into the puke (PCToiletPaysAt, World.pc_s2_extra_credit); the
  repair's walk to the sign, below. Open, with numbers: 210's
  TurbanShop 27 and 213's Tortilla 15 and PlantCarnivore 15 + PCExtraCoin
  20 had been dropped from the overlays by the stays writer of 2026-09-12
  (it replaced its patches' sets) and are back. The repair's walk:
  211's sign after the women's wc (34 ticks, then its `repair` 24: 4.83,
  PCFixSeconds), 203's generator after the stage (32 and 19: 4.25) and,
  since 2026-10-04, 212's bench from its leave's neighbor_out (54 and 23:
  6.42) —
  the repair plays where he stands for the walk and the repair, and his
  next walk leaves the repaired object's hotspot (PCFixDepart,
  lap_model_s2._repair_walk); a station tricked through its DependsOn
  pays its dependency's record at its tick (206's pad shooting the rubber
  bear: the harpoon's PCCreditAt), and a linked variant needs the
  station's own trick too.
Plans (runs/sw18s2, all 14 at 100; 207's plan awaits the count 7 — the
  billboard's coin is paid at his resume, 426.1 s; 206's the count 6,
  253.5 s; 201 at 238.0, 203 at 206.5, 204 at 339.3, 210 at 277.1, 211 at
  261.9, 212 at 875.2, 213 at 393.3, 214 at 792.6): 202 v6 piles its chain within one lap, the rail over the pond last (its
  sawfish placed while he is at the shore and in the sea, the swim step's
  flag 4) — the mat's 20 at 279 s to the electrify's 30 at 349 s, 69.4 s
  of decay, just over the top (the rail first a lap earlier spreads it over
  71.5 s: 99.3); 214 v4 plays the shards round a lap later from the deck
  chair (the tricked hatch holds him in Zone02 until too late for it) and
  its fish and bouquet in the windows of the laps after the second fall
  (100 at 796.6 s); 204 and 211 hold at 100 as they were.
- *214's handshake (2026-09-23).* The Mother's script (GameLogic.dll:
  fcn.1003a379, vtable 0x100b05b8, its first step 0x1003a0ae) starts her
  in the awake step 0x10039e6c — to the deck chair and in (its `enter`,
  sitdown, 9 frames), flag 4 off, `awake` — and waits there on her
  handler (0x1003a2bb): `standup` sends her to the sleep step 0x1003a0b8
  (the chair's `sleep`, flag 4 on, fcn.1000e7f2's bar of 600 ticks,
  0x1003a1e0), whose continuation is the reling step 0x10039f34 (the
  chair's `leave`, getup, 16 frames; the walk; the reling's `use`, 80
  ticks) and back to the awake step; `crash` sends her running to him
  (0x1003a21c, gait 2) and then to sleep. `standup` is the pistol's: its
  `use` carries behavior="standup" for the mother (ship4 objects.xml),
  posted as the use's job ends. His pistol step (0x1003aa93) tests her after
  the walk — her current action the deck chair's and her flag 4 clear
  (0x1003abc9-0x1003ac19) — and otherwise plays `wait` and re-runs each
  tick (0x1003ad7d) until she sits awake. The mobile's Level214 pair is
  the same shape driven by events (mother_sleep at his play's end,
  mother_sit / mother_wake swapping the pistol's sets and releasing his
  WaitWatch) and races: a sit while he walks to the pistol leaves his
  WaitWatch with no release — the deadlock the PC stays had hit. Carried
  under the profile: RottweilerMotherBehaviour polls her each tick while
  he waits at the pistol and fires mother_sleep as his play ends — the
  mobile's moment, cs:116-119; as PistolPlay started until 2026-09-25,
  the start reading (the pistol's stay its `use` alone); MotherSleepBehaviour plays her
  sit at the chair's `enter`, her sleeps at the bar's 600 ticks and the
  get-up at the `leave` (PCSitSeconds / PCSleepSeconds / PCGetUpSeconds,
  tools/pcref/pc_durations_others.py BARS), MotherWait at the reling's
  6.7 s (PCUseSecondsRole); his stays are the code's (lap_model_s2, which
  now reads the hatch step's own byte and the bouquet's IsVariant null
  test: the hatch 5.17, the shower 3.58, the bouquet 4.17, the door 4.33,
  the pistol 8.25). The idle lap under it is 85.3 s against the model's
  90.3 and the video's 91 (shower to shower; the 75 of the 2026-09-06
  table had dropped the CaptainWheel span, the door's bubble, now paired
  in tools/pcref/laps_natural.py); her cycle is 83.4 s, so she sits back
  in her chair about 2 s before his next pistol and he does not wait.
  The old plan's windows were the mobile pace's; 214 was re-planned to it
  (tests/plans/pc/s2 v2): the shards round at once after the take, out of
  Zone02 each time through the Zone01 door while he climbs to Zone04 —
  its only way out before her reling walk — Woody in her chair while he
  comes up for the door, and the door, the mug, the wheel and the ammo
  right after one of his pistols, so the wheel's 80 (559 s) and the
  pistol's 40 (583) pay on one lap: 100.
- *202's mat and swim (2026-09-23).* The neighbour's lap in GameLogic.dll:
  the rail (0x1002168e: `lookaround`, the bridge's `look`), the mat
  (0x10022c8d: mat_hn swapped for mat_hn_guarded, its `enter` — laydown,
  behavior="tongue" on the kid — and fcn.1000e7f2's bar of 120 ticks), the
  beer (0x1002299f: the `use`, getbeer 64 frames, then its `leave`, getup,
  behavior="kid_cry" on Olga), the rake's walk-by (0x10022589) and the
  swim (0x10022410): the walk to the shore, flag 4 on, and `waitsea`,
  re-run each tick, until the `sub` object shows (0x100224a8-0x10022563).
  Olga's script (fcn.10022ecb) answers `kid_cry` on her mat (0x10023601 ->
  0x100233ed): `wakeup`, `leave`, the walk to the beach sub, its `take`
  (takesub) and the switch that puts the sub into the sea (0x10023087),
  then back to her mat. His dive step (0x10022046) pushes the kid's dive
  (sub_dive, 191 frames; the shark's 223), the switch to the beach sub and
  its run ashore onto the kid's own queue (fcn.1000aeb8's sequence,
  fcn.10049216 on the actor fcn.1004ba02 finds for `kid`, 0x100220a1-
  0x100221e3) and hands over to the bar step (0x10021d68) at once, which
  goes into the sea (its `enter`, entersea) for 97 ticks — he waits for
  none of the kid's actions (the video's second lap: 4 s at the shore,
  into the sea as the shark's fin shows, pc_nfh2_all_720 at 459-461 s;
  read on 2026-09-25 — until then the dive and the run ashore were held
  as his, 62 ticks each by the kid's play_remote loop); its
  continuation is the rail, whose GoTo leaves the sea (leavesea). The
  tricked sea is the shark's (0x10021fb9, 119 ticks), and its record
  `shark` sits on the shark sea's `enter` at 144, which the Loader clamps
  to the action's 36 ("A trick record past its action's end"): the coin
  and the rage come on the action's last count (fcn.1000140b), ten
  seconds before the bar is over. The mobile plays the same clips — [WaitSea,
  EnterSea, SeeSub, LeaveSea], her [BeachLayDown, TowelSleep,
  TowelLaydown, BeachGetUp] and OlgaPutSub, frame for frame the PC's at 8
  or 10 a second — with a fixed WaitSea, and its kid cries at his Rake
  start (ActionManager.KidActions), which ends Olga's sleep loop at its
  round. Carried under the profile: the mat per clip (PCClipSeconds: the
  lay-down 0.5 s, the bar's 120 ticks over the seven sleeps, the beer
  5.33, the get-up 0.42) and the swim per clip (EnterSea 3.08, SeeSub
  8.08, SeeShark 9.92, LeaveSea 1.67) with WaitSea held until Olga's
  Submarine use has ended (PCWaitFor; and 10.33 s more until 2026-09-25,
  the kid's dive read as his), the shark paid 3.0 s
  into EnterSea (PCCreditInClip; at the clip's end, PCCreditAfter, until
  2026-10-04; World.pc_s2_credit — the overflow's tick
  counted there), Olga's clips at the PC's (PCClipSecondsRole: lay-down
  0.67, wake-up 2.92, get-up 0.67, the sub's take 1.5) and her sleep loop
  cut at once on the kid's cry (the PC's handler wakes her on the next
  tick); the rail's stay is the code's 10.67 s. tools/pcref/lap_model_s2.py
  closes the lap with three readings of the same day — a poll's re-run
  takes the object it waits for as shown by the other script, another
  actor's action lasts its actor's animation first (Loader.dll's rule
  since 2026-09-25: the longer oneshot of the actor's and the object's),
  a bar's hideout is the one the step has just shown — and times it at
  80.7 s plus the wait for the sub; the idle lap under the profile was
  81.7 s (Olga's sub reaches the sea 4.7 s after he reaches the shore),
  and is ~77 s mat to mat without the kid's dive (2026-09-25), against the
  video's 70 (the first lap, from the level's start on the mat) and
  90-94. The earlier stays (the video's: the mat 0.5, the swim 9.5, the
  rail 21) had made it 60 s. 202 was re-planned to it (tests/plans/pc/s2
  v5): the rail pays at his lap-3 rail and the mat, the rake and the
  shark on his lap 4 — 104, the collapse, 100; v7 (2026-09-25) the same
  chain a lap-length earlier, 100 at 307.6 s.
- *210's call (2026-09-24).* The Mother's script (GameLogic.dll): her
  sleep step 0x10018c0b walks her into pool/deckchair (its `enter`,
  sitdown, 9 frames) for fcn.1000e7f2's bar of 240 ticks, the chair's
  `sleep` and her flag 4 on (0x10018d60); at the bar's end the check
  0x10018983 looks at his current object (fcn.10049190). Not his beach
  deck chair: the awake step 0x100187d8 — the chair's `awake`, her flag 4
  off (fcn.100185e5), a bar of 180 — and the sleep step again. The chair
  with his flag 4 on: she stays awake and the step re-runs each tick. The
  chair with his flag 4 off: her sequence is the chair's `leave` (getup,
  16 frames) and `callneighbor`, whose behavior="call" (generic/
  objects.xml, posted as its job ends, 21 ticks) his handler 0x1001b4f6
  answers on the offer — his call step 0x1001911e plays his chair's
  `leave` (17 frames), swaps
  the guarded chair for the plain one and runs him (the gait write
  0x10019270) to her chair's `neighbor` hotspot, where her order step
  0x10018682 polls for him (fcn.1000e172) and plays `order`: its
  behavior="order", posted as its job ends (18 ticks), sends him on on the
  tick after (0x1001aecc: the walk to Fifi, the
  `tickle`, 40 frames by the bone's bark — 19, the tickle_fifi of his, until
  2026-09-25 — then the take 0x1001aac8) and her back to the sleep
  step. Her call, her wait and her order stand where she got up (the
  chair's `mother` and `mother_out` hotspots are one point). His chair
  step 0x100195a4 is the chair's `enter`, a bar of 120 ticks and the
  `wakeup` (0x10018f4a), after which a flag element (fcn.1000fac4 — the
  only one of mask 4 in GameLogic.dll, 0x1001902c; its run 0x1000d037
  calls the setter) clears his flag 4: he sits awake, seen by the catch,
  until her call. The mobile's pair is the same shape driven by the data
  (MotherWakeSleepBehavior's check on his current item at her look's
  start, the calls' PawnToStopInfiniteAnimation ending the other's loop at
  its next round): her look always, a loop's round of latency both ways,
  and her walks between the chair and the call spot (1.0 and 2.3 s).
  Carried under the profile: her chair per clip (PCClipSecondsRole: the
  sit 0.75, the three sleeps 6.67 — the 240, which the mobile's repeat
  from TargetSequenceIndex 2 plays alone, the pillow pose none — the look
  15, the 180, the get-up 1.33); the check as her look starts
  (MotherWakeSleepBehavior: he away — the look and the sleeps again; he
  in his chair — the look held until his flag 4 is off, then the get-up);
  his chair per clip (the enter 0.58, the sun 2.5 × 4, the wakeup 0.33)
  with the awake loop held until her call begins and 1.83 s more — her
  call's job and the offer's tick (PCWaitFor `at` start and `then`; at
  once until 2026-09-25, the start reading) — and his flag 4 off from it
  (PCHideout, tools/pcref/pc_catch_s2.py with the flag element); his three
  stands at her chair her order's push, job and the offer's tick, 0.56 s
  each (PCClipSeconds Stand_Left; none until 2026-09-25, 0.53 until
  2026-10-01) and her wait held until he has come and a tick more — her
  poll (fcn.1000e172) reads his position in the tick of his last move and
  pushes `order` without a first run (fcn.10049216 at 0x100187ab;
  PCWaitForRole `then` 0.083, E10's call to Fifi 0.10 s nearer, 0.30 s
  short still: his run 56.8 ticks against the model's 59 — its last
  stretch cut by the arrival test, the model's 59 since 2026-10-10 ("Season
  2 walks"), the call to Fifi 0.12 s short —, its icon a tick
  late); a station of the same PC object
  reached with no walk (`Pawn._pc_departure_step`: her call spot and her
  chair; the routine actors only); his stays the code's from her order on
  (tools/pcref/lap_model_s2.py LAP_START: Fifi's tickle and take 2.5, the
  shop 6.33, the elephant 1.92, the put 1.0). A clip of 0 s is skipped
  (the AnimPlayer's clip_pace). The idle lap under it is 98.7 s call to
  call, the lap quantized by her checks (35 s, 180 + 240 ticks, each one
  he misses); the model with the PC's walks — 62.8 s of legs where the
  port walks 53.4 on the mobile rooms — comes to ~101, the video's first
  lap to 107 (the stays before, the video's, had it at 86.8). The v23
  plan rates 100 under it (runs/call210s2c: 262.7 s); its notes were
  re-timed (v24). With the behaviours at the actions' ends (2026-09-25)
  his lap is 3.4 s longer at the call (the call's job and offer before he
  leaves his chair, her order's before he goes on) and her naps later
  with it: the v25 plan takes the fishing net on her first nap on its way
  round to Zone03 (the v24's, on her second, had her wake on Woody) —
  100 at 296.0 s.
- *205's table (2026-09-24).* The neighbour's script (GameLogic.dll:
  its constructor 0x10025a88 starts him at the mat step and arms the
  step's `talk`, byte +0xd) walks him to Olga's mat (0x100258fd) and
  plays `talk` — behavior="pingpong" on Olga (cn_b2 objects.xml, posted
  as its job ends: 2 frames, 3 ticks) — then a wait element of 72 ticks (fcn.1000ca24, vtable
  0x100ab804: its run 0x1000c9de counts them down), and goes to the table
  (0x100254d5), where he waits, the step re-run each tick, until the
  guarded table shows, then plays `play` (51 ticks), whose behavior="sun",
  posted as its job ends, sends Olga back; then the skis (0x100251eb: `skiing`, 208 ticks, the
  ride's translations; 0x10024e37: the gait 5, skiwalk, back to the ski
  and `putski`, 7 ticks), the chef
  (`cut_eel`, `eat_eel`), the rocket (`ignite`), the sand lion
  (`lookaround`, `kick`; the kid's `dirt` and `build` are the kid's own
  sequences) and the mat again. Olga's script answers `pingpong` on her
  mat with its `wakeup` and `leave` (0x10025b2a) and walks to the table,
  where she swaps it for the guarded one (0x10025d76) — off her mat
  already, straight to the table — and `sun` with the walk back and the
  mat's `enter` (0x1002621c). The mobile's pair is a mutex handshake: he
  parks at the mat until her mat use ends — its sun loop set to end at its
  round by his arrival (ItemToStopInfiniteAnimation), up to 11 s, then the
  wake-up and get-up at 8 a second — and plays Tennis at the table at
  once, she parks there until his Tennis ends. Carried under the profile:
  his mat a timed mutex (PCUseSeconds 6.17 — the talk and the wait; her
  abort of it ignored), her mat's loop cut on the talk's offer, 0.33 s
  into his stay (PCBehaviourAt: the talk's job and the offer's tick,
  tools/pcref/pc_durations_s2.py BEHAVIOUR_AT; at his arrival until
  2026-09-25) — ItemToStopInfiniteAnimation at once; not on the mat yet,
  her next mat use passes at once, `Item.pc_cut_pending` — the mat's clips at the
  PC's ticks under her (PCItemClipSeconds: the lie-down and the get-up
  0.67, the sun loop 7.58, the wake-up 2.83), his Tennis held until her
  table use has begun and played for the `play` (PCWaitFor `at` start,
  4.25 s; her table mutex ends with his use, the mobile's
  PawnToAbortMutexOnFinish — at the play's start until 2026-09-25, the
  start reading's `abort`), and his stays the
  code's (the ride 17.33 and the put 0.58, the chef 4.58, the rocket 2.5 —
  7.25 and 2.17 until 2026-09-25, the chef's `cut_eel` by the neighbour's
  `wait` loop, the rocket's by his start_rocket alone —,
  the lion 7.08; tools/pcref/lap_model_s2.py now reads the wait element, a
  step in phases — the mat's `talk`, then its wait — and a level's own
  actor record over the generic one; the put's 0 of the first carry was the
  anims parser's: an empty `<animation … />` or `<object … />` took the
  next one's frames, which it gives back since — `putski` 7 frames, 204's
  gong 42 and jade dummy 45, 211's ladder 51, 209's fakir `spit` 18 in the
  model's lap). The idle lap is 101.6 s against the
  video's 102 (116.2 before; the model with the PC's walks 111.9). The v3
  plan rates 100 under it (runs/p205c: 334.5 s with the ski's return, the pile on lap 3); its
  notes were re-timed (v4).
- *207's board (2026-09-24).* The neighbour's script (GameLogic.dll): the
  board step 0x100169c5 walks him onto the diving board and plays `wait`,
  re-run each tick, until the Mother's current object is her deck chair
  (fcn.10049190 against pool_deckchair), then `dive` (54 ticks) into the
  pool (its `enter`, 0 ticks), whose `leave` (16) the bar step's walk plays;
  then the bar's `order_drink` (90), the elephant (`lookaround` 43,
  `spit_at_elefant` 83), the shell on Olga's mat (`shell` on the guarded
  mat, 68), the kid's castle (`lookaround`, his `splash` on the kid, 50)
  and his towel (the mat's `enter`, a bar of 120, its `leave`). The
  Mother's script bathes in the pool (0x100140af: its `enter`, m_enter 41,
  a bar of 200) and sleeps in the chair (0x1001447d: sitdown 9, a bar of
  240); her check 0x100141e0 at the chair bar's end keeps her there while
  his room pointer is the pool (fcn.10040a7d, none mid-pass) and else
  sends her to the pool again (the chair's getup 16, the pool's m_leave 50
  on the way). The mobile's pair: Level207MotherBehavior prefixes his
  board sets with WaitWatch as she enters the pool ladder and releases it
  at frame 49 of her ladder leave, and her DeckChair and PoolLadder uses
  cycle by themselves. Carried under the profile: the board's sets keep
  their WaitWatch and it is released as she sits in the chair (her
  DeckChair use), her chair's last sleep is held while he is in the pool
  room (the behaviour's PC arm), her clips at the code's ticks
  (PCClipSecondsRole: the sit 0.75, the sleeps 6.67 each, the get-up 1.33,
  the ladder's enter 3.42, the swims 8.33, the leave 4.17), his board per
  clip (the dive 4.5, the get-out 1.33) and his stays the code's (the bar
  7.83 — 7.5 until 2026-09-25, the keeper's `order_drink` by his own
  animation alone —, the elephant 10.5, the shell 5.67, the castle 7.75, the towel 10.92;
  tools/pcref/lap_model_s2.py LAP_START 0x100164ee with Olga's mat shown,
  LAP_PRESENT). The idle lap is 100.0 s (109.3 on the video's stays, whose
  towel was 0.8 s); the model with the PC's walks 106, the video 107. 207
  was re-planned (v7): the bartender, the ice bucket and the tap during
  his lap-2 shell and castle, the pile on lap 4 and the board with the
  awning on lap 5 — 100 at 441.7 s.
- *204's stays (2026-09-24).* His script is a chain but for one message:
  the gong step 0x10031e1d plays the gong's `use` — the elvis figure's
  hit_gong, 42 ticks, whose behavior="gong" is on him — and waits in the
  idle step 0x10031b70 until his handler (0x10033236) sends him on to the
  gong's `leave` (0x10032f52); then the hot dog (`lookaround` 43, `use` 16),
  the jade dummy's `look` (45), the rickshaw Olga sits in (`use`, pull, 70)
  and the headbanger (`use`, 51). Olga's script only enters the rickshaw
  and waits in it. His stays are the code's (tools/pcref/lap_model_s2.py
  LAP_START 0x10032f52): the hot dog 4.92, the jade 3.75, the kart 5.83, the
  karate 4.25, the gong 3.5 (the video's had the kart at 1.0); the idle lap
  is 84.3 s, the model with the PC's walks 92.8, the video 81. The plan
  still rates 100 (the pile on lap 4: 100 at 314.6 s).
- *Behaviours are posted as the action ends (2026-09-25).* GameLogic's
  DoActions job (the update 0x100020c0 of the vtables 0x100aa184 /
  0x100aa19c) walks its action list in three states: state 0 sets each
  participant's animation (the object's objanim, the actor's actoranim),
  makes the engine's watch entry for an action whose `noise` is above 0
  (fcn.1004008d, 0x10002478 / 0x100024af) and sends the start message
  (fcn.100018a6 — the job's +0x14 / +0x18, a text for the GFX's visitor
  slot 48, 0x1000a220: fcn.10002d71's callers pass "string" and
  "alreadyininv"), the job's count to the longest action's time (+0x24);
  state 1 counts +0x28 up past it (fcn.100011f2); state 2 sets the next
  animations (objnextanim, actornextanim), posts each action record's
  behavior (+0x1c) to its behavioractor (+0x20) — fcn.1004000a at
  0x10002708, the watch registry's record the level update's walker
  (fcn.1003fc90) offers on the next tick — and ends the job (the end
  message fcn.100019f7). The abort slot (0x10001d1b) sets the next
  animations and posts the behaviour too when the record's byte +0x24 is
  set (0x10002009-0x1000203f) — the `always` attribute, Loader.dll's
  default "true". Loader.dll stores the record's time at +0x28:
  time="N" as N, time="auto" as the longer of the actor's animation (the
  action's actor's set) and the object's (its gfx's set) less one, at
  least 0 — a oneshot's frame count, a loop or a missing animation -1
  (0x10004781 with its flag 1: the anim's loop byte), "inv" not asked
  (0x10009704-0x10009842). So an action's behaviour reaches its actor
  the Loader's time + 3 ticks after the job's first update, as the
  action ends; the reading of 2026-09-24 (posted as it starts, from the
  start message) is withdrawn, and with it the start carries: the lost
  game's run, 203's shout, the co-actor's fight, 205's talk and play,
  210's call and order, 211's puke and 214's pistol (the sections above,
  corrected), and 213's bull (below). tools/pcref/lap_model_s2.py
  `Data.loader_time` / `job_ticks` give the numbers, and its
  `action_ticks` follows the same rule since the same day: an auto
  action's time is its governing animation's — the longer oneshot of
  the actor's and the object's, not the actor's first with loops counted
  (205's chef `cut_eel` by the chef's cut, 31, not the neighbour's `wait`
  loop, 63; the rocket's `ignite` 30; 207's bar `order_drink` 94; 210's
  Fifi `tickle` by the bone's bark, 40). The elements' own ticks are
  carried too (2026-09-25, later): an action counts its whole job, the
  Loader's time + 2 (`action_ticks` = `job_ticks`); an element done on
  its first update takes its tick — the sequence (vtable 0x100ab6c0,
  update 0x1000ad52) pushes each element with a first run (fcn.10049246)
  and returns 0, and the queue runner (fcn.100492a8) goes on only past a
  job that is done; the bars (fcn.1000b154's counter, 0x1000b3a7-
  0x1000b3b3) and the wait element (0x1000c9de) last their ticks
  exactly; and a step takes its own — the script's job (213's neighbour:
  update 0x10037726 -> fcn.1000e131) runs the step and returns 0, the
  step's sequence pushed without a first run (fcn.10049216) starting on
  the tick after, and a step that walks has the GoTo's first tick before
  the walk (the GoTo job, fcn.1000e3e0 -> fcn.10007a10, pushed the same
  way) and its done tick after the arrival (the job sets +0x14 as the
  actor arrives and returns 1 on its next update, 0x10007670 /
  0x10007409): 3 ticks a walking step, 1 a step at the place of the
  last (`step_ticks`, with the step's first timed part; 2 since
  2026-09-27 — the GoTo's first update already makes the walk's first
  step, "Season 2 walks" above). The laps the
  model closes grow by 0.9-2.4 s (202 88.8, 203 106.8, 208 87.3, 209
  109.3, 211 87.1, 212 127.3, 213 125.8, 214 92.2 s), each stay by
  0.1-0.5 s; 208's plan parks through Zone05 at once after the rat
  (`park!`, the gate had held Woody there a lap) and 211's waits for the
  Mother's sleep before her lap-3 visit to the child — all fourteen at
  100 (runs/end6s2). 204's gong already waited for the strike's
  end (its stay the strike's 42 ticks) and 202's `kid_cry` rides the
  mobile's crying at his next station, the mat's `leave` over. Under it
  210 and 211 were re-planned (210 v25: the fishing net on the Mother's
  first nap, 100 at 296.0 s; 211: the child and the phone from Zone02
  once she is back asleep after her lap-3 visit to the child, the
  overflow at 259.6 s), and all fourteen Season 2 plans rate 100
  (runs/end2s2); Season 1 and the mobile regression are byte-identical
  (end1s1, end1mob).
- *213's bull (2026-09-25).* His controls step (0x10037e80) walks him to
  bottomleft/bullride_controls and re-runs each tick until Olga stands at
  the bull's hotspot (fcn.1000e172 on bottomleft/bullride_olga), then
  posts `bull` to her (fcn.1004000a, 0x10037f5e — the step's own post, as
  he arrives) and plays the controls' `use` (activate, 11 frames); his
  next step waits for `leave` (the latch +0x20) and passes on the tick it
  is set. Olga's bull step (0x10039078) walks her to the bull and waits
  for her `bull` latch, then plays bottomleft/bullride_olga's `use` (the
  `ride`, 81 frames — `crash` with the manipulated controls shown),
  whose job posts `leave` to him as it ends (82 ticks). The PC's span
  from his walk to the controls to his going on: the walk (57 ticks) and
  the ride from the tick after his arrival to the offer of its `leave`
  (84) — 141 ticks, 11.75 s, against the video's 12.0 (the port's had
  been 17.2: the controls 0.3 + 0.4 and a 6.4 s wait split off the video,
  and his wait released at the round of his loop after her mobile 10.1 s
  ride). Carried: the controls' stays the code's (PCUseSeconds 0.92, the
  `use`, and 0.08, the latch step's pass; `STAYS_CODE`), no stay on the
  wait (MechanicalBullControlsWait's loop ends on her `leave`), her
  ride's clip at its frames (PCClipSecondsRole BullRide 6.75), her
  waiting loop cut 0.08 s into his controls (PCBehaviourAt: the `bull`
  offer; the mobile's once-loop flag at his use's start) and his cut
  0.17 s after her ride (PCBehaviourAtEnd: the job's tick past the frames
  and the offer; the mobile's once-on-end flag) — `Routine.
  _pc_behaviour_cut`.
- *The overlay writers' shared patches (2026-09-24).* tools/pcref/
  pc_walks_s2.py rebuilt its keys (PCPass, PCApproach, PCRoom) by dropping
  every patch that carried them, pc_catch_s2.py its PCHideout likewise, and
  a patch they share with the duration tools' keys lost those: since the
  routes of 2026-09-23 207's Bartender (8.7 s, the video's), 209's
  TadjMahal (11.67, the code's), 212's PreAztecThrone (his look at the
  hands, 3.58) and PreParrotLedge (the cliff's `enter`, 1.92), 213's
  MechanicalBullControlsWait (6.4) and its Mother's stands (12.5, 19.7)
  had played at the mobile's pace, and the source notes after theirs were
  gone. The writers rewrite their own keys in place now and end their
  notes at their own last words; run in any order they reproduce the
  overlays. With the stays back the idle laps are 209 100.8 s (102.7
  before), 212 119.4 (125.2) and 213 126.6 (125.3) against the model's
  104, 124 and 123; 212's pile had slid onto two laps (90), and was
  re-planned onto his lap 7 (tests/plans/pc/s2 v5: the whip armed after
  his lap-6 visit; runs/p212o, 100 at 837.6 s); the others keep 100.
- *The walker's object presence and the machines (2026-09-23).* The
  lap walker (tools/pcref/routine_order.py) took isObjectPresent
  (fcn.00479ff0: the object looked up, its flag 0x20 tested) as false; it
  now follows the objects' presence along the lap — level.xml places
  them, each switch (fcn.00451de0, the new object and the old) swaps one
  for the other — so 111's second ironing irons the clothes case 8 gave
  the board (the hand-written NATURAL entry of pc_durations.py is gone),
  113's valve is switched off and on and its fuse taken (0.33 s each for
  the 2-s surprises) and 114 goes back to the phonograph a third time to
  close it (the mobile's third Gramaphone visit, its own PCUseSeconds).
  111's washer and drier legs last the case's DoActions (give 0.33, wash
  4.92, get_clothes 2.0; give 0.33, dry 2.42, take 0.33 — pc_durations.py
  splits the station by action), the tricked use the rest of the tricked
  branch (the wine's wash and red get_clothes 9.5 s, the smashed drier's
  dry 3.33), and every visit takes its slot of the per-visit list even
  tricked, the skipped unprime included (`Routine._pc_use_seconds`,
  `_end_pc_station`: a tricked Teeth, Airer, Polish or phonograph visit no
  longer shifts the next visit's stay onto the wrong PC station).
- *The walker's arguments (2026-09-26).* The walker had read a call's
  string arguments back up the listing to the previous labelled call, and
  where a branch lay between it took the other branch's strings: 109's
  teeth after the alarm and the parrot's cookies carried the tabasco's and
  the hot cookies' `spit_fire` (34 and 31 ticks), where case 11 takes the
  teeth when bed/teeth_tabasco is not present (`take`, 5 ticks, and the
  switch to bed/teeth_empty) and case 26 gives the parrot its cookies
  (`give`, 17); 108's coffee had lost the `make_coffee` (49 ticks) case 4
  loads before its IFVARIANT and plays on both branches, the soiled box's
  and the clean one's. It reads them along its own path now (an
  IFVARIANT's strings go on to the call its pick feeds: 107's ENTER of the
  stool or its pinned twin). Two GoTo builders were missing from its table
  — fcn.0047a960 and fcn.0047a4a0 (their asserts: CreateGoToObjectJob,
  CreateGoToObjXJob) — and 114's case 7 walks the first smoke to
  lir/tabacbox with the first (the neighbour's own `give` there, 5 ticks),
  where the walker had stood him at the kitchen's polish: the port's walk
  to the living room's pipe was the PC's (E14's bubble: the pipe 54-63,
  ten seconds of walk). pc_durations.py rewrote 108's coffee 2.3 → 6.4 s,
  109's second teeth 2.8 → 0.4 and its parrot 5.2 → 4.1, 114's first smoke
  1.4 → 0.4 s, and pc_walks_s1.py the pipe's walk point (lir/tabacbox on
  both visits). The same day's rerun of the Season 1 writers put back the
  pets' search (the Alerters' PCSurpriseSeconds, 26 ticks: 107, 109,
  111-114): tools/pcref/pc_reactions.py stripped its keys from every patch
  and PCSurpriseSeconds is one of them, so its run on 2026-09-26 at 15:00
  had dropped pc_durations.py's alerter patches and the port played the
  remaster's Search (2.5 s) since; it strips its own TrickItem patches
  only now, and the writers run in any order reproduce the overlays.
  Against the videos: with the door pass as one step of its two clips
  (docs/PC_VERIFICATION.md "door transit") and the mover down to the floor
  line and up again between raised points (the entry "Season 1 walks"),
  both read the same night, every station of E08, E09, E13 and E14 sits on
  the bubbles within about a second — E08's coffee 25.4 s against the
  video's ~26, E14's gun 25.2 and hat 35.0 against 24-25 and 34-35, E13's
  main valve 29.6 against 29-30 — where the clips one after the other and
  the straight legs had put them 4-8 s off either way.
- *The tick rule, in the canon's own words.* The Season 1 manual
  (Docs/Manual.pdf, "Anger indicator"): "As soon as the neighbour becomes
  the victim of a trick, his anger indicator rises to the maximum value.
  Then it slowly begins to sink again, until it finally gets back to
  zero. If the neighbour gets mad again before his anger indicator is
  back to zero, he starts fuming ... the viewer ratings rise by a few
  additional points" — and under "Viewer ratings indicator": the trick's
  points "are shown as small yellow numbers above the score display",
  the bonus points "in bright red". That is Rottweiler.cs:597-611 (a tick
  while AngryMeter > 0, +3 as the PC HUD shows) and the count-up the
  profile draws. The indicator's length is not written down; the data's
  23.6 s sits inside the 18-25 s the tick digits bracket, so it stands.
- *The per-trick `angrytime`.* The manual adds that the indicator "will
  sink again steadily after each trick — with varying speed", and the
  thermometer says what varies: after a trick with its own `angrytime`
  the mercury holds at the top for that long before it drains at the
  level's rate — E14's marbles (360 = 18 s) hold 18.1 s, E09's nitro
  bottle (240) 12.6, E05's bowling ball (288) 14.6, E04's picture (264)
  12.8, E11's marbles and vacuum (300) 13.3 — where a plain trick holds
  for the angry animation (7-8.5 s). Read from game.exe (docs/
  PC_ROUTINES.md), the hold is not the trick's value: the value is the
  rage current the trick sets, the mercury pins while that current is at
  or above the level's angrytime — 60 ticks of hold plus the excess, at
  12 ticks a second (the marbles: 5 + 10 s) — and the profile carries
  the values as PCAngryTime (levels/pc, from tricks.xml, in ticks) for
  exactly that (pcprofile.s1_rage_fire).
- *In the binaries.* The neighbour's routine is a script in game.exe's
  level classes — read out with radare2 into docs/PC_ROUTINES.md (the
  object and action names are UTF-16 String globals the script code
  loads; seventeen copies of the engine's string tables, one per
  class); the anger timer and the bonus live in GFXEngine.dll with the
  HUD (`rageometer`, `bonuscount`), fed by game.exe's trick parser
  (quota1-4 and angrytime per trick) and level parser (angrytime at
  +0xc); Loader.dll parses the XML. The exact indicator length is the
  one number still to read, in GFXEngine.dll.

**The oracle (2026-10-02).** The originals run here: the Steam NFH1/NFH2
data (binaries byte-identical to the r2 dumps') under Wine on an Xvfb,
fullscreen 800x600, with gdb on Wine's `winedbg --gdb` proxy tracing
GameLogic.dll tick by tick and injecting the player's messages
(tools/pcoracle/README.md: the level patched at game.exe's session start,
the hooks on the level tick fcn.10044234, the path finder, GoTo, DoAction,
icon, post and SHOUT, the actor object's x/y/anim at +0x2c/+0x30/+0x40,
dummy clicks rewritten into UseObjectMsg / CombineMsg / GoToPosMsg at the
message loop GL 0x10044464; the game's own GameLogicLog records the tick of
every message). 202's idle lap, original against the port (PC profile,
runtime/record.py, 2026-10-02): the mat's enter 5.33 / 5.13 s, the bar's
icon 5.92 / 5.88, the beer 16.00 / 15.85, the get-up 21.50 / 21.27, the
goswim icon 22.08 / 21.75, the sea's enter 32.67 / 31.92, the SeeSub icon
35.83 / 35.09, the bridge's icon 44.00 / 43.14, the lookaround 60.17 /
59.16, the second mat 84.25 / 83.07, the second beer 94.92 / 93.79 — the
port runs 0.2 s early at the start and 1.2 s early a lap later, the sea
and the bridge walk the largest steps (tools/pcoracle/cmp_idle.py). The
plans' inputs replay through tools/pcoracle/port2script.py (the port's
clicks.json by tick) and the two runs line up on one clock
(cmp_run.py): the per-item keys of this document are measured against
the original from here on, and the PC script engine (the lift) is to be
validated the same way. The port's plans run on the original themselves
(oracle.py WDBG_PLAN, tools/pcoracle/planrun.sh: the legs' conditions read
off the trace, the minigame played perfectly by the scoring's own rule),
the game's log of the inputs replays through the port (replay.sh,
oracle2plan.py) and the pairing (cmp_pairs.py) gives the deltas. 202's
first run (2026-10-02, replay202_planrun3): the port's neighbour a second
a lap early, by block (PC / port, seconds) — the walk to the mat 5.08 /
4.98, the mat 16.67 / 16.77, the walk to the shore 4.83 / 4.48, the sea
19.00 / 18.59, the walk to the rail 14.42 / 14.28, the rail 10.84 / 10.95,
the walk back 13.17 / 12.95; lap 2 the same shape (the sea 19.00 / 18.42).
The fifth lap's mat comes 3.9 s early, before Woody's crayfish is on it —
the PC's visit found it placed and caught him, the port's usewith failed
and was retried: the lap drift decides a plan. The drift was the step
dispatch at every station exit (tools/pcoracle/exit_ticks.py: the mat 4
ticks, the rail 2, the sea 1, Olga's 3, the level start 4): PCDepartTicks
and PCStart `depart` (tools/pcoracle/pc_depart_ticks.py) stand them out,
and 202's legs then pair within a tick but the sea's (-0.7 s a lap: the
action-to-animation and bar-end ticks, the wait on Olga's dive). The sea's
clips re-measured on the trace (tools/pcoracle/pc_clips_from_trace.py:
a clip from its animation's first tick to the next clip's): SeeSub 8.25
(the bar's 97 ticks and the leave step's one), LeaveSea 1.67 (the exit's
tick in PCDepartTicks), the wait's tail 0.25 (the neighbour enters three
ticks after Olga's put ends: the poll, the GoTo, the enter) — the sea leg
-0.35 a lap now, the whole lap -0.2 s. The stands are not to be written
as the PC's absolute ones everywhere: 205's station seconds (video-paired)
carry them, its legs paired within a tick before and ran 0.6 s per 100 s
late after — the keys are settled per level as the net ticks each leg
lacks against the original (calib_depart.py, calib.sh: the port's replay
without them first; a level drifting under 0.1 s per 100 s without them
keeps none — withdrawn 2026-10-18 with the keys, "Season 2, tick for
tick" below). Season 1 on the same oracle (NFH1,
tools/pcoracle/s1_oracle.py; the idle laps with Woody parked, or hidden
in the hall's wardrobe where the lap crosses the port's park zone — a
Season 1 catch ends the level): the port's neighbour runs 0.03-0.58 s per
100 s early on every level (101 -0.23, 102 -0.53, 103 -0.58, 104 -0.27,
105 -0.31, 106 -0.21, 107 -0.36, 109 -0.17, 110 -0.03, 111 -0.22, 112
-0.27, 113 -0.26, 114 -0.27), a tick at every second station — the
Season 1 exit stands (1 after an `inv` station, 2 after a take or give,
tools/pcoracle/exit_ticks.py) are the next thing to carry. 108's port
replay fails where the PC's lap runs: the port's Woody hidden in the
wardrobe is caught (four restarts), the PC's is not — the port's `use` of a
HideItem toggles him in and out; the replay writes the port's `hide` leg
for it (oracle2plan.py), and 108 then pairs (-0.31 s per 100 s).

**Season 2 after the settlement (2026-10-03 01:20, the parked / uncatchable
laps against the port's replays, the bubble's drift per 100 s):** 202
-0.27, 203 -0.14, 204 -1.33, 205 -0.04, 206 -1.00, 207 -1.36, 208 +0.15,
209 +0.33, 210 -1.05, 211 +0.13, 212 -0.57, 213 -0.94, 214 -0.99; all 14
plans EXCELLENT (the sweep of 01:09). What is left is no dispatch but a
station or a walk, each a leg off by ten ticks or more against the
original (tools/pcoracle/stays_report.py --ticks=5): 202's sea leg -5
(the climb to the rail); 204's walk from the hot dog to the jade -11 (the
original walks a Manhattan path from the stairs' foot to the jade's
hotspot, mg3 / mg2 / mg3 / mg0 over 5.2 s, the port stands 1.9 s and
walks straight 2.4 s); 207's elephant +10 and shell +12 (the port's stays
long); 209's cow ride +11 and ice cream -6; 210's Fifi put -19; 213's
pinata -11, bath -7, picnic -79; 214's pistol +10; 206's pillow service
(takes and gives of a second or two, each 2-3 ticks short in the port,
-0.5 s over its first 24 s). Season 1: 0.03-0.58 s per 100 s early
everywhere (a tick a station).

**The plans on the original (2026-10-03 01:30, the first runs):** 202's
whole plan runs (the oracle's PlanRunner, tools/pcoracle/planrun.sh);
203's `unlock OlgaBag` and 205's `unlock DuckCage` are the tights and
egg minigames — the combination of the object's family with a `game=`
and a single object ingredient (groundright/olgahandbag, shop/duckcage).
How the GUI starts one was read in game.exe's click handler
(fcn.00408161): a click on an object the GUI finds with flag 0x80 and no
item in hand sends a CombineMsg whose second object is NULL (0x40828a),
not a UseObjectMsg — the UseObjectMsg of the game object only walks
Woody to it (203: he stood at the bag 2 minutes), the UseObjectMsg of
the `_container` the overlay's PCApproach names crashes GameLogic
(SIGSEGV, 0x008e88c5 relocated = GameLogic 0x100088c5; the run that
looked like "a modal minigame stopping the ticks" was this crash). With
the NULL combine (oracle.py msg_combine, pcmap.combine_target with no
item) 205's egg game runs under the perfect hook from tick 30, is won at
tick 100 and the container's open + take follow on their own (the
autotake), 7.6 s from the click. 204's first `take RiceBowl` walks Woody
down the groundleft stairs through the neighbour's rickshaw and he is
caught at 10 s where the port's Woody takes another way — the PC's path
finder (the room graph, the door costs) against the port's mobile
routing of Woody: open; 206's `hide Pipe` keeps Woody hidden — the
runner takes him as standing until he walks. 101 on NFH1:
the plan's `use! Television` after the glued binoculars — the PC's
Woody walks to the set, stands 14 s with no `use_mid` and walks to the
sofa into the returning neighbour (the use is time=11 with the `smile`
after; the neighbour's shout ran 86-94 s meanwhile): open, the trace shows
no DoAction for Woody's item uses on NFH1 (another entry than
fcn.00477f60).

**The plans gated (2026-10-03 03:00):** the first batches ran the plans
blind and most ended in early catches (212 at 7 s, 214 at 11 s, every
Season 1 level once) — the plans carry the port's timing and its gate
(tests/run_tricks.py gate_open: a leg starts when its target zone and
the zones on the way stay clear of catchers for the job, read off the
routine's ETAs). The oracle has no model of the PC's routine, so its
runner gates on the live state: a take / use / usewith / park / walk
waits until no catcher stands in the target's room, none is on a walk
(mg*/mr* — his target is unknown) and none is in a door pass (no state);
a leg the plan marks `!` runs ungated as the port runs it. New legs on
the runner: `walk x y` (the point's zone on its PC room, runtime/
world.py pc_room_x through tools/pcoracle/pcgeo.py — the port's own
loader and overlay give the zones' walking limits), `usewith Ground@Zone
IT_X [x=]` (a Season 1 floor trick: the CombineMsg of the zone's room
object with the item at the drop's x — level_mail's toi/groundsoap <-
toi + soap; x=-4.6 lands on 534, the plan's own PC note), `whenin Role
Zone`, `activated X` (three seconds; the PC has no inactive objects),
and the item's PC inventory name from combine.xml (IT_Wcpaper is
level_mail's `toiletpaper`, which the first 103 run combined as
`wcpaper` and was declined). What the gate cannot do is leave a room
before the catcher comes: 101's binoculars trick ends at 101 s, the
plan's `park! Zone01` would walk Woody out of the kitchen at once, the
PC neighbour leaves the sofa at 100 s and is in the kitchen (the
microwave's clean) 6.9 s later — the gated runner held Woody for the
walking neighbour and he was caught standing; ungated he walks into him
in the living room. The port's replay of that run (replay.sh) is the
measure of where its neighbour is at 108 s.

**Uncatchable on both sides (2026-10-03 03:30):** a Season 1 catch ends
the level, so a plan run gave a minute or two of trace; now NFH1 runs
with its rooms test stubbed (s1_oracle.py WDBG_NOCATCH=1: the state
function fcn.00436bb0 compares Woody's and the neighbour's room objects,
the neighbour's pause byte +0x78 and the hideout flag 4 of either, and
stores a `seen` byte at 0x436d2c — five NOPs there, and a breakpoint on
them logs a `wouldcatch` event once a second), as NFH2 already did with
its predicate fcn.1003f573, and the port replays such a run with
NFH_NO_CATCH=1 (World._catch logs `WOULD CATCH` and plays nothing).
Every replay is now the original's inputs and nothing else: the replay
plan's legs are `!` (no gate), NFH_NO_DODGE=1 silences the runner's own
flee clicks (104's port Woody had walked to the living room by himself
at 71 s), and the run goes on to the trace's end. The reading of a run
is catch_report.py: for each catch (or would-be catch) on the PC, the
rooms of Woody and the catchers over the seconds before on both sides,
whether the port's Woody shares a room with a catcher at that second,
and the port's own would-be catches the PC has none for. The first
gated Season 2 runs against the port's uncatchable replays: the first
catch of a run is the port's too, within a second, on 202 (63.3 s, the
pond), 204 (8.3 s — the port's Woody on the PC's click crosses the
neighbour's room just as the PC's does: the route is the same, the
port's own plan avoids it by its gate's timing), 205 (223.4 s) and 207
(60.3 s); not on 203 (100.6 s, groundright: the port's neighbour is
elsewhere) and 206 (265.3 s, topright: elsewhere) — the two to read. After
a catch the PC's Woody respawns and the two runs part; the uncatchable
batches on both instances (TAG=nocatch) are the clean set. Season 1 so
far: 101 runs 13 of its 17 legs (the TV use is a single-object
combination, lir/twistedantenna <- lir/tv — the GUI's NULL combine again,
now sent), 102 its first 10 — the would-be catches are Woody parked in
the hall while the laxative's rushes cross it, which the port's own run
dodges by hand (its dodge loop) and the oracle's runner does not.

**The gated Season 1 runs against the port's replays (03:45, the
replays rebuilt from the traces, the port uncatchable and not dodging):**
the first catch of the run is the port's too within a second on 101,
103, 104, 105, 106 and 114, and within two on 102 (the port's neighbour
crosses the hall a second early on the laxative's rush); 113 ran its five
minutes without one. 107-111 were the dog: `chili` / `dog` wakes and
barks (wakeup, 12 ticks, bark) at Woody walking the living room — the
runner's use and combine messages carried no sneak flag then (the
plan's `sneak on` reached the floor clicks only), the port's replay had
the sneak legs and its dog slept. 112: the PC neighbour walks through
the hall at 92.9 s on his way from the mixer's coffee to the chest
expander, the port's at 97.2 — four seconds, the one Season 1 timing
divergence a catch showed; the uncatchable runs pair it. Season 2 the
same way (the gated runs 202-211 against the trace-built replays): the
first catch is the port's within a second on every level but 206 — 202
63.3 s, 203 100.6 (the earlier reading of 203 was the port runner's own
dodge, gone with NFH_NO_DODGE), 204 8.3, 205 223.4, 207 60.3, 208 19.3,
209 81.5 (the port 82.1), 210 113.7, 211 115.1 (the Mother); 206's 265.3
s in topright has no port catcher near — the pillow level whose laps
already drifted -3.2 s per 100 s.

**The first whole plans on both sides uncatchable (04:15):** 203 runs
all 16 legs on the original (the handbag's NULL combine, the five
tricks) and the port replays its ten inputs clean once the harness
walks on past a recorded catch (Pawn._complex_arrival had parked Woody
on the entry catch check for good: he held the wallright door pair from
109 s and the neighbour waited behind it to the end). The tricked lap
then reads station by station: the stage's crash sequence 111.6-125.2
on the PC (the enter, the crash, the leave, shout2) against the port's
111.1-131.9 (StageEnter, StageCrash, StageLeave, AngryEasyUp, FixMid:
+5 s, and the PC's fix is the generator's `repair` at 130.4, 1.7 s,
after the walk); the toilet's two tricks fire on one tick on the PC
(145.1: shit_chili, flush_rice, repair, then shout2_hard at 165.7 —
20.6 s) where the port plays them in turn (RiceToiletPaperChili 144.7,
RiceToiletFlushFall 159.7, the angry, FixMid to 174.6 — 30 s); the walk
to the melons is 28 s on the PC and 18.6 in the port, so the melons' use
lands within half a second on both (193.6 / 193.2); the bike's crash
206.0 / 210.1. 202 replays 17 of its legs within -0.42 s per 100 s. The
reactions to a trick — their order, their sequences, the repair's place
— are where the profile's lap model is thinnest; the uncatchable batches
of both seasons give every level's tricked lap to read this way.
Season 1 uncatchable, the first pass (04:20, the port's replays from
the traces): 102 pairs 13 legs within -0.43 s per 100 s and its eight
would-be catches (Woody parked in the hall, the laxative's rushes
crossing it every ~35 s) are the port's too, 2-3 s earlier each; 106 and
114 (22 legs, five minutes of tricks) within -0.25; 103 -0.71 with the
soap drop declined on the PC (the port lays it); 101, 104 and 105 part
where a PC leg went wrong and the port's did not — the TV use (nothing
on the PC until it is the NULL combine), the deodorant (the PC
combination is on the grease), the floor soap (declined at the room
object with the drop's x and the path's y: the floor probe tries the
house object and the result object) — their laps are tricked
differently from there (+7.9, +7.4, +2.2 s per 100 s); 107-112 ran
without the stub (a flag bug, fixed) and end at the dog's bark or the
first catch — all queued again.

**Where the drift jumps (tools/pcoracle/jumps_report.py, 04:25):** the
bubble pairs of a replay (the HUD bubble's changes matched by name on
both sides, the one pairing a tricked lap's extra sequences cannot
shift) read as port-minus-PC offsets; a step of two seconds or more
between one bubble and the next names the visit between them. The
uncatchable runs so far: 102, 103, 106, 114, 202 — no jump (the steady
-0.03..-0.13 s per bubble); 104 the basin +11.0 s (116.8 -> 146.7); 105
flower -> football -4.2, football -> flower +9.6, piano +2.2; 203
ricetoilet -> bike +4.5; 204 gong -> hotdog -6.1; 205 eel -> rockets
+11.8 and pingpong -> waterski +6.2. The eel's, read out: the PC
neighbour reaches the chef at 294.75 with take_tyre, cut_eel and
eat_eel posted on that tick, stands `wait` 6.9 s and `eat_eel` 2.1 s and
leaves for the rockets at 304.0 — 9.25 s, no tantrum, no shout; the port
plays WaitWatchSingle 2.7 s, EatTyre 11.3 s, AngryEasyUp 2.6 s and
AngryHard 4.7 s — 21.3 s. The tricked chef visit of Level205's overlay
is the first of these to settle; each jump is one such reading.
Two Season 1 input findings on the way: NFH1 crashes (SIGSEGV at game.exe
0x418131) on a CombineMsg whose object is not placed — 106's toi/tub_hair
before the hair trick, 107's bal/dove_free before the cut, the `house`
background on a floor drop — so a combination's target is the family's
plain object, or the held item's own partner (107's dove is `aux` +
scissors: a room-less helper object the level creates); and NFH1's GUI
sends a floor drop (fcn.004077a0 @ 0x407ae6: an item in hand, the floor
under the click) as a CombineMsg with the item at +4, the room's name at
+8 and the click's x/y at +0x10/+0x14 — the room at +4 is declined on
the spot. The probe with the GUI's order is queued behind the re-runs.
207 uncatchable, with the Mother's deck chair read as her hideout (the
PC's flag 4 — the gate lets Woody into the pool room while she is in
it): 26 of 34 legs run, 25 bubbles pair with no jump (-0.10 -> -2.92 s
over 390 s) and all ten of the PC's would-be catches are the port's
within two seconds. 108 with the auto-sneak: 28 of 37 legs and no bark
(its first uncatchable run ended in the dog's at 26 s). 109 with the
auto-sneak runs 16 of 29 legs past seven would-be catches and ends in a
real fear at 191.5 s all the same: the pins in the neighbour's bed wake
him into a catch of his own (the bed's behaviour, not the rooms test the
stub covers) — a second Season 1 catch path, left as it is. The dog
levels again with the auto-sneak, all without a bark: 106 39 of 48 legs
(the tub primed at toi/tub, no crash), 107 11 of 27 (a crash on the free
dove's combine, fixed as `aux`), 108 28 of 37, 109 16 of 29, 110 22 of
27, 111 12 of 45. The replays then carried each input's sneaking flag
(the port's own auto-sneak had run 109's kitchen where the PC's Woody
sneaked it, and its dog woke in the port alone): 107 and 111 pair with
no jump (-0.20, -0.22 s per 100 s), 109's chili shout is gone and its
jumps are the pig +3.9 and the parrot +13.4; 108 keeps a chili shout
and 110 its barbecue (bbq -17.8 and +16.4, beer -14.1) — the next
readings. 108's is no divergence: the plan runs the key's take with
`sneak off` through the dog's room, the dog wakes on both sides within
0.3 s (29.1 / 28.8 s), and an uncatchable Woody left standing there
keeps the PC's dog barking every five seconds while the port's calms —
the run past the first bark is nobody's game. 101's TV runs as the NULL
combine on NFH1 too (the leg is `ok` where the UseObjectMsg stood 2
minutes), and 214's first take of the carpet, which no gated run got
past, is `ok` in the uncatchable one (18 of 42 legs).

**The tricked visits measured (tools/pcoracle/tricked_visits.py, the
2026-10-03 midday pass):** for each trick record the original pays (the
trace's `credit`), the neighbour's stand around it — the station, the
actions posted, the SHOUT level, his animations with their lengths, the
credit's second — next to the item's PCUseSecondsTricked / PCCreditAt /
PCShout / PCFixSeconds / PCShoutTail. The credit's second matches the
overlays to a tick nearly everywhere (203's stage 7.33 against 7.25,
the toilet pair 11.25 / 16.75 against 11.17 / 17.0, 205's skis 6.25,
the rockets 2.50, 207's elephant 13.67 against 13.58); what the model
had wrong is the stand before the SHOUT and the stand after it. The
PC's SHOUT plays shout2 (27 ticks) at levels 0, 1 and 3 and shout2_hard
(86) at level 2, a freakout (39-65) once the gauge is full — the
tables of pcprofile. Written into the overlays from the measure
(`--write`, a difference of three ticks or more): 202's bridge rail
(the stand 9.42 with its lookaround, SHOUT 2, the repair a 2.75-s
stand), 203's melons (a 2.08-s stand after the shout, 25 ticks, where
the tail was 0.17), 204's jade (7.0, SHOUT 2 — the PC's shout2_hard
7.17 s where the model shouted not at all), 204's kart (10.0: the
`fear` 2.17 and a second `inv` 3.58 before the shout), 204's karate
(no repair clip, a 2.08-s stand), 205's rockets (6.58: the
`fireworkcrash` 3.08 after the 3.33-s stand), 207's shell (12.17: the
`fear` 3.33 and a second `inv`), 208's platform (10.42, SHOUT 3, a
1.67-s repair), 209's fakir (no repair, a 2.08-s stand after the
freakout), 212's throne (10.33 and the credit 7.92: the 3.67-s
lookaround the model skipped), 213's cement bath and carnivore (small).
Kept as they were: 203's stage, whose 4.75-s "repair" stands in for the
PC's 3-s walk to the generator and its 1.67-s repair there (the time is
the same, the place is not), and the four-tick stands after a shout
(the departure ticks' ground). 214's hatch has two tricked flows (the
open hatch at 78.6 s, SHOUT 0, an 11.3-s stand; the closed one at 282.7
s, SHOUT 2, 9.25 s) under one set of keys — a per-flow model is wanted.
205's eel is no model fault: the oracle's `take Glasses` never took
them (the chef's shop/glasses stays invisible; his put / take loop on
shop/glasses_guarded is his own animation), the combine of the glasses
on the statue went through without them (a CombineMsg bypasses the
inventory), and the chef served seeing — the port's Woody takes the
glasses at any `put`, so its chef is blind at the tyre; when the PC's
chef lets go of them is unread. 203's melons likewise: the PC's
cannonball landed 0.1 s after the neighbour's use had begun, so his
first melon visit ran untricked (3.75 s) where the port's crashed.

**Season 2 uncatchable, the whole set (05:35, tools/pcoracle/runs_table.py):**

| level | legs run | PC would-be catches the port has within 2 s | bubble drift | jumps |
|---|---|---|---|---|
| 202 | 22/27 | 0 of 0 | -0.42 s/100 s (27 pairs) | none |
| 203 | 16/16 | 0 of 0 | +2.13 (7) | ricetoilet +4.5 |
| 204 | 22/22 | 0 of 0 | -2.27 (18) | gong -6.1 |
| 205 | 20/20 | 4 of 5 | +3.88 (17) | eel +11.8, rockets -3.1, pingpong +6.2 |
| 206 | 12/18 | 0 of 0 | -1.00 (4) | none (the gate held Woody out of the Mother's room) |
| 207 | 26/34 | 10 of 10 | -0.71 (25) | none |
| 208 | 16/29 | 11 of 11 | -0.18 (25) | none |
| 209 | 25/25 | 5 of 5 | -0.20 (22) | none (the pants on the hot coal, the flowers as the cow's `gras`; all 25 legs run) |
| 210 | 16/34 | 5 of 5 | -1.12 (27) | none |
| 211 | 19/29 | 3 of 8 | -2.26 (25) | toilet -3.2, lifevest -3.7, fishing -2.1 |
| 212 | 19/45 | 6 of 6 | +0.33 (20) | throne +3.2 |
| 213 | 24/36 | 5 of 6 | -2.48 (16) | bullride_olga -5.6 |
| 214 | 18/42 | 3 of 4 | -4.29 (19) | pistol -9.5 and -3.0, fishbox -2.9 |

(202-204's PC side ran before the predicate-exit logging and shows no
would-be catches of its own.) The catches are the port's nearly
everywhere; the laps that drift carry one or two named visits each.
The Mother of 206 on her deck chair, probed with Woody parked in her
room from 40 s on, uncatchable: the predicate answers yes once, at his
entry tick (478), and not again in the 150 s he stands there — she
catches at the door, and her sleep phases are not in the trace. The
floor drop in the GUI's order works: 103's soap lands on the toilet
floor (`ok` at 179, the combine of `soap` with `toi` at 534/420; the
result object as the first object is declined).

**Season 1 uncatchable, the whole set (05:55, after the re-runs with the
auto-sneak, the placed variants, the takes by content):**

| level | legs run | PC would-be catches the port has within 2 s | bubble drift | jumps |
|---|---|---|---|---|
| 101 | 13/17 | 0 of 0 | -0.24 s/100 s (9 pairs) | none (the TV as the NULL combine) |
| 102 | 10/24 | 8 of 8 | -0.43 (14) | none |
| 103 | 19/25 | 1 of 1 | -0.71 (15) | none |
| 104 | 20/26 | 1 of 1 | -0.44 (13) | none (the soap laid and the hair restorer in the grease with today's map; the +11 s was the old trace's two declines) |
| 105 | 16/23 | 2 of 2 | -0.73 (18) | piano -2.7 / +2.2 (the piano replayed after the rush since: PCRedoAfterUrgent) |
| 106 | 39/48 | 5 of 5 | +1.80 (5) | candy +5.2 |
| 107 | 19/27 | 5 of 6 | +0.70 (30) | none |
| 108 | 28/37 | 2 of 6 | -1.68 (9) | chili_shout -9.7, coffee +19.8 / -26.0 (a pairing swap), coffee +11.9 — the dog's bark on both sides at 29 s |
| 109 | 16/29 | 5 of 7 | +8.84 (23) | pig +3.9, the parrot's shout +13.4 |
| 110 | 21/27 | 3 of 3 | +0.07 (16) | none (the second lap's order with today's map) |
| 111 | 16/45 | 4 of 4 | -0.22 (18) | none |
| 112 | 12/29 | 4 of 4 | -0.24 (14) | none |
| 113 | 9/30 | 3 of 5 | -0.06 (13) | basin +4.2, valve -6.4, powertool -13.2, basin +16.0 (the valve's water chain; the outlet before the water is `unplaced`) |
| 114 | 21/43 | 3 of 3 | -0.37 (22) | none (the rat and the nail by their containers' contents) |

Rerun on 2026-10-03 with today's maps (nocatch2: the Deodrant's
toi/grease, the floor drops at y 420, the runners' action wait and the
`game` objects' NULL combine), nine of the fourteen pair with no jump —
104 and 110 among them now — and within 1.3 s over their runs; the
catches are the port's within two seconds wherever the PC has them but
107 (5 of 6), 108 (2 of 6), 109 (5 of 7) and 113 (3 of 5). What remains
is named: 106's candy, 108's chili shout and coffee, 109's pig visit and
the parrot's shout (the awake parrot sees a sneaking Woody on both
sides; the PC's neighbour reaches it 8 s earlier), 113's valve and basin;
105's flower and football were the piano's replay after the rush. The two
runners' rules that made the runs possible are in tools/pcoracle/
README.md; every reading above is reproducible from the traces and the
replays under ~/nfh-bench (runs/replay<N>_nocatch, logs*/oracle_*_nocatch.jsonl).

**Season 1 rerun on the fixed runner (2026-10-24, nocatch3).** The runner's
defects read the same day (tools/pcoracle/README.md: a `singleuse` object's
click is the GUI's NULL CombineMsg, the Switch steps' names, objects.xml's
tab-separated action attributes, an `auto` action's ticks, the pets' alarm
outside the rooms test) made every earlier Season 1 trace a different plan
from the port's; rerun with them, the fourteen pair by their bubbles (the
PC's icons against the port's thinks, the port's replay with its pets blind
too, NFH_NO_CATCH) as follows — the legs are the trace's, WON the PC's own
end of the level, the drift the first and the last pair's offset:

| level | legs | bubbles paired / PC unpaired | drift | steps of 2 s |
|---|---|---|---|---|
| 101 | 13/13, WON 169 | 9 / 1 | -0.03 -> -0.39 | none |
| 102 | 10/10 | 14 / 4 | -> -1.28 | none |
| 103 | 19/19, WON 186 | 15 / 0 | -> -1.16 | none |
| 104 | 19/19, WON 236 (rerun) | 18 / 0 | -> -1.00 | none (the first run's egg was cut 1.2 s in, before the auto ticks) |
| 105 | 14/16 | 23 / 2 | -> -2.16 | none since 2026-10-18 (football -2.4 / +2.2 before: the piano's three arms, below) |
| 106 | 39/39 (rerun) | 27 / 0 | -> -0.85 | none — the old candy +5.2 was the trace's own (its full bottle never taken, its egg cut); every bubble of its four laps pairs within 0.9 s now (cmp_pairs' level aliases: milk_bottle = pudding, bath = badewanne, photo_album = book, towel = handtuch) |
| 107 | 18/19 (rerun) | 33 / 1 | -> +1.87 | none (the dove's scissors leg still times out: the runner combines on the `aux` actor) |
| 108 | 31/31, WON 270 | 8 / 5 | -> -1.24 | none — the honey's bees on both sides now (the old +12 was the cut action) |
| 109 | 18/18 (rerun) | 34 / 0 | -> -1.36 | none. The first run's nitro was clicked on the bottle he carries (159.3; his take 157.0, give 178.9): the PC takes the click and plays Woody's use, but the combination never lands (his lap-3 take stays kit/babybottle, the probe without the teeth, 2026-10-25) — the port refuses the click until his give, and the runner holds such a click now (`carried`, by the object's family: the rerun's nitro 181.3, his lap-3 take kit/babybottle_nitro 271.8). Two port rules then closed it: the key's return visit is gated by his own inventory as case 1 does (PCVisitNeedsHeld — the port walked to the empty board for a SurpriseNotFound, 221.1, 14.9 s), and the pig-gone surprise plays at the class's `surprise` seconds (PCSurpriseSeconds 2.0: the port ran the mobile's SurpriseNotFound 6.0 s at the feed's pace) |
| 110 | 21/21, WON 200 | 16 / 0 | -> +0.09 | none |
| 111 | 16/16 | 18 / 2 | -> -0.64 | none |
| 112 | 12/14 | 14 / 7 | -> -0.70 | none (the skates' floor drop declined, the Zone01 marbles without a PC object) |
| 113 | 20/22 (the v3 plan, 400 s) | 25 / 0 | -> -1.91 | none since 2026-10-18 (-9.05 with a shout step of -4.5 at 309 before: the cut ladder's own `enter`, the fuse box found with the fuse in, the heat valve's hotspot — below). The plan is re-laid: `use! ValveMain` from Woody's basement trip right after `whenzone Zone03 (68)` — the water back on after his lap-1 close (61.3) — and the early double click dropped; the PC floods the basin (98.8), pays (104.3), fixes the valve (114.8), then the chair (180.6 / 185.5), the manipulated grinder (207.2 / 214.3), the hot heater (240.6 / 244.1), the heat valve (255.7), the cut ladder (314.4 / 323.2) — six of the plan's eight on the original within 400 s, the trap and the marbles being the runner's (`unplaced bas/outlet`, the floor drop); the port runs it at 100 |
| 114 | 21/21 (rerun) | 23 / 0 | -> -1.07 | none (the first run's park gate lost 120 s at 57 on the gate's walking clause, off under NOCATCH since) |

All fourteen pair with no step of 2 s over their runs (104, 106, 107, 109
and 114 after their reruns and the port's two 109 rules; 105 and 113 since
2026-10-18, their cases read below — 113's plan re-laid round the flood,
all its coins on the original). The pets'
would-be catches after the stub: 108's parrot at 26.4 s, 109's chili at
191.5 and 194.1, none elsewhere; the rooms test's 0-8 a level as before.
109's game stops ticking at the teeth + tabasco combine right after his
bed_sleep (227 s, three runs) — the plan's last coin is not in the trace.

**113's ladder and 105's piano (2026-10-18).** The two levels the rerun
left with a step, each read in its class and its trace.
113: (i) the cut ladder. The case enters the station's variant in the scene
— the object its variant test picked, a slot the extraction had named by
the normal twin — and `wor/ladder_cut`'s own `enter` is the fall, 67 frames
where the ladder's is 17 (objects.xml / anims.xml; the oracle's v3 run:
wor/ladder_cut enter 303.25, the case's next call 67 ticks on, then the
fire, shout0, the repair and the climb again). The port stood 1.67 s
before the fire where the original stands 5.83 (trick_branches.summarise:
an ENTER before the fire is the tricked variant's where it has one —
the only site of the season where the two differ; 101's and 102's sofas
have equal clips): PCUseSecondsTricked 5.833, his pose after it ms0.
(ii) The second fuse-box visit after the shock: case 17 asks
isObjectPresent(anc/fuse) (0x453795) and, the fuse Woody put back still
in, plays the neighbour's `surprise` (0x4537cb, 26 ticks with the list's
start) where it would put his own back (put_fuse, 7 ticks) — PCUseSecondsFired
[none, 2.167] on the FuseBox (Item.pc_use_secs_fired: a visit's stay once
the item's trick has fired; pc_durations.FIRED). (iii) The walk to the
basin after the heat valve's run leaves from the valve's hotspot, 30 px
above the floor line (475 / 390, ten ticks down first): the ValveHot had
no PC point (pc_walks_s1.REACTION_TARGETS). The replay of the original's
v3 run pairs 25 bubbles -0.03 -> -1.91 s over 391 s, the largest step the
ladder's shout, -0.35 (before: -9.05 and -4.5).
105: the piano's play has three arms, not one. Case 4 reads the class byte
+0x18 (0x46da58) — set in the bowling ball's kick branch (0x46e203) and
never cleared — and plays `play_piano_noangry` with it, `play_piano_normally`
without; case 5 looks kit/football up (0x46deec, fcn.00445040 on what it
finds) and plays `look_angry` (21 ticks) only while the football is there.
So the visit is 105 ticks with the football live (and the play again after
the score's repair 103: the trace's 63.08-71.67), 21 less with the bowling
ball laid in its place, and 77 once the ball has been kicked (226.58-233.0;
the play again after the toilet rush 75). The port had one PCRedoSeconds,
the noangry 6.25, for every play again — 2.3 s short after the score's
repair — and the full 8.75 for the visits after the kick, 2.2 s long:
PCRedoSeconds 8.583 with the arms PCWhenTricked {Football} (the ball laid)
and PCWhenFired {Football} (the ball kicked; Item.pc_when_fired, checked
first in world.pc_branch_of, and the redo's seconds read through the arm).
The replay pairs 23 bubbles -0.03 -> -2.16 s over 287 s with no step over
0.55 s (the football's steps -2.4 / +2.2 before).

**The arms no plan reaches (2026-10-18).** A plan runs one path of each
level class: every trick laid, in its order. `tools/pcref/pc_arms.py` lists
the other paths — 76 cases whose arms differ in length, 13 of them over more
than one test — and the ones that are not a station's own tricked /
untricked pair were run on the original: a variant of the level's plan
(`~/nfh-bench/plans/arms`, s1armq.sh), uncatchable, to the level's time
limit, its inputs replayed by the port and paired.
104, the basin with the glue alone and with the grease alone (case 10's
two class bytes, 94 ticks each way where both tricks take 109 and none
79): the port's two sink stations carry their own stays (shave 45 / 60,
grease 34 / 49) and the runs pair 26 of 26 bubbles within -1.28 s over
358 s, no step. They ran past the oven's trick, which the plan's own run
ends on, and showed the pie's bubble back after the dirty microwave's
repair (226.67, the shout at 216.58): the case queues an icon job of
`applepie` behind the repair helper (0x461cad-0x461d0e, fcn.004618b0 —
the game's only queued icon beside the fire's `shout`), PCRedoIcon where
the port had kept the shout's.
108, the sunshade closed and the lotion left alone: (i) case 12 asks
IsVariant for bal/sunshade_closed (0x45db21) before the sweet lotion
(0x45db58) and plays `sunbath_cream`, 45 ticks, where the open shade's arm
plays `sunbath`, 27 — the visit 48 ticks from his arrival to the next
case's ICON for 30 (ticks 3630-3678; on every later visit and on the redo
after the pins): Shezlong PCWhenTricked {SunShade} 4.0 s (pc_durations'
WHEN_TRICKED, its lead three ticks here). (ii) The toothbrush's case goes
on behind its FIRE5 with brush_teeth and take3 (40 and 4 ticks: 254.75-
258.42 after shout2_extra); as a routine visit the port had that stand
(PCRedoSeconds) and as the soil coffee's rush it left at the shout's end —
Routine._pc_rush_redo. (iii) After that brush the class goes on with the
coffee (case 2 -> 3; the coffee's icon 258.50 and a whole make_coffee),
whatever the routine had reached when the rush began: PCRushNext, where the
mobile hands the routine back to the interrupted action. (iv) The can the
dead flower left in his hands goes back after that coffee, on his way to
the deck chair: case 5 finds no can in the scene and runs case 7 (ICON
foldingchair, the GOTO to bal/ewer, 0x45d7cb-0x45d7fc) and case 8
(take_low, fcn.0045c950 from 0x45d830) before case 9 — take_low at 300.5
between two chair icons, 281.75 and 301.42, and none on the lap after. That
is the one round the mobile parks the can for (RemoveActionByItem), which
the profile's jump had deleted (Routine._pc_next_tricked keeps it now, the
chair's bubble over it). With the four the run pairs 22 of 22 bubbles
-0.03 -> -1.44 s over 356 s (-10.99 before, in steps of -1.4, -3.9 and
-2.7). The lotion honeyed under the open shade: the original plays the
plain `sunbath` on every visit and so does the port (the trick is the
closed shade's arm alone) — 23 pairs within -1.53 s.
114, the gun loaded and left unplugged: bas/gun_loaded's take, the
neighbour's shoot_loaded (shoot_rifle, ticks 3807-3863), the give and
shout2_extra — the port's stand for the munition alone; 36 of 36 bubbles
within -1.64 s over 468 s, no step.

**The laps after the tricks (2026-10-18).** A plan's run ends with its last
trick, so what the neighbour does once a trick has fired — his later laps —
was laid against the original only where another trick was still to come.
Each level's plan less one trick was run there to the level's time limit
(tag armm1), its inputs replayed, and every run so far — the fourteen
standard ones and sixteen variants — re-paired on a tighter rule: no step of
half a second between two consecutive bubbles (the 2 s of the first pass
had hidden 107's and 110's). What they showed, each read in its class:
101. (i) The fart bag's arm ends in the yield to case 1 (`push 1`
0x470b46): ICON sofa again, the GOTOENTER, the whole untricked sit (enter
115.33, the five sits to 128.75) before the binoculars — the port went
straight on (Sofa PCNextTricked: itself). (ii) The glued binoculars are
gone with their fire: case 3 finds neither object and walks to kit/window
(the same hotspot), case 4 plays `peep_no_binoculars` through the DoAction
wrapper (0x470f65), 25 ticks for the peep's 73 (PCUseSecondsFired). 20 of
20 bubbles within -1.12 s over 289 s (+15.96 / -10.81 before).
103. The first aid after the trap is cases 7-8: take3 and put_plaster, 30
ticks from his arrival to the candle's ICON, where the mobile's rush played
its TakeInventory, 1.41 s (pc_durations RUSH_STAYS -> FirstAid
PCUseSeconds 2.5, ms0 after). 30 of 30 within -2.03 s.
106. After the candy's rush the class goes on with the milk bottle's case 5
(case 4's tricked arm -> 16, the toilet's cases, -> 5): ICON milk_bottle
312.58 and make_pudding 329.08, the foam pudding's own trick long fired —
the mobile's StopUrgentAction skips a GotTricked action and the port had
gone on to the bath. Under the profile a rush's end passes the station
whose trick sent him only where the routine still stands on it (103's
letter box: Routine._pc_rush_from) and runs the action it had reached
otherwise. The toilet's own stay there is case 17's list, puke and the
StopMsg, 34 ticks (RUSH_STAYS; the mobile's Puke 3.65 s). 32 of 32 within
-1.11 s (+15.90 before, four bubbles unpaired).
110. (i) The class sets no ICON between the extinguisher's take and its
use (case 9): the barbecue's bubble stays, where the port showed the fuel
beer's. (ii) After the fire's repair bal/barbecue's animation is `empty`
and case 14 skips its `take` (fcn.0047ac20 at 0x460d98 compares the
object's animation with the String `empty`; `jne` past the take): ICON bbq
120.42, give 120.67, ICON table 121.5 — 10 ticks for 19
(PCUseSecondsAfterFire, the station's next visit after its own fire). (iii)
With the carnivore plant dead (the class byte 0x1d) cases 8 and 9 yield to
case 10 — `bal/barbecue wait` through the wrapper, 0x460985, 16 ticks at
the grill — instead of the plant's 11, every lap from the next (PCWhenFired
{CarnivorPlantSpray} given per visit and decided at the lap's first: the
plant that dies in a lap had its visit). 32 of 32 within -0.96 s (steps of
+0.74 and -1.35 a lap before; both were in the standard run as well).
113, the main valve (two probes: Woody shuts it at 10 s; Woody opens it
behind the dry repair). Cases 1 and 6 decide on the valve as it stands:
bas/valve_on there -> switch_off, else the neighbour's `surprise`
(0x4521d3, 26 ticks for 7: 61.33 -> the heater's icon 63.50); bas/valve_off
there -> switch_on, else `surprise` (0x452e06: 116.58 -> 118.75). The
flood is the basin's own test at the repair, so the water he turns off
himself is no trick: with Woody's opening after the repair (105.67) he is
surprised at the reopen visit, shuts it again on the next lap (240.25) and
repairs dry (277.75), where the port's mobile flags stayed armed and
flooded lap 2, and took his reopen visit for a close (the mobile's toggle
goes by Primed, which Woody's opening click clears). Carried: the visit by
its place in the lap, the surprise's seconds (pc_durations FOUND ->
PCSurpriseSeconds 2.167), his own close disarming the valve. The harness
got `click <Item>` — one click, where `use` clicks on until the item is
tricked, twice on the open valve. 13 of 13 within -0.73 s and 26 of 26
within -1.28 s (-11.12 before).
107. (i) The broken statue: case 10's GOTO to lir/statue, case 11 finds
lir/statue_broken, plays its `sigh` through the wrapper (0x458326, 20
ticks at 710 / 420) and yields to 14 — no GOTO to the footstool, no sculpt,
where the port walked on to the stool and cried the sculpt's 5.5 s
(pc_durations BROKEN -> PCUseSecondsBroken, the walk ending on the last
PCWalkVia). (ii) The painting's counter is zeroed where case 18 switches
the empty easel to a picture (0x458cd2), so the visit after the smear's
clean is the first lap's again — paint1 235.83, paint2 289.92, paint3
343.92, the clean with paint1 397.92 (PCVisitResetOnFire). (iii) The freed
dove is no trigger (level_art's trigger.xml has none on `aux`): the port
ran to look on every entry of the balcony, 1.4 s a lap in the standard run
too, and showed the dove's bubble through the first notice — a trick that
has fired is passed now, the station's bubble stays. 47 of 47 within
-1.55 s (+13.55 before); the standard run 34 of 34 within -1.04 (+1.89).
105. A station he occupies puts him back on its hotspot with its LEAVE:
after the piano's repair at the keys (710 / 410) and the play again he is
at 670 / 410 as the leave ends (ms2 at 710 at tick 860, ms0 at 670 at 861),
the walk to the kitchen five ticks longer than the port's from 710
(Routine._pc1_stay_pose). The standard run's last step, -0.52 at the
microwave, went with it: 25 of 25 within -1.79 s. Its armm1 run is void:
the runner sent the bowling ball's combination between two laps, when the
football is not in the kitchen — the game took the message, and the next
fly-in brought a football — an input the GUI cannot make.
109. The sleep's bubble stays through the bed's LEAVE (the wake's and the
sleep's end alike) until the next case's ICON (129.17 -> the teeth 130.67).
112's armm1 skate had been declined by the original (the runner sent it as
a plain combination of the room, no click point); the replay now drops an
input the original declined (oracle2plan) and the run pairs 46 of 46 within
-1.80 s; the runner lays the skates and the marbles as floor drops from
here on (s1_oracle.PlanRunner.is_floor) — they had never fired there.
102 ran eleven legs of twenty-two (a leg's timeout), 19 of 19; 104, 108,
111 and 114 pair as before. All thirty runs: 803 bubbles, no step of half
a second.
Left, with their numbers: the port's lap is a tick short of the original's
(101: 440 ticks for 441, in the walk from the window to the sofa); the
redo of 101's sofa opens three ticks early (ICON to enter: 4 ticks on the
original); 110's plain-extinguisher flow is five ticks short over 19 s
(the message steps between its parts); a nearobj trigger behind a door is
delivered as the door step ends and his mover makes its first move (105's
microwave: he appears at 295 at tick 897, stands three ticks, is stopped at
298 on tick 900), the port's on the tick he appears; 105's first shout
comes 0.31 s early. And Season 2's classes have had no such pass.

**Tick for tick (2026-10-18).** The same runs — thirty-eight with the
variants made since — were then read frame by frame: the port's state every
frame beside the trace, a frame f the original's tick f / 5 + 1
(tools/pcoracle/tick). Every ICON, every fire and every door pass of
Woody's falls on the original's tick in all of them; the "left" list above
is closed — the lap's tick was the comparison's clock, the sofa's redo, the
extinguisher's messages, the nearobj behind a door and 105's shout each
read in game.exe and carried. What it took, rule by rule, and what stays
(the door pass's last tick, the repair walked on the spot, Woody's idle
clip, the seconds after the time limit) is runtime/README.md "The PC
profile's Season 1, tick for tick". Two of the variants had to be run
again: 105's plan less a trick reaches the bowling ball's leg before the
piano has rolled the football in, and the original took the runner's
combine on the absent ball — the action played, the swap found nothing —
which no click can send; the leg now waits for the ball.

**Season 2, tick for tick (2026-10-18, in progress).** The thirteen arm
runs of the Season 2 originals read the same way (tools/pcoracle/tick:
visits.py, legs.py, flows.py). The step dispatch written per station on
2026-10-02 (PCDepartTicks, PCStart `depart`) was the stays' own last ticks
counted twice and is withdrawn — no walk of the originals starts with a
stand; the queue's rules the runs show (a sequence's start, the wrapper's
tick, a part's done tick, the record's lag, a bar's and a wait's done tick,
a post read the tick after, the first step's `start` px) are in
tools/pcref/lap_model_s2.py and runtime/README.md "The PC profile's Season
2, tick for tick", with the levels that are on the original's ticks and
the ones that are not yet. The second round (the same day) read the walk
step and its check of the actors ahead (fcn.10009889, fcn.10009489: a tick
lost behind a walker, a detour round a stander), the actors' order in a
tick (level.xml's: who sees a freed door pair or a scene's flag in the
same tick and who the next) and the scenes' pauses, gauged on their own
(tools/pcoracle/tick/scenes.py); 212 is on the original's ticks to 10811
of 13080, 202 and 207 past half their runs. The third and fourth rounds
(the same day) put 207, 208, 211 and 214 on the original's ticks through
their runs — seven of the thirteen with 203, 204 and 209: a poll's turn in
the tick, the steps that pass, the arms the tricks leave, a step's direct
placement of its actor (fcn.100418f6: 211's ladder), the rush as its
trick's own steps, the walk check on the run off a station; then 212 (the
linked trick alone at the cliff) and 202 (the mat's `kid_cry`, Olga's sub
and the swim's poll by the code) — nine of the thirteen; then 205 on a
run of the original made anew (the runner now opens the tube box and
takes the glasses in the chef's window): the put's icon, the nailed skis'
return, the kid's rebuild step after the sand lion's repair, and the
chef who is blind only once his glasses are taken — ten of the thirteen;
and 206, its pillow lesson's three scripts brought onto the sequence's
tick conventions (a job done on the update after its last tick, an
instant's own tick, a post read the tick after) and its laps after them
— eleven; and 210, where the Mother's clock is his (her bar's check of
his chair, her way back from a fight as a walk of the original's), Fifi
walks to the elephant before her attack and he takes her up again after
his shout — twelve; then 201, the tutorial, which had no arm run until
the runner clicked its welcome box: its two scripts, Woody's own ticks
between them and the level's generator seeded as the run's; and 213, his
script and Olga's answering each other on
every lap — a GoTo built again by her post, the walk check reading the
actors in the tick's order, the run down to a hotspot as the movement
itself (36 ticks a round about Woody under the plant), the side of the
fight's place by her x, the sunk boat's step passing in both scripts —
all fourteen: every icon, arrival, first move, credit and pause of the
neighbour's on the original's tick.
Then the others' clocks: the Mother's bubble and walks and Olga's walks on
the original's ticks on every level (runtime/README.md "The others'
clocks": a bar over several clips carried whole, a stay's first clip and a
hideout's leave by their steps, her next icon in the stay's last tick, a
wait's release by the behaviour that ends it, a fight's run split by the
room its GoTo starts in, the walk back from the fight's place, a paused
door pass, the walk check on a pass's run and on the neighbour in his
reaction).
Then Woody's own walks, 240 of them on the fourteen runs, each start and
end on the original's tick, and 208's Mother with them (runtime/README.md
"Woody's walks": his tick against the others' — the door poll and the
walk check read an earlier actor a frame and a move ahead —, the mover's
flag down until a first step and through a stopped one, an actor placed
on its run up to a station and down from a back door, the clicks that
walk nowhere, the straight run on the target's x, a back door's walk up
to his own use window and its wait with the far strip, a click on a
pass's run down; his place the object his input went to — the mini-game's
object, the open hatch, Elvis — and his stand after an action its
`actornextanim`). 212's two plans wait for the Mother's step off the
floor since. The run up to a station is the PC's movement under the
scene's climb as well — stopped by a walking actor, walked round a
standing one (205's two other runs of the original, `armnoglass` and
`armearly`, on their ticks whole) —, and 209's cow crap shows as the
cow's `crap` action ends (PCShowAfter: Woody's `gras` and the `crap` it
posts, 62 ticks from his use). A co-actor's own action before her fight
starts on the tick his action posts it (211's `mad` with the `puke`'s
post, 3316) and the Mother gets up from her chair through her icon's
lead (210: 5276-5292).
The walks a tricked flow's own steps make are walks of the port's
(runtime/README.md "The walks inside a tricked flow"): a repair's GoTo to
the repaired object — 203's generator, 207's spring board, 211's wc sign,
212's bench, and 210's hedgehog chair by a GoTo element of the reaction's
list (PCFixWalk) — and the way back to the station after a SHOUT (210's
basket over the drained pool, to the bone: PCShoutTailWalk); the mobile
plays those flows in one place and puts him on the next. He walks to the
scene's item on the place, a detour on the way is the walk's own, and
his bubble, his exit shifts and the walk-by notice follow the PC's flow.
Seven moves of the fourteen runs stay inside clips: 206's dynamite three
times (the mobile's visit is one clip where he took it), two `beat`
exits in depth alone (211, 213) and 213's Olga's run from her boat.

**Woody's idle clips, Season 1 (2026-10-18).** game.exe's idle job
(fcn.00479040) is the job under all his others: 361 ticks after it starts
— the update after a walk's last move, the second after an action's next
animation, the end of his `start` — it pushes `idle1` or `idle2` by a draw
and notes the tick again, so the clips come 361 ticks apart; idle1 is
w_clock's 31 frames, idle2 w_toc's 22 (generic/anims.xml), and his
`decline` of an input (w_nono, 19) is a job the idle job starts anew
behind. The remaster's boredom is 30 s of no input and its clips their own
lengths: none of the 137 clips of the 38 runs was on its tick. Under the
profile the job is the original's (runtime/README.md "his idle job"): all
137 on their ticks, start and length (`tools/pcoracle/tick/idle.py`).

**The branches no run had played (2026-10-18).** Three faults of the
oracle's runner had kept whole flows of the profile off the original. Its
uncatchable patch answered "no" at the exit of the level's trigger
predicate (fcn.1003f573) for every trigger, so 208's nearobj `electrify`
— a trick of tricks.xml — never fired in any run: the predicate's
arguments are still on the stack at its `ret 0x10` (the trigger's actor,
its object, the flags) and the catch is two of generic/trigger.xml's
entries, a neighbour's `fight` on the object woody and Woody's `die` on
neighbor / mother; only those are answered now. A bare click on a
`singleuse` object (the Loader's flag 0x80: 202's pond/rake, 208's
altar/rat, bazar/rake_* and bazar/fifi_*) is the GUI's CombineMsg with no
second object (game.exe fcn.00408161, 0x408268-0x40828a), where the
runner's UseObjectMsg only walked him to it. And 208's rake and Fifi are
a pair — each `_primary` with an unseen `_secondary` twin whose `use` ends
in his smile; the first one made, the script switches the other to its
twin and a message on the `_primary` walks him to a `decline`. Probed
with the runner mended: 202 `armfull` (the rake laid and weeded: five
records), 207 `armtowel` / `armtowel2` (the hedgehog towel alone, the
dive onto the Mother's chair), 208 `armfull` (the tap: the trigger in
3979) and `armfull2` (the whole plan, seven records, the level done in
4643), 214 `armwheel` (the loaded pistol; the grog and the wheel
declined — the grog is `grog_guarded` while the captain drinks, the
wheel's bridge/steering there only after his `crash`).

What they showed, carried (runtime/README.md "The branches no run had
played"): an input during Woody's Season 2 action cuts it — the queue's
query fcn.1004abcf over the jobs' interruptible byte, his pick-up the one
that is not —; his `decline` is fifteen records and leaves him in ms2;
the tap's trigger is the PC's place on the PC's tick (188 px, the update
of the move, where the scene's distance had it 1.4 ticks early: the
table of nearobj items had never been read, the test asked the pawn's
NFH2Path and only Woody has one) and its handler's flow sets no icon;
the weeded rake's step walks where the unlaid one passes and its repair
leaves him facing his way; the seeing chef's arm has the camera as the
blind one's has; a back door with no climb in the scene still takes its
walk up. 202, 205, 208's tap and 214 are on their ticks for every role
with it. Not yet: 208's rake with Fifi gone (the call taken 23 ticks
after it is built, the neighbour by then on his way; 64 ticks early at
the flow's end here) and 207's dive onto the Mother's chair (her chair's
`leave` before her walk, the scene from the dive, 13 ticks early at the
repair) — listed with their numbers in the same place.

**113's flood (the probe, 2026-10-25).** The main valve's trick on the PC is
the water turned back on after the neighbour has closed it: his lap-1
chain closes `bas/valve_on` (61.3, case 1), vents the heater (77.3), and at
the basin (98.8) the case asks `If toi/basin_flooded of toi/basin` — with
the valve open again (Woody's `bas/valve_off use` at 84.8) the basin is
flooded, `repair` plays its flooded set, the fire pays (shout2 104.3) and
case 5's valve visit switches `bas/valve_on` into `bas/valve_fixed`
(114.8): no main-valve step runs again (the port's BlockValveAfterFix). With
Woody's click before his close (the plan's 11 s: the valve merely toggled)
the lap is the plain one — the basin's repair at 100.4, his reopen at
118.2, and the close/vent/repair/reopen every lap after (nocatch2/3). The
port's mobile rule (Item.cs: a click on the closed valve opens it and arms
the trick at once) agrees for a click after his close and differs before
it, so the plan's `use ValveMain` has to follow his lap-1 close (61-98 s):
the probe's `whenzone Zone03` + `use! ValveMain` did, and paid; its later
gates then shifted (the second `whenzone Zone03` timed out) — the plan
needs its legs after the valve re-laid round that window. The
trap's `bas/outlet` is no Switch step's object (the water's behaviour
shows it; the switch-job hook sees no swap) — trusted as placed
(WDBG_FORCE_PLACED=bas/outlet, 01:22), the cable lands (88.8), his run to
the valve after the flood meets the trap (`bas/electrotrap repair` 114.3,
shout2_extra) and the repair swaps it back (130.2): the plan's eight
coins all fire on the original but the marbles' floor drop (the runner).

**The level classes as scripts (B, begun 2026-10-25).** tools/pcref/
pc_scripts.py walks every case of each Season 1 level class (the `run`
switch on the resume index, trick_branches.Fiber) down both answers of
every variant test (IsVariant fcn.0047a130, IsTricked fcn.00413780, OBJ3
fcn.00479ff0 — a `decide` hook on the simulator) and writes the decision
trees to levels/pc/scripts/LevelNNN.json: 14 levels, 101 and 102 with two
classes each (9+16 / 16+16 cases), the rest one (9-32 cases, 30-134
steps). tools/pcref/pc_scripts_check.py lays a trace of the original over a
script: every ICON / ACTION / SWITCH the nocatch3 runs logged from the
cases is a step of its script in the cases' order (113: 42 of 42, the case
chain 0 19 20 21 1 2 7 3 4 5 6 11 12 13 15 16 17 and round again), and
what is not a step is the steps' own sub-calls (the fire's shout and icon,
GOTOENTER's enter/leave, the walk's arrival action at 0x479ccf, the repair
helper) or the GUI's handlers of Woody's clicks. The walker forks on
the inventory test too (INV, fcn.00446020: the count of a name an actor
or an object holds, asked by `test eax, eax; jle` — 109's key board), on
the LOOKUP of an object, and on a class byte the path has not set (`mov al,
byte [esi+X]` / `cmp byte [esi+X], N`: 105's rush flag before the piano's
angry look, 103's candle box bytes) — the actions that seemed to live in
helpers (105's play_piano_noangry, 103's put_tnt / light_tnt /
celebrate_boom, 104's shave_glue / grow_hair, 108's water_to_death, 110's
pour_fuel, 114's blackpolish) were in-class branches behind such bytes. With
them, 12 of the 14 traces have every case event on a script step (the
checker, 01:05); left are 105's look_angry (0x46df7c, one more untracked
predicate), 109's pet whine (the pet class, no case), the behaviours outside
the classes (the pets, the aux actor, the room triggers — the checker names
their rets) and the operands held in stack slots the extractor cannot read
yet (the `take` actions on the drawers' slot objects, 109's and 108's GoTo
slots, GOTO2's `addr`). runtime/pcscript.py is the
walker over these files (Script: the cases by index, the steps by address,
the port item of a PC object through levels/pc/scripts/objects.json;
Walker: the node and the step within the case, the test it ends on, the
branch taken, the case the leaf resumes) and, as a module, drives itself
with an oracle trace: 113's 42 and 106's 50 case events in order with the
trace's resyncs where a test's answer is not visible in the next event
(109's inventory tests defeat that lookahead — the runner answers them
from the items' state instead). The step runner on the port's pawns is the
next step: GoTo = the walk to the PC hotspot, Action = the clip at the
Loader's ticks, the tests = the placed variants, the inventories and the
class bytes, Switch = the object swap, Icon = the bubble, OBJ2 = the fire
with the shout tables — behind a flag until the 28 plans hold.

**The stations' places (2026-10-03, tools/pcoracle/station_positions.py).**
Where the PC neighbour stands as each station's action starts, over the
fourteen Season 2 uncatchable traces, against the overlay's PCApproach: the
x of every station he walked to is the overlay's to the pixel (the 57
stations of the fourteen runs), and the height matches once it is read in
pc_walks_s2's frame — against the floor line of the level.xml room that
places the object, not the room its name carries (203's `wallleft/melons`
stands in groundleft, 77 px above its line; its `groundleft/toilet` is up
in wallleft, 30 px above; 213's tortilla and carnivore are in the room
whose line is at 700; 214's pistol the same way). Three stations the tool
flags are actions played from elsewhere (204's jade `look` from the
necklace's other place, 205's skis from the ride's end, 210's chair from
the hedgehog's put) and three have no approach record by design — the
repairs the model holds at the station while the PC walks off to them
(203's generator for the stage, 211's sign for the sweets' puke: the walk
2.67 s and the `usemid` 2.08 s are the Sweets' PCFixSeconds 5.25, 209's
trough for the coals). One was real: 208's tricked elephant. His GoTo
walks to `elephant/elephant_line`, whose `neighbor` hotspot is 15 px left
of the elephant's (192 against 207: level.xml -328/440 + objects.xml
520/435), two ticks at 8 px — PCApproach `xt` 192 / `pxt` 5 now, written
by pc_walks_s2 from lap_model_s2.code_targets_tricked, which runs the step
with the trick's objects whatever they change (`_tricked_events`; the
scene-driven tricks' objects from SCENE_STEPS — tricked_presence had paired
the elephant with the tap's cable).

**211's beating (2026-10-03).** The jump of -3.3 s between the two toilet
bubbles of the sweets' lap was the hit: on the PC the puke's end (42
ticks, the port's PukeFemale 3.48 s) is followed by his `mad` run 50 px
down (6 ticks), the `fear` until Olga comes out of the stall (55) and her
`fight` (42) — 106 ticks from the puke's end to the fight's end, 8.83 s,
where the Sweets' PCHitSeconds held Olga's 6.5; the shout two ticks after.
PCHitSeconds Olga 8.83; the lap's other pieces (the run to the stall 19
ticks, the puke, the SHOUT 1, the walk to the sign and its repair) were
within a tick.

**210's basket over the drained pool (2026-10-03).** The fifi visit of the
plan's second lap — the bone in the basket, the oiled board, the pool
drained — ran 12 s shorter in the port: GameLogic's basket step
(0x1001adcc, run in the lifted engine) picks `fall_water` with SHOUT 1 over
a full pool and `fall_empty` with SHOUT 2 over the drained one (the
`pool_pool` / `pool_pool_empty` IsVariant), its stand to the SHOUT 9.83 s
against 13.17 (the trace: tickle 3.42, `inv` 9.5 with the three credits at
+3.83 / +5.33 / +5.75, the pool's enter and leave), the shout2_hard 87
ticks, and the pool's `neighbor_out` (432, 286) is where both falls leave
him — the next step's GoTo walks him back to the basket, 46 ticks at the
mg records (2 down to the line, 215 along, 50 up), before `take_bone` (17)
and the take of Fifi (13). The port's linked flow held one stand (9.83),
one SHOUT (1), a tail of 0.08 and the mobile's FifiTakeRight unpaced
(2.9 s). Now: PCShoutTailLinked 3.92 (the walk back held at the station —
the time is the same, the place is not, as the stage's generator),
PCPrimeSecondsTricked 1.08 (the take alone, both falls' next step over a
full pool), and the drained pool's arm — `PCWhenPrimed {Pool:
{PCUseSecondsLinked 13.17, PCShoutLinked 2, PCPrimeSecondsTricked 2.5}}` —
read through the linked keys by world.pc_branch_key wherever the flow
reads them (the stand, the SHOUT, the credits, the jingles, the scene, the
repair, the tail, the prime), the arm chosen by the pool's Primed as
Item.ChangeAnimation210 chooses the clips (TrickItem.cs:918-929). The
replay's drift over the run went from -16.2 s to -4.2 s, the fifi jump
gone. The plan was re-laid (v28): the 12 s put the hedgehog's and the
bat's coins 12 s later on the gauge (PCRageDecay 30 a tick: 0.36 a
second) and the bat's landed at 98.8 — the chair and the pylon, armed
after his lap-3 chair now (the shop takes the first urchin, a second is
taken for the chair: one hedgehog is held at a time), pay at his lap-4
chair (366 s) and the octopus's coin at 427 s is the overflow (101.9),
the collapse, 100 at 437.8 s.

**213's bull wait and its stairs (2026-10-03).** His wait at the controls
while Olga rides lasted 6.06 s on the first lap and 0.58 s on the second:
Olga's MechanicalBull action ends with PawnToIgnoreInfiniteAnimationOnceOnEnd
on him, and under the profile the behaviour's cut (`leave` posted as her
ride's job ends, PCBehaviourAtEnd) stopped his StandUpInfinite at once —
the once-ignore the mobile consumes at that clip's round end stayed set and
ended his next looping clip after one round, a lap later. The cut consumes
the flags now (Routine._pc_behaviour_cut); the second lap's wait is 6.06 s
too (NFH_LOOP_LOG=1 prints the once-targets and their consumption). The
stairs down to the boat (Zone03 -> Zone02): the port stands 2.16 s at the
top (the `in` run held out, _pc_hop_steps) and moves 6.58 s; the PC walks
the 8.75 s (317 px at 3 a tick) — the same time, the pose differs. The
run's remaining jump, -15 s at the third lap's carnivore, is the
uncatchable run's own: Woody stood on the plant's `neighbor` hotspot for
his tricks and the PC neighbour circled him for 15 s (fcn.10009889's
detour, a target inside the box) — in a real game that is a catch.

**206's Mother: the probes read again (2026-10-03).** The two probes that
had her see Woody at every entry into her room were caught by the
neighbour: he waits at (550, 340) in her room for her second call, which
never comes on the oracle — the plan runner skips the `tutorial` leg, and
the PC's director (TutorialPC206's steps) had not passed the pillows' gate
in those runs. The 206 trace of the uncatchable batch is the same run (12
of 18 legs, the lesson never passed): its row below says nothing about
her. The oracle logs the director's message boxes now (`msg` events,
fcn.100101f3) and reads a step's gate where its result lands (`gate`
events, WDBG_GATES: the director's `test al, al` at 0x1002b4b5 after
isObjectPresent, fcn.1000ec67 — the object's flag 0x20). The gate had
failed for a reason of the runner's own: the fart bag on the pillows is
`inflate`, an `auto` action of 37 frames whose result, pillows_manip, is
placed as the job ends, and the runner's next input (the sports bag, 6
ticks before that end) cancelled it — the runner had judged the leg done
on the two-second pose rule. Alone, the gate reads 1 on the job's last
tick and the box goes to step3 (the gate probe: 42.6 s). Both runners
wait an action's own ticks out before their next input now
(PCMap.woody_ticks: objects.xml time="N" + 2, an `auto` one its
animation's frames through lap_model_s2.Data.action_ticks — the Loader's
rule); every trace before 2026-10-03 13:00 that had an input inside a
Woody action's job may carry a cancelled placement the same way.
With the lesson paced (a `wait` after each of its inputs) the PC runs it
through: step3 at 45.8 s, step3a at 56 (Woody on the lower deck), step4
at 73.2 as he enters the pipe (the director's `tutorial` to her and
him), her second call 80.3, the order 84, the fart 97.2, her fight on
him 102.2, step5 at 105.6, the box closed at 111.7; his lap starts at
124 s (bottomleft, bottomright 156, topright 176, topleft 187, ~120 s a
lap). She sits back in her chair at 106.9 (`enter`: the chair's
sitdown_pillow then sleep_pillow) and stays `inv` to the run's end
(420 s) — `inv` is the chair's own animation, and her script's loop
behind it is the one the port carries (pc_durations_others, the DeckChair's
Mother clips): 0x1002b9fe's `enter` and fcn.1000e7f2's 720-tick bar asleep
(the chair's `sleep`, her flag 4 set), 0x1002b972 clearing the flag for
the chair's `look`, 0x1002b72a's 360 ticks, round again. A second probe
(motherprobe7) put Woody in her room on both phases with the neighbour
away, her clock from the chair's `enter` at 96.6 s: asleep 137-150 s and
240.9-246.6 s he was not seen; the look that began at 246.6 caught him
1.7 s in (248.3), the one of 336.6-366.6 as he arrived (360.8). Her
sight is the look phase's and the port's MotherSleepLoop 60 s /
MotherLook 30 s are hers (the port's clock starts at its own lesson's
end, 13 s earlier than the paced oracle run's); the question is closed.
The level's uncatchable run then went through (nocatch3: 18 of 18 legs,
the six records paid, the runner's gate reading her flag 4 off the actor
word — +0x14, fcn.100450dc's — since the chair is no hideout object), and
through once more with the kukidentomat clicked as the GUI clicks a
`game` object (the minigame's CombineMsg with no second object; the
runner's UseObjectMsg had only walked Woody to it): nocatch4 — 18 of 18
legs, the six records paid by 250 s, the PC's three would-be catches with
the port's within two seconds (the neighbour's 153.5, the Mother's 165.1
in her look, the port's at 238.2 for the PC's 236.7). What the run shows
of the port is the game's length: the oracle plays the kukidentomat
perfectly in 6 s (167.2 -> 173.3, the thumb scored 4 a tick) where the
port's driver takes 32 s (155.8 -> 188.2) — a player's length, not a
rule's, and the run's inputs drift by it from there (+11.7 s).

**214's pistol waits for the Mother, and her chair through his scenes
(2026-10-03).** The run's jumps — pistol -> fishbox -9.47 s on the first
lap, -2.98 on the second — were his wait at the pistol: the step
0x1003aa93 walks him there and polls, every tick (the GoTo re-posted),
the actor `mother` placed on `topright_deckchair` with her flag 4 (the
globals 0x100e1b30 / 0x100e08b0, fcn.10049190 and fcn.100450dc(actor,
4)); his `use` follows her chair's `enter` by 11 ticks (157.67 ->
158.58, 252.92 -> 253.83), in `wait` 9.4 s and 6.2 s. Her chair, read
with the oracle's bar hook (WDBG_BARS=1: fcn.1000b154's object, its
update 0x1000b312 counting +0xc to the pushed 600) and her flag word:
she sits at 3.3 and looks (flag 4 off from 4.2) until his pistol's
`standup` (58.2) — then flag 4 on and the bar from 0; it reaches 600 at
121.9 and she leaves at 122.0; the second sit 157.7, his shot's standup
167.0, the bar 167.2 -> 217.2, the leave; the third 252.9, 262.4 ->
328.7. A bar of 600 ticks is 50 s, and the first ran 63.6, the third
66.3: the count stood from 78.3 to 96.9 and from 282.4 to 303.7 — his
hatch fall and his crash through the hatch, the reaction scenes, 13.6 s
and 16.3 s to the tick. So the port's rule is hers already (the look
until the shot's end, the sleep 49.8 s, pc_durations_others' BARS) but
for the scene: her sleep holds while the neighbour's scene is up (the
Trick Camera's pause of her actor, two paragraphs down), and his wait is
the Pistol's `PCWaitFor` on her sitting — `at` "inside": the WaitWatch
loops while her routine is not at its chair use, 0.92 s on from it (a
sit gone by releases nothing: Routine._pc_wait_tick) — its clips at their
PC seconds (PCClipSeconds PistolPlay 8.5 / PistolFire 8.42, the credit
5.75 s into the fire, PCCreditInClip; the plain keys dropped as 202's
swim has it). The replay: her second sit 156.9 (the PC 157.7), his
WaitWatch 148.6 -> 156.9 (the PC 149.1 -> 158.6), her sleep 165.3 (167.2),
the run's offset -12.6 -> -4.7 s; the second lap's -2.98 is her walk
back three seconds early there.

**Every bar holds through his scene (2026-10-03) — the Trick Camera's
pause, read 2026-10-18.** 210's Mother read the same way (the bar hook over
her naps, 240 ticks each): asleep 1.8-24.2, 34.3-55.3 … 320.8-340.8 s, then
356.5-397.8 — 41.3 s for the 20.5 — with his fall into the empty pool (the
tickle at 348, the hard shout to 369) inside it; her flag 4 and the bar's
count stood together. The first reading made it the bar object's own rule
and marked her bar clips in the overlays (PCBarClips, held while the port's
scene flag was up). It is not the bar's: it is the actor's, and Woody's as
well — the next paragraph. Olga's bars (202's and 210's mat, 210's shower)
run exactly their ticks through his scenes (202's probe, nocatch8,
2026-10-24: eleven stays, spans 120/97/120/97/120/97/120/97/120/119/120):
no scene pauses her.

**The Trick Camera (2026-10-18).** The manual's Options Menu has it — "the
trick camera will pan to the neighbour just before a successful trick takes
effect" — and gameoptions.xml keeps it as `<ingame autoscroll=>`. NFH2
builds its options with it on (game.exe's constructor fcn.0040c26d: the
byte +4 = 1 beside the time limit's +5), NFH1's file comes with it off; the
oracle's prefix has the shipped values, so every Season 2 trace was taken
with the camera on, and the reference videos were played with it off (no
"Neighbour camera" label on any scene, generic/strings.xml's `camera`
category). The port had neither: no camera, and the Mother's holds alone.
GameLogic.dll carries the option as flag 8 of every scene element: the
wrapper fcn.1000f5c9 reads the level's option byte ([level+0x28]->+4,
0x1000f5e8-0x1000f5f7) and builds a start (fcn.1000f51a: its flags argument
OR 1, OR 8 with the option) before the step's list and an end
(fcn.1000ebbf: the flags, OR 8) after it. The callback's update
(0x1000d70b) runs fcn.1000d31a for a start: the level's scene flag +0x6e
whatever the option (0x1000d338 — the completion check's, "The level's end"
above); then, with flag 8, it waits while Woody's mini-game runs (the
level's slot 0x50, 0x1000d347-0x1000d354), sends the camera to the actor
(slot 0x40; the actor's room where the flags have bit 2, 0x1000d36a), sets
flag 0x100000 on the actor named `mother` where the flags have bit 1 and
her 0x10000 — a behaviour fiber of hers — is not up (0x1000d423-0x1000d489)
and on the actor named `woody` the same way whatever the flags
(0x1000d4e6-0x1000d4fe). fcn.1000d559, the end, clears the scene flag,
releases the camera and clears both actors' 0x100000 (0x1000d5e8,
0x1000d64f). The flag is a pause: an actor's queue runner (fcn.100492a8)
tests it first and runs no job while it is up (0x100492c5-0x100492cc; a
walking actor is put into its `wait` animation, fcn.10008a92) — so a walk,
an action and a bar all stand where they are, and the player's clicks,
which the level's message loop still takes and pushes as jobs, wait on
Woody's queue. The flags argument at GameLogic's 71 sites of the four
builders (fcn.1000f5c9, fcn.1000f51a and their twins of the builder API,
fcn.1000ff47, fcn.1000ffb8): 6 on 41 of them, 2 on 211's, 212's parrot
ledge and 213's (the Mother paused, the camera on the actor), 4 where she
is in the scene herself — 207's crash through the awning onto her chair
(0x10016c5c), 210's elephant (0x1001a296), 214's pistol (0x1003aca1) —, 0
on 205's, 206's launch pad and the two lessons'.
The traces agree to the tick (the `tick` events' actor flags): 207's run
has Woody and the Mother paused 122.5-130.8, 376.3-394.8, 408.8-423.1 and
440.8-468.8 — the spring's, the elephant's, the shell's and the castle's
scenes — and Woody alone 502.7-515.3 through the crash; 206's has the
dynamite's and the weights' with her, the teddy's (the launch pad, flags
0) and the lesson's 34.6 s without; 202's two scenes pause Woody 6.1 and
15.9 s. Her chair `enter` stands with the rest: 207's shell scene caught
her 0.5 s into it and the bar began 14.3 s late.
Carried (2026-10-18): the option is the PC profile's for Season 2
(World.pc_trick_camera: the player's stored TrickCamera setting, the
original's default — on — where none is stored; the menu's toggle shows
that default; Season 1's is the paragraph after the next). A scene's
start pauses Woody (unless his catch sequence is
on) and, by the scene's flags, the Mother (World._pc_scene_set): their
ticks, their routines' and their bars' are passed over, the clocks of
their animations and of the item whose clips time the stay stand
(World._pc_freeze), a click made meanwhile is taken at the scene's end
(woody_click), and the camera rides the scene's actor and glides back to
Woody (Viewer._update_camera). An actor paused on the move stands in its
`wait` (World._pc_wait): generic/anims.xml has woody's `wait` as the frames
of ms2 — the stand facing down, the mobile sheet's Stand_Down — and the
mother's as her own loop of five images with seven sounds, the mobile's
WaitWatch (the sheet M_wait); the oracle's run of 207 has him in `wait` at
440 / 570 through the elephant's 222 ticks, mg0 before and after. The
walk's clip is kept under it and comes back with the release. The scenes'
flags come from the lifted
steps (lap_model_s2._site_flags reads them at the call sites; PCScene's
third entry where they are not 6, `pc_durations_s2.py --scene-flags`).
PCBarClips, MotherSleepBehaviour's hold and the progress bar's are gone
with the reading they stood for; with the option off nothing holds, as on
the original. 207's replay of the oracle's run now pairs 22 bubbles within
-0.42 s over 375 s (-0.71 before, her last sit 4 s early).
The start's wait for a mini-game is carried too: the port's scene, due
while Woody plays one, holds the neighbour — his clips, his routine and the
reaction's timers (every delayed call of his carries its pawn) — until the
game is over, then pauses Woody for the scene (World._pc_scene_hold;
208's second rat is taken in exactly that wait).
The plans: a plan states the option it is laid for where it matters
(`option trickcamera on|off`, the harness; the default the original's),
and NFH_TRICK_CAMERA pins it for a sweep. With the option off the fourteen
Season 2 plans stood at 100 as they were. With it on Woody loses the
scenes' seconds, and five plans whose legs raced them did not hold
(runs/tc_on1: 202 54 %, 205 90 %, 208 25 %, 211 67 %, 212 40 %); they are
laid again so that nothing of Woody's has to happen inside a scene:
- 202: the sawfish goes on the rail while he lies on his lap-4 mat, round
  by Zone04 (the swim's scene, 15.9 s on the original, held Woody for the
  whole window between the sea and his walk to the rail);
- 205: the eels go into the chef's pot before the egg (the skis' scene
  kept Woody from the pot until after the lap-3 chef);
- 207: v10, the pile of seven (below);
- 208: the first rat feeds the snake in the Mother's dressing-room stay,
  the rake and Fifi with it; the second rat's game runs into the
  platform's scene start, which waits for it; the elephant's round before
  he comes round to the shoe machine — the collapse at the bowl, 110 880;
- 211: the sweets go down in the first Zone04 raid (a rush after the sign
  and the rod), not between the life jacket's and the diving gear's
  scenes;
- 212: the whole pile is laid before its first coin — the dagger on the
  whip right after his lap-6 whip, the TNT and the paint while he is at
  the ledge and she at her statue, the resin, the slot and the ledge
  before the whip pays.
Each of them, and the nine untouched plans, is at 100 with the option on
and off (runs/vtc2_pc, vtc2_pc_tcoff) — but 212, whose early whip window is
shut with the option off (her round stands 6 s otherwise against his
lap-6 whip): its plan of before is kept beside it as
`Level212-tcoff.txt`, the option stated in both. (211 followed once its
sweets' scene ran the whole laxative chain, as the original's does: the
camera's plan is `Level211.txt`, the plan of before `Level211-tcoff.txt`.
210 followed with the level on the original's ticks: the Mother's check
at her nap's end misses a neighbour who is still repairing his chair, the
call comes 423 ticks later and the old order's last coin with it — the
two orders that top the gauge are `Level210.txt` and `Level210-tcoff.txt`,
runtime/README.md.)
Open: the paused walker's `wait` pose (the port holds the walking frame);
Season 1's Trick Camera (NFH1 ships it off; game.exe's camera code is not
read — the profile leaves it off there whatever the setting).

**207's pile (2026-10-18).** Two plans sat on the edge of their collapse
under the holds: 211's phone coin landed at 99.94 (its final window opens
on the Mother's sit clip since, 100.0 at 264.8) and 207's board crash at
98.9. 207's was the original's own: the PC's run of that plan (600 s, the
bar and gauge hooks, nocatch9/10) fires 20k (the elephant 389.8, the
crayfish 412.8, the towel and the castle 441.5 / 444.9), 30k (the bill
459.0) and 30k (the crash 504.75) at 360 a second off and peaks at 98 600
of the 100 000 — no COLLAPSE! there either. The crash is his next board
after the castle, 38.3 s on, and he waits 6 more for her sit: the Trick
Camera had held her 18.5 + 14.3 + 28.0 s through his three scenes and him
only the 41 s they lengthen his lap by.
Three more things of 207 were read on the way and carried: the bar after
the whiskey — the bar step asks isObjectPresent(bar/bar_whiskey)
(0x10016588) and plays the keeper's order_drink_drunken (makedrink_drunk,
110 frames for makedrink's 94: 9.42 s, every visit from the whiskey on —
the port's lap ran 1.3 s a lap ahead; lap_model_s2.PRIMED_ARMS,
PCWhenPrimed on the Bartender); the linked castle's end at the billboard
(the continuation 0x1001513f leaves him at beachleft/bill's neighbor_out,
190 / 589, and the walk to the mat takes 37 ticks where the port's had him
on the towel at once: PCApproach `txtl` -324 / `dpxtl` -11,
code_places_linked over LINKED_CONT); and the awning's pole: the first
spring's crash hides pool/awning and shows pool/awning_pole for good
(0x10016db0-0x10016df5, no step switches it back), so the pedal fits any
time after it.
The plan (v10): the seven records sum to 160 000, so the whole pile has
166 s; the first spring's 20 000 is held back for the pile lap's own board
and the crash is the next lap's — spring 233.9, elephant 281.2, shell
304.2, castle 332.9 / 336.3, bill 350.4, crash 396.2: 71 860 + 30 000 =
101 590 on the original (the oracle's run x1; her sit 5 s after his
arrival still, a 4.4 s margin) and 101 830 in the port (394.7); with the
Trick Camera off her cycle runs free, she is seated as he arrives and the
port has 103 390 at 390.4 — the original 103 450 at 391.0 (the run
v10off3, `<ingame autoscroll="false">`: no actor paused before the end,
the first six coins on x1's ticks, the crash 62 ticks earlier, freakout2).
The oracle's runner leaves Woody where his last
leg ended — nine would-be catches in the pool room, each one the port's
replay of the same inputs has within 2 s — so the choreography's proof is
the port's own run (no catch, no restart) over that agreement.

**Season 1's Trick Camera (2026-10-18).** NFH1 keeps the option where
NFH2 does — gameoptions.xml `<ingame autoscroll=>`, the options' byte +4
(the loader, game.exe 0x00409f49-0x00409f8b; the constructor leaves it 0,
fcn.0040a8c0 at 0x0040a90e, where NFH2's sets 1) — and does far less with
it. One function reads it: 0x47b350, the callback the level classes
queue on the neighbour (`push 0x47b350` / fcn.0047c6c0 / fcn.004766e0) at
82 sites — the head of a case's tricked arm and of each walk-by handler,
the scripts' STOPMSG step. It posts a message with no payload (vtable
0x4e5798: the GUI's reset, GFXEngine fcn.10011a10) and, where the byte at
+4 of the object behind the actor's +0x1c is set, a second one naming the
neighbour (fcn.0047b250: vtable 0x4e7990, the name at +4, a byte 0 at
+8). GFXEngine's handler of that one (fcn.10028dc0; the two dispatches
were caught in the debugger, `call [eax+0xb0]` at 0x405f8d reaching
GFXEngine + 0x28dc0) sets the view's scroll target on the object it keeps
under that name, clamped to the level (x within 800 - width .. 0, y
within 512 - height .. 0: fcn.10024d20), and the view's update moves 16 px
a step on each axis, a step for every 8 ms gone and four an update at
most (0x10024a8b-0x10024ac6, fcn.10024b00), drops the target on arrival
and goes back to the manual scroll. Nothing scrolls back and no actor is
paused: the manual's "the trick camera will pan to the neighbour just
before a successful trick takes effect" is all of it. Two runs of 101's
plan on the original, the option off and on (s1tcprobe.sh: tcoff, tcon),
have every step of the neighbour on the same tick and Woody walking and
using the television through the glue's reaction; a third with the
dispatches logged (WDBG_PROBE, tcp1) has the scroll message at ticks 799,
941 and 1241 — the microwave's, the binoculars' and the sofa's tricks —
and at the level's start. (The runner's dummy click missed once after the
first scroll, 11 ticks: its floor point had left the screen.) Carried as
the view's scroll (World.pc_trick_pan_start at the tricked use's and the
walk-by's start, Viewer._update_camera): off unless the player stored the
setting on; 448 px in 14 frames at 60 a second. Open: the arms whose
STOPMSG is not their first step — 104's cream 33 ticks in, 104's basin
with the grease alone 45, 105's and 106's sickness 33, 106's towel 32,
110's knotted extinguisher 44, 114's hat 19 — scroll at the arm's start
in the port, and the scroll's point is the neighbour's place (the
object's +0x14 / +0x18 are read, their writer is not).

**213's picnic exit (2026-10-03).** The third lap's walk from the
tricked picnic to the pinata was 2.2 s short in the port: the PC's leave
puts him at (1175, 1072), the water's `neighbor_out` (PCApproach `txt`
200 / `dpxt` 22 was in the overlay), but the termites land as he steps
aboard — the PC's step re-picks the manip variant on the `boat` post
(0x100393ee, his GoTo to picnic_manip at 336.3) while the port's
departure record was written at his arrival, untricked (`tx` -5, `dpx`
75). The record now keeps the tricked move resolved at the arrival and
takes it as the use ends if the trick has landed (Pawn._pc_arrived,
Routine._pc_clip_end; NFH_DEPART_LOG=1 prints the records): the walk
leaves from 1175 (the along 3.15 s where 1.0 was) and runs down 22 px
where it ran 75. The run's remaining 1.5 s there is the door he shares
with Olga on her way to the bull: the PC's neighbour stood 17 ticks at
the pass behind her (376.0 s), the port's Olga was elsewhere by then.

**214's hatch, the second flow (2026-10-03).** The shards' crash through
the closed hatch is the hatch step's other arm — hatch_closed_manip in
the scene (the lifted step): the stand 9.08 s, SHOUT 2, the credit 1.5 s
in — where the carpet's fall (hatch_open_manip) is 11.33 s, SHOUT 0 and
1.0 (the overlay's one set). The mobile swaps the hatch's tricked set for
its second (RottweilerUseSecondTrickedAnimation: HatchCrash,
RottComeBackHatch) at HatchFixBehavior's first pass and at
DoubleRequiredItemsBehavior's; PCSecondTricked {PCUseSecondsTricked
9.08, PCShout 2, PCCreditAt 1.5, PCJingleAt [1.5]} swaps in with it
(World._pc_swap_second_tricked). The replay's shout after the crash is
the hard one (7.2 s) and the fishbox -> shower jump (-2.88 s) is gone;
the run's offset -15.2 -> -12.6 s, the rest the pistol's waits above.

**Season 1's 104 read again (2026-10-03).** The +11 s between the two
basin bubbles was the oracle's own: its run of 104 predated two fixes of
the runner's map — the Deodrant's PC object is `toi/grease` (the
combination toi/grease_exchanged with the hair restorer), not a
`toi/deodrant` the level has none of, and a floor drop's y is the room's
path line (420), not 0 — so the PC had declined both the hair restorer
and the soap, and its neighbour never slipped at the basin where the
port's did. Rerun with today's map (nocatch2), both inputs go through and
the level pairs with no jump: 13 bubbles, the offset -0.03 -> -0.99 s
over 300 s. The other Season 1 traces are of the same date; the whole
season is being rerun (the queue after 104) before its table is read
again.

**205's glasses (2026-10-03).** The chef's glasses are the counter's
put/take loop (shop/glasses_guarded: put at 0.2, take 6.5, put 12.8 …,
12.6 s round) and the takeable `shop/glasses` is a container Woody opens
in a put window: the runner's take leg at 165.4 (a put at 164.8) logged
no action and timed out, yet the lion statue took the glasses from his
inventory at 185.3 (pond/statue_mani `glasses`, then pond/lionhead) —
the PC had given them. The port's take at any put is the PC's; the
runner's leg should read the inventory, not an action.

**105's piano after the toilet rush (2026-10-03).** The season's rerun
left 105 with -17.2 s between the flower and the football and +9.6 back:
the stink flower's rush to the toilet (SniffBad, the run, the slip on the
soap, two shouts, the unclog, the puke) cuts the neighbour's approach to
the piano short on both sides, and after it the PC's case walks him to
the piano and plays lir/score.play_piano_noangry (0x46db12: 230.7-236.9
s, 6.2 s, the fired piano played without its look) before the window,
where the mobile's StopUrgentAction skips a GotTricked action
(ActionManager.cs:614-619) and the port went to the window at once. The
Piano carries PCRedoAfterUrgent now — the urgent's end restarts it as
the PC does, its stand PCRedoSeconds 6.25 — and the replay plays it
226.3-232.5 (PlayPianoLong) with the bubbles 4.0-4.4 s behind the PC's
all the way after (the piano 215.95 for 220.0, the football 232.5 for
236.8); the run's offset -6.58 -> -2.18 s, the jumps left ±2.5 s at the
piano's own look. Whether other Season 1 cases re-run a fired station
after a rush the same way is read per level (E12's expander and weights,
E14's shotgun and 106's pudding are skipped, as the port's rule says).
**The canon audit (tools/pcref/canon.py, 2026-09-10).** Every level of
both games, the PC data next to the mobile's, category by category:

| category | PC vs mobile |
|---|---|
| level time limits | equal: leveldata `time` is in 1/12 s — 300/360/420/600 s = the mobile's 5/6/7/10 minutes (E06's clock confirms 6:00); Season 2 has no limit on either |
| pass thresholds | equal tables: the mobile Entry scene's MinRatings (50-75 %) are the PC minquota, its WinningTricksCount the PC mincoins on every Season 2 level but 211 (6 against the PC's 5 — overlay); the rule differs on Season 1: the PC passes an episode on the minimum rating (the manual), the mobile on its trick count — the profile passes on the rating |
| trick sets and values | equal but 109 (milk 20 / pig 10), 111 (13/12/7), 112 (skates 8) — overlays; the mobile's extra rated items (103's cake, 112's Yoga, the 104/113 pairs, Season 2's fence and hook items) are not on the PC and not on the PC routes |
| recipes (combine.xml vs RequiredInventory) | equal on every trick the PC has; the mobile adds recipes of its own (108's balloon, the Season 2 knives) |
| containers and their contents | equal (the PC marks unlimited stock with count 99, the mobile with UseCount 0) |
| walk-by tricks (nearobj triggers vs NoticeWhenWalkNearby) | equal, 111's ironing board included; 111's rack is a walk-by on the mobile and a station on the PC (case 14 fires on his arrival) — fired on arrival under the profile since 2026-09-26 |
| rooms and doors | equal room graphs (the PC's extra "fro" is the entrance hall; the mobile numbers its zones) |
| the neighbour's routine | read out of game.exe (docs/PC_ROUTINES.md, tools/pcref/exe_scripts.py): one compiled class per level, its `run` a script of Icon / GoTo / Action / branch / SwitchObjects calls on the level's object names; the actions and repeats are there (the laundry's washer and drier one station each — give, wash, get_clothes; give, dry, take — the mobile's three-phase machine; their tricked branch ends the station), the lap order still from the video where the compiler laid branches out of line |
| action lengths | the PC's `time`/frames at 20 per second are of the mobile's order (album 5.7 vs 3.3 s, pudding 4.8 vs 0.8, sofa 4.4 vs 11.8, microwave 9.4 vs 15) — the laps are walks and structure, see docs/PC_LAPS.md |
| speeds | the PC neighbour walks at 8 px a frame, Woody 17 — the same 1:2 the port shows; the mobile's 1.25 units/s is the PC pace (E06: ~120 px/s) |
| doors | the PC's enter/leave take 9-25 ticks; not compared frame by frame |
| Season 1 anger | thermometer drain = `angrytime` (exact, applied); the tick meter and the hold are game.exe's |
| Season 2 anger | rage = the mobile amounts but eight items (applied); the gauge is 100 000 long — the dialog's range, the code's flag, the bar's cap on E10 (the mobile's 100, applied); the decay is leveldata's `time` (30) per 1/12 s tick = 0.36 %/s (GameLogic's level update 0x100442b3, 0x100447c4; PCRageDecay, applied — the mobile's 0.37 rounded it) |
| HUD | the PC's rating popups are yellow (240/240/0) for the score and orange (255/160/0) for the bonus, as drawn |

The mobile profile's 54-plan regression after the change: 33 PERFECT, 0
failed — the same table as before it. The `whenzone` leg that followed (the 210 plan)
left a four-plan mobile subset (108/114/204/210) byte-identical.
