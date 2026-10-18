# PC reference measurements

The PC games' neighbour routine, read off the 100 % walkthrough videos
without touching the game: the PC HUD's top-left thought bubble shows the
neighbour's CURRENT activity (coffee cup, deck chair, watering can …), so
its icon per second is his action sequence — camera-independent, unlike
tracking his sprite (the PC view pans and he is often off-screen).

- `bubble.py <video> <start> <dur> <x0> <y0> <w> <h> <out_prefix> [fps] [T]`
  crops the bubble per frame, clusters the crops greedily (24×24 RGB, L2
  threshold T≈900), writes `<prefix>.json` (t, cluster), `<prefix>_icons.png`
  (one exemplar per cluster) and prints the run-length sequence. Crops used:
  Badinfos 720p Season 1 `10 568 120 70`, Badinfos 720p NFH2 `15 548 150 65`.
- `episodes_s1.json`, `episodes_nfh2.json`: episode start/end in the two
  Badinfos videos (from ffmpeg scene cuts + the episode-selection cards).
- `laps_table.py`: the cluster→activity labels (read by eye from the icon
  sheets), the PC sequences, the lap periods, and the mobile side from the
  port's recordings (`tests/run_tricks.py` state.jsonl: the neighbour's
  `using` items) — writes the detail file behind `docs/PC_LAPS_DETAIL.md`.

The radare2 text listings live in `~/nfh-bench/pcref/r2/` (nfh1_game_text.txt, nfh2_gamelogic_text.txt and, since 2026-09-22, nfh1_gfxengine_text.txt: `r2 -q -e scr.color=0 -e asm.lines=false -e asm.comments=false -c 'aaa; pD 0x9dd3a @ 0x10001000' GFXEngine.dll`). Videos live outside the repo in `~/nfh-bench/pcref` (see its README.txt;
`yt-dlp -4` from pcnew). Results: `docs/PC_LAPS.md`.
- `laps_natural.py [--plans <dir>] [--idle <dir>] [level ...]`: the neighbour's
  natural lap (no trick fired) — writes 28 wait-only plans for the harness,
  then pairs the idle recordings' actions with PC_LAPS_DETAIL's bubble spans
  by name (docs/PC_LAPS.md, "Natural laps"; 214's CaptainWheel bubble is the
  captain's door since 2026-09-23).
- `amounts.py <video> [episode ...]`: the NFH2 trick amounts — the gauge's
  jumps per second, each labelled with the bubble activity of that second
  (PC_LAPS_DETAIL.md) and scaled to the full bar, beside the level's mobile
  AngerAmounts (the overlays in levels/pc).
- `gauge.py <video> <start> <dur>`: the PC NFH2 anger gauge (the bar at the
  left of the 720p frame) as fill % per second — its jumps are the tricks'
  amounts, its plateaus the decay (~0.4 %/s).
- `lives2.py <video> <start> <dur> <x0> <y0> <w> <h> <prefix> [T] [white|red]`: the
  PC NFH2 lives counter (top right) binarized and clustered per second — a
  cluster change is a lost life; used to find the catches in a let's play.
- `thermo.py [video]`: the Season 1 thermometer (the neighbour's anger meter,
  bottom-left): the mercury column at 10 Hz per episode, its full holds and
  full-to-empty durations — of the red part of the column only: the white-hot
  top is not red, so its "full" outlives the true one by ~2 s and its drains
  are short. `thermo_rows.py <episode>…` reads the first non-blue row instead
  and prints, per trick, the seconds the fill stays at 97 %+ and the fall in
  %/s — the 60-tick hold at 12 Hz (5 s) and 0.7 × the level's `angrytime`
  ticks over the visible tube (docs/PC_ROUTINES.md); the PC overlays carry
  the angrytime in ticks as PCAngryTime, and the profile runs the PC rule on
  it (docs/PC_FIDELITY.md §7).
- `thermo_jumps.py <episode>…`: the thermometer's jumps per episode — the second
  of every trick of Badinfos' run (game.exe fires the trick before its
  animation), the fill just before each jump and the gap to the previous one:
  the PC's own chain of a level (E06 in docs/PC_LAPS_DETAIL.md — nine tricks,
  eight bonuses). A jump within ~4 s of the tube's emptying can still be a
  bonus (the bulb holds the bar's bottom ~30 %); the HUD's bonus counter in
  a frame settles it, and in the frames Woody is the blond in blue, the
  neighbour the man in the vest.
- `pc_tricked_actions.py`: the Season 1 TRICKED objects' neighbour actions in
  seconds next to the normal object's, paired by the scripts' `If <tricked>
  of <normal>` steps (docs/PC_ROUTINES.md) — the PC plays the tricked
  object's own action (106's make_foampudding 3.17 s, not make_pudding's
  8.00) where the port stretches the tricked clip to the normal stay
  (docs/PC_FIDELITY.md, the 106 paragraph).
- `fire_sites.py [--fibers]`: every trick-fire step site of game.exe (the
  three-, four- and five-argument steps whose run is fcn.0047bd00) decoded off
  the listing by a stack emulation — name, index, flags, animation, actor —
  and, with `--fibers`, a register-valued index or flags resolved through
  radare2's analysis of the level fiber (the prologue constant of the class's
  `run`): the shout choice and the pay-before-clip sites of docs/PC_ROUTINES.md
  "The fire's tail".
