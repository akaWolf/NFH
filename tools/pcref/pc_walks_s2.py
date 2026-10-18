#!/usr/bin/env python3
"""The Season 2 door passes of the PC original into the levels/pc overlays.

    python3 tools/pcref/pc_walks_s2.py            # print the room map and the passes
    python3 tools/pcref/pc_walks_s2.py --write    # PCPass on the Transitions, PCApproach on the stations

GameLogic.dll walks an actor through a door pair in one step (vtable
0x100ab1b8, fcn.1000340b / 0x10003a19): a movement to the near door's
`<actor>_in` hotspot, then — when the near door has an `enter` action for the
actor — its `enter`, the placement at the far door's `<actor>_out` and the far
door's `leave` (fcn.10003647, fcn.10003236), else a movement straight from
`<actor>_in` to `<actor>_out` (fcn.100037f8 -> fcn.100090bd, its floor line the
start's y). A movement steps one axis a tick (fcn.10009215) at the actor's
gait records — the neighbour's mg 8 px along, 3 up or down, Woody's 17 / 6 —
through the waypoints of fcn.10009177: off the floor line and off the target's
x it first goes up or down to the floor, then along it, then straight to the
target. The walk up to `<actor>_in` leaves the room's floor there, and the
next walk in the far room comes down to its floor from `<actor>_out`, so a
pass is, in px of the PC scene:

  in   the near door's `<actor>_in` against the near room's floor line,
  xi, xo   the x of `<actor>_in` and of the far `<actor>_out` — where the walk
           along the near room's floor ends and the far room's begins,
  dx, dy   the straight movement from `<actor>_in` to the far `<actor>_out`,
  enter, leave   instead of dx, dy: the enter and leave actions' ticks (their
           clips) — the back doors of 211-214's fifth rooms, the mobile's Doors,
  out  the far room's floor line against `<actor>_out`,

each axis run its own ceil(px / record) ticks (pcprofile.s2_pass_ticks). The
mobile level has the same rooms as Zone01-Zone05; the map room -> zone is the
geometric one (the rooms' floor centres against the zones', each set scaled to
its own span) and is checked against the door graph: every <neighbor> record
of the PC must be a mobile Transition between the mapped zones and back.
The mobile door that stands for a record is the Transition in the near zone
whose LinkTo lies in the far zone.
"""
import itertools
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'runtime'))
import lap_model_s2 as S  # noqa: E402

# the PC actor -> the mobile pawn role
ROLES = (('neighbor', 'Rottweiler'), ('woody', 'Woody'), ('mother', 'Mother'), ('olga', 'Olga'))


