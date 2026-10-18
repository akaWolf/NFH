# The PC oracle: the original running under Wine, traced and driven

The PC originals (NFH1 game.exe, NFH2 game.exe + GameLogic.dll — the Steam
builds, byte-identical to the r2 dumps' binaries) run on this machine under
Wine on an Xvfb, and a gdb attached through Wine's own `winedbg --gdb`
proxy traces the game logic tick by tick and injects the player's inputs.
Every number the port's PC profile claims can then be checked against the
real thing without reading videos.

## Pieces

- `wdbg.py <nfh1|nfh2> <gdb python script> [timeout]` — the driver: Xvfb
  `:97` (800x600, the game fullscreen; windowed 1024x768 scaled the cursor
  x by 0.75 and rendered greyscale), `wineserver -p`, `winedbg --gdb
  --no-start --port 33333 <Z:\ path of game.exe>` (WDBG_CMD), the nix gdb
  (`gdb-result`, `nix-build '<nixpkgs>' -A gdb`) running the script, and
  `clicks.sh` alongside (WDBG_CLICKS: `x y wait` clicks in game
  coordinates, `key <name> wait`, `move x,y wait`, `sync 0 wait` — waits
  for the level's first tick, written by the script to
  `~/nfh-bench/wine/logs/level_started`). Hard cleanup at the end. The
  game dirs are `~/nfh-bench/wine/nfh2game` (bin + data; gamedata.bnd is a
  plain zip, repacked with `unlockall` on VK_KEY_U and `levelshot` on L in
  shortcuts.xml), the prefix `~/nfh-bench/wine/nfh`; `gameopts.py nfh2
  screen.fullscreen=true …` edits the UTF-16 gameoptions.xml in the
  prefix's Documents/JoWooD/NFH2 (loggamelogic=true keeps the game's own
  input log, below).