- `trick_branches.py [--json out] [--cases N | --chain N | --dump lo hi] [101 …]`:
  the tricked STAND around every fire site — the level class's case chain
  (routine_order.py's walker: a switch of cases ending in yields) simulated
  with the trick in place (its variant test true, the objects a Switch or the
  repair helper takes out of the world tracked, a test kept in a class byte
  followed, the level's own helpers entered one level deep), cut at the walks
  and the bubbles: the DoActions before the fire, the five-argument step's own
  clip, the actions after it, the repair or clean (fcn.0047ae70 or the
  script's own `repair`), in objects.xml seconds — the neighbour's own actions
  (smokepipe_explosive, riphat, spit …) looked up on the `<actor>` blocks; an
  ENTER while he still occupies an object (no LEAVE since the last ENTER) is
  the step's own tick, no `enter` (0x473830: fcn.00444ad0 not null -> done;
  110's chair sat on again after the pins' repair, 2026-10-03).
  `--cases`/`--chain` print a level's cases and chain, `--dump` a code range
  with its strings. The walk-trigger handlers (the doubletakes, the slips,
  the trap) are no cases: their straight branch is read instead.
- `shout_runs.py <run> <level>` (2026-10-11): the Season 1 shout icon's runs
  (its appearance to the next icon: the tricked reaction's tail) in
  Badinfos' run, found by template, against a port run's — within 0.2 s
  over the fourteen plans since the steps after a shouting fire, a
  walk-by's own clip and the tool's walk back were read.
- `pc_pets_s1.py [--write]` (2026-10-11): level.xml's `dog` / `chili` actors
  against the remaster's Alerters — a pet the mobile has inactive or in
  another room is placed in the PC's (its GameObject active, its Transform
  at the PC x on the room's zone, the inverse of Pawn._pc1_map, its
  Alerter's Zone): 112's dog, asleep in the kitchen (the remaster's an
  unreferenced inactive Dog in the living room). VISIT_POSTS the behaviours
  a level class posts to a pet the routine visits (PCVisitPosts: 109's
  parrot, `wakeup` as he comes into the living room, `pause` before the
  feeding, `resume` after it — cases 26-28).
- `pc_reactions.py [--write] [106 …]`: the keys per mobile item out of the
  stands — PCShoutIndex/PCShoutSkip (the step's index and flag 2, the
  register-valued ones from `fire_sites.py --fibers`), PCUseSecondsTricked,
  PCFireAt, PCFixSeconds, and the walk-bys', slips' and trap's
  PCSurpriseSeconds/PCSlipSeconds/PCFireBefore — into levels/pc's overlays;
  the item -> PC object pairing is its TABLE (docs/PC_FIDELITY.md, "Season 1
  reactions"), each PC trick on the item that pays it — a station tricked
  through its DependsOn plays the dependency's stand, fire and pay
  (World._pc_trick_item), so 113's pain book and 109's chips carry the keys
  beside their hosts; an item the TABLE names is written whatever its mobile
  score (109's CornChips pays 0 on the mobile). A fixing tool's case
  (`tool`: 110's extinguisher, 111's vacuum) gives the take, the stand at
  the target, the use after the repair or of a sound tool and the give back
  (PCGrabSeconds, PCFixUseSeconds, PCToolUseSeconds, PCReturnSeconds);
  RUNTO marks the objects the class runs to (PCRunTo: the gait set to 2
  before the GoTo — 101/102's antenna, 110's extinguisher, 113's valves);
  102's laxative beer `pre`s the sofa's sit_beer (Level_Sofa's case 1, the
  round helper fcn.0046f4c0, before case 7's surprise and FIRE4);
  NEXT_CASES the class's cases after a trick played where he stands before
  the next station's walk (PCNextCaseSeconds: 105's bowling ball, cases 10
  and 11 up to the GoTo to the window); the bathroom soap's PCThenLook
  (the bowl's look after the slip while it is stuffed, fcn.0047e000);
  NEXT_TRICKED the case a tricked branch hands the class where the
  mobile's routine goes elsewhere (PCNextTricked: 108's dead flower to the
  coffee's case 3, past the can's return); PCAfterShout the case's
  steps after a shouting OBJ2 or five-argument step, which play after the
  shout (the fire's list on top of the case's sequence; PCAfterShoutFirst
  where they come before the case's repair, `after_first` over the steps'
  order; the compound arm's PCAfterShoutCompound); a walk-by's
  five-argument step's own clip before the shout (PCOwnBeforeShout: 111's
  burnt board, look_clothes); REDO_SHOUT the ReuseAfterFix
  stations whose redo runs no ICON case (PCRedoShout: the fire's shout
  icon stays over it — 104's microwave, 105's piano, 108's deck chair and
  toothbrush, 110's steak chair, 113's ladder); the skate's PCWakePet (its
  list's element before the slide posts `wakeup` to the kitchen's dog);
  ANTENNA_RUN the antenna's (2026-10-11): `discover3` (PCSurpriseSeconds),
  the run three ticks after the next case's icon (PCReactLead) and the
  handler's three ticks on arrival in PCUseSecondsTricked;
  PCPoseAfter (2026-10-11) the neighbour's animation after each of those
  parts by its key — the last record's actornextanim, else its actoranim
  (`lap_model.Level.next_anim`), the stand's in the order the fire's list
  falls behind its case's steps (before, after, the step's own clip) —
  the next mover's first move takes its `start` px from ms1 / ms3 alone
  (a full `--write` drops the hand-read keys of 107's dove, 109's pig and
  113's radiator: the key went in alone);
  END_AFTER (2026-10-04) where a flag-1 step's level class posts its own
  check StopMsg (PCEndAfter: 'rush', 'reaction' or the station whose next
  use ends it — 102/105/106's rushes, 106's towel, 112's skate, 114's hat)
  and FIXRUN 113's valve stations after the flood and the hot heater (the
  switch alone); 111's machines leave their give to the prime leg.
  2026-10-18, each from a tick-for-tick replay of the original
  (runtime/README.md "The PC profile's Season 1, tick for tick"): the
  table's `use()` takes `tail=` (the case's own instants and the class's
  job-less cases behind the repair or the fire, PCCaseTail — 107's ENTER of
  the stool he sits in, 109's cases 28 and 1), `lead=` (the ticks of the
  station's stand before the tricked list that the site's range does not
  hold: 108's lotion behind two IsVariant tests, 109's bottle behind the
  pig-out case), `redo_cut=` (PCRedoCut: the redo after the repair is the
  cases after the tricked one), `empty=` (PCCaseEmptyTricked: the job-less
  cases before the tricked arm's own list) and, with `fixwalk`, writes
  PCFixGoto and the helper's PCReactTail; PCLeavePoint also for a LEAVE the
  table names in its own parts; a closing instant behind a fire goes to
  PCCaseTail on a ReuseAfterFix station too (109's bed). A FIRE5's own clip
  named by a register is the neighbour's action of that name, with no
  record the animation's frames + 1 (trick_branches.summarise). The dry
  run (no `--write`) is what to read: `--write` still drops other tools'
  keys (105 Piano's PCRedoSeconds, 109 Pig, 113 ValveMain) — the keys go
  into the overlay by hand.
  Later the same pass: `tool()` takes `grab=` (the list's first update and
  the message step between the take and the GoTo — out of the stand's cut
  where the cut holds the take), `use_lead=` (the message steps between the
  GoTo and the sound tool's action: 110's one) and `back_tail=` (the ticks
  behind the give: the list's closing message and a job-less case the class
  passes — 111's case 23); PCGrabSecondsTricked where the tricked arm's
  list has instants of its own before the take (111's vacuum, a StopMsg).
  FIXRUN's PCGrabSeconds is the valve's whole case (the switch and the two
  instants around it). Keys read off the site by themselves: PCFixHelperGoto
  (a SWITCH before the fire brings the REPAIR's object in — the helper's
  GoTo on the point, three ticks: 114's black cups) and PCFixLeave (the
  REPAIR inside the object he entered, no LEAVE before it — the helper's
  GoTo leaves it first: 102's sawed sofa). trick_branches' `GOTO2` is the
  occupied object's LEAVE before a fire: the table names it in `before`
  (105's score, 113's ladder). Tables: REDO_GOTO (PCRedoGoto: 102's sofa,
  109's pig), REDO_AFTER_URGENT (PCRedoAfterUrgent: the sofa after the
  antenna's run, 105's piano), HOST_LEAVE (PCLeaveTricked on the station
  another item's trick fires at: 113's drill on the ladder). 112's skates
  get PCComeBackPoint and PCBreathPoint — level.xml's own positions of
  fro/outside and anc/inside, which `lap_model.Level.obj_pos` reads — and
  PCReactLead 5.
  lap_model: a case that makes its list before its test and then pushes
  the plain arm's action through the DoAction wrapper never pushes that
  list (`NOLIST` from routine_order.py before a wrapper's ACTION): no tick
  for its first update (113's heater, 55 for 56).
  pc_woody: a container's `use` is the open, the take and the step's own
  update that puts the content into his inventory (`PICK`, game.exe
  0x47ee40's state 2); a combination that opens a container goes on with
  that container's `use` — also where the remaster unlocks the container
  by a rule of its own and no field names the item (`UNLOCKS`: 108's first
  aid and the key).
  PCLeaveTricked (2026-10-11): a station with a PCIconLead (the leave the
  next case's walk job plays) whose tricked branch plays no LEAVE and has no
  redo — the leave after the tricked visit's reaction (103's mailbox, 106's
  towel). PCRedoGoto (109's pig, by hand in the overlay): the redo walks
  the case's GOTO again (case 18's catch back to case 17).
  PCNearDx (2026-10-11): a floor trick's nearobj point off where Woody laid
  it — the PC object's `neighbor` hotspot x less its `woody` one (the
  marbles' 25; the soap, the banana and the skate 0, no key), written for
  the four marbles levels alone (`near_dx`).
  `compound` (2026-10-11): the mobile's compound trick as the case's other
  tricked arm with its own fire site (114's shotgun with the cork:
  bas/gun_loaded_plugged — PCUseSecondsCompound, PCFireAtCompound; written
  for 114 alone, the key beside the others); trick_branches' twin rule no
  longer takes a variant the class tests by its own name for the
  register-held twin (the plugged gun had run down the loaded arm).
  `--runs-s2` writes Season 2's RUNTO_S2 (PCRunTo) and RETURN_S2
  (PCTrickReturn: a tricked station whose shout and repair the PC plays
  back at it after a run — 205's nailed skis, `pant` the seconds he stands
  first; 2026-09-24), both in place.
- `gamedata.py <gamedata.bnd> list|cat|grep|tags …`: the PC original's data archive
  (a plain ZIP of XML and TGA: per level `level.xml`, `objects.xml`,
  `tricks.xml`, `anims.xml`, `trigger.xml`; copies in ~/nfh-bench/pcref/pc) —
  the PC side as data. It settled what the videos could only estimate
  (docs/PC_FIDELITY.md §7, "The PC's own data"): Season 1 `quota1` per trick
  = the mobile TrickScore but on 109/111/112; `angrytime` per level = the
  thermometer's drain in 1/20 s; Season 2 `rage` per trick = the mobile
  AngerAmount but on eight items, and the gauge is 80 000 rage long. The
  amounts.py readings (all 1.25× the data) are superseded by it.
- `pc_durations_s2.py [--write] <level ...>` (a key of an item of another component — a SearchItem, 202's Rake subclass — goes on that component's patch; CREDIT_IN / LINKED_CREDIT_IN -> PCCreditInClip / PCLinkedCreditInClip, a 'step' clip's record counted after the step's own ticks and a ('parts', …) clip's after the parts before its action: 210's hedgehog chair and its pole, 207's spring board and the Mother's deck chair; `scene_step_linked_reactions` -> PCSceneLinked, PCShoutLinked, PCFixSecondsLinked, PCShoutTailLinked and, where the linked flow hands on to a co-actor's fight, PCHitSeconds): the Season 2 neighbour's station stays into the overlays as PCUseSeconds per visit — the code's (`lap_model_s2.code_stays`) on its CODE levels (all since 2026-10-03 — 201's free lap after the tutorial, 206's after the pillow lesson; a PAIRS entry may give one stay per visit), and on every code level the tricked visit (`code_stays_tricked`, 2026-09-24): its stand -> PCUseSecondsTricked, the SHOUT's level -> PCShout with the repair after it -> PCFixSeconds (0 none) where the step has a SHOUT of a level the walker reads, the second its first named record pays -> PCCreditAt where no clip carries the credit, and the linked trick's variant (both tricks in the scene, or 201's crash_long step) -> PCUseSecondsLinked, PCShoutLinked, PCFixSecondsLinked, PCCreditAtLinked (the item's own record) and PCLinkedPaysAt (the linked trick's own record, 202's bridge_electrify), else the PC videos' bubble spans (docs/PC_LAPS_DETAIL.md, the first lap) less the walk the profile's neighbour takes to each station (the port's idle laps, scratchpad s2_idle_visits.json; since 2026-09-23 walked with the PC's door passes and station runs). Written for every Season 2 level (2026-09-18); the aliases pair PC bubble names with the port's uses in order, a port visit the PC never makes (209's first shoe: the PC does the Taj before the shoes) is a leading 0 — a visit the PC plays no action at, ended at once (RoutineAction.pc_zero_visit) (214's own since its handshake is the PC's, 2026-09-23); since 2026-09-23 also a station's clips at the PC's ticks (`CLIPS` -> PCClipSeconds: 202's mat, the bar over its seven sleeps, and its swim), a clip held until another role has used an item (`WAITS` -> PCWaitFor: the swim until Olga's sub, then the kid's dive and run ashore) and the tricked use's clip inside which its record pays (`CREDIT_IN` -> PCCreditInClip {clip: the record's `time` in seconds}: 202's crab and shark, 205's egg — 2026-10-04; `CREDIT` -> PCCreditAfter, the record paid at its clip's end, until the Loader's clamp was read the same day); since 2026-09-24 a clip may be `('none',)` (the PC plays nothing there: 0 s, skipped) and a wait may hold until the other role's use has begun (`at` start: 210's chair until the Mother's call and her call's job and offer after it — a `then` part `(object, action, actor)` is an action whose job posts a behaviour, to its offer's tick; 205's table until Olga is there, her table released with his play); an item in `KEEP_STAYS` keeps its per-visit stays beside its clips (205's skis: the ride's stay, the put's clip). Since 2026-09-25 (an action's behaviour is posted as its job ends): a clip `('job', object, action, actor, k)` is that action's job and the offer's tick over k clips (210's stands at her chair through her `order`); `BEHAVIOUR_AT` -> PCBehaviourAt, the seconds into a stay at which its behaviour reaches the other actor (205's `talk`, 213's `bull`); `BEHAVIOUR_AT_END` -> PCBehaviourAtEnd, after another actor's use (213's ride's `leave`); `STAYS_CODE` stays per visit read from the script where the video's pairing had split a span (213's controls, its wait none). `--code-keys <level ...>` rewrites the keys read from the code and the data alone (PCClipSeconds, PCWaitFor, PCCreditInClip, PCBehaviourAt(End), the tricked visits' keys, and the stays the code times — code_stays, STAYS_CODE, RUSH — per visit as many as the overlay has) without the idle visits the video pairing needs. Its note in an overlay's source is rewritten in place. Since 2026-10-04 also the reaction's scene (-> PCScene, the linked variant's PCSceneLinked; `lap_model_s2._scene_span`, `scene_steps` for SCENE_STEPS): [the second of the tricked stand the level's flag +0x6e rises at, where it drops — 'shout' as the SHOUT ends, 'use' as the stand ends, or a second], [] none; the runtime holds the completion on it. Since 2026-10-04 too the tricked flows' jingle records (-> PCJingleAt with PCCreditAt, the linked variant's PCJingleAtLinked, the co-actor's linked action's PCHitJinglesLinked: 207's lift; `lap_model_s2._step_jingles`): the seconds of the stand each jingle="true" record falls on, named or not, before the SHOUT (fcn.1000140b plays each on its tick, 0x10001528). TRICKED_SCENE (2026-10-04): the SCENE_STEPS flows that are the station's whole tricked visit (202's weeded rake, 205's blind chef, 208's elephant line, electrified tap and rake on the Mother's call — the handler 0x1001e50f runs their steps —, 209's fire fakir, 211's cork-less boat and cabin phone, 213's piñata) read as the lap's tricked visits (their stand, SHOUT, repair, records); an entry's fourth element 0 runs its steps without the poll rule (an absent object stays absent), a fifth 1 with the name-compare rule (`streq`: 207's board step asking for the Mother in her deck chair); a TRICKED_SCENE item with a mobile LinkedItemTrick gets its linked variant from its steps run with the linked trick's scene too (`_scene_step_events(..., linked)`, `_linked_entry` — the lap's linked loop's keys: 211's cabin phone, the kid's `crash`). The other SCENE_STEPS items' SHOUT, repair and tail (`scene_step_reactions` -> PCShout, PCFixSeconds, PCShoutTail) replace their record laugh's reaction; LINKED_PRESENT gives a linked variant's scene where the two combinations do not add up (212's full throne, 207's closed awning — the scene steps' too), SCENE_LINKED_CONT the co-actor's fight a scene step's linked flow hands on to and the handler's step after it (207's board: the Mother's `fight`, 0x100171ee), SCENE_CONT the same for a TRICKED_SCENE item's own flow (213's bull controls: Olga's fight, the hurt step 0x10037d3b's latch — the stand the controls' step, the scene held to the reaction); SCENE_PLAIN / `scene_plain` the flow a mobile tricked state plays that is no PC trick (202's laid rake without the weed -> PCPlain {stand, clip, repair, tail}); PAIRED_STEP / `paired_reactions` the reaction of a step two mobile stations share with both tricks in its scene (203's toilet -> the flush's PCPair {ToiletPaper: shout 2}) and the partner's PCPairNext (the paper's trick alone ends on its own SHOUT and repair after the flush's visit). SCENE_STEPS reads 202's shark sea from the swim step on (the per-clip swim's SHOUT 1). `--icons [--write] [level ...]` (2026-09-30) prints or writes the bubble's keys alone (`write_icon_keys`, also on --write and --code-keys): PCIconLead / PCIconClip as before, and from lap_model_s2.code_icons PCIcon (a visit's icon where it is not the mobile item's; '' none), PCIconAt (its changes in seconds into a stay) or, for a stay in CLIPS, PCIconClips (`_clip_icons`: a clip's part's icon, a tricked `_manip` variant's the plain one's, a wait's or pose's the clip before it, ICON_STEPS a step off the lap's rows — 210's chair leave under the call step 0x1001911e); a PC icon the remaster has no texture of (203's melons) is the mobile's own. CLIPS has 209's Taj Mahal since (its bar's 121 ticks — `parts` takes a ('bar', step) — and the leave's 12). PCHurtIcon from code_hurt_icons, the PC's o_hurt_n / m_hurt_n as the remaster's olgafight / being_hit (REMASTER_ICON).
- `pc_durations_others.py [--write] <level ...>`: the other actors' stands (the Mother, Olga …) from the PC data's `time` ticks of their actions, paired per level with the idle runs' stands (NFH_SCRATCH/s2_idle_others.json) in ALIAS, into the overlays as PCUseSecondsRole; and a Mother's bar in her own script (`BARS`: 214's deck chair, the sleep step's 600 ticks) as PCSitSeconds / PCSleepSeconds / PCGetUpSeconds — the chair's `enter`, the bar, the chair's `leave`; and another role's clips at the PC's ticks (`CLIPS_ROLE` -> PCClipSecondsRole: 202's Olga on her mat and at the sub, 207's Mother in the pool and her chair, 210's Mother in her chair — a spec `('ticks', n)` or a bar's ticks less so many over so many clips, `('bar', step, n, less)` — and at her call, 213's Olga on the bull); and another role's clip held (`WAITS_ROLE` -> PCWaitForRole: 210's Mother after her call until he stands at her chair); and an item's own clips while another role uses it hidden (`ITEM_CLIPS` -> PCItemClipSeconds: 205's mat under Olga). The ALIAS note stays only on a level with ALIAS stands (2026-09-24). Since 2026-10-03 208's, 209's and 211's Mother by her script (the level's script registry, GameLogic.dll 0x10011000-0x10013fff, pairs each folder's actors with their factories): `CLIPS_ROLE` her dressing room (Hide_In the room's `enter` with the step's ticks, thirty MotherRoomIdle the bar's 360, Hide_Out its `leave`), 208's Fifi stand the step's own ticks (the spec `('step',)`), 211's chair and the kid's `shout`; `ALIAS` 209's shop `use` (ROLE_LAPS 0x1001f729); `ROLE_START` a role's first station where the mobile list starts elsewhere (209's Mother at MotherStart: her ActionManager's ActionStartIndex, LoopFromStartIndex off, the wrap to 0). A spec `('part', obj, action)` reads a part of the role's lap by code (ROLE_LAPS, lap_model_s2.role_lap, the step's own ticks with it): 210's Olga — her shower's clips (CLIPS_ROLE) and the mat's own under her (ITEM_CLIPS), her list started at the mat. `--icons [--write] [level ...]` (2026-09-30): the Mother's bubble keys, PCIconRole and PCIconClipsRole, from ICON_ROLE / ICON_CLIPS_ROLE (a step's icon by lap_model_s2.step_icon, a bar's none, a branch's read by hand with its address — 210's call branch 0x10018a93). ALIAS pairs 212's waits by their rooms since (MumWaitZone4 the red bull, MumWaitZone3 the statue: the stays had been swapped).
- `music_tracks.py <video> <t0> <t1> [win hop]`: which remaster level clip (ingame1/ingame2 x normal/slow/fast) the PC video's audio plays per window, and its place in the clip — a run whose place advances with the clock is that clip playing (2026-10-04: each Season 1 episode's set, the slow clip at the normal one's place through the sneaking walks, the fast one in the alarms, the track's top at the clap's end, the jingles' holds; docs/PC_FIDELITY.md "The Season 1 music"). Needs ffmpeg and numpy (nix-shell -p ffmpeg python3Packages.numpy).
- `coins.py <level ...>`: the Season 2 coin tricks of the profile's plan against the PC combinations' `<trick>` records — the rage each pays and the records a compound fires (the amounts of the PCExtraCoin overlays); a record's `time` is a frame of its action, not the credit's moment (the `--write-ticks` carry is withdrawn); `--write-laugh` writes PCLaugh, the records' `laugh` level that picks the PC neighbour's reaction clip (the level's commonest level for an item the pairing does not reach). `--write-jingle` writes PCJingle on the stand-ins (STAND_IN: the items whose tricked flow the lap model does not read, each against its tricks.xml record) whose record carries jingle="true" on its own tick — their credit plays jingle_joke (GameLogic fcn.1000140b, 0x10001528); the read flows' jingles are pc_durations_s2.py's PCJingleAt / PCJingleAtLinked / PCHitJinglesLinked (lap_model_s2._step_jingles).
- `canon.py <level ...>`: the PC canon per level next to the mobile's data —
  tricks and values, recipes, containers, walk-by triggers, rooms, the
  neighbour's action lengths — with the multiset diffs (docs/PC_FIDELITY.md §7,
  "The canon audit").

- `routine_order.py` — the neighbour's lap of every Season 1 level read from game.exe's compiled level classes (the yield chain of each class's switch, simulated with no trick fired, isObjectPresent followed over level.xml's placement and the switches — 2026-09-23); prints the laps beside the mobile routines. Needs the radare2 listing of game.exe (`~/nfh-bench/pcref/r2/nfh1_game_text.txt`) and `exe/nfh1_globals.json`.
- `routine_order_s2.py` — the Season 2 counterpart: the chain of step functions of each GameLogic.dll level script followed with no trick fired; nine laps close (201, 203, 205, 206, 208, 209, 211, 212, 213), the polling steps of 202/204/207/214 and 210's deck chair stop the rest (`TAILS=1` shows the branches). Needs `~/nfh-bench/pcref/r2/nfh2_gamelogic_text.txt`.

- `lap_model_s2.py [201 ...]` — the Season 2 lap by code and data: the level scripts of GameLogic.dll walked symbolically along the untricked path (presence from level.xml's visible objects and the scripts' own hides, shows and switches; IsVariant, isObjectPresent and name compares evaluated; the zero flag followed; event subscriptions and polls handed over), each step's sequence timed from the data (DoAction `time` or animation frames, hideout enter/leave, the bars' ticks, message elements instant) and the walks between the steps by the code (the GoTo's Dijkstra over the rooms, the door-pass step, the walk step's one axis a tick through fcn.10009177's waypoints — `Geometry`, `walk_ticks`, `lap_estimate`). Closes 203, 206, 208, 209, 211, 212, 213, 214 and 202 (the step object's own byte, IsVariant's null test, a poll's awaited object, another actor's action by its actor's animation and a bar's shown hideout read since 2026-09-23); `code_stays` pairs the parts with the mobile routine items (`PAIRS`) — a visit whose parts span steps with the walks between them (`_visit_walks`: 206's dynamite, the bag's `take` and the reling's fishing 12 ticks apart, 2026-10-03) —, which `pc_durations_s2.py` writes for its CODE levels — and on 210, 205, 207 and 204, whose laps hand over to the co-actors' messages or wait on them, their stations once from the step the lap starts at (`OPEN_LAPS`, `LAP_START`, `LAP_BYTES`, `LAP_PRESENT`: 210's `order` handler 0x1001aecc, Fifi's tickle first; 205's play's successor 0x100251eb with the mat's `talk` armed; 207's dive's successor 0x100164ee with Olga on her mat; 204's gong's `leave` 0x10032f52, after the `gong` his own gong use sends him; 2026-09-24). Since the same day it also reads the wait element (fcn.1000ca24), a step in phases (a first pass that writes its own byte and returns: 205's mat, the `talk` then the wait) and a level's own actor record over the generic one (205's neighbor: `lookaround`), and its anims.xml parser goes tag by tag: an empty `<animation … />` or `<object … />` had taken the next one's frames (205's `putski`, 204's gong and jade dummy, 211's ladder, 209's fakir `spit`). An action's `<translation object="false">` moves the actor (`Data.translation`): the lap's next walk leaves from there (not after a step with a `leave`, whose placement is another object's), and `code_moves` hands the moves a GoTo follows to `pc_walks_s2.py` (`tx`). Since 2026-09-24: `code_moves_tricked` the move after a TRICKED visit (the station's step run again with the tricked variants of its IsVariant pairs shown in the normal ones' place: 207's crayfish splash −154, 214's pistol +95, 209's hot coal a placement, 0 — `txt`); `code_stays_tricked` that visit — the station's step run with the item's trick in the scene (`tricked_presence`: the combine.xml combinations that take the inventory the mobile TrickItem requires, their objects shown and their removed ingredients hidden) where that changes its DoActions: the stand up to its SHOUT (fcn.1000f977 / fcn.1000fede; only the station's own parts where two mobile stations share a step — 212's cliff, 203's toilet), the SHOUT's level (its last parameter, the first push: a constant or a register the walker follows through `xor`, `inc`/`dec`, `push n; pop r` and `mov r, n`), the repair after it and the second its first named trick record pays at (fcn.1000140b credits a record on the tick its `time` equals the action's elapsed count, `Data.tricks`) — per item, with `TRICKED_STEP` (a tricked variant only other steps play: 201's damaged buffet, 0x10029c4a and 0x10029a6c — with `FIGHT_OWN` since 2026-12-26 the co-actor who answers a behaviour of the flow's first parts with an action of her own and runs to him while his flow is on: Olga's `crash` on his `flirt`'s buffet_crash, PCAffectAt 5 ticks, PCHitAfter -11 from his stand's end, PCHitRun 20, PCHitSeconds 43) and `LINKED_STEP` (the linked trick's: 201's crash_long, 0x100297c5 — its second record, the first the item's own step does not name, is `linked_pays` now: `owe`, PCLinkedPaysAt 11 ticks); and the linked variant — the step run with both the item's and its mobile LinkedItemTrick's tricks in the scene (`mobile_linked`), where that changes its DoActions: its stand, SHOUT and repair, the item's own record (a record the item-only variant plays) and the linked trick's (the first it does not: `_step_records`); 201's free lap from the rail's look (`LAP_START` 0x10028f86, the trickable puddle shown). The message elements Ef82b (an object hidden, update 0x1000cf2a), Efac4 (an actor's flag, update 0x1000d037) and Ef779 (an object shown, update 0x1000ce9c) are instant (`INSTANT`), and so are the pose element (fcn.10014c5c / fcn.1000de51: the E2f40 after it is the actor's animation set, 1 at once — 207's) and the camera (Ef51a: fcn.1000f51a's flag 8 only for a nonzero last argument, and then it waits only while Woody's mini-game runs, [level+0xc] != 0 — none in a lap). Later on 2026-09-24: the tricked run starts from the scene the lap's walk has at the row (`lap_state`, `walk(..., snaps=)`: 209's shoe mat with his shoes on it); the flow past a station's step that has no SHOUT of its own is read where it goes (`TRICKED_CONT`: 'steps' — the continuation the step hands to, run in the scene after it, 204's gong 0x10032f52, 205's skis 0x10024fc2, 211's sweets 0x10030dc2 / 0x10030d0f / 0x10030b9d with `CONT_SCENE`'s objects; 'fight' — Olga's or the Mother's run to him and the generic `fight`, fcn.1000eb19, then the handler's step, 204's rickshaw 0x10032b6f, 207's shell 0x1001596a, 210's elephant 0x1001a379, 214's shower 0x1003ba90 / bouquet 0x1003b677 / pistol 0x1003b328 -> PCHitSeconds); a station tricked only on another's step (`TRICKED_VIA`: 214's wheel from the opened door, 0x1003af18); 206's rows (`TRICKED_ROWS`: the weights at row 7 with the dumbbell and Olga, the dynamite at 9 with the bag); a station whose trick is another item's (`TRICKED_BY`: 214's shower under the bucket); a flow with no SHOUT anywhere -> PCShout -1; and the linked variant's continuation (`LINKED_CONT`: 207's castle over the hedgehog's towel, 0x1001513f until the destroyed castle shows Olga's `n_lift`, then the billboard -> PCHitSecondsLinked, PCResumeHeadSeconds, PCExtraCoinLinked). `code_moves_tricked` goes per visit on a two-way station (201's soaped puddle, `txt` [200, -100]). `pc_durations_s2.py`'s `RUSH` writes the toilets' stays of 211's sweets run (the wc's `puke`, 40 ticks). Later the same day: a step object's own byte tested or written through the register the step's saved `this` is reloaded into (213's limberwall step: `mov eax, [ebp-0x10]; cmp byte [eax+0x28], bl`, 0x10038ab1 — the bull's charge) is the step's byte like `[esi+x]`'s; the show element built by hand (fcn.10014cf7, its object and room pushed by their globals' addresses) shows its object; Eebbf (the camera back, fcn.1000dc0c's vtable 0x100ab954 on the camera's update) and fcn.1000ff47 (a SET) are instant; `AUX_UPDATE` runs a level's aux-script update on each trick's scene (212: the fed parrot's shit on the ledge, fcn.10034e05); `TRICKED_ARM` / `TRICKED_ARM_LINKED` read 206's pad — the flow from the load to the shot, the Mother's fight, SHOUT and repair, the linked shot's three records (-> PCTrickArm, PCExtraPaysAtLinked) — and the harpoon's own shot (the rubber bear; the take and put visits -> PCTrickFire); `_repair_walk` adds the walk to a repair at another object (211's sign, 203's generator) — or, since 2026-10-04, from where a hideout's leave put him (212's bench: its neighbor_out, 54 ticks) — and gives its hotspot (-> PCFixDepart); `TRICKED_BY` maps 203's microphone to the generator's tights (the PC's only stage trick); a SHOUT with no repair in a step that hands over off the lap takes the next step's repair (203's generator, 212's bench, 213's washing tub; `_handover_repair`) — since 2026-10-11 with that step's icon over it (-> PCFixIcon: 203's generator step a null one, '') and in the SCENE_STEPS flows too (`_scene_handover`, against the flow's untricked next step `_scene_plain_next`: 207's board hands over to the spring's repair after the dive, 0x1001665a, and after the Mother's fight, 0x1001683b -> PCFixSeconds 6.08, PCFixSecondsLinked 7.17, PCFixDepart, PCFixIcon); `TRICKED_RUSH` reads 211's rush: the wcright record's tick in the wc's puke (-> PCToiletPaysAt) and Olga's mad and fight after the puke (-> PCHitSeconds; less the puke until 2026-09-25, when an action's behaviour was read as posted at its job's end). `Data.loader_time` gives an action record's time as Loader.dll stores it (time="N", or auto: the longer of the actor's and the object's oneshot animation less one, a loop not counted), and `Data.tricks` / `Data.jingles` its <trick> records' times clamped to it as the Loader stores them (0x10009bc9-0x10009c0a, since 2026-10-04: 202's shark, 207's spring, 208's platform, 213's bullride) and `Data.job_ticks` its DoActions job's ticks to the update that posts its behaviour (the Loader's time + 2; 2026-09-25); `Data.action_ticks` is the action's whole job since then (`job_ticks`; the actor's animation's frames first, loops counted, and a time="N" action's N until then), and `station_ticks` adds each step's own ticks to its first timed part (`step_ticks`: a tick per instant element, and the step's — 2 for a step that walks, the GoTo's done tick and the sequence's (3 until 2026-09-27, a GoTo tick before the walk that the code does not have: its first update makes the walk's first step), 1 for one at the place of the last; a step without a timed part hands them to the next). Since 2026-09-27 the walks are `walk_span` — the GoTo's jobs as the code runs them, each pushed with a first run in the tick the last is done (a movement done in its last step's tick, the pass's run back to the far floor pushed without one) — and the tricked flows are on the lap's clock (`_flow`: the flow's step its start, 2 where its row walks — `LAP_WALKS` —, each instant a tick, a continuation's steps their own starts at ('STEP',) marks; `_step_parts_split`, `_step_records`). Later that night (213's picnic): a step's event latch (fcn.10013269: the byte fcn.10013319 sets when a behaviour of the latch's name reaches the script) is taken as set where the lap passes the row as a poll (`run_step(..., latch=1)`, `_tricked_run`, `_tricked_place` — the scene's own tests left to the scene), the GoTo a step appends to its own sequence (fcn.10007a10 -> GOEL: its object and hotspot name; since 2026-10-04 fcn.10007950 too, the same GoTo with the hotspot's name empty — 208's tap, 210's chair, before their repairs —, `SCENE_AT` placing a SCENE_STEPS flow no GoTo of its own starts, `_goel_depart` the depart it leaves him at -> PCFixDepart; `HIT_FROM` a co-actor's way to him from the hideout she sits in — the route's leave to its `<actor>_out`, then her gait's movement to the point beside him (`_hit_run`, `walk_span(..., gait=)`: 204's Olga out of the rickshaw, 210's and 214's Mother out of their deck chairs — the latter after the `die` his step puts on her queue, `_busy_until` —, 214's Olga out of the shower, 207's Olga off her mat -> PCHitAfter, PCHitRun; the walk goes round him where it heads at him, `walk_span(..., avoid=)` over `Geometry.leg_avoid`: fcn.10009489's check of another actor within 15 px across and 50 along a step, the vertical step's detour 50 px beside him, its first step taken on the blocked tick), `_restore` the steps a reaction hands on to until the lap resumes (204's rickshaw repair, 214's pistol picked up and given back -> PCFixSeconds, PCFixDepart), `HIT_STEPS` her own steps before her run to the object of her action (`_hit_steps_run`: 207's Olga's wakeup and leave of her mat, then the castle's n_lift); `COMPOUND_PRESENT` the compound-tricked visit of the stations the mobile pays a second coin on — combine.xml's second combination, whose action names both records: 213's plant and tortilla -> PCUseSecondsCompound, PCCreditAtCompound, PCJingleAtCompound, PCExtraPaysAt —, timed by `walk_span(..., hotspot=)` from the position `_flow` tracks — the GO's hotspot, a leave's `<actor>_out`, the translations) and a string assigned to a local from a global's address (fcn.10009b58 after `lea ecx, [ebp-x]`); `FIGHT_BEFORE` times a co-actor's own steps between the behaviour his tricked flow posts her and her walk to him and fight (`_hit_after`: 213's Olga out of the boat and the water, fcn.1000e601's walk to 50 px short of him -> PCHitAfter); `_flow(..., actor=)` times another actor's records. Since 2026-10-03: a job a step pushes onto another actor's queue (fcn.10049216 on the actor fcn.1004ba02 found; a sequence built for it by fcn.1000aeb8 / fcn.1000ae19) is that actor's (`ODO`, `O`-prefixed events), counted for the flow's actor only where its record posts him a behaviour (`_waits_on`, `_waited`: 204's Elvis's gong and its camera); a walk from inside a hideout starts with the route's leave of it (`station_ticks` -> `route_leave`, the last row's part, LAP_LEAVES; `lap_estimate`); a step calling its next itself (`CALLNEXT`) a tick less. A builder set up for another actor (fcn.1000ee93 with an actor fcn.1004ba02 found) appends that actor's elements (`O`-prefixed; 214's pistol: the Mother's deck chair `die`); a plain 'fight' item's co-actor starts two ticks after his part posts her behaviour (`hit_after` -> PCHitAfter). A tricked visit over two steps: the first step's tricked run where it plays the same leads the flow of the step that differs (212's bench: its bar step, then the leave step's crash); TRICKED_CONT's fourth element 'stand' puts the continuation's parts before its SHOUT on the stand (204's gong's leave). `WALK_STEP_TICKS` (2): a walking step's own ticks, which the per-clip tables of pc_durations_s2.py / pc_durations_others.py add to a visit's first clip marked 'step'. The go-and-enter helper fcn.1000ea30 (2026-10-03) is its GoTo and an `EA30` element, the hideout's `enter` unless the actor is inside already (204's gong, 210's Olga into the shower, 214's Mother into her chair). `role_lap` walks a co-actor's lap as a cycle: a first round sets where the last step leaves her and what it hands on, the second is the lap's (a hideout left by the first step's walk goes on the last row). Since 2026-10-04 `_scene_span` follows a tricked flow's scene — the level's flag +0x6e the camera callbacks store first (fcn.1000d31a / fcn.1000d559 through fcn.10040137): a step holding the wrapper fcn.1000f5c9 (SET) raises it at its first element, Ef51a raises it (an `O`-prefixed one too: 204's Elvis's), the first SET or Eebbf after drops it — as (rise tick, 'shout' | 'use' | tick | None), which `code_stays_tricked` gives each tricked and linked variant ('scene', 'linked_scene'); `SCENE_STEPS` reads the flows its lap does not reach (205's egg on the table, 208's rake, 211's cabin phone, 213's bull controls). `code_places_tricked` runs a paired visit's step with the trick's own objects shown where swapping its IsVariant pairs finds no placement (`_presence_place`: 209's hot shoe, the take's PRESENT test's other branch — out of the curtain, the `burn` +70/-15), and `code_places_linked` with the linked trick's too (the open gully's `jump`, +30); `code_targets_tricked` the hotspot of the trick's own object a tricked visit's GoTo walks to where it is another than the untricked one's (214's bouquet_manip, hatch_open_manip and the bridge behind the opened captain door -> PCApproach `xt`/`pxt`). `CO_CYCLE` / `co_cycle_ticks` (2026-09-30) time a step's poll on another actor's own round that his job before it starts — 210's elephant: Fifi out of `inv` after his `put1`, her walk to the elephant's `fifi` hotspot, its `dogattack`, her walk back to his `fifi_1` and the `help` his step polls, 104 ticks (a `cycle` part, PAIRS) —, and `Geometry` reads a level's own actors' speed records after the generic ones (210's and 208's Fifi). `HIDEOUT_AFTER` (2026-09-30) gives a station whose step leaves him inside a hideout past a poll the walk does not follow the place the next route's leave puts him at (207's board: the pool's neighbor_out, 432/286 -> code_places, PCApproach `tx`/`dpx`). `ROUTE_LEAVES` keeps the leaves the next step's route plays apart from the steps' own (E6c2e), and `code_icon_leads` gives their seconds as PCIconLead (208's platform, 2.92 s); pc_durations_s2.py writes it, and PCIconClip where the station is timed per clip (207's board: the clip of the pool's `leave`, PoolGetOut). `LAP_ICONS` (2026-09-30) keeps each lap row's icons — fcn.100422a5's on the step's first run with its GoTo under way (`run_step(walking=1)`) and on the arrival's run, the icon the argument pushed first (the name fcn.1003cc45 copies is the actor's), a null one (`mov [eax], ebx` with the prologue's ebx, `and [eax], 0`) '' —; `_icon_parts` gives the icon in effect over each part ('' from a bar on until a step sets one; a route's leave, ROUTE_LEAVES — the lap's closing one too, 202's sea — under the next step's walk icon), `code_icons` the paired visits' start icons and their changes into the stay, `part_icons` the parts' for the clips of a stay timed per clip, `step_icon` a step's own. `code_hurt_icons` (2026-09-30): through a TRICKED_CONT 'fight' flow, the icon of the step the tricked station hands over to (his wait for the co-actor) and the fight's handler's (his SHOUT).
- `pc_walks_s2.py [--write]` — (since 2026-09-24, late: Woody's PCApproach carries `tx`, his own action's translation on the object — 208's chalk_sponge, -45) the Season 2 walk into the overlays: the PC rooms mapped onto the mobile zones (the geometric assignment the door graph confirms), per Transition and back door the PC pass of its door pair per pawn (`PCPass`: the `in` run, the straight movement or the enter + leave clips, the `out` run, and the x of `<actor>_in` and `<actor>_out` — `xi`, `xo`, where the floor stretches end and begin — in px of the PC scene; since 2026-09-27 `nb` where the near door's `<actor>` hotspot splits the `in` run, `ox` the run back along x where the far floor line ends short of `<actor>_out` — `xo` the clamped x —, and `jt` the job boundaries' ticks [`in`, straight, `out`]), per routine station of the neighbour, the Mother and Olga its PC object's hotspot x and height and the PC routes to the role's other stations (`PCApproach`; `STATIONS` pairs the items by the level scripts' GoTo targets — 2026-09-24: 209's Taj the shoe mat, 204's jade the jade, 205's rocket the firework; 2026-10-03 by the Mother's and Olga's own scripts: 208's Fifi bazar/fifi_primary, 209's MotherStart bazar/shop, 211's OlgaChild the kid for her and OlgaStandStill the kid for Olga; 212's ledge the cliff since 2026-09-27 (the parrot before: the GoTo's own argument was first read then, lap_model_s2 `this_k`); a station whose visits' GoTos take other objects has `x` and `px` per visit (`VISIT_OBJECTS`: 205's skis, the ride's beachleft/waterski and the put's guarded skis; 206's pad, Fifi's take at bottomleft/fifi, 2026-10-03); a visit whose step leaves a hideout departs from the hideout's `<actor>_out` (`tx` and the height `dpx`, `txt`/`dpxt` after a tricked visit — per visit where the station has several, left out where they are the untricked visits' —, `txtl`/`dpxtl` after its linked variant; lap_model_s2 `code_places`, `code_places_tricked`, `code_places_linked`, `TRICKED_PLACES`: 212's ledge from the water exit, 209's hot coal 293 px on — 2026-09-27 —, 209's hot shoe's take 69 px on, 53 up alone and 23 in the open gully), and one whose last step walks him on to another object from that object (206's dynamite, from the reling: `tx` 86, 2026-10-03); `tx`, per visit where the item has several, the neighbour's move over the station's actions when a GoTo follows them — `lap_model_s2.code_moves`, their `<translation>`s: 205's skiing −400, 209's coal walk +190), per Woody item its PC object's `woody` hotspot (`PCApproach` `Woody`; `WOODY` pairs 204 items by the inventory they give or take), per zone its PC room with the <neighbor> records' door hotspots and costs (`PCRoom`, for the runtime's path finder `world.pc_route`). Its keys are rewritten in place (2026-09-24: the writer had dropped every patch carrying them, and with them the duration tools' keys sharing a patch — 207's, 209's, 212's and 213's stays since the routes of 2026-09-23), its note too. 210's call is the Mother's chair for both roles. A station whose GoTo takes another hotspot of its object per visit has `x` per visit (`VISIT_HOTSPOTS`: 201's puddle, `neighbor` for the slip and `neighborleft` for the left slip, 2026-09-24); `txt` the tricked visit's move (`code_moves_tricked`).
- `pc_tutorial201.py [--write]` — the PC's 201 tutorial data into the overlay (`PCTutorial` on the TutorialScriptCamera, 2026-09-24): the `aux` director's texts by their code names (ship1/strings.xml's `tutorial` strings and the `content` welcome), the four waypoints and Woody's start (level.xml, in the mobile zones by PCRoom), the entry's neighbor_entry and neighbor_shout hotspots (objects.xml), the ticks of the neighbour's wheeze (`wheeze`: the generic action's job, 31 — until 2026-12-26 its frames, 30), of the open rail's repair step from its run to the look's (`rail_repair`: `lap_model_s2._flow` over 0x10029063, 22 — the repair from the tick after, the switch back in its done tick; until then the repair's job alone, 20), of his walk from the bridge to the hat and of his run from the entry to the shout spot (`entry_walk` 61, `shout_run` 22: `lap_model_s2.walk_span`), the at-object tolerance of fcn.1000e2bd (GameLogic.dll's dword at 0x100cc814, read from the DLL), the PC objects and inventory names against the mobile items. The runtime's TutorialPC201 runs the steps.
- `pc_tutorial206.py [--write]` — the PC's 206 lesson data into the overlay (`PCTutorial` on the TutorialScriptCameraNFH2206, 2026-10-03): the director's texts by their code names (ship2/strings.xml's `tutorial` strings: step1 ... step5, step2a, step3a), the starts of Woody, the neighbour (at Fifi, `laughleft`) and the Mother (level.xml, in the mobile zones by PCRoom), the lesson's actions' job ticks (lap_model_s2.Data.action_ticks: the Mother's pillow_slip 61, callneighbor 21, order 18, the chair's enter 18 and leave 22, the fart 41 with the fartbag record at 15, the fight 40; his take and give 17), the lower deck's rooms (fcn.1000ed06's step3a test), the PC objects and inventory against the mobile items. The runtime's TutorialPC206 runs the director's, the Mother's and the neighbour's steps.
- `pc_tutorial_s1.py [--write]` — (2026-10-03) the PC's Season 1 tutorials (game.exe's Level_Tutorial1 and the tutorial_2 / tutorial_3 classes) into levels/pc/Intro101-103.overlay.json: PCTutorial on the LevelScript for runtime/tutorial.py's TutorialPC101-103 — the director's messages (strings.xml by code name), the opening count, level.xml's placements, the PC doors onto the mobile doors, the markers, tutorial_1's signs (their `woody` hotspots, the nearobj triggers), tutorial_2's flower (isActorAtObject), the neighbour's GoTo points lir_sign1 / kit_sign2 and tutorial_2's count at sign 1 — and the items' PC data: PCAngryTime, Woody's PCWalkPoint at the flower, the chest, the picture and the wardrobe, tutorial_3's dog alarm (the Alerter's search and shout), the picture's look walk-by with its tut_laugh1 message step (PCFireWait) and the marbles' FIRE4 slip (PCReactLead 0, the ready list's instants in PCSlipSeconds). Its first version (earlier that day) paired the LevelScript actions' PC-build keys with the PC messages (PCDescriptions); the PC's own classes replace those actions under the profile.
- `canon.TUTORIALS` — the Intro scenes' PC folders (tutorial_1-3): `canon.pc_level`, `lap_model.Level` and `pc_walks_s1.py` (`pc_walks_s1.py Intro101 Intro102 Intro103 --write`: PCWalkRoom, PCWalkDoor, PCDoorTicks — the tutorials' scripts walk to their own points, no lap stations) take them as level keys. Since 2026-10-04 it also writes Woody's PCStart on the levels' Player (woody_start: level.xml's fro 380/218, the street's floor line, and the ticks of his start job's `start` ACTION, 10) — the start job's walk to the hall leaves from that point. Since 2026-09-30 the neighbour's too, on the Rottweiler (neighbour_start: level.xml's position — 101's `lir` 500/420, not the sofa's 335/410 — where his first case's GOTO walks from). `REACTION_TARGETS` gives PCWalkPoint to the stations a level class's cases off the lap walk to (111's carpet: case 21's GOTO lir/vacuum, case 22's lir/dirtycarpet — the latter a direct fcn.0044ac80, the GOTO step fcn.00479da0 builds and pushes, which exe_scripts.py does not list; 110's extinguisher, case 8's GOTO bed/extinguisher), `TOOL_TARGETS` a fixing tool's the point its case walks it to before its use (PCToolPoint: 110's extinguisher to bal/barbecue_burn, 0x4602f6; 111's vacuum to the carpet). `RUSH_TARGETS` (2026-10-11) the rush's: the remaster's ToiletAction item walks to the object the rush case's GOTO takes (102's, 105's and 106's toilet, 505/397; 103's first-aid kit, 415/420) — written into the item's PCWalkPoint patch by hand the first time (a full `--write` reorders the patches).
- `pc_minigames.py [--write]` — the Season 2 mini-games into the overlays: PCMinigameTicks (the `time` of the game object's Woody action, objects.xml), PCMinigameLevels (the startlevel and endlevel of its combine.xml combination, the wobble's range), PCMinigameFailed (the behavioractor of its `failed` action: the neighbour's `run` on eleven levels, Olga's `shout` on 203, the tutorial's `aux` on 201, none on 212 and 213) and PCMinigameFailedClip (the clip that actor's behaviour plays first when it is not the neighbour: 203's Olga, shout_chinese 69 frames, then eat_chinese; 2026-09-24; its `ticks` the shout's job to its behaviour's post, 70, 2026-09-25), PCMinigameFailedTicks (the `failed` job's, 10: its behaviour is posted as it ends; 2026-09-25) and PCMinigameLift (the height in level px of Woody's place for the game — the object's `woody` hotspot — above its room's floor line, the field's middle 150 px above it; 2026-09-24). Its keys are rewritten in place.
- `pc_catch_s2.py [--write]` — the Season 2 catch into the overlays: checks generic/trigger.xml's room triggers (the neighbour's and the Mother's `fight` on Woody, `position="room" type="always"`), each catcher station's PC object (the one the level script enters: its neighbor_hideout flag and `enter` action in objects.xml) and that every mask-4 call of GameLogic's flag setter outside the enter and leave steps is placed (and the one flag element of mask 4, 210's chair after the `wakeup`: fcn.1000fac4 at 0x1001902c); writes `PCHideout` per station and role — the span of the PC's flag 4 (the whole use, less the clips from a level step's clear on, back from a `set` clip, or kept `until` a later station's end), in place like the walk's keys (2026-09-24).
- `bubble_changes.py E02 [from] [length]` — the Season 1 neighbour's bubble icon changes in Badinfos' run, frame by frame at 30 fps (a 70x22 crop above the animated face): the stations' icon spans to a frame (2026-09-30).
- `lap_model.py` — the Season 1 lap by code and data: `LAPS=1 routine_order.py`'s ICON / GOTO / ENTER / LEAVE / ACTION tokens of each level class, walked at the neighbour's `<speed>` records between the objects' hotspots through the doors (standing points, `enter`/`leave` ticks), the actions at their `time` or frames; against the PC video's natural laps (docs/PC_LAPS.md). The door sum (the near `enter` plus the far `leave`) is the engine's: game.exe composes the pair as one step list (fcn.00478030) and the 110 video measures a back door at ~3 s. `-v` lists the legs; `LAP_TOKENS=<file>` caches the walker's output. `CASE_ROUNDS` (2026-09-30): a case the class runs again until a counter of its own passes its bound plays its ACTION once a round — 101's and 102's sofa, five sits (the counter at +0x14 up to 4; the pickers fcn.004707e0 and fcn.0046f4c0 choose sit, sit_remo, sit_beer by it). Since 2026-10-11 the actor's animation by name rides the lap (`LAP_ANIM=0` the old way): `ms` at the start, each action's next, a door's far `leave`'s, a mover's arrival in its facing's ms (`arrival_anim`), and a mover's first move takes its `start` px from ms1 (right) / ms3 (left) alone (`walk_ticks`' `anim`, game.exe 0x47ccce / 0x47cd88); a walk leg's text carries the animation it starts from (`WalkText.anim`).
- `pc_woody.py [--show]` — Woody's trick actions into the overlays (PCWoodySeconds by the inventory type he holds, or `use`): the PC object's action named after the item at the ACTION step's ticks, the containers' `take` (a Season 2 mini-game's container too since 2026-12-26: the game won, its handler goes on with the opened twin's `open` and `take` — 201's toolbox, 203's bag, 204's dispenser, 205's cage, 206's machine, 210's belt …), the hideouts' `enter` and `leave`, the floor's `laydown`; since 2026-10-11 a compound trick's second item (114's cork: bas/gun's `cork`) and the remaster's DirectUse whistle (114's DeskDrawer: the PC combination of the item alone names the actor, `dog` <- dogwhistle, and Woody's action of it named after the item is the step — PCWoodySeconds by IT_Dogwhistle, PCWhistlePet the Alerter of the record's behavioractor). Since 2026-10-18: PCWoodyNext beside it, his animation once each action is done — the record's actornextanim (`smile` after a trick, the object's own ms0 / ms3 / ms1 after a take, `inv` in a hideout and ms2 out of it; `--next` prints them): a Season 1 mover's first move is `start` px longer from ms1 or ms3 alone, so where he stands after his action decides the walk's ticks (runtime `Pawn.pc1_anim`). A container is its `open` (an ACTION step of two ticks at time 0) and its `take`, `use`; with nothing left in it the `open` and his `surprise`, `empty`. The pairing goes beyond the trick table now (`pc_walks_s1.woody_targets`): a combination that is no trick of the neighbour's by the inventory the mobile item takes and its room (108's poison in the can), the object of the item's own name as the oracle's runner addresses it (`tools/pcoracle/pcmap_s1.ALIASES`), WOODY_OBJECTS for the four no rule pairs; contents are compared through `canon.norm` (`superglue`, `toiletpaper`, `soil`). The script writes its own two keys in place and nothing else.
- `pc_durations.py [--show]` — the Season 1 station stays: each PC station of `lap_model.py`'s lap paired with the mobile routine item that visits it (PAIRS), into the overlays as PCUseSeconds per visit, written in place beside the trick step's keys pc_reactions.py merges into the same entries (and PCCaseGoto per visit: whether the visit opens its PC case with the case's own GOTO — the first visit of a case that walks; a split case's later visits and another item's share of it go on). Since 2026-09-30 also PCIconLead: the seconds of the leave the next case's walk plays at the station's end (lap_model.WalkLeave), after that case's icon. Since 2026-10-11 PCNextAnim: per visit (a station's last), the animation the walk after its stay starts from (the next walk leg's `WalkText.anim`); PCWhenTricked's arm carries its own (PCNextAnim, PCPoseAfter); WHEN_TRICKED's entries name their instant tick, the arm's actions, the fire's part and PCOnce (105's window after the bowling ball's kick: the gait's message back, throw_bowling and the window's shout, the next visit only). A pair may split one station by its actions over consecutive mobile visits (111's machines: the prime, use and unprime legs are give, wash, get_clothes and give, dry, take). Left to the mobile: 106's bath, 104's shaving chain. Since 2026-10-11 also PCNoIcon per visit: a split case's later visits, another item's share of it, set no ICON of their own (a shout's icon before them stays: 113's ladder drill, 114's medal box, 111's wash and dry legs).
- `routine_order.py` `LAPS=1` — prints each level's lap as tokens (`LAP <level> <n>: ICON x | GOTO obj | ACTION act + obj …`), the helpers of the class (the sofa's sit picker) descended into, the compound GoTo/DoAction helpers labelled (fcn.00479f10 GoTo+enter, fcn.0044ac80 GoTo with leave, fcn.00473e20/ea0 enter/leave, fcn.00479c70 DoAction+wait).

## pc_scripts.py / pc_scripts_check.py (2026-10-25)

`python3 tools/pcref/pc_scripts.py [levels] [--out levels/pc/scripts] [--print]`
writes each Season 1 level class as a script: per case a decision tree over
its variant tests (`test`: the call's address, function and variant;
`true` / `false` subtrees; a leaf's `next` is the case the yield resumes),
the steps as trick_branches' tokens (ACTION obj.act, GOTO/GOTOENTER/ENTER/
LEAVE obj, SWITCH [old, new], ICON, OBJ2/FIRE5/FIRE4, REPAIR, LOOKUP, OBJ3/
IFVARIANT/IFTRICKED, SUBSEQ, INV, MSG, STOPMSG), and a `steps` index by
address. Operands that came out as a stack slot or a register are read
through the globals loaded since the previous call; what stays unresolved
is listed by `pc_scripts_check.py <level> <trace.jsonl>`, which also lays an
oracle trace over the script (a step's call is the event's ret - 5) and
names the events that are no step (the steps' sub-calls and the GUI's
handlers are known; the rest are helper functions and behaviours the engine
still has to carry). The simulator's `decide` hook (trick_branches.Fiber.
simulate) is what forks the paths — the variant tests, the LOOKUP of an
object (fcn.00448bf0) and the inventory test INV (fcn.00446020: how many of
the named thing the actor holds, asked by `test eax, eax; jle` — 109's
`pigkey` gates the key board's give (case 1-2), the feed (case 19) and the
take (case 13)) and a class byte the path has not set (`mov al, byte
[esi+X]` / `cmp byte [esi+X], N` — a 'flag' test: 105's rush flag before the
piano's angry look); with those, 12 of the 14 nocatch3 traces have every case
event on a script step. Everything else in trick_branches is unchanged.

2026-10-18, the Season 2 clock (the arm runs read frame by frame,
tools/pcoracle/tick). `lap_model_s2._flow` counts a tricked flow as the
queue runs it — a step's sequence from the tick after its run (in it where
fcn.10049246 pushes it with a first run: ('PUSHNOW',), 205's rockets), the
wrapper's start as the list's first element, an instant a tick, a part its
ticks with the next element in its done tick, a flow opened by another
station's part without that part's tick —, a record pays a tick after its
action's start plus its time (`RECORD_LAG`), a bar and a wait are done the
tick after their count, a job on another actor's queue posts its behaviour
for the tick after its end (`_station_parts`); `_walk_shares` puts the
steps' own ticks in the lap's rows where the runs have them (a walk's
first-move tick and a passing step's tick end the stay before them) —
`code_stays`, `code_icons` and `code_icon_leads` read those rows —,
`VISIT_END_STEP` joins a visit's last step where the lap starts at it
(204's gong leave), `code_moves_y` gives a station's move up or down
(PCApproach `dpx`: 209's coal walk), `_handover_repair` the tick its step
runs at (PCFixIconAt), `paired_reactions` the second station's own share
of a shared step (PCPair `tricked`, `credit`, `jingles`). The generators
write seconds with six decimals (two cost a frame at 60 a second);
`pc_durations_s2.py` applies `measured_s2.json` — the keys measured on the
originals' runs where the model does not read the flow, or reads another
branch (per level and item, null removes a generated key) — so `--code-keys`
reproduces an overlay whole; a clip that opens a visit carries the step's
one tick (`CLIP_STEP_TICKS`, 'wstep' with the wrapper's start), a bar's
clips its done tick. PCDepartTicks and PCStart `depart` are gone (PCStart
`tick` instead: the tick of an actor's first GoTo where it is the first).

2026-10-18, three Season 2 additions. `pc_durations_s2.py --scene-flags
[levels]` writes the scene elements' flags alone — the third entry of
PCScene / PCSceneLinked where the flow's are not 6 (lap_model_s2.
_site_flags reads the flags argument at the call itself: fcn.1000f5c9 and
its builder twin fcn.1000ff47 take it as the earliest push, fcn.1000f51a /
fcn.1000ebbf as the one before the option byte; bit 1 = the actor named
`mother` paused with Woody under the Trick Camera) — and leaves every
other key as it stands: a full `--code-keys` rewrites stands the oracle's
runs and the hand patches have settled since (202's rail, 204's necklace,
208's platform, 212's throne, 214's pistol), so it is no longer the way to
refresh one key. `lap_model_s2.PRIMED_ARMS` / `code_stays_primed` time a
station's other arm while a priming of Woody's stands in the scene (207's
bar after the whiskey: order_drink_drunken, 9.42 s) -> the item's
PCWhenPrimed arm (written by `--code-keys`' stays). `code_places_linked`
follows a linked flow into the step it hands over to (LINKED_CONT: 207's
castle ends at the billboard's neighbor_out) -> PCApproach `txtl` / `dpxtl`
(pc_walks_s2.py, which now keeps PCStart's `depart`, the oracle's key).

2026-10-18, the second round of the Season 2 ticks. `lap_model_s2.run_step`'s
SET event carries the first element of the list the wrapper wraps — the
step's local, fcn.1000aeb8 — and `scene_pre` names the station a scene
starts in where that element is another station's part -> PCScenePre
[station, seconds] (212's throne and ledge, 203's flush, 209's hot shoe;
206's dumbbell wraps a list of its own: none). `_scene_span2` takes the
rise from the first row of the wrapped segment (the flag's tick less the
arrival's, plus one). `_handover_repair` counts the second run of a step
that pushes its list and names no next (212's bench). `code_step_leads`
gives a clip-timed station its passing step's lead (PCIconLead),
`code_stands` the stand a walk leaves from (PCApproach `ms`: the first
step's `start` px). `pc_durations_s2.py` writes PCClipSecondsTricked from
a `<clip>@tricked` entry of CLIPS (207's pool leave). `pc_walks_s2.py`
writes PCApproach `inv` (an action of the actor's on the object plays him
`inv`: the walk check passes him over), PCOrder on each pawn's component
(level.xml's order of the actors: the tick's) and Woody's object by the
tricked variant (WOODY_TRICKED: 202's rake).

2026-10-18, the third round (214 and 207 on the original's ticks). The
lap model runs a station's step in the states the tricks leave:
`FIRED_ARMS` / `code_stays_fired` its own trick played (PCUseSecondsFired:
214's closed hatch), `WHEN_FIRED_ARMS` / `code_stays_when_fired` another
item's (PCWhenFired: the shower with Olga in it), `SECOND_PRESENT` its
second trick (PCSecondTricked, the keys the runtime swaps in),
`code_passes` (with `PASS_PRESENT` where another actor makes the last
switch) the steps that build nothing afterwards (PCPassAfter {icon}).
`HIT_AT` times a co-actor's run from a station (PCHitRun alone), a third
element of a `HIT_FROM` entry her own leave list before the GoTo (207's
Olga). `runs_before` is level.xml's order: a poll's turn of the tick
(the linked flow's resume, PCExtraPaysAfterHit and PCResumeHeadSeconds).
The walker names an action of the actor's own whose object is copied from
the actor (`$self`, fcn.1003cc45 before a DO), tags a composite's children
('child': no tick of their own, fcn.1000dada) and gives a scene's drop
after the SHOUT in ticks (`shout+N`). `pc_durations_s2.py` takes 214's
pistol from the code (CLIPS, WAITS `at: inside`, CREDIT_IN; `CLIP_FLOWS`
keeps a clip-timed station's reaction keys); `pc_catch_s2.py` writes
PCHideout `clear_after` for a flag a step clears as the `enter` ends
(`clear_enter`); `pc_durations_others.py` times the Mother's bar chair by
the jobs' ticks (the sit and the get-up a tick over the job, six
decimals). `measured_s2.json` lost 214's pistol and 207's shell: both are
the code's now.

2026-10-18, the fourth round (208, 211 and 214 whole). `STEP_ARMS` /
`code_stays_arms` run a step the lap never reaches in the scene that opens
it (214's bridge: CaptainControls and CaptainWheel), `pass_after` adds the
later rows of a tricked visit that build nothing to its tail (208's
platform), a `mov dword [reg+0x3c], N` is the step's gait (('GAIT',): a
GoTo element after it runs) and `TRICKED_RUSH` reads the rush step's own
flow — `toilet_stand`, `toilet_pays_at`, `toilet_place` (PCToiletPlace:
where its GoTo element leaves him), the co-actor's `hit_after` and
`hit_run` from there; `rush_stands` the stand at each wc. A step's direct
placement (fcn.100409dd / fcn.1004ba02, fcn.10049e01, fcn.100418f6) is the
walker's ('PLACE', [object, hotspot]) — `_station_parts` moves him there
and `_place_depart` gives a scene flow's end place (PCFixDepart: 211's
boat, the ladder). A reaction's GoTo element between its SHOUT and its
repair is `_goel_walk` — where the flow left him, the element's object's
hotspot, the movement's ticks, no tick before its first move —,
`scene_step_fix_walks` for the SCENE_STEPS flows (PCFixWalk: 210's
hedgehog chair, 208's tap); `primed_flows` gives the walk back inside its
tail the same way (`tail_walk` -> the arm's PCShoutTailWalk: 210's basket
over the drained pool). `code_passes` reads the TRICKED_SCENE items too (211's
boat gone), `_after_shout` the ticks between a hurt step's SHOUT and the
repair step's run (PCHurtIcon `fix_at`). `pc_walks_s2.py`: `PASS_STEPS`
adds a route's extra step ticks to a pass's `jt` (214's captain door,
entered by the step after the one that walked him to it: 3), STATIONS has
the bridge's two and 211's toilets. `pc_durations_others.py`: a bar's clips
a tick over their jobs, `open` (the visit's first clip: job + 1) and
`route` (a hideout's leave under the next icon: job + 1) for the entries
read off the runs, `step` (job + 2) for the rest. `measured_s2.json` lost
211's sweets.

2026-10-18, 212 whole. `LINKED_ALONE` runs a station's step with the
linked item's scene and its own trick not laid (212's cliff with the boat
alone): the keys `alone…`, written as PCLinkedAlone — the linked flow's
keys for that visit. A flow's clock leaves another station's part out
(`own`); where that part is not the flow's first, the ticks that station's
lap stay has over the part's job go with it (`own.over`: the pre-ledge's
33 for the `enter`'s 25), so the ledge's arms are 8 ticks shorter and
203's toilet pair a tick or three.

2026-10-18, 202 whole. `pc_durations_s2.py`: `POSTS` (PCPostAt: a clip
whose action posts a behaviour as its job ends — the mat's `leave`,
kid_cry), a `wstep` clip is the scene's (PCSceneClip), `<clip>@tricked`
gives a clip's other seconds in the tricked visit, `ICON_AT` the icon of
the step after a clip's bar (PCIconClipAt), WAITS takes ('ticks', n);
`lap_model_s2.scene_step_leads` the steps that pass under the next icon
after a SCENE_STEPS flow (PCIconLeadTricked). `pc_durations_others.py`: a
clip over `parts` (a step's tick, an action, an instant) with `put` — the
part after which the use is marked for another actor's poll
(PCPutAtRole). `measured_s2.json` lost 202's swim: its clips and its wait
are the code's. `tools/pcoracle/oracle2plan.py` writes a `gopc` with the
room the object lies in (the overlay patch's zone, not its name's
prefix) and the height the original's Woody stood at.

2026-10-18, 205 whole. `lap_model_s2`: a tricked flow's tail takes the
lap's passing steps after the station's (PASS_TICKS, the ones with no
icon) where its step names the same next one — 205's sand lion, the
kid's rebuild step: PCShoutTail a tick; `KEPT_ARMS` / `code_stays_kept`
(PCTrickNeedsTaken): a station's arm while its trick is laid and another
item is not yet taken — the chef's step with shop/chef and shop/tube in
the scene, its flow's ticks and the walk's. `pc_reactions.py --runs-s2`:
PCTrickReturn's stand is the list's tick and the jobs' (36 ticks, 3.0 s
— it was the jobs' 35 rounded to 2.92), and it carries the run's own
hotspot (`x`, `px`: the object the continuation step's GoTo names).

2026-10-18, the probed branches. `lap_model_s2`: `nearobj_points`
(PCNearX: a nearobj trigger's object position plus its hotspot of the
actor's name, for the SCENE_STEPS flow whose scene shows it — 208's tap,
179); `_goel_walk`'s lead is the list's tick elements between the SHOUT
and the GoTo element (208's tap: its SET, 1; 210's chair: 0);
`scene_step_stands` (PCStandTricked: the flow's last action's
actornextanim where it faces along the floor — 202's and 208's rakes 1,
208's elephant line and 209's fakir 3); `scene_step_leads` runs a
TRICKED_SCENE flow's own step again where the flow names no next one
(202's rake: 2, as the mat's); `code_stays_kept` gives the arm its scene
(PCTrickNeedsTaken's PCScene: the rise at the list's first element, the
drop at the wrapper's own tick — the stay is a lap's, two ticks longer
than the list). `pc_durations_s2.py --code-keys <levels>` writes them;
it is the mode that needs no idle-lap file (the plain `--write` pairs
the video's spans against `s2_idle_visits.json` in NFH_SCRATCH) and may
reorder a level's keys with nothing changed.

2026-10-18, 206 whole. `lap_model_s2`: `TAKEN_ARMS` / `code_stays_taken`
(PCWhenTaken: a station's visits once Woody has taken an item out of its
scene — Fifi's take 14 and put 15 with the basket's blanket gone),
`LAID_ARMS` / `code_stays_laid` (PCWhenTricked on the item itself, PCWhile:
its visits of the lap its trick is in the scene for — the harpoon's put,
the switch's tick over it), TRICKED_ROWS' inner walk counted with the tick
the step runs again in (the dynamite: 186 ticks to the SHOUT, the credit
in 122, the scene's rise after the walk), a lap station's scene rising at
the wrapper's own first part where the step's sequence opens with parts
outside it (`_scene_span(first=True)`: the dumbbell, 3 ticks).

2026-10-18, 210 whole. `lap_model_s2`: `_by_first` — a co-actor's sequence
his part starts (CREDIT_BY, POST_BY) from the tick that part is done in,
after her own GoTo's walk from the hotspot of his he has put her on (the
entry's last name: Fifi from his `fifi_1` to the elephant, ten ticks and
the step's re-run — the record at 32, the `crash` posted at 122,
PCHitAfter 2.333333); `lead_after` / `lead_parts` — the visit's last row
played where he stands after the tricked flow, under the icon the next
station's step keeps (PCIconLeadTricked, PCIconLeadClip by
`pc_durations_s2.LEAD_CLIPS`: the take of the fallen Fifi, 16 ticks);
`tricked_part_icons` — the icon in effect on a part only a tricked step
plays, for the clips of a stay timed per clip (the hedgehog chair under
`deckchair`); `co_cycle_ticks` with the element's own ticks (the
elephant's round 106); `PRIMED_FLOWS` — the linked flow of a station whose
other item is primed (the basket over the drained pool: PCWhenPrimed with
the linked seconds, SHOUT, tail and the restart's PCPrimeSecondsTricked;
PCExtraPaysAtLinked for the third record). `pc_durations_s2`: the chair's
ChairLeave / ChairWakeup / the hedgehog leave by their steps' ticks, a
`job` form over several mobile clips. `pc_durations_others`: the Mother's
look loop as the bar's 182 ticks, her wait for him with no ticks after.
`pc_walks_s2`: the basket's put walks him to the diving board's hotspot.

2026-10-18, 213 whole. `pc_durations_others`: `POSTS_ROLE` (PCPostAtRole:
a behaviour another actor's clip posts as its job ends — Olga's `enter`
at the picnic boat posts him `boat`, her ride on the bull `leave` a tick
before the clip's end); a WAITS_ROLE entry takes `tick` (what follows the
held clip starts `then` after the mark: a behaviour posted in T is offered
in T + 1 and the step it names runs in T + 2 — its GoTo's first move in
T + 3, an action's first update in T + 2) and `inplace` (her script starts
on the latch, no GoTo before it: she stands where level.xml puts her);
a CLIPS_ROLE part takes `route` for the leave her next step's GoTo walks
on from. `pc_durations_s2`: `BEHAVIOUR_AT` takes ('ticks', n) (the bull's
controls post `bull` a tick in), the controls' second visit is two ticks
(STAYS_CODE), `BEHAVIOUR_AT_END` is empty — the ride's end is Olga's own
post. `lap_model_s2`: a `FIRED_ARMS` entry takes the class bytes the trick
leaves (the bull behind the wall: +0x28, `look` on the visits after: 50
ticks), `code_passes` runs a tricked item's step with its latch set (the
sunk boat's step passes with its icon: PCPassAfter).

2026-10-18, the others' clocks (the Mother's and Olga's stays, waits and
fights on the originals' ticks). `pc_durations_others`: a `bar` over
several mobile clips whose share is no whole tick is written whole too
(`TOTALS` -> PCClipTotalRole: the overlay's snap reads a share within a
frame of a tick as the tick); the dressing room's `enter` is `open` and
its `leave` `route` (208, 209), 210's and 211's chair `enter` `open`,
211's chair `leave` and toilet `leave` `route`; a WAITS_ROLE entry takes
`now` (the handler pushes its list as the behaviour is posted), `plain`
(the tricked use posts another behaviour: no release), `alt` (a behaviour
of another of his actions answered from where she waits: `item`, `skip`,
`then`, `then_tricked`) and `then_tricked`; `MUTEX_AFTER` (PCMutexAfter:
a role parked on the mobile's mutex goes on by her step's own list after
the releasing action's behaviour — 205's Olga at the table on `sun`);
205's mat clips by her `pingpong` handler's list (`wakeup` `open`, the
`leave` with the step's and the GoTo's ticks). `pc_durations_s2`:
`BEHAVIOUR_AT` 205 with the tick the post is taken in; PCHitIconLead and
PCHitMad from the model. `lap_model_s2`: `_hit_run` splits her way by the
fight's GoTo — in his room the movement is pushed without a first run and
the fight built the tick after her last move (after + 1, run moves + 1),
from another room the step runs again in his room (run moves + 2);
`_hit_steps_run` and the rush's fight (211's sweets) the same; `hit_icon`
— her fight step's icon her hideout's leave and a tick before her first
move; `hit_mad` — her own action before the run, with the two ticks to
her first move.

2026-12-26, Woody's walks (runtime/README.md "Woody's walks").
`pc_walks_s2.py`'s `WOODY` pairs a search item the mini-game opens with
the game's object — the one with Woody's `failed` beside the action that
starts the game, whose job hands on to the container's `open` and `take`
where he stands (205's shop/duckcage, 206's topleft/kukidentomat, 208's
altar/rat: the containers before, their own hotspots 86 to 172 px off
and never walked to) —, 204's rice bowl's priming item with Elvis (his
`rice_empty`; the gong before), 208's magician with amusement/fakir and
209's cow with holy_cow/cow (none before); `WOODY_FIRST` gives the object
in a station's place before its dexterity round (-> PCApproach Woody
`first`: 214's hatch_open, the carpet's); and each of his records gets
the stand his own actions on the object's family leave him in (`ms`
{action: 1 right | 3 left}, objects.xml `actornextanim`). Every input of a
run against these records: the bench's `legobj.py` (the injected message's
object, its `woody` hotspot, the overlay's x and px). `pc_durations_s2`'s
`SHOW_AFTER` gives an item the PC makes by another object's action the
seconds from the mobile clip's start to the tick it is shown — the jobs
between, each built the tick after the one before, the object `inv`
through the last (-> PCShowAfter: 209's cow crap — Woody's `gras`, 16,
and the cow's `crap` its behaviour posts, 45: 62 ticks). The rush's
model (`lap_model_s2` TRICKED_RUSH) gives the tick the wc's action posts
the co-actor her behaviour, from the action's start (`toilet_post_at` ->
PCToiletPostAt: 211's `puke`, 42 — her `mad` is built on it), and
`HIT_LEAVE_CLIP` names the mobile clip of a co-actor's leave of her
hideout before a fight where it is her own (-> PCHitLeaveClip beside
PCHitIconLead: the Mother's get-up from 210's and 214's deck chairs).

`python3 tools/pcref/pc_arms.py [levels] [--all] [--summary]` is the arm
audit of those scripts: per case, every path through its tests (IsVariant /
IsTricked / isPresent / LOOKUP / INV / a class byte) with the steps' ticks
— an ACTION, ENTER or LEAVE at the Loader's time + 2, a message step a tick
— the case it resumes in, and next to them the PC keys the overlay holds for
the port items the case's objects stand for (runtime/pcscript.Script.item).
`--summary` counts them: 173 tests over the fourteen levels, 76 cases whose
arms differ in length, 13 of those over more than one test (104's basin by
its glue and grease bytes, 107's picture, 108's deck chair by the sunshade
and the lotion, 113's main valve, 114's gun). The profile carries an arm as
a key of its own, so a case whose answers last differently beside an item
with one value is a place to read; a `?` marks a step whose object is a
slot the extraction did not resolve.

2026-10-18, the arms the variant runs found (docs/PC_FIDELITY.md "The laps
after the tricks"). pc_durations.py: `RUSH_STAYS` — a station the class
visits only on a trick's way (103's first aid, 106's toilet: PCUseSeconds,
PCNextAnim, PCCaseGoto; such a patch is the writer's own, by its source
text); `FIRED` — a visit's stay once the item's trick has fired (101's
binoculars: peep_no_binoculars); `LAP_ARMS` — a later visit of the lap
after the station's own fire and with another item's trick fired, per
visit (110's barbecue: PCUseSecondsAfterFire, PCWhenFired); `FOUND` — the
station found in the state the visit would make (113's main valve:
PCSurpriseSeconds); `BROKEN` — the station its trick left broken (107's
statue: PCUseSecondsBroken); `VISIT_RESET` — the per-visit list starts
again after the item's fire (107's painting); `WHEN_TRICKED` takes a
sixth element, the arm's lead ticks (108's deck chair under the closed
shade). pc_reactions.py: `NEXT_TRICKED` 101's sofa onto itself;
`RUSH_NEXT` — the case after a station visited as a rush (108's
toothbrush -> the coffee); `REDO_ICON` — the ICON a case queues behind its
repair (104's microwave). Both writers are idempotent on the fourteen
overlays (run twice, no difference).
