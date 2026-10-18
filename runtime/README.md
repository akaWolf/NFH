# Runtime

A reimplementation of the game's rendering model, running off the exported level
JSON and the extracted PNGs. Python + PySDL2 over the system SDL2.

```sh
NFH_TEXTURES=/path/to/pngs python3 runtime/viewer.py levels/s1/Level101.json
```

Click to send Woody there. Keys: arrows pan · `F` follow camera · `[` `]`
previous/next level · `Z` zone overlay · `Space` pause · `S` screenshot ·
`Esc` quit. Add `--shot=out.png` to render one frame headless
(pair it with `SDL_VIDEODRIVER=offscreen`).

## What it reproduces

Two draw passes, because the game itself has two — see `docs/GAMEPLAY.md` §8.

**World-space quads** go first. The level backdrop and a handful of static item
overlays are ordinary Unity `MeshRenderer`s on the built-in 10×10 Plane, laid
into XY and scaled, so their world size is `10 × (scale.x, scale.z)`. Level101's
backdrop works out to 14.28 × 7.36 units with the `house01` texture.

**Screen-space sprites** go second. Every animated object blits a frame of its
sheet with `Graphics.DrawTexture`, positioned by projecting its world transform
and offset in design pixels:

```python
sx, sy = camera.world_to_screen(x, y)          # ortho size 3, then H - y
scale  = screen_h / 600.0                      # 800x600 design resolution
dst    = (sx + (ctrl.dx + anim.dx) * scale,
          sy + (ctrl.dy + anim.dy) * scale,
          anim.OriginalWidth  * scale / anim.SheetColumns,
          anim.OriginalHeight * scale / anim.SheetRows)
```

Ordering is the `GUIDepth` enum, not z-sorting: higher value draws further back.

## Coverage

All 31 levels of both seasons render with every sprite placed and no missing
sheet — 684 sprites in total over the 37 exported scenes (600 item
controllers, 84 pawn controllers):

```
Level101  drew 17/17 sprites; missing sheets: 0
...
Level214  drew 22/24 sprites; missing sheets: 0
```

39 of them have no CurrentAnimation after Start and 22 are hidden, so a
load-time shot legitimately draws fewer than it holds — L202 draws 18 of 19,
L207 27 of 29, L211 24 of 26 (see "IdleNormal == 'NONE'" below; the earlier
"546" counted only the controllers with a resting pose, and the six sleeping
pets that draw their `SleepSequence[0]` instead of an idle). Sprite counts
vary a lot by design: Level213 has 36, while Level201 has 8 because that
level paints most of its scenery into the backdrop instead.

## Things that bite

- **Transforms nest.** A door parented to a zone stores a local position;
  `tools/export_level.py` composes the chain and emits `world_position`.
- **Doors name their idle differently.** `Door` uses `IdleAnimation`, every other
  `Item` uses `IdleNormal`. Reading the wrong field silently selects animation 0,
  which for a door is "Woody walks through it" — the whole level then shows
  Woody standing inside every doorway. And every pass animation must end in
  `ReturnToIdleAnimation` (`Door.OnAnimationEnded`, Door.cs:155-197) — without
  it the door parks on the last stale frame of the walk-through.
- **Flat extraction collides on base names.** All three HUD face strips ship
  an `idle_0000`; `Resources.Load` disambiguates through the ResourceManager
  container (class 147: path → PPtr). `tools/extract_gui.py` walks the
  container and writes those textures with the full path flattened into the
  name, and the HUD loads faces by `HUD.LoadTextures`' base paths
  (HUD.cs:349-352) — before that, both portraits drew from one mixed pool and
  flickered through each other's frames.
- **Woody enters the level.** `Woody.Start` parks him at `Level.StartLocation`
  (the street zone named by `StartZoneName`) with input locked
  (Woody.cs:187-192); after the title cards (not modelled) the 0.5 s
  `EntranceTimer` runs out and he walks to `Level.EntranceLocation`
  (Woody.cs:223-229, Level.cs:199-208) — crossing the front door, which is
  the entrance the player sees. Arrival unlocks the input
  (`OnFinishedEntrance`). The `LevelLocations` teleport alone leaves him
  standing mid-room. Season 1 only: the S2 levels serialize
  `Pawn.FinishedEntrance` TRUE — no walk-in, `StartGame` plays the
  `Entrance` greeting in place (see "The final audit").
- **`IdleNormal == 'NONE'` means "no CurrentAnimation yet", not "not a
  sprite"**. Every active `ItemAnimationController` with loadable sheets is a
  sprite; one whose resting pose is NONE starts with no current animation
  (`Sprite.current is None`) — the controller exists from Start and OnGUI
  draws and refreshes nothing until the first play
  (AnimationControllerBase.cs:172-189; `Item.Start → PlayIdleAnimation →
  PlayItemAnimation(NONE)` is skipped, TrickItem.cs:1018-1050). 121 item
  controllers live that way: every S2 SearchItem's Full/Empty look, the
  ElectricTrap spark loop, the washing machine, the gramophone, L107's
  drawing... An earlier rule ("giving it a sprite draws the wrong thing")
  came from drawing frame 0 at load; the fix is the null current animation,
  which is also what keeps `SetObjectHidden(false)` from drawing anything on
  such an item. An `Alerter`'s `Start` plays the `SleepSequence` instead of
  an idle. `Sprite.hidden` is the other flag — `AnimationControllerBase.Hidden`
  (SetObjectHidden, HideWhenNotAnimating), which also freezes Refresh.
- **Sheet names are `Resources.Load` paths**, so some contain a subdirectory or
  a duplicate-asset suffix (`Closed/closeddoorback_ms`, `trashcan_ms (2)`). The
  texture cache tries the raw name, the flattened one, the basename, and the
  sanitised one.
- **The sheet is `BaseAnimationPath + TextureFileName`, and `TextureFileName`
  is sometimes empty** — then the base path *is* the asset, e.g.
  `Textures/NFH2/Items/WaterPuddle/W_Water_Puddle` + `''`. Only 76 of 12374
  animations do this (68 of them in Season 1), and treating an empty name as
  "no sheet" drops those objects silently: Level201 rendered 4 sprites instead
  of 8, and nothing reported an error.

## Movement

Speed is not a single number. `ProcessMovement` does
`position += Velocity * dt * Speed`, and `WalkOnPath` sets
`Velocity = direction * ForceMagnitude` for a mostly-horizontal move or
`* DoorForceMagnitude` otherwise, with the Running variants during an urgent
move and `SpeedSneaking` in place of `Speed` while sneaking. So the
neighbour walks at `1.25 x 0.7 = 0.875` units per second — and Woody, whose
plain click is an urgent move (`IsInUrgentMove = !Sneaking`, Woody.cs:858-861
→ the Running magnitudes, Pawn.cs:961-975), runs at `2.5 x 0.8 = 2.0`; only
the sneak toggle gives the `1.25 x 0.8 = 1.0` walk. (The reference footage
measures 1.99–2.06 u/s, docs/audit/verified/pass5_video.md.)

The order inside `ProcessMovement` matters as much as the numbers
(Pawn.cs:855-880): `WalkOnPath` runs first — it may snap the x onto a
crossed target and hand the move to `MoveToItem` or `MoveToDoor` — and
only then does the position integrate `Velocity`. `Velocity` is a field
that outlives the frame: `TakeNextStep` (cs:1052) and `TryUseItem`
(cs:1795) zero it, the entries of `MoveToItem` and `MoveToDoor` do not.
So on the frame a climb begins the walk's last velocity lands once more
— Woody snaps onto the SoapChest's x and then overshoots it by one step,
climbs there, and the `MoveToItem` call after `TryUseItem` snaps him
back (cs:1735-1738). The climbs themselves take the Running door
magnitude while in urgent move, exactly as the walk does (cs:1404-1411,
1430-1437, 1771-1778): at `1.6 x 1.0` Woody climbs 0.0267 units a frame.
`Pawn.tick` keeps that shape — `_walk_on_path` settles `Pawn.velocity`,
the integration follows — and the running original, traced through
`tools/livediff`, agrees with it on every frame of that walk.

Walking limits are `Zone.PlayLeft` / `PlayRight`, set in `Level.Start()` from
`ZonesPlayLeft` / `ZonesPlayRight` as deltas either side of the zone's x — not
the collider box, which is only for containment. Zone03 of Level101 spans
[1.15, 6.25] as a box but only [1.70, 5.70] as walkable. `AdjustEndMoveInZoneArea`
clamps a free click to that range, but `BuildPathToItem` drops the clamped step
and appends the item's own `TargetLocation`, so routine targets are never
clamped — the binoculars at 6.30 stay reachable.

An action is "at place" per `Item.IsAtUseRange`: same zone, and within the
item's own `UseDistance` of `GetMoveLocation` — which offsets the stand-point by
`DeltaOlgaLocation` / `DeltaMotherLocation` for those two and is plain
`TargetLocation` for Woody and the neighbour. The `MaximumPawnDistanceToAction`
field on the action is not that check.

A door's animation controller is found the way `Item.Start` finds it —
`GetComponentInChildren`, so the door's own object or a child; 116 of the 354
doors keep it on a child, where matching by position would have guessed.

`world.py` adds the parts of §3 and §8 that make Woody walk. Click anywhere:

1. `zone_at(x, y)` finds the destination zone.
2. `find_path` is BFS over the door graph — the game's Dijkstra uses a flat cost
   of 1.0 per hop, so the two agree.
3. Each hop becomes a step: walk along x to the door, transit, continue.

A transit is the interesting part. The door sheets (`W_Door_Right_Enter` and
friends) already contain the walking character, so the game **hides the pawn and
animates the door**. Passing one is:

```
walk to door.x  ->  SetHidden(true)                     # every pawn hides
                    sourceDoor.play(<role>...Leave)     # both doors animate
                    farDoor.play(<role>...Enter)        # AT THE SAME TIME
  farDoor Enter ends:
                    warp to farDoor.position + DoorDistanceDelta
                    zone = farDoor.Zone, unhide
                    pawn.playLooping(farDoor.ExitAnimation)
  sourceDoor Leave ends:  nothing (frees the door)
```