- `oracle.py` — the gdb script of a level run: breaks at game.exe's level
  session start (0x408014, `call fcn.00407456`) and overwrites the level
  name String ([[ebp+0xc]]+4 = {vtable, begin, end}; the names are all five
  characters: ship1 cn_b1 cn_c2 cn_c1 cn_b2 ship2 in_b1 in_c1 in_c2 in_b2
  ship3 me_c1 me_c2 ship4) with WDBG_LEVEL, so the menu walk is always
  title (300,300), START GAME (283,314), play (745,550); then hooks
  GameLogic.dll (relocated — its base from winedbg's `loads DLL` line):
  the level tick fcn.10044234 (12 a second, no slowdown measured: 12.06/s),
  the path finder fcn.1000a711 (its args[1] is the actor object: +4 name,
  +0x2c x, +0x30 y, +0x40 current animation — read every tick), GoTo
  fcn.1000e3e0, DoAction fcn.10002cd5 (object, action), icon fcn.100422a5
  (actor, icon), behaviour post fcn.1004000a, SHOUT fcn.1000f977; the
  String arguments are decoded on the stack and the calling step's return
  address kept. WDBG_SCRIPT is the input script (`port2script.py`, below);
  WDBG_SECS the trace length. Trace: `~/nfh-bench/wine/logs/oracle_<level>.jsonl`.
- Inputs: GameLogic is driven by messages (Loader.dll's MsgList; the
  game's own log of them is GameLogicLog00.xml in the prefix's Documents
  folder when loggamelogic is on: `<level seed=>`, the setup, `<time
  value=N/>` per tick, the player's `GoToPosMsg room= position="x/0"`,
  `UseObjectMsg name=`, `CombineMsg object= object2=`). The level update's
  loop pops each message at GL 0x10044464 ([ebp-0x14]); `oracle.py` sends
  a dummy floor click (xdotool at WDBG_DUMMY) a tick before a scripted
  input and replaces the dummy's GoToPosMsg there by a message built in
  scratch memory (VirtualAlloc through game.exe's import slot 0x452108 —
  gdb inferior calls work through the proxy): UseObjectMsg (vtable
  0x453b2c: +4 name, +8 text, refcount +0x10), CombineMsg (0x453b20: +4
  object, +8 object2, +0xc text, refcount +0x1c), GoToPosMsg (0x453b38: +4
  room, +0xc x, +0x10 y, refcount +0x18); the Strings are {vtable, begin,
  end, +0xc, refcount +0x10} cloned from a live one, refcounts preset to
  0x1000 (the game's release deletes at zero). The tick the game took each
  message at is in its own log.
- Minigames: a combination with `game=` (combine.xml; 9 of them on the PC —
  minigame/*.xml) runs the object's game action (the crayfish's `reed`,
  time 360) while GameLogic's own minigame object scores the player's
  thumb each tick (fcn.100508a1: its distance from the wobbling field's
  middle in a 1000-unit radius — 4 within 200, 3 / 2 / 1 farther, a
  penalty beyond; [this+0x18]) and accumulates it (fcn.10001b2c,
  [this+0x28]) into the progress [this+0x1c] (fcn.100507dd); the action's
  update reads it (fcn.100507f0, 100 = won, 0x10004c63) and plays `failed`
  at the end otherwise. WDBG_MINIGAME=perfect (the default) writes the 4
  at the scoring's join 0x10050a1a: a perfect player, the game's length a
  property of the data; `100` writes 100 before every read from the
  WDBG_MINIGAME_TICKS-th (36) on. Either way the item is taken by the
  combination itself (the port's `take` after its `unlock` is no PC input,
  oracle2plan.py adds it). Unplayed, the crayfish's game ran 208 ticks to
  `failed`, not the action's 360.
- `port2script.py <level> <run dir>` — the port's clicks.json (frames at 60
  a second) as the oracle's script: an item click = UseObjectMsg on the
  item's PC object (the overlay's PCApproach Woody `obj`), with an
  inventory type = CombineMsg (IT2_X -> x), a floor click = GoToPosMsg in
  the zone's PC room at pc_room_x; a take after an unlock stays a plain
  use; one message a tick.
- `oracle.py` with WDBG_PLAN=<port plan> WDBG_LEVELNUM=<n> runs the port's
  plan itself (`planrun.sh <n> <level> <secs> <tag>` wraps it; pcmap.py maps
  the legs: the item's PC object, a combination's target and minigame from
  combine.xml, a trick item's bare `use`, the neighbour's station object,
  the zone's room — the guarded / container / ground variants of a name
  are one family); the conditions are read off the trace: a take / use /
  usewith waits for Woody standing (ms0-3, or the `smile` he keeps after a
  trick's action until the next command), injects, and is done when an
  action on the object's family has run and he stands again (or declined:
  `woody decline`); park waits for his arrival in the zone's room (x range
  and floor); whenusing X for the neighbour's next action on X's station;
  await for a record paid since the item's trick; wait / until for the
  clock; a leg times out at 120 s; a take right after the item's unlock is
  done if the unlock's take happened (the PC's combination takes the item);
  `walk x y` goes to the point's zone on its PC room (pcgeo.py: the port's
  loader and overlay give the zones' walking limits, runtime/world.py
  pc_room_x the x); `usewith Ground@Zone IT_X [x=]` is a floor trick (the
  CombineMsg of the zone's room object with the item at the drop's x);
  (NFH1's GUI, game.exe fcn.004077a0 @ 0x407ae6 — a floor hit with an
  item in hand: the message carries the item at +4, the room's name at
  +8 and the click's x/y at +0x10/+0x14; the room at +4 was declined,
  the `house` background object there crashed the game, as does any
  combine on an object not placed yet — a variant before its trick);
  `whenin Role Zone` waits for the pawn in the zone's room; `activated X`
  is three seconds (the PC has no inactive objects); a tool-less `unlock`
  is the GUI's own click on a `game` object — a CombineMsg with a NULL
  second object (game.exe fcn.00408161 @ 0x40828a), which starts the
  minigame (a UseObjectMsg of the object only walks him there, one of its
  `_container` crashes GameLogic); an item's PC inventory name comes
  from combine.xml's ingredient on the object's family (IT_Wcpaper is
  level_mail's `toiletpaper`). The gate: a take / use / usewith / park /
  walk waits until no catcher stands in the target's room, none walks
  (mg*/mr*) and none is in a door pass (no state) — the port's gate reads
  its routine's ETAs instead (tests/run_tricks.py gate_open); a leg the
  plan marks `!` runs ungated, as the port runs it. WDBG_USETEXT sets the
  UseObjectMsg's text field (a probe; the GUI's own is the action's label
  or NULL for flag-2 objects — the game ignores it on takes and uses).
  Batches: `planbatch.sh <secs> <levels>` (S2) and `s1plan.sh <secs>
  <levels>` (S1) take TAG=<tag> for the runs' file names (default
  planrun) — never edit a running .sh (sh reads it incrementally: the
  TAG edit broke both running batches with a syntax error).
  The legs' outcomes go to `oracle_<level>_legs.json`, the catches
  (`woody fight` / `respawn`) are printed; the game's own log (a new
  GameLogicLogNN.xml per session) then gives the port the same inputs by
  tick (`oracle2plan.py`, `replay.sh <n> <level> <tag>`: the plan, the
  port's run, the comparison). The replay plan now comes from the
  oracle's own trace (`oracle2plan.py <n> <trace.jsonl>`: the `injected`
  events' legs at their ticks, the `sneak` legs from their `leg`
  events) — NFH1 stops writing GameLogicLogNN.xml past 99 files in its
  Documents folder, and every copy after that was a stale session's
  (the gated 106-114 and the first nocatch copies all said level_piano);
  the game's log still serves as a check of what the game accepted.
- `cmp_run.py <trace> <run dir>` — the two sides on one clock: the PC's
  station actions, icon changes, posts, SHOUTs and inputs against the
  port's routine transitions, think icon, trick count and clicks.