# The actors' stations: the mobile routine item -> the PC object its visit walks to, per
# role — the object of the level script's GoTo / DoAction for the station
# (lap_model_s2.walk's targets: 202's theocean, 205's beachright/mat, 206's fifi, 207's
# kid, 213's limberwall, 214's door_closed …), else the object whose actor action the
# station plays; stations without a PC counterpart are left out (the kid). The
# Mother's and Olga's are their own scripts' (the
# level's script registry, GameLogic.dll 0x10011000-0x10013fff, pairs each
# level folder's actor with its script's factory: 208's Mother 0x1001d2ec,
# 209's 0x1001f87a, 211's 0x1002f92e and Olga 0x10031ae1): 208's Mother goes
# to Fifi by the IsVariant pick of bazar/fifi_primary, fifi_secondary and
# fifi_gone (0x1001d030 — all three at one spot), 209's to the fakir's shop
# for its `use` (0x1001f729), 211's to the kid for his `shout` (0x1002f570) and
# Olga to the kid after her `bonbons` (0x10031680).
# 210's call is her chair for both: his call step runs him to pool_deckchair
# (0x10019270), her order step waits for him at its `neighbor` hotspot
# (fcn.1000e172). The approach is the object's `<actor>` hotspot against its
# room's floor line: the walk goes up or down to it from the floor and the next
# walk comes back down (fcn.10009177).
STATIONS = {
    201: {'CaptainHat': {'Rottweiler': 'topleft/captncap'},
          'Buffet': {'Rottweiler': 'topleft/buffet', 'Olga': 'topleft/buffet'},
          'WaterPuddle': {'Rottweiler': 'topright/waterpuddle'},
          'DeckRail': {'Rottweiler': 'topright/reling'}},
    202: {'BeerMat': {'Rottweiler': 'beachright/mat_hn_guarded'},
          'Rake': {'Rottweiler': 'pond/rake_ground'},
          'Swimming': {'Rottweiler': 'beachright/theocean'},
          'BridgeRail': {'Rottweiler': 'pond/bridge'},
          'OlgaMat': {'Olga': 'beachleft/mat_olga_guarded'},
          'Submarine': {'Olga': 'beachleft/sub'}},
    203: {'Microphone': {'Rottweiler': 'wallright/stage'},
          'ToiletPaper': {'Rottweiler': 'groundleft/toilet'},
          'ToiletFlush': {'Rottweiler': 'groundleft/toilet'},
          'Watermelon': {'Rottweiler': 'wallleft/melons'},
          'Bicycle': {'Rottweiler': 'groundleft/bike'}},
    204: {'PullKart': {'Rottweiler': 'groundleft/rickshaw', 'Olga': 'groundleft/rickshaw'},
          'Karate': {'Rottweiler': 'groundleft/headbanging'},
          'GongDrumstick': {'Rottweiler': 'wallleft/gong'},
          'HotDog': {'Rottweiler': 'wallright/hotdogshop'},
          # the jade step's GoTo is the jade (its DoAction the dummy's)
          'JadeNecklace': {'Rottweiler': 'groundright/jade'}},
    205: {'OlgaMatBeach': {'Rottweiler': 'beachright/mat', 'Olga': 'beachright/mat_guarded'},
          'TabbleTennis': {'Rottweiler': 'beachright/pingpong_guarded', 'Olga': 'beachright/pingpong_guarded'},
          'WaterSkiis': {'Rottweiler': 'beachleft/waterski_guarded'},
          'Chef': {'Rottweiler': 'shop/chef'},
          # the rocket step's GoTo is the firework (0x1002450d: IsVariant of
          # beachleft/firework and firework_rope); the rocket has no hotspot
          'Rockets': {'Rottweiler': 'beachleft/firework'},
          'SandSculpture': {'Rottweiler': 'beachleft/sandlion'}},
    206: {'DogFifi': {'Rottweiler': 'topleft/fifi'},
          'DeckChair': {'Rottweiler': 'topleft/deckchair', 'Mother': 'topleft/deckchair'},
          'DeckChairThrow': {'Mother': 'topleft/deckchair'},
          'DeckChairCall': {'Mother': 'topleft/deckchair'},
          'DeckChairOrder': {'Mother': 'topleft/deckchair'},
          'Pillows': {'Rottweiler': 'topright/pillows'},
          'LaunchPad': {'Rottweiler': 'bottomleft/ramp'},
          'Harpoon': {'Rottweiler': 'bottomleft/harpoon'},
          'FifiWeightsDrop': {'Rottweiler': 'bottomright/dumbbell'},
          'Weights': {'Rottweiler': 'bottomright/dumbbell'},
          'FifiWeightsGrab': {'Rottweiler': 'bottomright/dumbbell'},
          'DynamiteBox': {'Rottweiler': 'topright/dynamitebag'}},
    207: {'PoolBoard': {'Rottweiler': 'pool/divingboard'},
          'Bartender': {'Rottweiler': 'bar/keeper'},
          'Elephant': {'Rottweiler': 'bar/elefant'},
          'Shell': {'Rottweiler': 'beachright/mat_guarded', 'Olga': 'beachright/mat_guarded'},
          'ShellLaydown': {'Olga': 'beachright/mat_guarded'},
          'SandCastle': {'Rottweiler': 'kid'},
          'BeachTowel': {'Rottweiler': 'beachleft/mat'},
          'DeckChair': {'Mother': 'pool/deckchair'},
          'PoolLadder': {'Mother': 'pool/pool'}},
    208: {'IndianPlatform': {'Rottweiler': 'amusement/platform'},
          'ShoeMachine': {'Rottweiler': 'tadj_mahal/shoe_cleaner'},
          'AngryElephant': {'Rottweiler': 'elephant/elephant'},
          'ArmsBowl': {'Rottweiler': 'altar/statue'},
          'DressingRoom': {'Mother': 'bazar/dressing_room'},
          'Fifi': {'Mother': 'bazar/fifi_primary'}},
    209: {'FireFakir': {'Rottweiler': 'fire_fakir/groove'},
          'HotShoe': {'Rottweiler': 'tadj_mahal/shoe_mat'},
          # the shoe step goes to the shoe mat and enters the curtain from
          # there (its `enter` element, fcn.10006bd4, walks nowhere), and the
          # curtain step's bar helper finds him inside (fcn.1000e7f2's first
          # branch): no GoTo between (the mobile's two stations are one spot)
          'TadjMahal': {'Rottweiler': 'tadj_mahal/shoe_mat'},
          'Coal': {'Rottweiler': 'coal_area/coal'},
          'IceCream': {'Rottweiler': 'bazar/icecream_machine'},
          'Cow': {'Rottweiler': 'holy_cow/cow'},
          'DressingRoom': {'Mother': 'bazar/dressing_room'},
          'MotherStart': {'Mother': 'bazar/shop'}},
    210: {'DeckChair': {'Rottweiler': 'beachleft/deckchair'},
          'DogBasket': {'Rottweiler': 'pool/fifi_sleep'},
          # (the put's step, 0x10019b20, walks him to the diving board's
          # hotspot — 2 px right of the basket's and 4 higher — and puts her
          # from there: the original's run, the goto to pool/divingboard, him
          # at 649 / 236 for the `put`)
          'DogBasketPut': {'Rottweiler': 'pool/divingboard'},
          'TurbanShop': {'Rottweiler': 'beachright/turbanshop'},
          'Elephant': {'Rottweiler': 'bar/elefant'},
          'OlgaMatBeach': {'Olga': 'beachleft/mat_olga_guarded'},
          'OlgaShower': {'Olga': 'beachleft/shower_guarded'},
          'DeckChairMother': {'Mother': 'pool/deckchair'},
          'CallRTMother': {'Rottweiler': 'pool/deckchair', 'Mother': 'pool/deckchair'}},
    211: {'Sweets': {'Rottweiler': 'topleft/dish'},
          'FishingRod': {'Rottweiler': 'topleft/rod'},
          'LifeBoat': {'Rottweiler': 'bottomleft/boat'},
          'LifeJacket': {'Rottweiler': 'bottomleft/lifevest'},
          'DivingGear': {'Rottweiler': 'bottomright/diving'},
          # (the laxative's rush, 0x10030dc2: the women's wc with the sign
          # swapped, else the men's)
          'ToiletWomen': {'Rottweiler': 'topleft/wcright', 'Olga': 'topleft/wcright'},
          'ToiletMen': {'Rottweiler': 'topleft/wcleft'},
          'OlgaSeaView': {'Olga': 'topleft/reling'},
          'OlgaStandStill': {'Olga': 'kid'},
          'DeckChairMother': {'Mother': 'topright/deckchair'},
          'OlgaChild': {'Mother': 'kid'}},
    212: {'PreAztecThrone': {'Rottweiler': 'topright/hands'},
          'AztecThrone': {'Rottweiler': 'topright/hands'},
          'Whip': {'Rottweiler': 'midright/whip'},
          'CigarBox': {'Rottweiler': 'midleft/cigars'},
          'SleepBench': {'Rottweiler': 'midleft/bank'},
          'MechanicalBull': {'Rottweiler': 'bottomleft/bullride'},
          # the ledge step's GoTo is the cliff (0x100353d2-0x100353f5:
          # bottomright_cliff; the IsVariant of bottomright/parrot and
          # parrot_manip after it had been taken for its target until
          # 2026-09-27), its DoActions the cliff's, the water's and the water
          # exit's — both mobile ledge actions
          'PreParrotLedge': {'Rottweiler': 'bottomright/cliff'},
          'ParrotLedge': {'Rottweiler': 'bottomright/cliff'},
          'MumWaitZone4': {'Mother': 'midleft/red_bull'},
          'MumWaitZone3': {'Mother': 'midright/statue_hideout'}},
    213: {'LiveBull': {'Rottweiler': 'midleft/limberwall'},
          'PlantCarnivore': {'Rottweiler': 'topright/carnivore'},
          'Tortilla': {'Rottweiler': 'bottomright/tortilla'},
          'BoatPicnic': {'Rottweiler': 'bottomright/picnic', 'Olga': 'bottomright/picnic'},
          # her workout by the water (0x10038de2: the GoTo to bottomright_water
          # and olga_workout, where level.xml starts her; the picnic until
          # 2026-10-03)
          'OlgaBackTowel': {'Olga': 'bottomright/water'},
          'Pinata': {'Rottweiler': 'bottomleft/pinata'},
          'MechanicalBullControls': {'Rottweiler': 'bottomleft/bullride_controls'},
          'MechanicalBullControlsWait': {'Rottweiler': 'bottomleft/bullride_controls'},
          'CementBath': {'Rottweiler': 'midleft/washingtub'},
          'MotherWaitZone5': {'Mother': 'topright/flowers'},
          'MotherWaitZone2': {'Mother': 'bottomright/water'},
          'MechanicalBullWait': {'Olga': 'bottomleft/bullride_olga'},
          'MechanicalBull': {'Olga': 'bottomleft/bullride_olga'}},
    214: {'Shower': {'Rottweiler': 'bottomleft/shipshower', 'Olga': 'bottomleft/shipshower_guarded'},
          'Bouquet': {'Rottweiler': 'topleft/bouquet'},
          'CaptainDoor': {'Rottweiler': 'topright/door_closed'},
          # (behind the opened door: the wheel's step, 0x1003af18 — the
          # captain at the wheel, or the wheel itself once he sleeps)
          'CaptainControls': {'Rottweiler': 'bridge/steering_captain'},
          'CaptainWheel': {'Rottweiler': 'bridge/steering'},
          'Pistol': {'Rottweiler': 'bottomleft/pistol'},
          'Hatch': {'Rottweiler': 'bottomright/hatch_closed'},
          'DeckChairMother': {'Mother': 'topright/deckchair'},
          'MotherWait': {'Mother': 'bottomright/reling'},
          # Olga at the bouquet (0x1003c19e) and, after his `flowers`, at the
          # pillar (0x1003c2a0) — the mobile's Glass and BirdPerch
          'Glass': {'Olga': 'topleft/bouquet'},
          'BirdPerch': {'Olga': 'topleft/pillar'}},
}
# Woody's items: the mobile item -> the PC object his GoTo walks to (its `woody`
# hotspot) — a search item by its InventoryItems' type = the PC container's <content>,
# a trick item by the inventory it takes = the PC action of that name, a hide item =
# the PC `hideout` object, in the PC room the item's zone maps to (room_map); the
# item's x against the room's objects only where a pair of objects shares the key.
# By hand: 212's parrot nest (its ruby is `ruby_2`), 202's and 207's crayfish (the
# game object and the container share the hotspot), 208's rake and Fifi (the
# primary objects' `use`), 210's octopus (spelled `octopus`), 204's gong grease (the
# rice bowl's priming item is Elvis on the PC: his `rice_empty` fills the bowl — the
# original's run walks to wallleft/elvis' 180 / 440 for it; the gong until 2026-12-26).
# A search item the mini-game opens is the game's object — the one with Woody's
# `failed` beside the action that starts the game: its job hands on to the
# container's `open` and `take` where he stands (205's duck cage on the original:
# `use` at 556 / 277, the container's open and take there in 100 and 103, its own
# hotspot at 470 / 430 never walked to; 206's denture machine, 208's rat — the
# containers until 2026-12-26; 202's, 203's, 204's and 207's share the hotspot).
# 208's Indian magician is amusement/fakir (the balloon's combination) and 209's cow
# holy_cow/cow (the flowers') — no object until 2026-12-26.
# ... and the object his own trick puts in its place, where the item's next
# action takes him: 202's rake — `use` on pond/rake (505/450 in the room) lays
# it on the ground, the weed goes on pond/rake_ground (450/420); the original's
# run: his `use` walks to 1315/617
WOODY_TRICKED = {
    202: {'Rake': 'pond/rake_ground'},
}
# ... and the object that stands in the item's place until the neighbour's first
# fix turns it into its dexterity round (Item.HatchFixBehavior, Item.cs:2550-2579):
# 214's hatch — bottomright/hatch_open carries Woody's `carpet`, the hatch_closed he
# shuts it into the `shards` and the mini-game; the original's run lays the carpet
# from 880 / 776 (`first`, world.pc_ap_of)
WOODY_FIRST = {
    214: {'Hatch': 'bottomright/hatch_open'},
}
WOODY = {
    201: {
        'SoapChest': 'bottomleft/soapchest',
        'ToolBox': 'bottomright/toolbox',
        'VanityBag': 'bottomleft/beautycase',
        'SpaghettiCar': 'topleft/spaghetticar',
        'CaptainHat': 'topleft/captncap',
        'Buffet': 'topleft/buffet',
        'WaterPuddle': 'topright/waterpuddle',
        'DeckRail': 'topright/reling',
    },
    202: {
        'BeerMat': 'beachright/mat_hn',
        'Rake': 'pond/rake',
        'Weed': 'beachleft/weed',
        'SawFish': 'beachleft/sign',
        'Submarine': 'beachleft/sub',
        'CrayFish': 'beachleft/crayfish_container',
        'Sandbucket': 'beachleft/bucket',
        'RubbishBin': 'shop/waste',
        'EelBox': 'shop/aquarium',
        'Reed': 'beachright/reed',
        'Pond': 'pond/pond',
        'BridgeRail': 'pond/bridge',
    },
    203: {
        'OlgaBag': 'groundright/olgahandbag_container',
        'ChiliSoup': 'groundright/piripiri',
        'Bicycle': 'groundleft/bike',
        'Watermelon': 'wallleft/melons',
        'ToiletFlush': 'groundleft/ricechute',
        'ToiletPaper': 'groundleft/toiletpaper',
        'ToolPelt': 'wallleft/wrench',
        'OilCan': 'wallright/oilcan',
        'DieselGenerator': 'wallright/generator',
        'CannonBall': 'wallleft/cannonballs',
    },
    204: {
        'Vase': 'groundright/vase',
        'JadeNecklace': 'groundright/jade',
        'RiceBowl': 'groundright/ricebowl',
        'PullKart': 'groundleft/rickshaw',
        'UmbrellaStand': 'groundleft/shadesocket',
        'Karate': 'groundleft/headbanging',
        'GongGrease': 'wallleft/elvis',
        'GongDrumstick': 'wallleft/gong',
        'ToyDispenser': 'wallleft/toy_o_mat_container',
        'Bricks': 'wallright/bricks',
        'OlgaKid': 'wallright/kid',
        'HotDog': 'wallright/hotdogshop',
        'BonsaiScissors': 'wallright/scissors',
    },
    205: {
        'Anchor': 'beachright/anchor',
        'TabbleTennis': 'beachright/pingpong',
        'Banger': 'beachleft/bangers',
        'Rockets': 'beachleft/firework',
        'WaterSkiis': 'beachleft/waterski',
        'SandSculpture': 'beachleft/sandlion',
        'Eals': 'shop/eelbasket',
        'Glasses': 'shop/glasses',
        'DuckCage': 'shop/duckcage',
        'BicycleTubeBox': 'pond/box_open',
        'HammerNails': 'pond/hammer',
        'LionStatue': 'pond/statue',
    },
    206: {
        'ToyBox': 'bottomleft/toybox',
        'SportsBag': 'bottomright/rubberbag',
        'Weights': 'bottomright/dumbbell',
        'LaunchPad': 'bottomleft/ramp',
        'Harpoon': 'bottomleft/harpoon',
        'DentureAdhesive': 'topleft/kukidentomat',
        'FleaBlanket': 'topleft/fleablanket',
        'Pipe': 'topright/ventpipe',
        'Pillows': 'topright/pillows',
        'DynamiteBox': 'topright/dynamitebag',
    },
    207: {
        'SeaUrchin': 'beachright/hedgehog',
        'CrayFish': 'beachright/crayfish_container',
        'Moped2': 'bar/moped',
        'Shell': 'beachright/shell',
        'Moped': 'beachleft/spring',
        'Whisky': 'beachleft/whiskey',
        'BeachTowel': 'beachleft/mat',
        'SandCastle': 'beachleft/sandcastle',
        'BeachChair': 'beachleft/beachchair',
        'PoolAwning': 'pool/awning_pole',
        'PoolBoard': 'pool/divingboard',
        'MopedPool': 'pool/spring',
        'Tap': 'beachright/tap',
        'Bartender': 'bar/bar',
        'IceBucket': 'bar/bucket_bar',
        'BBQ': 'bar/barbecue',
        'Elephant': 'bar/elefant',
    },
    208: {
        'Spade': 'tadj_mahal/shovel',
        'Balloons': 'tadj_mahal/bowl',
        'Basket': 'elephant/basket',
        'Snake': 'bazar/snake',
        'Rake': 'bazar/rake_primary',
        'Cable': 'bazar/powerpole',
        'Chalk': 'bazar/sponge',
        'BoardNail': 'bazar/blades',
        'Fifi': 'bazar/fifi_primary',
        'AngryElephant': 'elephant/elephant',
        'SafetyLine': 'elephant/elephant_gone',
        'ShoeMachine': 'tadj_mahal/shoe_cleaner',
        'ArmsBowl': 'altar/statue',
        'ElectricTap': 'elephant/tap',
        'Mouse': 'altar/rat',
        'IndianMagician': 'amusement/fakir',
        'SeeSaw': 'amusement/seesaw',
    },
    209: {
        'Cow': 'holy_cow/cow',
        'Basket': 'tadj_mahal/basket',
        'HotShoe': 'tadj_mahal/shoe_mat',
        'Drain': 'tadj_mahal/gully',
        'IceCream': 'bazar/icecream_machine',
        'PairOfBellows': 'bazar/air_pump',
        'AsbestosNappies': 'bazar/pants',
        'Coal': 'coal_area/coal',
        'Trough': 'coal_area/trough',
        'FireChannel': 'fire_fakir/groove',
        'Flowers': 'fire_fakir/gras',
        'CowCrap': 'holy_cow/crap',
        'ConstructionSet': 'holy_cow/fuel',
    },
    210: {
        'SeaUrchin': 'beachright/hedgehog',
        'TurbanShop': 'beachright/turbanshop',
        'AlmsBowl': 'bar/statue',
        'WaterMelons': 'bar/melons',
        'Bin': 'bar/basket',
        'Elephant': 'bar/elefant',
        'FishNet': 'pool/brailer',
        'DivingBoard': 'pool/divingboard',
        'DogBasket': 'pool/fifi_sleep',
        'ToolBelt': 'beachleft/toolbelt',
        'Pylon': 'beachleft/pole',
        'DeckChair': 'beachleft/deckchair',
        'SuntanOil': 'beachleft/sunoil',
        'ValveWaterPuddle': 'beachleft/octopus',
        'Valve': 'beachleft/poolvalve',
        'CricketBat': 'beachleft/bat',
        'OlgaBra': 'beachleft/bra',
    },
    211: {
        'Urinal': 'bottomright/pissoir',
        'LifeJacket': 'bottomleft/lifevest',
        'DivingGear': 'bottomright/diving',
        'CompressedAir': 'bottomleft/gasbottles',
        'LifeBoat': 'bottomleft/boat',
        'DeckChair': 'bottomleft/deckchair_woody',
        'FishingRod': 'topleft/rod',
        'OlgaSeaView': 'topleft/rod',
        'ToiletSign': 'topleft/wcsign',
        'OlgaStandStill': 'topleft/rod',
        'OlgaChild': 'kid',
        'PayPhone': 'topleft/phone',
        'Sweets': 'topleft/dish',
        'Handbag': 'topright/handbag',
        'Dog': 'fifi',
        'FireExtinguisher': 'topright/extinguisher',
        'ChestDrawer': 'cabin/chest',
        'MumPicture': 'cabin/picture',
        'Plate': 'cabin/plate',
    },
    212: {
        'Corn': 'midleft/corn',
        'RubyThrone': 'topright/ruby',
        'AztecThrone': 'topright/throne_empty',
        'AztecThrone2': 'topright/throne_empty',
        'Crowbar': 'topright/crowbar',
        'RotatingStoneDisc': 'topright/wheel_turning',
        'PaintPot': 'midleft/paint',
        'SleepBench': 'midleft/bank',
        'CigarBox': 'midleft/cigars',
        'MechanicalBull': 'bottomleft/bullride',
        'Skeleton': 'bottomleft/skeleton',
        'ClosedMine1': 'bottomleft/mine',
        'Lorry': 'bottomleft/lorry',
        'ParrotNest': 'bottomright/parrot_nest',
        'StatueHidden': 'midright/statue_hideout',
        'Resin': 'midright/resin',
        'Whip': 'midright/whip',
        'WhipStonePlate': 'midright/spikes',
        'BoatCoinSlot': 'bottomright/rent_a_boat',
        'ParrotLedge': 'bottomright/parrot',
    },
    213: {
        'StatueHidden': 'midright/statue_hideout',
        'CementBag': 'midleft/cement',
        'PlantCarnivore': 'topright/carnivore',
        'Tortilla': 'bottomright/tortilla',
        'Flowers': 'topright/flowers',
        'StatueHand': 'midright/hand',
        'BoatPicnic': 'bottomright/picnic',
        'Chili': 'midright/chili',
        'Wasp': 'midleft/beehive',
        'CementBath': 'midleft/washingtub',
        'LiveBull': 'midleft/bull',
        'LiveBullFeed': 'midleft/bull',
        'Jar': 'midleft/jar',
        'Termite': 'bottomleft/termitehouse',
        'MechanicalBullControls': 'bottomleft/bullride_controls',
        'Pinata': 'bottomleft/pinata',
        'Skeleton': 'bottomleft/skeleton_tequila',
        'ChickenWings': 'bottomleft/chickenwings',
        'Lorry': 'bottomleft/lorry',
        'Piranha': 'bottomright/piranha',
    },
    214: {
        'CaptainMug': 'bridge/grog',
        'CaptainWheel': 'bridge/steering',
        'Hatch': 'bottomright/hatch_closed',
        'HatchFish': 'bottomright/fish',
        'Ammo': 'bottomleft/ammunition',
        'Washbucket': 'bottomleft/washbucket',
        'Cloth': 'bottomleft/swiffer',
        'Carpet': 'bottomleft/carpet',
        'Glass': 'bridge/glass',
        'BirdDead': 'topleft/parakeet_dead',
        'Bouquet': 'topleft/bouquet',
        'Shards': 'topright/shards',
        'Pistol': 'bottomleft/pistol',
        'Mat': 'topright/shoe_mat',
        'CaptainDoor': 'topright/door_closed',
        'Handbag': 'topright/handbag',
        'DeckChair': 'topright/deckchair_woody',
    },
}
ACTOR = {role: actor for actor, role in ROLES}
# a station whose GoTo takes another hotspot of its object per visit, in the
# mobile's visit order: 201's puddle — the slip's GoTo is its `neighbor`
# hotspot (0x1002847f, 0x1002a769), the left slip's `neighborleft`
# (0x10028ea6, 0x1002a4ea); PCApproach `x` is then one per visit
VISIT_HOTSPOTS = {201: {'WaterPuddle': ('neighbor', 'neighborleft')}}
# a station whose visits' GoTos take other objects: 205's skis — the ride's
# step walks to beachleft/waterski (0x100251eb, the IsVariant's pick) and
# shows the guarded skis after it, the put step to beachleft/waterski_guarded
# (0x10024e37: the name put in its slot through edx, 0x10024e62), 5 px higher
VISIT_OBJECTS = {205: {'WaterSkiis': ('beachleft/waterski', 'beachleft/waterski_guarded')},
                 # 206's pad: the load and the shot walk to the ramp (0x1002e3df,
                 # 0x1002d948), Fifi's take to bottomleft/fifi (0x1002d3b6), 5 px
                 # left and 5 higher
                 206: {'LaunchPad': ('bottomleft/ramp', 'bottomleft/ramp', 'bottomleft/fifi')}}