This is `Pawn.MoveToDoor`'s portal branch verbatim: `PlayDoorLeaveAnimation(
TargetDoor)` and `PlayDoorEnterAnimation(TargetDoor.LinkTo)` fire together, and
the teleport hangs off `OnDoorEnterAnimationFinished` — the far door's Enter.
**Leave belongs to the departing side, Enter to the arriving side**, and
`PlayDoorLeaveAnimation` calls `SetHidden(true)` unconditionally, so the
neighbour hides during transit exactly like Woody (the `is Woody` guards touch
the same flag again). `ExitAnimation` is an `AnimationState` and loops on the
*pawn*; enter/leave are `ItemAnimationState` and belong to the doors. A door
occupied by another pawn (`IsOtherPawnPassing`, either side) makes the arrival
wait standing.

Under the PC profile a Season 2 hop keeps these steps and takes the PC pass's
timing instead (`Door.pc_pass` from the overlays, `Pawn._pc_hop_steps`,
`docs/PC_FIDELITY.md` "Season 2 walks"): the plain step to the near door
stands out the PC's run up to its `<actor>_in`, the complex steps through the
transfer last the straight movement's ticks whatever the mobile path's length
(the zone flips at `<actor>_out`, as the PC's room pointer does), and the next
step stands out the run down to the far floor; a back door's climb, strips and
descent last the same runs and the doors' `enter` / `leave` clips. A stretch of
floor between two points the PC data places — a station's hotspot, or where its
actions' `<translation>`s leave the actor (205's skis 400 px left), a door's
`<actor>_in` or the far `<actor>_out` — lasts the PC's |dx| at the gait's record,
whatever the mobile scene's length between the same two points
(`Pawn._pc_floor_marks`: 205's mat to the table is 359 px, 3.75 s, where the
mobile scene has 2.1 u); one the scene has next to no length for (under twice
the walk's arrival distance) stands its ticks out (`Pawn._pc_floor_pace`,
since 2026-09-30: 207's start, 78 px where the scene has 0.04 u). Each such
piece — a hop's straight part, a floor stretch, a timed step (the run down
from a station) — walks the mobile path still left to its end's arrival test
(`Pawn._pc_rest`: each step straight at its target from where the last one's
test let the pawn go) over its PC seconds still to run, counted on its
walking frames, a frame per step early, and holds the rest at its end with
its strip kept (`Pawn._pc_aim`, since 2026-10-10; Season 1's legs the same
way, `Pawn._pc1_pace`): one pace over the whole mobile length had ended each
piece the arrival distance short and spent a frame on each step's arrival
test — a frame or so a piece either way, but a stretch the scene has little
length for lost most of its ticks: 210's run to her chair 56.8 ticks against
the code's 59, its last stretch 147 px over 0.034 u of the scene, which the
call's 0.01 u use distance cut to 6.4 of its 9 ticks; the run is the code's 59
since, piece by piece (2 + 13, the door's `in` run 7 + 2, the stairs 22, the
`out` run 3, 9 + 1). A pair is held from the moment a pawn's pass starts
at its near door until the far room is reached (the PC door-pass step's flag 8
on both doors, pushed once the route's movement to the door's `<actor>` hotspot
is done; `Pawn._pc_claim_marks`): the next pawn stands at the door until it is
free (since 2026-10-04; at its stretch's start before) — its `in` run's part
down or up to that hotspot (`nb`) stood out first, the rest once the pair is
its own (since 2026-09-30; the whole run after the wait before; on the two
back doors whose hotspot sits up the climb, 211's for him at `nb` -80 and
213's for Olga at -55, the pair is taken where the climb reaches it,
`Pawn._pc_climb_claim`) —, and the mobile's IsOtherPawnPassing waits give way
to it. The routine stations and Woody's items
add the PC's runs up or down to their hotspots (`Item.pc_approach`), and every
walk between rooms takes the PC path finder's route (`world.pc_route` over
`Zone.pc_room`, from the station's hotspot or the pawn's x on the floor line;
`Pawn._pc_station_route` keeps the precomputed station pairs, which it
reproduces) — the mobile's `Level.find_path` stays for the mid-stairs reroute
from GoZone. No step is added or removed, so the step counts the mid-stairs
reroutes read stay the mobile's.

`AnimPlayer` mirrors `AnimationControllerBase`: an animation ending pulls the
next from the queue, and the queue draining fires the callback — which is what
ends the owning action. Walk direction comes from the dominant axis of the
movement vector, and the stand pose keeps the last facing, as `Pawn` and
`PawnAnimationController` do.

Every zone of all 28 playable levels is reachable from Woody's start. The three
intro scenes are not — they are cutscenes, and two declare no Woody zone at all.

Under the PC profile a door's pass puts the pawn in the far room as its
clips start (game.exe's door step places the actor at the far door's
point, 0x474590), so a path given in mid-pass is built from the far room;
`Pawn._route` then leaves the door step running and the pass's enter clip
(`_enter_played`) walks the new path — replacing the step had left Woody
hidden and `is_warping` for good, out of the catch's sight.

## The neighbour's routine

`Routine` in `world.py` is `ActionManager` from §4: a cyclic list of actions,
each naming an item. Starting one walks the pawn to `item.TargetLocation`
(`position + DeltaLocation`) and then plays the item's use sequence on the pawn.
`Duration` is 0 almost everywhere, so **the animation sequence is the action** —
it ends when the sequence drains.

Level101's routine is two actions. The neighbour walks to the sofa, plays
`SitDown → SitLoop → SitRemote → SitLoop → SitRemote → SitLoop → SitUp`, crosses
through a door into the next zone, peeps through the binoculars, and comes back.
One lap is 47.9 seconds — the sofa sequence 17.0 s, the peep 7.2 s, two
transits and four walks (the reference footage measures 47.87 s between two
sit-downs; an earlier build ticked every pawn controller twice per frame and
read "about 35 s" — that number was the bug).

Everything below was read out of `src/`, not inferred from behaviour:

- **The zone is passed explicitly, never derived from the target point.**
  `ActionManager` calls `MoveToGoal(item, item.Zone, item.TargetLocation, ...)`
  because an item's stand-point can sit just outside its zone's collider — the
  binoculars in Level101 are at x=6.30 while Zone03 ends at 6.25. Looking the
  zone up by position strands the routine there.
- **An action must never complete synchronously.** The game advances in
  `ActionManager.Update`, so a zero-length action costs a frame. Chaining
  directly from "finished" into "start the next" recurses without bound the
  moment two such actions sit at the same spot.

- **The owner is matched by component type, not object name.** Season 2 calls
  the neighbour's GameObject `Rottweiler2`; matching on the name skipped his
  routine on all 14 of those levels.
- **Each pawn type has its own use sequence** (`RottweilerUseAnimation`,
  `OlgaUseAnimation`, `MotherUseAnimation`). `Item.PlayAnimation` picks one array
  and plays it — there is no fallback, and an empty array means the item is not
  that character's to use.
- **`MutexAction` never finishes on its own.** `OnActionStarted` plays
  `MutexLoopingAnimation` and returns; the release comes from another action's
  `PawnToAbortMutexOnFinish`. Level205's neighbour legitimately waits at action 0
  forever until that fires.
- **`InfiniteLoop` and `Type == Looping` are different things.**
  `PlayNextSequenceAnimation` calls `PlaySingleAnimation`, which forces the type
  to Single, so inside a sequence only `InfiniteLoop` still loops. Conflating
  them stalls a routine on any animation merely marked Looping. Of 306 use
  sequences, exactly one of the neighbour's ends on an infinite loop; for Olga
  and Mother it is 11, and those are the deliberate waiting poses.

### Season 1 is faithful; Season 2 is not finished

Season 1 runs 9 to 31 uses per three minutes across all 14 levels. The
neighbour's routine also runs on 12 of Season 2's 14. What is still missing
there is the release machinery — `PawnToAbortMutexOnFinish`,
`SetIgnoreInfiniteLoop`, `PawnToStopInfiniteAnimation` — and the per-item
hardcoding in `ActionManager`, which is what lets Olga and Mother out of their
waiting poses.

- **PCDepartTicks / PCStart `depart` (Season 2) are withdrawn (2026-10-18).**
  The ticks an actor stood after a station's last animation before its
  walk — measured on the idle traces (202's mat 4, rail 2, sea 1, Olga's 3,
  the start 4 / 3) and stood out before the run down to the floor — were
  the stays' own last ticks counted a second time. The originals' runs
  frame for frame have no stand between a station and its walk: a step
  sets its icon and calls its GoTo in one tick, the mover's first move is
  the next (the neighbour's and the Mother's first ICON in tick 2, their
  first move in tick 3 on all thirteen levels; Olga's GoTo in tick 1 on
  five: PCStart `tick`). See "The PC profile's Season 2, tick for tick".

## Verified in this pass (each read from the source)

- **Frame stepping is `Refresh` verbatim**: a time accumulator, at most one
  frame per tick, `+= 1/FrameRate` after each advance, `SlowAnimationsFactor`
  hook. `HoldOnLastFrame` parks on the end frame and never finishes its
  sequence. A missing animation **throws**, as `SetAnimation` does.
- **Frame-keyed sounds**: `AnimationSound {Frame, FileName}` fire as their index
  comes up; `runtime/audio_out.py` plays the extracted WAVs through SDL2_mixer.
- **Movement is 2D**: `Velocity = normalize(target - pos) * ForceMagnitude`
  (or `DoorForceMagnitude` when y dominates), `pos += Velocity * dt * Speed`,
  with `Walk_Up/Down` for the vertical-dominant case and `HasPassedTarget`
  ending a move when the pawn crosses the target x (without it, any step longer
  than `UseDistance` oscillates forever).
- **Walk-up doors** (`ShouldWalkUp`, 114 of 354): climb on `PortalUpAnimation`
  until `IsAtUseLocation` — a **y-only** check against the door's own transform
  — then Leave and Enter run *sequentially*, and the far side descends on
  `PortalDownAnimation` until `IsAtPortalTargetLocation`. Flat doors keep the
  parallel choreography.
- **Elevated items** (262): approach along the floor (`CheckMoveLocationY`
  forces step y to `GetItemZoneY`), with a plain floor step at the item's x
  first, then a vertical climb gated by the same y-only check.
- **`Actor.Start` repositions actors from `LevelLocations[i]`**, i =
  buildIndex − 5 (S1) / + 12 (S2). The serialized transform is not where an
  actor stands when the array has an entry for the level.
- **Stand poses come from the controller's `Stand*Animation` fields** and the
  pawn's `DefaultAnimation` — `Stand_Left` is not guaranteed to exist.
- **`PlayItemsZoneEnter/Leave`**: items with `EnterZone`/`LeaveZone` animations
  react when a pawn passes a door of their zone.
- Sheet lookup is case-insensitive, as `Resources.Load` is: the data asks for
  `O_workout`, the asset is `O_Workout`.

## The divergence that took three passes: zones are rebuilt at load

The climb runaways (seven levels' routines flying to y=100+) were not a
movement bug. `Level.Start` **rebuilds every zone from lists on the Level
component**, keyed by the number in the zone's name; the serialized zone
transforms are placeholders:

```csharp
zone.transform.position = new Vector3(x, ZonesY[i], z) + zoneController.position;
zone.HeightDelta        = ZonesHeightDeltas[i];
zone.collider.size      = ZonesSizes[i];
zone.SetPlayLeft(ZonesPlayLeft[i]);   // around the repositioned x
zone.SetPlayRight(ZonesPlayRight[i]);
```

With that, `GetDefaultZoneY = zone.y + HeightDelta + PlayerHeightDelta` lands on
the visible floor line and matches the pawns' spawn positions to within the
`IsPawnAtZoneY` tolerance (Level107: floor 2.411 vs spawn 2.495; Level211:
2.240 vs 2.290) — and every walk-up item is genuinely *above* it. Before this,
the floor computed from serialized zone data sat ~0.3–1.0 too high and the
y-only climb check could never be satisfied.

The same pass earlier established `Actor.Start`'s `LevelLocations[i]`
repositioning (i = buildIndex − 5 for S1, + 12 for S2). Together these mean:
**the scene's serialized transforms are not the runtime layout** — the Level
and Actor components carry the real one.

## The trick loop (§5)

Implemented from the source, method by method:

**Woody's side** — `Woody.TryUseItem` → `Item.Use` → `WoodyUse`:
`CanWoodyUse` gates on the held inventory (`RequiredInventory`, with
`SecondRequiredInventory` as the accepted alternative and the compound branch
from `TrickItem.CanWoodyUse`), on `Locked`, and on holding anything at a bare
item; failure is the `NoNo` animation and possibly `WrongTrick`. Success plays
the item's `Animation` on Woody, and the state change rides its end:
`TrickItem.OnUseAnimationCompleted` consumes the held inventory
(`UseCount--`, removal unless `KeepAfterUse`), handles `GrabDirectly` and
`CanUndoTrick`, arms the trap (`GetTricked`), propagates `ActivateItemTrick` /
`SetTrickedOnItem`, switches the idle, and Woody laughs unless
`DontLaughWhenTrickItem`. A `SearchItem` instead runs search → take →
`InternalUse`, handing over `InventoryItems` (or `WhatsUp` when empty).

**The neighbour's side** — `RoutineActionUse.StopAction(canPostponeStop:true)`:
a use that ends on a tricked item does not finish the action; the owner plays
the angry set first. `Rottweiler.PlayAngryAnimation` (Classic): meter at zero →
`AnimationAngryEasyUp`; meter still hot → `AngryCountTicks++`,
`AnimationAngryEasyDown + AnimationAngryHard`, a compound trick. Either way the
meter refills and stops decaying until the use ends. The fix animation rides the
same sequence's tail (`FixSequence` / `FixAnimation` per flags), and its end runs
`FixTrickedItem → TryFix`: `CanFix` disarms the trap and restores the idle, no
fix path marks it `FuckedUp`. `Item.OnTrickDone` pays `TrickScore` once
(`AlreadyTricked` guard, linked pairs pay both) into `GameInfo.TrickDone`, which
flips `Won` at `WinningTricksCount`.

Verified end-to-end on Level101: fridge → egg → microwave armed; drawer →
fart bag → sofa armed; the neighbour sits, the whoopee cushion fires, 25 points,
1/4 tricks, the sofa comes back fixed, and the meter decays from 100 at 4.23/s.
The locked first-aid kit correctly refuses to open.

In the viewer: click an item to use it, digits 1–9 select inventory, 0 clears.

## The infinite-loop release and the mutex handshake

`RoutineActionUse.OnActionStarted` (RoutineActionUse.cs:152-171) can release
"infinite" animations on named targets. It fires **on arrival**, not when the
routine step begins — `ActionManager.StartAction` interposes a `MoveAction`
first when the pawn is away (ActionManager.cs:146-171; the `SameZone` shortcut
is only the urgent Dog/Chili run). `ItemToStopInfiniteAnimation` and
`PawnToStopInfiniteAnimation[WhenTricked]` get `SetIgnoreInfiniteLoop(true)`,
letting a looping `InfiniteLoop` animation reach its end, and the
`...IgnoreInfiniteAnimationOnce` variants set the once-pair that auto-clears
the first time such an animation completes (AnimationControllerBase.cs:124-127,
213-217). `OnActionStopped` (cs:326-341) resets them and fires the on-end once
target. The tricked variants read the raw `Item.Tricked`, not the `IsTricked()`
chain. Six Season-2 levels use these — 205, 206, 207, 210, 213 in their action
lists, 208 via `ActionsToAddInGame`.

The stop side also carries the mutex handshake (cs:342-351): a non-mutex
action naming `PawnToAbortMutexOnFinish` unhides that pawn and calls its
`AbortActiveMutex` (cs:127-134), which marks the parked action Finished and
calls `AdvanceToNextAction`, whose `StartAction(next)` stops the still-Active
mutex action first (ActionManager.cs:157-160) — its `OnActionStopped` runs
after all: the ignore-loop resets (cs:326-341), not the non-mutex block
(cs:342: OnUseEnded, the abort branch, the alarm checks). Level205's mat gets
its InfiniteLoop back the moment the neighbour is sprung. `HideOwnerDuringUse`
hides the owner while parked (cs:174-177) or for the span of the use
(cs:213-216), unhiding at the stop (cs:481-484) — and a hidden controller
does not animate at all: `AnimationControllerBase.OnGUI` runs `Refresh` only
when `!Hidden` (cs:177), so a pawn behind a door pass, under
`HideOwnerDuringUse` / `PawnToHideDuringUse` or in the wardrobe, and a hidden
item, stand on their frame and resume when shown. That is what the Level205
handshake is built on: Olga's mat use hides her, so her own `HitPawn` never
ends it; `TrickItem.PlayOlgaAnimation` plays the mat's `UseNormalSequence`
with `Olga.OnItemAnimationSequenceEnded` as the sequence delegate
(TrickItem.cs:964-975, 988; Olga.cs:154-158 — `CurrentAction.StopAction(
canPostponeStop: true)`), the neighbour's mat mutex releases the mat's
InfiniteLoop step on his arrival (`ItemToStopInfiniteAnimation`) and re-arms
it when he is sprung, so she sunbathes until he comes to watch (her use spans
his whole lap), the mat drains 11.4 + 4.4 + 1 s after he parks, her stop
springs him, and his tennis stop springs her; both cycle for the level
(400 s headless: 3 / 4 laps — before the item-side delegate both parked for
good after the first lap). Level210's mat is the second `PlayUseNormalSequence`
carrier; the two are the only non-mutex `HideOwnerDuringUse` actions in the
data.

Verified: Level205's cross-cycle loops both routines with Olga hidden for the
span of each use; Level206's Mother has her ignore flag flip exactly at the
neighbour's action[1]/action[3] start and stop. The pawn references are
component pids — JSON object keys are strings while the refs are ints, which
silently broke the first lookup.

## Priming (§7)

An item with `RequirePriming` has to be armed before its trick fires; 21
levels use it. Ported method by method:

**`Item.WoodyPrime`** (Item.cs:1246-1300): the held inventory changes type to
`PrimedInventoryType` (Level108's key becomes the poison this way — the locked
first-aid kit "contains" nothing), `SetPrimed(true)`, the inventory is consumed
when `RemoveInventoryAfterRequirePriming`, `ObjectToPrimeWhenPrimed` chains
recursively (with `UnlockObjectToPrime`), and `WoodyPrimeAnimation` plays on
Woody.

**`Item.SetPrimed`** (Item.cs:1169-1243) + the TrickItem override
(TrickItem.cs:996-1010): the `DontPrimeWhileTricked` guard, `DeltaLocation`
gaining/losing `DeltaPrimedLocation` (one nonzero case in the data, Level107's
1.3 x-shift — and `Item.Start`'s `SetPrimed(Primed)` means every *unprimed*
item subtracts it at load), the `ShowOnlyWhenPrimed` / `HideWhenPrimed`
visibility, and the primed idle (`PrimedTricked` when tricked, else
`PrimedNormal`; `PrimedFuckedUp` after a failed fix).

**The `CanWoodyUse` gates**, in the source order (Item.cs:1510-1688): holding
anything at a plain non-TrickItem that needs no priming is a flat no (1510); a
neighbour-primed (`RottweilerUseTogglesPrime`) item refuses Woody until primed
(1520); a held inventory whose *source item* is unprimed primes on its
designated `PrimingItem` and refuses everywhere else (1537, with the
`RequirePrimingOnlyWhenTricked` variant at 1599); an unprimed item Woody holds
something at primes by `PrimeWithInventory`, refuses with no `PrimingItem`, and
**falls through the whole `UseOnce`/required/locked cluster** when a
`PrimingItem` is designated elsewhere (1615-1641 — the block ends without a
return and the cluster sits in its `else`); an unprimed held source never
counts as the `RequiredInventory` (1671). The spent-`UseOnce` gate (1654) rides
along. Inventory entries carry their source item the way
`SearchItem.InternalUse` sets `inventory.Item = this` (SearchItem.cs:172).

**The neighbour's side** (`Item.Use`, Item.cs:1056-1095): a
`RottweilerUseTogglesPrime` item alternates — unprimed → `SetPrimed(true)` +
`RottweilerPrimeAnimation`, primed → `SetPrimed(false)` + the plain use;
`RequireUnprime` makes it three-phase (prime, use, unprime). No prime animation
means `StopCurrentAction(canPostponeStop: false)` — no angry postpone.
Level103's cake shows the cycle: visit one primes it, visit two plays
`BirthdayNormal`.

**After-use side effects** (`RoutineActionUse.OnActionStarted`, cs:262-301):
`GameObjectToPrimeAfterUse[Tricked]` toggles the target's `Primed` — at once on
a zero delay, else on a `GameInfo.Invoke` timer (Level206's Fifi chain uses
1.35 s) — and `GameObjectToTrickAfterUse` flips its `Tricked`.

The name-hack branches (hard-coded `name.Equals` sites in the source) are
ported for every item on the documented list, each against its lines:

- **FirstAid** + key (the only way Level108's kit opens). `FirstAidPos` is
  not level data but internal initializers in the class body —
  `(-5.98, -2.544, -0.001)`, Item.cs:640-646, assembled in `Start` — and
  Level108's kit transform already sits exactly there, so the ported
  teleport is a verified no-op on the shipped scene.
- **ValveMain** — the Woody-click toggle owning the valve's state, the
  completion-arm exemptions, and the early-loop unprime animation swap
  (Item.cs:1335-1338).
- **Iron / Rope** — single-shot once tricked (TrickItem.cs:311), the Rope
  reset on Fix (416-420), `TakeOffIronPrimed`'s flags, the two routine jumps
  (ActionManager.cs:213, Rottweiler.cs:461), and Iron's `WrongTrick`
  exemption on a spent click (Item.cs:1665).
- **PigKeys / Pig / PigMilk** — the take marks `ItemRemoved`
  (SearchItem.cs:192-206, with `KeepFull` and `TrickAfterWoodyUse`), taken
  keys answer WhatsUp (Item.cs:1515), the neighbour's pass restores or takes
  them by `Primed` (1057-1063), the Pig's fix resets the keys
  (TrickItem.cs:426-429), and the primed-keys surprise gate (837-841).
- **Pipe** — the collider follows the neighbour's prime state
  (Item.cs:1085, 1331), honoured by the click hit-test.
- **Rake** — the compound lands only once tricked (TrickItem.cs:511).
- **GroundMarbles** — `MarblesNextAction` makes the urgent resume repeat the
  interrupted action (Item.cs:1384, ActionManager.cs:614, 642-646).
- **DirtyCarpet** — excluded from the generic notice run (Rottweiler.cs:188);
  its own urgent rides the unported Dog/Chili yell choreography.
- **WaterPuddle** — `SetPrimed` negates its `DeltaLocation` outright
  (Item.cs:1196-1200) and Fix re-primes it (2089-2092).
- **LionStatue** — accepts its priming inventory only once tricked
  (Item.cs:1544-1553).
- **ElectricTrapTatter** — primes bare-handed, skipping the gate cluster
  (Item.cs:1643-1651).
- **IceBucket** — the prime chain re-arms it for a bucket round and writes
  its target off as `FuckedUp` (Item.cs:1274-1281).
- **Cow** — flowers become a priming item and the cow primes at once
  (Item.cs:1760-1780).
- **Snake / Mouse / AngryElephant** — the held mouse arms by target and type
  (Item.cs:1385-1410), the snake round sets `SnakeAux208` and turns the
  mouse into a snake (1554-1560), and the `DoublePrimingItem` elephant arm
  primes and eats it (1573-1589). The `InventoryToAdd` rat grant rides that
  unported machinery.
- **DogFifi** — the first prime swaps the put animation in.
- **Beer** — `BbqDirty` 0.3 s after a fix (TrickItem.cs:472-480).
- **Plant / WateringCan** — the removal arms of `RemoveActionByItem`
  (ActionManager.cs:748-790) and the can's parked second round
  (ActionManager.cs:196-199).

Outside that list the source still carries one-off Season-2 scene hacks
(SandCastle, AztecThrone, MechanicalBull, CaptainDoor, PlantCarnivore, Hatch
and kin) living in flows this port does not model; the Rake→Kid crying and
the Dog/Chili yell choreography stay with the level behaviors.

## The fixing-tool run

Some tricks are cleaned with a fetched tool — Level111's dirty carpet and the
vacuum. Two triggers, both in the source:

- **`Item.RottweilerUse`'s head** (Item.cs:847-852): using a raw-`Tricked`
  item that names a `FixingItem`, with empty hands and `IsNeutral()` (the
  `Neutral` field on a TrickItem) or `ForceUseFixingItem`, calls
  `Rottweiler.RunToFixingItem` instead of the use. The urgent (notice/alerter)
  path reaches this too, because the urgent action is a `RoutineActionUse`.
  With the right tool already in hand the item is fixed outright and the tool
  used instead (cs:854-857).
- **`TrickItem.TryFix`** (TrickItem.cs:1115-1134): no `CanFix`, but a
  `FixingItem` named and hands empty — same fetch; otherwise `FuckedUp`. The
  `LetUntrickTrickedItem` tail rides along.

`RunToFixingItem` (Rottweiler.cs:1077-1082) shifts the tricked item's stand
spot by `DeltaFixLocation` and chains three urgent actions serialized on the
Rottweiler: `RoutineActionGrab` (the `GrabSequence`, then the tool hides and
he carries it as `Rottweiler.FixingItem`), `RoutineActionUseFixingItem` (a
tricked non-neutral tool fires its own trick first and the action redoes —
`RedoAction`; else `CanFix = true`, `TryFix`, and the `UseFixingItemSequence`),
and `RoutineActionReturn` when `ShouldReturnFixingItem` (the `ReturnSequence`,
the tool reappears). `GetTrickedItemToFix` resolves to `DependsOn` when
`FixDependsOn`.

Verified on Level111: the tricked carpet sends him to the vacuum (grab at
t≈6, the vacuum sprite hides), `VacuumLoop` plays at the carpet and it fixes,
the return leg puts the vacuum back and the routine resumes — 9.5 s
end-to-end. `TryFix`'s earlier port approximated this branch with the wrong
field (`FixItemTrick`); it now follows the source.

A dedicated verification pass exercised the rest and fixed four deviations
it exposed:

- **The tricked tool plays its own tricked use first** (`FixingItem.Use` →
  `RottweilerUse` → `PlayAnimation`), the angry flow riding its end — with
  a glued vacuum the order is `VacuumLoop`, `VacuumDustExplosion`,
  `AngryEasyUp`, `FixMid`, then the `RedoAction` re-entry cleans the carpet.
- **`GotTricked` marks at the top of `RottweilerUse`** (Item.cs:836-838, the
  raw flag) — not after the sequence check. Level113's invisible valves have
  no use animation at all, and the sink/radiator `DependsOn` chains hang off
  that mark.
- **An empty use sequence still runs the stop flow** — the sequence
  completes at once and `StopAction(canPostponeStop: true)`'s angry postpone
  fires; the earlier port skipped straight to the next action.
- **A fetch started from `TryFix` owns the resume** — the angry-completion
  path must not advance the routine over the running Grab/UseFixingItem
  chain; the interrupted action resumes from `StopUrgentAction` instead.

Level113's full circle now closes: Woody opens the main valve, the
neighbour's own valve turn marks it `GotTricked` (which is what starts the
sink spraying — `IsTricked` needs `DependsOn.Tricked && GotTricked`), the
sink use goes angry *at the sink* (`DependsOn.ForceFixOriginal`,
RoutineActionUse.cs:564 reads the dependency's flag), `TryFix` cannot fix it
and fetches the valve, and `FixMid` at the `GetTrickedItemToFix` target (the
valve, `FixDependsOn`) stops the spray — 11 s from the sink use. The
`RequireUnprime` trio cycles on all four items (Level111's machines,
Level114's gramophone): prime, use, unprime, repeat.

The raw-`Tricked` question is resolved. Nothing sets the sink's own flag —
that entry (Item.cs:847 with `ForceUseFixingItem`) really is dead data in
this build; the live circle runs through three pieces read out of the
source and now ported:

- **The ValveMain name-hack** (Item.cs:1714-1726, the `CanWoodyUse` tail):
  Woody's click toggles `MainValveOpen` — opening arms `Tricked` **and**
  `GotTricked` at once, which is what starts the sink spraying immediately.
  Both arms of `OnUseAnimationCompleted`'s trick toggle explicitly skip
  ValveMain (TrickItem.cs:305, 315) — the hack alone owns the valve's state.
- **`RemoveActionByItem`** (ActionManager.cs:748-774, minus the Plant and
  WateringCan hacks): `StopAction` removes spent actions
  (RoutineActionUse.cs:415-427) — the item's own when `ShouldDestroy()` and
  `IsTricked()`, every action of a `ShouldDestroy` raw-`Tricked` dependency,
  and `RemoveFromRoutineAfterFirstUse`. The sink's use-stop drops both valve
  actions this way (`RemoveFromRoutineAfterUseTricked` on the valve; the
  valve is `Neutral`, so its own-arm never fires — only the dependency arm
  does).
- The rest is the fetch already in place.

End-to-end on Level113: Woody's click sprays the sink at once; the sink use
goes angry and the routine loses its two valve visits (10 → 8 actions); the
fetch turns the valve back (`FixMid`) and the spray stops; a second Woody
click closes an already-fixed valve cleanly.

## Detection, catching, the two endings (§6)

`World.tick` runs `GameInfo.Update`'s Classic checks every frame: the detection
predicate, then the all-tricks win.

- **`CanRottweilerSeeWoody`** (GameInfo.cs:181-192) verbatim: same zone, neither
  warping through a door, neighbour not `IgnoreWoody`/`IsSleeping`, Woody not
  `Hiding`, `(!blocking || !sneaking)` on his side, no blocking animation on
  Woody's. The `Bed` case swaps the sleep term for "Woody is moving".
- **The catch** (`OnNeighborCaughtWoody` → `FinishGame` → `Rottweiler.HitWoody` →
  `RoutineActionHitWoody`): input locks, Woody plays `FearLeft/Right` facing the
  neighbour, the neighbour drops his routine and walks over, Woody's sprite
  hides, and one of the four serialized hit sequences plays — the beating is
  drawn in the neighbour's sheets. Its end is `FinishAnimationEnded`.
- **The win**: `CompletedTricksCount >= TotalTricksCount` waits the coroutine's
  2.5 s, then `PlayWinAnimations` — everything freezes and Woody plays
  `WinAnimation` (`WinGame`). Under the PC profile a Season 1 level with
  every trick fired runs on (the catch still tested first) until the last
  fire's list closes with its StopMsg — game.exe's state function takes
  the success on the tick that StopMsg sets its check flag (fcn.00436bb0,
  fcn.0047bc90) — and the win plays then (`World._pc_s1_success`:
  `play_angry`'s `shouted` sets `_pc_end_check`; a last trick without its
  StopMsg, PCStopSkip, waits for its class's own — PCEndAfter,
  `World.pc_end_after` on the rush's end, his next use of a station, the
  reaction's end or a sound fixing tool's shout — 110's extinguish, whose
  shout and repair the tool's tail plays: PCToolShout, PCToolRepair). A Season 2 level under the
  profile runs on past the last credit while the reaction's scene holds the
  level's flag +0x6e (GameLogic's completion check, fcn.10041086, tests the
  count only while it is clear): `World.pc_scene_start` raises it so far
  into the tricked stand (the item's PCScene) and drops it as the reaction's
  SHOUT ends (`_pc_scene_shout_end` from `play_angry`), as the stand ends
  (`pc_scene_use_end`) or so far in; the Season 2 tutorials' neighbour
  camera (201's, 206's lesson: `follow`, its Ef51a and Eebbf) writes it too. `World._pc_s2_success` wins on the first tick
  it is clear; Woody's win clip then lasts the PC's `triumph` (25 ticks,
  `pcprofile.S2_WON_TICKS`) and the score is read at its end, the board.
  The check follows the catch's on every tick, a sight on it or not
  (`World._pc_s2_check`: the level update's watch walker, fcn.1003fc90
  at 0x100445f1, then the check at 0x100447f8); with Woody under a catch
  (its flag 0x10000, from the catch to the fiber's case 5) the success is
  the board at once (vf34(1), 0x10041159), and a last-life catch runs the
  same fiber, the level on until its case 5 ends it a failure
  (`World._pc_lives_out`: fcn.10042471, vf34(0)).
- **Hiding** (`HideItem.InternalUse` → `Woody.Hide`, `Woody.Unhide` →
  `HideItem.Leave`): using a wardrobe hides Woody at once and plays `Hide_In`;
  any new move leaves it, restoring the wardrobe idle and playing its
  `LeaveAnimation`.
- **Sneaking** is the port's toggle (`Woody.ToggleSneak`), applied at each move
  start — and `StartMoveToLocation` sets `InUrgentMove = !Sneaking`, so **a
  plain click is a running move** (`RunningForceMagnitude`, 2.0 u/s for Woody),
  sneaking the slow one (0.52 u/s). Tab in the viewer. Woody's walk animation
  override plays `Run_*` unless sneaking (Woody.cs:890-936) — Season 2's
  Woody sheet has no `Walk_*` frames at all, which is how the port's
  hard-coded `Walk_` was caught; every other pawn walks (Pawn.cs:1175-1188).
- **The Mother catches too** — `CanMotherSeeWoody` (GameInfo.cs:194-199) is
  the neighbour's non-Bed chain checked as the `else if` after his
  (GameInfo.cs:222-224), and `OnMotherCaughtWoody` mirrors the catch:
  `Mother.OnCaughtWoody` runs the same `HitWoody` (Mother.cs:108-111), and
  every Season-2 Mother carries all four hit sequences. Her
  `Mother.CanSeeWoody` defers to level behaviors (not ported, default true).
- **The PC profile's Season 2 catch** (`pcprofile.s2_sight`,
  `World._pc_s2_sees`): GameLogic.dll's room trigger of generic/trigger.xml
  in place of both predicates and the crossing check — `Pawn.pc_room` equal
  (none on a hop's steps up to the transfer, less a stood `out` run, and
  inside a back door's clips), Woody neither hiding nor in his hideout's
  leave clip, the catcher's `pc_flag4` clear (`World._pc_flag4_tick`: the
  PC's flag 4 over his neighbor_hideout station's use, `Item.pc_hideout`,
  with the level steps' sleep and wake clips); no IgnoreWoody, IsSleeping,
  blocking-animation or DonePassing term. The DelayStart gate went with the
  delay (2026-10-03, below).
- **The PC profile's Season 2 start** (`Routine.tick`, `World.spawn_pawn` ->
  `_pc_place_start`, `_PCStartPoint`): the level scripts run from the first
  tick of play — no 1.5 s DelayStart (Rottweiler.cs:153, Mother.cs:18,
  Olga.cs:8), and no detection gate with it — and the scripted actors start
  where level.xml places them (PCStart: the zone of the room, the mobile x
  of the PC x, the height against the floor), their first walk leaving from
  there as from a station's hotspot (`_pc_departure_step`). 201's
  neighbour (the lesson's) and 206's Olga (an object on the PC) keep theirs.
  Woody starts at level.xml's x of his start room (PCStart on Player2, in
  `spawn_pawn`'s StartLocation branch; 201's and 206's lessons place him).
- **The PC profile's per-clip uses** (`Routine._pc_clip_use`,
  `_pc_wait_tick`, `AnimPlayer.clip_pace` / `hold_clip`,
  `World.pc_s2_credit`): a station whose PC timing is not one stay plays
  each clip at its PC seconds (PCClipSeconds; another role's,
  PCClipSecondsRole), holds a clip until another role has used an item
  and then the listed seconds more (PCWaitFor: 202's swim until Olga's
  sub), and pays a tricked use's record so many seconds into the clip
  that plays the record's action (PCCreditInClip: 202's crab on the mat
  and its shark — the record's 144 clamped by the Loader to the sea's
  `enter` of 36 —, 205's egg on the table, 210's hedgehog chair; the
  overflow's tick counted there, the tantrum at the use's end not paying
  again) —
  the linked trick's own record likewise in the linked variant's clip
  (PCLinkedCreditInClip, `_pc_credit_linked`: 210's pole as the chair's
  ChairElectrify starts, `World.pc_s2_linked_credit`). Only
  items carrying those keys take the path. A clip of 0 s is skipped on
  the next tick (`AnimPlayer.skip_clip`: 210's stands at the Mother's
  call); a wait `at` start releases when the other role's use of the
  item begins (`Item.pc_began`, marked in `Routine._use`: 210's awake
  chair until her call), and another role holds its clip likewise
  (PCWaitForRole: her wait until he stands at her chair; 211's Olga in
  the toilet, at the kid and at the reling until his sweets, rod and
  diving gear uses end, 213's at her workout, in the picnic and at the
  bull until his tortilla begins, his picnic ends and his first bull
  controls visit begins — with those holds the arms of
  `Routine._olga_extra_animations` that juggle her loops on his action
  starts stand down, 2026-10-03). A wait's `index` names the routine index
  of the awaited visit (`Item.pc_mark_index`): another visit's mark goes by
  (213's controls, visited again after his wait for her ride); `then` holds
  the clip that long after the release and `then_tricked` after a tricked
  use's (214's Olga: her `wait` after the bouquet's `flowers`, none after
  the manip's `crash`); a use restarted after an interruption does not arm
  a hold that has released for it (`Routine._pc_wait_spent`).
- **The PC profile's Season 2 tricked visits and reactions**
  (`Routine._use`, `World.play_angry`, `pcprofile.s2_reaction_seconds`):
  a tricked use lasts the PC step's stand (PCUseSecondsTricked;
  PCUseSecondsLinked with the linked trick in the scene too), its record
  pays so many seconds in (PCCreditAt / PCCreditAtLinked,
  `pc_credit_timer`) and the linked trick's own record at its own second
  (PCLinkedPaysAt, `pc_credit2_timer`, `World.pc_s2_linked_credit`,
  `_s2_credit(part='linked')`), the pair's completion booked with that last
  record (`Item.pc_done_due`: the PC's done count is per record); the angry set plays at the pace of the
  SHOUT's action — shout2's 2.17 s at levels 0, 1 and 3 (shout2_light,
  shout2, shout2_high), shout2_hard's 7.08 at 2 (PCShout / PCShoutLinked,
  the record's PCLaugh standing in), a freakout (3.08 / 3.17 / 5.25) once
  the gauge has overflowed (`Pawn.pc_rage_full`, never cleared) — and the
  fix clips at the repair's (PCFixSeconds / PCFixSecondsLinked). PCShout
  -1 is a flow with no SHOUT anywhere (210's dog basket alone): the angry
  set is skipped. A visit that ends a PC step two stations share takes
  that step's reaction when the partner's trick played in the same visit
  — his use before this one (PCPair: 203's toilet, SHOUT 2 with the chili
  paper and the rice chute both, 0 for either alone); the paper alone's
  SHOUT after its untricked flush is open (its AngryWithoutAnimations
  pays silently). A tricked walk-by (`_on_surprise_near`: 208's tap, the
  handler 0x1001e50f's step) plays its surprise at the stand's seconds and
  arms its records, jingles and scene on that clock as a use does
  (`_pc_s2_arm`), and so does an alarm run's use (`_alarm_use`: 211's
  cabin phone, the `phone` behaviour's step; not the toilet rush, the
  sweets' flow going on); the tap's walk-by is the PC's nearobj trigger
  (the same room, the floor's y, under 15 px across from the tap's
  hotspot: fcn.1003f573, fcn.10049e01; `_notice_distance`). A visit that
  opens on a poll clip (202's WaitSea, the PCWaitFor clip; 207's
  WaitWatch, untimed by its per-clip table) starts its scene as that clip
  ends (`_pc_scene_defer`): the PC's step builds its list, the scene's
  wrapper first, once the poll passes. 202's laid rake without the weed (combine.xml
  pond/rake_ground, trick="false") plays the walk-by's other branch
  (PCPlain: `Routine._use`'s Rake path plays SearchNFH2 — the neighbour's
  `search` — to the repair's 2.33 s, `play_angry` the reaction with no
  SHOUT, FixMid at the repair's 1.67 s and the switch back's 0.17) where
  the mobile's DontGetAngry angry had played; the rake's other PC keys
  are the weeded branch's (`play_angry` gates them to the compound).
- **The PC profile's behaviours** (GameLogic's DoActions job, update
  0x100020c0): an action's behavior= is posted as its job ends (state 2,
  fcn.1004000a at 0x10002708) — the Loader's time + 2 ticks after the
  job's first update (`tools/pcref/lap_model_s2.Data.job_ticks`) — and
  offered on the next level tick; the job's start sends only a text
  (fcn.100018a6). Carried where the answer is timed: the lost game's run
  (`DexterityState.pc_offer`, PCMinigameFailedTicks: 13 ticks after the
  loss), 203's shout (PCMinigameFailedClip `ticks`), a behaviour posted
  early in a stay (PCBehaviourAt: 205's `talk`, 213's `bull`) or after
  another actor's use (PCBehaviourAtEnd: 213's ride) cutting the other's
  waiting loop at once (`Routine._pc_behaviour_cut`, the stop-infinite
  and once-loop targets), 210's call (PCWaitFor `then`) and order (the
  Stand_Left clips), 214's `standup` at his play's end (the mobile's
  moment).
- **The PC profile's co-actor hit** (PCHitSeconds, `Routine._hit_begin` /
  `_hit_pawn_done`, play_angry's affect): the mobile's order — his
  tricked action's behavior is posted as it ends, Olga or the Mother
  sets off for him then (her script's run, gait 2, PCRunTo), her hit
  hides him (the `fight`'s object is he: `inv`, then `ms2`) at the generic
  `fight`'s pace (fcn.1000eb19: Olga 42 ticks, the Mother 39), and his
  parked angry resumes as it ends (its olga_fight / mother_fight sets his
  step's latch). The early set-off of 2026-09-24 (the start reading) is
  gone.
- **The PC profile's linked continuation** (207's sand castle over the
  hedgehog's towel: PCHitSecondsLinked, PCResumeHeadSeconds,
  PCExtraCoinLinked): Olga's lift paced to its ticks, then the head of
  his resumed angry set at the billboard's (`rott_extra_angry`), whose
  coin pays there and books its completion then (`Item.pc_extra_due`:
  the PC's done count is its records, so the level ends at the resume).
- **The PC profile's 206 pad** (`Level206RoutineBehavior._pc_gate`,
  `Item.pc_masked`, `World.pc_s2_extra_credit`): the pad's and the
  harpoon's visits counted in the lap round's order (the mobile's
  LaunchPad, Harpoon, LaunchPad, Harpoon, LaunchPad = GameLogic's load,
  take, shoot, put and Fifi's take — the pad's prime leg, use and unprime
  leg, the harpoon's prime leg and use); a rabbit on at the load arms the
  shot (the load step's IfVariant, 0x1002e3df) and the pad fires at the
  shoot (PCTrickArm), else its shoot plays plain — `pc_masked` makes the
  visit read untricked (`is_tricked`, the use dispatch's early plain
  return, the raw reads of `_use`), cleared at the visit's end; the
  harpoon's rubber fires through the pad's DependsOn at the shoot when it
  was on at the take (the take marks its GotTricked, the PC's take step
  reading harpoon_manip), a rubber put on later leaves the shoot plain and
  is dropped at the put (`_fix`, the put step's switch back); the linked
  shot's third record — the ExtraCoin206 — pays and books its completion
  at its own tick (PCExtraPaysAtLinked, `pc_credit3_timer`). harpoonAux is
  off under the profile (the PC's shoot step asks nothing).
- **The PC profile's next icon** (PCIconLead, `Routine.pc_icon_at`,
  `Routine._pc_next_icon`, the HUD's bubble): game.exe's next case sets its
  icon before the leave its GOTO's walk job pushes (0x475ce6), so on the
  Season 1 stations he leaves by that walk (the sofa, the table, the
  mailbox, the towel) the bubble shows the next station's icon the leave's
  seconds before the stay's end; the mobile's changes with the next action.
- **The PC profile's Season 2 bubble** (PCIcon, PCIconAt, PCIconClips;
  `Routine.pc_think_icon`, `HUD.think_icon`): the level script's icon
  element (fcn.100422a5) along each visit — the visit's own icon where it
  is not the mobile item's (209's first shoe visit under the Taj Mahal's,
  213's limberwall), its changes so far into a stay or per clip, and ''
  for none: a null icon (212's bench) and a bar (fcn.1000e7f2) hide the
  whole bubble until a step sets an icon again. The neighbour's Season 2
  bubble goes by these alone under the profile; the mobile sleep bars'
  think-bubble disable (ProgressBar.SetSleeping) keeps the Season 1
  bubble and the Mother's. The profile's lesson's '' (206's
  TutorialPC206) hides the bubble the same way. Another role's —
  the Mother's — at an item: PCIconRole (role -> icon) and
  PCIconClipsRole (role -> {clip: icon}); the neighbour's keys are his
  alone. Through a co-actor's fight after a trick, PCHurtIcon
  ({'wait', 'shout'}: the wait in fear's and the angry's, a fix clip
  the station's; `Routine.pc_hurt`). A repair in the step a tricked flow
  hands over to shows that step's icon over the walk and the repair
  (PCFixIcon, `Routine.pc_fix_icon`, set as play_angry's fix clips
  start): '' for 203's generator step 0x100343a5 — E03 shows no bubble
  127.0-132.0 s, the port the microphone's until 2026-10-11 (the tail to
  the next icon 8.80 s against E03's 8.87) —, the board's for 207's
  spring (0x1001665a, 0x1001683b). Season 1's shout: the fire's
  `shout` icon (bubble_wut) from its message step's tick to the next
  action or urgent (`Routine.pc_shout_icon`) — the step's one update
  applies it (0x47c550 -> 0x479610, fcn.00437f70) and is done, the
  shout's ACTION starting a tick later (since 2026-10-11; the port had
  shown it with the shout): two ticks after an OBJ2's fire (E01's
  microwave and binoculars 0.13 and 0.12 s from the thermometer's jump
  to the icon, the port's 0.17 — 0.25 before), ten after the fart bag's
  FIRE4 (its ready step, the sofa's LEAVE of 8 ticks, first: the port's
  0.86). Open: E01's sofa shows it 0.70 s after the jump — the leave's
  frames there, too, a tick sooner after the jump than the code's (the
  first at the fire's third tick, the stand at its tenth: 0.65 s on the
  frames for 0.75); a jump drawn a tick after the fire would explain both
  (the OBJ2s' 0.12-0.13 s then against one tick, 0.08). The icon stays
  until a case calls fcn.00437f70 (`Routine._pc_keeps_shout`): over the
  redo of a ReuseAfterFix station whose cases set no ICON (PCRedoShout,
  tools/pcref/pc_reactions.py REDO_SHOUT: 104's microwave, 105's piano,
  108's deck chair and toothbrush, 110's steak chair, 113's ladder — E05
  shows it 57-71 s over the piano's replay, E08 166.3-187.5 s over the
  re-sit and the lotion, E10 13 s over the steak chair's; 102's sofa
  (case 6) and 109's bed (case 7) and pig (case 17) set the station's
  again) and over a visit that is a later share of its PC case
  (PCNoIcon per visit, tools/pcref/pc_durations.py: 113's ladder drill,
  114's medal box, 111's wash and dry legs); the next case's icon a
  stay's PCIconLead brings up replaces it. A walk-by's handler list sets
  no icon either (the slips' fcn.0047d0e0, fcn.0047ddc0, fcn.0047b6a0, the
  looks' fcn.0047d9e0, fcn.0047d520, fcn.0047d780, the generic
  fcn.0047e120 — none calls fcn.00437f70): the icon up as it takes over
  stays until the fire's `shout` (`Routine.pc_walkby_icon`), where the
  mobile's surprise showed the floor item's bubble_what — E08's coffee over
  the banana slip (218.4-221.9 s), E05's toilet over the soap.
- **The PC profile's timed hit run** (PCHitRun, `Pawn.pc_time_path`): a
  co-actor's run to him from the hideout she leaves lasts the PC's
  seconds (204's Olga from the rickshaw's olga_out: the path's steps timed
  by their share of its length, up to the hit's stopping distance); where
  the mobile scene has her in reach already the hit waits those seconds
  (214's Olga out of the shower).
- **The PC profile's per-record coins** (`Game.pc_record_coin`,
  `World.pc_s2_credit`): a fresh linked pair whose linked record pays later
  in the step (PCLinkedPaysAt) books its first coin on its own record's
  tick and the pair's TrickDone (Item.OnTrickDone's linked arm) the other —
  the PC's done count is its credited records (fcn.100522e6); the mobile
  books both at once.
- **The PC profile's visit cycle** (PCVisitFrom, `world.pc_visit_ix`): a
  station's per-visit lists go round from their end to the PCVisitFrom-th
  entry, where the PC's laps run a cycle the first lap leads into — 107's
  painting case counts its pictures ([this+0x1c] against 3, 0x458bca):
  the first lap's on the empty easel, then paint2, paint3 and the clean
  with paint1 (4.25, 4.17, 4.17, 6.25 s; tools/pcref/pc_durations.py
  VISIT_FROM). A case's other arm while another item has been tricked
  (PCWhenTricked {item: {PCUseSeconds, PCFixSeconds}}, `world.pc_branch`):
  107's painting once Woody has cut the dove loose (combine.xml's
  `bal/dove_free` removes the tied dove `aux`) — nonsense painted on the
  easel, 3.58 s, and on the smeared picture after its fire, 3.5 s, where
  the tied dove's arm cleans it (1.5 s). The other item goes by its name
  (the level keys its items by pid: until 2026-10-11 the lookup never
  matched, and the tied dove's arm played in both — the picture's clean
  1.5 s for its paint_nonsense 3.5, E07's drawing to the camera 20.8 s
  against the port's 18.6; 20.66 since).
- **The PC profile's compound visit** (PCUseSecondsCompound,
  PCCreditAtCompound, PCJingleAtCompound, PCExtraPaysAt; `_pc_compound`):
  213's compound-tricked plant and tortilla stand their second
  combination's action and pay the mobile's extra coin
  (Item.ExtraCoinCompound, Item.cs:2398-2409 — at the use's start there)
  on its record's tick, its rage the ladder's cs:620-624 / cs:630-634 arm
  alone (the `compound` part of `_s2_credit`). Season 1's one compound
  item, 114's shotgun with the cork, is the gun case's other arm
  (bas/gun_loaded_plugged: take, shoot_loaded_plugged, the OBJ2, the give)
  — its stand and its fire inside it (PCUseSecondsCompound,
  PCFireAtCompound: 7.083 and 6.417 s against the munition's 6.083 and
  5.417; `Routine._pc_fire_at`, play_angry's pose by the arm's key;
  tools/pcref/pc_reactions.py `compound`).
- **The PC profile's repair walk** (PCFixDepart, play_angry's `after_run`):
  a repair at another object (211's sign after the wc, 203's generator
  after the stage, 208's plain tap after the electrified one's shock) or
  back from where a hideout's leave put him (212's bench; 207's spring
  board from the pool's neighbor_out after the dive, and from the
  Mother's deck chair after her fight) is walked under Season 2
  (`World._pc_fix_walk_plan`, `_pc_fix_walk_go`, below: "The walks inside
  a tricked flow") — the walk's ticks and the repair's are PCFixSeconds —
  and his next walk leaves that object's hotspot (`Pawn._pc_depart`).
  207's board is a scene step's
  flow (lap_model_s2.SCENE_STEPS), whose hand-over to the spring's
  repair step — 0x1001665a after the awning's crash and the pool,
  0x1001683b after the fight's SHOUT, each a GoTo to the spring board,
  its `repair` and the switch back before the bar's step 0x100164ee — the
  profile had not had until 2026-10-11 (PCFixSeconds 0: the bar's walk
  straight after the SHOUT); with it (6.08 s, linked 7.17) the bar's
  icon comes at 136.44 s against E07's 136.30 (130.46 before), the
  board's 12.95 s after the credit against the video's 12.83.
- **The PC profile's 211 rush** (the after-toilet angry in
  `Routine._urgent_finished`, PCToiletPaysAt): the angry after the wc is
  the rush's own item (the sweets) under the profile — GameLogic's toilet
  step goes on to its SHOUT (0x10030dc2 -> 0x10030d0f) where the mobile
  reads the interrupted action's item and loses it — and the wcright
  record (the Toilet211 extra coin and its completion) pays 2.25 s into
  the puke (`_urgent_arrived` arms `pc_credit3_timer`, `_s2_credit`'s
  `toilet` part); Olga's hit after the puke is her mad and fight
  (PCHitSeconds 6.33: `puke` is posted as the puke's job ends).
- **The PC profile's per-visit move**: PCApproach `txt` may be a list,
  one move per visit (201's soaped puddle, [200, -100], the slips' two
  sides; `Routine._pc_arrived`); `txtl`/`dpxtl` the linked variant's,
  where the visit plays RottweilerUseLinkedTricked (209's hot shoe with
  the gully open). A station used where he stands (`at_use_range`, no
  walk) arrives at its PC station all the same, and a use that reads its
  item tricked once RottweilerUseTogglesPrime's put has cleared WasPriming
  (Item.cs:835) takes the tricked departure then (209's shoe take after
  the curtain, `Routine._use`). `xt`/`pxt`: the tricked visit's GoTo target
  where the step's IsVariant walks to the trick's own object
  (`pc_ap_tricked`: 214's bouquet_manip, 8 px right, 5 down; the
  hatch_open_manip 5 up) — the approach and the departure both.
- **The PC profile's Season 1 door exit** (`Pawn._enter_played`): the
  door step places the actor at the far door's standing point (PCWalkDoor
  `far`), where a walk the pass does not go on with starts (`_pc1_at`:
  111's carpet case after its `search`, 107's dove on the balcony; a pass
  that goes on with its path leaves it to the path's legs); and the
  carpet's case sends him to the vacuum first (Level_Laundry's case 21),
  not to the carpet.
- **The PC profile's paced clips** (`AnimPlayer.tick`, `_refresh_frame`):
  a clip paced past a frame an update — a PC stand shorter than the mobile
  clip's frames at 60 a second — takes the frames its time covers in one
  update under the profile (107's drawing: 50 frames in 2 ticks, where
  the one Refresh an update had stretched it to 0.83 s); the mobile path
  keeps its one frame an update. A paced sequence's next clip takes the
  last frame's overrun into its first (`AnimPlayer._set_start`, since
  2026-10-11): the PC stay is one count of ticks, and dropping the
  overrun at each clip had rounded every clip up to the app's frame —
  109's sleep, BedIn and thirty BedSleeps, 27.45 s for its 27.0. A clip
  of UsePattern with an empty Pattern counts one frame in the pace
  (`AnimPlayer.sequence_seconds`, since 2026-10-11): it ends on its first
  Refresh (Anim.empty_pattern) — L101's SitSurprise had counted its
  seven sheet frames, and the tricked sofa's stand, paced to its 5.167 s,
  had run 4.58: the shout icon 0.37 s after the fart bag's fire.
- **The PC profile's game clock** (`pcprofile.GameClock`: `App._tick_level`
  for the world, the tutorial and its camera, the recorder, the viewer):
  the PC's tick is 83 ms, not 1/12 s — game.exe's pacer (0x408e68-0x408e85,
  NFH2 0x40976a-0x40978f) steps by .data's `1000 / 12` in whole ms — so the
  world runs 1000/996 of the frames' seconds and every tick count of the
  profile (TICKS_PER_SECOND 12 a game second) keeps its seconds; the
  videos' HUD clocks run 0.99600 of their seconds, 0.5 s over a 2-minute
  stretch the port ran behind them before. The world steps in whole
  sixtieths of the game's second, five a tick (a frame two steps every
  249th): a wait of k ticks ends on its 5k-th step, where steps of the
  frames' sixtieth (4.98 a tick) had ended each up to a step late — a tenth
  of a tick a wait, 104's picture to its oven 324 ticks against E04's 323
  (its +3 lost).
- **The Season 1 GOTO's done tick** (`pcprofile.s1_arrive`,
  `s1_goto_ticks`; `Pawn._pc1_close`, `pc1_goto_ticks`,
  `Routine._pc1_inplace_walk`; tools/pcref/lap_model.py `arrive`, `goto`):
  game.exe's GOTO (vtable 0x4e19e8, update 0x44a7b0) sets +0x15 as its
  first update pushes the walk job; the update under the walk job's end
  reads the arrival (the actor on its point), sets +0x14, pushes its
  follow-up with the run-now flag 1 and returns not done (0x44a961-
  0x44a99a, 0x44aaac); it is done on its next update (+0x14: 0x44a81b ->
  0x44aad8) and its case's next job runs a tick after that — two ticks on
  the arrival, three in place (the walk job ends inside the GOTO's first
  update). A GOTOENTER's ENTER, its follow-up (fcn.00479f10), starts in
  the arrival's tick, the GOTO done under it (PCCaseEnter: 101's and 102's
  sofa, 105's score, 106's bath, 113's ladder); CreateGoToObjXJob
  (0x44b750) reads its point before it walks, two ticks in place; a
  room's GoTo (0x4762e0) is done under its walk job, and the case after
  it walks on from the far door a tick later (PCCaseRoom: 101's and 102's
  sofa, 109's pig and parrot); a mover of one move ends inside its push
  and the walk job reads the arrival on its next update (0x4760cc,
  0x476167 -> 0x4761a6); an ENTER step of a case's own walks nowhere —
  in the object already it is done on its first update (105's score
  after its GOTOENTER, 0x47388a-0x4738a4). The reading of 2026-09-27 had
  +0x14 for the started flag and the GOTO done in the arrival's tick: the
  idle laps' bubble segments ran 0.64 tick short of the videos a segment
  (E01-E14, 32 segments, mean |d| 1.00), 0.18 with the tick (|d| 0.75;
  110's balcony stays 26.4, 44.3 and 22.3 ticks against E10's 26.0, 43.9
  and 22.0, 25.1, 43.1 and 21.1 before). Woody's click builds his GOTO
  with what it does there as the follow-up — his action, the door step,
  his hideout's ENTER (fcn.0043f5b0 -> fcn.0044ad10 at 0x43f90d, wrapped
  by the walk's mode step fcn.00472dc0) — so his action starts in the
  tick of his last move (a tick sooner than the port had it; one tick
  where he stands, two before), and a floor click a walk job alone
  (fcn.004757a0 at 0x43fbdf): `Pawn._pc1_kind`. A visit inside a case
  (PCCaseGoto false: a split case's later visits, another item's share of
  it, a case with no GOTO — 104's aftershave after the deodorant on the
  shelf and the gives back, 109's alarm clock from the bed, 113's drill
  after the ladder, 114's medals after the hat) walks none since
  2026-10-11: the case's list goes on, its next element the tick after
  the last ends (in the stays), so the pawn is put on the mobile item's
  use spot at once (`Pawn._pc1_case` 'list', `_pc1_place_at`; a climbed
  item's at the edge of its use band, a hair inside; one in another zone
  walks as a snap, `_pc1_close`) — it had walked the mover's ticks
  between the mobile places, two where they mapped to one PC point (104's
  shelf 2.4 and 2.6 ticks, its chain 5 shorter since). The neighbour's
  reaction walks to an object with no PC case of its own end in a GOTO's
  ticks since 2026-10-11 (`Pawn.goto_item`'s `pc1_goto`, `_pc1_kind`: the
  level class's or the reaction list's GOTO — the pet after the alarm's
  search, fcn.0044ac80 at 0x47a82f; a fixing tool and its give back; the
  antenna's run), the alarm's walk to the pet runs to its end (the
  mobile's SameZone yell within 0.05 u dropped under the profile: the
  shout is the list's next element), and it walks to the pet's PC point
  (PCWalkPoint on the Alerter: its level.xml place and `neighbor`
  hotspot, the dog's 0/0, the parrot's 25/15 — 114's dog at 830/410
  where the mobile spot mapped to 776/420): E14's dog alarm from its
  icon to the records' 10.96 s against 10.8 (10.29 before; 11.22 while
  the GoTo to the dog left the mobile search spot mapped, 298/396, where
  the room walk had ended at the bedroom door's far point, 401/371 — the
  door's far point is kept for a path cut there before a move since
  2026-10-11, `Pawn._pc1_door_at`), the records' walk back and take 14.61
  against 14.6 (13.77). The toilet rush walks to
  the toilet's `neighbor` hotspot since 2026-10-11 (PCWalkPoint on the
  remaster's ToiletAction item, tools/pcref/pc_walks_s1.py RUSH_TARGETS:
  the rush cases' GOTO — 102's GOTOENTER at 0x470068, 105's and 106's
  GoTo toi/toilet, 103's GoTo toi/firstaid — where its mobile spot had
  mapped next to the door, 544 against 505): the stuffed toilet's nearobj
  trigger meets him on the way, E06's look 8.6 s after the candy (the
  port's 8.63; he had puked at the door first and looked on his way to
  the bath, 12.6 s). A ReuseAfterFix redo whose case walks its GOTO again
  walks it (PCRedoGoto, `Routine._pc1_inplace_walk`): 109's pig — case
  18's catch goes back to case 17, Icon pig and GoTo anc/pig (0x46a52a),
  from the pig let out (521) to its pen (567) before case 19's feeding —
  where the redo had fed it on the spot (E09's pig to the nitro milk 11.2
  s, the port's 11.13, 10.53 before). A tricked case that ends inside the
  object it entered has the next case's walk job LEAVE it after the
  case's ICON (game.exe 0x475ce6), which the untricked visit's stay
  carries as PCIconLead: since 2026-10-11 the tricked visit stands it
  after its reaction with the next station's icon up (PCLeaveTricked,
  `Routine._angry_done`; tools/pcref/pc_reactions.py: a station with a
  PCIconLead whose tricked branch plays no LEAVE and has no redo — 103's
  mailbox 0.25 s, 106's towel in the tub 0.58 s): E06's towel to the
  album's shout within 0.1 s (-0.48 before). A
  case that pushes no job costs a tick: the level class's job returns not
  done once it has stored the next case (fcn.0045c600, `xor al, al`) and
  the next case runs on the tick after (tools/pcref/routine_order.py's
  EMPTY: the stays of 105's piano, 108's folding chair — two —, 109's
  bed, pig and parrot, 113's ladder); one after a case of no actions — a
  room's GoTo, a GOTO alone — goes with the next case's walk since
  2026-10-11 (PCCaseEmpty, `Pawn._pc1_empty`; tools/pcref/pc_durations.py
  had let its tick go: 101's sofa after the room's GoTo, 107's footstool
  after the statue's GOTO and its painting after the balcony's GoTo,
  109's sleep after the bed's GOTO — E07's statue and painting spans
  +0.8 and +0.6/-0.4 ticks from the video's, +1.9 and +1.7/+0.6 before).
  109's bubble shows `bed` over the walk to the bed and `sleep` from the
  stay (PCIcon bubble_bed, PCIconClips; the mobile's HUD shows the Bed's
  active icon over both), its span to the alarm clock 328.2 ticks against
  E09's 327.7 since 2026-10-11. A visit inside another item's case shows
  that case's icon — the PC sets none between (PCIcon per visit,
  tools/pcref/pc_durations.py: the visit's station's ICON where the
  mobile has that picture): 104's pie eaten in the cream's case keeps
  `whippedcream` (E04's bubble goes from the cream to the basin at
  36.43 s, the port's at 36.49; it had shown the pie's 2.5 s first), 114's
  medal box in the hat's case `hat`.
- **The PC profile's Season 1 nearobj triggers on the PC's geometry**
  (`Routine._near_hit`, `Pawn.pc1_point_now`, `pcprofile.s1_leg_point`):
  game.exe tests a station's trigger as |the actor's x - the object's
  `neighbor` hotspot x| < 15 px in its room (fcn.00471bc0) on every tick
  before the actors' pass, his x the mover's; the port had tested the
  mobile item's place, 6-61 px off the PC object's mapped into the room
  (the picture 22, the toilet 38, the traps 35 and 61, the iron -55: up to
  7.6 ticks of walk). The station walk-bys (PCFixPoint) now test his PC x
  — on a leg the mover's after the ticks the leg has run, its first move
  in the leg's opening tick (an `after` leg's in the pass's tick before)
  — and he stands on that point as the handler takes over: 104's picture
  noticed at x 424 (the hall walk's 41st move from the bathroom's door),
  not 443, its GoToObjX one move. The floor tricks the same since
  2026-10-11 (`Routine._pc_floor_point`): game.exe creates the object
  where Woody lays it, its `woody` hotspot on his place — the click's,
  mapped into the room as his walk to it is — and tests its `neighbor`
  hotspot, the marbles' 25 px to the right of the woody one, the soap's,
  the banana's and the skate's on it (PCNearDx, tools/pcref/pc_reactions.py);
  the mobile sprite's x against the click's had put the trigger up to 20
  px off the PC mover's (the mobile walk leaves a door at its own place —
  112's kitchen door 18 px short of the PC's 279) and the marbles 25 px
  early or late. The Badinfos plans lay them where his frames have him
  slip: 104's and 106's soap 36 px into the bathroom (his third move from
  the door, where x=-4.2 had put it past the door's 551, noticed only by
  the mobile test), 112's skate at 423 and marbles at 606, 114's marbles
  at 232. Not carried: game.exe tests the trigger during a door's pass too
  (the door step places the actor at the far door's hotspot with the
  room's pointer as the pass starts, fcn.004741e0, his flag 0x20 kept —
  the reaction's list then goes on top of the pass's ACTION), where the
  port tests a walk and a stand only; the plans lay no floor trick within
  15 px of a door's point (103's soap at 534 by the door's 551; 113's
  marbles by the bed's foot since 2026-10-11, PC 690 where E13's frames
  have them — the chair to the marbles 17.10 s against 17.17, the grinder
  26.59 after against 26.53 —, their trigger at 838 by the balcony door's
  856 before).
- **The PC profile's Season 1 walk-bys**: a mobile NoticeWhenWalkNearby item
  whose PC object carries no `nearobj` trigger (the level's trigger.xml)
  fires in its level class's case instead, the overlay clearing the flag:
  107's smeared picture (level_art's triggers are the four bananas; the
  painting case fires it, OBJ2 bal/picture_smeared after the GoTo to
  bal/picture_empty, 0x45883e-0x458931, after the dove case's OBJ2
  bal/dove_free at the way point) — the port had fired it as he walked by
  on his way to the dove's point, before the dove case (107's plan: the
  picture, then the freed dove 7.05 s later, where the code fires the dove
  at its point first). The dove itself is its case's too (0x45860d-
  0x45878f): the GoTo to bal/dove_free's hotspot (PCWalkPoint 530/420 —
  the mobile's walk had gone to the dove's own place, 747 in the PC room,
  2.2 s more), no far look (the mobile's FindLeftFar), the fire after the
  free dove's list start, StopMsg and in-place GOTO; and the smeared
  picture fires on arrival at the easel (PCUseSecondsTricked 0.167, OBJ2 at
  0x458931) with its clean (PCFixSeconds 1.5), where the port had painted
  3.56 s first — the plan's dove 134.1, picture 139.2, camera 157.8. The
  toilets of 102 and 105 (level_sofa's and level_piano's triggers have no
  toi/toiletstuffed) run the look handler after the visit instead
  (PCCaseHandler: `Routine._pc_case_visit_end`, `_pc_case_look`): the
  visit plays its own case — 102's sitting, shit_with_paper and grabpaper
  or, with the holder empty, the paper's case with its FIRE5 (no shout,
  its own `nopaper`); 105's puke — and then the bowl's IsVariant runs
  fcn.0047d9e0: the StopMsg, the GoToObjX, the doubletake, the fire, the
  shout, the clean. 102's laxative to the paper 15.85 s (E02: 15.9, the
  walk-by's surprise had fired the bowl 10.0 s after it, then the sitting,
  the paper 18.6 s later). The GoToObjX and the doubletake only when he
  does not stand on the bowl's hotspot (isActorAtObject, fcn.0047aa90: the
  room and the very point; 0x47daac -> 0x47dba5, `Pawn.pc1_at_point`) —
  the toilet cases end on it (102's LEAVE to neighbor_out, the same
  505/397; 105's GoTo), so the stuffed bowl fires on the list's StopMsg,
  1.92 s after the paper (E02: its `shout` icon 2.2 s after the paper's
  jump, the neighbour standing up from the paper straight into the
  shout; the port had looked 1.33 s first, 3.41 s). Level_Sofa's case 13
  then sets case 2, the beer (0x470563-0x47056b): under the profile the
  rush's end replays the interrupted action (`Routine._urgent_finished`),
  where the mobile's ContinueToNextAfterFinished advances past it to the
  sofa — E02's bubble: the beer after the loo. 109's pig, a walk-by of the mobile with no
  trigger either, is its station's tricked visit: case 17's IsVariant
  walks him to anc/pigout (PCWalkPointTricked, 521/420 against the pig's
  567/420; `Pawn._pc1_item_point`), case 18 fires it after its list's
  first update and StopMsg — no doubletake (0x46a542-0x46a5cc), the port
  had stood the walk-by's 1.5 s FindRight before it. The chain after it
  runs 0.85 s sooner, 0.8-1.6 s ahead of E09's thermometer where it had
  matched within 0.35 s — the case tick above.
- **The PC profile's Season 1 antenna run** (101's and 102's TV:
  PCSurpriseSeconds, PCReactLead and PCUseSecondsTricked with PCRunTo;
  RunToTrickedItem's PC branch and `Routine._urgent_arrived`; tools/pcref/
  pc_reactions.py ANTENNA_RUN): the case that finds the twisted antenna
  (101's 0x470ffd, 102's 0x46fe1a) plays `discover3` — the mobile's
  startle paced to its 8 ticks —, the next case sets the `shout` icon and
  pushes its list: the gait's message, the GOTO to the antenna, the gait's
  message back, the run's first move three ticks after the icon (the
  list's first update a tick before the message, the move inside the
  GOTO's first update two on); on arrival the GOTO's done tick, the
  message back, the class's next case calling the handler (fcn.0047dc70:
  its list's first update and StopMsg) — three ticks before the OBJ2's
  two, PCUseSecondsTricked 0.417 for the 0.167 before. E01's chain in its
  order since 2026-10-11 (the plan: the egg and the glue after his first
  kitchen stay): the microwave +0.10, the binoculars +0.14, the TV +0.19,
  the sofa -0.03 s from the thermometer's jumps (the TV -0.58 and the
  sofa -0.80 with the mobile's startle and an instant run).
- **The PC profile's Season 1 cases after a trick** (105's bowling ball;
  PCNextCaseSeconds, PCWhenTricked's PCOnce, `Routine._angry_done`,
  `world.pc_branch_of`): Level_Piano's tricked kick (case 9) is followed by
  case 10 — the football icon and a GoTo to the ball on its hotspot — and
  case 11's list: take_low, the ball's message and the gait's (4, the
  carry), the GoTo to the window, the gait back, throw_bowling (0x46e355-
  0x46e63c); then case 7's window shout as on any lap. The part before the
  walk stands where the kick left him after the shout, the next station's
  icon up (1.25 s), the throw and the shout are the window's visit right
  after the trick (5.33 s for 3.17, spent by that visit: the next laps kick
  the football again). E05: the football icon 0.26 s and the flower icon
  0.06 s from Badinfos' (the window had stood 3.2 s short).
- **The PC profile's pending phone** (`Routine._release_at_urgent_stop`):
  level_piano's `phone` trigger (anc/phoneringing, position house, always)
  posts a behaviour every tick; it waits while a job above the class is not
  abortable (a walk-by's handler list) and is taken at the class's next
  GoTo (fcn.00448180 -> fcn.00447d90; the cases' GoTos pass 1) — under the
  profile a walk-by's end takes the parked alarm, where the mobile's walk-by
  checks nothing and the tricked plant after it postponed the call past the
  loo (E05: rung during the picture's reaction, answered on the way to the
  plant; the port's had come 63 s later). Case 17's GoTo to anc/phoneringing
  is a PC walk (PCWalkPoint 500/380: down to the floor line, along it, up —
  33 ticks from the picture's 435/390, as E05's bubble has it; 20 before).
- **The PC profile's soap by a stuffed bowl** (PCThenLook,
  `Routine._pc_then_look`): the generic trigger handler (fcn.0047e120)
  answers `soap_on_floor` over toi/groundsoap with the bowl stuffed by
  fcn.0047e000's list — the slip's, then the bowl's look handler
  (fcn.0047d9e0, its GoToObjX and doubletake off the hotspot) — so the
  stuffed toilet fires after the slip's shout, before the rush's puke
  (E05: the doubletake 0.7 s after the slip's shout, the fire 13.0 s after
  the slip; the port's 12.5).
- **The PC profile's steps after a shouting fire** (PCAfterShout,
  PCAfterShoutFirst, PCAfterShoutCompound; `World.play_angry`'s S1 path):
  the fire step builds its own list — its clip, the `shout` icon, the
  shout, the StopMsg — and pushes it onto the neighbour's queue
  (0x47c015-0x47c031, fcn.00444d30: the queue's head), above the case's
  sequence, so the case's steps after a shouting OBJ2 or five-argument
  step play after the shout: the guns' and the horn's `give` and the
  hat's (114), the skipping rope's `take` (112), the chair kit's
  `disassemble` and the grinder's `give` (113), and after the repair
  where the case has it first — the gramophone's `close` (114), the
  airer's `take` (111). The stand had played them before the shout; the
  shout icon came 0.4-0.5 s late against E14's at the hat, the guns, the
  horn and the gramophone and 0.8 s against E12's at the rope, now within
  0.2-0.4 s like every other icon of the two levels (tools/pcref/
  pc_reactions.py; a ReuseAfterFix station's are its redo already, a
  flag-2 step's shouts nothing).
- **The PC profile's walk-by with a clip of its own and the tool's walk
  back** (111; PCOwnBeforeShout, `World._s1_fire_stands`;
  `Routine.start_urgent`): the burnt board's handler fires a five-argument
  step whose own clip (look_clothes, 3.5 s) is its list's first element,
  before the `shout` icon and the shout — the port had played it with the
  repair after the shout (E11's shout icon to the next 9.40 s, the port's
  12.95; now 9.46) — and the glued vacuum's walk back to its place and
  `give` are the tricked case's own GoTo and action, under the shout's
  icon, where the port's return urgent had shown the vacuum's (E11 13.37 s
  to the board's icon, the port's 11.95 with the vacuum's icon over the
  walk back; now 13.28). Every shout icon of the fourteen plans' videos
  against the port's (tools/pcref/shout_runs.py: the wut icon by
  template, its run to the next icon): within 0.2 s.
- **The PC profile's tricked bed** (109; `Routine.pc_think_icon`): the
  bed's clip icons (PCIconClips: BedIn, BedSleep, BedPinsJump -> sleep)
  stand for Level_Pig's case 7, the sleep's ICON; the tricked visit is
  case 6's branch before it (the pins' jump, the OBJ2, the switch back,
  0x469124-0x46933e), so a Season 1 tricked stand keeps the visit's own
  icon — E09's bed icon up to the shout's (277.1-279.4 s), where the port
  had shown the sleep's from the stand's start.
- **The PC profile's case after the dead flower** (108; PCNextTricked,
  `Routine._pc_next_tricked`): Level_Suntan's case 16 answers the poisoned
  can by its tricked branch (the SWITCH to anc/deadflower, the shout) and
  yields fcn.0045c600(ebx, 16, 15) with ebx = 3 (0x45cb2a): the coffee's
  case 3, past case 17 — the can back, the other branch's next. The
  mobile's RemoveActionByItem parks the can as action 1 for one more round
  (ActionManager.cs:781-789) and goes on to the deck chair; under the
  profile the parked can leaves at once and the routine goes on with the
  coffee, over the hall's floor. E08: the coffee's icon over his walk from
  the plant, the banana 7.07 s after the plant (the port's 7.14 with the
  banana where E08 slips him) and the coffee 26.96 s after it (26.94);
  the deck chair had come first, the coffee 46 s later. Open: E08's parrot
  tucks its head at ~45.0 s, the model's sleeps at 45.8 (its 72-tick timer
  from the last whine's end at 40.47, the neighbour through the kitchen
  door at 40.1; E08's door at ~40.4) — a timer of ~4.5 s for the model's
  5.33 there. The timer itself holds where the history is the code's: 112's
  dog, woken by the skate's list, whines while the neighbour is in the
  kitchen (to the list's move to fro/outside after the fallout, 0x462ca0)
  and sleeps 72 ticks after the whine in hand ends — 13.5 s after the skate's
  trigger in E12 (258.5 -> 271.9) and in the port (260.0 -> 273.5); 108's
  parrot counted fewer ticks before the neighbour came than E08's (E08's
  Woody still in the living room at 24.0 s, the plan's up the stairs at
  23.2: his crossing, the barks and the idle before the neighbour's arrival
  are the plan's, not E08's). Open, with numbers: E08's parrot whines
  toward the kitchen door until ~42.4 s (the neighbour's pass there under
  way at 41.5) and starts its `fallasleep` at ~44.6 — 26 ticks of idle,
  so 46 counted before he came, where his pass into the living room
  (~26.0, out of the door at 27.8) leaves 6 ticks after the bark's end
  (~25.5) by any reading here. The code read so far — state 4 decides on
  every tick its job is free, the idle sets the animation and no job, the
  room pointers flip at a door pass's start — would start the whine at
  his pass's start rather than at its end (on_rottweiler_enter): tried,
  the plan's parrot then sleeps at 46.3 instead of 45.8, further from
  E08's 44.6; not carried until the 40 ticks are found.
- **The PC profile's Season 1 leg pace** (`Pawn._pc1_marks`): a leg's
  one pace spreads its PC seconds over the mobile path as the pawn walks
  it — each step, straight at its target, ends within its MinDistToNextMove
  (`_min_dist`: an item's use distance, a walk-up item's or door's use
  height), and a back door's descent comes down at the near door's x where
  the far placement lies past it (the DESCEND state's snap, Pawn.cs:1735-
  1738). 103: the mailbox leg (0.39 u short of its x) ran 0.5 s fast and
  the bedroom's leg after the back door (0.17 u) 0.3 s slow. The pace is
  the path still to walk over the leg's PC time still to run
  (`Pawn._pc1_pace`, `_pc1_left`; the time counted in `Pawn.tick` on the
  leg's moving frames): the step machine's frames with no move — a step's
  arrival, the last frame's share of a step's walk — come out of it, where
  one fixed pace ran 103's legs 2-4 frames over their ticks (109 frames
  against 105, 234 against 230); a gait changed on the way (Woody's sneak
  toggled mid-leg) stretches the time still to run by the path's natural
  time at the new records over the old, as the fixed pace did — 110's
  sneaked descent from the bedroom's back door 2.8 s, the PC's 50 px down
  at 2 a tick and 35 along at 5.
- **The PC profile's Season 1 mover start, by the neighbour's animation**
  (`Pawn.pc1_anim`, `pcprofile.s1_start_ok`): a mover's first move along
  the floor takes the record's `start` px only from the standing
  animation of its facing by name — the actor's +0x3c against `ms1`
  moving right (0x47ccce, the string at 0x519624) and `ms3` moving left
  (0x47cd88, 0x51963c), fcn.00445070 reading it, fcn.00413780 comparing;
  the bonus had been taken from any standing. His animation: `ms` as the
  level makes him (fcn.0043ab40 sets it at 0x43ae7d through fcn.004450a0),
  so his first walk takes none; `mg` while a mover walks him; as one
  arrives the standing animation of its last move's facing (0x47cfb7-
  0x47cfdc: fcn.0047c7f0's facing into ms0-ms3, the table 0x51b610) — y
  last where the target's height is off the floor line, else x
  (`pcprofile.s1_arrival_anim`); a door pass leaves the far door's
  `leave`'s next (PCWalkDoor `next`, tools/pcref/pc_walks_s1.py); a stay
  leaves its last action's actornextanim, else its actoranim (PCNextAnim
  per visit, tools/pcref/pc_durations.py from tools/pcref/lap_model.py,
  which walks the laps with the same rule — `action` while the stay
  plays: no neighbour record animates ms1 or ms3 but a zero-time
  `leave`); a trick's flow its parts' (PCPoseAfter by the part's seconds
  key — the tricked stand, the repair, the fixing tool's take, use,
  shout, repair and give, the skate's fall and shout2 — tools/pcref/
  pc_reactions.py; the shout's by its record, `pcprofile.S1_SHOUT_NEXT`:
  shout2_extra ms3, shout2 ms2, the shout0s ms0); a GOTO of the reaction
  (the look's x alignment, the repair's walk) its arrival; a walk from a
  hideout he sits in (a GOTOENTER's stay cut by a run: 101's and 102's
  antenna shout from the sofa) opens with its LEAVE (the walk job's,
  0x475ce6), the stay's PCNextAnim (`Routine._pc1_in_hideout`). A walk
  the walk-by and slip handlers stop is the class's case run again after
  their list — its ICON, a new GOTO, a new mover from the animation the
  list left him in, the `start` px with it (106 on the original: the
  soap's slip and shout2_extra's ms3, ICON bath at 3136, the first move
  525 -> 507, 18 px; read until 2026-12 as the stopped mover going on,
  with none — a move too long). The idle laps: +0.0-0.5 s by the lap
  model (113 177.4 against 176.9); the bubble segments of the idle runs
  against E01-E14 0.21 tick long on average, |d| 0.44 tick over 38 (0.24
  short, 0.68 before; docs/PC_FIDELITY.md). Not known (the bonus taken as
  before): after a walk the profile keeps at the mobile's pace (the
  front door's) and after the mobile's own clips where the PC data has
  none; a run that cuts a stay's action (the pets' alarm) starts from
  the action's own animation — whether game.exe lets the action end
  first is not read. Woody's animation is not kept (his movers take the
  `start` as before): the actor is made with `ms` as the neighbour is,
  yet E01's entrance has his first move take it — the walk from fro's
  380 to the front door's 56 in 19 moves (with it; 20 without) puts his
  first command on tick 55, 4.58 s after the card, against the video's
  first walk at 4.57 s (tick 56 would be 4.67) — so his animation is set
  between, by a writer not found (+0x3c's setter, fcn.004450a0, has four
  callers: the actor's creation, fcn.004377f0's set with its GFX message,
  a listener's set-animation message, 0x440fd0, and a reset to none,
  0x438d64; the message's sender is not read). The neighbour's first
  walk from his made `ms` is 107's alone (to the balcony, right: none
  taken), its segment 0.4 tick long against E07, 0.6 short with it.
- **The PC profile's Season 1 tools and in-place stations**: a carried
  fixing tool's walk to its use goes to the tool's PCToolPoint
  (`Pawn._pc1_item_point`: 110's extinguisher to bal/barbecue_burn, where
  the mobile's walk heads for the fuel beer it fixes; the walk back to give
  a tool is the tool's own); a station used where the mobile stands him
  whose PC point is off his stands the PC GOTO's ticks first
  (`Routine._pc1_inplace_walk`: 110's plant spray after the extinguisher),
  and where the points agree the GOTO's three no-move ticks (a GOTOENTER's
  one before its ENTER), on a visit that opens its PC case (PCCaseGoto:
  110's barbecue after the plant); a
  station's repeat visit and a split case's later visits stand none (105's
  piano after its repair, 111's machines, 113's drill).
- **The PC profile's shared step, one trick** (`Routine._pc_pair_defer`,
  PCPairNext): a station of a step two mobile stations share, tricked
  alone, pays at its record and plays its SHOUT and repair after the
  partner station's visit, as the step does (203's chili paper: the flush,
  then SHOUT 0 and the repair) — the mobile's AngryWithoutAnimations pays
  silently; with the partner tricked too the partner's visit plays the
  pair's reaction (PCPair).
- **The PC profile's 205 table**: a MutexAction whose item carries a PC
  stay is timed by it and goes on (`Routine.pc_mutex_left`; the other
  role's PawnToAbortMutexOnFinish then leaves it alone): his mat, the
  `talk` and the 72-tick wait. ItemToStopInfiniteAnimation cuts the
  item's loop PCBehaviourAt into the stay (the `talk`'s behavior=
  "pingpong", posted as its 3-tick job ends and answered on the next
  tick: 0.33 s); an item not in its loop yet passes its next use at once
  (`Item.pc_cut_pending`, every clip skipped). An item's own use clips
  run at PCItemClipSeconds while another role uses it hidden
  (`World.play_use_item_anim`: Olga's mat). Her table mutex ends with his
  play (the use's PawnToAbortMutexOnFinish: `sun` is posted as the play's
  job ends).
- **The PC profile's return to a tricked station** (PCTrickReturn,
  `Routine._pc_defer_angry` / `_pc_return_use`): the tricked use pays as
  it ends and its angry set waits for the station's next visit, reached
  at a run, after `pant` seconds standing (205's nailed skis). The step
  that runs him back is run in the ride's last tick and its mover moves
  the tick after (the goto in 3279 on the original, the first move 3281,
  the ski reached in 3305); the run ends on that step's own hotspot
  (`x`, `px`: the nailed guarded skis', 5 px lower than the put's — the
  next walk leaves from there, two ticks longer); the stand is the list's
  tick and `pant`'s job (36 ticks to the SHOUT, the arrival's frame none
  of them: `_pc_hold_skip`). The return stands in the lap's place of the
  station's next visit — no `putski` that lap —: its slot of the per-visit
  values passes with it and the item is left as the put's leg would leave
  it (the mobile's prime toggle), else the lap after played the put first.
- **A trick the PC plays only once another item is taken**
  (PCTrickNeedsTaken, `Routine._pc_kept_start`): 205's chef takes the
  tube out of the eel basket while he has his glasses — his step,
  0x10024929, takes the chef that is in the scene, and he is blind only
  once his count ends on glasses that are gone (his own script,
  0x10023902). The visit that finds the trick laid and the glasses in
  place plays the other arm at its seconds (`take_tyre`, the tube's hide,
  `cut_eel`, `eat_eel`: 111 ticks to the next icon, no SHOUT, no record)
  and the trick is out of the scene (`World._fix`: the eel basket takes
  another tube). The mobile pays the tube whatever the glasses.
- **The PC profile's 207 board** (`Level207MotherBehavior`): the board's
  sets keep their WaitWatch, released as the Mother sits in her deck
  chair (her DeckChair use); at her get-up — the end of her chair's bar,
  the PC's check — she sleeps on while he is in the pool room (his PC
  room the board's zone), the get-up queued behind the held sleep.
- **The PC profile's 210 check** (`MotherWakeSleepBehavior`): her look's
  start is the PC's check at her nap's end — he in his chair: the look
  held until his `pc_flag4` clears, then her get-up and call; else the
  look once and the sleeps again (no check on his current item).
- **The PC profile's same-object stations** (`Pawn._pc_departure_step`):
  a routine actor bound for a station whose PCApproach names the PC
  object it stands at is put on the station with no walk — the GoTo
  returns at once there (210's Mother between her chair and her call,
  206's weights, 213's Olga at the picnic); Woody walks as before.

Standing in the open while the routine passes through your zone gets you caught;
19 of the 28 levels do exactly that to an idle Woody within three minutes.

## Alerters and the alarm plumbing (§6)

The sleeping pet is an `Alerter` item running a three-flag state machine
(`Alert`, `Awake`, plus "asleep" as neither) in `Alerter.Update` and its
coroutines; `runtime/world.py`'s `AlerterFSM` ports it method by method.

**Waking up.** `Alerter.CanSeeWoody` needs Woody in the pet's zone, not hidden,
and *not* "sneaking" — where `Woody.IsSneaking` is true both when the sneak
toggle is on **and when he stands still**, so only a moving, walking-openly
Woody wakes the pet. Seeing him starts `CoRoutineWoodySeeAlerter`: after
`AlerterDelay` seconds (re-checked at the end) the pet plays
`AlertSequenceStart` plus the directional bark (`AlertLeft`/`AlertRight` by
which side Woody is on), and the bark chains on itself while the alert holds.
The pet's sprite is the `SleepSequence[0]` frame at load, because
`Alerter.Start` plays the sequence instead of an idle — its `IdleNormal` is
`NONE`, which everywhere else means "no sprite" (six of the seven pets were
invisible until this).

**Woody flinches.** The same coroutine calls `Woody.PlayShortFearAnimation`:
`PauseMovement`, a blocking `FearShortLeft/Right`, and `RestartMovement` when
it ends — the path is kept, not dropped; Woody stalls mid-run and walks on.

**The neighbour investigates.** `CoRoutineRottweilerHearAlerter` (same
`AlerterDelay`) raises the alarm: `ActionManager.StartUrgentAction` aborts the
current step and runs him to the pet's target item; a `PostponeAlarm` action
parks the alarm until the action ends, and if he is mid-`MutexAction` the alarm
defers (`WasAlerted`) until he next moves. Arriving plays the surprise/search
set, then the routine resumes where it left off.

**Begging and going back to sleep** — `Alerter.OnAnimationSequenceCompleted`:
the neighbour entering the pet's zone plays `PoorSequence` (begging, no chain),
leaving plays `WakeSequence`; when a completed sequence finds Woody no longer
visible it drops `Alert`, and drops `Awake` into the `SleepSequence` **only if
the neighbour is out of the pet's zone too**. That guard is why the unit test's
pet "refused" to sleep: Level113's neighbour *starts* in the dog's zone. With
him elsewhere the full cycle closes — bark at t=0.0, alert dropped at t=3.1,
asleep again at t=11.2.

**The dog whistle** (114's IT_Dogwhistle from the study's DeskDrawer:
`Item.OnIconPressed`'s WakeAlerter arm plays Woody's `Whistle` and wakes the
level's alerter, Item.cs:2190-2195; `World.blow_whistle`, the `whistle` plan
leg and the viewer's W press its icon). Under the PC profile the press is
Woody's `dogwhistle` (`World._pc_whistle`: level_hunter's objects.xml, the
`dog` actor's record — the whistle clip, time auto 20, an ACTION step of 22
ticks, PCWoodySeconds; the pet named by PCWhistlePet, tools/pcref/pc_woody.py):
its noise 1 at the step's start is located at the action's object, the dog
(fcn.004729c0 at 0x477724), so the pet's `wakeup` trigger in its room fires
the next tick (`AlerterFSM.pc_noise_wake`: the `wakeup` action, then the
awake idle — no bark with Woody away); its behaviour `whistle` is posted as
the step ends (fcn.004728d0 at 0x4778e7) and delivered the tick after
(`pc_whistle_heard`): the pet class's flag +0x1d, which an awake pet's next
free step barks on (0x45c2ae — noise 2, the neighbour's alarm), one asleep
first waking. Only the whistle of the chest's two items whistles under the
profile (the gunpowder's icon is a plain one there, where the mobile's
shared Item makes both whistle). A PC pet action ends with its timer
whatever its clip's loop flag (`AlerterFSM._play`: the dog's whine,
DogPoorRight, is an InfiniteLoop clip that had held its step for good).

**`NoticeWhenEnterZone`** rides the same plumbing without a pet:
`TrickItem.Start` registers the item in `Zone.NoticeOnEnterItems`, and the
neighbour entering the zone of the tricked item runs `RunToTrickedItem` — a
startled look (`PauseMovement` + single animation), then the urgent run.
Verified on Level102's TV: 20 points and `FuckedUp`, since `CanFix` is false.

Level112's dog is an *inactive* GameObject and nothing in the level's data
references it — no `ActivateItemAfterFix`, no behavior, no script. It is dead
content in this build; the port gates the FSM on the sprite's existence,
which only active objects get. The PC has it: level_fitness's level.xml lays
the dog asleep in the kitchen (`kit`, 330/410 — E12's frames show it there),
so under the profile the overlay activates the remaster's Dog and moves it
into the kitchen's zone, the PC x on the zone's span (tools/pcref/
pc_pets_s1.py; the seven other pets stand in the PC's rooms already), and
the skate's list wakes it: its element before the slide (0x4631aa,
fcn.0047c6c0 over fcn.00462d90) posts `wakeup` from the neighbour to the dog
(fcn.004728d0), which reaches it with the slide's first move (PCWakePet,
`World.pc_wake_pet`: the pet class's slot 4, asleep -> state 3; E12's dog
sits up as he flies out of the window, 262 s). 109's parrot is fed by the
neighbour (the remaster's Chili TrickItem and Alerter share its GameObject):
Level_Pig's case 26, after case 25's GoTo to the living room, posts `wakeup`
to it and walks to it (0x46b00d), case 27 posts `pause` before the feeding
(0x46b0bd), case 28 `resume` (0x46b468) — PCVisitPosts on the Alerter,
`World.pc_visit_post` from his zone change into its room, the stay's start
and, a tick after its end, the next case (`AlerterFSM.pc_post`: the class's
filter, slot 5, sets and clears +0xc, under which its update and slot 4 do
nothing). E09's parrot sits up as he comes to feed it and is awake as he
leaves (101-110 s), where the remaster's slept through; the profile's wakes,
whines while he is in the room, and sleeps 6 s after he leaves. A PC pet
action (the wake-up, a bark, a whine) is a job of its ticks on the pet's
queue and ends with its timer (`AlerterFSM._play`, pc_job_left), whatever
clip the station's stay plays over the sprite meanwhile.

## The HUD

`HUD.cs` (1491 lines) is serialized whole on every level — textures as
external PPtrs, layout as rects, the face strips as TextAsset file-name
lists. `tools/export_level.py` resolves all of it into a `hud` section
(re-exported with the rest of the JSON verified byte-identical), and
`runtime/hud.py` ports the drawing and the input:

- **Coordinates** are `Helpers.AdjustRectangleRelatizeSize`: a rect's x/y are
  screen fractions, its width/height design pixels over 800×600. The mouse
  test is `Helpers.PointInRect` (Unity's y is bottom-up; SDL's is already
  top-down).
- **`DrawHUD`'s order**: base bar (the Mother levels swap in the alternate
  art), inventory (real icons — `inventory/I_<type>_{hov,norm,pres}` for
  Season 1, `inventory2/<type>_{hovered,std,down}` for Season 2 — with
  selection, hover bubbles after 1 s, and paging arrows), buttons (power,
  complete-episode once `Won`, sneak with its toggle state, info), the angry
  meter (the full strip clipped bottom-up by `AngryMeter`, plus the whistle
  `HUDAnimation`), the trick coins (the `InitializeTricks` ladder layout with
  its count-dependent fudge factors, the celebration strip on a new trick,
  the statue), the clock, the faces (idle/laugh/sleep/angry strips driven by
  `HUDAnimation`), the think bubbles with the current action's item icon
  (`RoutineAction.BubbleIcon` → `Actor.BubbleIconPath`, a Resources string —
  the Alerter's mad icon included), the score screen, and the angry count.
- **The clock** is `GameInfo`'s: timed games count down from `TimeMinutes`
  and end the game at zero (`TimeUp` → the score screen), untimed ones count
  up; `NFH2Path` hides it.
- **The score screen** ports `CalculateScore` / `CalculateRating`: viewer
  rating = trick scores + completed × `CompoundTrickScore` (capped by the
  angry count outside tutorials, at 100 overall), the Season-2 formula
  `completed × 90 / total (+10 at exactly one angry tick)`, the
  EXCELLENT/GOOD/PASSED/FAILED/TIME UP bands, and working Restart / OK
  buttons.
- **`CheckClick`** consumes HUD clicks before the world sees them: icon
  selection, paging, the sneak toggle (`Woody.ToggleSneak` — Season 2 only
  flips the flag, it has no sneak sprites), power (the in-game menu is not
  modelled), complete-episode (`FinishGameOnHUDClick`), the faces.
- **Text** renders through SDL_ttf with the game's own faces:
  `tools/extract_strings.py` carves the Font assets' embedded TTFs (the
  acmesa and bluehigh families, 36 per season) and pulls the localization
  TextAssets (`Localization/Final/`, nine languages, `KEY<>VALUE` lines) into
  `fonts/` and `strings/`. Each `GUIStyle.m_Font` resolves to its face name
  in the hud section — the clock is acmesa22, tooltips bluehigh18 — with the
  design size baked into the name; `LocalizationManager.GetString` backs the
  rating messages, the Restart/Ok buttons, the `Use X with …` tooltip pieces
  (`Woody.UseString`/`WithString` keys off the pawn), inventory names and
  hover descriptions. A `MoveOnly` action's think bubble shows
  `MoveZone.BubbleIcon`, resolved by the exporter (four levels use it). Sizes
  still approximate `LevelDataGUIRenderer` by plain screen scaling.
  `HUDProgressBar` depends on the unported `ProgressBar` actions and is
  skipped.

## The level behaviors

`runtime/behaviors.py` ports every `ActorBehavior` / `RoutineBehavior` /
`SearchBehavior` subclass the scenes actually wire — 47 classes across both
seasons — plus the hook plumbing they hang from:

- **The hooks** come from the animation controller: `InitializeCurrentAnimation`
  fires `Owner.BehaviorPlayAnimation(name)` on *every* animation set, and
  `Refresh` fires `Owner.BehaviorOnAdvanceFrame(CurrentIndex)` right after each
  frame advance (AnimationControllerBase.cs:112-114, 384; Actor.cs:93-115).
  `AnimPlayer` exposes both as hook lists. The sequence-ended hook exists only
  on the Rottweiler (Rottweiler.cs:448, 514-524) and fires when a *real*
  `PlayAnimationSequence` drains — the `PlaySingleAnimation`-with-delegate
  wrappers (door passes, startled looks, fears, Woody's single-shot uses) pass
  `as_sequence=False` and stay silent. `CanSeeWoody`, `OnCaughtWoody` and
  `CanCheckSurpriseActionFar` gate detection, the catch and the zone-change
  alarm check (Rottweiler.cs:209-216, 1218-1239; Mother.cs:103-124), and
  `Pawn.RoutineBehavior` gets `OnMoveToRoutineAction` / `OnStartRoutineAction`
  from the two `StartAction` paths (ActionManager.cs:119-124, 165-168).
- **Wiring is data**: `Actor.Behavior` plus `SecondaryBehaviors` on the pawns,
  and on five items (the Vacuum, GroundSkates, PoolBoard, Bird perch, Mug) the
  *same component instance* rides the item's controller too, so both frame
  streams feed one state machine — the original relies on that.
  An inactive GameObject's component neither updates nor hooks.
- **`AnimationGUIDepth` is runtime state**: behaviors reshuffle draw depths
  constantly (Level201/211/213, SandCastle, ParrotLedge), so the viewer now
  re-sorts sprites by depth every frame instead of once at load.
- **The sequence model** grew `SetSequenceOverride` (redirects the next
  `PlayNextSequenceAnimation` pull; MotherWakeSleepBehavior and the Mother
  urgent both use it), `OnLastSequenceElementPlaying` (the `AlertNext` phone
  ring, Rottweiler.cs:256-263), and the two in-sequence name-hacks —
  ChairAssembly's hide at index 1 and Olga's `TowelSleep` turning itself
  infinite (AnimationControllerBase.cs:261-275).

Alongside the behaviors this pass ported the triggers they sit on:

- **The walk-nearby slip** (`Rottweiler.UpdateWalking`, cs:833-849 +
  `RoutineActionSurpriseNear`): a tricked `NoticeWhenWalkNearby` item within
  `NoticeWhenNearTrickedDistance` interrupts the walk with the facing-matched
  surprise set; a tricked one goes angry at the stop. This is what starts the
  Level112 skate ride.
- **The SameZone yell** (ActionManager.cs:442-481, Rottweiler.cs:485-510): an
  urgent run to *Dog* or *Chili* in the pawn's own zone starts the action at
  once, walks him over, yells the `SurpriseSequenceLeft` within 0.05 of the
  target, and a first element named `Angry` then fires the DirtyCarpet urgent
  that `OnChangeZone` always skips.
- **The phone alarm chain** (`Item.OnIconPressed` via HUD.cs:944,
  `RaiseAlarm`, `Rottweiler.OnAlarmRaised`, `PhoneBehavior`;
  Item.cs:2176-2209, 2429-2448): clicking the mobile's inventory icon stops
  Woody, plays `DirectUse`, and `ActionDuration` later the neighbour runs to
  the alarm item for a full use. `AlarmNextAction` (Level105RoutineBehavior's
  gate) re-checks the pending alarm when the routine advances
  (ActionManager.cs:39, Rottweiler.cs:897-901).
- **`ActionsToAddInGame`** (ActionManager.cs:814-842): the Mother's use of the
  tricked `ChangeActionsWhenTricked208` Fifi splices the serialized extras
  into both her and the neighbour's routines (TrickItem.cs:1253-1262).
- **KidActions and the Kid pawn** (ActionManager.cs:394-419, Kid.cs): the Rake
  visit starts the kid crying, Olga's mat hands him the remote, the bridge
  rail brings the submarine back — fired from `StartNextAction` only, which
  is why the port distinguishes `first`/`advance` (StartNextAction) from
  `skip`/`start` (bare StartAction) resumes; the urgent-skip resume never runs
  the extras (ActionManager.cs:608-648).
- **The walking props** (RoutineActionUse.cs:181-200, Rottweiler.cs:939-1030):
  `CakeAction` / `GiveFifi` / `GiveSkates` and their removals swap the whole
  walking set — pie, bowling, Fifi, ski and WC variants, including the portal
  climbs; Mother and Olga run in urgent moves (Mother.cs:183-234).
- **The SearchItem state switcher** (SearchItem.cs:214-244): each
  Tricked x Primed combination plays its Full/Primed/Tricked/Empty animation
  once — Level206's Fifi-harpoon poses ride on it.
- **A frozen manager swallows urgents**: `StartUrgentAction` and
  `StopUrgentAction` both return silently while `Frozen`
  (ActionManager.cs:604-606, 657-660) — the skate ride depends on the parked
  resume staying parked until `ScriptUnfreeze`.

### The pattern files: Season 2's frames and sounds lived in TextAssets

`AnimationInstance.SetupPattern` parses `PatternFile` — a TextAsset with the
frame indices *and* the sound keys — and 3917 Season-2 animations (plus one in
Season 1) carry their timing there rather than in the serialized
`Pattern`/`Sounds` fields. The exporter now resolves those files inline
(`tools/export_level.py`, `parse_pattern_file`), which changed every Season-2
level JSON: animations that played a raw 1-frame range now run their real
patterns — the ski slide is 116 frames long — and Season 2 gained its
frame-keyed sounds. Season 1's re-export is byte-identical. Every frame-index
check in the Season-2 behaviors (`FifiPutLeft` 12, `MotherPoolLadderLeave` 49,
`RiceToiletPaper` 100/120/180, the Mug's 25/57, the pistol's 65, the cow's 27)
was dead before this.

### Divergences this pass caught or documents

- **Pawns never actually hid.** `Pawn.SetHidden` sets `AnimController.Hidden`
  (Pawn.cs:1464-1467), and the transit code hides the controller for every
  pawn (Pawn.cs:1615-1635, 1661) — but the port kept a `Pawn.hidden` field the
  renderer never read. Door passes, `HideOwnerDuringUse` and the mutex parks
  now hide the sprite itself (`Pawn.set_hidden`; Woody's override still flips
  `Hiding` instead, Woody.cs:1086-1089).
- **The Level112 skate ride parks, by the source's own arithmetic.** The
  comeback run's arrival door sits at x=5.03 with `ExitAnimation Stand_Left`;
  `BreathLocation.x` is 5.0 and `MinXDelta` 0.3, so the door-exit stand
  triggers `Breath()` — which the very next `UpdateWalkingAnimation` kills.
  `Stand_Left` has 6 frames and `BreathEndFrame` is 29, so the Shout never
  fires and the manager stays frozen; only a caught Woody (`OnCaughtWoody ->
  End`) unparks him. The port reproduces exactly that. Also
  `SurpriseSequenceLeft` on the skates is empty — the original throws in
  `PlayNextSequenceAnimation` and parks the slip when he walks up leftward;
  the port's empty sequence completes at once instead (the same convention
  the invisible valves rely on).
- **Audio-only arms are noted, not faked**: Level105's phone-ring and
  Level114's gramophone toggles drive looping `AudioSource` objects, outside
  the port's frame-keyed sound model; their gate flags and counters are kept.
- **`TrickProgressBarBehavior` keeps state only** — the `ProgressBarTrick`
  overlay belongs to the unported progress-bar rendering.
- **`BirdMovementBehavior`'s cadence**: the original schedules one
  `Invoke(MoveTowards-step, DelayTimeToMove)` per Update; the port keeps a
  timer queue with one 1/60-s step per firing, which is the same movement at
  the same delay.
- **`GameObject.SetActive` is approximated** as sprite visibility plus the
  click collider (`World.set_active`, and by-name quad toggling for the bare
  wash-bucket objects).
- **Dead hooks stay dead**: `ActorBehavior.OnPlayAngryAnimation` has no caller
  in the build, `Level.LevelBehaviors` is empty in every scene (only the
  no-op `LevelNFH2TutorialBehavior` subclasses `LevelBehavior`), and
  `Level212Behavior`'s branches are empty in the shipped code.
- **`RottweilerUseTrickedLinkedAnimation`** joined `sequence_for` — the
  linked-pair head of `TrickItem.PlayAnimation` (TrickItem.cs:804-816) — since
  Level207/210's behaviors rewrite it at runtime.

## The use side-effects

The block `RoutineActionUse` and `Rottweiler.PlayAngryAnimation` hang their
flags on, ported end to end:

- **The started run** (RoutineActionUse.cs:201-307, in source order): the
  toilet flag, `TeleportRottweilerOnUse`, the tricked hide-after, the whole
  `HideObjectDuringUse` family (`...Tricked`, `...TrickedWithDelay` through
  the Invoke queue, `HideChildRendererDuringUse`, `ObjectToHideDuringUse[Tricked]`,
  `ObjectToActivateDuringUse`, `PawnToHideDuringUse`), the linked-tricked
  layer swap, the prime/trick-after-use tail, and the Bed mark
  (`IsRottweilerSleeping`, which also refuses Woody the bed —
  TrickItem.cs:537-541).
- **The stop run** (cs:386-535) fires on *both* stop calls of a tricked use,
  exactly as the original calls StopAction twice around the angry set: the
  door and item unlocks (`Door.Unlock` switches to the alternate idle and
  reopens the zone graph), the four exit deltas with their one-shot aux
  flags and the `DontUseOn` and `WasPriming` gates — the positive-component
  check on the item deltas is the original's quirk and is kept — the
  unhides, the after-use hide/show, the layer restore, and the Harpoon
  hand-off (cs:541-545) paired with the LaunchPad head
  (TrickItem.cs:896-902).
- **`PlayAngryAnimation` is now the whole method** (Rottweiler.cs:552-797):
  the `DontGetAngry` resets, `CheckFinalPosition` (with the
  `FinalDeltaLocation*` triple, the exact variants and the `NormalPosAux`
  one-shot — also run from `StartNextAction` for
  `UseFinalPositionsInBeginning` and the WaterPuddle), the Chef /
  ChairAssemblyBook / LiveBull / MumStatueFootStool name-hacks,
  `HideObjectDuringAnimation`, `ShowObjects`, `ChangeItemAnimationWhenAngry`,
  `ObjectToShowBeforeAngryAnimation`, `PlayBeforeAngry`, the compound
  double-count guard, the extra-angry insert with its sand-castle gate,
  `FixDirectly`, `AngryWithoutAnimations`, and `ReuseAfterFix` restarting
  the action instead of advancing.
- **The affected-pawn choreography** (Rottweiler.cs:737-753, 820-831;
  RoutineActionHitPawn / RoutineActionWaitInFear): a tricked
  `PawnToAffectWhenTricked` item parks the neighbour in his fear loop
  (`WaitInFearAction`, whose pose `ChangeHitPawnAnimation207` rewrites for
  the sand castle and shell), sends Olga or the Mother over — the hit
  sheets contain the neighbour, so the target hides — and
  `ContinueAngryAnimation` plays the parked angry afterwards, against the
  `ItemToIgnoreNextTime` re-entry gate. Olga's simultaneous tricked-use
  (`UpdatePawnToAffectAnimation`, Item.cs:868-882) and
  `ChangeItemAnimationWhenAffected` ride along.
- **The toilet run**: `CauseRushToToilet` → `MoveToToilet` → the serialized
  `ToiletAction` as an urgent full use, with `FeelSick` switching the walk
  and portal sets to `RunWC*` and the flags clearing on the use end
  (Rottweiler.cs:542-550, 863-892; TrickItem.cs:683-686). The `Toilet`
  subclass with its no-paper branch instantiates nowhere in either season's
  data.
- **Woody's side**: the use teleports (`TeleportWoodyOnUse`,
  `SetWoodyXOnUse`, `WoodyTargetY`, Olga's `SetOlgaXOnUse`), `PreUse`'s
  `HideBeforeUse` / `HideOtherObjectDuringWoodyAnim`, `InternalUse`'s
  `HideAfterUse` / `ShowAfterUse` / `HideDuringWoodyAnim` with the layer
  swap and the show-at-next-single restore, and `HideDuringWoodyUseAnim`'s
  per-frame watch (Woody.cs:237-250, 381-385, 520-533; Item.cs:1919-1953,
  2225-2235).
- **The items act their use**: `PlayUseAnimation` / `PlayTrickedAnimation`
  play the item's own `UseNormal` / `UseTricked` pose or sequence during
  the neighbour's use, `OnUseEnded` returns it to idle (or
  `AnimateAfterUse` does, via the controller's animation-ended delegate,
  which also serves the zone poses' return — TrickItem.cs:688-695,
  947-994, 1059-1079).

### The tricked overlays were drawing all along

93 items carry a `TrickedObject` — a separate quad whose `Renderer.enabled`
ships **off** and flips with the trick (`SetTrickedObjectHidden`,
TrickItem.cs:295-299, 400-410, 442). The exporter never read the renderer's
enabled byte, so all 125 disabled overlay quads (the dirty microwave, the
glued binoculars, the slippery floors...) drew from level start, under the
sprites. The exporter now emits `renderer_enabled` plus the GameObject id
per quad, the renderer honours it, and `SetObjectHidden` /
`SetActiveObjectHidden` toggle the quads too — the overlay appears on the
trick and vanishes with the fix, and `CheckDestroyWhenTricked` also drops
the notice registrations (TrickItem.cs:656-665).

An `Urgent` routine action is approached at a run
(RoutineActionMove.cs:68-75; the 206/208/210 Mother calls), its
`ContinueToNextAfterFinished` then matching the port's normal advance, and
`FreezeAfterCompletion` parks the manager (ActionManager.cs:539-543) — its
two data uses both sit behind the unported tutorial flows that also
unfreeze them. Still open here: `ChangeLayerInTricked`,
`IgnoreTrickedExitDelta` and `frozenDuration` are serialized but carry no
live data or code path; `KeepAnimationsInMemory` manages texture memory the
port does not model. The L211 `DelayToiletBehavior211` arm of the hit
(RoutineActionHitPawn.cs:23-27) is dead in the shipped build — it compares
`GameInfo.Instance.Olga` with the hit's `Target`, and the only callers of
`RunToHitPawn` (Rottweiler.cs:741, 752) pass the Rottweiler; the port keeps
the writer (`StopOlgaInfiniteLoop`) and the live `else` arm.

## Testing against the original

`runtime/record.py` drives the real `Viewer` deterministically — a fixed
60 Hz clock, scripted input, a numbered frame every 1/fps seconds and a JSON
state line every tick (Woody's position/state/animation/lock, active door
animations, the HUD face frames, routine states, the clock):

```sh
python3 runtime/record.py levels/s1/Level101.json /tmp/rec --seconds=8 --fps=2
# script lines: wait N | click X Y | clickworld WX WY | clickitem Name |
#               key sneak | inv N        (--script=file)
ffmpeg -pattern_type glob -i '/tmp/rec/f*.png' \
    -filter_complex 'scale=200:150,tile=6x3' -frames:v 1 /tmp/rec/sheet.png