- `cmp_pairs.py <trace> <run dir> [--segments=<secs>] [--role=Olga]` —
  the same, paired: the inputs (equal by construction), the bubble (the
  PC's icon changes against the port's think changes, matched by value in
  order), the stations (STATION_CLIPS: the PC action on a room/object
  family -> the port's clip), the records paid, the catches — each pair
  with the port minus the PC in seconds and a mean per kind; `--segments`
  adds the actor's animation changes on both sides (the port's sprite x is
  the mobile station's, not the PC hotspot the walk timing leaves from),
  the walks and stays as blocks, the station-to-station legs (the action
  starts: free of the stay / walk boundary — the PC's action starts two
  ticks after the arrival, the port's clip at once), and the visits (the
  neighbour's GoTo targets against the port's routine items, by the
  overlay's PCApproach — the lap's order, not its timing).
- `exit_ticks.py <trace> [role]` and `pc_depart_ticks.py <n> <trace>` —
  the ticks an actor stands between a station's last animation and its
  next walk's first move, listed per station; a catch's fight is no exit.
  They are the stay's own last ticks (the last element's done tick, the
  passing steps after it, the tick of the step that sets the next ICON and
  pushes its GoTo), not a stand before the walk: until 2026-10-18 they
  were written as PCDepartTicks / PCStart `depart` and settled per level
  as the net ticks each leg lacked (calib_depart.py, calib.sh — removed
  with the keys; the frame-level replays have every untricked walk of the
  thirteen levels on its ticks without them, `tick/legs.py`). The
  walks' targets are the actor's own `goto` records: the trace's `actor`
  records name the objects (the path finder's registration), and an older
  trace is attributed by the rooms the walks end in against the targets'
  (207's Olga polls her mat's GoTo every tick and out-voted the neighbour
  by coincidence before).
  `pc_clips_from_trace.py <n> <trace> [--write]` — a station's
  PCClipSeconds re-measured where its clips are the actor's own animations
  (202's sea), each from its animation's first tick to the next's, the
  last to the walk less the exit's ticks; a waited-on clip keeps its value.
- `idlebatch.sh <secs> <levels>` runs the levels' idle laps one after
  another (Woody at his start — the catches in 203-205 and 208 spoil the
  lap); `parkbatch.sh <secs> <levels>` the laps with Woody parked
  (~/nfh-bench/plans/park/LevelN.txt: the port's auto park zone, then a
  wait) as plan runs, each replayed by the port to the clock (UNTIL) and
  paired (runs/replayN_park/pairs.txt); `s1parkbatch.sh` the same on NFH1
  through `s1planrun.sh` (the menu walk, the NFH1 log). The port's safe
  zone is not the PC's on 204, 207-209 (the PC lap or the respawn puts him
  in the neighbour's room): WDBG_NOCATCH=1 stubs the mode-1 trigger
  predicate fcn.1003f573 (`xor eax, eax; ret 0x10` at the first tick —
  tools/pcref/pc_catch_s2.py) for an idle lap with Woody uncatchable. (A
  plan run's patch is the predicate's exit instead, `CatchExit`: the
  predicate is every trigger's of the level, and a blanket "no" kept
  208's nearobj `electrify` from ever firing. Its arguments are still on
  the stack at the `ret 0x10` — the trigger's actor at esp+8, its object
  at esp+0xc, the flags at esp+0x10 — and the catch is two entries of
  generic/trigger.xml, a neighbour's `fight` on the object woody and
  Woody's `die` on neighbor / mother: a yes naming Woody on either side
  becomes a no, any other stays and is logged, `trigger`. Letting the
  `die` through had Woody in his fear at the first sighting.) When
  the ticks stall six seconds the watchdog takes a screenshot
  (stall_<level>.xwd: Season 1's FAILED screen — a catch ends a Season 1
  level, Woody's `fear` is the catch; its idle laps park him in the hall's
  wardrobe (`use Wardrobe`, ~/nfh-bench/plans/park/Level1NN.txt) where the
  lap crosses the port's park zone). The port's
  state.jsonl cadence is NFH_STATE_EVERY (10 = 6 Hz; the replays 5 = 12 Hz).
- `cmp_idle.py` — the same for an idle lap (`runtime/record.py`,
  NFH_PROFILE=pc).
- `s1_smoke.py` / `s1_probe.py` (`S1SCRIPT=s1_probe.py s1smoke.sh <level
  folder> <secs> [clicks]`) — NFH1's game.exe under the same harness: the
  game logic is in game.exe (no GameLogic.dll; the same Loader.dll
  messages and GameLogicLog, off by default — `gameopts.py nfh1
  system.loggamelogic=true`). The level's name String is on the stack of
  the session start fcn.00406970 (word 13 — the menu's level button name:
  tutorial_1 for the first), patched there (in place when the lengths
  agree, else into VirtualAlloc'd scratch — the IAT slot 0x4dc0f8 — with
  the String's begin / end repointed); the per-object factory fcn.00439fe0
  then compares it with the level class names (fcn.00413840 at 0x43a2da:
  `level_peep` ...). The level tick is the GameLogic update's call of the
  level update, 0x43b2f5 -> fcn.00439cd0 (12.1 a second measured); the
  update's message loop pops each input message and has it accepted by
  the logger (0x43b18d) and the handler (0x43b1a3 / 0x43b1bd: `call
  [edx+8]`, ecx = the message) — GoToPosMsg vtable 0x4e79fc (+4 room, +0xc
  x, +0x10 y, +0x18 refcount). The script calls take their Strings on the
  stack as GameLogic.dll's: DoAction fcn.00477f60 ([esp+8] object, [esp+0xc]
  action), SetIcon fcn.00437f70 ([esp+4] icon, ecx the actor object); the
  mover's update is fcn.0047cb50 (ecx = the mover: +0xc / +0x10 the
  target). The menu walk: the title (400,300), START GAME (414,313),
  tutorial_1 (65,116), play (750,555) — NFH1 runs 800x600 fullscreen by
  default. A catch stops the level ticks (the cutscene): a probe's floor
  clicks keep Woody out of the neighbour's room.
- A second instance: WDBG_DISPLAY=:96 WDBG_PORT=33334
  WDBG_PREFIX=~/nfh-bench/wine/nfh1pfx WDBG_LOGS=~/nfh-bench/wine/logs1
  (`wineboot -u` makes the prefix; the game's first start writes its
  gameoptions.xml) runs beside the first — `idlebatch.sh <secs> <levels>`
  runs the idle laps of Season 2 levels one after another on the first.
- `trace_*.py`, `inject*.py`, `test_call.py`, `smoke_gdb.py` — the
  experiments the above grew from (kept for their hook recipes).

## What was found on the way

frida cannot do this on Wine (the 32-bit helper segfaults inspecting the
process, the gadget crashes inside it); native gdb on the process blocks
Wine's start (wineserver uses ptrace itself); `winedbg --gdb` is the way.
`LOADING DATA` takes the level's setup messages through the loop, so the
message hooks are armed at the first tick, not before; winedbg's proxy
garbles a memory write past 32 bytes (16 a packet, read back); xdotool's
instant click falls between two of the game's 12 Hz mouse polls every
other time (the button is held 0.2 s); a Windows path in WDBG_CMD is split
on blanks, not by shlex (the backslashes). The windowed mode's cursor
scaling and greyscale come from the 32-bit window on a 24-bit Xvfb;
fullscreen 800x600 is clean. The game's own replay
(`createGameLogicFromLogFile`) exists but its trigger (the session's log
name, fcn.004037b6 case 4) was not found — the injection above replaces it.
Wine rewrites its processes' argv to the Windows paths, and once the
wineserver is gone `wineserver -k9` reaches none of them: wdbg.py's cleanup
kills every process whose environment names the prefix (475 of them had
piled up from the earlier runs, one game.exe spinning for three hours).
Woody is in the trace's `actors` from his first walk on (the path finder
hook): before it the plan runner takes him as standing. 201 (the
tutorial) runs fcn.10044234 once and then waits for the welcome box's
check mark: the idle and parked batches skip it. Its plan runs with the
box clicked by the watchdog — `WDBG_BOX="x y"` clicks that point when the
ticks have stood three seconds (201's check mark is 581 425) — and the
plan's `tutorial <message>` legs wait for the director's box of that name
(the `msg` hook, fcn.100101f3): `cd ~/nfh-bench/wine && WDBG_BOX="581 425"
WDBG_TICKS=$((330*12)) ./s2xplan.sh 201 ship1 <plan> armm1 720` (23 legs,
3222 ticks, six minutes). The cleanup's
prefix match is the whole NUL-terminated variable: ~/nfh-bench/wine/nfh is
a prefix of the second instance's ~/nfh-bench/wine/nfh1pfx, and the first
instance's cleanup killed the second's run once. A dummy click that hits
no floor sends no message: the Tick hook re-clicks the next point of
WDBG_DUMMIES while a step stays pending.

## What the first plan run found (202, 2026-10-02)

The port's replay of the PC's inputs (replay202_planrun3): the inputs
within 0.25 s (the first click 1.0 s against the PC's 0.75); the bubble
0.9-1.0 s a lap earlier in the port, growing: mat -0.02, beer -0.08,
goswim -0.19, the sea's blank -0.66, bridge -0.86, the next mat -0.88 ...
the fifth mat -3.90 — by which the port's neighbour reaches the lap-5 mat
before Woody's crayfish is placed (the PC's placed it, then caught him at
318 s; the port's usewith failed and was retried). Lap 1 by segment (PC /
port): the mat's leave to the walk 0.83 / 1.33 s; the walk mat -> shore
4.59 / 3.65 (the PC walks down from the mat's hotspot, 27 px in 0.84 s,
then right, then down to the shore; the port right then down); WaitSea
5.83 / 5.64; EnterSea 3.17 / 3.15; SeeSub to LeaveSea 8.25 / 7.97; the
sea -> rail 16.16 / 16.10 (the port stands 3.3 s at the stairs' foot and
climbs faster: the same sum). The lap-1 drift is these: -0.5 at the shore,
-0.28 in the sea, -0.1 the rest.

- `station_positions.py <n> <trace>` — where the PC neighbour stands as
  each station's action starts (the mode over his visits) against the
  overlay's PCApproach x / px, px read against the floor line of the
  level.xml room that places the object (pc_walks_s2's frame; 203's
  melons stand in groundleft, its toilet up in wallleft); a deviation of
  10 px is flagged, an action played from elsewhere flags too (204's jade
  `look`). 2026-10-03: every station of the fourteen runs matched but
  208's tricked elephant (`xt` 192 now).
- `WDBG_BARS=1` — the oracle logs a timed stay's bar (fcn.1000b154's
  object: its count every 60 ticks, its starts and falls): 214's Mother in
  her chair, 600 ticks, standing still through the neighbour's reaction
  scenes. `WDBG_GATES=addr,…` reads a step's `test al` after a call (206's
  director's pillows gate). The port's own diagnostics: NFH_LOOP_LOG (the
  once-ignore targets), NFH_DEPART_LOG (the departure records), NFH_PASS_LOG
  / NFH_CLAIM_LOG (passes, door waits).
- `jumps_report.py <pairs.txt...> [--jump=2]` — where a replay's drift
  jumps: the bubble pairs read as port-minus-PC offsets, a step of two
  seconds or more between two bubbles names the visit between them (its
  tricked reaction or the walk on) — the per-station to-do list of a
  tricked lap (205's eel: the PC's 9.25 s against the port's 21.3).
- `tricked_visits.py <n> <trace> [--write]` — the tricked visits of a
  Season 2 run measured: per trick record paid, the neighbour's stand
  around the credit (the station, the actions posted, the SHOUT level,
  the animations with their lengths, the credit's second) next to the
  item's PCUseSecondsTricked / PCCreditAt / PCShout / PCFixSeconds /
  PCShoutTail; `--write` puts the measure into the overlay where it
  differs by three ticks or more (a simple model only — not a pair, a
  linked or a compound flow; a tail under a second and a repair the
  model stands out elsewhere are left).
- `WDBG_NOCATCH=1` on NFH1 (s1_oracle.py): Woody uncatchable — the state
  function's rooms test (fcn.00436bb0: the two room objects equal, the
  neighbour's pause byte +0x78 clear, no flag 4 on either, fcn.0043c2b0)
  stores its `seen` byte at 0x436d2c; five NOPs there, and a breakpoint on
  them logs `wouldcatch` events (once a second) — a plan runs its whole
  length and every would-be catch is in the trace. `catch_report.py <n>
  <trace> <port run dir>` lines a run's catches up with the port's replay
  (the rooms of Woody and the catchers over the seconds before, whether the
  port's Woody shares a room with a catcher then); the replay must run to
  the trace's end (replay.sh UNTIL=<secs>) or the port's state is frozen at
  its last leg; the port's replay of an uncatchable run takes NFH_NO_CATCH=1
  (runtime/world.py _catch: the catch logged as `WOULD CATCH t= by` once a
  second and not played — a harness switch like NFH_NO_DEPART). Since
  2026-10-24 the stub covers the pets too: the pet update (fcn.0045bfa0)
  sets bl = Woody in the pet's room without flag 4 (0x45c0ad, fcn.0043c2b0
  at 0x45c0c2) and in its awake state (0x45c161) barks (DoAction 0x45c1d7)
  and hands the neighbour the catch (fcn.004728d0 at 0x45c280 —
  fcn.00447b70 plays Woody's fear at 0x447cff, outside the rooms test);
  PetAlarm clears bl there and logs `wouldcatch` with by:'pet'; the port's
  NFH_NO_CATCH makes AlerterFSM.can_see_woody record the sighting
  (would_catch 'pet') and return False, so a replay's pets stay quiet like
  the stubbed original's. s1tagreplay.sh does not set NFH_NO_CATCH — pass
  it in the environment.
- Clicks the Season 1 runner sends as the GUI does (2026-10-24): a
  `singleuse` object (flag 0x80 — level_DIY's valves, tatter and grinder,
  101/102's tv, 107's footstool, 108's sunshade, 110's extinguisher, 111's
  ironing board, 112's rope) gets the NULL CombineMsg: the click handler
  tests the flag (the object's virtual at +0x14 with 0x80, 0x4078fe) and
  builds a CombineMsg (fcn.00409760 at 0x407922), not a UseObjectMsg
  (fcn.004097a0 at 0x4079ed) — a UseObjectMsg only walked him there
  (113's valve clicks did nothing in every trace before). Hook(0x451de0,
  'switch') follows the level's Switch steps (fcn.00451de0 queues the
  SwitchObjects job; its two names are the class's String globals, read as
  as_string(u32(arg))) and the runner's placed set follows them, so a
  switched-in variant is no longer `unplaced` (106's tub_full, 113's
  valve_off; 113's bas/outlet still is — the water must be on). objects.xml
  separates some action attributes by tabs (`<action\tname=`): pcmap_s1
  reads them now (the old regex missed 108's honey/poison/pins/sunshade,
  109's pigkey/pins/cactus/tabasco, 101/102's tv, 107/110/111/112's
  singleuse uses), so the runner waits those actions out — before, the next
  input cancelled them (108's honey: no bees on the PC, the port fired them).
  An `auto` action's ticks are its animations' and objects.xml does not
  say them: pcmap_s1 takes them from the overlay's PCWoodySeconds sources
  ("IT_Egg <- kit/microwave egg 26 ticks", the Loader's time) — before, the
  egg of 104/106 and the fridge takes were cut by the next click 1.2 s
  later (no dirty microwave on the PC: its `dirty_microwave` trigger,
  `nearobj` once, fires at the kitchen's door pass, 101's at 107.17 as he
  reappears at x 295). Every Season 1 trace older than this is suspect;
  TAG=nocatch3 reruns them all (s1rerun_rest.sh, then 106/113/104 again). Known artefact: 109's game stops ticking at
  the teeth + tabasco combine right after his bed_sleep (227 s, WATCHDOG,
  reproducible) — the plan's last coin is lost on the oracle. The runner refuses a message on an object it does not know as placed
  (a crash on NFH1); `WDBG_FORCE_PLACED=a,b` trusts the named objects —
  113's bas/outlet is shown by the water's behaviour, no Switch step and no
  switch job, and the trap's combine lands on it (88.8 s, the shock on his
  valve run 114.3). The switch job itself (SwitchObjectsJobCallback::Do,
  0x4792c0) is hooked as `switchjob` for the behaviours' swaps.
- `WDBG_RAGE=1` on NFH2 (oracle.py Rage at 0x100447c4, the level update's
  `sub esi, [leveldata+0x28]`): the gauge once a second and at every jump.
  207's run: 20k/20k/30k for the castle's three, 30k for the board crash,
  360 a second off, the crash's peak 98 600 of 100 000 — no collapse on the
  PC either (the plan of that day; v10's pile peaks at 101 590, the run x1).
- The Trick Camera: the prefix's gameoptions.xml has NFH2's shipped
  `<ingame autoscroll="true">` — every reaction scene pauses Woody and, by
  the scene's flags, the Mother (their flag 0x100000 in the `tick` events'
  actors: bit 20), so a scripted input lands on Woody's queue and runs at
  the scene's end. A run with it off: `python3 tools/pcoracle/gameopts.py
  nfh2 ingame.autoscroll=false` before it (WDBG_PREFIX for the other
  prefix) — and back to true after. NFH1's file has it off.
- A plan variant of one level: `~/nfh-bench/wine/s2xplan.sh <level number>
  <folder> <plan> <tag> [secs]` (WDBG_PLAN, the gauge and the bars logged,
  uncatchable; `s2x207.sh <plan> <tag> [secs]` is 207's); the replay and its
  pairing as for a batch run — `UNTIL=<s> NFH_NO_CATCH=1 replay.sh 207 in_b1
  <tag>`, `s2pair.sh <tag> 207`, `catch_report.py 207 <trace> <run dir>`.
  The runner leaves Woody where his last leg ended (no park of its own), so
  an uncatchable run's would-be catches are the runner's standing about, not
  the plan's: read them against the port's replay of the same inputs. 208's
  probe `rats` (two takes in a row): the second click on the altar's game
  does nothing while the first rat is held.
- NFH1's oracle takes `WDBG_PROBE='<addr>=<expr>,<expr>;<addr>=...'`: at each
  address the expressions (the registers by name, `u32()`, `as_string()`)
  go into a `probe` event — which handler a dispatch reaches
  (`0x405f8d=eax,u32(eax+0xb0)`: the scroll message's, GFXEngine + 0x28dc0),
  what a test reads. `~/nfh-bench/wine/s1tcprobe.sh <n> <folder> <secs>`
  runs a level's plan with NFH1's Trick Camera off and on (tags tcoff,
  tcon), `s1tcprobe2.sh <n> <folder> <secs> <tag>` with it on under
  WDBG_PROBE; both set `ingame.autoscroll` back to false.
- The arms no plan reaches: a variant of a level's plan — a trick left out,
  `~/nfh-bench/plans/arms/LevelNNN_<what>.txt` — run uncatchable to the
  level's time limit, replayed and paired: `~/nfh-bench/wine/s1armq.sh
  "<level> <folder> <plan> <tag> <secs>" ...` (secs is wall time: 600 covers
  a level at the ~7.5 ticks a second of a loaded box). `replays.sh
  <level>:<tag> ...` replays finished runs on the current tree, four at a
  time, and prints each run's unpaired bubbles and its steps over half a
  second between consecutive pairs; `repair.sh <tag> <level>...` re-pairs
  without a rerun. Read a finding in `runs/replay<N>_<tag>/pairs.txt`: the
  `== bubble` section, then both sides' animations below it; an `icon`
  event's `ret` 0x47964d is a queued icon job, any other the case's own.
- What the replay takes from a trace (oracle2plan.py): the runner's injected
  legs at their ticks — but not one the original answered with Woody's
  `decline` (its `leg` event's verdict), and a bare `use` of the valve that
  ships open (113's ValveMain) as `click!`, the harness's one click.
- NFH1's runner lays the port's floor tricks by name — Ground@Zone,
  GroundMarbles@Zone, GroundSkates (the item's own zone) — as the room
  object's combination at the click's point (PlanRunner.is_floor); before
  2026-10-18 only Ground@Zone went that way and the marbles and the skates
  were never laid there. A plan's `click` is its `use`.
- `replay.sh` runs the port through `$NFH_RUN_TRICKS` where the bench sets
  one (`python3 tests/run_tricks.py` else) — the bench's wrapper keeps the
  replays off the GPU, which the box shares.
- `WDBG_TICKS=<n>` (oracle.py, s1_oracle.py) stops a run at that game tick:
  its length in game time whatever the box's load.
- The clock of a comparison. A trace's `tick` is the level's clock, twelve
  a second; the port's state rows carry the harness's `t`, real seconds —
  0.996 of the level's under the profile (`pcprofile.frame_seconds`, a
  tick 83 ms). `cmp_pairs.py` and `cmp_run.py` divide by that
  (`PORT_REAL`): read raw, a run drifted a second in five minutes and
  every lap came out "a tick short". A row every frame
  (`NFH_STATE_EVERY=1 replay.sh …`; five by default) puts both sides on
  one clock exactly — the port's frame f is the original's tick f / 5 + 1,
  a `tick` record the state before that tick's update, an event behind it
  that update's; the calls of a tick's trigger pass (the nearobj handlers')
  are logged under the tick before.
- `oracle2plan.py` replays a floor walk as the place the oracle sent him
  to — `gopc <room> <x>`, the GoToPos message's own arguments
  (`tests/run_tricks.py leg_gopc`: the mobile point that maps back onto
  that x, a place alone whatever stands there) — where the plan's own leg
  (`park Zone02`) left the point to the port's harness, 29 px off on 104;
  and under `NFH_NO_DODGE` a `take` of something already held is clicked
  all the same (the original's Woody walked to the emptied container:
  106's drawer, three times). Since 2026-12-26: a pick-up the runner sent
  again into the walk the first input had set off keeps that first input
  (210's bra: 581 and, 17 px short of the hotspot, 598 — the walk is 582's);
  a pick-up the original walked him to and never made is a `visit` where
  only his height changed too (210's octopus straight over the pool valve,
  299 / 564 to 299 / 534), its place the leg's end; a declined leg's walk
  is looked for through the twelve ticks after its verdict, and one with
  no approach of the overlay's is the place he stands at then (`gopc`
  with its height: 202's rake); and a replayed `take` of an item whose
  collider is still off walks him there at once and takes at his arrival,
  as the original's message did with the object out of sight (209's cow
  crap, `leg_take`). `pcmap.use_target` sends a search item's take to the
  family's container where the overlay names the mini-game's object.
- Clicks the Season 2 runner sends as the GUI does (2026-10-18): a bare
  `use` of a `singleuse` object (`PCMap.singleuse`: 202's pond/rake, 208's
  altar/rat, bazar/rake_primary / _secondary, bazar/fifi_primary /
  _secondary) is the NULL CombineMsg — NFH2's game.exe tests the flag
  0x80 in its click handler too (fcn.00408161, 0x408268-0x40828a); a
  UseObjectMsg had only walked him to the rakes and to Fifi, on every run
  before. 208's rake and Fifi are a pair of bare tricks, each `_primary`
  with an unseen `_secondary` twin (the same `use`, his smile after it):
  the first one made, the level's script switches the other to its twin,
  and a message on the `_primary` one walks him to a `decline` (Fifi's,
  61 ticks after the rake's) — the runner names the twin once a
  `_primary` has been used (`primaries`).
- A leg the original declined after Woody had walked to its object replays
  as that walk (`gopc <room> <x>`, his x at the decline: 214's bridge 1065,
  212's throne room 1180, 205's pond 968), and so does a plain `use` the
  runner timed out on with no action of the object in the trace and Woody
  standing at its hotspot (208's rake and Fifi); a `take` keeps the later-
  decline test (its pick-up logs no action).
- `gopc <room> <x> <y>`: the room is the one the object lies in (202's
  pond/rake is on the beach), `y` the height the original's Woody stood at
  as the walk ended (his tick records) — the walk step's check reads it
  (15 px across); the harness clicks inside the zone's box and keeps the
  oracle's place for him (`tests/run_tricks.py leg_gopc`).
- A pick-up the original never played — a `take` the runner timed out on
  whose object is a container (its pick-up is an action of its own) with
  no `take` of it in the trace, a keeper's of the guarded variant aside —
  replays as `visit <Item> <room> <x> <y>`: the item's walk with no use
  (`leg_visit`: he stands at the item's height, 214's cloth, and walks
  down from it on his next input as the original from the hotspot), the
  floor point where the walk cannot be made; a combination the original
  then played with that item gets `give <Type>` first (the injected
  CombineMsg is not checked against his pockets: 205's glasses on the
  statue, 214's cloth on the glass). A pick-up sent more than once — the
  runner's window retries — is the input before the object's `take`; the
  first earlier one is the `visit`, the rest are dropped (205's glasses:
  sent at 953 and 970, taken on 1088). Each run of a leg is read apart (208
  takes the mouse twice).
- The runner (`oracle.py`, `pcmap.py`): a container a click opens first —
  the object level.xml places unseen under the closed one, the result of
  its single-object combination (205's pond/box -> pond/box_open) — takes
  the GUI's NULL combine on the closed one, and an `autotake` one hands
  its content over with the opening (a second click on the open box is
  declined); a guarded pick-up is sent again once the keeper's `put` has
  run its ticks and the unguarded object is in the scene (205's chef: `put`
  14, shop/glasses there for his 60-tick count, every 152 ticks — an
  input 7 ticks into the put named an object not in the scene and was
  dropped); `whenzone` does not take a station action that carries the
  neighbour through another room's x range for his walk into it (205's
  ski ride along the water under the right beach).
- A replay plays the PC's minigame as the oracle did (`WDBG_MINIGAME=
  perfect`: every tick at the top rate): the harness puts the thumb all
  the way back each frame under `NFH_NO_DODGE` (206's denture machine, 70
  ticks; 209's coals, 68), where a plan's own run steers half the way.
- 205's runs: `armm1` (the plan's own, 2026-12-25 with the runner as
  above), `armnoglass` (the tube laid, the glasses never taken: the
  seeing chef) and `armearly` (the three beach tricks a lap early, the
  skis' combination declined mid-ride).

- `tick/` — the tick-for-tick readers of a replay made with a row every
  frame (`NFH_STATE_EVERY=1`), the bench under `$NFH_BENCH` (`~/nfh-bench`:
  the traces in `wine/logs1`, the replays in `runs/replay<n>_<tag>`):
  `tickcmp.py <n> <tag> [t0 t1] [--anim] [--dir=…]` the neighbour's two
  sides on one clock (the original's animation and position changes, calls,
  ICONs; the port's bubble, fire, routine state, with `--anim` its clips);
  `drift.py <pairs.txt>…` the bubble pairs' offsets in ticks and every
  change of a tick or more between two neighbours — none when a run is
  exact; `fires.py <n> <tag>` each fire step's shout call against the
  port's nearest fire, its `shout` icon and the next case's; `woodycmp.py`
  and `woodydrift.py <n> <tag> [--all]` Woody's side — his animation, room
  and place, and each door pass's start and end; `allsum.sh <n>:<tag> …`
  a line a run: the steps, the icons with no partner, the fires and the
  passes that are off. A port bubble after the trace's last tick, or after
  the original's time limit, has no partner by construction. `idle.py
  [--all] [<n>:<tag> …]` Woody's idle clips (game.exe's idle job): the
  update each clip's animation is set in and its length on both sides, and
  the start differences by the animation before it; `oracle2plan.py` gives
  a Season 1 replay the run's own draws of the two clips (`option idles
  IdleClock,IdleKnock,…`: idle1 / idle2 as the trace has them) and his
  `decline` of an input the port is not given (the leg `decline`, in the
  update the original builds the action in). Season 2's declines are
  replayed the same way since 2026-10-18, a tick behind the action's
  record (its animation is set the update after, and a Season 2 row is
  the record of its tick): the stand it ends in is what his next walk
  leaves. A replay's leg ends where the next input came during his
  trick's action (`_next_until` in `wait_until`): the original cut the
  action there (214 `armwheel`, the swiffer on the glass), and so does
  the port's click (`World.pc_cut_action`).
  Season 2 (a level from 201 on: the traces in `wine/logs`, SetIcon per
  actor, `goto` / SHOUT / credit / bar events; `tickcmp.py` takes
  `--role=Mother|Olga`, `--bars`, `--rage`): `visits.py <n> <tag>
  [--role=Mother] [--sum] [--off]` a line an icon change — the original's
  ICON, first move and arrival (the step's `goto` from the same call site
  again with no move in the two ticks after it: the tick after the last
  move — a GoTo built again on the way is not one) beside the port's bubble, `moving`
  and `using` rows, the icons aligned by name, then the credits; `legs.py
  <n> [tag]` the same by station ({difference in ticks: visits} per walk
  and per stay: a rule or a key shows as the same ticks on every untricked
  visit); `flows.py <n> [tag]` each tricked flow in the overlay's terms —
  the arrival, the credits and the SHOUT's call from it, the animations
  after it, the next ICON — beside the item's keys in ticks (what
  tools/pcref/measured_s2.json is measured with); `walks.py <n> <tag>
  [role]` an actor's walks paired by time, the start and the end — the
  original's runs of moves inside one walk of the port's are its legs (a
  door pass stands the actor between two), a run the port plays as a
  clip's part pairs with nothing, and the last line counts them: walks
  paired, off their ticks, alone on either side; a move is a tick the
  place changed with the mover's flag 0x80000 up on one side of it (an
  action's translation is none: ALLMOVES=1 counts those too), the port's
  walk the routine's `moving` rows while the pawn is under way or a run of
  the original's has no way in the scene (`pc_run`), and a pawn's own
  `walk` rows where a lesson moves it with the routine not started or a
  station's flow walks it inside the stay (a repair's walk, the way back
  after a SHOUT: its first frame is the second of the tick it moves in —
  taken for the tick's); a walk
  the trace's or the replay's end cuts pairs by its start, one over before
  the actor's first record with nothing (Olga has no
  bubble to pair; `Woody` his own — a scene's pause cuts a walk on both
  sides, and so do a back door's clips (the walk up to it and the run down
  behind it are walking: the pawn's `door_climb` and `descend`) and a tick
  the walk step's check stops (the row's `pc_stop`); his arrival is the
  last frame of his last move's tick, a state his own frame sets there
  moves from the next tick, and an
  actor the records first show under way, the moving flag 0x80000 up, made
  its first move the tick before: 201's neighbour from the bridge, its
  Woody after the welcome box); `places.py <n> <tag> <t0> <t1> [role] [--all]` the
  places tick by tick; `scenes.py <n> <tag>` the Trick Camera's pauses —
  the original's flag 0x100000 on Woody and the Mother against the port's
  `hud.frozen` rows (runtime/record.py), interval by interval, in order.
  A replay that crashed leaves its old state behind: read the legs line
  (`tail -2 runs/replays_<n>_<tag>.log`) before a gauge. The replays: `~/nfh-bench/wine/replays2.sh
  <n>:<tag> …` under `NFH_STATE_EVERY=1` (fourteen runs, four at a time,
  three minutes). `visits.py` counts a record's credit once (the original
  calls a paid record's again and adds nothing: 201's `auweh` in the
  combo), leaves out a port row with no bubble before the original's
  first ICON and a null icon that is the original's first, and takes
  several ICON calls of one tick as the last one's (210's Mother, the
  chair's icon and the bar's null icon in the tick of her re-check).
- A Season 2 replay carries the run's seed: the original writes it into
  the gamelog beside the trace (`gamelog_<folder>_<tag>.xml`, `<level
  value= seed=>` — the level's generator, runtime/pcprofile.py S2Random),
  `oracle2plan.py` puts it into the plan as `option seed <n>` and the
  port's reactions are then the run's own picks (201's last scene: the
  freakout3 of the original's run, 65 ticks).
- A variant plan can reach a leg before its object is in the scene (105's
  plan less a trick: the bowling ball's combine on kit/football sent at
  588 and 657, the piano rolling the ball in at 757). The original takes
  the message all the same — the action plays, the swap finds nothing and
  the trick is spent — which no click can do: the ball is not on the
  screen. Such a leg waits (`until <secs>` before it; plans/arms'
  Level105_m1w / m2w), and a run without the wait is no reference.

## What the plan batches found (2026-10-03 03:00)

Blind, the plans end in early catches on the original (212 at 7 s, 214 at
11 s, each Season 1 level once — a Season 1 catch ends the level): the
plans carry the port's timing and the port's predictive gate. The 206
runs never get past the lesson: the runner skips the `tutorial` leg and
the director's gates (the bag held, the pillows manipulated, the pipe
entered: TutorialPC206's b51c/b434/b28c) have not all passed on the
oracle — the neighbour waits for her second call at (550, 340) in her
room, and a probe of the Mother's sight there was his catch (2026-10-03,
the `msg` hook on fcn.100101f3 logs the director's boxes since, and
`WDBG_GATES=0x1002b4b5` the director's pillows gate). The gate failed
because the runner's next input came inside Woody's `inflate` (an `auto`
action, 37 frames) and cancelled the placement of pillows_manip at the
job's end — the two-second pose rule had taken the leg as done. The
runners wait an action's own ticks out now (PCMap.woody_ticks: time="N"
+ 2, `auto` through lap_model_s2.Data.action_ticks); a leg's `wait` is
no longer needed for that. The Season 2 runner's gate reads a catcher's
blindness off the actor's own flag word (+0x14, the `flags` field of the
tick's actors; flag 4 the hideout state the predicate skips — 206's
Mother asleep in her chair, which is no hideout object): the 206 plan
runs 18 of 18 legs since (nocatch3), its one timeout the kukidentomat:
a `game` object (objects.xml's flag) whose `use` action is the game's own
clip — the runner had sent a UseObjectMsg, which only walks Woody to it;
the GUI's click on a `game` object is the minigame's CombineMsg with no
second object (game.exe fcn.00408161 @ 0x40828a), which the runners send
for any `game` object now (PCMap.games: 206's kukidentomat, 205's duck
cage, 214's closed hatch). The runner's
live-state gate (above) keeps Woody out of a catcher's room but cannot
leave a room before the catcher arrives — 101's `park! Zone01` right after
the binoculars (101 s): the PC neighbour leaves the sofa at 100 s and is in
the kitchen 6.9 s later for the microwave's clean, the gated Woody waited
for him to stop walking and was caught standing. The port's replay of the
run (replay.sh, `s1gatedreplay.sh` on the bench) is where its neighbour is
at that second. 203's handbag and 205's duck cage: see the unlock note
above (the first run's "modal minigame" was the container use's SIGSEGV).