def inv_objects(n):
    """{actor: {object}}: the level's objects with an action of the actor that
    plays him as `inv` (objects.xml `actoranim`) — the object's own animation
    shows him there"""
    x = S.canon.read('%s/nfh2/x/%s/objects.xml' % (S.canon.ROOT, S.canon.pc_level(n)['folder']))
    out = {}
    for m in re.finditer(r'<(object|door) name="([^"]+)"[^>]*(?<!/)>(.*?)</\1>', x, re.S):
        for a in re.finditer(r'<action name="[^"]+" actor="([^"]+)"([^/]*)/>', m.group(3)):
            if dict(re.findall(r'(\w+)="([^"]*)"', a.group(2))).get('actoranim') == 'inv':
                out.setdefault(a.group(1), set()).add(m.group(2))
    return out


def approaches(n):
    """[(item, zone, component, {role: {'obj', 'x', 'px', 'routes'[, 'tx',
    'txt']}})]: per station the PC object's `<actor>` hotspot x (one per visit
    where the GoTo takes another hotspot per visit, VISIT_HOTSPOTS), its height
    against the room's floor, the neighbour's move along the floor over its
    actions (lap_model_s2.code_moves, per visit where the item has several;
    txt after a tricked visit where it differs, code_moves_tricked) and the
    PC's routes to the role's other stations in other
    rooms — the mobile zones of the path finder's rooms (Geometry.route: the
    Dijkstra of fcn.1000a421 from this hotspot to the other's), where the
    mobile's Helpers.GetShortestPath (1 a hop, its ties to Mono's qsort)
    takes 39 of the 338 legs through the other room of a ring"""
    g = S.Geometry(n)
    doors, zones = mobile_doors(n)
    zmap = room_map(n, g, doors, zones)
    raw = json.load(open('%s/levels/s2/Level%d.json' % (ROOT, n)))
    moves = S.code_moves(n)
    moves_y = S.code_moves_y(n)
    stands = S.code_stands(n)
    tricked = S.code_moves_tricked(n)
    places = S.code_places(n)
    places_t = S.code_places_tricked(n)
    places_l = S.code_places_linked(n)
    targets_t = S.code_targets_tricked(n)
    inv_objs = inv_objects(n)
    out = []
    for pid, o in sorted(raw['objects'].items(), key=lambda kv: int(kv[0])):
        d = o.get('data') or {}
        name = (d.get('m_GameObject') or {}).get('name')
        if (name not in STATIONS.get(n, {}) and name not in WOODY.get(n, {})) \
                or 'Zone' not in d or o['type'] in ('Transition', 'Door'):
            continue
        per = {}
        for role, obj in STATIONS.get(n, {}).get(name, {}).items():
            actor = ACTOR[role]
            p = g.point(obj, actor, exact=True)
            r = g.room_of(obj)
            if p is None or r not in g.rooms:
                raise KeyError('%d: %s has no %s hotspot in a room' % (n, obj, actor))
            routes = {}
            for other, per2 in STATIONS[n].items():
                ob = per2.get(role)
                if ob is None or other == name or g.room_of(ob) == r:
                    continue
                pb = g.point(ob, actor, exact=True)
                rt = g.route(r, p, g.room_of(ob), pb, actor)
                if rt is not None:
                    routes[other] = [zmap[r]] + [zmap[g.room_of(dout)] for _din, dout in rt]
            per[role] = {'obj': obj, 'x': p[0], 'px': p[1] - g.floor(r), 'routes': routes}
            if obj in inv_objs.get(actor, ()):
                # the station's actions show the actor by the object's own
                # animation (his `inv`): the walk step's check passes him
                # over there (GameLogic 0x10009561-0x1000959e)
                per[role]['inv'] = True
            hs = VISIT_HOTSPOTS.get(n, {}).get(name) if role == 'Rottweiler' else None
            if hs:
                per[role]['x'] = [g.point(obj, h, exact=True)[0] for h in hs]
            vo = VISIT_OBJECTS.get(n, {}).get(name) if role == 'Rottweiler' else None
            if vo:
                pts = [g.point(o2, actor, exact=True) for o2 in vo]
                per[role]['x'] = [q[0] for q in pts]
                per[role]['px'] = [q[1] - g.floor(r) for q in pts]
            if role == 'Rottweiler' and name in moves:
                # the station's actions move him along the floor (their
                # <translation>s): his next walk leaves from x + tx (per visit)
                per[role]['tx'] = moves[name]
            if role == 'Rottweiler' and name in stands:
                # the stand the visit leaves him in where it faces along the
                # floor (1 right, 3 left): a walk that way from the floor
                # line starts with the gait's `start` px (per visit)
                per[role]['ms'] = stands[name]
            if role == 'Rottweiler' and name in moves_y and name not in places:
                # ... and up or down: the height against the floor his next
                # walk comes down from (dpx, per visit)
                my = moves_y[name]
                pxv = per[role]['px']
                if isinstance(my, list):
                    per[role]['dpx'] = [(pxv[k % len(pxv)] if isinstance(pxv, list) else pxv) + y for k, y in enumerate(my)]
                else:
                    per[role]['dpx'] = (pxv[0] if isinstance(pxv, list) else pxv) + my
            if role == 'Rottweiler' and name in tricked:
                # ... and the tricked visit's (the step's tricked variants)
                per[role]['txt'] = tricked[name]
            if role == 'Rottweiler' and name in places:
                # a visit whose step leaves a hideout: the leave puts him at
                # its `<actor>_out` (lap_model_s2._leave_place, code_places —
                # 212's ledge at the water exit): his next walk leaves from
                # there, x and the height against the floor (dpx), per visit
                xs = per[role]['x'] if isinstance(per[role]['x'], list) else None
                pl = places[name]
                mv = moves.get(name, 0)
                txs, dps = [], []
                for k, q in enumerate(pl):
                    x_k = xs[k % len(xs)] if xs else per[role]['x']
                    px_k = per[role]['px'][k % len(per[role]['px'])] if isinstance(per[role]['px'], list) \
                        else per[role]['px']
                    if q is None:
                        txs.append(mv[k % len(mv)] if isinstance(mv, list) else mv)
                        dps.append(px_k)
                    else:
                        txs.append(q[0] - x_k)
                        dps.append(q[1] - g.floor(r))
                one = len(pl) == 1
                if any(txs):
                    per[role]['tx'] = txs[0] if one else txs
                pxs = per[role]['px'] if isinstance(per[role]['px'], list) else [per[role]['px']] * len(dps)
                if any(a != b for a, b in zip(dps, pxs)):
                    per[role]['dpx'] = dps[0] if one else dps
            if role == 'Rottweiler' and name in targets_t:
                # a tricked visit's GoTo to the trick's object where its
                # hotspot is another (214's bouquet_manip: 8 px right, 5 down)
                # — `xt` and its height against the floor, `pxt`, per visit
                # where the station has several (the untricked visits' own)
                q = targets_t[name]
                if name in places_t or name in tricked:
                    # (a tricked move is read from the untricked hotspot)
                    raise NotImplementedError('%d %s: txt beside xt' % (n, name))
                if not isinstance(q, list):
                    per[role]['xt'], per[role]['pxt'] = q[0], q[1] - g.floor(r)
                else:
                    xs = per[role]['x'] if isinstance(per[role]['x'], list) else [per[role]['x']]
                    pxs = per[role]['px'] if isinstance(per[role]['px'], list) else [per[role]['px']]
                    per[role]['xt'] = [qk[0] if qk is not None else xs[k % len(xs)] for k, qk in enumerate(q)]
                    per[role]['pxt'] = [(qk[1] - g.floor(r)) if qk is not None else pxs[k % len(pxs)]
                                        for k, qk in enumerate(q)]
            for src, kx, kp in ((places_t, 'txt', 'dpxt'), (places_l, 'txtl', 'dpxtl')):
                if role != 'Rottweiler' or name not in src:
                    continue
                # ... and after a tricked visit (209's hot coal: out 293 px
                # on), per visit where the station has several (209's hot
                # shoe: the second's, 69 px on and 53 up; the untricked
                # visit's own elsewhere) — `txtl` its linked variant's (the
                # shoe with the gully open: 23 up, in it)
                q = src[name]
                if not isinstance(q, list):
                    x0 = per[role]['x'][0] if isinstance(per[role]['x'], list) else per[role]['x']
                    per[role][kx] = q[0] - x0
                    per[role][kp] = q[1] - g.floor(r)
                    continue
                xs = per[role]['x'] if isinstance(per[role]['x'], list) else [per[role]['x']]
                # (a visit without its own: the untricked visit's move — the
                # linked variant's, the tricked one's)
                txs = per[role].get('txt' if kx == 'txtl' and 'txt' in per[role] else 'tx', 0)
                dps = per[role].get('dpxt' if kx == 'txtl' and 'dpxt' in per[role] else 'dpx',
                                    per[role]['px'])
                one = lambda v, k: (v[k % len(v)] if isinstance(v, list) else v)
                vx = [(qk[0] - xs[k % len(xs)]) if qk is not None else one(txs, k)
                      for k, qk in enumerate(q)]
                vp = [(qk[1] - g.floor(r)) if qk is not None else one(dps, k)
                      for k, qk in enumerate(q)]
                if vx == [one(txs, k) for k in range(len(q))] and vp == [one(dps, k) for k in range(len(q))]:
                    continue              # (where the untricked visits leave him: 202's beer mat)
                per[role][kx], per[role][kp] = vx, vp
        obj = WOODY.get(n, {}).get(name)
        if obj is not None:
            # Woody's run up or down to the object's `woody` hotspot (his clicks
            # route themselves)
            p = g.point(obj, 'woody', exact=True)
            r = g.room_of(obj)
            if p is None or r not in g.rooms:
                raise KeyError('%d: %s has no woody hotspot in a room' % (n, obj))
            per['Woody'] = {'obj': obj, 'x': p[0], 'px': p[1] - g.floor(r), 'routes': {}}
            ot = WOODY_TRICKED.get(n, {}).get(name)
            if ot is not None:
                # the object his trick leaves in the scene, where his next
                # action on the item goes (`xt` / `pxt`, world.pc_ap_tricked)
                q = g.point(ot, 'woody', exact=True)
                per['Woody']['xt'], per['Woody']['pxt'] = q[0], q[1] - g.floor(r)
            of = WOODY_FIRST.get(n, {}).get(name)
            if of is not None:
                # the object in its place before its dexterity round (`first`)
                q = g.point(of, 'woody', exact=True)
                per['Woody']['first'] = {'obj': of, 'x': q[0], 'px': q[1] - g.floor(g.room_of(of))}
            # his own action's <translation object="false"> on the object (the
            # action is the inventory the mobile item takes: 208's
            # chalk_sponge on the elephant's line, -45): his next walk leaves
            # from x + tx
            dm = S.Data(n)
            # the stand his own actions on the object's family leave him in,
            # by the action's name (`actornextanim` ms1 right / ms3 left): a
            # walk that way along the floor line from there takes the gait's
            # `start` px with its first step (`ms`, Pawn._pc_arrived)
            fam = (obj.rpartition('/')[0], obj.rpartition('/')[2].split('_')[0])
            msd = {}
            for k2 in sorted(dm.objects):
                r2, _, b2 = k2.rpartition('/')
                if (r2, b2.split('_')[0]) != fam:
                    continue
                for (actor, nm), at in sorted(dm.objects[k2]['act'].items(), key=lambda kv: str(kv[0])):
                    if actor == 'woody' and at.get('actornextanim') in ('ms1', 'ms3'):
                        msd[nm] = 1 if at['actornextanim'] == 'ms1' else 3
            if msd:
                per['Woody']['ms'] = msd
            for inv in (d.get('RequiredInventory'), d.get('SecondRequiredInventory')):
                if not inv or inv == 'IT_NONE':
                    continue
                dx, _dy = dm.translation(obj.replace('/', '_'), S.canon.norm(inv), actor='woody')
                if dx:
                    per['Woody']['tx'] = dx
                    break
        out.append((name, (d.get('Zone') or {}).get('name'), o['type'], per))
    return out