```

The contact sheet gets eyeballed, `state.jsonl` gets asserted on. For the
reference side, pull the original's gameplay video (yt-dlp + ffmpeg), cut a
coarse grid to locate the moment, then a fine one, and hstack a frame pair.
This loop caught two real bugs the flag-level tests had passed over:

- the texture cache tried every candidate exact-case before its
  case-insensitive pass, so the base-name candidate kept hitting the old
  colliding flat faces and the portraits sampled a third character's strip
  (the flat `idle_0003` hash-matches neither Woody's nor the neighbour's);
- the camera showed the void past the house — `CameraMover` clamps the
  viewport corners into its serialized `[MinX,MaxX]×[MinY,MaxY]`
  (CameraMover.cs:378-394), now applied after the follow. The reference
  frame and the port's, side by side at the entrance moment, agree on
  layout, clock, HUD and the door pass; the original's wider slice is the
  phone's 16:9 against the design 800×600.

## The sleep bars

`ProgressBar`/`HUDProgressBar` are ported whole (ProgressBar.cs,
HUDProgressBar.cs). The bar's GameObject ships inactive; `Item.Use` turns on
the Rottweiler-actor bar at its head and the Mother-actor bar at its tail,
`MotherUse` and `RottweilerPrime` their own (Item.cs:831-834, 861-864,
1110-1113, 1322-1325). The fill runs while the item's
`CurrentAnimationSequence` matches an entry and `CurrentSequenceIndex` sits
in `[start, end)` — both stamped from the use dispatch and the sequence step
hook (AnimationControllerBase.cs:277-284) — and `SetSleeping` drives
`Pawn.IsSleeping` (a detection gate), the HUD sleep/blind faces, the
think-bubble disable and the face drain overlay. A `CanSee`/urgency latch
kills a non-`Mother210` bar for the level (ProgressBar.cs:125-142).

A data observation, not a divergence: the serialized `Duration` is only the
fill-rate denominator. `Refresh` runs `ResetAnimationTime` after
`StopSingleAnimation` has switched to the next element
(AnimationControllerBase.cs:137-141), so every element after the first lasts
frames/FrameRate — the bed's 2-frame 2 fps `BedSleep` a full 1.0 s, and the
bar's [2, 31) window of 29 elements ≈ 29.0 s against Duration 29.3: the bar
fills to ~99% and the neighbour wakes on the last element. (An earlier build
ticked every pawn controller twice per frame — 0.5 s per element and a bar
at ~50% when he woke; that was the bug, not the design.)

`Item.OnSequenceIndexChanged` (Item.cs:2693-2726) rides the same step hook:
the six `AnimationsToControl` tables hide/show the item — or another item —
at their start/end element indices, including the shipped quirk of showing
the *hide* target on the last item index (cs:2722-2725).

## The walk-through stairs

All 116 Season-2 transitions are `ComplexMove`, and the original never warps
them: `Helpers.LinkNodes` (Helpers.cs:225-357) expands each hop into walk
steps — `NFH2Stairs` pairs walk the pawn diagonally to the far side's
per-pawn `GetTargetLocation` (Item.cs:2010-2050), flat pairs walk through at
`TargetLocation`, and a `TransferToZone` step runs `ChangeZone` with the
zone search reactions. Woody's mid-stairs re-click shapes consume the
`Helpers.StepIndex`/`FirstStepIndex`/`DonePassingHelper`/`OriginalStartZone`
statics verbatim, and `FindPath` starts from `GoZone` when he is already
crossing (Helpers.cs:86-106). Pawns claim both sides of a transition while
passing (`PassingPawnTransitionNFH2`, Pawn.cs:996-1030) and stand when the
pair is held; `PassingComplexMove` and the `DonePassingToOtherZone`
y-tracker (Pawn.cs:319-342) now sit in both catch predicates as themselves
(GameInfo.cs:189, 198). `AdjacentZonesEnabled` is per-pawn data — Season-2
Olga ships without it and walks the stairs unclaimed, as shipped.

The y-axis arrival guard, closed with numbers: an urgent (running) vertical
approach steps `RunningDoorForceMagnitude/60 = 1.6/60 = 0.0267` per tick
against an item step's arrival window of `2*ItemUseHeight = 0.02` — under a
fixed 1/60 clock the position oscillates around the target forever (walking
speed, `0.8/60 = 0.0133`, always lands). The original runs the same
arithmetic in `Update` under a *variable* `Time.deltaTime`, whose jitter is
the only thing that ever breaks the loop; its resting error is anywhere up
to `MinDist = 0.01`. The port extends the existing x crossing guard to y —
cross, snap to the target, arrive — which rests at error 0, inside the
original's envelope, on the first crossing. Not an open question: the
outcome is the original's converged behavior, reached deterministically.

## The dexterity minigame

`DexterityComponent` is ported whole (DexterityComponent.cs): the GUI rects
anchor at the component's screen position after `SnapToWoodyImmediate`, the
pick drifts on a once-a-second random vector (`Dificulty` 2) against the
player's touch/mouse delta, the margin clamp swaps in the alarm field and
boosts the drain to 1.2, and the fill follows the center-distance sway
(cap 25, win 85, lose 10 with the `DexterityCannotLose` floor at 12).
`CanWoodyUse`'s chain (Item.cs:1438-1507) arms the search and trick-item
branches — Woody loops his `DexterityAnimation`, the component enables, the
use is refused — and the `DexterityDone` pass unlocks, spends the unlocker
(unless the keep flags say otherwise) and falls through to the normal take.
Losing plays `DexterityFailed`, restarts the game and alerts the
Rottweiler: at once if he is walking, else deferred through
`RottInAnimation` to the item Update watchers (SearchItem.cs:245-251,
TrickItem.cs:243-249). The viewer feeds mouse deltas, freezes the camera
and mutes clicks while `IsDexterityOn`.

Under the PC profile the same field plays the PC original's game instead
(`DexterityState._pc_tick`, docs/PC_FIDELITY.md 2.6): the item's
`PCMinigameTicks` (its PC action's `time`) and `PCMinigameLevels` (its
combine.xml startlevel / endlevel) from the levels/pc overlays, the thumb
moved one to one by the mouse, rated 4..-40 a level tick by its distance to
the middle and pushed by GameLogic.dll's three-sinusoid wobble; the count
reaching `time` wins, below 0 loses. The field is GFXEngine.dll's
(`hud._draw_pc_game`): its middle is Woody's `minigame` hotspot, 150 px
above his place for the game (generic/objects.xml,
`pcprofile.S2_GAME_HOTSPOT`) — the object's `woody` hotspot, `PCMinigameLift`
px above the floor line, taken from his walking line — which the camera
holds as the PC's scroll does (`World.dexterity_focus`); the
field, the alarm field, the icon and the thumb are drawn at their
textures' own sizes — the remaster's textures/s2 art carries
minigame/<tool>.xml's names and sizes, the field 138 x 138, the tools
75 x 57 — in the level's px (96 a unit, `pcprofile.PX_PER_UNIT`, in which
the game measures the mouse too), the icon centred, the thumb at the
setter's (x + 1000) x (field - thumb) / 2000 of the last state message's
pair (`pcprofile.s2_thumb_corner`): a picture at the level tick's rate,
not the mouse. The PC's progress bar (minigame_progress_front.tga,
vertical, at 28/28 from the field's corner) is the field's disk inside
its ring (the 138 px field's ring at 26-27 and 110-111): the image is
not in the data, the remaster's full field carries that disk at those px
and `Hud._draw_pc_game_bar` draws its rows from the bottom up to the
progress (`pcprofile.S2_GAME_BAR`). A lost game's behaviour reaches its
actor thirteen level ticks later — the `failed` job's end and the offer —
and every tick after it until taken (`DexterityState.pc_offer_tick`):
the neighbour's walk is cut, his action is waited out (the level scripts
make his walks interruptible and his actions not), 203's Olga shouts
first.

## The parity audit (docs/PARITY_AUDIT_PROMPT.md)

Four passes over the decompile, the engine contracts it leans on, the level
data and the reference footage. Everything found was either fixed against a
named method or written down here.

### Fixed in the audit, each against its source lines

Rendering and data:

- **Click hitboxes ignored the transform.** BoxCollider sizes are local:
  the binoculars' box is (10, 4, 14.37) with scale (0.023, 1, 0.037), and
  most items rotate X by 90° so the screen height is the local z. The port
  used the raw x/y — the binoculars' hitbox covered half the level and ate
  the fridge's clicks. Colliders now go through the world matrix
  (`Level._world_box`); the binoculars land at 0.23 x 0.53.
- **Quad textures resolved by bare name.** Four L201 chests all serialize a
  texture literally named `ms_0000`; the cache landed them on L211's deck
  rail and drew rails instead of the deck chair and chest (S1's workbench
  had the same silent swap). The exporter now replicates the extraction's
  collision numbering for quads, the Level fences and the item tip icons
  (`ms_0000~3`...).
- **`Level.OnGUI` fences** (Level.cs:322-341, LoadFenceSize cs:244-252):
  L201/206/211/214 draw garlands and deck rails between the pawns and the
  HUD (GUIDepth.LevelFence); 208/209 serialize `DisableFences`.
- **`Item.OnGUI` interaction icons** (Item.cs:2740-2760) behind the HUD
  info button's touch-hold (`ShowInteractionIcon`, HUD.cs:835-895) — 7-29
  items on every level carry `ItemTipIcon`, drawn at `ItemTipIconDepth`
  in the same depth-ordered pass as the sprites.
- **`HideOwnerOnAnimationEnd` / `ShowChildRenderersOnEnd`**
  (StopSingleAnimation, AnimationControllerBase.cs:226-233): 88 + 14
  animations. Woody now actually disappears into the wardrobe at the end
  of `Hide_In` — before this every HideItem (all 32 ship `HideWoody=false`)
  left him standing visible next to it.
- **The catch, the score screen and the outcomes**: `LoseAnimation`
  (Woody.cs:1120-1127), the exit-door finish (Pawn.cs:1662-1665, gated on
  the real `FinishedEntrance`), score-style text colors from the
  serialized styles, the statue resting grey on frame 0
  (InitializeHUDAnims starts only the three idle strips, HUD.cs:415-436).

Movement and world state:

- **`Door.DeltaExitLocation`** (Woody.cs:476) and
  `DeltaMotherExitLocation` (Mother.cs:60): 196 doors place Woody at their
  own exit offset over the base `DoorDistanceDelta` warp.
- **`WoodyDeltaUseHeight`** (Pawn.cs:1690-1705) + `UseWoodyExtraDeltaHeight`
  (Woody.cs:744-755, Item.cs:2286-2288): Woody's climb-arrival window on 77
  items.
- **Transition walk deltas** (Woody/Mother/Olga `CheckMoveLocationY`):
  61 transitions shift the ComplexMove step per pawn.
- **`Passable`** gates the end-of-step snap (Pawn.cs:1032-1035, 1725-1728);
  `DisableOnStart` kills L214's captain-door pair; `IgnoreIdleAnimation`
  doors (8) only exist on screen during a pass (Door.cs:157-160, 210-213).
- **`MainValveOpen` is serialized TRUE** on L113's ValveMain: the
  neighbour's first prime closes it (Item.cs:1352-1355), his use re-opens
  it (TrickItem.cs:570-573) — the port had hard-coded False.
- The crab zone reactions play INVERTED strips through
  `Pawn.CrabAnimations` (Pawn.cs:1560-1596, SearchItem.cs:275-293), with
  the NFH2 TrickItem pass gated on `!Primed`; the plain door-pass channel
  stays TrickItem-only.
- The Coal walk-in swap (Item.cs:988-1002), the CabinPhone urgent alarm
  (Rottweiler.cs:869-877), `GoNextAction` read from data (L113's valves),
  `PrimedMouseOverIconName` (Item.cs:1215-1218),
  `TakeItemMultipleTimes` + `DoNothingWhileBeeingUsed` gates
  (Item.cs:1415-1437), `SearchItem.OpenObject` (61 items visibly open for
  1.5 s/1 s, SearchItem.cs:125-152, 250-268), `UseFixedStrings`
  (Item.cs:2113-2118), and the Mother beats from where she stops —
  RoutineActionMotherHitWoody never calls MoveToEmptySpace.

Input, HUD, and timing:

- **The full click contract** (Pawn.GetMoveDestination, Pawn.cs:556-714 +
  the Woody overrides): own-zone doors are crossed (the cut-tail
  StopAtExitDoor path), locked Transitions swallow the click, locked doors
  refuse with Stand_Down and their description, floor items follow
  CheckTargetItem/ShouldGoToItem with `WrongZoneTooltip`, a missed click
  with a held inventory clears it and keeps the old route, and blocked
  input buffers and replays (StoreBlockedInput, Woody.cs:642-656, 336-341;
  `BlockWhenItemPick` locks without buffering on 181 items).
- **The description bubble** (Item.ShowItemTooltip → HUD.DrawDescription,
  HUD.cs:673-709): every refusal speaks — descriptions, InventoryTooltips,
  NotPrimedTooltip, locked doors — cleared by MoveToGoal and FinishGame
  (the occupied-bed and empty-wall lines cannot show: `TrickItem.CanWoodyUse`
  refuses the slept-in bed and `Drawing.CanWoodyUse` the hidden drawing
  before `base.CanWoodyUse` reaches `CheckDescriptionTooltip`,
  TrickItem.cs:537-542, Drawing.cs:81-88 — `ItemInUseString` /
  `EmptyDrawingString` are dead strings). 218 items carry tricked variants;
  the Fuckedup/Compound/CheckDependsOn name overrides ride
  TrickItem.cs:1164-1225.
- **The two-stage inventory** (Current → Used, HUD.CheckClick
  1309-1322) with the colored latched tooltip (UpdateTooltip /
  MakePermanentTooltip, yellow 0.86/0.86/0) and door/exit-zone hover
  tooltips (MouseCursor.cs:302-347).
- **The Hello greeting** ends the entrance and its blocking end unlocks
  the input (Pawn.cs:1064-1067, Woody.cs:304-312); the 30-second boredom
  poses (Woody.FindInput, cs:612-623); the routines' 1.5 s DelayStart;
  the postponed alerter flinch during a use (Woody.cs:1033-1044, released
  in Update cs:232) and the FearRepeat loop after it (Woody.cs:343-353).
- **Season 2's anger ladder** (Rottweiler.cs:613-693): the meter
  accumulates `AngerAmount` (10..80 in data) with the extra-coin hacks,
  levels pick the sets, and only overflow costs a tick — with
  RottFreakoutHead (Random.Range(0,1) is always 0), the statue strip and
  the whistle. Classic keeps the old two arms plus the audience laughs
  (`Medium/BigLaughs`, Rottweiler.cs:805-818) and the HUD anger faces by
  level (PlayRottweilerAngry), idling again when the strip ends.
- **Sound**: MusicPlayer is ported — the entrance clap at load, the level
  track after the 15 s first-run delay (MusicPlayer.cs:88-98), the caught
  / success (perfect at a 100 rating) / failed jingles
  (GameInfo.cs:304-390). `tools/fsb_to_ogg.py` rebuilds the FMOD-Vorbis
  banks (40 clips; python-fsb5). The whistle sound rides
  PlayWhistle (HUD.cs:1473-1481) from the compound tricks and S2 statues.
  Under the PC profile the tricks play the jingle the mobile never calls
  (MusicPlayer.Joke, jingle_joke: `World.pc_trick_jingle`) as SFXEngine's
  intermezzo — on a reserved channel, the level track paused under it and
  going on where it stood, a second one while it plays refused
  (`SoundBank.play_intermezzo`, `tick_intermezzo`): Season 1's fire when it
  pays (game.exe 0x47be4f), Season 2's jingle records on their seconds of
  the tricked stand (PCJingleAt / PCJingleAtLinked, `Routine.pc_jingles`,
  counted down with the credits), 207's lift from its start
  (PCHitJinglesLinked, `_hit_begin`) and a stand-in's credit where its
  record carries the jingle (PCJingle; GameLogic fcn.1000140b,
  0x10001528; docs/PC_FIDELITY.md, "The trick's jingle"). The PC's Season 1 level music (`World.
  _pc_music_tick`, `play_clap`, `pc_music_override`; `SoundBank.pc_track`,
  `pc_tick`): the clap an intermezzo, the level's set drawn at random
  (ingame1 / ingame2, its own generator), every 12 ticks the override
  (`fast`: the neighbour's run to a pet) or the mood (`slow` while Woody's
  walk sneaks, else `normal`) crossfaded in over 500 ms at the playing
  clip's place on a second reserved channel, the track held under an
  intermezzo and opened at its place — or the clip asked for meanwhile —
  as it ends (game.exe fcn.00438280, SFXEngine fcn.10002e90;
  docs/PC_FIDELITY.md, "The Season 1 music").
- **The camera is free**, per the desktop contract (UpdateWindowsInput,
  CameraMover.cs:110-165 — dead code on Android, but the desktop original
  is the reference): 5 px edge scroll and arrows at Speed*(Sensibility*3)
  with SpeedX aspect-scaled, HUD face clicks interpolate over
  (MoveVelocity 0.5/s), FinishGame snaps to Woody and freezes
  (GameInfo.cs:368-369), and the dexterity snap sits exactly on Woody
  (CameraMover.cs:468-471 — no +0.6). The viewer's follow camera is off by
  default; `F` re-enables it as a convenience.
- Dexterity: the margin drain boost is dead in the original (FillSpeed is
  unconditionally reset to 1 before the drain reads it,
  DexterityComponent.cs:237-243) and the port no longer keeps it; the
  DexterityRunOtherAnimation win plays the literal `N2TrickItemUseNormal`
  (cs:374-379) — both carriers serialize UseNormal as NONE.
- The whistle frame breathes: WhistleRects[i] averages the adjusted rect
  with each frame's own pixels (HUD.cs:353-357). DescriptionStyle's
  serialized ContentOffset (y=-10), Padding (4/4) and WordWrap now apply,
  long descriptions use the big bubble (HUD.cs:995-1008), the Mother
  levels park the tooltip in TooltipMotherRect (HUD.cs:611-614), and the
  world progress bars draw beneath the HUD strip (BackHUD=12 vs HUD=11).

### Documented divergences and dead data (with numbers)

- **Trick camera**: a whole sleeping subsystem (Level.IsTrickCameraEnabled,
  SnapToRottweilerImmediate, the HUD frame, the camera-shaped cursor). The
  PlayerPrefs setting defaults off and `ForceTrickCamera` is false in all
  28 levels; the settings menu is not modelled, so the port leaves it
  unimplemented.
- **The ExitConfirmation dialog** before an exit door is a menu widget
  (Control*); the port ends the level directly on the pass.
- **Two invisible tails of `ProcessMovement`** are not reproduced: the
  door's leave animation leaves `Velocity` standing (Pawn.cs:1615-1626),
  so the hidden, warping pawn keeps integrating until the far door places
  it (`OnDoorEnterAnimationFinished` overwrites the position) — the port's
  `DOOR_ANIM` state does not integrate; and `MoveToItem` repeats its
  post-use x snap on every frame of a use (cs:1735-1738), where the port
  snaps once on the frame after `TryUseItem` — the same result unless
  something moved the x meanwhile, and nothing in the port does.
- **Dead fields with data but no reader in any .cs**:
  `AlternateStartFrame` (11644 values), `OverridesTransformation` (56; its
  only reader Pawn.cs:893 has no caller), `SlowAnimationsFactor` (=100
  everywhere; nothing sets ShouldSlowAnimations), `AnimationAngryCollapse`
  / `FixAnimationExtra` (on every Item), `PrimedOffset` /
  `ChangeScaleWhenPrimed`, `MouseOverLockedIconName` /
  `MouseOverSystemForTutorial` (no data), `Alerter.PoorSequenceSkates`,
  `ArrowSignDepth` (0 scenes), `AudioInstantiate` (empty class),
  `StatueAchieved` (set, never read), and ~35 more listed in the audit
  notes (`docs/audit/pass{1,2,3}_*.md` — the raw pass reports).
- **GameMode is Classic in all 31 scenes** — DrawLives and the Modern
  scoreboard are dead; `HasFingerPressed`'s double-tap click gate and the
  touch-only skip of the finale (GameInfo.cs:257-289) are touch-input
  paths the desktop reference never hits.
- The exporter now reads the built-in Camera and AudioSource payloads:
  every playable scene serializes an orthographic camera of size 3.0 (the
  four size-100 perspective ones are menu scenes) and every
  LevelMusicSource ships loop=true — both asserted across the data and
  consumed instead of the old hard-codes. The last FSB bank
  (`na2_shout3pool`, PCMFLOAT) decodes to a float WAV in
  `tools/fsb_to_ogg.py`, so all 41 clips play.
- The click raycast picks the collider nearest the camera: hitboxes carry
  their world z and items compete with doors on it, as Physics.Raycast
  orders hits. Dexterity rects use the original's integer division
  (600*190/800 = 142, not 142.5); the clipped styles (the clock, the
  score fields, both tooltips ship m_TextClipping=1) crop their glyphs to
  the rect.
- The ProgressBar-vs-HUD Start order is settled: the bar's GameObject
  ships inactive, so its Start — which copies HUD.RottweilerFaceRect into
  PawnHUDRect — runs at the first in-game activation, long after
  HUD.Start's AdjustRectangles. The port's adjusted rect is correct.
- `Item.IsAtUseRange`'s walk-up arm skips its y-check for the DontUseOn
  pawn — kept, as the original does.
- Woody's transit locks the input for the span of a door pass
  (PlayDoorLeaveAnimation, Woody.cs:459-463) and the arrival unlocks and
  replays the buffered click (Woody.cs:471-488) — without the lock a
  mid-pass click built a second route and the pass animation played
  twice. Clicking the door he is standing on — the one he just came
  through — passes it at once (ShouldExitDoorNow + UseDoorAtOnce,
  Woody.cs:777-780, Pawn.cs:769-777, 1391-1397), and the first click
  after leaving a hiding spot re-targets the wardrobe as a plain walk
  (the WasHiding arm, Woody.cs:798-808). The door-exit frame runs the
  stricter catch predicate — no sneaking escape, no Bed arm
  (Pawn.HasNeighborCaughtWoody, Pawn.cs:366-388, wired at Woody.cs:495
  and the zone-crossing watch). The four hit sequences pick at the
  original's 26/25/25/24 thresholds, and the win freezes only the
  neighbour until FinishAnimationEnded (GameInfo.cs:304-313).
- The prime family closed out: PrimedMaterial swaps the first-aid quad to
  'firstaid_open' (Item.cs:1236-1239), DisableColliderWhenPrimed /
  DisableMesh kill the tatter's clicks and sprite (cs:1253-1261),
  EnableColliderAfterPrime wakes L104's shelf pair (cs:1326-1329), and
  the Flowers-with-knife pick converts the held knife and hands a fresh
  one back (cs:1421-1426). The idle sequences play where flagged
  (TrickItem.cs:698-731 — the Pig, the Airer, the bull, the carnivore,
  the parrot ledge), DontPlayIdleOnStart keeps L109's Chili invisible
  until first played (cs:214), IgnoreDependsOnWhenFixed frees the fixed
  Pig's idle, BlockValveAfterFix re-arms L113's valves to demand a
  balloon (cs:421-425), AnimateDependant echoes every PlayItemAnimation
  onto the Dependant (cs:1046-1049), TrickItem.KidActions plays the
  kid's sand-castle reactions (cs:632-653), and the Mother's think
  bubble honors SpecialBubbleForMother (RoutineAction.cs:59-70).

### The recorder and the moment suite

`runtime/record.py` now drives a virtual mouse as real input (hover art,
tooltips, the info-button hold), glides it between targets or on a
`mousetour` across every item and door, and adds `pause/resume`, `dex`,
`forcewin`, `follow` and `cam`. `tests/run_moments.py` replays seven
moments — entrance, tooltips, the refusal bubble, the catch, the sleep
bar, the forced win, the pause — and asserts each guarded class over
`state.jsonl` (16 checks). Reference stills from the mobile walkthrough
footage matched the port's anchors on the entrance, the held-inventory
tooltip line, and the whole right edge (the grey statue, the x0 counter,
the coin ladder) — the last after the statue-frame fix above.

## The final audit (docs/FINAL_AUDIT_PROMPT.md)

Six passes over what happens *in time* — the flag lifecycles, an input monkey
with invariants, the trick matrix, name twins and silent defaults, the frame
timings against the footage, and the reverse audit of runtime/ — after the
parity audit above had checked what was written. Counters and the per-pass
verdicts are in `docs/audit/FINAL_AUDIT.md`; the verified per-area reports
(every claim with its C# lines, the port lines before/after and its check)
are `docs/audit/verified/*.md`; the drafts they were verified from are
`docs/audit/raw/`. The regressions: `tests/run_moments.py` (the moment suite
plus every `tests/checks/*.py` module), `tests/monkey.py --all` (the monkey,
28 levels × seeds × 180 s), `tests/run_tricks.py --all` (28 trick plans).
What the passes fixed, by area — each against its lines:

### The animation core

- **Every pawn controller refreshes once per frame** — the port ticked a
  pawn's AnimPlayer twice (once in the players pass and again from
  `Pawn.tick`), so every pawn animation ran at 2× its FrameRate: the sofa
  sequence in 8.5 s instead of 17.0, the sleep in 14.7 s instead of 29, the
  lap in 35.8 s instead of 47.9 (AnimationControllerBase.cs:172-189).
- **`UsePattern` gates the pattern** (AnimationInstance.cs:66-76, 186-234):
  262 instances carried a stale `Pattern` next to `UsePattern=false` (L113
  LadderTestTransition: 15-16 vs a 40-frame pattern) that the original never
  reads. `UsePattern` with an empty Pattern (36 instances: PutEel ×14 whose
  PatternFile is a GUID stub the build never shipped, Olga's stand-infinite
  poses, L101 SitSurprise) ends a single on its first step and holds sheet
  frame 0 when looping. A pattern animation draws `Pattern[index]` unclamped —
  4557 of 6260 pattern animations ship an EndFrame below their entries (L209
  FireFakir's idle: 127 entries, EndFrame 0), which the port used to clamp to
  (cs:228-234).
- **A frame past its sheet.** `DrawAnimation` never checks `CurrentFrame`
  against the sheet; a Single that ends with nothing set after it keeps
  advancing, and `Graphics.DrawTexture` samples the out-of-range source rect
  by the texture's wrap mode — Repeat wraps the row back onto the sheet, Clamp
  smears the texture's bottom edge row over the cell (cs:153-170).
  `draw_sprite` emulates both from `textures/<season>/wrap.json` (each PNG's
  `m_WrapMode`, written by `tools/extract_textures.py`; `--wrap-only`
  refreshes an old extraction): S1 1253 clamp / 325 repeat, S2 1743 / 692.
- **StopSingleAnimation's two tails** (cs:234-246): a real
  `PlayAnimationSequence` ends in `OnAnimationSequenceEnded` /
  `StopCurrentAction` and never stands; a single ends in
  `SwitchToStandAnimation` in the same Refresh unless a delegate returned
  true — the arms that do all start something (an animation, the stored
  click's move, the finish, the FearShort→FearRepeat loop, Woody.cs:330-353).
  The port used to skip the stand whenever a callback was attached and drew
  the past-the-end cell for 1/FrameRate (the Hello's Stand_Down came 0.083 s
  late against the footage). `PrevAnimState` is never written in the original
  (PawnAnimationController.cs:165-172 sits behind a `Type == Looping` test the
  strict Single lookup cannot pass), so the stand after any bare single
  (idles, NoNo, Hello, the win/lose pose) is `StandDownAnimation`; a Looping
  current resolves by its own name (Walk/Stand/Run/RunWC families, WaitWatch,
  WaitInFear), and the original throws "Stand with nothing before" on other
  loops (pie/fifi/ski/bowling walks) — the port keeps the last facing's stand
  there.

### The clock, the finish and the HUD

- **`GameInfo.Update`** runs in the original's order — the neighbour's catch,
  the Mother's, the all-tricks win, then the clock — behind `!GameEnded &&
  !GameEnding` (GameInfo.cs:212). The moment `CompletedTricksCount >=
  TotalTricksCount` is seen, `GameEnding` is set and the 2.5 s
  `WinGameAnimations` coroutine starts (cs:292-302): the clock stops, no catch
  can fire, the HUD answers only the power button — but Woody's own clicks
  stay live (`CheckMouseClick` gates on `Woody.Frozen`, Woody.cs:637), so he
  can walk and even use an item during the wait. `PlayWinAnimations` then runs
  `FinishGame` (cs:358-371: the neighbour drops the cake, `Woody.Freeze` +
  `InputLocked`, the bubble closes, the camera snaps and freezes,
  `CalculateScore`), Woody's `WinAnimation`, `Rottweiler.Freeze` — the pawn's
  own freeze, `SwitchToStandAnimation` + `PauseMovement` (Rottweiler.cs:
  1095-1099), not the routine's — and `PlaySuccess(perfect: true)`. `GameEnded`
  (the score board) comes only from `FinishAnimationEnded` (cs:343-356) at the
  end of the pose: the sleep bars are disabled (`DisableAllProgressBars`,
  ProgressBar.cs:303-307) and Woody, the neighbour and the Mother freeze. The
  clock running out is `TimeUp = true` + `FinishGameOnHUDClick` (cs:241-249,
  373-390) — `Won` is untouched: a player past `WinningTricksCount` still gets
  the success jingle and the EXCELLENT/GOOD/PASSED band; TIME UP is the `!Won`
  band (cs:438-465). `Woody.PlayFinishAnimation` (Woody.cs:1104-1128) defers
  mid-door-pass until the arrival (cs:490-493) and, hiding, leaves the spot
  first and rides the leave animation's blocking end (cs:331-334); an
  exit-door pass finishes AFTER the ExitAnimation loop (Pawn.cs:1652-1665).
  `ForceWinGame` (`forcewin` in the recorder) is the tutorial's immediate win:
  all tricks, `FinalTrickScore = 100`, `WinImmediate` (cs:315-321).
- **The tooltip line**: every write is `SetTooltip` (HUD.cs:1024-1060,
  latch-gated, GoTo renders empty), and `DrawHUD` clears an unlatched line
  after every draw (cs:646-649). Every non-icon click runs
  `SetUsedInventory(CurrentInventory)` unconditionally (cs:1320,
  Woody.cs:1062-1073) — the used inventory lives for exactly one click — then
  `UpdateTooltip` latches the current arm in yellow unless it is GoTo, dropped
  again when nothing (Item or Door) sits under the cursor (cs:1321-1327); the
  latch clears when the walk ends (`Woody.OnPathFinished`, cs:361-362) or the
  item use runs its tail (`Item.UseItem`, Item.cs:1916) — a silent refusal
  (no NoNo, only the bubble) never sets `UseCompleted`, so the item step stays
  open and the latch survives until the next click. Only `CurrentInventory`
  draws pressed and drives the use-inventory cursor (MouseCursor.cs:362-373);
  its line is "Use X with <hovered item's name>" (cs:942-955); an unselected
  icon under the cursor speaks "Use X with nothing" (cs:962-967); the 1 s
  bubble needs a DescriptionString (cs:991). `OnInventoryAdded` pages to the
  newest item, `OnInventoryRemoved` clamps with the pre-removal count
  (cs:898-914, InventoryManager.cs:20, 53). The angry meter repaints at 10 Hz
  (cs:1240-1248). The recorder's `inv N` and the viewer's digit keys stage
  `CurrentInventory` (the icon click); the next world click promotes it.
- **Font sizes come from the screen, not the face**: `HUD.Start` sizes each
  style by `LevelDataGUIRenderer.CalculateFontSize` — `((W/1024)+(H/768))*10`
  truncated, minus the style's adjust (HUD.cs:335-342, cs:177-191); at 800×600
  the clock is 18, the tooltips and score fields 13, the rating 15, the
  description bubble `W/1024*13` = 10, the sleep bar's percentage `+3` = 18
  (ProgressBar.cs:79). The size baked into the face name (acmesa22,
  bluehigh18) is the asset's, which the runtime overrides — the port drew
  22/18 px.
- **The music anchor**: the clap and the 15 s `Invoke("PlayMusic")` start at
  the scene load (MusicPlayer.Start cs:43-51, Level.Start → LoadSettings,
  Level.cs:295-297), and the `IntroAnimation` title cards run for the seven
  serialized stage times — 7.79 s on Level101 — before `StartGame`, the
  port's t=0 (IntroAnimation.cs:86-112, 278-315). The port resumes the clap
  7.79 s in and arms the track at 15 − 7.79 s; the reference measures 7.08 s
  from StartGame to the track — the seven `WaitForSeconds` add the device's
  frame latencies (~0.14 s at 30 fps), which a fixed 60 Hz clock does not.
  `StartGame` also plays the `EntranceSound` (levelstart, 7.78 s) on its own
  `EntranceSoundSource` (`PlayEntranceMusic`, MusicPlayer.cs:122-135) — the
  level track starts under it; the port gives it a second reserved channel.
  Detection needs `ActionManager.CurrentAction` (GameInfo.cs:183-196): none
  during the 1.5 s DelayStart. `Door.Unlock` never changes the zone graph
  (ZoneController.cs:8-28 builds it once).

### Woody's input and movement

- Standing on the door he just came through (AtDoorLocation + LastExitDoor),
  any click whose path starts back through it passes at once from the doorway
  — ShouldExitDoorNow + UseDoorAtOnce (Woody.cs:777-780, Pawn.cs:744-780,
  1391-1396, 1412-1416); a pawn off the floor at a door's x climbs to it
  directly (ShouldWalkDirectlyUpToDoor, Pawn.cs:785-788). Both ride the path
  build in `Pawn._route`; MoveToDoor's per-frame IsOtherPawnPassing wait
  (Pawn.cs:1359-1364) covers the climb too. A door click still runs
  `GetMoveDestination` + `MoveToLocation`: `ItemAux = null` (Pawn.cs:595) and
  `InitializePath` replaces the path (cs:480-498) — the pending item use of
  the previous route dies with it (the monkey caught a wardrobe click,
  overridden by a door click, firing its hide + `SetWoodyXOnUse` teleport at
  the end of the door pass, across half of Level105). UseDoorAtOnce is reset
  per path here; the original only ever consumes it — an arm abandoned
  mid-wait would ride into the next path (and double-play a flat door,
  cs:1384-1396). Not reproduced.
- The walk-through stairs: a pair held by another pawn parks the arriving pawn
  standing on the first approach — TransitionEnter is assigned before the
  claim (Pawn.cs:1004/1014, 1022-1027). Every stand switch while
  DonePassingToOtherZone && NFH2Path drops GoZone/DoorClicked/the flag
  (PawnAnimationController.cs:86-95), entering a path's last step restamps
  the y-thresholds and drops it (Pawn.cs:1100-1104), and CrabAnimations drops
  it on door passes too (Pawn.cs:1566 via PassDoor). While the flag is
  latched, clicks are swallowed (Woody.cs:659-662): the mid-stairs re-route
  shapes only ever run off a replayed stored click, in both games.
- The click contract: the S2 sneak toggle only flips MbSneakToggle
  (ToggleSneak, Woody.cs:1151-1163) and StartMoveToLocation forces Sneaking
  off on the NFH2 path (cs:717-720) — the S2 sheets have no Walk_* strips (the
  port crashed on a sneaking S2 walk). A click during the literal Hide_In is
  dropped, not stored (Woody.cs:642-651); the other dive poses unhide and
  replay. A paused game drops world clicks after the HUD (timeScale gate,
  cs:637); LastInputTime stamps past the gates (cs:641). Season 1 re-runs
  ProcessMoveInput when the current step's Target is a Door (cs:668-671),
  which is how a click during a door climb gets processed there. The
  WrongZone bubble speaks only for the floor-item refusal
  (WrongZoneDescritionTooltip, Pawn.cs:615), the door refusal is a bare NoNo.
  Sneaking Woody climbs with Walk_Up/Walk_Down (PortalSneak*, Woody.cs:64-66,
  952-968). A `BoxCollider`'s size is its half-extents in magnitude — the
  serialized negative sizes (L106's Pudding height, L210's ElephantCricketBat
  width) still hit; and `BoxCollider.enabled` ships off on 221 items (every
  SlipperyGround strip, L104's ApplePie until its round trip, L105's Football
  until alerted, L114's Pipe until primed, the S2 fences and props) —
  `Physics.Raycast` never hits them, `Item.clickable` starts from that byte.
- The dexterity minigame: the frame after the win `Woody.Update` re-runs
  TryUseItem on the same step (DexterityDone && !DexterityAux, Woody.cs:
  218-222); CanWoodyUse's DexterityDone branch then unlocks, spends the
  unlocker (unless the keep flags say otherwise), clears the three flags and
  falls straight past the refusal cluster to the tail (Item.cs:1462-1474 →
  1704-1730) — the take follows without a second click.
- Door strips: each pawn class plays its own Door pair — Woody, the
  Rottweiler, the Mother, Olga (Door.cs:85-139; Mother.cs:63-73,
  Olga.cs:94-104); Olga's ship NONE everywhere, the base Pawn plays none. The
  8 S2 DoorBacks serialize IdleAnimation NONE + IgnoreIdleAnimation and keep
  their pass strips (W_Disappear/W_Appear, N_*, M_*): the controller is a
  hidden sprite between passes — before this every S2 door pass was an
  invisible warp for everyone.

### The neighbour's routine, urgents and alarms

- The two parked runs are separate slots, as in the original: the
  alerter/notice run (`Rottweiler.ShouldStartSurpriseActionFar` +
  `SurpriseActionFar.Item`, cs:88/271/305; `Routine.pending_surprise`) and the
  phone alarm (`PendingAlarm`/`PendingAlarmItem`, cs:96-98/1043;
  `Routine.pending_alarm`). `CheckSurpriseActionFar` (cs:1139-1148) releases
  the first — from `ContinueAlarm`, from `OnChangeZone` behind
  `CanCheckSurpriseActionFar` (`IsFixingBlockingItem`: a Grab/UseFixingItem
  step or the walk toward one with PostponeAlarm), and from every non-mutex
  Rottweiler use stop (RoutineActionUse.cs:358-362); `CheckPendingAlarm`
  (cs:231-240: not postponed, not passing a door) releases the second as
  `MoveToAlarm` — the AlarmAction's full use — from the same use stops, the
  SurpriseFar/SurpriseNear stops, `OnChangeZone` and the AlarmNextAction gate.
  Both stops fire from inside `StartAction(next)` (ActionManager.cs:157-160),
  so a released run interrupts the action that was about to start and resumes
  it afterwards. `IsAlarmPostponed` (cs:1047-1070) is the whole six-arm
  predicate over the running template: SurpriseNear always; SurpriseFar and
  Grab by their PostponeAlarm; the interposed move by the target action's own
  bare PostponeAlarm; a use by `PostponeAlarm || PostponeAlarmDuringUseOnly ||
  Item.IsTricked()` — Level105's four actions ship PostponeAlarmDuringUseOnly,
  and every tricked use postpones. Two quirks kept as the code has them:
  `HearAlerter`'s tricked-item exception (cs:272) dereferences the
  MoveAction's Item, which is never set (ActionManager.cs:23), so a bark heard
  while *walking toward* a postponed action throws out of
  `Alerter.CoRoutineRottweilerHearAlerter` and is lost; and `!PortalMove`
  postpones a bark heard on the walk-up climb/descend, not just the door pass.
- Urgents nest as the original's `OriginalAction` chain (ActionManager.cs:
  679-718): a run landing on a running one stashes it (`Routine._urgent_stack`)
  and `StopUrgentAction`'s `StartAction(OriginalAction)` (cs:647) replays it —
  a Grab replays its GrabSequence, a UseFixingItem its TryUseFixingItem, the
  Return leg its ReturnSequence, an alerter run or toilet run its whole run;
  the exceptions are the running SurpriseNear (cs:681-691), the chain
  hand-overs (692-710), a ForceUseOriginalAction carrier (711-714 — L110's
  UseFixingItemAction: the chain is abandoned with the tool in hand and the
  next visit fixes with it, Item.cs:854-857), and the same template restarted
  on itself (cs:679). Before this the port collapsed every nested urgent onto
  the routine action, and a bark during the L110 fetch left `_fix_tool` set
  for good. Not reproduced: the original loses a parked alerter run when the
  resumed action needs no walk (ActionManager.cs:161-170), a bark parked
  during a tricked toilet-rush use fires *before* the toilet run there
  (cs:157) but after it here, and a phone alarm during the WaitInFear
  interrupts it there and replays the fear loop for good (cs:715-718 + 647) —
  the port parks it and resumes the routine.
- The urgent templates run or walk by their own `Urgent` flag
  (RoutineActionMove.cs:68-75 → `MoveToGoalUrgent`, Pawn.cs:444-448):
  SurpriseActionFar and ToiletAction run in every scene, the AlarmAction walks
  (the CabinPhone hack sets its Urgent for good, cs:872-875), the fetch runs on
  L110/L113 and walks on L111, the Return leg walks everywhere, Olga runs to
  her hit and the Mother walks to hers except on Level210. Level102's
  ToiletAction carries `ContinueToNextAfterFinished`: its end is a plain
  advance (ActionManager.cs:530-538) — under the PC profile the action it
  interrupted again (Level_Sofa's case 13 -> case 2, the beer). A `Duration` that runs out (L110's Beer,
  1.0 s) is a bare `Finished` — but its `TakeGround` drains in 4/7 s first, so
  the branch never fires in the shipped data.
- The Dog/Chili run is watched by `RoutineActionMove.SameZone()` on every
  `ActionManager.Update` (ActionManager.cs:442-448; RoutineActionMove.cs:105-
  128): the first frame he stands in the pet's zone off a door latches
  `RottPos` and `RottLastDoor` (Pawn.cs:1644-1647), and — every door of the
  Dog/Chili levels serializing `RottweilerExitLocation` (0,0,0) — that same
  frame switches the run: the surprise plays where he landed, `Finished &&
  SameZone` walks him (the plain MoveToGoal) to the pet, and within 0.05 the
  "Angry" yell of `SurpriseSequenceLeft` runs, whose end (Rottweiler.cs:
  485-510) sends him to a raw-tricked DirtyCarpet in the zone — the fetch of
  the vacuum (Level111's Vacuum trick was unreachable while the port only
  took the shortcut for a neighbour already in the pet's room). A neighbour
  who has never passed a door has no `RottLastDoor`: cs:121 throws in Update
  each frame and the manager is dead — he walks to the pet and stands — until
  the next StartUrgentAction retargets the MoveAction (Level113's neighbour
  starts in the dog's zone; the port reproduces the stall). `UpdateWalking`
  (Rottweiler.cs:833-849) runs on every walk, urgent runs included: the toilet
  rush past a tricked NoticeWhenWalkNearby item starts the near surprise,
  which chains the run as its OriginalAction and resumes it; the
  ToiletAction / AlarmAction stop angers at `GetTrickedItem`
  (RoutineActionUse.cs:548) — Level102's loo visit pays the toilet on the way
  and the ToiletPaper on the seat.
- `AdvanceActionIndex` (ActionManager.cs:566-584) wraps to the start index,
  else to `ActionSelectedIndex` only with `LoopFromSelectedIndex`, else 0 —
  Level206's Mother (LoopFromSelectedIndex false, ActionSelectedIndex 3)
  replays her whole lap; `StopOlgaInfiniteLoop` clears the flag (Item.cs:2602).
- Season 2's anger ladder: `Item.Fix` opens by clearing `Rottweiler.TrickedAux`
  (Item.cs:2065), so a re-angry on a fully scored linked pair (cs:650-652) only
  latches the meter until the next fixed trick; `CanDecreaseAngryMeter=false`
  is Classic-only (cs:793-796, and ActionManager.cs:588-591's release) —
  Season 2's meter keeps decaying through the angry set; the compound
  statue/whistle of cs:702 is `!NFH2Path`-gated. `RoutineActionUse.StopAction`'s
  angry gate is `Item as TrickItem` (cs:419) — the Drawing (L107) and the Rake
  (L202) go angry like any TrickItem (the port's `kind == 'TrickItem'` test
  missed the subclasses; every such test is `TRICK_KINDS` now). The animated
  angry never rushes to the toilet: `OnAnimationSequenceEnded` runs
  `FixTrickedItem` (cs:460, nulling `TrickedItem`) before `CheckRushToToilet`
  (cs:478-484); only `AngryWithoutAnimations` items rush (cs:721) — every
  `RushToToilet` carrier ships it.

### The items

- Two kinds of use. Only a TrickItem or SearchItem defers `UseItem` to the end
  of Woody's animation (`ShouldUseAfterAnimationFinishes`, TrickItem.cs:
  263-266, SearchItem.cs:121-124); every other kind runs it at once
  (Item.cs:1865-1871) and the animation ends into nothing (Woody.cs:412-444) —
  GroundItem and InspectItem never get that far: their `CanWoodyUse`
  overrides stand, show the description (InspectItem's primed variant once
  `ItemThatChangesTooltip.GotTricked`) and refuse (GroundItem.cs:3-8,
  InspectItem.cs:5-22) — the port used to trick every SlipperyGround and the
  carnivorous plant on a click. `Item.UseItem` (Item.cs:1879-1917) is one
  shared body — the Dove/CowCrap/Rabbit hacks, `Used`, `InternalUse`
  (HideAfterUse/ShowAfterUse, HideDuringWoodyAnim, the RubyThrone drop, the
  BlockWhenItemPick unlock with its buffer clear, the post-dexterity unlock),
  `ClearTooltip` — and the SearchItem take runs it too
  (SearchItem.OnFinishAnimationCompelted, cs:114-119), through
  `SearchItem.InternalUse` (cs:156-212): the KeepFull/TakeItemCount head, the
  source stamps (`AssignFirstInventoryOnly` stamps the first entry alone —
  L112's SportsBag, L114's DeskDrawer), the hand-over, `DisableColliderAfterUse`
  (41 S2 items), the IceBucket re-arm, `AcquiredInventoryCount`, the emptying
  (`!DontRemoveInventoryItem && !DexterityKeepItem`, else `ItemRemoved`),
  `TrickAfterWoodyUse`, then the empty pose through SearchItem's own
  `PlayItemAnimation`. The empty re-click runs the same tail after WhatsUp
  (Woody.cs:409). `SetCloseTime` runs only on a `SearchingItem`
  (SearchItem.cs:143): the 19 `SearchingItem=False` openers — the pin boards,
  the toilet-paper holders, the bins, the mobile, the soil bag, L201's soap
  chest — open and never close; a searching drawer re-closes after 1.5 s, or
  1.0 s once a take has landed. The trick tail's idle switch is
  TrickItem.cs:357-379, not `ReturnToIdleAnimation`: a compound item plays its
  tricked idle until CompoundTricked, then `CompoundDoubleTrickedAnim`; else
  the raw `Tricked` flag picks the tricked idle — a Neutral item too (L104's
  deodorant shows its hair). `OnTrickDone` pays through the virtual
  `GetTrickScore` (a compound-tricked compound item pays `CompoundTrickScore`,
  L114's Shotgun 13 over 10) and a fresh linked pair with
  `ExtraCoinLinkedTrick` pays a second time (Item.cs:2143-2146; L207's
  SandCastle counts three). `ActivateItemTrick`'s target plays
  `PlayIdleTrickedAnim` outright and the ElephantBucket rewrites its normal
  idle (TrickItem.cs:326-331); `ActivateItemAfterUsingObject` retargets every
  routine action on "CaptainControls" and activates after
  `DelayActivateItemAfterUsingObject`, dropping the LinkedItemTrick
  (cs:333-351, 382-389 — L214's grog: the CaptainWheel 11 s later).
- Priming: `WasPriming` (Item.cs:398) is the flag that keeps a prime/unprime
  visit from counting as a tricked use: `RottweilerPrime` /
  `RottweilerUnprime` raise it (Item.cs:1330, 1361), every `RottweilerUse` head
  clears it (cs:835), `IsTricked()` ends in `&& !WasPriming` (TrickItem.cs:260),
  `OnUseEnded` keeps the primed pose after a prime leg (cs:691) and StopAction
  picks `RottweilerPrimeExitDelta` over the use delta (RoutineActionUse.cs:
  458-480) — the port never wrote it. L111's washing machine tricked while
  unprimed: the prime visit ends calmly, the use visit (`IsUsing`) pays the
  angry, the unprime visit resets the idle at its start (TrickItem.cs:
  1052-1057). `DoNothingWhileBeeingUsed` reads `IsUsing` itself
  (Item.cs:1429) — L114's gramophone refuses Woody for the whole use→unprime
  stretch. `TrickItem.SetPrimed` and `ReturnToIdleAnimation` play through
  `PlayItemAnimation` (UseAnimationType → PlayAnimationDirectly, so a Looping
  strip loops; NONE hides a HideWhenNotAnimating item — L113's FuseBox drops
  its FusePlaced strip while primed). `TrickItem.Fix`'s pose tail
  (cs:457-471) replays the primed pose of a still-primed item and disables the
  ElectricTrap's controller for good. `Pawn.ElephantAnimations`
  (Pawn.cs:1536-1558) is ported: with L208's primed AngryElephant
  (`Woody.ItemBehavior`), Woody's first zone change to another zone plays the
  elephant's primed-then-idle pair and locks the SafetyLine again, once, until
  the Mouse arm re-arms it (Item.cs:1581). The L210 Valve's `N2TrickItemExtra1`
  ends into `WaterPuddleBehavior` (TrickItem.cs:1240-1251): the puddle's
  collider comes on and it shows `N2TrickItemIdleNormal`. The WaterPuddle
  name-hack negates `DeltaLocation` and `FinalDeltaLocationNormal` at every
  SetPrimed — including `Item.Start`'s, so L201's serialized +0.6 is -0.6
  from the first frame.
- Zones and crabs: `SearchItem.PlayItemAnimation` (SearchItem.cs:68-89) is
  the crabs' own twin — no Animating gate (that field is TrickItem-only), an
  unconditional unhide, the Looping flag — and `Pawn.CrabAnimations` uses it
  (L202/L207's crab strips never played before); the TrickItem lists ride
  `PlayZoneEnter` (IsTricked gate) / `PlayZoneLeave` (raw Tricked, unhide
  first), both through `TrickItem.PlayItemAnimation` so L110's BBQFullSmoke
  keeps its Looping type. `TrickItem.KidActions`' SandSculpture arm animates
  `Item.Kid` — the L205 OlgaKid TrickItem with its item-side sequences — while
  the SandCastle arm animates the Kid pawn (the port bound both to the pawn).

### Assets, data and defaults

- Every texture and clip the runtime draws is named after the file the
  extraction wrote, and the extraction numbers repeated `m_Name`s `name~2`,
  `name~3` in serialized-file order. PPtr fields resolve through the pointer
  in the exporter; animation sheets are `Resources.Load` strings and are
  resolved through the ResourceManager container into `SheetTexture` (null
  when the container has no such path — S1's Mother door strips, L213
  BoatPicnic's boat_rent/boat_unmount: the original loads nothing there
  either, the animation still runs and draws nothing). 23 Season-2 sheet
  references (18 level/sheet pairs) landed on a same-named twin before —
  L212's live bull drew the 109x72 `bull` bubble icon instead of `bull~2`,
  L202's rocks took L211's deck rail (`ms_0000` for `ms_0000~8`); the Mother's
  face, the sleep-bar strips and the camera icon had the same twins.
  Details and counts: tools/README.md, docs/audit/verified/assets_refs.md.
- Silent defaults: the exporter writes every serialized field, so a port
  default only ever bites when an `or` replaces a serialized 0/false/''.
  543 default-bearing reads audited; the ones that masked data are fixed —
  `ItemUseHeight` (532 zeros; Pawn.cs:1118 reads it raw) and
  `RoutineAction.MaximumPawnDistanceToAction` (81 zeros) are taken as
  serialized, `Door` carries `WoodyDeltaUseHeight` / `UseWoodyExtraDeltaHeight`
  / `CanUse` / `DontUseOn` like the Item it is (six L212-L214 DoorBacks widen
  Woody's climb window by 0.2-0.4, Pawn.cs:1330/1412 → 1690-1705), field
  defaults equal the C# initializers (Item.cs:220/236/246/392/432, Pawn.cs:
  203-209, CameraMover.cs:21-27, GameInfo.cs:43, Level.cs:38-40). Open, with
  0 carriers: `FrameRate = -1f`/`0` (AnimationControllerBase.cs:146: -1 =
  advance every Refresh, 0 = frozen) never occurs in the data (0 of 12374).
- Zone graph and paths: the graph is `ZoneController.Start()` minus the
  `|| TemporalLock` arm: 22 TemporalLock doors exist, all in the three S1
  intros (20 of them Locked), none in the 28 playable levels; there `LinkNodes`
  refuses the Locked door anyway, so every intro zone pair yields the same null
  path. `find_path` is a BFS: the route LENGTH equals `Helpers.GetShortestPath`
  on all 786 reachable ordered zone pairs; 66 S2 pairs (the opposite corners
  of the 4-cycles) have two shortest routes and the original's pick depends on
  `FindGameObjectsWithTag` order plus Mono's unstable `List.Sort` — the port
  takes the first door in scene order. The click raycast orders items and
  doors by the near face of their world box (`z - dz`), which is what
  `Physics.Raycast`'s hit distance ranks; 113 of the 667 XY-overlapping
  collider pairs would order differently by centre.
- Reference shorthand: comments cite the original three ways — the full
  `File.cs:NN-MM`; the short `cs:NN` (the file is the one named by the
  enclosing class/def docstring); or by member name
  (`AnimationInstance.SetStartFrame`). A grep for `\.cs:\d` alone undercounts
  by an order of magnitude.

### Season 2's start and the last plan findings

- **Season-2 start.** `Pawn.FinishedEntrance` is serialized (Pawn.cs:119):
  every Season-2 level (and the S1 intros) ships Woody's TRUE, the 14 S1
  levels FALSE. With it true there is no entrance walk — `Woody.Start` leaves
  the input unlocked (`InputLocked = !FinishedEntrance`, Woody.cs:191),
  `Woody.Update` never arms the EntranceTimer (cs:223-231), `TakeNextStep`
  never plays HelloAnimation (Pawn.cs:1064-1067; the S2 sheet has no
  `Hello`). `IntroAnimation.StartGame` (cs:300-304) locks the NFH2Path Woody
  and plays `HelloAnimationNFH2` = `Entrance` (Pawn.cs:213; 11 frames,
  10 fps, not Blocking) whose single end unlocks him (Woody.cs:372-375). The
  port's Level210 "walk-in catch" was that invented walk-in (StartLocation
  Zone02 → EntranceLocation Zone01) meeting the neighbour's DeckChair walk.
- **AddInventoryToObject** (Item.cs:1791-1810): the L208 snake and elephant
  rounds (cs:1559, 1582) refill the emptied Mouse (its own InventoryToAdd)
  with a fresh IT2_Rat when its InventoryItems is null; TakeItemCount 20
  keeps the dexterity game (cs:1466-1469); both rat tricks pay in one game.
- **InventoryManager.InventoryItems** (InventoryManager.cs:5): the serialized
  starting inventory — Level209 alone ships the pen knife
  (`FirstInventoryItem`, HUD.cs:972-978 initializes it on the first draw).
- **MotherWakeSleepBehavior.ProgressBarDelay** (cs:33/40, 46-52): 2 s after
  MotherLookLoop the L210 Mother210 bar's `RestoreVariables` re-arms
  `ExecutedOnce`, so her IsSleeping window opens every lap (6.5-25.9,
  64.9-84.3, 99.6-119.0 …); the bar's own end never deactivates a Mother210
  bar (ProgressBar.cs:164-172).
- **MotherSleepBehaviour.ForceSleep / ForceSleepAfterTrick** (cs:73-88): the
  Get* getters stamp CurrentAnimationSequence (MotherSecondUse /
  MotherExtraUse, Item.cs:936-940, 977-981) — L214's DeckChairMother bar
  window; the tricked arm reads the raw MotherUseTrickedAnimation
  (MotherSleepLoop) with no stamp. The forced sequence's end still stops her
  current action (AnimationControllerBase.cs:242-246: the controller's
  ActionManager, not the call's). Her bar object is re-activated by every
  MotherUse (Item.cs:1108-1116), so the L214 window repeats each lap
  (61-119, 165-223, …).
- **L214's captain cabin.** The DoorBack pair ships active with
  DisableOnStart (Door.cs:63-66); ZoneController.Start keeps the
  Zone03↔Zone05 edge (`Item.CaptainDoorBehavior`, Item.cs:2606-2623,
  re-activates both and retargets his CaptainDoor action at CaptainControls
  in Zone05); while inactive, LinkNodes finds no door and FindPath is null
  (Helpers.cs:194-205, 243-248) — `Level.find_path` refuses a disabled door
  the same way. The 6th L214 count (CaptainMug / Captain: no neighbour use,
  no linked pay) is dead by data; winning=4. Level211's FishingRod is
  unreachable by data too: its whole XY box lies inside the Zone04
  TransitionDownwards box and the door's near face (z -4.466) beats the
  rod's (-4.05) on the camera-plane raycast (Pawn.cs:403, Woody.cs:708);
  7/8 (winning 6). `Level208Behaviors.CowGetUpAux1` (cs:71-80, 112-115)
  never clears after the neighbour's first CowRide: every animation switch
  of his forces the cow to IdleNormal (AnimationControllerBase.cs:380-385),
  so the crap window (frame 27 of the primed pose, cs:118-131) needs the
  prime before his first ride or a 2.8 s span without a switch.

### The quads' texture window

A quad's material carries `_MainTex_ST` — the Plane's 0..1 UVs sample
`uv * scale + offset` — and 41 of the 267 quads use it: L101's Binoculars
shows the (0.625..0.70, 0.34..0.52) window of a 256×256 sheet (the port
drew the whole texture into 23×37 px — a speck), the Open_Chest 0.95×1,
L103-106's MumSmeared 1×2.5 from v=-0.9, L102's Beer 1.2×1.5. The exporter
now emits the window as the quad's `uv` (tools/export_level.py
`_quad_texture`, tools/assets.py `read_material_maintex_st`) and
`draw_quad` blits that source rect; the six windows that leave the texture
all sample Clamp textures, so the outside bands repeat the edge row/column
(3×3 bands at most). Viewer conveniences added at the same time (viewer
decisions, no game counterpart): a single level on the command line —
run.sh's default — still gets `[` `]` over its season's siblings, and the
score screen's OK opens the next level of the list (the original goes to
the level selection menu, LevelLoader, not modelled).

### Documented, not reproduced

- `AnimationControllerBase.Hidden` freezing `Refresh` IS reproduced (see the
  Level205 paragraph); still open: the ShouldStopAction stale latch
  (cs:344-348), the Invoke slot overwrite (GameInfo.cs:513-533), the frozen
  Woody's path resuming after the finish pose (PawnAnimationController.cs:97),
  a door-exit catch or a stored-click replay inside the 2.5 s win wait
  (Pawn.cs:366-378 has no GameEnding gate — the original then plays two
  endings over each other), the UseDoorAtOnce carry-over, the parked-run
  edge cases above, and the two hidden-use timings of the routine section.
- The Season 1 start under the PC profile (open 2026-10-03, carried
  2026-10-04: `Routine.tick`, `pcprofile.S1_START_TICKS`). In Badinfos' run
  (pc_s1_all_720 at 30 fps) the neighbour's bubble stays empty for 3.07 s
  after the level card gives way — 230.83 -> 233.90 (101), 370.57 -> 373.63
  (102: the sofa slides in on 373.633), 548.27 -> 551.37 (103), 712.83 ->
  715.90 (104), 961.40 -> 964.47 (105), 1151.73 -> 1154.83 (106) — while
  Woody walks in and the clock runs (5:00 until 371.5, 4:59 at 372). The
  card is GFXEngine's title object (vtable 0x100a39a4 over 0x100a3584, made
  by fcn.1000eef0 -> fcn.10011ff0 with GetTickCount: its elements keyed at
  +2.5 to +7.5 s, its limit +0x40 the tick plus 8000 ms); its update
  (slot 10, 0x10011eb0) or any key but the modifiers or a click
  (0x10011f20, 0x10011fc0) closes it (fcn.10011dd0) and the start message
  sets the level's running byte +0x88 (0x4417d9), which game.exe's level
  update (fcn.0043ab40) needs for the triggers, the actors' pass and the
  rest (0x43b2d0-0x43b2fc) — the first tick of play. The neighbour's wait
  is his own: the AddActor handler (fcn.00439fe0) pushes his level class's
  job (0x43a35c for level_sofa, fcn.00470600: state 0) and then, at the
  head of the queue (fcn.00444d30 -> fcn.00478f90), the start job
  fcn.004718b0 (0x43a7cb, vtable 0x4e5260) — Woody gets one as well
  (0x43a207). Its step for anyone but Woody (fcn.004715c0) pushes a wait of
  36 on its first tick (fcn.00471410 -> fcn.0047e520 with 0x24) and, the
  wait done, posts `normal` (fcn.00471570) and ends; the wait (0x47e500)
  counts down and ends on the count 0, 37 steps, not breakable (+4 0). So
  the class's case 0 — its SetIcon first (0x46f96a) — runs on the 37th
  tick after the first: 3.08 s, and a trigger that came meanwhile waits
  for it (tutorial_3's dog, answered on tick 39). The port held the
  mobile's DelayStart (1.5 s, Rottweiler.cs:153) and showed the first
  action's icon from the first frame; under the profile the neighbour's
  first action starts 37 ticks after the first tick (his first move at
  3.117 s against 1.517), the bubble stays empty until it starts, and the
  catch no longer waits for it: game.exe's state function tests the rooms,
  the pause byte and the hideout flag only (fcn.00436bb0, 0x436cc7-
  0x436d31), from the first tick of play. (Season 2 has no such wait: its
  scripts run from the level's first update — the level update 0x100442b3
  runs the actors' jobs on every call, and its status tick counts the
  time +0x24 the HUD clock divides by 12, so the first update is a tick
  after the clock's origin —, a script's first step pushing its GoTo
  without a first run (0x1001e0ce), whose first update moves: the first
  move two ticks in, `pcprofile.S2_START_TICKS`, since 2026-10-11; the
  profile had started them on the first frame, and E02-E14's first
  stations came 0.15 s after the port's on the HUD clock's own origin —
  0:01 at 1.001-s steps from it, within 0.04 s of the survey's — now
  within 0.08.) His first walk leaves from level.xml's place (PCStart on the
  Rottweiler, tools/pcref/pc_walks_s1.py neighbour_start; `Pawn.pc1_stand_at`
  at the spawn), the mobile start stood on it: 101's GOTO from 500/420 to
  the sofa's 335/410 is 24 ticks (since 2026-09-30; the mobile start mapped
  into the room before, a second longer on 101-103). Woody's own start job, carried the same day (`World.spawn_pawn`,
  the entrance in `World.tick`, `Pawn._pc1_marks`; PCStart on Player from
  tools/pcref/pc_walks_s1.py): its Woody branch (fcn.00471960) idles its
  first tick, pushes on its second the walk to the room `anc` (fcn.004716f0
  -> fcn.004764b0: vtable 0x4e5400; the handler writes the string 0x4e0c80
  into its dead third argument's slot, tutorial_1 `kit` 0x4e0c88), whose
  first update on the third tick pushes the walk job and its mover with the
  run-now flag 1, then his `start` ACTION (generic/objects.xml: the
  triumph's last nine frames, `auto` 8, a job of 10) and `normal` — his
  queue takes a command only then. level.xml starts him in the street,
  fro 380/218 on every level, 324 px from the front door's standing point
  (56): 19 moves, the pass (25 ticks) in the last, `start` from the tick
  after it, his input on tick 55 (4.58 s). E01: on the porch at 231.87
  (from the view's right edge), at the door 232.5, the pass to ~234.6, his
  first walk to the chest 235.4 — 4.57 s after the card. The port walked
  the mobile's entrance (0.5 s, the porch's last 0.8 u, Hello 0.7 s: his
  input at 3.65 s); under the profile the walk moves on the third tick, the
  porch leg lasts the PC's 18 ticks from level.xml's point (a stood point,
  the porch having no PC room), the pass the PC's, and the greeting the
  `start`'s 10 ticks (his input 4.55 s, the first walk 4.567 on 101).
- Dead by the data, confirmed by the plans: L112's GroundSkates 14 (both
  `OnTrickDone` paths die in the parked ride — README above), L113's
  ElectricTrap 8 (its collider sits inside and behind the basement door's,
  the raycast always hits the door), L114's Gramaphone and Pipe (primable only
  while the neighbour is in the room, no hide there), L108's ToothBrush (a
  ~0.1 s window under perfect input), L206's Weights/DynamiteBox (Zone04
  sealed by the awake Mother's infinite poses); the level's TotalTricksCount
  counts them, the win comes at WinningTricksCount.

## The menus and the flow (runtime/app.py, runtime/menu.py)

`runtime/app.py` is the whole game: the scene machine the original wraps
around the levels. `CoreFrameworkController` loads "Entry"
(CoreFrameworkController.cs:24-27); the port's `App` builds the Entry
scene's `Menu` (runtime/menu.py) over `levels/s1/Entry.json`, and a level
start swaps in the `Viewer` sharing the same SDL window, renderer, texture
cache and mixer. `./run.sh` starts it; `./run.sh <name>.json` still opens
the bare level viewer.

What runs, each class against its file:

- **The splash** — `GameIntroAnimation`: Company (2 s) → Company2 (2 s) →
  Game (1.5 s) → "tap to start"; any click/Esc enters the menu
  (`EnterGame`, cs:97-103); the static `Finished` keeps it one-shot per
  process, so returning from a level skips it.
- **The widgets** — `Control` / `ControlButton` / `ControlWindow` /
  `ControlToggle` / `ControlSlider` / `ControlRadioButton(+Group,
  Initializer)` over the exported GameObject tree with its active flags;
  `Control.SetObjectActive` toggles the object and its direct children
  (Control.cs:305-322). A click is the mouse-up over the control
  (Control.LateUpdate, cs:243-250); the pointer-over state shows the hover
  texture (the PC look; the mobile CheckTextureIndex only knows pressed).
  A widget whose window a click just activated does not see that same
  click — Unity schedules a freshly activated behaviour's LateUpdate for
  the next frame, and `OnHouseButtonStart` shares `MenuButtonStart`'s
  exact rect, so without this the season selection would fall through.
- **The level pages** — `LevelDataGUIRenderer` under the 1024×768
  `GUI.matrix`: the `L{i}T/H/D/B` strings, the Duration / MinRating /
  Record / TricksPlayed format strings, the trick coins stepping ×1.5
  width from `StartTrickRect`, the NFH2 variant (the world map with the
  season-2 totals via `CalculateTricks`, the shipped `i + 18` slots).
- **The tiles** — `ControlRadioButton`: textures rebuilt per progress
  (`_normal`/`_passed`/`_perfect` + hover/pressed), the rating percentage
  label, `LastLoadedLevel(2)` written on select, the 0.25 s double-click
  start, the group initializer re-selecting the last level on window open
  (`ControlRadioButtonInitializer.OnEnable`; out-of-range → 0).
- **The settings** — `Level.LoadSettings` defaults (Level.cs:278-307):
  Music/AudioEnabled 1, Music/AudioLevel 10, TimedGame 1, TrickCamera 0,
  Language 0, Sensibility 0.5; the sliders write `value = |mouse.x -
  rect.x| / rect.width`, the toggles flip ints, ApplySettings re-reads and
  re-applies the audio. PlayerPrefs is `runtime/prefs.py` — one JSON at
  `$XDG_DATA_HOME/nfh/prefs.json` (`NFH_PREFS` overrides).
- **The languages** — the flag buttons stage `Control.SelectedLang`; the
  options' OK (`SetLanguage`) writes the pref and reloads Entry
  (`LocalizationManager.SetCurrentLanguage`, cs:189-206); Back
  (`UnsetLanguage`) reverts. The strings come from
  `strings/<season>/<Lang|NEW_LANG_*>.txt`; the level HUD reads the same
  language (hud.load_strings).
- **The credits** — `Credits`: the names/entries XML TextAssets, the
  styles by name, the −40 px/s scroll after the 1.5 s pause, the window
  force-closing 1.5 s after the last entry crosses the top. The original
  mutates the entry rects inside OnGUI; the port moves them in `tick` so
  a headless frame advances identically.
- **The loading screens** — `LevelLoader.OnGUI` out of Entry,
  `LevelTransition` (the Transition scene) out of a level. The original
  loads async and fills the bar with `LoadingOperation.progress`; the
  port's load is blocking, so the screen draws once with the Transition's
  fixed 0.8 fill and holds `LoadTimer` (0.1 s).
- **The title cards** — `IntroAnimation`: the seven-state coroutine with
  the serialized stage times and the px/s slides (`IncrementWithCap`),
  "IN" + `L{n}T`, sizes `CalculateFontSize+5/+6`; a click/Esc skips
  (`StopIntroAnimation`). The camera parks on the neighbour for the span
  (`SnapToRottweilerImmediate`, cs:259-262) and `StartGame` glides it back
  (`SnapToWoody`). During the cards the port ticks only the ambient
  AnimPlayers (`World.tick_ambient`) — the actors wait for `CanStart`,
  the clock for `IntroAnimation.Finished` — and the world clock starts at
  StartGame, the port's t=0 (the audit's convention); the music picks up
  the elapsed card time (`World.start_music(elapsed)`), so the clap
  resumes mid-jingle exactly as the always-running original sources do.
- **The in-game menu** — `InGameMenu` over the level's own widget scene:
  Esc / the power button toggle it (`Woody.FindInput`, cs:583-586;
  `InGameMenu.Toggle` gated on the exit dialog), Enable freezes time and
  shows the `IsInGameMenu` renderer page, Continue/`DisableInGameMenu`
  resumes, Restart is `samesame`, Quit "Entry", SelectEpisode "Entry" +
  `ReturnToLevelSelection`. The score screen's Restart reloads and OK
  raises `Level.OpenLevelSelection` (HUD.cs:1287-1299); the Entry scene's
  `Level.Update` arm then opens the selection window `MenuLoader` picked —
  stamped 1/2 by Woody's path at HUD build (HUD.cs:358-368).
- **The confirmations** — `ExitConfirmation` (+`DirectorAnimation`'s
  face strip at `DirectorFaceInterval`): the destructive buttons'
  `RequireConfirmation`, the first window's Esc-to-quit
  (`ShowQuitGameConfirmation` + `EscapeAux`), and the exit door:
  a finished-entrance pass through an `ExitDoor` parks the pawn
  (`Pawn.cs:1378-1383`, `ShowExitConfirmation` → `PauseMovement`) and asks;
  Yes runs `ContinueExit`, No `AbortExit` (Woody.cs:558-568,
  Pawn.cs:1500-1515). The bare viewer has no dialog and passes straight
  through, as before.
- **The score save** — `GameInfo.CalculateScore`'s tail
  (`Level.SaveScore(GetGameOnlyLevelIndex(), ...)`, GameInfo.cs:429-435):
  tricks/rating only rise, completion sticks, Perfect is the ≥100 arm.

Port decisions, each documented in place:

- **One process, one Entry.** The original shipped two apps that launch
  each other (`ControlButton.CanLaunchApplication` /
  `BuildSettings.AppToLaunch`, ControlButton.cs:153-160); the port hosts
  both seasons and always returns to Season 1's Entry, whose
  GameSelection already carries both level selections. `levels/s2/
  Entry.json` stays unused.
- **The packs are unlocked.** `LevelUnlocker`/`LevelPackUnlocker` lock
  tiles by the store's purchase state (LevelUnlocker.cs:82-93); there is
  no store here, so every tile is open (the `TestMode` arm's outcome).
- **The Level112/113 index swap is kept.** The build order ships
  Level113 as `level16` and Level112 as `level17` (the exports'
  `unity_scene` fields), so `GetGameOnlyLevelIndex` = loadedLevel−2
  computes 15 for Level112 and 14 for Level113 — while their menu tiles
  serialize LevelIndex 14/15 and the Entry tables (`TricksTotal[14]`=10 =
  Level112's count) follow the tile order. The original therefore shows
  the *other* level's title card and writes its progress into the other's
  slot for this pair; the port reproduces it rather than fix it.
- **Fullscreen is the port's own toggle** (the PC build had one; the
  Android decompile has no SettingKey for it): a synthesized
  `ControlToggle` in both options windows, the `Fullscreen` pref,
  SDL fullscreen-desktop over the 800×600 logical size.
- **The Entry options honour the authored child flags.**
  `Control.SetObjectActive` force-activates every direct child
  (Control.cs:406-424) — the in-game menu depends on that (its whole
  widget set ships inactive and only Enable turns it on) — but in the
  Entry options it also resurrects the two desktop buttons the authors
  serialized OFF (`MenuButtonBack`, `MenuButtonLang`), painting BACK
  across RESET SAVED GAME DATA. The port's Entry scene alone re-applies
  each child's authored activeSelf on enable
  (`SceneData.restore_authored`); the language stays reachable through
  the main menu's flag combo — the mobile path.
- **The sliders' fill is clamped to the track.** `ControlSlider.LoadValue`
  reads the raw default 10 into a [0,1]-ranged control
  (ControlSlider.cs:47-70: `CalculatedScreenRect.width *= FloatValue`,
  `ScreenUVRect.width = FloatValue`), so the original's untouched first
  run paints a fill ten tracks wide, out to the screen edge. The port
  clamps the drawn fill at 1 — a cosmetic departure; the stored value
  and the volume (already clamped) are untouched, and the first drag
  writes [0,1] in both.

`tests/run_menu.py` drives the whole flow headless (the splash, the
window graph, the tiles and prefs, the cards, the in-game menu, the
confirmations, both score exits, season 2, the exit door, the language
reload, the fullscreen pref) — 70 checks.

## The tutorial layer (runtime/tutorial.py)

`LevelScript` / `LevelScriptAction` run the three Intro scenes and the two
Season-2 tutorial levels (`GameInfo.ShowTutorialTextAfterIntro` activates
the inactive LevelScript object at StartGame, IntroAnimation.cs:305-307).
Each action arms one completion signal (`LevelScriptAction.Initialize`) and
the world raises it from the original's sites:

- an Item's use — `Used = true`'s tail (Item.cs:1894-1897) — or its
  look-at when `CompleteOnLookAt` (CheckDescriptionTooltip's arm,
  cs:1817-1819);
- a Door pass — Woody.OnDoorEnterAnimationFinished compares the far half
  (Woody.cs:477-480);
- a Zone entry (Pawn.ChangeZone, Pawn.cs:1592-1595);
- Woody within `Threshold` of the x-location (Woody.Update, cs:288-291).

`CompleteCurrentAction` (LevelScript.cs:148-166) unlocks/locks the listed
doors and items, stops Woody on the door/location kinds, unfreezes the
neighbour's manager (`ActionManager.Unfreeze` with the ForceAdvance pair),
re-arms the director faces, and past the last action calls `ForceWinGame`.
The message box, the `DescriptionMobile` strings (the alternate pair
latched by the neighbour's trick / action — Rottweiler.cs:789-792,
RoutineActionUse.cs:405-407), the world-anchored arrow/sign HUDAnimations
(64 px design cells) and `DirectorAnimation.DrawFaces`' two-loop ping-pong
all follow their files.

The four `TutorialScriptCamera*` scene scripts are ported state machine by
state machine: Intro102's film-overlay rides on the MumSmeared/Marble
tricks; Intro103 wakes the dog-frozen manager (the port's
`Routine.freeze_neighbour` / `stop_dog_action` mirror the ActionManager
flags) and releases the marble walk; Level201 (NFH2) stages the neighbour
with synthetic MoveOnly steps (`AddAction`/`RemoveAction`), the
stair/transition locks and the water-puddle field surgery, closing 35 s
after the last message; Level206 (NFH2206) runs the pillow lesson with the
Mother's action-table rewrites. `GameCamera.SnapTo*Immediate` maps to the
viewer camera.

Two departures this layer surfaced, both fixed by code:

- **TemporalLock is now modelled** (Door.cs; ZoneController.Start's
  `!Locked || TemporalLock` edge): the Intro doors keep their zone edges
  while locked and `find_path` refuses a route through a locked door
  (Helpers.GetDoorBetweenZones wants `!Locked`) — the audit-era note that
  the arm had no observable effect stopped holding the moment the tutorial
  unlocks doors at runtime.
- **A MoveOnly step's stop side-effects run** (RoutineActionUse.cs:386-412:
  only the tricked unlocks sit behind `Item != null`) — Intro103's dog
  walk is a MoveOnly step whose `ItemsToUnlock` opens the Drawer.

Under the PC profile Level201 runs the PC's own tutorial instead
(`TutorialPC201`, docs/PC_FIDELITY.md "201's tutorial"): GameLogic.dll's
`aux` director step by step (the welcome box, the messages from
ship1/strings.xml, the waypoint signs and marker arrows over the
remaster's strips, the gates on Woody's position, inventory and room, the
lost game's relay) and the neighbour's script carried on his routine by
phase, with the entry run, wheeze and shout after the combo
(`Routine._finish` asks `pc_trick_hook`), the scripted shouts' levels
(`World.play_angry` asks `pc_shout`) and the rail's repair on his next
visit; its data is the overlay's PCTutorial. The App holds the level
while the welcome box shows; the harness clicks it away. Level206 runs
the PC's own lesson the same way (`TutorialPC206`, docs/PC_FIDELITY.md
"206's lesson"): the `aux` director, the Mother's and the neighbour's
scripts step by step on the level's ticks (the messages from
ship2/strings.xml, the marker arrows, the gates on Woody's inventory,
room and hideout, the behaviours `call`, `order`, `mother_pillow`,
`tutorial` and `mother_fight` offered on the tick after their posts),
the pawns walked and their clips paced to the PC's job ticks while both
routines stay frozen, the thought bubbles' icons through the routines'
`pc_bubble` (Hud._think_bubble), then the lap from the mobile's selected
index and the Mother's End1.

Under the PC profile the three Intro scenes run the PC's tutorial levels
instead (`TutorialPC101`, `TutorialPC102`, `TutorialPC103` over
`TutorialPCS1`; docs/PC_FIDELITY.md "The Season 1 tutorials by the PC's
code"): game.exe's Level_Tutorial1 and the tutorial_2 / tutorial_3
classes — the director's states (`_d<n>`) and the neighbour's (`_n<n>`)
once a 12 Hz level tick, the PC's numbers; the trigger pass first
(trigger.xml's nearobj and room triggers, the actions' `behavior`
records posted as Woody's action ends through `on_item_used`, the
scripts' messages delivered on the next tick), the filters and handlers
moving the waiting states on; the messages from the tutorial's
strings.xml, the marker arrows and the signs over the remaster's strips,
the doors unlocked (and tutorial_3's lir/kit locked) as the PC shows and
hides them, the camera on the neighbour (`follow`). His GoTos are the
routine's MoveOnly steps to the PC points, the manager frozen on arrival
(the script's next update runs there; the PC point kept, `pc1_stand_at`);
his reactions the Season 1 profile's walk-by and slip, their message
steps through `Tutorial.pc_react_step` (`Routine._surprise_near_done`'s
PCFireWait, `World.s1_fire`); tutorial_3's dog woken by the director's
whistle (AlerterFSM.on_notice_woody; its AlertOnStartTimer off). The
Season 1 profile's path goes round a locked door where the mobile's
shortest hops are refused (`Level.find_path_open`: game.exe's path
finder leaves out a door that is not present, fcn.004471a0). The data is
the overlay's PCTutorial on the LevelScript and the items' PC fields
(tools/pcref/pc_tutorial_s1.py), the walk data PCWalkRoom / PCWalkDoor /
PCDoorTicks (tools/pcref/pc_walks_s1.py on the Intro scenes).

`tests/run_tutorial.py` drives all five scenes (Intro101 start to the
forced win; Intro102/103 through every signal kind and both cameras
under the mobile profile, and the PC's three tutorials under the PC one;
the L201/L206 openings, their mobile lessons under the mobile profile,
L201's PC tutorial up to the demo lap and L206's PC lesson through to the
lap under the PC one) — 88 checks.

## The PC profile's Season 1, tick for tick (2026-10-18)

The originals' runs — the fourteen plans and twenty-four variants, a trick
left out and the level run to its time limit (tools/pcoracle) — are replayed
by the port with the state logged every frame (`NFH_STATE_EVERY=1`) and laid
beside the trace on one clock: a port frame f is the original's tick
f / 5 + 1. The readers are tools/pcoracle/tick. What is compared: every ICON
against the bubble, every fire, the neighbour's moves and action starts,
Woody's door passes. All thirty-eight runs agree on each of them: the same
tick on both sides. The comparison reads the level's clock (`World.time`),
not the harness's (0.996 of it under the profile — the earlier "lap a tick
short" and the drift of a second in five minutes were that reading).

What was read from game.exe to get there:

- **the door step** (update 0x474590, start fcn.004741e0): the actor walks to
  the door's standing point — up the climb of a back door — and the step
  waits there while the door's flag 8 is up (fcn.0043c2b0 at 0x474723); the
  pass that holds the pair raised it on both doors (fcn.0043c280 at 0x474212,
  0x474221) and drops it in its last update (0x4749d7, 0x4749e4). Woody's jobs
  run before the neighbour's in a tick: the neighbour starts in the tick
  Woody's pass ends, Woody the tick after the neighbour's (`Pawn._pc1_pair_free`,
  `_wait_for_passing`; twenty hand-overs in the traces). The mobile parks
  the pawn at the foot of the stairs;
- **a fire's own clip** named by a register is the neighbour's action of that
  name; with no record in the level it is the animation alone timed as
  `auto` — the frames less one, and an ACTION step's two ticks
  (tools/pcref/trick_branches.py: 108's `spit` 20, `show_black_teeth` 57);
- **a tricked stand** from the port's `using` — the tick after the case's
  run — to the fire is the list's first update, its StopMsg where the arm
  has one, and the jobs: 111's washer and drier arms open with a StopMsg
  the plain arm lacks, 113's hot heater is 41 ticks, its drill with the
  fuse out 104;
- **the DoAction wrapper** (fcn.00479c70) pushes its action at the queue's
  head by itself: a case that made its list before its test (fcn.00476770)
  and then takes the plain arm through the wrapper never pushes that list —
  113's heater vents 55 ticks, not 56 (tools/pcref/lap_model.py `NOLIST`);
- **the repair helper** (fcn.0047ae70) tests isActorAtObject as the case's
  sequence is built (0x47aebb), so its list carries a GoTo whenever he is
  not on the tricked object's hotspot *then*: a case that walks its own GOTO
  to the object first (`PCFixGoto`, 107's fast wheel) and a case whose own
  list switches the tricked object in before the fire (`PCFixHelperGoto`,
  114's black cups) both stand that GoTo out with no move, three ticks; a
  case that sits through its fire inside the object (`PCFixLeave`, 102's
  sawed sofa) has the GoTo's walk job leave it first — the `leave` puts
  him on the object's out point, its last tick the mover's first;
- **a LEAVE before the fire** puts him on the tricked object's `neighbor_out`
  (`PCLeavePoint`, applied as the reaction starts): the repair's walk is
  from there. The occupied object's LEAVE (fcn.00444ad0, fcn.00473ea0) is two
  ticks of the stand (105's score, 113's cut ladder);
- **the case's own instants and job-less cases behind a fire** run after the
  fire's list, a tick each (`PCCaseTail`: an ENTER of the object he sits in
  already, a switch back, the class's empty cases — 109's cases 28 and 1);
  the ones before the tricked list's own case are the stand's
  (`use(..., lead=)` in tools/pcref/pc_reactions.py: 108's lotion behind two
  IsVariant tests, 109's bottle behind the pig-out case);
- **a redo after the repair** is the class's cases after the tricked one: a
  visit's stand less the ticks that case passed in (`PCRedoCut`), or the
  station's case from its top — the ICON a tick before its first job, the
  GOTO walked again from where the repair left him (`PCRedoGoto`: 102's
  sofa, four moves up from the floor; 109's pig);
- **an urgent that is a case of the class** hands on to the case its code
  names: the antenna's run to the sofa's (101's case 8 to 1, 102's 9 to 6),
  whatever the sofa's own trick has done (`PCRedoAfterUrgent`, where the
  remaster skips an action whose trick has fired); a trigger's handler to
  the interrupted case again, its ICON included (`Routine._pc_resume_lead`);
- **a station's own case that sets an ICON** does so in its run, the tick
  before its first job — the walk's last tick here (`PCIconArrive`: 109's
  bed, ICON bed over the GOTO and ICON sleep);
- **a fixing tool's case** (110's extinguisher, 111's vacuum, 113's valves):
  the take with the list's first update before it and the message step
  that removes the tool behind it (`PCGrabSeconds`; the tricked arm's own
  StopMsg in `PCGrabSecondsTricked`), the stand at the target to the fire,
  the use after the repair, the walk back and the give with the list's
  closing message and the class's way back to the interrupted case
  (`PCReturnSeconds`). The next case's ICON comes in the tick of the case's
  last step, its GOTO a tick on — at the repair's end only where the case
  ends there. 113's valves are the case alone, seven ticks, after the
  valve's own ICON in the tick the shout's StopMsg runs;
- **the noise wake** (level_pig's `wakeup`): the trigger pass of the tick
  after Woody's move takes it and pushes the list, whose first update pushes
  the LEAVE — two ticks after the move, the move a pass ends with included;
  the list's switch back is the tick of the next case's ICON;
- **112's skates** are one list (0x46303e-0x46355a): a StopMsg, the skate's
  removal, the gait, the dog's wakeup, the GoTo to kit/window with the
  `fallout` as its follow-up, a timer of twelve, the callback that puts him
  on fro/outside (0x462ca0: level.xml's 380/218), the fire, the gait, the
  GoTo to anc/inside (780/420), the gait, `wheeze`, `shout2`, a StopMsg.
  The slide's first move is in the trigger's sixth tick, the fall starts in
  the slide's last, the way back in is walked by the PC's legs from the
  point he was put on (`PCComeBackPoint`, `PCBreathPoint`) and ends as a
  GOTO does, two ticks before the list goes on;
- **Woody's standing animation** decides his walk's first move as the
  neighbour's does (`Pawn.pc1_anim`: 12 px more from ms3 leftwards or ms1
  rightwards, 2 on tiptoe, none from ms0, ms2, `smile`, `inv`, `start`):
  `start` at the entrance, the mover's arrival, the pass's next, his action's
  actornextanim (`PCWoodyNext`, tools/pcref/pc_woody.py), ms2 after an idle
  clip. His action's object is the combination's base of the inventory he
  holds in the item's room, else the object of the item's name
  (tools/pcref/pc_walks_s1.py `woody_targets`): its `woody` hotspot is where
  he walks (`PCWalkPoint`), its record how long he acts (`PCWoodySeconds`);
- **his container step** (0x47ee40) is a state a visit of its update: the
  `open`, the `take` or — with nothing left — his `surprise`, then, after a
  take alone, the update that puts the content into his inventory
  (0x47f107-0x47f139, "not done"), then its end. A take holds his queue a
  tick longer than its actions (sixteen clicks made during a take walked two
  records after his standing animation came back, five made during the
  `surprise` one); a combination that opens a container goes on with that
  step by itself (111's shovel on the flower, 48 ticks in all; 108's key on
  the first aid, 21 — the remaster plays its prime clips for the first and,
  the kit's unlock being a rule of its own, an empty search for the second:
  either way the clips it plays last the original's action,
  `World.woody_prime`);
- **a click made during his action** is a GOTO behind the action's job: the
  remaster drops a click made during a pick-up (BlockWhenItemPick), the
  profile keeps it for the action's end (`World._pc1_queues_click`,
  `Pawn.pc_acting`);
- **his hideout's leave** is the walk job's of the click that takes him out,
  its last tick the first move's; the entrance is the front door's pass
  alone, his `start` in the tick it ends;
- **the level's clock** (fcn.00438a80, 0x438aee-0x438b79) counts the elapsed
  ticks against the limit on every update of a running level and posts them
  each twelfth; Woody's `lose` follows the limit by four ticks (102: 3604 of
  3600, 111: 7204 of 7200), by 29 where he is busy (105, 114). The
  remaster's chain reaches its clock arm only with nobody seeing Woody and
  ends a second short of the limit (`int(time) <= 0`): under the profile
  the clock runs through a sighting no catch comes of and ends on the limit;
- **his idle job** (fcn.00479040, the job under all his others;
  `World._pc_idle_tick`, pcprofile.S1_IDLE_TICKS): its first update notes
  the level's tick and each later one compares — on the 361st past it (0x168,
  the `jae` at 0x479083) it notes the tick again, draws one of two names
  (fcn.00435810 with 2 over the table at 0x51b430) and pushes `idle1` or
  `idle2` on his queue; the count goes on under the clip, so the clips
  follow one another 361 ticks apart, start to start. The job starts anew
  when the job above it is done — the update after a walk's last move, the
  second after an action's next animation is set, the one his `start` ends
  in — and the pushed action's animation is set the update after the push:
  363 records after a walk's stand, 364 after an action's `smile` or `ms0`
  (a container's take the same: its queue's extra update is in its
  seconds), 372 after `start`. generic/anims.xml has idle1 as w_clock, 31
  frames, and idle2 as w_toc with the knock on the glass, 22 — the
  remaster's IdleClock and IdleKnock, played at those ticks, ms2 after
  either. His `decline` of an input (w_nono, 19 frames: the remaster's
  NoNo, `World._woody_cant_use`) is a job as any and the idle job starts
  anew behind it. A click walks him out of the clip (level_DIY: idle2 from
  3152, an input in 3154, the move in 3156's record). The remaster's rule
  was 30 s of no input and the clips at their own lengths: on the 38 runs
  none of the original's 137 clips fell on its tick, all of them do now,
  start and length (`tools/pcoracle/tick/idle.py`; a replay draws the run's
  own clips, `option idles`, and plays the run's declines of inputs the
  scene has no item for, `decline`).

The plans follow: Woody on the original's ticks is later where he takes
and where a door is handed over, and two of the twenty-eight had a window
that close — 108's pass into the parrot's room started 1.4 ticks before the
bird fell asleep (its wait is a second longer), 111's tiptoe out of the
living room met the neighbour coming down (the bird food is taken on the
first way up).

Frame bookkeeping the ticks needed: a countdown over a whole number of
ticks compares with an epsilon (0.25 s less fifteen sixtieths leaves
4.9e-17, a frame); a hold or an in-stand fire counts from the frame after
the one that armed it; a step of a leg begun in a frame moves in that
frame; a held-back click replayed by the frame loop, and a walk a
behaviour lays on a pawn the script had frozen, have the frame that
released them for their first; a real sequence on Woody's controller ends
twice (its last element stands one more period), which a pace over it
counts in.

What stays, each with its number:

- the port's door pass covers the door step's last tick: the pawn is seen a
  tick later than on the original and the leg after the pass is a tick
  shorter (`after` legs) — every door-exit constant is counted from there;
- the repair's walk to an object off the station (107's wheel, 115 px) is
  stood out, not walked: the remaster's fix clip plays at the station;
- Woody's idle clips in a hideout: the remaster plays none there, and no
  run of the original has him hidden for 361 ticks; the draw of the two is
  the level's generator's on the original (a replay takes the run's own);
- after the time limit the original's neighbour finishes the job he is in
  (111: nine ticks of a walk) while Woody's `lose` waits its four ticks;
  the port freezes both on the limit;
- the pets' own clocks (the dog's whines after the skates' wakeup) and the
  objects' animations are not in the comparison;
- a message the original accepts but no click can send — a combination on
  an object not in the scene (105's football before the piano rolls it in:
  the action plays, the swap finds nothing, the trick is spent) — has no
  counterpart: the port's item is not there to click;
- Season 2's classes have had no pass of this kind.

## The PC profile's Season 2, tick for tick (2026-10-18, in progress)

The Season 1 method on the Season 2 originals: the fourteen levels' arm
runs (`~/nfh-bench/wine/logs/oracle_<folder>_armm1.jsonl`; 201's is its
plan's own, the welcome box clicked by the runner) against the port's
frame-level replays, a port frame f the original's tick f / 5 + 1
(`tools/pcoracle/tick/visits.py`: every icon change of the neighbour, his
arrivals and the trick records' credits on one clock; `legs.py` the same by
station; `flows.py` each tricked flow in the overlay's terms; `scenes.py`
the Trick Camera's pauses of Woody and the Mother, the original's flag
0x100000 against the port's `hud.frozen`; `walks.py` each walk's first and
last tick). What it compares is the script's clock — the icons, the
credits, the SHOUT, the arrivals, the first moves and the pauses. The
places along a walk are not compared: the mobile scene's geometry is not
the PC's, a walk's pieces carry the PC's ticks over the mobile's path.

**The queue, as the runs show it** (GameLogic.dll: the runner
fcn.100492a8, the sequence's update 0x1000ad52, the DoActions job
0x100020c0, the pushes fcn.10049216 / fcn.10049246) — each rule read off
ticks of several levels and put where the port's data comes from
(`tools/pcref/lap_model_s2.py` `_flow`, `_walk_shares`):

- A step runs, sets its ICON and pushes its GoTo in one tick; the mover's
  first move is the next tick. The walk's last move, then the GoTo's done
  tick, in which the step runs again and pushes its sequence without a
  first run: the first element is the tick after the arrival's. A sequence
  pushed with a first run (fcn.10049246 with its flag: 205's rockets)
  starts in the arrival's own tick.
- The sequence pushes one element a tick, with a first run. An instant
  element takes its tick. A DoAction's job sets its animations in the tick
  it is pushed, is done the Loader's time + 2 ticks later — the tick its
  next animations are set in — and in that tick the sequence pushes the
  next element; with none left the script's next step runs in it. A SHOUT
  pushes its clip's job without a first run: the Loader's time + 3 (shout2
  28, shout2_hard 87).
- The wrapper (fcn.1000f5c9) puts the scene's start before the list built
  so far: the list's first element, a tick — Woody's pause flag in the tick
  after the arrival's, the first action's animation the tick after that.
- A trick record pays the tick after its action's start plus its `time`
  (the credit reads the count before the tick's increment): 203's stage,
  the crash from tick 79 with time 8, the credit in 88.
- A bar counts from the tick after it is made and its continuation runs the
  tick after the last (202's mat 71 -> 192 for 120, 208's platform 66 ->
  127 for 60); a wait element the same (205's mat: 72 from 27, the table's
  step in 100).
- A job put on another actor's queue runs in the same tick (his queue is
  run after the neighbour's); the behaviour it posts as it ends is read by
  the neighbour's latch step the tick after (204's gong: the Elvis's `use`
  from 4067, the post in 4128, the leave step in 4129).
- A movement's first horizontal step from the stand facing its way is the
  gait record's `start` px longer (0x10009332; mg1 8 + 8, mg3 8 + 10): the
  run along x after a straight door pass takes a tick less (209's bazaar
  door: 385 -> 370 in one tick; `pcprofile.S2_START_PX`, `oxs`).
- The actors' queues run in level.xml's order every tick (PCOrder,
  `tools/pcref/pc_walks_s2.py` `orders`): what a step changes is seen by an
  actor later in the order in the same tick, by one earlier in the next.
  Read off both ways on 212 (the Mother, Woody, the neighbour): a straight
  door pass frees its pair in the tick of its last move, and a waiter later
  in the order goes through in that tick (450 / 450), one earlier in the
  next (2033 / 2034). The run into a door takes the route's last tick and
  the straight pass's first.
- A scene's pause (the Trick Camera: flag 0x100000 on Woody and the Mother)
  is set and cleared inside the neighbour's sequence: an actor whose queue
  runs before his stands from the tick after the flag's to the tick after
  its end, one after him over the flag's own ticks.
- The wrapper wraps the list its step holds in a local (fcn.1000aeb8), so
  the scene starts with that list's first element — which may be another
  station's part: 212's throne and ledge (the station before's lookaround),
  203's flush (the paper's stand), 209's hot shoe (the Taj Mahal's bar: 122
  ticks and one). 206's dumbbell wraps a list of its own after Fifi's put:
  no scene before it.
- A step handed over to that pushes its list without naming a next step
  runs again when the list is done and passes: a tick (212's bench,
  0x10035fdf).
- A GoTo that finds him on its hotspot is done in the step's own tick: the
  arrival is the icon's tick, no move.
- A step that builds nothing names the next and is done: a tick. 214's
  hatch step once the shards have written the hatch off (the class byte
  +0xe, tested before the icon: the pistol's `use` done in 4485, ICON
  shipshower in 4486), its bouquet step once the bouquet is the empty one
  (the icon set, then IsVariant finds neither: ICON bouquet in 7374, ICON
  steering in 7375).
- A poll of another actor's flag reads what that actor's step has left by
  the poll's turn of the tick. 214's pistol step asks for the Mother in her
  deck chair with her flag 4 clear (0x1003abc9-0x1003ac19); her awake step
  clears it in the tick the chair's `enter` is done, 11 ticks after her
  arrival, and his queue runs before hers: his `use` is built in the tick
  after, done 101 ticks on (her arrival in 1891, the next ICON in 2004) —
  in his arrival's own tick where she sits already (597, 698).
- A co-actor called to him from where she stands starts her GoTo in the
  tick her handler runs, the tick after his part's post; her fight's first
  update is two ticks after her last move (214's Olga from the bouquet:
  the post in 6247, eleven moves from 6249, the fight from 6261). From a
  hideout the route's `leave` comes first (her shower: 39 ticks) — or her
  step's own list, its elements a tick each and the step again for the
  GoTo (207's Olga off her mat: the `leave` from 3662, the switch, her
  first move in 3673).
- A composite element runs its children in its one tick (the list at +4,
  fcn.1000dada, where a sequence's is +8): 207's shell step shows the shell
  and sets his pose in the tick its action is done, the next step the tick
  after (3660, 3661).
- A poll of another actor's animation passes in the poll's turn of the
  tick as well: 207's castle step sees Olga's lift the tick after its
  first update (4172, 4173), the billboard's `enter` — its record 30 ticks
  in — starts the tick after that, and the scene's flag clears with the
  wrapper's end, an element after the SHOUT's (its job done in 4320, the
  flag in 4321).
- The walk step (fcn.10009889) takes the next place from the first waypoint
  — y before x, the gait record's px (fcn.10009215; with none left
  fcn.10009177 lays them: off the target's x to the room's floor line first,
  along it, then to the target's height) — and checks the room's other
  actors before it moves (fcn.10009489): one not paused and not `inv`,
  within 15 px across and 50 px along of the next place, ahead of him. A
  walking one (flag 0x80000) costs the tick, no move; a standing one drops
  the waypoints for a detour round him — 15 px aside, 50 px past, clamped
  to the target's x — whose first step is taken at once. A door pass's
  movement skips the check (fcn.10008f6a, +0x30).
- A step may put its actor on an object's hotspot itself, before its list
  (the object found by name, fcn.100409dd / fcn.1004ba02, its hotspot of the
  actor's name, fcn.10049e01, written at once by fcn.100418f6): 211's ladder
  step, 0x1003059d — the neighbour out of the fallen boat stands at the
  ladder's foot, 58 / 793, from the tick after the step's, and walks on from
  there (the life jacket 164 ticks away for the lap's 120).
- A rush is its trick's own steps (211's sweets, 0x10030dc2): the gait set
  to the run, the GoTo to the wc, its action, a GoTo element out to the wc's
  `beat` hotspot and the `fear` pose; then the hurt step's icon and its
  latch, the co-actor's fight, the SHOUT, the camera's element — a tick —
  and the repair's step: its icon and GoTo the tick after the SHOUT's end
  (the shout2 over in 3452, ICON toilet in 3453).

**What follows in the port.** The stay lasts to the walk's first move: of
a walking step's two own ticks one is its sequence's start, the other —
between its ICON and the first move — ends the stay before the walk, and a
passing step with no part of its own the same (209's shoe mat: the put 34
ticks to the curtain's null icon, the take 36 to the coals' first move;
205's sand lion 90 with the kid's rebuild step). The next station's icon
is up a tick before the first move (`Routine._use`: the stay's last tick;
a stay timed per clip stands that tick out, `_pc_step_tick`; a tricked
flow's end the same, `step_s2`), a route's leave or an icon-setting passing
step before it (PCIconLead). A stand's timers count whole frames after the
frame that armed them (`_pc_arm_frame`): every offset is whole ticks. The
level starts in frame 10 with an empty bubble until tick 2
(`_pc_start_s2`). A floor stretch between two points of one PC x costs no
frame (`Pawn._pc_no_move`), a station's climb lasts its ticks in frames.
A tricked flow's repair step sets its icon when it runs, after the SHOUT's
step's own last elements (PCFixIconAt); a step two stations share gives the
second its own share after the first's stand (PCPair `tricked`, `credit`:
203's toilet); a flow opened by another station's part leaves that part's
tick to it (209's shoe take after the curtain's leave).

The walk check runs once a tick of a floor piece's own clock
(`Pawn._pc_walk_check` over `pcprofile.s2_walk_next`, `s2_walk_check` and
`s2_walk_ticks`, the three functions above ported — their ticks are the
traces': 211's 43 -> 53, 30 -> 31 and 46 -> 47, 212's + 10 a pass of the
Mother's statue): a walking actor ahead stands the piece a tick, a standing
one the detour's extra ticks (`pc_wait`). The run a walk leaves its station
by — down or up to the floor line, stood out or paced by the mobile scene —
is checked the same way on its own ticks (`Pawn._pc_run_check`, the run's
clock held through a wait): 211's neighbour comes down from the repaired
sign round Olga at the kid's, a tick. A repair whose GoTo walks him to the
repaired object has that walk on its clock (PCFixSeconds), and the check's
ticks for it are added as the repair starts (`World._pc_fix_walk_detour`:
211's sign, 31 moves for the path's 30). An actor is placed by
`Pawn._pc_place`: the PC x of his mark, hotspot or floor point, or the
place a flow's own steps left him at (`_PCStartPoint` with an approach:
the rush's end, PCToiletPlace); nobody
while paused, hidden, on an unmarked walk or at a station whose PC action
plays him `inv` (PCApproach `inv`, `pc_walks_s2.inv_objects`). The door
pair's hand-over is `Pawn._pc_lets_go`, the waiter's claim tried on his own
whole ticks; a straight pass carries the PC's split (`pc_pass_piece`); a
back door's climb is paced over its frames less one and the descent over
its frames (`_pc_back_door_pace`), a zero-px walk to it starts the climb in
its frame (`_pc_no_move_door`). The scene's pause is order-aware
(`World._pc_scene_early`, `_pc_scene_release`) and its rise the flag's tick
less the arrival's plus one everywhere (PCScene); a scene that starts in
the station before (PCScenePre, `World.pc_scene_pre`) is decided as it
would rise and handed on by a tricked first station (`_pc_scene_hand_on`).
No icon lead and no stand under the next icon where the next station is on
the same hotspot (`Routine._pc_next_here`). A clip's seconds in a tricked
visit are its own where the list differs (PCClipSecondsTricked: 207's pool
leave, an element of the tricked list, a tick less than the route's leave
after the bar step).

The check reads the others in the tick's order (213). The room's actors
take their turns of a tick in level.xml's order (`Pawn.pc_order`), so one
that stands before the walker there has made its move of the tick when his
check runs: he reads its next place (`Pawn._pc_place_ahead`;
`_pc_walk_peek` where its turn of the port's frame is still to come — the
port ticks the pawns, the routines and Woody in its own order). The
neighbour behind Olga along the floor at the bull is stood three ticks, to
her move of 1229, where her places before her move gave four. A walker
stood behind a walking actor has lost its moving flag: its next step is a
start again, the gait's `start` px longer (`fl['stood']`,
`Pawn._pc_floor_resume`). The run to a station's hotspot, where the mobile
scene has no climb for it, is the movement itself — a place a tick, the
check on each, the waypoints laid again by the planner after a detour
(`Pawn._pc_arrive_begin`, `_pc_arrive_check`): Woody at 1293 / 750 under
213's plant stands in the neighbour's way down to 1293 / 770, and aside,
back up to the floor line, along and down again is 36 ticks a round —
five rounds, the arrival in 3777, 376 ticks from the icon for a lap's 196.
A behaviour that runs a walking step again builds its GoTo again
(`Pawn._pc_regoto`): the movement laid anew from where he is costs a tick
before the door's `neighbor` hotspot and two for each step he is past it;
posted before the step has run, it runs the step twice
(`Item.pc_regoto_pending`, a tick).

A station the mobile takes out of the routine once its trick has played
stays a passing step where the PC's script keeps it (PCPassAfter,
`lap_model_s2.code_passes`): the action after it carries the pass
(`World._pc_pass_mark`), stood out a tick under that action's icon before
its walk (`Routine._pc_pass_hold`), the pass's own icon — where its step
sets one — the tick before; the pass starts with the lap after the trick's
own flow, which names its next step itself (the mark is set where the
mobile drops the action: a behaviour's own cut, or the stop of a trick
that destroys its item — 211's boat gone, `Routine._action_stopped`: the
rod's stay ends on ICON boat until then, a tick later on ICON lifevest
after; 213's sunk picnic boat, cut from his routine and from Olga's by
Item.FixBoatBehavior — ICON picnic in 5763 and pinata in 5764, and her
own step for it a tick before her GoTo to the bull, her wait's clip going
on over it). A catcher's flag 4 that a step
clears as the hideout's `enter` ends is cleared on that tick, not with the
mobile clip that starts about then (PCHideout `clear_after`), and read by
another actor's poll order-aware (`World._pc_flag4_seen_clear`,
`_pc_inside_awake`: 214's pistol). A station's other arms come from the
same steps run in the state the tricks leave: its own trick played
(PCUseSecondsFired: 214's closed hatch, 41 ticks' `use`), another item's
(PCWhenFired: the shower with Olga in it, `lookaround` and the guarded
shower's `use`, 158 ticks), its second trick (PCSecondTricked: the shards
through the closed hatch). The co-actor's run from a station lasts her
moves and two ticks (PCHitRun, `lap_model_s2.HIT_AT`), and after a hit
whose interrupted action the trick has cut from her list she goes on to the
next (`Routine._urgent_finished`: Olga from the fight to the shower, her
first move the tick after its end). A walk from the floor point the last
one ended on is placed like one from a station (`Pawn._pc_departure_step`
over `_pc_at`): Woody's run to a door and his pass are the original's
ticks, and an actor waiting for the pair behind him waits as long (214:
the neighbour 13 ticks at the hatchway). A co-actor's timed run ends on its
tick whatever frames the step machine loses on the mobile path
(`Routine.run_to_hit_pawn`: the fight starts by the clock, not by her
place); the linked flow's parked reaction resumes on its own record's tick
(PCExtraPaysAfterHit) and a scene may drop some ticks after the SHOUT's
end (PCScene `shout+N`).

202's lap is two actors' scripts answering each other. The mat's `leave`
carries behavior="kid_cry" for Olga: the kid cries and her `wakeup` is
built the tick after the leave is done — with the crab in the beer that
is 50 ticks before his flow ends, the SHOUT and the repair still ahead
(4026 / 4027) — where the mobile starts the cry with his next action
(ActionManager.KidActions); the clip that plays the leave posts it
(PCPostAt, `World.pc_post`). Her list is the `wakeup` and the `leave`, her
sub step the tick after it, the `take`, the switch that shows the sub in
the sea and her way back (PCClipSecondsRole from the parts); his swim
step's poll reads the sub the tick after that switch, so her use is
marked for him there, two ticks before it ends (PCPutAtRole), and three
ticks on — the dive step, the sea step, its `enter` — he goes in
(PCWaitFor `then`, the code's now: the measured swim keys are gone). A
wait counts from the mark's own frame, whichever of the two routines
ticks first. Timed per clip, a tricked visit's clips carry their icons
like the plain ones' (the season is the profile's: only Woody has
NFH2Path), a record pays on its clip's own frames (PCCreditInClip: the
crab's 21 after the wrapper's start, `wstep`), the scene starts with the
clip the tricked step's list opens with (PCSceneClip: the lie-down and
the bar are the mat step's) or, behind a held clip, as its poll passes;
the shark sea's bar clip holds its leave step too, ICON goswim as the bar
ends (PCIconClipAt), and after the crab's flow the rake's step passes
under the swim's icon before the swim step walks (PCIconLeadTricked:
ICON goswim in 4076 and 4077, the first move in 4078). The original's
Woody stands at the rake, 1315 / 617 — 13 px above the beach's floor
line — and the neighbour's climb out of the sea walks round him, a tick:
the replay's `gopc` carries that height and clicks inside the zone's box
(`tests/run_tricks.py leg_gopc`, `Pawn._pc_place`).

212's cliff plays the boat's trick with the ledge's own not laid: no
shit on the ledge and the coin's boat under it, the step swaps the water's
`use` for the boat's `crash` — the cliff's `enter` and `use`, the crash
with its record `boat` on its first tick (84 ticks after the arrival),
the water's exit, SHOUT 0 at 167 and the boat switched back to the rental
(GameLogic.dll 0x10035388). The mobile plays a linked flow only with both
tricks laid (TrickItem.cs:804-817) and the plain visit here, so under the
profile such a visit is carried by the linked flow (PCLinkedAlone,
`lap_model_s2.LINKED_ALONE`; `Routine._pc_alone_start`): the station reads
tricked for the visit, the keys are the alone arm's, the clips the plain
visit's with the linked trick's own in their places (CliffJump,
CliffBoatCrash, CliffExitWater), only the linked record pays and completes
(`World._on_trick_done`), and the reaction's end puts both back — the
ledge was never tricked, its own trick stays to be played. A flow that
another station's part opens after its first elements leaves that
station's whole stay to it, the lap's share of the step's ticks included
(the pre-ledge's 33 for the `enter`'s 25: `lap_model_s2` `own.over`).

211's laxative chain is the sweets' flow to its last step. The mobile
restarts the action the rush interrupted as the toilet ends
(ActionManager.cs:647) and holds its walk through the WaitInFear; the PC's
next step runs when the repair is done, so the start is parked for the
flow's end (`Routine._pc_fear_start`) — its icon the tick the flow ends
in, its walk from the repaired sign (PCFixDepart) the tick after. He
waits for Olga where the rush left him (PCToiletPlace: the wc's `beat`),
the repair's step shows its icon a tick into the repair (PCHurtIcon
`fix_at`: the camera's element after the SHOUT), and the rush's own record
is armed like every stand's timer, a frame after the arrival's
(`_pc_arm_frame`). A trick whose step puts him elsewhere leaves him there
for the next walk (PCFixDepart from `lap_model_s2._place_depart`: the
boat's ladder).

207's Mother is her script's lap (GameLogic.dll 0x1001447d, 0x100141e0,
0x100140af): the chair's `enter` from the tick after her arrival, the
bar's 240 and its done tick over the mobile's three sleeps, then her check
step — the chair's icon again and a tick, run again while he is in the
pool room (12 ticks on the first lap, one on the second, 58 on the third)
— and the pool's step the tick after the run that finds him gone, its icon
over the chair's `leave` (`Level207MotherBehavior`: the held sleep, the
release on her own tick, `Routine.pc_bubble_next`). His board step reads
her current object the same way round (`World._pc_inside_seen`): set by
the `enter` element the tick after her arrival, seen by his queue a tick
later — the `dive` built two ticks after she arrives. A scene deferred
behind such a poll starts in the frame the poll passes
(`Routine.pc_scene_poll_passed`), not a frame on: the Mother's pause was a
frame short and her bar a frame early. Another actor's clips take the
same ticks as his (`tools/pcref/pc_durations_others.py`): the visit's
first clip the job and the step's tick, a bar its done tick, a hideout's
leave under the next icon a tick over its job.

**Where it stands** (the neighbour's icons, the trick credits and the
scenes' pauses off their tick, of those paired — `visits.py <n> armm1
--sum`, `scenes.py <n> armm1`):

| level | icons paired | off their tick | spans off | unpaired (PC / port) | credits | off | pauses | off |
|---|---|---|---|---|---|---|---|---|
| 201 | 15 | 0 | 0 | 0 / 0 | 4 | 0 | 5 | 0 |
| 202 | 39 | 0 | 0 | 0 / 0 | 2 | 0 | 2 | 0 |
| 203 | 16 | 0 | 0 | 0 / 0 | 4 | 0 | 3 | 0 |
| 204 | 28 | 0 | 0 | 0 / 0 | 5 | 0 | 4 | 0 |
| 205 | 24 | 0 | 0 | 0 / 0 | 4 | 0 | 4 | 0 |
| 206 | 30 | 0 | 0 | 0 / 0 | 4 | 0 | 7 | 0 |
| 207 | 35 | 0 | 0 | 0 / 0 | 6 | 0 | 8 | 0 |
| 208 | 32 | 0 | 0 | 0 / 0 | 2 | 0 | 2 | 0 |
| 209 | 34 | 0 | 0 | 0 / 0 | 6 | 0 | 8 | 0 |
| 210 | 37 | 0 | 0 | 0 / 0 | 7 | 0 | 7 | 0 |
| 211 | 28 | 0 | 0 | 0 / 0 | 6 | 0 | 10 | 0 |
| 212 | 50 | 0 | 0 | 0 / 0 | 7 | 0 | 12 | 0 |
| 213 | 31 | 0 | 0 | 0 / 0 | 8 | 0 | 12 | 0 |
| 214 | 45 | 0 | 0 | 0 / 0 | 4 | 0 | 8 | 0 |

A span is an icon to the next; one span off shifts every icon after it, so
"off their tick" counts the shifted ones too (a credit is a record's first:
the original calls a paid record's credit again and adds nothing — 201's
`auweh` in the combo). All fourteen are on the original's ticks through
the whole run — every icon, arrival, first move, credit and pause of the
neighbour's — and the others' clocks with him (the Mother's bubble by
`visits.py <n> armm1 --role=Mother`; each actor's walks, the first move
and the tick after the last, by `walks.py <n> armm1 <role>` — Woody's
with them since 2026-12-26, "Woody's walks" below):

| level | the Mother's icons | off | her walks | off | Olga's walks | off | the neighbour's walks | off | Woody's walks | off |
|---|---|---|---|---|---|---|---|---|---|---|
| 201 | – | – | – | – | 3 | 0 | 17 | 0 | 21 | 0 |
| 202 | – | – | – | – | 13 | 0 | 19 | 0 | 14 | 0 |
| 203 | – | – | – | – | – | – | 15 | 0 | 10 | 0 |
| 204 | – | – | – | – | 1 | 0 | 28 | 0 | 12 | 0 |
| 205 | – | – | – | – | 11 | 0 | 34 | 0 | 12 | 0 |
| 206 | 8 | 0 | 3 | 0 | – | – | 35 | 0 | 11 | 0 |
| 207 | 50 | 0 | 20 | 0 | 5 | 0 | 28 | 0 | 17 | 0 |
| 208 | 32 | 0 | 21 | 0 | – | – | 22 | 0 | 17 | 0 |
| 209 | 28 | 0 | 19 | 0 | – | – | 25 | 0 | 12 | 0 |
| 210 | 20 | 0 | 3 | 0 | 4 | 0 | 31 | 0 | 22 | 0 |
| 211 | – | – | 20 | 0 | 16 | 0 | 26 | 0 | 16 | 0 |
| 212 | 55 | 0 | 55 | 0 | – | – | 42 | 0 | 25 | 0 |
| 213 | 15 | 0 | 15 | 0 | 11 | 0 | 29 | 0 | 25 | 0 |
| 214 | 28 | 0 | 19 | 0 | 15 | 0 | 39 | 0 | 26 | 0 |

A walk the port plays as a part of a clip pairs with nothing there (the
neighbour's runs inside a tricked flow — a rush, a repair's walk —, 213's
Olga out of the sunk boat to her fight). Woody's are cut where the
original's are: at a back door's clips (the walk up to its hotspot and
the run down from the far door are his movement's steps on either side),
at a scene's pause and at a tick the walk step's check stops him. 208's replay takes the two legs the original never played (a `use`
of the rake and of Fifi it timed out on, Woody standing at their hotspots)
as walks there (`tools/pcoracle/oracle2plan.py`), as it does a declined
leg he walked to (214's bridge, 212's throne room, 205's pond). A pick-up
the original walked him to and never made is the item's walk alone
(`visit`: 214's cloth — he stands at its height and his next walk is the
15 ticks down longer, as the original's from the hotspot), and a
combination the original then played without the item hands it to him
(`give`: the injected CombineMsg is not checked against his pockets).

205 has three runs of the original. `armm1` is the plan's own (the tube
box opened and the glasses taken in the chef's window by the fixed
runner: all four tricks in one lap, credits in 3132, 3588, 4016 and 4222)
and is the table's row. `armnoglass` (the tube laid with the glasses
still on the chef: the seeing chef's arm, the nailed skis) and `armearly`
(the tricks laid a lap early, the skis not nailed) are on their ticks but
for one event each — the neighbour meeting a *walking* Woody, below.
206 (the pillow lesson and three laps: 30 icons, the Mother's 8, 4
credits, 7 pauses) took the lesson's scripts onto the sequence's own
conventions (`TutorialPC206`: the level's first tick runs the scripts'
first steps; a job is done on the update after its last tick, its
behaviour posted and the next element started there; an instant element
— the leave of a Mother who is not in her chair, the switch after the
manipulated pillows' take, the camera's element after the first give —
takes its tick; her `order` waits for the tick his GoTo is done in; the
SHOUT is a tick and its action's job; the routines are released on the
last frame of their step's tick, the first move the next tick's; the
director reads Woody's hideout flag a tick after the pipe's `enter`; her
walk to the fight is a walk, to 50 px beside his hotspot), and after it:
a trick laid on the station he is standing at plays on his next visit
(`World._pc_mask_laid`: the flea blanket under his workout), Fifi's put
and take are topleft/fifialone's once her basket's blanket is taken
(PCWhenTaken), the harpoon is put back a tick longer in the lap its
rubber played (PCWhenTricked on itself), the dynamite's flow has the tick
its step runs again in after the walk to the reling, the dumbbell's scene
rises where the wrapper's own list starts (after Fifi's put and Olga's
`marvel`), a floor point under a door on the PC x he stands on costs no
frame before the run to that door (`Pawn._pc_no_move_run`), and the PC's
minigame is not put off by a watcher in sight (the remaster's rule —
the denture machine is played under the Mother in her chair).

201 is the tutorial, two scripts answering each other and Woody between
them: the director's 21 messages, the lesson camera's five pauses of
Woody, the neighbour's 15 icons, the four records and Woody's own 21 walks
are all on the original's ticks (`walks.py 201 armm1 Woody`; the messages
by the `msg` hook against `hud.msg`). The director and the neighbour stand
before Woody in level.xml: their steps of a tick read what the tick before
left, so `TutorialPC201` runs them on the last frame of the tick before,
after its world update, and what a step shows — a bubble, a message, the
camera's pause — is the first thing of the next frame (`_show`). A
behaviour one posts is taken by the other's waiting step the tick after
and that step's successor runs a tick on. What it took beyond that:

- the neighbour comes from level.xml's point in the room `bridge`, which
  the mobile scene has not: the walk to the hat is one movement of the
  model's ticks (PCTutorial `entry_walk`, 61), as the combo's run from the
  entry to the shout spot is (`shout_run`, 22 at the gait 2);
- a phase's camera ends with the element after its SHOUT's job (the
  lesson's own Eebbf: Woody free again in 1079, 1933 and 2617), the demo's
  with its left slip's; the step that tells the director runs a tick after
  that, between the flow and the next step's icon (the puddle's and the
  buffet's PCShoutTail for the lesson's steps);
- the damaged buffet's fight is Olga's own script: his `flirt` posts her
  `buffet_crash`, her step plays the buffet's `crash` of hers and runs her
  to the gap beside him while his own crash still plays — she is under way
  11 ticks before his stand ends (`lap_model_s2.FIGHT_OWN`: PCAffectAt,
  a negative PCHitAfter, `World._pc_hit_run_early`);
- the combo is the script's steps after the crash_long: the null icon and
  the placement at the entry, the GoTo a tick on, 22 moves, the wheeze's
  job (31) and SHOUT 2, the post and the free lap's icon — and its second
  record, `owe`, pays on its own tick (PCLinkedPaysAt for a step that is
  not the lap's, `LINKED_STEP`);
- the free lap repairs the open rail first: the step's ticks to the look's
  (PCTutorial `rail_repair`, 22: the repair's job from the tick after the
  arrival, the switch back in its done tick);
- the level ends on the last flow's scene: the freakout the SHOUT picked
  (below), `won` in its done tick, the neighbour and the Mother paused by
  the flag from there (`World._win`: no next icon).

**The level's generator.** GameLogic.dll's random(n) (fcn.10040141) is a
virtual call on the object at the level's +0x74, vtable 0x100b29f4: the
MT19937 of 1998 — 624 words filled from the seed by 69069 (fcn.100591c0),
the tempered draw (0x10059200), draw modulo n (0x10059330). The level's
constructor seeds it with the count the app made the level at
(0x10044dfa; game.exe pushes GetTickCount, 0x4032bd) and writes the seed
into the gamelog, `<level value= seed=>`. It is drawn from by the SHOUT's
builder — the freakout of three first, then the level's table — and by the
laugh picker where the level's byte +0x70 is set (fcn.1004274e; clear in
the oracle's runs). `pcprofile.S2Random` is that generator and
`World.pc_s2_random` the level's: the App seeds it from its clock, a
replay from the run's gamelog (`option seed`, written by
`tools/pcoracle/oracle2plan.py`), the harness from NFH_SEED or not at all
(the generator's own 4357). Three runs of the original end on a freakout
their eighth to tenth draw picks — 207 seeded 64104604 freakout2,
54110186 freakout1, 201 seeded 241525063 freakout3 (65 ticks: the last
pause 3030-3196) — and the generator gives all three.

**Woody's own ticks** (201's run; Season 2's handler steps
fcn.1000b790 / fcn.1000c18a / fcn.100043f9): his `start` is done in tick
13 and a walk told before moves first in 14; a pick-up is the `open`
built the tick after his last move, the `take` three ticks on and two
ticks' tail before a walk told meanwhile may move; a trick's action is
built the tick after the last move with a first run. The mini-game is
made in that tick too — a tick after the arrival, which is when the
director's poll of it passes — its count is full 68 ticks after its
fourth update for the toolbox's 270 at the best rate, the job ends the
tick after, and the handler goes on with the opened twin's `open` and
`take` where he stands (PCWoodySeconds `use` for a mini-game's container,
`tools/pcref/pc_woody.py`; the remaster's follow-up click and its walk are
not the PC's). A hotspot off the floor line where the mobile scene has no
climb is stood out for the run's ticks (the buffet's, 15 px: three). His
room is none from the pass's first move, not from the frame its step
becomes the current one.

210 (three plain laps, then the drained pool under the basket, the
turban, the bat on the elephant and the hedgehog chair with the damaged
pole: 37 icons, 7 credits, 7 pauses) is the Mother's clock as much as
his. Her script (0x10018983) sleeps a bar of 240 in her chair — 241 ticks,
none of them while a scene has her paused — and checks him in the bar's
done tick: his current object the *guarded* deck chair's
(0x10018a17-0x10018a45) and his flag 4 clear — she calls him at once, or
in the tick his `wakeup` is done (`leave` 17 and `callneighbor` 21, the
post 39 ticks on, his icon the tick after, his own `leave` 18 and the run);
else she looks about for the 180-tick bar, sleeps again and checks 423
ticks later. The hedgehog chair he enters and leaves in its flow is
another object, his SHOUT and repair are outside it:
`MotherWakeSleepBehavior._pc_in_chair` is his plain use alone (her bar
done in 5845 on the original with his repair under way: the next call in
6268). What else it took:

- the call and the chair by their steps: ChairLeave is the step's tick,
  the `leave` and two more (the re-run and the GO step), ChairWakeup the
  job and its step, her look loop the bar's 182, his stand before her
  `order` the job of 18 over the mobile's three clips; a clip the
  sequence skips costs no frame (`AnimPlayer` — the skipped clip's update
  falls through to the next one's);
- the basket over the drained pool (Fifi's bone on the board): the
  linked flow's three records on their ticks (`_s2_credit` part `pool` for
  the last, `fall_empty`, where the mobile pays its extra coin with the
  ladder's arm), no hold before the restart the flow goes on with at the
  station itself, and that restart — the walk back, `take_bone` and the
  take — is the prime leg's tricked part (PCPrimeSecondsTricked under
  PCWhenPrimed, `Routine._pc_redo`) with the turban's icon in its last
  tick;
- the bat on the elephant: Fifi's own step (0x10018239) runs in the tick
  his `put1` is done, and walks her first — his step has put her on his
  own `fifi_1` hotspot (0x1001a163-0x1001a1ab; objects.xml: 60/0 off his
  stand), 60 px from the elephant's `fifi` point: ten ticks and the
  step's re-run before the attack (its record 32 ticks after his arrival,
  not 21) and the `fall` whose end posts the Mother her `crash` (122: she
  leaves her chair 11 ticks after his m_hurt_n, not with it). After his
  SHOUT the lap's take step (0x10019ddb) finds Fifi fallen and plays her
  `take1` alone under ICON fifi — 16 ticks from that icon to the first
  move (PCIconLeadTricked, the mobile's FifiTakeRight over the take's
  twelve: PCIconLeadClip);
- her way back from the fight is a departure of the PC's as from a
  station — her step runs in the fight's done tick, a tick's stand, the
  walk from his place less the gap through the PC's rooms (142 ticks to
  her chair: `Routine._urgent_finished`, every Season 2 fight now, the
  interrupted action kept);
- the hedgehog chair keeps the deck chair step's icon through its enter,
  `electrify`, leave, SHOUT and repair (`lap_model_s2.tricked_part_icons`:
  the null icon is the chair step's own, 5859 on the original, not the
  arrival's 5742), and its leave clip has the wrapper's end tick before
  the SHOUT.

213 (three plain laps, then the cement tub, the bull behind the wall, the
plant and the tortilla — both compound — the termites in the picnic boat
and the wasps in the pinata: 31 icons, 8 credits, 12 pauses) is his script
and Olga's answering each other on every lap:

- Olga stands at level.xml's point (1106 / 1079) until the first `boat`:
  her script starts on that latch, no GoTo before it (PCWaitForRole
  `inplace`). His tortilla step posts it (0x100386bf: 434 on the
  original), her first move is three ticks on (437; `tick`: what follows
  a held clip starts `then` after the mark), her `enter` at the boat is
  built the tick after her arrival (492) and `boat` goes back to him 23
  ticks in (515: PCPostAtRole, `pc_durations_others.py` POSTS_ROLE);
- that post finds his picnic step walking and runs it again, ICON picnic
  and the GoTo a second time (516) — a tick on the first lap, six on the
  second with him three steps past the door's hotspot, and on the third,
  posted in 4035 before his step in 4050, the step twice (the first move
  in 4052);
- his `leave` (806) cuts her wait in the boat: her own `leave` from 808,
  her first move in 833. His arrival at the bull's controls posts her
  `bull` a tick in (PCBehaviourAt), her ride's 84 ticks start the tick
  after the offer and their end posts him `leave` (1206): his wait passes
  in 1207, ICON washingtub in 1208, the first move in 1209;
- once the bull has thrown him the wall's step finds the class's byte
  +0x28 set and plays `look`, 50 ticks, on the visits after
  (`lap_model_s2.FIRED_ARMS`, the bytes the trick leaves);
- the termites sink the boat under both: he is put out at 1175 / 1072,
  she comes out at 996 / 1136 and runs to the fight's place — his x less
  the gap, her x being the smaller as its GoTo is built (0x1000e6fe:
  `Pawn._pc_hit_from`, her station's PC x; the mobile scene has her on
  his right, which stood her at 1225: 13 ticks more on her way to the
  bull and eight of his behind her at the door);
- the walk check's order and the run to the plant's hotspot, above.

**The others' clocks** — the Mother's and Olga's stays, waits and fights
on the same queue's rules:

- A stay's clips by their steps: the first after a walk is its job and the
  step's tick (`open`: 208's dressing room, the arrival in 599, the
  `enter` built in 600, the null icon in 610), a bar its count and its
  done tick, a hideout's leave the job and the tick of the step whose GoTo
  plays it (`route`: ICON fifi in 971, her first move in 982). A bar that
  stands for several plays of one mobile clip is carried whole
  (PCClipTotalRole, each play its share in `Routine._pc_clip_use`): a
  share within a frame of a tick is read as the tick by the overlay's
  snap, and the dressing room's 361 over thirty MotherRoomIdle came out
  as 360.
- Another role's next icon is up in her stay's last tick, as his
  (`Routine._use`: `pc_icon_at`, ended only in the sequence's last clip
  and not under a behaviour's hold): 208's Mother at Fifi — the arrival
  in 526, ICON dressingroom in 527, the first move in 528.
- 210's Mother checks him in her bar's done tick, and the pass — there
  where he is awake already, else in the tick his `wakeup` is done — sets
  ICON neighbor; the list it builds, the chair's `leave` and
  `callneighbor`, runs from the tick after (272 and 273, 1568 and 1569:
  `MotherWakeSleepBehavior.update`, the frames to the next tick's first;
  the behaviour counts the flags itself, the frame's own count coming
  after it). Her `order` is built in the tick of his last move to her
  chair: a held clip that waits for an arrival with nothing to stand out
  after it is released in the frame the mark is found
  (`Routine._pc_wait_tick`).
- A wait on a behaviour of his (PCWaitForRole): `tick` — what follows the
  held clip starts `then` after the mark; `now` — her handler pushes its
  list as the behaviour is posted, the list starts in the mark's frame
  (211's toilet on `bonbons`: the `leave` from 62, her first move in 90);
  `plain` — the tricked use posts another behaviour and does not release
  her (the laxative dish posts no `bonbons`; rod_manip posts `rodhook`:
  she stays at the kid's and answers it with the station's tricked clip,
  once); `alt` — a behaviour of another of his actions answered from where
  she waits, the routine's stations between left out (`goup` at the
  kid's: to the toilet, 4378 and 4380); `then_tricked` — a manipulated
  action posts as its job ends, a tick before the plain use's mark (1908
  and 1910).
- A fight (fcn.1000eb19). Her step sets its icon as it takes the
  behaviour, her hideout's leave and the GoTo still before her
  (PCHitIconLead: 210's Mother, ICON m_hurt_n in 5275, her first move in
  5293). In his room the GoTo is the one to the place beside him
  (fcn.1000e601's second arm): its movement is pushed without a first run
  — her first move a tick after the leave's done tick, or after the
  step's — and the fight is built the tick after her last move; from
  another room the GoTo is to his room first and the step runs again
  there, the tick between the two movements the run's
  (`lap_model_s2._hit_run`: PCHitAfter, PCHitRun). The run's last tick is
  stood beside him (`Routine.run_to_hit_pawn`); where the mobile scene has
  her there already the run is its ticks in place (`_pc_run_inplace`, the
  recorder's `pc_run`). Her own action before the run plays where she
  waits (PCHitMad: 211's `mad` in the wc) from the tick his action posts
  it — the wc's `puke`, 42 ticks into it (PCToiletPostAt: the post and the
  `mad` built in 3316, seven ticks before his flow hands her the fight) —,
  and the hit's sequence is the fight alone. Her hideout's `leave` is
  built the tick after her icon and lasts the rest of its lead where the
  clip is her own (PCHitLeaveClip: 210's Mother up from her chair,
  5276-5292). After it she walks back from the fight's place in the PC's time
  where the scene has her in reach of her station already
  (`Routine._pc_walks_in_place`: 207's Olga to her mat round the
  neighbour, 58 moves 3744-3801), and where the fight answered the tricked
  use she was waiting for the plain one's behaviour of, her script goes
  on to its next step (`_pc_hit_answers`: 211's Olga from the fight to the
  kid's, not back into the toilet).
- The walk check sees an actor on a pass's `in` run down or up that run,
  not on the floor point the scene stands it out on
  (`Pawn._pc_in_run_place`: 213's Mother down the stairs at 1030 — the
  neighbour along that floor loses no tick, where her stand there cost
  him 18); the neighbour at a station whose action shows him by the
  object in his own `fear`, `shout` and stand through the reaction
  (`Pawn._pc_reacting`: `inv` again only under the co-actor's fight); and
  an earlier actor's run off a station as stopped in the tick where its
  own check stops it (`_pc_run_peek`: 211's Olga held eight ticks on her
  way down from the wc, the neighbour under her walking on).
- Frames. A run stood out before a pass counts the frame its step became
  the current one in only where that frame was an earlier one — a walk the
  routine started —, carried over steps with no move
  (`Pawn._pc_snap_credit`: 213's Mother off the back door's stairs onto
  the next pair's, a frame short a lap). A door pass's strips stand with a
  paused actor and take the release's frame with her (`World._pc_freeze`:
  19 ticks of 213's back door ran through a scene). A run to a hotspot
  stood out ends on a tick's first frame.
- Starts. An actor level.xml stands on its first station's hotspot starts
  the stay in its GoTo's own tick, no walk (`Routine._pc_starts_on_station`:
  211's Mother in her chair, the `enter` in 2 and the null icon in 12).
  206's lesson walks set off with the tick after their step's
  (`TutorialPC206._goto`: the Mother's 2-18, the neighbour's 107-125).
  205's Olga goes on from the table by her own list on `sun` — a wait of
  30, the table's `leave`, the mat step's GoTo (PCMutexAfter:
  `Routine._abort_parked_mutex`; 199 and 236) — and from the mat by the
  `wakeup` and the `leave` her `pingpong` handler builds the tick after
  the post (PCBehaviourAt, the mat's PCItemClipSeconds: 27, 28 and 75).

What 205 took: the put's next icon in its last tick (a Season 2 prime leg
is a stay of the script's as any other, where its next step walks under an
icon of its own — 209's shoes and the Taj's curtain have none), the
nailed skis' return (above), the kid's rebuild step after the sand lion's
repair (the lap's passing steps follow a tricked flow as the plain one:
PCShoutTail a tick — the repair done in 2696, ICON pingpong in 2697) and
the seeing chef's arm.

**Woody's walks** (2026-12-26) — his 240 walks of the fourteen runs start
and end on the original's ticks, the walk up to a back door and the run
down behind it with them (`walks.py <n> armm1 Woody`; the table above).
His walks are the same movement as the others' (fcn.10009889 a tick, one
axis a step, fcn.10009177's waypoints); what the port's own frames and
the mobile scene had put between:

- **His tick.** Woody's walks set off in the last frame of a tick and
  his tick is the five frames from the next one's first; the others'
  starts a frame on. His poll of a held door pair reads the holder's
  movement that frame ahead (`Pawn._pc_lets_go`: 203's neighbour through
  the wall's stairs, his last step in 1311 and Woody, listed before him,
  down from the door in 1312), and his walk step's check asks an actor
  listed before him for its move of the tick to come
  (`Pawn._pc_place_ahead`'s `lead`, with the peeks of that actor's own
  check — `_pc_walk_peek`, `_pc_run_peek`, `_pc_arrive_peek`: 208's
  Mother ahead of him along the altar's floor, 990 after her move as he
  steps to 1044 in 4937; 213's neighbour on his way round him). A hideout's
  `leave` ends on its last tick's last frame (212's statue: built in 3358,
  the first move in 3368).
- **A frame counted once.** A stretch or a door's run stood out on a step
  whose own run before it (`pc_prehold`) ended in that frame has no frame
  behind it (`pc_pre_end`: 203's oil can, the stairs' run from 801; 214's
  pillar over its stairs, from 8694).
- **The mover's flag.** 0x80000 comes up with a movement's first step
  (0x1000991b) and goes down on a stopped one: a walk set off and not yet
  moved is a standing actor to those before it in the tick (`_pc_fresh`),
  and a stopped step stays one through its retry (`pc_stop`, the
  recorder's key in Woody's row). 213: the neighbour, on his round about
  Woody at the carnivore, walks round him as Woody's first step is tried
  and stopped five ticks running (3729-3733).
- **Places on a run.** An actor on its way up to a station or down from a
  back door is where its run's ticks have brought it, not at the end
  (`_pc_station_gone`, `_pc_descent_gone`): 208's Mother up to her
  dressing room stands Woody behind her through 4946, 212's neighbour
  down from the back door stands him under it in 3377 and 3378 — a back
  door's walk up is checked a tick as the floor is (`_pc_climb_check`).
- **No move.** A click on the object he stands at, or on another whose
  `woody` hotspot is the same point, walks nowhere and he is put on its
  use spot (205's glasses; 207's tap and diving board, 650 / 240 both); a
  station on the floor line ends with the last step along (207's
  barbecue); a pass's run down that ends on the target lasts its own
  steps (206's dumbbell: nine moves, the action the tick after).
- **Straight on.** On the target's x the movement goes straight to its
  height: from a station to the back door over it (213's flowers, five
  moves for the scene's nine down and fourteen up; 214's captain's door,
  four) and to an object over the one he stands at (210's octopus over
  the pool valve, five) — stood out where he stands. The same x counts
  inside one room only (212's resin and the crowbar behind the back door
  share 1186).
- **Back doors.** The walk up is paced to Woody's own use window
  (`_use_thr`: 213's, ten moves for 6.6), the tick the pass waits after
  the far door's `leave` goes with that strip and the run down lasts its
  own steps (211's cabin: `enter` 275, `leave` 288, the first step down in
  302), and where the scene comes out on the floor the run is stood out
  (214's bridge).
- **A click on a run.** A click made on a pass's run down lets the pass
  end — its last step unshared — and the new movement leaves the far
  door's `<actor>_out` x the tick after (214: the run's nine moves in
  6047-6055, the first step along in 6056).
- **Where he stands.** His PC place is the object's hotspot his input
  went to: the mini-game's object of a search item the game opens (205's
  duck cage at 556 / 277, the container's `open` and `take` played there;
  206's denture machine, 208's rat), Elvis for 204's rice bowl, the open
  hatch until the neighbour's first fix shuts it (214: `first`,
  `pc_ap_first`), level.xml's 1177 / 741 at 206's start; his stand after
  an action is its `actornextanim` (`ms`: 214's grog leaves him in ms1 and
  the next walk right takes 25 px with its first step), after a walk the
  way of its last step along (212: ms1 off the stairs, Stand_Down in the
  scene).

The straight run to 212's back door brings him into the throne's room
1.1 s sooner than the floor's way did: the two plans of 212 wait for the
Mother's step off the floor (`whenanim Mother Walk_Down`) where they
waited for her first step along.

**The run up to a station under the scene's climb.** Where the scene
climbs to a station the PC's movement runs under the climb tick for tick
(`pc_arr`, `Pawn._pc_item_climb_check` — the stood-out run's machinery,
`_pc_arrive_check`): a walking actor in the box ahead costs it a tick, a
standing one is walked round, and the climb stands while the movement is
stopped or off the run's column and makes what is left of it in the
ticks left once it is back. 205's two other runs of the original are on
their ticks whole with it: `armnoglass` — the neighbour up to the chef's
270 / 246 with Woody on his way down from the counter beside it: four
moves up to 278, aside to 300 / 278, up to 275, three ticks stood there
for Woody's walk under him, back to 270 and up, the arrival in 2155 for
the path's 2144 (25 icons, 35 walks of his, 11 of Olga's, 13 of Woody's
— whose five stopped ticks there, 2131-2135, are the neighbour's climb in
his way) — and `armearly` (24 icons, 34 + 11 + 12 walks). Olga's mat
there: the loop under her ends as her script answers his `talk`'s post,
five ticks into his stay, and no sooner (`Routine._infinite_flags_on_start`)
— the mobile's flag ends it with the round under way, and on his fourth
lap of `armnoglass` a round ran out between his arrival and the post
(4280 for 4282): her `wakeup` came two ticks early and the cut, left
over, passed her next stay on the mat at once.

**209's cow crap** is the object of the cow's `crap` action, which the
behaviour of Woody's `gras` posts — `inv` through the action's job, shown
as it ends (objects.xml: objnextanim `ms`): `gras` 16 ticks, the tick the
post is taken in, `crap` 45 (PCShowAfter 5.17 s from his use's start,
`pc_durations_s2.py SHOW_AFTER`; the run of the original: `gras` built in
371, `crap` in 388, the object on from 433). The mobile primes the cow as
his use starts and turns the collider on at frame 27 of her clip
(Level208Behaviors.cs:121-126): 421.4 on that clock, 11.6 ticks sooner;
the plan takes it as before. The run's own `take` was sent in 400 and
played by the original's message with the object still out of sight — the
replay walks him there at once and takes at his arrival (`leg_take`).

**The walks inside a tricked flow.** A tricked flow's own steps walk him
on the original where the mobile plays its clips in one place and puts
him on the next: these are walks of the port's now (`World._pc_flow_walk`:
his movement, which a flow that waited in fear holds, is the flow's for
the walk; the mobile's walk-by notice stays off it — its flow has no walk
to run it in).

- The repair's walk (`_pc_fix_walk_plan`, `_pc_fix_walk_go`). A step's
  GoTo: the repair's step runs the tick after the SHOUT's end, sets its
  icon, and its movement steps the tick after (PCFixIconAt + a tick) —
  203's generator 1533-1564 (`repair` built in 1565, the next step in
  1587), 207's spring 2890-2937 (2938, 2961), 211's sign 3454-3484 round
  Olga at the kid's (3485, 3512), 212's bench 10217-10270 (10271, 10294).
  A GoTo element of the reaction's own list (PCFixWalk, from where the
  flow's `leave` put him: `lap_model_s2._goel_walk`) steps in the tick it
  is pushed in — 210's hedgehog chair: the SHOUT's clip to 5828, back to
  the chair from 162 / 585 in 5829-5843, the repair's uselow from 5845,
  the chair's `enter` built in 5859; 208's tap the same way, in no run.
  The walk goes to the scene's item on that place and ends at its use
  location as a visit's does: the mobile's FixItemTrick (203's
  generator, 211's sign — the neighbour has no station there: the
  repair's place, PCFixDepart, is his hotspot at it) or the tricked item
  itself where the repair is at its own hotspot (207, 210, 212) — the
  room's linear map of the PC x is 0.78 u off the generator and 0.44 off
  the board. Off the station the mobile's stand shifts are not his
  (`Pawn._pc_fix_away`: the exit deltas of `_stop_side_effects` and
  CheckFinalPosition at the next action's start — 203's microphone 0.4 u
  left), and the bubble of a fight's repair step is up from its first
  run, over the walk too (`pc_think_icon`: 211's toilet in 3453).
- The way back to the station after a SHOUT (PCShoutTailWalk on the
  item's arm, `_pc_tail_walk_go`; `lap_model_s2.primed_flows`). 210's
  basket over the drained pool: the SHOUT's end in 4586, ICON fifi in
  4587, 46 moves from the pool's 432 / 286 to the bone's 647 / 240 in
  4588-4633, `take_bone` in 4634 — the tail's 48 ticks less the
  movement's stood before it, the rest walked; the mobile's clips shift
  him there and back.
- A detour on such a walk is the walk's own ticks, as on any (the
  earlier accounting added the model's detour to the clips,
  `_pc_fix_walk_detour`: left for a repair with no walk plan). The run
  that ends a walk at a station's hotspot leaves out the actors its
  floor stretch has walked round (`pc_arr` `passed`, `_pc_arrive_begin`):
  on the original the detour is the movement's one way there — 211's
  neighbour off the floor line at 423 and up to the sign's 410 / 344 at
  352, 31 moves for the path's 30 —, where the stood-out run after the
  stood-out detour walked round her a second time, three ticks.
- A walk a flow starts shows in the pawn's own state from its first
  frame, the second of the tick it moves in (`tools/pcoracle/tick/walks.py`
  takes it for the tick's; the routine's `moving` of a visit's walk shows
  from the first).

**The branches no run had played.** A handful of the profile's flows had
never run on the original: the oracle's runner could not make them (it
answered "no" for every trigger of the level, the tap's among them; it
sent a `singleuse` object's bare click as a use, which only walks him
there; it knew nothing of 208's rake-and-Fifi pair — `tools/pcoracle/
README.md`). With the runner mended they were probed — 202 `armfull` (the
rake laid and weeded), 205's seeing chef (`armnoglass`), 207 `armtowel`
and `armtowel2` (the hedgehog towel alone; the dive onto the Mother's
chair), 208 `armfull` (the electrified tap) and `armfull2` (the rake with
Fifi gone: all seven tricks), 214 `armwheel` (the loaded pistol, the wheel
and the grog declined) — and the replays of 202, 205, 208 `armfull` and
214 are on their ticks for every role with what follows; the fourteen
plan runs stay on theirs.

- **An input during Woody's action** (Season 2). GameLogic.dll's message
  handlers (UseObjectMsg 0x100469c3, GoToPosMsg 0x10046adc, CombineMsg
  0x10046bff) offer the new job to his queue (fcn.1004abcf): each job is
  asked from the top (its +0x14: 1 passes it on) down to the one that
  takes it, and the jobs above that one are aborted (+0xc) when every one
  of them is interruptible (the job's byte +4) — one that is not leaves
  the message pending at the level's +0x60, delivered again every tick
  (0x100443ea). His trick's action is interruptible, his pick-up is not:
  214's swiffer on the glass (usemid) from 8270, a UseObjectMsg in 8275,
  ms0 in 8276's record and the move in 8277's — six records of the
  action's twelve, no trick, the item kept; 206's uselow cut in its tenth;
  201's take0, told to walk in its seventh, played its seventeen out and
  the walk came after (the kept click, as before). `World.pc_cut_action`
  from `Viewer.handle_click`: a click that is a message there — an object,
  a door, a room's floor — while `Pawn._pc_action` is under way; the
  remaster keeps the click for the action's end. Season 1's game.exe
  queues the click behind the action's job (unchanged).
- **His `decline`** (Season 2: generic objects.xml, time auto, the next
  animation ms2; anims.xml 14 frames): fifteen records from the update
  after the one the action is built in, ms2 after it whatever he stood in
  (208: built in 1925, 1927-1941, ms2 from 1942) — so the walk after it
  takes no `start` px (214: off the grog's 975 to the wheel, 992 in the
  first tick where the stand of his walk there, ms1, had made it 1000:
  six moves, not five) — and an input cuts it as it does an action (202:
  in its seventh record, 5189). `pcprofile.S2_DECLINE_TICKS`,
  `World._woody_cant_use`; a replay plays the original's declines (the
  harness's `decline` leg) — the declined input itself is not given to the
  port, his walk to the object is.
- **A back door's walk up where the scene has no climb.** 214's bridge
  door from the bridge: Woody stands inside its use window on the floor,
  the PC walks five ticks up from 800 / 200 to 170 (12027-12031) before
  the door's `disappear` — stood out there (`Pawn._pc_climb_stand`); the
  pass was five ticks early.
- **A nearobj trigger on the PC's ticks** (208's tap; trigger.xml,
  fcn.1003f573 at 0x1003f77f-0x1003f7d3): the object's room, the actor on
  its floor line and less than 15 px across from the object's hotspot of
  his name (`Item.pc_near_x`, PCNearX: 179) — his place the walk step's,
  a tick's move at its last frame (`Pawn._pc_place`). The neighbour comes
  along the altar's floor from the elephant door at 8 px a tick: 196 in
  the record of 3979, 188 in 3980's, the trigger in the update of that
  move and the walk cut on 188. The flow from there: the shock's clip in
  3983-3997, the record in 3987, shout2_light built in 3996 (3998-4024),
  ms2 in 4025 — the list's SET between the SHOUT and its GoTo element, a
  tick (`lap_model_s2._goel_walk`'s lead) —, 28 moves to the plain tap's
  249 / 416 (4025-4052), the repair's uselow in 4054-4067, the step he
  was in run anew in 4068 (ICON stealmoney again) and the first move on
  to the statue in 4069. The handler's step sets no icon: the bubble of
  the step it ran in place of stays up through the flow
  (`Routine.pc_walkby_icon`, Season 2 too). Until this run the tap fired
  by the scene's distance a frame at a time, 1.4 ticks early —
  `Routine._pc_nearobj` asked the pawn's NFH2Path, which only Woody
  carries, and `pcprofile.S2_NEAROBJ_ITEMS` was never read.
- **202's rake, laid and weeded.** With the rake laid the rake's step is
  the one that walks: the mat's repair done in 4076, ICON goswim there
  and the first move to the rake in 4077 (no passing step: the two ticks
  of PCIconLeadTricked are the unlaid rake's), there in 4111; `crash`,
  SHOUT 0 and the repair (the record in 4118, shout2 4140-4166, uselow
  4168-4187); the rake switched back, its step runs again and passes —
  ICON goswim in 4188 by the rake's step and in 4189 by the swim's, the
  first move in 4190 (PCIconLeadTricked on the rake too:
  `lap_model_s2.scene_step_leads`) —, 16 px in that tick: the repair
  leaves him in ms1, facing his way (PCStandTricked, `Item.
  pc_stand_tricked`; `lap_model_s2.scene_step_stands`). At the sea the
  sub has long been in it: the step's run in his arrival's tick (4210) is
  the GoTo's, the poll passes the tick after — the dive's actions in 4211,
  the sea's `enter` in 4213 (`Routine._pc_wait_tick`: the wait counted
  from his arrival, where a tick was credited).
- **205's seeing chef** (the tube laid with the glasses in place: the
  step's other arm, `take_tyre`, the tube's hide, `cut_eel`, `eat_eel`).
  Its list is wrapped as the trick's is: the camera from the list's first
  element to the wrapper's end, Woody paused from 3550 to 3658 for the
  chef reached in 3548 and the next step's icon in 3659
  (PCTrickNeedsTaken's PCScene, `lap_model_s2.code_stays_kept`); the port
  had no scene there.
- **207's hedgehog towel alone** (no castle laid): the fix starts the
  action again (RestartCurrentActionAfterTricked) and the step runs again
  in the tick its repair is done — 4189, the mat's `enter` built in 4190,
  ICON mat throughout: no next station's icon for a tick
  (`World.play_angry`'s `step_s2`).
- **The walk step's check, three more places.** An actor who leaves the
  object's own animation with his walk is still found in it by one whose
  queue runs before his in the tick (`Pawn._pc_inv_out`: 207's Mother out
  of her deck chair and Woody's walk past it — she waits four ticks,
  3021-3024, where both had walked round each other). A stairs pass's run
  from the far door's `<actor>_out` to the floor line is placed for the
  others' checks and not checked itself (`pc_run0_direct`: the Mother's
  first step off the pool ladder held nine ticks, 4445-4453, by the
  neighbour on it). A back door's run down to a station at `_out`'s x on
  the floor line lasts its own steps, none shared with a next movement's
  first (`_pc_back_door_pace` `still`: 214's bridge, ten moves to the
  wheel's 800 / 200 in 11544-11553).
- **A scene's start that waits for Woody's mini-game** is done the frame
  after the game's action ends, not with the game's own end (208
  `armtap`, the rat's game met by the platform's scene: its two records
  in 2162 and 2180, 36 ticks behind the runs where the two do not meet;
  the hold let go 1.8 ticks early before).

With them the fourteen runs' walks pair but for seven: 206's dynamite
(three visits: 2336, 3912, 5328 — below), the `beat` exits (a GoTo
element in depth alone, the scene's x kept: 211's neighbour out of the
women's wc, 495 / 349 to 399 in 3316-3321; 213's out of the water, 1175 /
1102 to 1072 in 4389-4398) and 213's Olga's run from her boat to the
fight (4413-4466), whose mobile scene has her beside him in the boat.

Open, with numbers:

- 206's dynamite: the take at the bag (1164 / 378, 18 ticks), twelve
  moves to the rail's 1250 / 380 and the rest there (`lookaround`, the
  rail's `explode`) — three times in the run, 2336-2347, 3912-3923,
  5328-5339. The mobile plays the visit as one clip where he took it
  (DynBoom, 26 frames; the plain visit's the same way): the 86 px are not
  walked, his next walk leaves the rail's place (PCApproach `tx`). To
  walk it the clip would have to be cut at the take's end, which its data
  does not mark.
- What is left of the others' clocks. 213's Olga's run to the fight at the sunk boat
  (4413-4466) is a part of her clips, not a walk of the port's — the
  mobile's boat lies beside his place in the water, the PC's 179 px left
  of it. 205's
  Olga's first move, three px up to the mat's hotspot in tick 2, is a
  frame. Olga's leaves of the hideouts that show her by their own clips —
  204's rickshaw, 207's mat, 214's shower — before her run to a fight are
  the object's clip of the mobile's affect, not timed to the leave's
  ticks.
- A flow's walk is not interrupted by a walk-by trick on its way (the
  notice is off it).
- 208's rake with Fifi gone (`armfull2`, the first run of it) is not on
  its ticks. On the original the Mother's `callneighbor` is built in 2257
  and its `call` is taken 23 ticks on, in 2280 — the neighbour by then 20
  ticks on his way to the shoe cleaner (ICON shoecleaner in 2259) and cut
  there —, his run to the rake over in 2354, the record in 2360, the
  SHOUT and the repair to 2424, 20 moves to the Mother (2425-2444), her
  `order_left` built in 2444 and his next step in 2464, 83 moves to
  Fifi's hideout (2465-2547), `take3` in 2548, 118 ticks back with her
  round Woody at Fifi's place (2563-2680), `put` and the repair to 2717.
  Here the call is taken as his platform ends (2259),
  the rake reached in 2342.2, the Mother in 2431.2, the hideout in 2529.8
  and the shoe cleaner's walk begun in 2652.6: 64 ticks early, 90 from
  the next station on. The direct placements of the scripts
  (fcn.100418f6: Fifi on 208 and 210) are not read by the model; 201's
  `neighbor_entry` is the lesson's own (`TutorialPC201`).
- 207's dive onto the Mother's chair (`armtowel2`, the board's spring
  over the closed awning) is on its ticks up to the dive and off after
  it: the scene's start with the dive (Woody paused from 4496, 4515
  here), the linked record six ticks after the chair's `enter` (4521,
  4522 here), her chair's `leave` before her walk (built in 4546, twelve
  moves to him from 4563; here she walks at once, 4547, and 17 ticks),
  the fight's forty records, his SHOUT in 4617 and the repair's step in
  4647 (4634.2 here), 62 moves back to the board (47.8 here).
- The level's end with Woody under way: on the original the scene's end
  and the success come in one tick and he, told to walk before the scene,
  takes his walk up to the leg's end — 202: the pause over in 4728,
  eleven moves to the pond's 650 / 340, `triumph` from 4741's record —
  where the port's triumph plays where he stands, as the success comes.
- 214's Mother after the loaded pistol's shot: her run to him from her
  deck chair has its first move in 13199 on the original, 13200 here —
  the run's one record, the trace ends on it.
- The laugh picker's draws (fcn.1004274e, the level's byte +0x70) are not
  made: with the audience on, the original's generator is drawn from at
  each record too, and a seed alone would not give its freakouts.
- 205's chef turns blind when his 60-tick count ends on the missing
  glasses, or as the neighbour comes for his eel with the glasses down
  (0x10023be8); the port takes the glasses' pick-up itself as the moment.
  The tube box holds a thousand tubes on the PC (objects.xml `count`), one
  in the mobile's data: a tube the seeing chef took out cannot be laid
  again here.
- 206's dumbbell is one step of the PC's for three mobile items (Fifi's
  put, the workout, her take): a trick laid during the put's 14 ticks is
  still read by the workout's own start here, where the original's list
  was built with the put.
- The walk check is made for floor pieces, the run off a station, the run
  up or down to one — stood out or climbed by the scene —, a flow's own
  walks and a back door's walk up. Left: Woody's own run to a
  station is not checked (`_pc_arrive_begin`: the others' alone), a
  standing actor in a back door's walk up is not walked round
  (`_pc_climb_check`), a pass's own runs at its doors and the run down
  from a back door are placed and not checked, Woody's unmarked walks are
  neither, a peek made for Woody's check asks the third actor of a room
  by its place a tick older, and a detour off a floor piece is stood out
  where the original walks it (the ticks are its own, the places are
  not). No run of the original has any of them.

## Not implemented

From `docs/GAMEPLAY.md` §6–§7: the mobile's trick-camera *behaviour* (the
setting and its toggle exist; `Level.IsTrickCameraEnabled`'s
snap-to-neighbour arm stays unwired under the mobile profile); and the
name-hack branches listed at the end of the priming section.

The PC profile has the original's own Trick Camera for Season 2
(`World.pc_trick_camera`, `_pc_scene_set`, `_pc_freeze`; docs/PC_FIDELITY.md
"The Trick Camera": GameLogic's scene start pauses the actors named `woody`
and — by the scene's flags — `mother`, flag 0x100000, and sends the camera
to the neighbour). Open there, with the code's numbers:

- a paused actor's own looping clip stands on its frame where the PC's
  keeps playing (the port's stays are timed by their clips, so the clock
  that is held is the clip's too); a paused *walking* actor is in its
  `wait` as on the PC (`World._pc_wait`: Woody's Stand_Down, the Mother's
  WaitWatch, looping on a second controller);
- Season 1's Trick Camera is the view's scroll alone (`World.
  pc_trick_pan_start`, `Viewer._update_camera`; off unless the player
  stored it on, as NFH1 ships it): the port starts it as the tricked use
  or the walk-by reaction starts, the head of the class's tricked arm.
  On a few arms the PC's step comes later, after the arm's own first
  actions — 104's cream 33 ticks in (put_cream), 104's basin with the
  grease alone 45 (shave), 105's and 106's sickness 33 (puke), 106's
  towel 32, 110's knotted extinguisher 44 (extinguish), 114's hat 19 —
  and the port scrolls at the start there too; the point the view goes to
  is the neighbour's place (GFXEngine reads it off an object it keeps
  under the actor's name, +0x14 / +0x18 — its writer is not read);
- three plans need the option stated: 212's whole pile is laid before its
  first coin with the camera on (`Level212.txt`), and that plan's early
  whip window is shut with it off — the older plan is kept as
  `Level212-tcoff.txt`; 211's sweets hold the scene through the whole
  laxative chain (18.7 s on the original's ticks: Woody and the Mother's
  bar with it), the phone's coin of the plan of before then lands 13.8 s
  later than with the camera off and the gauge stops at 97.2, so the
  camera's plan arms the life jacket and the diving gear for the lap after
  the boat (`Level211.txt`, 100 at 285.7 s) and the plan of before is
  `Level211-tcoff.txt`; 210's Mother, on the original's ticks, checks him
  in the tick her nap ends and calls 423 ticks later where he is still
  repairing his chair — the scenes' pauses of her nap decide whether its
  end finds him sitting: with the camera on the shop's hedgehog and the
  chair pay in lap 3 and the basket, the octopus and the bat in lap 4
  (`Level210.txt`, 100 at 440.1 s), with it off the hedgehog, the bat and
  the chair in lap 3 and the basket with the octopus in lap 4
  (`Level210-tcoff.txt`, 100 at 450.0 s — three ticks from missing with
  the camera on); every other Season 2 plan holds either way.