def mobile_doors(n):
    """[(pid, name, zone name, far zone name, component)] of the level's
    Transitions and Doors (the back doors of 211-214's fifth rooms), and the
    zones {name: (centre x, floor y)}"""
    raw = json.load(open('%s/levels/s2/Level%d.json' % (ROOT, n)))
    objs = raw['objects']
    zone_of = {}
    doors = []
    for pid, o in objs.items():
        d = o.get('data') or {}
        if o['type'] in ('Transition', 'Door'):
            zone_of[int(pid)] = (d.get('Zone') or {}).get('name')
    for pid, o in objs.items():
        d = o.get('data') or {}
        if o['type'] in ('Transition', 'Door'):
            link = (d.get('LinkTo') or {}).get('path')
            doors.append((int(pid), (d.get('m_GameObject') or {}).get('name'),
                          zone_of[int(pid)], zone_of.get(link), o['type']))
    import scene                                    # the zones' extents, as the port builds them
    lv = scene.Level('%s/levels/s2/Level%d.json' % (ROOT, n))
    zones = {z.name: ((z.left + z.right) / 2.0, z.ty) for z in lv.zones}
    return doors, zones


def room_map(n, g, doors, zones):
    """{PC room: mobile zone} — the geometric assignment that the door graph
    confirms; the PC rooms without a mobile zone (201's bridge, off the
    level's left edge) are left out"""
    rooms = {r: ((v['x1'] + v['x2']) / 2.0, -float(v['y'])) for r, v in g.rooms.items()}

    def norm(pts):
        xs = [p[0] for p in pts.values()]; ys = [p[1] for p in pts.values()]
        sx = (max(xs) - min(xs)) or 1.0; sy = (max(ys) - min(ys)) or 1.0
        return {k: ((p[0] - min(xs)) / sx, (p[1] - min(ys)) / sy) for k, p in pts.items()}
    zn = norm(zones)
    links = {(z, fz) for _p, _n, z, fz, _c in doors}
    best = None
    names = sorted(zones)
    for sub in itertools.combinations(sorted(rooms), len(names)):
        rn = norm({r: rooms[r] for r in sub})
        for perm in itertools.permutations(names):
            m = dict(zip(sub, perm))
            ok = all((m[r], m[nb['name']]) in links
                     for r in sub for nb in g.rooms[r]['nb'] if nb['name'] in m)
            ok = ok and all(any(m.get(r) == z and nb['name'] in m and m[nb['name']] == fz
                                for r in sub for nb in g.rooms[r]['nb']) for z, fz in links)
            if not ok:
                continue
            cost = sum((rn[r][0] - zn[m[r]][0]) ** 2 + (rn[r][1] - zn[m[r]][1]) ** 2 for r in sub)
            if best is None or cost < best[0]:
                best = (cost, m)
    if best is None:
        raise ValueError('%d: no room map fits the door graph' % n)
    return best[1]


def rooms(n):
    """{zone: PCRoom} — per mobile zone its PC room for the GoTo's path finder
    (fcn.1000a711 -> fcn.1000a421): the floor line's x1, x2 and y, and the
    room's <neighbor> records in level.xml's order, each with the far zone, the
    record's `costs` and per pawn role the near and the far door's `<actor>`
    hotspot — a hop costs the Manhattan distance from the node's point to the
    near one plus the costs, into the target room the far one's distance to
    the target as well, and the far room is entered at the far one; and
    `hideout` on a room with an object of objects.xml's `hideout` flag
    placed in it — the respawn's +101 (GameLogic fcn.10005f58, the flag 0x40
    of Loader.dll 0x10009e4e; World._pc_respawn_zone)"""
    g = S.Geometry(n)
    d = S.Data(n)
    doors, zones = mobile_doors(n)
    m = room_map(n, g, doors, zones)
    hides = {g.room.get(o) for o in g.room if 'hideout' in d.flags_of(o)}
    out = {}
    for r, z in m.items():
        v = g.rooms[r]
        nb = []
        for rec in v['nb']:
            far = rec['name']
            if far not in m:
                continue
            near_h, far_h = {}, {}
            for actor, role in ROLES:
                a = g.point(rec.get('doorin'), actor, exact=True)
                b = g.point(rec.get('doorout'), actor, exact=True)
                if a is None or b is None:
                    continue
                near_h[role] = [a[0], a[1]]
                far_h[role] = [b[0], b[1]]
            nb.append({'zone': m[far], 'costs': int(rec.get('costs', 0)), 'near': near_h, 'far': far_h})
        out[z] = {'room': r, 'x1': v['x1'], 'x2': v['x2'], 'floor': v['y'], 'nb': nb}
        if r in hides:
            out[z]['hideout'] = True
    return out


# a pass a script walks in two steps — the first step's GoTo ends at the near
# door's `<actor>_in`, the next step's GoTo passes the door: the ticks from
# that arrival to the enter's first update, {level: {(mobile door, zone):
# {role: ticks}}}. 214's bridge: the steering step (0x1003b1b9) walks him to
# topright/bridge's hotspot and hands over to the wheel's step (0x1003af18),
# which runs the tick after, its GoTo's first update the next and the pass's
# `enter` the one after — the arrival in 11525, the `enter` from 11528 on
# the original; a pass in one GoTo has it in the arrival's tick (his way
# back: 11759)
PASS_STEPS = {214: {('DoorBack', 'Zone03'): {'Rottweiler': 3}}}


def passes(n):
    """[(mobile door name, zone, far zone, component, near PC door, far PC
    door, {role: pass})] — a pass {'in', 'dx', 'dy', 'out'} or {'in',
    'enter', 'leave', 'out'}"""
    g = S.Geometry(n); d = S.Data(n)
    doors, zones = mobile_doors(n)
    m = room_map(n, g, doors, zones)
    zr = {z: r for r, z in m.items()}
    out = []
    for _pid, name, z, fz, comp in sorted(doors, key=lambda t: (t[2], t[1])):
        ra, rb = zr[z], zr[fz]
        rec = next(r for r in g.rooms[ra]['nb'] if r['name'] == rb)     # fcn.1004ca13
        din, dout = rec['doorin'], rec['doorout']
        per = {}
        for actor, role in ROLES:
            a = g.point(din, actor + '_in', exact=True)
            b = g.point(dout, actor + '_out', exact=True)
            nb = g.point(din, actor, exact=True)
            if a is None or b is None or nb is None:
                continue
            # the floor's ends as well: the walk along the near room's floor
            # stops at `<actor>_in`'s x, the far room's starts where the run
            # back to its floor puts him — `<actor>_out`'s x kept within the
            # floor line (fcn.10003454, 0x10003544-0x100035ba: x first at
            # `<actor>_out`'s y, `ox`, then y — +0x31 set)
            fr = g.rooms[rb]
            cx = min(max(b[0], fr['x1']), fr['x2'])
            p = {'in': a[1] - g.floor(ra), 'out': g.floor(rb) - b[1], 'xi': a[0], 'xo': cx}
            if cx != b[0]:
                p['ox'] = cx - b[0]
            # the route's movement comes up or down to the near door's
            # `<actor>` hotspot (fcn.1000901b, 0x1000ab8d), the pass's own
            # goes on to `<actor>_in` (fcn.10003130): `in` split there
            if nb[1] != g.floor(ra) and nb[1] != a[1]:
                p['nb'] = nb[1] - g.floor(ra)
            mb = tuple(nb) != tuple(a)          # the pass's walk to `<actor>_in` steps
            if actor in g.door_acts.get(din, ()):
                t1 = d.action_ticks(din, 'enter', actor)
                t2 = d.action_ticks(dout, 'leave', actor)
                if t1 is None or t2 is None:
                    continue
                p['enter'] = t1; p['leave'] = t2
                mid = 0 if mb else 1
            else:
                p['dx'] = b[0] - a[0]; p['dy'] = b[1] - a[1]
                mid = -1 if mb else 0
                if (p['dx'], p['dy']) == (0, 0):
                    mid = 1
            # the job boundaries (lap_model_s2.walk_span): each job of the
            # route and the pass is pushed with a first run in the tick the
            # last is done, and a movement is done in its last step's tick —
            # the walk to `<actor>_in` starts in the tick the route's
            # movement ends (`in` -1) and the straight movement or the enter
            # in the tick it ends (-1); the pass's next state waits a tick
            # after a job with no step (+1 where the straight has none, or
            # the enter follows no walk to `<actor>_in`: the leave's end,
            # then the run back pushed without a first run); the next
            # movement starts in the tick the run back ends (`out` -1)
            so = cx != b[0] or fr['y'] != b[1]
            p['jt'] = [-1 if mb else 0, mid, -1 if so else 0]
            # (a pass walked in two steps: PASS_STEPS)
            p['jt'][0] += PASS_STEPS.get(n, {}).get((name, z), {}).get(role, 0)
            per[role] = p
        out.append((name, z, fz, comp, din, dout, per))
    return m, out


# the actors placed where level.xml puts them — but 201's neighbour, whom the
# lesson's director moves (TutorialPC201), and 206's Olga, an object the
# neighbour's steps act on (`marvel`) with no script of her own on the PC
START_SKIP = {201: ('Rottweiler', 'Woody'), 206: ('Olga', 'Woody')}
START_OBJECT = {'Rottweiler': 'Rottweiler2', 'Mother': 'Mother', 'Olga': 'Olga', 'Woody': 'Player2'}


def starts(n):
    """[(object, component, {'zone', 'x', 'px'})]: per scripted actor its
    level.xml position — the zone of its room, x in px of the PC scene and
    its height against the room's floor line (the first walk comes down to
    the floor from there, fcn.10009177, as from a station's hotspot) — and
    Woody's (his x on the room's floor; the lessons of 201 and 206 place
    him themselves)"""
    g = S.Geometry(n)
    doors, zones = mobile_doors(n)
    zmap = room_map(n, g, doors, zones)
    lvx = S.canon.read('%s/nfh2/x/%s/level.xml' % (S.canon.ROOT, S.canon.pc_level(n)['folder']))
    out = []
    for rm in re.finditer(r'<room name="(\w+)"[^>]*>(.*?)</room>', lvx, re.S):
        for a in re.finditer(r'<(?:actor|object) name="(neighbor|mother|olga|woody)" position="(-?\d+)/(-?\d+)"',
                             rm.group(2)):
            role = dict(ROLES)[a.group(1)]
            room = rm.group(1)
            if role in START_SKIP.get(n, ()) or zmap.get(room) is None:
                continue
            out.append((START_OBJECT[role], role, {'zone': zmap[room], 'x': int(a.group(2)),
                                                    'px': int(a.group(3)) - g.floor(room)}))
    return out


def orders(n):
    """[(object, component, k)]: the level's actors in level.xml's order — the
    order the level's update runs their queues in a tick (212 on the original:
    the Mother's pass ends in 450 and the neighbour, listed after her, takes
    the stairs in that tick; his ends in 2033 and she starts in 2034)"""
    lvx = S.canon.read('%s/nfh2/x/%s/level.xml' % (S.canon.ROOT, S.canon.pc_level(n)['folder']))
    seen = []
    for a in re.finditer(r'<(?:actor|object) name="(neighbor|mother|olga|woody)"', lvx):
        role = dict(ROLES)[a.group(1)]
        if role not in seen:
            seen.append(role)
    return [(START_OBJECT[role], role, k) for k, role in enumerate(seen)]


def _rewrite(patches, key, want):
    """`key` set from `want` [(object, component, zone, value)]: in the patch
    that has it for the same object, component and zone, else a new patch
    appended; a patch whose key is not wanted any more loses it (and goes
    when nothing else is left in it)"""
    left = {(o, c, z): v for o, c, z, v in want}
    out = []
    for e in patches:
        st = e.get('set') or {}
        if key in st:
            k = (e['object'], e.get('component'), e.get('zone'))
            if k in left:
                st[key] = left.pop(k)
            else:
                st.pop(key)
                if not st:
                    continue
        out.append(e)
    for o, c, z, v in want:
        if (o, c, z) in left:
            e = {'object': o, 'component': c}
            if z is not None:
                e['zone'] = z
            e['set'] = {key: v}
            out.append(e)
    return out


def main(argv):
    write = '--write' in argv
    sys.path.insert(0, os.path.join(ROOT, 'runtime'))
    import pcprofile
    for n in [int(a) for a in argv[1:] if a.isdigit()] or range(201, 215):
        m, rows = passes(n)
        print('== %d  %s' % (n, ', '.join('%s=%s' % (r, z) for r, z in sorted(m.items(), key=lambda kv: kv[1]))))
        for name, z, fz, comp, din, dout, per in rows:
            print('  %-24s %s->%s  %-26s %-26s %s' % (
                name, z, fz, din, dout, '  '.join('%s %d' % (role[:4], pcprofile.s2_pass_ticks(role, 'walk', p))
                                                  for role, p in per.items())))
        if not write:
            continue
        p = '%s/levels/pc/Level%d.overlay.json' % (ROOT, n)
        ov = json.load(open(p))
        # each key rewritten in place — a patch it shares with the duration
        # tools' keys (pc_durations_s2.py, pc_durations_others.py) keeps them
        # — a new one appended, a gone one dropped
        patches = list(ov.get('patches', []))
        patches = _rewrite(patches, 'PCPass', [(name, comp, z, per)
                                               for name, z, fz, comp, din, dout, per in rows])
        patches = _rewrite(patches, 'PCApproach', [(name, comp, z, per)
                                                   for name, z, comp, per in approaches(n)])
        patches = _rewrite(patches, 'PCRoom', [(z, 'Zone', None, pr)
                                               for z, pr in sorted(rooms(n).items())])
        # (PCStart's `tick` — the tick of the actor's script's first GoTo where
        # it is not the second, read off the originals' runs — stays through a
        # rewrite of the positions)
        first = {(e.get('object'), e.get('component')): e['set']['PCStart']['tick']
                 for e in patches if 'tick' in ((e.get('set') or {}).get('PCStart') or {})}
        patches = _rewrite(patches, 'PCStart', [(o, c, None, v) for o, c, v in starts(n)])
        for e in patches:
            k = (e.get('object'), e.get('component'))
            if k in first and 'PCStart' in (e.get('set') or {}):
                e['set']['PCStart']['tick'] = first[k]
        patches = _rewrite(patches, 'PCOrder', [(o, c, None, v) for o, c, v in orders(n)])
        ov['patches'] = patches
        note = (" The door passes (tools/pcref/pc_walks_s2.py): PCPass on each Transition = per pawn the PC"
                " pass of the door pair it stands for — the near door's <actor>_in against the room's floor,"
                " the straight movement to the far door's <actor>_out (or the enter + leave ticks), the far"
                " floor against <actor>_out, the x of both hotspots, in px of the PC scene; PCApproach on the"
                " actors' stations and"
                " Woody's items = per role the PC object's <actor> hotspot x and its height against the"
                " room's floor (tx: the neighbour's move over the station's actions, their <translation>s; txt: after"
                " a tricked visit);"
                " PCRoom on each Zone = its PC room's floor line and <neighbor> records with"
                " the doors' <actor> hotspots, for the path finder's routes; PCStart on the"
                " scripted actors = their level.xml positions (zone, x, height against the"
                " floor), where the first walk departs from.")
        src = ov.get('source', '')
        i = src.find(' The door passes (tools/pcref/pc_walks_s2.py)')
        if i >= 0:
            # the note in its place (its own last words end it)
            j = -1
            for end in ("where the first walk departs from.", "for the path finder's routes."):
                j = src.find(end, i)
                if j >= 0:
                    j += len(end)
                    break
            if j < 0:
                j = src.find(' The ', i + 1)
            src = src[:i] + note + (src[j:] if j >= 0 else '')
        else:
            src += note
        ov['source'] = src
        json.dump(ov, open(p, 'w'), ensure_ascii=False, indent=1)
        open(p, 'a').write('\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
