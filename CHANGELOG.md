# Changelog

## Unreleased (WIP27, after 0.1.5-beta)

### WIP31 (2026-12-06, Gettysburg campaign phases: close in or stay out of range, see the assault through)
Server only. Marc (Culp's/Cemetery Hill, Culp's Hill, Pickett's Charge, day 4; four defeats): the AI attacked often
without firing, walked into fire range or charged and stopped under fire; its artillery was destroyed by his
stronger guns; it should have concentrated on one objective. On point 6 below: "an objective that looks empty may
hold units not seen yet: vary it with the general's temperament, let the assault be called off when the attackers
become too weak for the defence, or add brigades to the wave to make up for it."
Measured on battle-20261205-153509.jsonl (4 phases):
- 62-67 % of the infantry's losses in every phase were taken 420-1000 from the nearest enemy (out of its musket
  range, under his guns), where it spent 62-79 % of its time; 3-13 % of its time in musket range. Last orders there:
  column lines 25 %, model moves 18 %, rally 14.5 %, rotation 10 %.
- 8 assault columns: 3 cancelled at the charge line by the zone count, which saw 4,258 of about 12,000 men (only
  those within 710 of the contact point; front rank at 550 from the objective = 450-570 from the defenders); 5
  cancelled by the model, after which the brigades stayed where they stood.
- Pickett's phase: "balanced" general (role mixed: the AI held 1 of 4 objectives); Cemetery Hill empty and Cemetery
  Ridge 3,352 men at 4 min, 10-11,000 each at 24 min while the column gathered; our 4 guns against 6-8, all lost.

Changes:
- deadzone.py (new): a brigade standing in the open 420-1000 from the enemy for 60 s closes in (attack) when the
  local odds allow it for the temperament (1.6 - 0.8 x a), else steps back beyond 1150 or into cover; server
  rally/rotation/rest spots are kept out of the band; other server moves cannot send it back for 4 minutes.
- column.py: contact 650; in PREPARE the front rank closes to 260 from the defender it faces and fires, the
  charging rank follows 160 behind; the charge waits for the charging rank to close up (or the preparation time:
  doctrine 240 - 180 x a); the zone count takes the whole column (within 1200); TOO FEW: up to 4 fresh brigades
  within 1600 join before the cancel wait (restarted); "assault_column": {"add": [ids]}; a cancelled column (server
  or model) steps back out of range (beyond 1150 or into cover); the bold general's lock covers CHARGE and PRESS
  and is lifted when the column has become too weak for the defence (under charge_floor of its men).
- temperament.py: scenario role by victory points (the side with less than half of them attacks).
- rush.py (new): in the first 15 minutes an objective not ours with no enemy seen or last seen within 800 gets
  round(1 + 3 x a) of the nearest fit brigades at once (none under 0.35); defenders found beyond (0.5 + 0.8 x a)
  times its men: fresh brigades join (up to 7), else it is called off and steps back; "opening_rush": {"cancel": true}.
- attack_mass.py: wait_distance 1100 (was 700, inside the dead zone): brigades held for an attack wait out of
  the band.
- planner_server.py: the WIP31 pass runs in llm_plus (after the grand battery) and in full mode.
- outgunned.py (new): enemy batteries >= 1.5 x ours (and 2 more): our batteries in his range step out of it, no duel,
  out of the grand battery; free again while our assault prepares, charges or presses, or the rush runs.
- Prompt (column text, JSON schema), game_rules.md, strategy.md (old texts in server/old/*.2026-12-06.md),
  config.json (column keys, attack_mass.wait_distance, deadzone, rush, outgunned), docs/configuration.md, tests/test_wip31.py (15), the WIP16
  column test and the WIP26 held-attack test adapted (80 % of the column two ranks deep at the charge).

### WIP30 (2026-12-05: artillery fires over friendly units)
Server only. Marc: in the game friendly infantry does not block artillery fire. The server treated a friendly unit
across a battery's line of fire as masking it: it refused the battery's counter-battery and focus shots, moved
"masked" batteries sideways, and listed them under FIRE MASKED. Now a battery is never masked (fire.masker,
fire.ARTILLERY_MASKED = False to restore the old behaviour; assault.lane_blocked, prompting.lane_blocker and
spot_is_clear ignore artillery). Infantry fire is still masked by a friendly unit in front. game_rules.md and
strategy.md say so (old texts in server/old/*.2026-12-05b.md); tests/test_wip30.py, smoke test adapted.

### WIP29 (2026-12-05, Gettysburg days 1 and 2: assaults that fire, charge and press home)
Server only. Marc: "the server only walks its troops forward in an assault without deploying them to fire or
charge; a charge is called off very quickly at the first losses, so the AI hardly ever attacks. It must be faster;
it attacked the weak point but its assault failed. The rifled guns made no counter-battery fire; the smoothbores
could support the attack closer to the infantry. More decisive in attack, accepting losses to win an objective,
above all a bold general." Day 2 (bold general 0.75, WIP28): defeat, 15,018 of 25,399 lost against 4,111 seen.
Measured on battle-20261205-105901.jsonl and battle-20261204-161157.jsonl:
- The column walked 1,250 -> 550 from the objective in 150 steps with move orders, under fire, without firing; the
  model cancelled one at 750 (50 min).
- The charge of 6 brigades at 117 min was walked back 60-240 s later ("strike": "back"): strike.py registered every
  charge (the model's, the column's) as a strike to walk back. The column had ended at the charge: nothing pressed.
- Rifled batteries with an enemy battery in range: 27 and 90 states with a clear shot, 207 and 197 refused as
  masked (109 by our own batteries: 140-180 wide at 90 apart; 61 by infantry, the guard among them).

Changes:
- strike.py: only the server's own opportunity strikes walk back.
- column.py: steps 200 (doctrine 150-250); fire instead of walking on (enemy within 350); contact (400) ends the
  advance: PREPARE there, zone judged round the enemy met; doctrine prepare time 420 - 300 x a; after the charge a
  PRESS phase (charge again within 500, walk onto the objective; ends on the objective ours, morale < 0.3 or
  press_s); bold general (>= 0.65): the model's cancel refused until 30 % lost or morale near the cancel line;
  the smoothbore batteries go with the column, on the flanks just behind the front, firing within 300 of their
  spot (no re-limbering at every step); the grand battery keeps the rifled ones (column members are busy for it).
- grand_battery.py: spacing at least the widest battery + 30; the guard on the flank nearer the enemy.
- strategy.md (column steps, press, bold general, lesson), game_rules.md (column, strike, guard); old texts in
  server/old/*.2026-12-05.md; config.json; docs/configuration.md; tests/test_wip29.py (8), smoke and WIP28 tests
  adapted (the column presses instead of ending; the guard's place).
- Replayed (open loop) on the day-2 log: 0 errors.

### WIP28 (2026-12-04, Second Winchester: a grand battery that stays put, a general for the scenario)
Server only (the WIP27 DLL is unchanged). Marc's report on Second Winchester (the AI, South, attacks Winchester and
the Military Post; defeat, 16,828 of 17,781 lost against 9,250 seen; model Sonnet; WIP27 DLL with the 0.1.5
server): good flank attacks and a late massive charge, but far too passive, attacks very late, the charge stopped as
soon as he pulled back, and the artillery repositioned all the time, the batteries in each other's way, hardly
firing. His asks: keep a brigade to protect a grand battery and stop moving it; favour an aggressive general in
attack scenarios and a careful one in defence. Measured on battle-20261204-120413.jsonl:
- The plugin's schedule works (5 groups for the AI, times right), but startFormation is (0, 0): the entry point is
  now the units' own positions.
- The general was a random careful one (0.26, budget 27 %): assaults refused or cancelled for 3 hours; the only
  assault that contested Winchester (3:12, 3,101 against 2,618) was dropped at 3:20 "loss budget spent" (29 %),
  then four hours of losses on the defensive.
- At 4 min both towns (2,800 and 4,400 away) were OUT OF REACH ("do not march across the map, hold what you
  hold") though the AI held nothing: pocket.reach_max 2500.
- The grand battery gave 269 moves to 5 batteries, 108 to a spot more than 150 from the previous one (open-loop
  replay): line dropped when a spot became "exposed", new line up to 3,000 from the objective, target changes,
  spots recomputed from the batteries still on the way, the model's "unpack and fire" overridden next turn.

Changes:
- grand_battery.py: the line is kept until an enemy comes within min_enemy of it (or the target leaves
  retarget_reach); each battery keeps its own slot; a settled battery stays min_stay_s; a battery the model orders
  is left to it release_s (300) and its range_attack kept; hold_s 600; spacing 90; GUARD: an unsupported line gets
  the nearest free fit brigade 150 in front of it. Replay: re-sitings 108 -> 33 (5 new lines, 3 close-ins in 8.5 h).
- temperament.py: scenario_role / role_aggressiveness; planner set_role_temperament on the first state;
  doctrine.aggressiveness "scenario" (new default: middle of the role's range) and "random" drawn in the role's
  range (temperament.by_role, role_ranges). Replay: "attack scenario, bold general (0.78)". The LOSS BUDGET SPENT
  line now says that a winning assault in contact is not a new assault: follow the enemy onto the objective.
- pocket.reachable: reach_max only while the AI holds an objective.
- schedule.py: entry point from the units when start is (0, 0).
- strategy.md (lesson), game_rules.md (grand battery kept, guard; temperament by role); old texts in
  server/old/*.2026-12-04b.md; config.json; docs/configuration.md; tests/test_wip28.py (9), test_wip20 adapted.

### WIP27 (2026-12-04, Salem Church: plan the defence before the contact, know your reinforcements)
Plugin (one new class, one line in Snapshot) and server. Marc's report on Salem Church (the AI holds the church
against Sedgwick; defeat, 6,621 of 16,634 lost against 2,856 seen): the AI let him take good ground round the church
and fire from the woods on brigades in the open; his guns reinforced his weaker sector; the AI's reinforcements came
late and went into one assault only, not kept up. Measured on battle-20261204-091528.jsonl:
- The army reached the church in time (6,700 men within 500 at 30 min, the enemy within 800 at 41 min) but formed
  on the open crest: 45-56 % of its infantry on grass all battle; his infantry in forest rose from ~15 % to ~38 %.
  The church is open grass with woods 200-450 away on five sides. The line was redrawn at 49, 59 and 68 min.
- At 2 min the server said "HOLD: stay in your positions" and, for the church, "one steady brigade", with the army
  2,000 west of it.
- The AI did not know it would be reinforced: Early's division (~7,400 infantry, a battery, a wagon) came in at
  94 min at the south-east edge, 3.8 km from the church, on the Union flank. The church fell at 96 min. The
  newcomers were pulled north-west to form one column (ordered ~107, cancelled 112, relaunched 120, PREPARE 145),
  called off at 167 min "loss budget spent" while only retaking the church could save a draw.
- The game keeps the schedule in ReinforcementsController (Reinforcement.Data: side, fireTime against
  BattleLogic.BattleTime, isFired, startFormation, prefabUnits[].initData), read with the new tools/dllmeta.py.

Changes:
- Plugin: new Reinforcements.cs (Reinforcements.Describe: the AI side's groups from ReinforcementsController,
  fallback the mission's UnitActionMove objects; cached 5 s; logged when it changes), Snapshot.cs sends it as
  "reinforcements". The player's reinforcements are never sent. See plugin/INSTALL.txt.
- New schedule.py: REINFORCEMENTS EXPECTED (when, where, what, distance and march time to the objectives and the
  army, entering on the enemy's side or not) and PLAN WITH THEM (hold at low cost until they come, then strike
  together from where they enter while the line attacks).
- New key_ground.py: KEY GROUND round each objective held: per sector the near edge of the cover within 650, rifle
  range of the point, facing the enemy (guessed before he is seen), YOURS / BESIDE IT IN THE OPEN / ENEMY'S / EMPTY
  with the race (TOO LATE: do not go); before the contact, the open-point warning and the 650 limit.
- situation.py: posture OCCUPY (no enemy seen, infantry more than posture.occupy_distance from the objective the
  battle turns on), and OCCUPY advice in OBJECTIVES instead of "one steady brigade".
- temperament.py / goals.player_wins_now: the loss budget stops no assault while the player's victory is met right
  now (balanced or bolder generals; a careful one keeps his army).
- New history.py / history.md: HISTORY in the cached system prompt (curated note for Salem Church, a generic
  reminder for other battles).
- tactics.py FRESH ARRIVALS: from where they stand, not marched round. strategy.md (PLAN BEFORE THE CONTACT,
  reinforcements known in advance, KEY WOODS, one step back at most, a fresh brigade on the point, lesson),
  game_rules.md (OCCUPY, REINFORCEMENTS EXPECTED, KEY GROUND, budget when lost); previous texts in
  server/old/*.2026-12-04.md. config.json: schedule, key_ground, posture.occupy_distance.
- Replayed (open loop) on the Salem Church log: 0 errors; at 2.6 min the posture is OCCUPY and KEY GROUND names
  the woods east, south-east and north-east of the church (enemy guessed from the east); at 60 min it shows the
  north woods held by Bartlett and Brown and Wofford on the grass beside the south-east wood. Prompt +6 % (10,709
  chars per turn against 10,100) without the schedule, which adds about 700 chars while a group is due.
- Tests: tests/test_wip27.py (15).

## 0.1.5-beta (2026-12-02)

Nine work-in-progress builds (WIP18 to WIP26), each made after a recorded battle: Perryville, Iuka, Fredericksburg,
Parker's Crossroads, Stones River, Supply raid, Suffolk and East Suffolk. Details per build below.

Highlights:
- Installer: UGCW-Battle-AI-v0.1.5-beta-Setup.exe (Releases) or INSTALL.bat in the zip. It installs Python 3.10 if
  needed, finds the game (Steam, GOG), backs up the original Assembly-CSharp.dll, installs the modded DLL and the
  server, asks for the model (Claude Code, Ollama, OpenAI-compatible) and the main options (llm_plus / full staff /
  llm_only, dry run, general's temperament), and creates shortcuts: start the server, change the options,
  reinstall the DLL after a Steam update, restore the original DLL. Nothing is deleted: replaced files go to
  backup-<date>/. Sources in installer/.
- Doctrine: commander's temperament (doctrine.aggressiveness, "random" for a new general each battle), assault
  approaches chosen by the ground (approaches.py), attacks in mass with the odds checked (attack_mass.py), a grand
  battery that stands off until the infantry is in front (grand_battery.py), reserves sent to a held objective under
  attack (reinforce.py), early rotation (rotation.py), cavalry fighting on foot (cavalry_foot.py), recon riders.
- Plugin (Orders, Commands): a hold or range_attack order no longer takes a brigade out of its field work; a unit that
  once stood on the map stays controllable at the map edge. See plugin/INSTALL.txt to upgrade a 0.1.4 DLL.
- game_rules.md and strategy.md rewritten after each battle; previous texts kept in server/old/.

### WIP26 (2026-11-24, East Suffolk: guns stand off, where to attack, attacks in mass)
Server and texts (no plugin change). Marc's report on East Suffolk (the AI attacks the objective he holds behind a
stream, on a ridge, with field works; two phases, defeat, 17,067 of 17,284 lost against 2,383 seen): the guns
arrived well before the infantry, exposed; the AI attacked at the worst place (relief, stream, works); it traded
fire instead of closing to charge; it sent brigades one by one against a brigade further north. Measured on
battle-20261123-183845.jsonl:
- grand_battery.py put its line 1,000 from the objective at 3.8 min, before any enemy was seen: x 1,580-1,680, on
  the player's trench line (x 1,250-1,900); from 10 to 30 min 7 of 9 batteries were the units nearest the enemy,
  500-800 ahead of the infantry (infantry 1,100-1,500 from him). The band was measured from the objective, not from
  his line, and infantry cover was only a bonus in the score.
- The model never used the assault column. Its "attack" orders on Hawkins (1,300 men in InfantryTrench0, morale
  0.95-0.99) went to 1-4 brigades at a time from 418 to 1,326 away (42.9, 45.9, 48.8, 76.2, 90.1 min). Near Walton
  (1,750 men, west of the stream) the brigades came within 600 one or two at a time from 30.6 to 67 min: Walton
  lost about 25 men, the AI about 2,000 near him.
- The army attacked straight from where it stood (east): one stream to wade, works, the ridge.

Changes:
- grand_battery.py: STAND OFF. Every spot keeps 900 from known enemies and stays behind our infantry front unless
  two fit brigades stand in front of it (then 450 as before); rings run out to 3,000 from the objective; a line
  standing off closes in when a covered nearer one exists (at most every 120 s, no flip-flop); a battery already
  in the band but exposed is moved. The GRAND BATTERY line says when it stands off.
- New approaches.py: APPROACHES line (attacking an objective the player holds, plan not DEFEND/TRADE): sectors
  every 30 degrees on our side, the strip 1,500-350 from the objective walked every 50: streams waded, bridges and
  fords, field works within 250, height steps climbed, woods, enemy men seen; best two, worst, and the straight
  way from the army, with the start point for the assault column's "from".
- New attack_mass.py (llm_plus and full mode, the model's infantry attack / charge orders): odds 1.5 to 1 (2 to 1
  against works, half against a shaken target, none against one falling back), else the brigades wait 700 from
  him (ATTACK HELD line); brigades more than 350 apart in distance wait for each other (ATTACK FORMING, 180 s at
  most), then all go in the same turn.
- game_rules.md (GRAND BATTERY stand-off, APPROACHES, ATTACK HELD / FORMING), strategy.md (THE ASSAULT: choose the
  side, guns never lead, one blow at a time; lesson), LLM_PLUS_NOTE, config.json (approaches, attack_mass,
  grand_battery stand-off keys); previous texts in server/old/*.2026-11-24.md.
- Replayed (open loop) on the East Suffolk log: 0 errors in both phases; the battery line goes to x 3,140-3,400
  at 3.8 min (behind the infantry) instead of x 1,580-1,680, and closes to x 2,970-3,060 at 15 min as the
  infantry comes up; 12 attack orders held for want of men, the 45.9 min attack of four brigades on Hawkins
  launched together; APPROACHES at 5 min: best from the north-east, the straight way east crosses the stream into
  a work.
- Tests: 268 pass (+7 in tests/test_wip26.py).

### WIP25 (2026-11-23, Suffolk: map edge, guns in their works, garrison)
Server, texts and plugin (Commands.cs: recompile; the server part works without it). Marc's report on Suffolk (hold
Battery Fort; the player also wins by destroying its batteries Caskie, Dearing and Stribling; two phases, defeat,
13,568 of 13,960 lost against 2,227 seen). Measured on battle-20261123-132309.jsonl:
- All 23 units were on the field from the first state (no reinforcements). But units that reached the field's edge
  were taken for reinforcements walking in and got no order again: Hays - 1st BDE (330 men, morale 1.00) sent by
  the recon to x = -299.8 (field from -311.4) stood there from 34 to 113 min; Baker - 2nd BDE the same from 87 min;
  in phase 2 rally, rotation and model moves to z = 4,290-4,334 left Armistead, Benning, Anderson and Ferbee at
  z = 4,344, off the field from 73-90 min, shot down with no order reaching them (12 orders not sent).
- gunline.py ("batteries out of the woods") moved Dearing and Caskie out of their artillery trenches at 3.8 min and
  Stribling at 9.5 min; out of the works all three were shattered by 46 min (the fort fell at 47 min).
- The model sent infantry 12 times into the artillery trenches the guns had left ("no free work within 150");
  the fort's three infantry trenches stood empty for 13 minutes and again from 40 min (AI infantry in works 22 % of
  phase 1); the trench 1,300 west of the fort was never used. 10 brigades of 1,000 faced 10 of 1,750-2,000.

Changes:
- New edge.py (last pass, every mode): move destinations and waypoints 200 inside the field; a unit seen on the
  field before that stands within 120 of the edge with no order is walked back in (not in model-only mode); the
  server's own off-field flag is lifted for units seen on the field (the plugin's offField still counts).
- Commands.OnField (plugin): a unit that has stood inside the world bounds once stays controllable at the edge.
  The DLL in game-dll/ is Marc's WIP25 build (Orders.cs WIP24 + Commands.cs WIP25, checked: only the
  seenInBounds field added against the WIP24 build).
- gunline.py skips batteries in works; works_keep_filter drops every server move / pack / fallback for a battery in
  a work (morale 0.2+); the model's own orders still go through hold_works_guard.
- works.work_kind: "Artillery..." works take batteries only (FORTIFICATIONS says so, names the nearest battery).
- reinforce.py: garrison: once an enemy is seen within 3,000 of a held objective, its free works are manned by idle
  fresh brigades (works only).
- goals.protect_lines: PROTECT line for our units named in DestroyUnit goals.
- game_rules.md (artillery works, PROTECT, MAP EDGE, garrison), strategy.md (DEFENDING WORKS OUTNUMBERED, lesson),
  LLM_PLUS_NOTE; previous texts in server/old/*.2026-11-23b.md.
- Replayed (open loop) on the Suffolk log: 0 errors; no battery move from its work; InfantryTrench3 and 2 manned at
  3.8 min; 42 moves pulled inside the field.
- Tests: 261 pass (+6 in tests/test_wip25.py).

### WIP24 (2026-11-23, Supply raid: works, reserves, massed cavalry)
Server, texts and plugin (Orders.cs: recompile the DLL; the server fix works without it). Marc's report on the Supply
raid (hold the depot against three Union cavalry divisions; two sessions: interrupted at 95 min, 3,980 lost against
1,568 seen; defeat, 4,061 lost against 877 seen, depot lost at 68 min): the defence gave up its works easily, never
reinforced the attacked positions while brigades in other works did little, and Stuart's cavalry split its charge
over several units. Measured on battle-20261123-120147.jsonl (both sessions):
- Works: every "hold" (5) and "range_attack" (2+2) sent to a brigade in a work had it OUT of the work at the next
  state, at full morale (5th SC at 28.5 min; 6th SC, 2nd SC - 2nd BDE and 1st SC - 2nd BDE together at 51.4 min,
  when the model wrote "I keep the works"). Cause: Orders.Hold / Orders.Engage call CancelActions() first. The other
  departures from works were morale breaks.
- Reserves: the work on the depot itself (TentFortification1) stood empty from 45.7 min until the depot fell. It is
  a skirmishers' work: output_log shows "Fortify ...: no free work within 150 of 2413,5136" five times for 5th SC,
  2nd SC - 1st BDE and 6th SC (Tent and Farm works only ever held skirmish-kind units, the Infantry* works infantry).
  1st SC - 1st BDE (morale 0.90-0.95) held 645 away for 30 minutes; 2nd SC - 1st BDE (0.92-0.98) was taken as a
  wagon escort at 36 min and followed the wagon away.
- Cavalry: seven regiments arrived at 74 min. The raids sent them one per turn at Tidball or Martin (74.3 to 78.1),
  each alone ("taken" kept two regiments off one target in a turn); the recon sent four others to the map's ends;
  the model then split its charge at 79 min (three on Doster, three on Wyndham). Tidball counted as isolated
  because dismounted cavalry comes in the state as "Skirmish" and the raid guard looked for infantry only. The
  model's staging order of 73.3 did not protect the cavalry: on the quiet turns that followed it was "idle".
- Strikes: 1st SC - 1st BDE was sent at Davis (746 men, morale 0.99, kind Skirmish) at 37 min: 0.98 to 0.35 morale.

Changes:
- works.works_keep_filter (last word, every mode): no hold / range_attack for a brigade in a work. Orders.cs
  (WIP24): Hold and range_attack are ignored for a unit with a Fortification (log line), attack / charge still leave.
- New reinforce.py: an objective we hold with more enemy men within 800 than 1.2 times our fit men within 500 gets
  fresh infantry with no model order (or hold) from within 1,600: into its free works (nearest the attack first,
  "fortify" x, z), else to a post 180 in front; a brigade in a quiet work may move work to work; a fresh skirmish
  screen may fill a free screen work. RESERVE TO OBJECTIVE line. Runs in the WIP21 pass before the rotation.
- works.infantry_work: a work named Tent or Farm takes skirmishers only unless seen holding infantry; FORTIFICATIONS
  marks it "(skirmishers only: infantry is refused)" and names the nearest screen instead of a brigade.
- escort.py: no escort from within 900 of a held objective with enemies within 1,200; an escort there is released.
- cavalry.raid_orders: massed raids (one target per turn, every idle regiment that reaches it, far ones close up
  first, all charge in the same turn; one lone raid per turn otherwise); model orders of the last 4 minutes make a
  regiment busy (planner.model_clock); a steady Skirmish of 300+ men guards a raid target.
- cavalry.mass_cavalry_charges: the model's cavalry charges of one turn on targets 600+ apart are turned on the main
  target (most chargers, then the shakiest), for regiments within 1,500 of it.
- recon.py: one rider at a time (max_riders), never a regiment the model ordered recently or waiting with a raid.
- prompting.strike_ok: a steady skirmish-kind target is weak only with at most half the charger's men.
- game_rules.md (FIELD WORKS, RESERVE TO OBJECTIVE, MASS THE CAVALRY, escort), strategy.md (ONE BLOW, ONE PLACE,
  lesson), LLM_PLUS_NOTE; previous texts in server/old/*.2026-11-23.md. Also fixed a missing line break before
  WAGON ESCORT in game_rules.md.
- Replayed (open loop, recorded states and answers) on the second session: 0 errors; 5 reserve orders (the first
  at 49.5 min, 1st SC - 1st BDE to a post in front of the depot; a screen into the depot's Tent work at 58 min);
  16 lone raids (WIP23 code, same replay) become one raid of four regiments together; 1 model charge massed (79 min);
  3 recon rides instead of 11. First session: 0 errors, no reserve free (every brigade was already at the depot).
- Tests: 255 pass (+16 in tests/test_wip24.py).

### WIP23 (2026-11-22, Stones River battle log measured)
Server and texts only (WIP17 DLL). Measured on battle-20261122-134009.jsonl (both days; day 1: 3 phases, day 2:
107 min), with the WIP21 code that played it and the WIP22 code replayed on the same states and answers:
- 10 assault columns on day 1 and 2 on day 2, no general charge. Columns of 25 to 40 brigades taken across the map:
  at the charge line the median member stood 1,700 to 2,500 from the objective and the last tenth 3,400 to 5,000;
  1,600 to 3,100 of 40,000 men were within reach at 87, 132 and 136 min, 2,532 against 12,017 on day 2 (TOO FEW).
  The steps went on by timeout (150 every 150 s = the median infantry speed, so half the column fell back at every
  step). Day 1 phase 3: the column lost 5,400 to 5,900 men without reaching the charge line.
- A new "from" for the running column restarted it from the gather line (186 and 216 min, both in mid-advance).
- Marches within 500 of an enemy (outside the last 700): 651 of 1,637 long moves in phase 2, 414 of 1,393 in
  phase 3; all but 4 were server marches, nearly all the column's (1,008 column marches near the enemy were longer
  than 1,500: brigades crossing to a gathering spot far away). The WIP22 routes keep 500+ for 336 of the 651 in
  phase 2 but only 23 of 414 in phase 3, where the gathering spots themselves were in the fire: hence max_join.
- Batteries: median 2,777 / 4,038 / 1,945 from the attacked objective (phase 2, phase 3, day 2), within 1,600 15 %,
  1 % and 20 % of the time. Replayed with WIP22: a grand battery of 8 to 11 batteries 1,000-1,460 from the objective.
- Replayed with WIP22: no error in 387 states; 102 routed marches, 15 recon rides and 10 reports; on day 1 at 259 and
  262 min the relaunch was refused (39-40 % lost, balanced general).

Changes (column.py):
- Only fit brigades within `max_join` 1500 of a gathering spot join, `max_brigades` 16 at most (and 80 %).
- At the gather timeout (now 600 s) and at a forced step (now after 180 s, 150 per step), members still `straggler`
  700 from their spot leave the column as the reserve; fewer than 2 brigades left: dissolved.
- A new approach for the running column on the same objective is ignored ("kept: cancel first").
- A cancelled column steps back `cancel_back` 300 from its current line, not to the gather line.
- At the charge line, TOO FEW after `cancel_wait_s`: it still charges with `charge_floor` (0.75; doctrine 1 - 0.5 x
  aggressiveness) of the defenders' men.
- WIP22's step 200 / 120 s and gather timeout 480 s are withdrawn (faster than the infantry walks); step_tolerance 150.
- LLM_PLUS_NOTE and strategy.md (column) updated; previous doctrine in server/old/*.2026-11-22c.md.
- Tests: 239 pass (+4).

### WIP22 (2026-11-22, after Stones River in llm_plus)
Server and texts only (WIP17 DLL). Marc's report (two days; day 1: 3 phases, 274 min, defeat, 37,824 lost of 92,694
against 8,300 seen; day 2: 107 min, defeat, 11,042 of 50,158 against 880 seen) and output_log.txt (no battle log
jsonl this time: plugin lines only, counted per phase):
- Day 1: the AI followed the objective changes without regard to the field; its southern wing, placed to take the
  whole player line in the flank, marched straight to the objective along that line. Cause found in the code: in
  llm_plus the routes (routes.py) were never applied (add_routes ran in full mode only): every march was a straight
  line. Plugin log: 2,765 and 3,815 moves in phases 2 and 3 for 52 and 78 units, up to 99 moves for one unit.
- The guns stayed in the south while the main attack went in elsewhere.
- The assault columns took too long to gather and lost men while brigades crossed in front of the player's line to
  reach their spots; column members were sent their move again at every state (the game restarts the path).
- Day 2: the column was launched at 0, 7, 14, 50 and 61 min, cancelled at 30, refused at 34, 45, 78 and 87 (the
  model's own assessment): "take the objective" against "outnumbered" and "losing", nothing to decide between them.
- No flank attack, no scouting with the cavalry.
- Found on the way: goals.must_take matched the goal keys to the objectives by name prefix only, and the game's keys
  differ ("NashvilleTurnPikeEast" for "Nashville Pike East", "MaryesHeights_Fredericksburg", "TelergraphRoad_..."
  sic): MUST_ATTACK and ATTACK OR LOSE never showed at Stones River or Fredericksburg.

Changes:
- routes.py: Danger field from known enemies (fire range + 300, x4, x10 inside; batteries half; last 700 and first
  250 free; at most twice the straight time); add_routes now runs in llm_plus (after cavalry_foot) and again after
  WIP22 in full mode; 24 routes per turn. works.open_flank_points accepts a routed march (OPEN FLANK says "by a march
  round his line" and how to give the point to the assault column).
- New grand_battery.py: while an assault column runs, or the plan attacks, or (llm_plus) the player holds an
  objective he wins by holding and our infantry is within 3000, the fit batteries (not in works) are massed in one
  line 70 apart, 1000-1500 from it on the attack's side, on open ground with infantry in front, and fire on its
  defenders; those already in the band on open ground fire where they stand; a battery already marching to its
  spot is not sent the move again. column.take_guns false.
- column.py: known enemies for the gather clearance; no move re-sent to a member already marching to its spot;
  advance at 75 % in place (80), after 8 min (12), or at once when 6 % of the column's men are lost while gathering;
  steps of 200 (150), forced after 120 s (150).
- New temperament.py: COMMANDER'S TEMPERAMENT line (bold/reckless: objective first; careful: army first; balanced:
  one prepared assault at even odds where it strikes) with a loss budget (20 / 33 / 50 % at 0 / 0.5 / 1); budget
  spent and under 0.7: a new assault column is refused. doctrine.aggressiveness "random" draws a new general at the
  start and after every battle; apply_doctrine also sets column cancel_morale and cancel_wait_s, plan abandon_ratio
  and resume_ratio.
- New recon.py: fresh mounted cavalry left without orders scouts both ends of the enemy line every 5 minutes (700
  beyond, 300 towards his rear, 650 from every known enemy), watches 1 minute, RECON line with the reports.
- goals._same_objective: letters only, map suffix dropped, the goal's message first, close spelling, best match only.
- LLM_PLUS_NOTE (routes, grand battery, recon, faster column), game_rules.md (MARCHES, COMMANDER'S TEMPERAMENT, GRAND
  BATTERY, RECON), strategy.md (column gathering, lesson); previous versions in server/old/*.2026-11-22b.md.
- Replays (stub model, positions as played; Stones River has no log): Parker's Crossroads 333 states 0 errors, ATTACK
  OR LOSE in 58 of 78 calls (0 before the key fix), 6 routed marches, 8 recon rides and 5 reports; Fredericksburg
  2026-11-21 471 states 0 errors, 115 routed marches (15 left straight), grand battery in 41 turns (39 with no open
  ground in the band), 17 recon rides; Fredericksburg first session 315 states 0 errors, 55 routed marches.
- Tests: 235 pass (218 + 17 in tests/test_wip22.py).

To check in game: "Server (WIP22: grand battery, recon)" lines in the server console; marching brigades bending
round the enemy line (waypoints); GRAND BATTERY, RECON and COMMANDER'S TEMPERAMENT in the prompt; "Doctrine: a new
general for this battle" when aggressiveness is "random".

### WIP21 (2026-11-22, after Parker's Crossroads in llm_plus)
Server and texts only (WIP17 DLL). Measured on battle-20261122-092954.jsonl (second run from the autosave; defeat,
17,142 men lost against 6,705 seen; the first run ended in a draw after 52 minutes):
- 45th Tenn (#4083), 31st Ala (#4086) and the 3rd Tenn battery (#4081), 3,200 men, arrived at 41 min about 20 beyond
  the west edge and never entered: 17 move orders (model and server) reached them while they were off the field,
  each cancelled the game's entry march and they slid along the world bound to (-4117, -494). The off-field rule
  (discipline.offmap_orders) ran only in full mode.
- From 188 min the turns crashed whenever an enemy was in sight (TypeError in exchange._line_geometry: the two stuck
  brigades on the same spot made sorted() compare unit dicts): 94 of the last 96 states sent no order, and the model
  was not called from 186 to 254 min.
- Good three-sided assault at 51 min; the player's reinforcements (4 then 6 units, 8,000 to 11,500 men) marched in
  from the north alone from 62 to 71 min while the garrison of the crossroads stood 1,600 to 2,500 away; from 86 min
  the model read "outnumbered 0.6" / "2 to 1" and held the woods to the end.
- No AI supply wagon in this battle. The only battery on the field (5th Ky, #4051) stood in dense forest in 220 of 253
  states (70 % damage), median 630 from the nearest enemy; empty at 105 min. Brigades dry from about 150 min.
- Four AI units captured (after melee or routing); no player cavalry in this battle.

Changes:
- Off-field units (A): sanitize drops the model's orders to them, the unit table says ENTERING THE FIELD, and the end
  of every turn (llm_plus, llm_only) drops any order to them; the plugin's offField flag works without a terrain scan.
- Fix: exchange._line_geometry sorts on the projection only (the crash above).
- New detail.py (B): CONCENTRATE line when the enemy stands in groups 1000+ apart and one is beatable at 1.15 to 1
  (stars and morale counted) by the fit brigades within 2200 once a screen of 35 % of each other group's strength is
  set in cover; names the target, the attack brigades and the screen; kept between turns; "act this turn" when the
  groups close in. Replay: 62 to 71 min, on the marching reinforcements (1.13 to 2.04 to 1, 7 to 9 brigades, screen 3
  to 4).
- New ammo_economy.py (C): with no supply wagon alive, NO SUPPLY WAGON line (average left, driest units) and no
  ordered battery shot farther than 700 (model and server). The game fires by itself within range: no hold-fire order.
- New gunline.py (D): a battery 2 minutes in forest or dense forest while in action moves to the best open spot within
  600 (grass, road; scrub, wheat) with our infantry in front, 350+ from the enemy, within its range; once per 5
  minutes. Replay: #4051 would have left the dense forest at 11 min (to grass 400 away).
- New rotation.py (E, F): llm_plus early rotation (in contact under 0.55, 0.45 in cover: swap with a fresh brigade
  within 900, 2 per turn); in full and llm_plus, shaken units (under 0.45 or falling back) with enemy horse within
  800 and no steady brigade near go behind the nearest steady brigade; relief.rally_spot keeps 700 from enemy horse.
- New ratio.py (G): one force-ratio format in every prompt line ("you lead 1.6 to 1", "you are outnumbered 2.3 to 1",
  "even").
- game_rules.md (PLAN AND POSTURE, UNIT STATES, ARTILLERY, AMMUNITION AND SUPPLY WAGONS) and strategy.md (lesson);
  previous versions in server/old/*.2026-11-22.md. Config blocks detail, ammo_economy, gunline, rotation;
  relief.rally_cavalry_clear.
- Replays (whole log through the planner with a stub model, positions as played): Parker's Crossroads 333 states,
  0 errors (78 with the WIP20 code), CONCENTRATE in 3 of 78 model calls, NO SUPPLY WAGON in all, 8 battery moves out
  of the woods; Fredericksburg (2026-11-21) 471 states, 0 errors, 79 early rotations, 55 shaken units sent behind a
  steady brigade with enemy cavalry near, 166 battery moves (repeated: positions do not change in a replay).
- Tests: 218 pass (198 + 20 in tests/test_wip21.py).

To check in game: no order to units entering ("[UgcwAi] ... cross the border" warnings gone, reinforcements walk in);
"Server (WIP21: guns, rotation, rally)" lines in the server console; CONCENTRATE in the prompt when the enemy is
divided; a battery leaving the woods unpacks on arrival.

### WIP20 (2026-11-21 evening, after the second Fredericksburg session: Marye's Heights, then Telegraph Road and Prospect Hill)
Server and texts only (WIP17 DLL). Measured on battle-20261121-152149.jsonl (defeat, 63,594 lost against 29,415 seen;
the report's phase table worked: 6,142 / 32,801 / 24,651):
- Marye's Heights: enemy on 7 of 8 sides at nearly 3 to 1 from 404 min; five fresh brigades (6,357 men) were sent in
  between 406 and 443 min and ended with 2,688 men, all shattered or captured; the hill fell at 448 min.
- Telegraph Road (lost 640 min): from 703 min four cavalry regiments rode 6 to 7 km to retake it ("no enemy within
  1200": the 12 to 17 units seen there 15 minutes before were out of sight; RETAKE TARGET, STALEMATE and ASSAULT
  COLUMN all pointed at it); two were shattered on the way.
- 274 charge opportunities listed: 261 TOO FEW, 12 RECONSIDER, 1 PREPARE, 0 GO; 2 charges in 132 turns. AI infantry
  1.69 stars on average against 0.40; 35 cases of a fresh AI brigade with a shaken enemy brigade in charge range.
- At Prospect Hill the AI had 22 to 25 brigades (19,000 to 22,000 men, 1.4 stars) against about 16,000 (0.4 star) and
  read "outnumbered, so I hold" (global ratio 0.44 to 0.63) at every turn.
- cavalry_foot worked in game (11 "Mount N -> dismount", dismounted within one state) but never fell back: the
  regiments were remnants (25 to 40 % of their men) bleeding 3 to 5 men a minute at 400 to 460; 7 of 11 shattered on
  foot with morale 0.35 to 0.59.
- All four AI wagons were captured (345, 382, 605, 683 min); the last one stood 1.6 to 2.5 km from any brigade
  while three cavalry regiments rode at it for 20 minutes.

Changes:
- New pocket.py: OBJECTIVE ENCIRCLED (6 of 8 sides within 1300, 2 to 1, remembered enemies counted) with the way out;
  moves from outside into it are dropped. reachable(): an objective out of reach (2500, or half the time left at
  1.1 units/s) is no RETAKE TARGET, no ATTACK OR LOSE, no MUST_ATTACK slack; OBJECTIVES advice OUT OF REACH.
  OBJECTIVES strengths and the assault-column offer count enemies last seen there; the offer counts only the fit
  brigades within reach.
- Charges: STRIKE verdict (prompting.strike_ok: fresh charger, shaken/retreating target or guns/skirmishers within
  its charge range, no steady enemy within 250 of the target); stars count 10 % each in the zone (STAR_WEIGHT).
  New strike.py: in llm_plus/full the server orders strikes the model leaves out (2 per turn, 1 per brigade per
  10 min, never from works or with the last unit on an objective) and walks the brigade back after a minute.
- situation.local_advantage_lines: LOCAL ADVANTAGE near an objective (outnumbered overall, 1.3 to 1 there within
  1500, stars counted).
- New escort.py: enemy cavalry, skirmishers or running infantry (1.8 units/s+) within 1000 of a wagon: an escort
  (nearest fit brigade out of contact, infantry first against cavalry) stands 120 from the wagon on the threat's
  side; no escort near: the wagon drives to the nearest brigade; prompt lines WAGON ESCORT / WAGON IN DANGER.
- cavalry_foot: no dismount under 40 % of its men or at 2 to 1 within 600; on foot it leaves under 30 %, after losing
  15 % since dismounting, or at 2 to 1.
- Fix: prompting.artillery_risk_lines crashed when no clear spot was found behind a threatened battery (twice in the
  replay of this battle, WIP19 too).
- game_rules.md (OBJECTIVES, CHARGES, AMMUNITION AND SUPPLY WAGONS, CAVALRY), strategy.md (lesson); previous versions
  in server/old/*.2026-11-21.md. Config blocks pocket, strike, escort; posture sector_*; cavalry_foot keys.
- Replay of the battle (whole log through the planner with a stub model, positions as played): 0 errors; prompt
  lines OBJECTIVE ENCIRCLED 40 turns (Marye's Heights from 380 min), OUT OF REACH 27 (Telegraph Road from 669 min:
  the cavalry ride would not have been suggested), LOCAL ADVANTAGE 32 (Prospect Hill 580 to 680 min), STRIKE 24;
  13 of the model's moves into an encircled objective dropped (the 406 to 443 min reinforcements included); 36
  server strikes; escorts assigned to all four wagons (19, 48, 191 and 5 minutes before their capture); cavalry_foot
  7 dismounts and 10 rides back instead (the remnants that were shattered on foot now ride back).
- Tests: 198 pass (179 + 14 in tests/test_wip20.py + 4 cavalry_foot + 1 planner test, Wip20Planner).

To check in game: "Strike: X charges Y" and "Escort: X guards wagon" in the server console; that a struck brigade
walks back; wagons kept behind brigades; OBJECTIVE ENCIRCLED lines and dropped moves ("Pocket: move of ...").

### WIP19 (2026-11-21, after Fredericksburg in llm_plus, two phases, left during the second)
Server and texts only: the WIP17 DLL is enough (the `mount` command and the `mount` / `canDismount` fields were
already in the plugin; never used until now: check "[UgcwAi] Mount" lines in output_log.txt).

Measured on the battle (log battle-20261121-100603.jsonl):
- The report said 50,819 men lost (k/d 0.18). At the end of the Prospect Hill phase the game took Jackson's 51
  units (40,765 men) off the map; they were counted "gone". Real losses: phase 1 (192 min) about 9,370 against
  6,100 seen, phase 2 (118 min) about 1,680 against 3,000 seen; k/d about 0.83.
- The battle was saved and left 118 min into the Marye's Heights phase; it was scored "draw", 1 point, with the
  rule applied to the false losses.
- 19 cavalry brigades stayed mounted in 100 % of the states (canDismount true): 5,566 of the 9,134 men of phase 1.
  W.Lee 1st, out of ammunition from 58 min, was ordered 8 times to the wagon: 7 times the move became a 25 s
  fallback (needs_rest), which pushed it 2.7 km south, away from the wagon. No cavalry regiment gained ammunition.

- CAVALRY ON FOOT (new cavalry_foot.py, modes full and llm_plus): mounted cavalry losing men to enemy foot within
  that enemy's range dismounts at once on cover ground (Forest, DenseForest, Fortifications, Wheatfield); in the
  open, shaken, short of ammunition or near mounted enemy cavalry it rides back instead. On foot, when morale (0.45),
  ammunition (0.12), losses (8 % in 60 s), enemy foot within 200 or melee force it out: a 20 s fallback on foot,
  then "mount", then a ride to a wagon (ammunition under half) or 600 straight back, then 2 minutes without a new
  dismount. Quiet for 2 minutes: it remounts. A long move given on foot waits for the remount; a fallback given
  on foot is cut to 20 s and followed by the remount and the ride. Other orders for a brigade in the routine are
  dropped (a charge once back in the saddle wins). Charging, raiding and assault-group cavalry is left alone.
  Commander.cavalry_foot_pass runs last (llm_plus: after the WIP18 tail; full: after discipline). CAVALRY ON FOOT
  line in the prompt; counters "cavalry_foot: ..." in the stats. Replay of phase 1: 24 dismounts (all in woods),
  17 fallbacks on foot then remount and ride, 6 quiet remounts, 8 rides without dismounting, no refusal (mount
  state simulated, see tools/cavalry_foot_replay.py).
- REST MOVES (prompting.rest_move): a move of a unit that needs rest or has under 0.15 ammunition, into a wagon's
  supply range or ending 150+ farther from the nearest enemy, stays a move (was a 25 s fallback, or a range_attack
  within fire range). Fredericksburg's model answers: cavalry moves kept 16 -> 23 of 39, "orders replaced by
  fallback" 9 -> 2.
- REPORT OF CHAINED BATTLES (report.py): own units alive at a phase end that leave the state, or 5+ units (and 30 %
  of those present) leaving at once, or units leaving in the first three states, are "withdrawn", not lost (a
  brigade seen routing or broken before it left is still lost). phase_losses and own_units_withdrawn in the
  report, "Losses by phase" in its text. Fredericksburg replay: 11,048 lost (was 50,819), k/d 0.83.
- A chained battle left more than mission.phase_left_after_s (180) after a phase end is "interrupted" (0 points),
  not scored with the earlier phase result.
- fix_scoreboard.py --interrupted "ENDED[=battle log]": corrects such an entry (and its losses from the log).
  Fredericksburg: draw 1 point -> interrupted 0, own losses 50,819 -> 11,048, k/d 0.18 -> 0.83.
- Doctrine: game_rules.md (CAVALRY: ON FOOT UNDER FIRE, out of ammunition), strategy.md (carbine cavalry holds on
  foot; CHAINED BATTLES; Fredericksburg lesson). Previous versions in server/old/*.2026-11-17.md.
- Tests: 179 pass (155 + 17 in tests/test_cavalry_foot.py + 7 in Wip19Fredericksburg, test_smoke.py).

To check in game: "[UgcwAi] Mount N -> dismount" then "dismounted" within one or two states; a fallback accepted
on foot; "Cavalry reflex (on foot / remount)" lines in the server console.

### WIP18 (2026-11-17, after Perryville and Iuka in llm_plus, two defeats)
Server and texts only: the WIP17 DLL is enough.

Measured on the battles (log of 2026-11-17 13:00):
- Perryville (k/d 0.64): the player wins by holding the crossroads. From 63 min the prompt said DEFEND (force
  ratio 0.75), STALEMATE said attack, the charge count said TOO FEW: the model held the woods to the end. 7,800 fresh
  men waited 700-900 north of the crossroads; east of it, beyond a river fordable everywhere, nobody. The assault
  column's west gather line, chosen at 0 min, lay 400-600 from the player's brigades in the woods.
- Iuka (k/d 0.13): the three brigades started in the three works; the first order marched them out (no IN WORK
  note, no FORTIFICATIONS block when every work was held, posture ATTACK with no enemy seen). Back in, they were
  pulled out by the server's fallbacks: 10-15 minutes in a work per brigade. Both batteries broke in about three
  minutes at 480 from enemy foot with friendly infantry 40-300 away. Four cavalry regiments in reserve all battle.

- FIELD WORKS: "IN WORK" in the unit notes; the FORTIFICATIONS block lists held works too ("it stays there");
  needs_rest and the rallies leave a brigade in a work where it is (it is not replaced by a fallback, and
  "fortify" is never replaced either); llm_plus: a move or fallback of the model for a brigade in a work within
  1,200 of a held objective is dropped unless its morale is under 0.2 or enemy men within 400 outnumber it 3 to 1
  (works.hold_works_guard). Doctrine in strategy.md (FIELD WORKS).
- POSTURES: no enemy seen and every objective held -> "HOLD" (was ATTACK). The player wins by holding an objective
  you do not hold (battleGoals, CaptureObjectivePoint in the Victory entry; goals.must_take) -> "ATTACK OR LOSE",
  whatever the force ratio; the charge verdict then turns a TOO FEW short by less than 25 % into PREPARE
  (prompting.zone_verdict, shared with the assault column). Doctrine in strategy.md (ATTACK OR LOSE). The hidden
  mission timer is still not given to the model.
- OPEN FLANK block (works.open_flank_points): points 900 from the objective, on its flank or rear (70 degrees and
  more from the side facing your army), passable (shallow water included), no enemy within 700, with a fresh
  brigade whose straight march keeps 400 from the enemy; one per side. On Perryville at 25 min: 5,377-5,408,
  2,309-2,542, the player's right flank, Donelson 1,553-1,748 away.
- ASSAULT COLUMN: a group's gather line steps back along its approach (100 at a time, up to 600) until no visible
  enemy is within 700 of its spots; the advance starts from the farthest line, every group together. Perryville:
  the west group would have gathered 600 farther back.
- BATTERIES UNDER SMALL-ARMS FIRE (battery.fire_retreat_orders, llm_plus): enemy foot within 550 and a loss of 3 %
  of the battery's strength within 75 s or morale under 0.75, or enemy foot within 500 with no friendly brigade
  between them: the battery moves 300 back (away from that enemy, leaning towards the friendly infantry), whatever
  its order, at most once per 2 minutes. Iuka replay: Wade at 28.7 min (broke at 31.6), Clark at 38.3 (broke at 43).
- CAVALRY RAIDS: RAID TARGETS in the CAVALRY block (enemy batteries, wagons, generals with no steady infantry within
  250 and no stronger mounted cavalry within 500); when the straight ride passes within 300 of his infantry, a
  turning point 500-1,100 beside the target is looked for ("ride round to x,z first"). llm_plus: fresh cavalry the
  model leaves without an order rides round, then charges (one charge per regiment every 10 minutes).
- llm_plus note updated (the new exceptions); game_rules.md UNDER SMALL-ARMS FIRE; strategy.md RAIDS.
- Tests: 155 (7 new).

## 0.1.4-beta (2026-11-15)

Seventeen work-in-progress builds (WIP1 to WIP17), each made after a recorded battle: Shiloh, Gaines' Mill, Cold
Harbor, Malvern Hill, Kettle Run, Thoroughfare Gap, Second Manassas, Crampton's Gap, South Mountain, Antietam. The
detailed notes of each build, with the measurements that motivated it, follow this summary.

Highlights
- Three command modes (config.json): `llm_plus` (default: the model's orders plus a few staff reflexes:
  counter-battery, rally on high ground, lone batteries pulled back, unpacking, assault column), `llm_only` (the
  model alone, for testing) and the full system (the server plans, relieves, reinforces and charges).
- Doctrine for the model: game_rules.md (what the game really does: cover curve, altitude, morale recovery,
  charges) and strategy.md (cohesion, the line and the ground, assault column, envelopment, reinforcements, river
  defence, field works), read again at every planning pause; previous versions kept in server/old/.
- Charges: zone count within 600 of the target (own and enemy men, enemy morale, fresh enemy reserves nearby) with
  a verdict GO / PREPARE / TOO FEW / RECONSIDER, calibrated on the game's own AI; paired charges of veterans.
- Assault column (column.py): 80 % of the fit infantry gathered at 1,250 in two ranks, a synchronized advance by
  steps of 150, fire preparation at 550, then the charge; one group per approach point for an envelopment.
- New prompt blocks: FORCE BY SECTOR, EXCHANGE BY GROUND and FLANK THREAT (exchange.py), REINFORCEMENTS,
  COUNTER-BATTERY, CROSSINGS (fords and bridges with the nearest reserve) and FORTIFICATIONS (works.py).
- Artillery: batteries really move (the game cancelled every AI battery move until WIP6), limber and unlimber,
  unmask their line of fire, counter-battery fire by rifled guns and smoothbores, canister when infantry closes.
- Field works: new `fortify` order, the same call as the player's right click on a work's shield.
- Skirmish screens (`detach` / `recall`), withdrawal and preservation of a lost battle (withdraw.py), fire
  discipline and focus (fire.py), marches (march.py), cohesion of the army, unseen-fire reflexes in the plugin.
- Scoring: chained battles (several phases) give one report and one scoreboard entry; fix_scoreboard.py repairs
  older scoreboards (dry runs, phases, loading artefacts) with a preview and backups, nothing deleted; rescore.py
  rebuilds the history from the reports.
- Plugin: Commands.cs, UnitExtras.cs, Reflexes.cs, TerrainScan.cs, Snapshot.cs and the new SnapshotStatus.cs and
  Runner_Update_body.cs; see plugin/INSTALL.txt for the upgrade steps from 0.1.3.
- Tests: tests/test_smoke.py, 148 synthetic battles and checks, no game and no model needed.

Detailed notes by build

### WIP17 (2026-11-15, after Antietam in llm_plus, 3 phases, defeat)
Server, texts and two plugin classes (UnitExtras, Commands). DLL WIP17 built by Marc (md5
cadeb969fd6b4940fb7948be95179ea8): against WIP13 only Commands.Execute, UnitExtras.Write and WriteRoot changed, plus
UnitExtras.Fortify and ActiveWorks (FortificationsManager.activeFortifications is private: read by reflection).
The WIP17 server also works with the WIP13 DLL (no "fortifications" in the state).

Measured on the battle (log ebc94665): 703 fortification cells, never more than 3 AI brigades in them; at 300-352
min 10-12 fresh AI brigades (15-18k men) out of contact while the middle bridge was empty and the Stone Bridge was
held by Toombs alone (captured); a rifled battery had an enemy battery in range in 757 states, a smoothbore in
1277, and the model gave 30 + 44 fire orders at infantry while the server fired counter-battery 8 times; the
battle was scored as three battles (draw at 14:50, draw at 15:54, defeat at 16:38).

- FIELD WORKS. Plugin: {"cmd": "fortify", "id": N, "x": X, "z": Z} = the player's right click on a work's shield
  (GOAP.Planner.TakeFortification): the brigade marches into the free work nearest X,Z (within 150), or without
  x/z the nearest within 400; the state carries "fortifications" (position, hp, free, occupant, side) and
  "fort": true on a unit in a work. Server: the command in the schema and the order checks (infantry not in a
  work), FORTIFICATIONS block (free works within 1,200 of a held objective or a brigade, nearest brigade), doctrine
  in strategy.md (FIELD WORKS).
- CROSSINGS block (new works.py): each ford or bridge within 2,500 of an objective or with the enemy near: our men
  within 700, enemy men within 1,000, THREATENED AND EMPTY / OUTNUMBERED / contested / held, the nearest fresh
  brigade out of contact, and the total of the reserve. Doctrine in strategy.md (DEFENDING A RIVER). Replayed on
  the battle: at 310 and 340 min the middle bridge shows THREATENED AND EMPTY (5,358 enemy men) with a reserve
  brigade 1,063-1,318 away, 18-19 fresh brigades out of contact.
- COUNTER-BATTERY: rifled guns duel unless enemy foot or horse is within 350 (was 500); smoothbores duel too,
  unless it is within 400. COUNTER-BATTERY block (our batteries with an enemy battery in range: 253 of 457 states
  on the battle). In llm_plus a rifled battery ordered at infantry or cavalry farther than 800, while an enemy
  battery is in its range, fires at the battery instead. game_rules.md and the llm_plus note updated.
- CHAINED BATTLES: a "Mission finished" end (resultKind "mission") no longer closes the battle: the server logs a
  phase_end event and keeps the battle, its memory and its report; one report at "Battle finished", with
  "phases". A battle left after a phase (new map, disconnect) is scored with that phase's result. A map open
  under a minute with no losses and no game result is not recorded. "mission.merge_phases": false restores the
  old behaviour.
- fix_scoreboard.py merges the phases already recorded: entries whose report has game_result_kind "mission" are
  folded into the next entry of the same model within 4 hours (its result and points, losses summed, "phases",
  "merged_from"); the phase entries move to "merged_phases", their report files get "merged_into" (originals
  copied to reports/backup-<date>/), loading artefacts move to "excluded". Preview by default, --apply to write,
  --no-merge-phases to skip. rescore.py follows "merged_into". On the current scoreboard: Second Manassas (2
  phases) and Antietam (3 phases) become one defeat each, the 3 draws were all phase ends; 27 entries -> 22.

### WIP16 (2026-11-15, after Thoroughfare Gap in llm_plus, 11:42, defeat k/d 0.29)
Server and texts only; the DLL is the WIP13 build (md5 342968e8c30216a2c7ebd9ee1418363d).

Measured against the game's own AI on the same map (dry run 2026-11-13 14:31, victory): the game AI closed in from
3-4 sectors from 29 min, had 4-7 brigades within 900 of the Gap at 49-62 min, 4-6 directions, 13 melees in the
hour, took the Gap at 62 min (2,805 enemy losses for 1,556 at 60-90 min). Sonnet: 15,800 men against 10,300 seen
at 36-47 min (1.5 to 1) but no brigade within 900 yet; never more than 4 brigades near the Gap (2 or fewer after
68 min) while the player's 8-9 brigades (11,000-15,000 men) stood there; one melee in the battle. Law 1st and 2nd
arrived at 66 min 1,550 behind the line on the player's flank, faced 3-5 brigades alone and were captured while
Wilcox, Corse, Benning, Drayton and Hunton (morale 0.9-1.0) were out of contact.

- New column.py, ASSAULT COLUMN (Marc's design), run by the server in llm_plus mode when the model sends
  "assault_column": {"objective": ..., "from": [[x, z], ...], "go": true} (or {"cancel": true}):
  80 % of the fit infantry (morale 0.6+, stamina 0.5+), skirmishers, cavalry and up to two batteries per group;
  one group per approach point (two or three = envelopment); gather 1,250 from the objective in two ranks (the
  biggest brigade(s) in front to take the fire, the charging rank 160 behind, skirmishers 260 out on the flanks,
  cavalry 450 behind, guns on the flanks firing); advance by steps of 150, every group on the same line, the next
  step when 80 % have closed up (forced after 150 s); at 550 the front rank and the guns fire until the zone count
  is GO (at most 5 min), then every unit with morale and stamina 0.5+ charges the nearest enemy. Cancelled by the
  model, when the column's morale falls under 0.45, or after 3 min of TOO FEW / RECONSIDER at the charge line
  (back to the gather line). The model's fallback orders still apply to its members.
  ASSAULT COLUMN possible line when the fit infantry outnumbers the enemy seen within 1,200 of an enemy
  objective by 1.5 to 1 (in llm_only it points to the doctrine instead). Replayed on the 11:42 battle: offered at
  27 min and at 39 min (1.9 to 1).
- REINFORCEMENTS block: brigades that arrived in the last 30 min, 800+ from the army, enemy within 1,000, with
  the fresh brigades out of contact that could join them. On the 11:42 battle: Law flagged at 66 min.
- strategy.md: ASSAULT COLUMN step by step (so that the model can do it alone in llm_only), ENVELOPMENT, and the
  REINFORCEMENTS rule under COHESION. The MODEL-PLUS note documents "assault_column"; the answer schema has it.
- Tests: 143 pass (a walking simulation checks that groups with brigades twice as slow reach the charge line
  together, two ranks deep).

### WIP15 (2026-11-15, after Crampton's Gap played by the model alone, 2026-11-14 18:15)
Server and texts only; the DLL is the WIP13 build (md5 342968e8c30216a2c7ebd9ee1418363d).

Measured: same map, similar army (about 14,000 men). Full system (11-14 07:45): 791 orders (673 server, 455 moves),
11,842 lost, 5,166 enemy seen, k/d 0.44, exchange 0.35 at 90-120 min and 0.14 at 120-150. Model alone: 306 orders
(94 moves, 100 holds), 9,953 lost, 5,140 enemy seen, k/d 0.52, exchange 0.87 and 0.52. At 57 min the model charged
Hayes (1,578 men, morale 0.25) with 6th Va and 61st Va (2,079 men, one at 0.55) while Barton, Ferrell, two
batteries and then Wright (about 6,500 steady men) stood within 300: 2,500 men lost in four minutes; it followed
WIP12's "a fresh brigade charges a shaken target alone". From 57 min the enemy massed 6,500-6,600 men on one
flank against 3,200 then 1,300, while 3-4 brigades stayed on the other.

- Charges (Marc's rule, "charge sparingly"): prompting.charge_zone counts the 600 m zone around the target (your
  men vs the enemy's, the enemy morale there, fresh enemy brigades in reserve 600-900 away and not engaged) and
  gives a verdict: GO, PREPARE (wear the zone down by fire and guns first: zone morale 0.6+), TOO FEW (fewer men
  than the enemy in the zone; three quarters suffice once the zone morale is under 0.4), RECONSIDER (fresh
  reserve). CHARGE OPPORTUNITIES shows the count and the verdict. All the server's automatic charges (single and
  paired) go in only on GO (engage.charge_zone_check); WIP12's "a broken target needs no clear support" is gone.
  Checked on five logs: the game AI's winning Thoroughfare Gap gets GO on 27 target-slots (its 14 melees started
  at zone morale 0.30 and 0.86 of the zone's men, medians), Sonnet's battles almost none (outnumbered or losing
  the exchange). game_rules.md: CHARGE SPARINGLY replaces WHO MAY CHARGE; strategy.md: CHARGE WHILE FRESH, BUT
  PREPARED.
- FORCE BY SECTOR block (exchange.force_lines): your infantry and cavalry vs the enemy seen in the three thirds
  of your line, OUTNUMBERED flags, and a hint to shift a brigade from a quiet third to the outnumbered one.
- New mode llm_plus (config "llm_plus": true, the shipped default; "llm_only" still wins when set): the model
  commands, the server adds only counter-battery fire for rifled batteries left without an order, the rally of
  brigades under 0.3 on high ground, lone batteries pulled back behind the infantry, battery unpacking, and the
  plugin's facing / bracing / safety / cavalry reflexes (the unseen-fire reflex is off). No plan, assault,
  relief, replacement, reserve, withdrawal, fire focus, placement, cover, cohesion, routes or formations. The
  prompt gets a MODEL-PLUS MODE block; reports carry "mode" and the label "<model> (llm plus)". Replay of the
  model-alone battle in llm_plus: 22 server orders in 158 min (11 rallies, 6 counter-battery, 5 battery pull-backs).
  For the full system set "llm_plus": false. Tests: 138 pass.

### WIP14 (2026-11-14, after South Mountain, 09:14, full system, defeat k/d 0.29)
Server and texts only; the DLL is the WIP13 build (md5 342968e8c30216a2c7ebd9ee1418363d).

Measured in that battle: in two 600 m squares of meadow and wheat east of the objective, facing the player's
woods, the AI lost 5,488 men against 498 seen (11 to 1); the 18 brigades sent there were all server moves (120
replacements and 66 reserve commits between 45 and 130 min). Four batteries were lost with no enemy seen within
600 two minutes before and no steady infantry within 520-1,700; enemy brigades stood beyond the ends of the line
in 44 states from 90 min on; the prompt only warned of enfilade fire once it had started.

- New exchange.py:
  - ExchangeTracker: own losses and enemy losses seen per 600 m sector over the last 10 min (exchange.sector,
    window_s). A sector is LOSING at 200+ men lost and 2+ to 1 (min_losses, losing_ratio).
  - A losing sector on open ground with better cover within 800 behind is a trap: no replacement (relief), no
    reserve commit, no objective post (tactics.hold_line) goes into it; its brigades in the open are pulled back
    to that cover (pull_back, 3 a turn, not on an ATTACK plan; the model's own orders are never replaced).
  - Prompt: EXCHANGE BY GROUND (your ground and his for each contact where the ground is against you, with the
    game's cover factors), LOSING SECTORS, FLANK THREAT (enemy beyond an end of the line, enemy foot or horse
    within 800 of a battery with no steady brigade within 300). Shown in llm_only too, as information.
  - Flank watch: the nearest free healthy brigade (morale 0.7+, out of contact, within 1500) is sent beside the
    threatened end of the line, facing the threat; a lone battery whose threat is still 350+ away falls back 150
    behind the nearest steady brigade.
- game_rules.md: COMPARE BOTH GROUNDS (cover section), FLANK THREAT.
- Replay of South Mountain through the server: hot zone flagged in 74 of 89 states (45-130 min); 91 brigades
  pulled back to cover, 58 replacements and the reserve commits kept out of losing sectors; on the real states the
  flank watch gives 9 flank refusals and 30 battery pull-backs (after 120 min usually no free brigade left).
  Tests: 134 pass (Wip14ExchangeAndFlanks).

### WIP13 (2026-11-14, after the Second Manassas battle of 2026-11-13 19:15-20:55, two phases)
- New `llm_only` switch (config.json, default false): the model commands alone, for testing. The server only
  validates and forwards its orders, plus the unpacking of a battery whose march ended; the plugin's reflexes are
  off; the system prompt gets a MODEL-ONLY MODE block and the state no longer shows the server's plan, assault,
  rotation or reflex blocks. Reports carry "llm_only": true and the scoreboard keeps them apart
  ("<model> (llm only)" in by_model).
- game-dll/Assembly-CSharp.dll is the WIP13 build (md5 342968e8c30216a2c7ebd9ee1418363d). Checked against
  WIP12: only UgcwAi.TerrainScan differs (CoverCurve added, field TerrainCoverPoints, Build / .cctor /
  SampleCurve changed, 7,756 methods, none removed), plus two 28-byte compiler array helpers, one of them left
  over from a second compile and unused (harmless).
- Plugin TerrainScan: the game's cover curve (UnitPreference.coverCurve) is sampled, sent with the terrain and
  written to the game log ("[UgcwAi] Cover curve"). Measured damage taken (grass = 1): no cover / water / cavalry
  1.35, wheat 0.63, forest 0.49, dense forest 0.46, fortifications 0.42 (J&P correction 0.1 - 0.15 c up to
  c = 0.53 included). game_rules.md cover rules now use these figures.
- Staff work after Crampton's Gap (2026-11-14 07:45, full system, defeat k/d 0.44) and Second Manassas:
  - Counter-battery (fire.counter_battery*): a rifled battery with no enemy foot or horse within 500 fires at the
    nearest enemy battery in range (the three Parrotts never fired at the enemy guns seen in range in 211 states).
  - Cover holds (relief.cover_retreat_morale 0.3): on a DEFEND/TRADE plan a brigade in forest, dense forest or
    fortifications is pulled back only under 0.3 (was 0.5). The reserve commit leaves alone a brigade in
    fortifications or in woods within 800 of an objective you hold (relief.cover_hold_objective).
  - Rally on high ground (relief.rally_*): a brigade under 0.3, after its first critical fallback or once out of
    contact, moves to the highest passable ground 300-600 behind it (morale regenerates up to x1.6 there).
  - Isolated brigades (cohesion.support_*): on a defensive plan an isolated brigade holding cover, or in contact
    with morale 0.5+, is not recalled or pulled back alone: the nearest free healthy brigade is sent beside it.
  - Paired charge (engage.pair_*): two brigades of 2+ stars, morale 0.8+, stamina 0.7+, within 500 of the same
    enemy infantry brigade, with 1.3x its men (2x in fortifications) and at most one steady brigade beside it,
    charge it together (front and flank preferred), also when they were trading fire.
  - Replay of Crampton's Gap through the server: 14 counter-battery volleys in the first hour, 42 brigades kept in
    cover, 11 rallies on high ground, 31 isolated brigades kept in place, 4 paired charges (a replay without the
    game's reaction: the counts show the rules work, not the result).
  - game_rules.md: COUNTER-BATTERY, PAIRED CHARGE, ISOLATED ON GOOD GROUND, cover exception and rally in PULLING
    BACK. The report always carries "llm_only"; the server prints the mode and the config path at start.
- Measured in that battle (2026-11-13, phase 1 + 2, plan DEFEND throughout): 2,827 server orders against 249 of
  the model; the AI line left the fortifications and woods west of Stony Ridge between minutes 60 and 95 (reserve
  commits and cohesion pulls towards the centre, all server moves); 177 pull-backs of infantry standing in
  forest, fortifications or wheat at a median morale of 0.49 (relief.retreat_morale 0.5); when the enemy cavalry
  reached the batteries (minutes 218-235) the nearest infantry was 250-700 away.

### WIP12 (2026-11-13, after the battle of 15:48, Thoroughfare Gap, played by the model)
Server, texts and one plugin class. game-dll/Assembly-CSharp.dll is the WIP12 build (Reflexes recompiled;
md5 6d13a4162b1e7b9e3338ceb982350d67). Checked against the WIP11 DLL: only UgcwAi.Reflexes differs (1 field added,
UnseenRefusedHolds, default true; 3 methods changed: .cctor, Configure, UnseenReflex; 7,754 methods, none added or
removed); the new test reads the infantry/skirmish flag and the refusal reason ("it would leave the line", "the
plan defends"); setting key and log texts match the sources.

What the comparison with the game's own AI on the same map showed (measured)
- Game AI: 33 melee snapshots, 28 enemy routs, 5 surrenders. Model: 8, 1, 0; it sent 7 charges, 6 of them by fresh
  brigades (morale 0.85+, stamina 0.80+) on shaken targets (0.31 to 0.47) 206 to 441 away through forest: the
  terrain filter turned all of them into attacks but one.
- The plan said DEFEND until minute 32 ("every condition met") while 9,324 men faced 1,598 seen at minute 21.
- Batteries marched 32 times, 12 of them 160 m (unmasking), the two batteries stepping on each other.
- The WIP11 "no step out of the line" rule of the UNSEEN answer made 32 brigades fall back, breaking the line.

Changes
- Fresh charges: a charge of the model by fresh infantry (morale and stamina 0.8+) within 450 is kept through slow
  ground (terrain_rules.charge_fresh_*). Assault: fresh brigades charge from 400 through woods
  (fresh_charge_slow_distance), charge_morale 0.5 -> 0.6, charge_when_strong on. Auto-engage: max_charges 2 -> 4,
  charges_share 0.03 -> 0.06; a fresh charger also takes targets under 0.6 and needs no clear support around a
  target under 0.4. The doctrine formula gives these values at 0.5. Prompt: CHARGE OPPORTUNITIES lists targets
  under 0.7 and marks FRESH chargers.
- Plan: with 2 to 1 over the enemy seen (plan.secure_idle_ratio), the player's objective is attacked even when
  every condition of your victory is met. Replayed on the 15:48 battle: ATTACK from minute 21 (was 32).
- UNSEEN fire: a refused step forward (line, plan defends) holds the brigade in place (terrain_rules.
  unseen_refused_holds, sent to the plugin); out-ranged by skirmishers or cavalry it still steps back.
- Batteries: place_tolerance 150 -> 300, place_cooldown_s 180 -> 360; a firing battery with a steady brigade
  within 200 is never moved; a masked battery moves only after 2 masked states and never within 250 of another.
- game_rules.md: WHO MAY CHARGE replaces NEVER ONE BRIGADE ALONE; woods charge and reflex texts updated.
  strategy.md: CHARGE WHILE FRESH.
- Replay check: 6 of the 7 charges of the 15:48 battle now go in (1 before). Tests: 123 pass.

### WIP11 (2026-11-13, after the battle of 11:52, Kettle Run, DEFEND: defeat, k/d 0.20)
Plugin AND server. game-dll/Assembly-CSharp.dll is the WIP11 build (UnitExtras, Reflexes, TerrainScan recompiled;
md5 7ba8bb7e7dede7dc3e2a6bd378fa9208). Checked against the WIP10 DLL: only those three classes differ (8 methods
changed, 4 added: CavalryReflex, KeepsLine, AltitudeCurves, SampleCurve; 12 settings added), the rest of the game
code and the BattleLogic.Run hook are unchanged; defaults, settings keys, calls and log texts match the sources.

What the replay showed (measured)
- Even exchange for 40 minutes (k/d 0.89 to 1.37), then 10,857 of 13,265 men lost; about 4,100 were prisoners and
  1,495 (Early) walked off the map in the withdrawal.
- Skirmishers out-ranging Trimble (r547 against r400) drew it out of the line: the plugin's UNSEEN reflex "closed
  in" (150), then the server's own unseen-fire answer (terrain_rules.unseen_orders) moved it 250 more. The server
  then moved its neighbour 870 west. Trimble stood alone against three brigades; Lawton and Forno had no enemy in
  range in 0 of 39 states before minute 44, Early in 2.
- One enemy cavalry regiment (584 men) took Trimble, the battery, Forno and a screen: every one of them was routing,
  falling back or a skirmish screen when it was caught.
- The battery packed up 11 times in 50 minutes (packed or unpacking in 61 % of the states) and was captured.

Relief, read from the game's code (Assembly-CSharp)
- GOAP.UnitModel.altitude: 0 (lowest ground of the map) to 1 (highest); the relief digit of the prompt is
  int(altitude x 10). Fire: GOAP.Action.RangeAttack.RangeDmg evaluates UnitPreference.altitudeAccuracyDependency at
  (shooter altitude - target altitude), clamped to -1..1: above 0 it raises the low end of the damage roll, below 0
  it lowers the high end. Morale: GOAP.Modifier.Morale.Update multiplies the morale REGENERATION by
  altitudeMoraleDependency(own altitude). Spotting: GOAP.UnitModel.get_SpottingRange multiplies by
  altitudeSpottingDependency(own altitude). Speed: TerrainModifiersManager.SlopeSpeedModifier, downhill x1.07 to
  x1.35, uphill x0.9 to x0.3 by slope angle. The three curves live in the game's assets: WIP11 logs them.
- Surrender (J&P Rebalance, GOAP.UnitModel.CheckGlobalActions): a unit at zero morale surrenders with a chance that
  grows with the enemy men against friendly men close to it; fire and melee on a weak unit can also make it
  surrender (AskToSurrender / AskToSurrenderMelee). UnitManager.IsSurrounded (45 degree gap) is not called.

Changes
- Plugin, Reflexes.UnseenReflex: an infantry brigade never charges or steps more than unseen_line_ahead (100) in
  front of its nearest friendly brigade nor farther than unseen_neighbour_max (400) from it, never closes in on
  skirmishers or cavalry (unseen_chase_screens false), and with unseen_hold_line (sent by the server while the plan
  is DEFEND) never advances and charges only a shaken target. A refused step becomes "fell back to open the
  distance (no step forward: ...)". Replayed on Kettle Run: the 4 close-ins of line brigades are refused, the 2 of
  the screens are kept.
- Plugin, new CAVALRY reflex: a shaken infantry brigade (morale under 0.5) within 500 of enemy mounted cavalry, or a
  screen within 450, walks behind the nearest steady brigade (morale 0.6+, within 700), on the far side from the
  cavalry; a screen walks back into its own brigade when that brigade is farther from the cavalry. A charge
  already coming within brace_radius is left to BRACE. Settings: cavalry, cavalry_danger, screen_cavalry_danger,
  cavalry_shaken_morale, shelter_morale, shelter_search, shelter_behind, cavalry_cooldown_s.
- Plugin, Reflexes.Num / Bool: a setting sent as JSON null keeps its default (the cast threw and stopped Configure).
- Plugin, UnitExtras.Write: every unit carries "alt" (GOAP.UnitModel.altitude, 0..1).
- Plugin, TerrainScan: the terrain message carries "altitudeCurves" (accuracy, morale, spotting; 11 points each)
  and the game log gets one line "[UgcwAi] Altitude curves [x, value]: ...".
- Server, terrain_rules.unseen_orders: the same limits as the reflex (keeps_line, no chase of skirmishers or
  cavalry, hold_line). Server, planner_server: unseen_hold_line follows the plan mode (DEFEND) and the reflex
  settings are sent again when it changes.
- game_rules.md and strategy.md rewritten: duplicates removed (one place per rule), contradictions resolved,
  new sections (HIGH GROUND, LOCAL STRENGTH, SUPPORT A NEIGHBOUR, STAY AND FIRE, ENEMY CAVALRY, WITHDRAWAL,
  DEFENCE IN DEPTH, FORCE CONCENTRATION, ENCIRCLEMENT, EXPLOITATION), charges on fortifications only at 2 to 1.
  The previous files are in server/old/ (*.2026-11-13.md).
- game_rules.md, HIGH GROUND and the cover rule rewritten from the game's code: fire depends on the height
  difference (gain capped, loss without floor), morale regeneration on the unit's own height, sight on its own
  height, speed on the slope. Cover protects the TARGET (TerrainCover / CalcCover, coverCurve in RangeAttack.Shoot:
  grass 0.25, wheat 0.55, forest 0.67, dense forest 0.70 on a 0-1 scale), while "Damage" cuts the SHOOTER's own fire
  (Rebalance.Config.tooltipHints in RangeDmg). The old "Cover x Damage" figures mixed the two.
- Battle of 14:31 (Thoroughfare Gap, "victory", k/d 1.61) was a DRY RUN: config.json had "dry_run": true (the
  shipped default), so the game's own AI fought (units "ai": true in 95 % of the states, no plugin order, no reflex
  event) and the model's orders were only logged; yet the scoreboard credited the victory to the model and the
  after-action review described orders that were never carried out. Now: a dry run is recorded in
  scoreboard.json "dry_runs" (a reference for the game's AI) and changes neither the totals, the history nor the
  model's line; its report says DRY RUN and is saved as report-<stamp>-dryrun.*; no after-action review is
  written; the server prints a banner when the game connects and the in-game panel shows "DRY RUN (game AI
  commands)".
- Altitude curves read from the game (log line of the WIP11 DLL): accuracy -0.5 (shooter 1 below the target, on
  the 0-1 scale) .. 0 .. +0.69 (0.2 above) .. +4.5 (1 above); morale regeneration x1.0 .. x1.6 and spotting
  x1.0 .. x1.5 from the lowest to the highest ground. In damage (average of the roll): about +-10 % per level of
  difference up to 2 levels; above, the gain stops at +20 to +50 % (every volley at its best roll) while the loss
  goes on to -30 to -40 %. game_rules.md HIGH GROUND now gives these figures.
- game_rules.md: NEVER ONE BRIGADE ALONE (charges) and MARCHING WITH THE ARMY (batteries behind the first
  brigades, never first in the deployment area; follow the line in one bound), from the game AI's mistakes in the
  14:31 battle. Server, autopilot.engage_orders: no lone auto charge on a beaten unit with a steady enemy within
  charge_support_clear (300) of it.
- config.json: "dry_run" is now false by default (START_HERE, readme / user guide and CONFIGURATION updated).
- fix_scoreboard.py rewritten: it finds the battles fought by the game's own AI (battle logs where the AI's units
  stayed under the game's control at least half the time, reports with "dry_run", GAME_AI_BATTLES or --game-ai),
  moves them to "dry_runs" and corrects the totals AND the per-model lines by the same amounts; report files of
  those battles get "dry_run": true (originals copied into reports/backup-<date>/). Victories are no longer taken
  out by default (--remove-victories does it). It no longer drops "by_model" and counts "interrupted" properly.
  Run on Marc's scoreboard: the 15:20:06 victory moves to dry_runs; claude_code:sonnet 0 point in 17 battles.
- rescore.py keeps dry-run reports apart (dry_runs), so it cannot credit them to the model again.
- Tests: 119 pass (classes Wip11UnseenLine, Wip11DryRun, Wip11LoneCharge, Wip11FixScoreboard; test_infantry_out_ranged
  updated: no chase of skirmishers).

To check in game
- "[UgcwAi] Reflexes configured: ... cavalry=True hold_line=..." at the start, and the server line "Reflexes:
  unseen_hold_line = True (plan mode changed)" when the plan turns to DEFEND.
- "[UgcwAi] Altitude curves [x, value]: ..." once per terrain description: send it, it gives the size of the
  high-ground effect.
- "Reflex unseen: ... (no step forward: no chase of skirmish)" instead of "closed in on #..." for line brigades.
- "Reflex cavalry: #N (morale 0.4x) took shelter behind #M" and "screen #N walked back into brigade #M".

### WIP10 (2026-11-13, after the battle of 08:31, Malvern Hill, two phases: defeats, k/d 0.17 and 0.13)
Plugin AND server: UnitExtras.cs then Commands.cs must be recompiled.

What the replay showed (measured)
- WIP9 worked in game: no "Trying to add unit", every reinforcement entered, two field updates, 131 battery moves
  limbered (92 by hand).
- 86 "not packed after 25 s": limbering takes 30 game seconds, and a battery waiting idle is unlimbered again by
  the game (GOAP.Precondition Idle.AttackTarget / Hold.AttackTarget call set_IsLimbering(false) with an enemy in
  range). Move.Process (dnSpy, sent by Marc) limbers by itself only when the current leg is longer than
  limberingSwitchDistance and the move is not a move with fire; while IsLimbering it stands still.
- The staging spots of the assault were 20 to 185 from Union brigades (counted from the objective only; the Union
  stood in front of it). For 35 minutes no brigade reached its spot, they stood 250 to 500 from the enemy, arrived
  one by one; local ratio up to 1.96, never launched. Phase 1 in ATTACK: 10,766 men lost for 2,272 seen.
- The cohesion rule dropped 609 orders and recalled 28 brigades: a destination was judged against where the other
  brigades stood, not where they were going. Brigades sent together to the ford were each "alone".
- Batteries (all 10-pdr Parrotts) packed 30 % to 95 % of the time, 167 automatic moves; deployed in woods 19 % of
  the time (the rally line searched cover for every unit, then terrain_rules moved them out: 237 corrections).
- Phase 2 entirely in PRESERVE: a continuous retreat, pursued; 5,937 men lost for 1,601 seen.

Changes
- Plugin, artillery: limber-and-go. A battery sent farther than 150 m (whole route) is packed right after
  CancelActions and its march starts at once: Move.Process stands still while IsLimbering, then moves limbered. The
  idle wait of WIP9 (and ArtilleryPackTimeout) is gone.
- Plugin, skirmish screens: commands "detach" {id: brigade} (UnitModel.CreateScout, the game's "pop skirmishers"
  with its own test Rebalance.Methods.CanDetachSkirmisher) and "recall" {id: screen} (Planner.PushScout). The state
  flags "canScout" on brigades that can detach and "owner" on screens.
- Server, new skirmish.py (block `skirmish`): screens scout ahead of long marches towards woods or fords and of
  flank groups, cover the withdrawal (rearguard brigades detach theirs; they fire and fall back last), and fall
  back at the run from enemy cavalry within 450 or an enemy closing fast within 300 (a charge), whatever their job.
  Spent screens near their brigade go back into it. The model may "detach" and "recall" too.
- Server, assault: staging spots at least 600 (or the enemy's range + 150) from every enemy seen or remembered
  (`assault.stage_clear`). Replay: every spot 600 or more from the enemy instead of 20 to 185.
- Server, cohesion: a destination is judged with the other brigades' destinations (this turn's orders and marches
  under way). Replay: 31 orders dropped instead of 609.
- Server, withdrawal by bounds (`withdraw.bounds`): the main body walks to a line out of reach and STANDS there,
  its brigades firing together on the enemy that follows; a new bound only when the line is pressed (enemies within
  200 of a third of it, its brigades in contact under 0.4 morale, or 1.6 times its strength within 700), with a new
  rearguard. A standing line charges a beaten enemy within 250. Replay: 670 rally orders instead of 1,289,
  9 bounds, 15 volleys of the standing line.
- Server, artillery: no cover search for batteries and wagons (rally line, unseen fire). Replay: 95 woods
  corrections instead of 237.
- Prompt: the clock is the phase's (the whole battle's in brackets); unit notes "can detach skirmishers" and
  "screen of #id"; SKIRMISH SCREENS line; game_rules.md: flank attacks (three brigades at least, a screen ahead, a
  battery covering the crossing), screens, withdrawal by bounds.
- Replay cost: 66 calls, about 701k tokens written (WIP9 code: 693k): +1 %.

Waiting for the WIP10 DLL before more artillery work (placement hysteresis, preparation fire before the launch).

To test in game
- "Battery N limbers up for a march of M m", then the battery stands still about 30 s and moves limbered.
- "Detach N: skirmishers detached" (or "refused"); screens falling back from cavalry; "Recall N: back to brigade".
- During a withdrawal: the main body stops on its line and fires; it goes back only when pressed.

### WIP9 (2026-11-12, after the battle of 14:48, Cold Harbor / Boatswain Woods: defeat, 15,869 men lost for 3,338 seen)
Plugin AND server: Commands.cs, UnitExtras.cs and TerrainScan.cs must be recompiled (in this order).

What the logs showed
- Eight brigades, batteries, a general and a wagon (Longstreet, Walton, Pryor, Wilcox, Pickett, Law, Hood, Reilly) stayed
  at x = -4,200, outside the field, for the whole battle. They arrive with IsUnderAIControl = false and the game
  walks them in by itself; the WIP7 "release" called CancelActions(), which killed that entry march (Pryor moved
  46 m, then stopped), then CommanderManager.AddUnit(), which the game refuses out of bounds ("Trying to add unit
  with position out of the game bounds", 146 times). Law and Hood, arriving later, were stopped the same way the
  moment they appeared; on the east side Hardaway (36 times), Jones (20), Garland and Anderson were stopped too
  while walking in.
- The playing field grew with the second stage (TerrainController.SetLevel): the Union army fought at x = 1,600 to
  3,900, our eastern brigades arrived at x = 3,800, but the terrain scan, sent once, stopped at x = 1,610. The
  server took the eastern brigades for units off the field (no orders until they crossed x = 1,610), clamped the
  model's moves to the east (11 of 235), and the model saw no ground on the Union right flank.
- The force ratio counted the units stuck at the edge: 1.0 to 1.6 for the whole battle, while the army on the field
  lost five men for one. The plan never switched to DEFEND, no withdrawal or preservation started, the stop-loss
  tripped 10 times.
- Every battery move started with limbered = False: our moves never limber a battery, the guns were pushed by hand
  across the field. Seven unpack orders reached batteries already on their march.
- The supply wagons waited side by side behind the centre of the line and were taken together.
- 22 "units lost" in the report included 9 skirmish screens.

Changes
- Plugin, off-field units: `Commands.ReleaseToGame` only writes a log line (once per unit); the unit is not touched.
  The server no longer sends "release" (`discipline.offmap_release_s` / `offmap_release_tries` are gone).
- Plugin, field bounds: every state carries `field` = [minX, minZ, maxX, maxZ] of the current stage, and `offField`
  = true on a unit outside the game's world bounds (TerrainController.InWorldBounds). The server marks off-field
  units from these (the terrain scan only for an older plugin).
- Plugin, terrain update: TerrainScan watches the field bounds (every 2 s) and sends the terrain again with
  "update": true when a stage moves them. The server replaces its map and keeps the battle (report, plan,
  assaults, memories) and tells the model.
- Plugin, artillery: a battery sent farther than 150 m (the whole route) is limbered up first (SetLimber "pack",
  after stopping any older march) and starts when packed, or by hand after 25 s; another order (hold, fallback,
  attack...) ends the wait. An unpack order reaching a battery on its march is ignored.
- Server, force ratio: units off the field do not count in `situation.strength` (plan, abandon, withdrawal,
  preservation). Replay of the battle: assault abandoned at minute 24 (ratio 0.57), PRESERVE at minute 35 (0.45),
  later two withdrawals, instead of ATTACK all along. Batteries off the field are not unpacked or placed (444
  forced unpacks in the replay).
- Server, new `tactics.py` (block `tactics`):
  - HOLD LINE: an objective of ours with enemy brigades within 1000 is faced 1 brigade for 1 (nearest enemy first,
    the same pairing kept), each on the best cover near a post in front of the point, facing its enemy, with a
    clear line of fire; brigades in position all fire on ONE enemy brigade (the one most of them reach, the weakest
    when equal). Spare brigades stay the reserve.
  - HUNT: an enemy unit with no other enemy within 500 is attacked by up to 3 of our units within 800 (600 when
    defending) worth at least twice its strength.
  - PURSUIT: a routing or falling-back enemy with no steady enemy within 300 is charged again by a fresh unit within
    350 (cavalry first).
  - Prompt lines FRESH ARRIVALS (reinforcements just on the field and the nearest end of the enemy line, to be sent
    together against it) and BREACH (an enemy unit just broke and no steady enemy covers the gap: push through).
  - Nothing of it runs during a withdrawal or a preservation; brigades sent to rest stay out of it.
- Server, wagons: idle wagons wait each behind its own part of the line, at least 400 apart (`supply.park_spread`).
- Report: skirmish screens are counted apart (own_skirmishers_lost, enemy_skirmishers_broken_seen); a screen that
  goes back into its brigade is not a loss. The battle recounted: 13 brigades lost and 9 skirmish screens (was 22).
- game_rules.md: FRESH ARRIVALS, BREACH, held objectives; units entering do not count in the force ratio.
- Replay cost: 80 calls, about 650k tokens written (WIP8: 78 calls, 618k): +5 %.

To test in game
- Reinforcements walk in by themselves (log: "left alone until the game walks it in", no "Trying to add unit").
- "The playing field changed: terrain description sent again" when a stage opens; the server prints the new bounds.
- "Battery N limbers up before a march of M m", then the Move line shows limbered=True; no "not packed after".

### WIP8 (2026-11-12, after the battle of 13:24, Cold Harbor: defeat, 7,969 men lost for 2,562; outnumbered)
Server only (the WIP7 DLL is unchanged and validated).

What the logs showed
- Morale only comes back away from the enemy: -0.031 a minute within 500 of the nearest enemy, +0.021 between
  500 and 800; men lost 9.7 a minute within 500, 2.3 beyond. The 181 fallbacks moved the brigades 51 m (median),
  the nearest enemy went from 440 to 475 m, 61 % stayed within 500: the rotation never rested anyone, and the player
  shot the brigades one at a time while the others were too weak to threaten him.
- 21 % of the time a unit had an enemy in range, a friendly unit stood across its line of fire (Jones 29 states,
  Hardaway 12).
- Batteries were overrun: the plugin's battery_back reflex steps back by hand; nothing packed them up and pulled them
  back when the enemy closed in without infantry in front.
- 81 "release" orders went to shattered units walking off the map (the game's rout); the game refused them. Harmless
  but useless: a WIP7 defect.

Changes
- New `withdraw.py` (block `withdraw`):
  - REST: a brigade relieved by the server and no longer in melee walks to a spot 700 from every visible enemy,
    behind the line, in cover when there is some, until its morale is 0.65 again.
  - TACTICAL WITHDRAWAL: force ratio under 0.7, at least 3 brigades in contact and half of them under 0.5 morale:
    the army goes to a rally line 900 from the enemy and 150 inside the map, behind a rearguard (skirmishers,
    cavalry, then the freshest brigade) that fires from where it stands and falls back when the enemy is within 250.
    Ends when the withdrawn brigades average 0.6 morale (2.5 minutes at least) or after 10 minutes; 5 minutes
    before the next one. Replay: started at minute 25.7.
  - PRESERVE (battle lost): from minute 25, the player holds the objectives and we hold none, estimated kill ratio
    under 1.0, force ratio under 0.6, no assault going on: the same withdrawal for the rest of the battle (ends
    above 1.0). The plan is set to DEFEND with no target while it runs. Replay: from minute 29.5 (Center fell at 30).
  - Battery escape: enemy infantry or cavalry closing within 450 of a battery with no steady brigade within 250:
    pack up and go 400 back, behind the nearest steady brigade when there is one.
- New `fire.py` (block `fire`): enemy infantry or cavalry closing in (nearer by 30 since the last state, within 500)
  gets the fire of up to 3 of our units that have it in range, a clear line and no order of the model; a battery
  whose line of fire is masked by a friendly unit moves 160 sideways to a clear spot. Prompt lines CLOSING IN and
  FIRE MASKED.
- Off-field rule: shattered and routing units are no longer marked; at most 3 "release" orders per unit.
- Rules and doctrine: REST, TACTICAL WITHDRAWAL / PRESERVE, FIRE (game_rules.md); OUTNUMBERED AND LOSING (strategy.md).
- Tokens (replay of that battle, recorded answers): 236,900 written against 225,300 for WIP7 (+5.2 %); measured in
  game with WIP7: 291,471.
- 7 new tests (94). Previous files: old/v0.1.4-wip/before-wip8/.

To test in game
- Whether brigades sent 700 back actually walk there (the 0.1.4 notes say moves in contact were sometimes ignored:
  the server sends a fallback first when an enemy is within 250).
- The rearguard holding, and the army not oscillating between WITHDRAW and the plan.

### WIP7 (2026-11-12, after the battle of 10:12, Gaines' Mill campaign map: defeat, 8,065 men lost for 3,050)
Recompile Commands.cs, then Orders.cs, then Runner.cs (in that order: Orders now calls Commands). Replace the server.

Causes found in the logs (the after-action review saw the symptoms, not these)
- 3 brigades (38th NC 1st and 2nd, 22nd NC 2nd: 3,000 fresh men) and General Branch never entered the map: they
  started beyond its edge, got move orders at second 0, and the game cannot move a unit that is off the field (the
  move ends at once, the unit slides along the world bound to z=4883). The game's own AI walks such units in (two
  other brigades that were left to it for 4 minutes did enter). 71 orders to #1383 alone, a march to the map edge
  and back every 2 minutes for 100 minutes; and they were in the assault group, which therefore never assembled.
- The plan traded fire for the first 27 minutes at 2 to 4 times the enemy's visible strength. The only route to an
  AI win was the player's 40 % loss condition, so the plan said "do not take objectives"; Meeting point was neutral
  and the player took it at minute 15.
- The assault group was a share of the brigades (5), not sized to the defenders: group/defenders 0.6 to 0.77.
- The stop-loss re-tripped at every state from minute 40 to 147: the launch was held for 107 minutes.
- The assault deadline used a 720-minute "timer" (the end of the day): 36 % = minute 259; the player ended the
  battle at minute 149.
- Enfilade: brigades fired on from front and flank lost 17.6 men and 0.133 morale per state, against 6.2 and 0.029
  from the front only. The four brigades lost (37th and 7th NC) were exactly those. The plugin's face reflex does not
  turn a unit that has an enemy in front.

Changes
- Plugin: a unit off the field (TerrainController.InWorldBounds) is never taken from the game's AI, and is given
  back (GOAP.AI.CommanderManager.AddUnit) if an order reaches it; new command "release". Runner leaves such units to
  the game at the start.
- Server: units off the field are marked; their orders are not sent, a "release" is sent (once a minute) while the
  plugin holds them; they stay out of the assault group and of the army centre; one prompt line "ENTERING THE FIELD".
- Plan: an objective nobody holds that the player needs is a target (`plan.take_unheld`); with a force ratio of 1.5
  (`plan.secure_ratio`) the objective the player's victory needs is attacked even when the route is a casualty
  ratio ("secure"), kept down to 1.1 (`secure_keep_ratio`). Replay: ATTACK from minute 4 instead of 28.
- Stop-loss: after a pause it cannot trip again for 10 minutes (`plan.stop_loss_cooldown_s`); a group at 1.5 goes
  in through a pause.
- Assault: the group grows until 1.5 times the defenders' strength (`assault.target_ratio`, hidden defenders
  counted, `reserve_min` 1 kept back); launch at 1.5 (`launch_min_ratio`, was 0.6), at the deadline or after the long
  wait at 1.0 at least (`launch_floor_ratio`, was any ratio); four brigades or more stage in two wings 50 degrees
  either side of the approach (`converge*`). Replay: 10 brigades, ratio 1.2 to 1.55, launched at minute 27.6.
- A battle timer over 240 minutes is not a deadline (`assault.TIMER_MAX_MINUTES`): the minute deadline applies.
- New `flank.py` (block `flank`): a brigade under flank fire gets a fit brigade within 650 sent at the flanker; with
  none and morale under 0.75 it falls back out of the crossfire; prompt line "FLANK FIRE".
- Rules and doctrine: ATTACK/secure, assault sizing and wings, FLANK FIRE, ENTERING THE FIELD, WITH THE NUMBERS.
- Tokens (replay of that battle, recorded answers): 269,000 written against 257,000 for WIP6 (+4.9 %, one call more);
  system prompt +480 tokens. Measured in game with WIP6: 319,081.
- 7 new tests (87). Previous files: old/v0.1.4-wip/before-wip7/.

Not done / to test in game
- The release to the game AI (AddUnit) and the walk in. Whether the wings stage where the ground allows.
- Artillery moves (WIP6) still untested: no Southern battery in that battle.

### WIP6 (2026-11-12, after the battle of 2026-11-11 20:29: defeat, Forest Hill lost at 117 min, kill/death 0.44)
Recompile Commands.cs (plugin) and replace the server.

Artillery (plugin)
- WIP5's diagnostic: 27 of 27 artillery moves cancelled within 0.1 s, with the speed argument at 0 too.
- Cause, in the game code (Planner.MovePlayerToTargetWithFire): an artillery unit that is not on
  RuntimeVars.playerSide gets the cancel condition EnemyEnterArea(unit, ERange.InThreatArea). Any enemy inside the
  battery's threat area cancels its move at once, so a battery that sees the enemy could never move, not even away.
- Fix: for that one call the battery's side is set as RuntimeVars.playerSide, then put back (try/finally, same
  frame). Switch: `Commands.ArtilleryIgnoreThreatCancel` (true). The WIP5 diagnostic stays.
- Checked in the game DLL (2026-11-12): RuntimeVars.playerSide is a public static field (writable); Move.Create
  and Move's constructor do not read it. Within the switched call only UnitModel.set_Target reads it (selection and
  highlight of the old target, UI only): the battery's target is now cleared before the switch, with the real
  playerSide, so the player's units cannot be deselected.
- To check in game: batteries move, including with the enemy in range.

Woods mode (server)
- In that battle, in contact, brigades on grass lost 11.2 men per state, 5.4 in forest, 3.3 in dense forest, and
  woods were often within 20 to 120. The army left the woods to attack and stayed in the open after the exchange
  turned (stop-loss tripped 12 times).
- When a kill or loss ratio is among the goals, the plan is not attacking (or the assault is abandoned) and the
  exchange is being lost (stop-loss, casualty deficit or far behind): infantry in contact on open ground steps back
  to cover within 350 that keeps the enemy in range (up to 6 a turn, even without losses), and a move of the model
  ending in the open under fire is put in cover nearby. The last steady brigade within 300 of an objective we hold
  stays. AMBITION adds a WOODS line. Settings: `terrain_rules.woods_*`. Replay: 30 pull-backs, 6 moves redirected.
- 2 new tests (80).
- Previous files: old/v0.1.4-wip/before-wip6/.

### WIP5 (2026-11-11): artillery moves, plugin
Recompile Commands.cs (then Runner, as before). The server is unchanged.
- dnSpy: the game's own mouse path move (GameInputController.OnLeftMouseUpPathMove) calls
  Planner.MovePlayerToTargetWithFire(..., 0f); the plugin passed u.BaseSpeed. Artillery moves now pass 0
  (`Commands.ArtilleryGameSpeed`, true); infantry and the rest keep BaseSpeed until tested.
- Diagnostic: an artillery move cancelled within 2 seconds writes "[UgcwAi] Artillery move N cancelled after ..."
  with the limbering state before and after; every artillery "Move" line shows the speed argument.
- If the batteries still do not move, the next step is to call GameInputController.MoveUnitWithFire (the game's
  move for a click), once its body is known.

### WIP4 (2026-11-11, after the Shiloh battle of 15:27: defeat, 13,927 men lost for 2,585, three objectives lost)
Server only: it works with the WIP3 DLL. Nothing to recompile. Replay of that battle with the recorded answers:
about 327,000 tokens written instead of 347,000 (41 calls; turn prompts 6.7 % smaller, system prompt 1,500 tokens
larger, written once).

What the log showed
- The assault on Pittsburg Landing (force ratio 0.39 to 0.54) was called off by the model 8 times and came back
  each time: the strategic plan named the attack "by default" after 25 minutes of build-up, whatever the ratio, and
  told the model never to stop preparing it. The goals also allowed a draw (hold the three other objectives and keep
  the player's casualty ratio under 1.2): the plan never offered it.
- Forrest's cavalry was sent to the undefended Spain Field three times. It stood 217 from the point for four minutes
  (capture range 200), then on the point for three minutes, and was sent away before the owner changed.
- Not one of the 237 move orders to a battery was carried out (every one cancelled at once by the game). The
  batteries moved only under the game's own AI at the start (limbered, 1.1 per second, no fatigue) or by hand on
  fallbacks and routs (0.55 per second, 0.3 stamina per 1,000). Four batteries never moved. PLUGIN BUG, NOT FIXED
  HERE: the move call used for artillery must be found in the game code (see the questions in the release note).
- The three wagons started 2,800 behind the line, walked at 0.75 per second and reached it after 50 minutes; they
  ended the battle at 91 to 95 % of their stock. 30 trips were refused ("too far", "route unsafe") and the dry
  brigades were then left where they were.
- 279 moves were stopped before arrival; 30 of the replayed ones only changed a running march by less than 200.

Changes
- Abandon rule (`plan.abandon_ratio` 0.5, +`abandon_ratio_kd_bonus` 0.1 when a casualty ratio is among the goals,
  `abandon_minute` 20, `resume_ratio` 0.8). Under the ratio at minute 20 of the map with the assault not launched,
  the server gives the assault up for the rest of the battle and keeps that decision itself: AMBITION becomes
  "DEFEND (assault abandoned)", names the result still possible (the draw route of the goals: what to hold, which
  casualty ratio to keep) and the objectives to retake only when undefended; the ASSAULT PLAN block is no longer
  written, the model's "assaults" are ignored and its running directives dropped. Only a ratio above 0.8 opens the
  question again. Before minute 20 the build-up limit no longer forces an attack under the abandon ratio.
- Capture (new `discipline.py`, block `discipline` in config.json). A move ending within two capture ranges of an
  objective that is not ours and that no visible enemy defends is put onto the point (0.4 of the range from it); a
  unit inside the range is kept there until the owner changes (unless an enemy comes within 400); an idle unit just
  outside the range steps in. OBJECTIVES says CAPTURING or "TAKE: ... #1101 is at 217: move it ONTO the point".
- Steady moves: a move for a unit whose march still runs, ending within `discipline.reissue_min_shift` (200) of
  that march's end, is not sent.
- Wagons: orders for wagons are sent first; trips over 300 are made at the run (`gait Run`, to be checked in game:
  the plugin passes the base speed to the move call); a nearly empty unit (under 20 %) out of contact now walks to
  the wagon when the wagon's trip is refused, and stops inside its area (`supply.walk_back_clear` 350).
- Rotation limit made explicit and enforced for ammunition: a brigade in contact with no ammunition
  (`relief.dry_ammo` 0.03) leaves the line like one under critical morale, and is not sent forward again under
  `relief.rearmed_ammo` (0.25).
- Garrisons: the advice of the OBJECTIVES table now depends on the force ratio and the plan (picket when attacking
  or under 0.5; one steady brigade on a far objective the result depends on when defending; nothing when the line
  covers it). Advice only: the server does not move garrisons.
- Batteries: after two marches without a step the server stops sending marches to that battery for 15 minutes
  (143 useless orders on the replay) and BATTERIES lists it once as "cannot march" instead of promising that the
  server brings it forward.
- Weapons: `weapons/WeaponShootTypes.txt` (the game's table) replaces the guess from the asset name. Enemy notes say
  "breech", "repeater 7", "revolver 6", "flintlock", "double"; nothing more is written for single-shot weapons. The
  server weighs it in two of its own choices: a unit with breech-loaders or repeaters is less of a weak point for
  an assault, and a charge on a steady one needs more men (`equipment.FIRE_WEIGHT`, a rough weight, not game data).
- Rules and doctrine: CAPTURE, GARRISONS, ROTATION LIMIT, AMMUNITION CHECK, "cannot march" batteries
  (game_rules.md); OUTNUMBERED and the 200 rule (strategy.md).
- 11 new tests (78).
- Previous files: old/v0.1.4-wip/server-before-wip4/.

Not done
- Artillery marches (plugin). Capture time and conditions are not read from the game: 4 and 12 minutes were seen.
- Garrisons are not enforced by the server. The abandon rule is not applied before minute 20.
Code review of 0.1.3-beta: fewer tokens, features that did not work, bugs. The plugin changes need a new DLL
(recompile Bridge, Reflexes, Commands and Runner, in this order); the server also works with the 0.1.3 DLL.

Tokens (estimated on replays of three recorded battles: 46 to 63 % fewer tokens written per battle than 0.1.3, see
docs/token-usage.md; not yet measured in game)
- The model is called for decisions only: at once for a critical event (an objective changes hands, the plan mode
  changes, a brigade breaks), otherwise at most every `economy.min_call_gap_s` (150 battle seconds) and at the latest
  every `economy.max_gap_s` (420, was 330). `economy.max_consecutive_skips` is gone.
- The server's own staff work (assaults, relief, cover, cohesion, generals, wagons) runs at every state, model call
  or not.
- Turn prompt rewritten in a compact form (normal cases are not written; see READING THE STATE in the system prompt):
  unit and enemy tables, BATTERIES, GENERALS, CAVALRY, SUPPLY, CHARGE OPPORTUNITIES, ASSAULT PLAN, ORDERS RUNNING.
- Briefing and objective descriptions moved to the cached system prompt.
- Late brigades no longer rewrite the cached system prompt: they keep their equipment in the unit table
  (`economy.roster_max_folds` 0; one rewrite cost 21,800 tokens and saved 6,100 on the replay of a Shiloh phase).
- A model that keeps failing (not logged in, usage limit, time-outs) is asked again at the next state, then less and
  less often (`economy.retry_backoff_s`): every try froze the game and could be paid.
- No after-action review for a battle left after fewer than `assessment.min_calls` (3) model calls.
- New `claude_code.cache_ttl` (null, "5m" or "1h"), to be tested.

Features that did not work
- Waypoint routes stopped at their first waypoint (a unit stood still for 28 minutes in a recorded battle): the next
  leg is now started at the next frame (plugin, Commands.cs).
- A final charge thrown back never went in again: it does after `final_charge.recharge_s` (90 s). The first fix
  was defeated by the prompt preview, which stamped the charge time at every state.
- A retreat by `move` stayed in place 44 % of the time (logs): `fallback` for `relief.retreat_seconds` (45 s).
- A lost or invalid model answer lost the whole turn: the staff work still runs, the answer is repaired when
  possible (extra brace, trailing comma, cut-off end, orders salvaged one by one) and the model is asked again.
- `"assaults": []` in an answer reset a launched assault to STAGING: it now means "nothing to change"
  (`"launch": "release"` hands an assault back).

Bugs
- Phantom end of battle: an end-of-mission line seconds after a map started (previous phase closing) wrote a
  "no contest" report and reset the server's memory of the battle.
- Assault losses were counted on the brigades still fit (false "group lost 42 %"): now man by man for every brigade
  since the launch; a routing brigade counts for its dead only.
- Prisoners: a captured unit changes side in the game. A brigade of the AI taken prisoner was counted as "an enemy
  unit broken", then as a new brigade when freed, and could trigger a model call as a "new enemy force"; enemy
  prisoners counted as AI units lost and as "reinforcements". Units are now counted for the side they fought for
  (recorded battle of 2026-11-10 17:05: 2 of the 9 "enemy units broken" were the AI's own brigades).
- `done` with `canceled: true` left the move "pending" (false MARCHING for minutes).
- `sanitize` used `ranges.fire` instead of the unit's own range to turn moves into range_attack.
- Unseen-fire advance not bounded (`terrain_rules.unseen_advance_max` 350); assault members moved by that rule.
- Staging spots, assault targets, generals, wagons and cohesion recalls were re-issued at every state.
- `contact_time`, `last_mode` and `llm_failures` were kept from one map to the next.
- The after-action review prompt began with a stray backslash; salvaged reasoning lost its escaped quotes.
- server.py (bridge test) printed French messages.

Protocol (plugin 0.1.4, to be tested in game)
- States carry `"soft": true` and no longer pause the game; the server sends `{"cmd":"freeze","max_s":...}` just
  before a model call and `plan_done` resumes. In contact a state comes every `timing.staff_interval_s` (30 game
  seconds). With `economy.skip_quiet_turns` off the old interval is kept (one model call per state).
- Old DLL + new server: works as before (pause at every state, 90 s interval). New DLL + old server: not supported.
- Plugin: Bridge sees a closed server within half a second; the unit dump every 2 seconds is gone (once, on F9);
  the "counter" reflex keeps its cooldown when no helper is in reach; a move for a unit that is gone is reported.
- plugin/Runner_Update_body.cs was still an older body (no reflexes, no route legs, pause at every state): rewritten
  to match Runner.cs. The previous text is in old/v0.1.4-wip/plugin/.

After the first battle with the 0.1.4 DLL (Shiloh, 2026-11-11 13:24; server only, the DLL is unchanged)
- Artillery: no gun was ever seen as smoothbore (the game marks only rifled guns, "_RF"), and the ten batteries stood
  2,000 to 3,600 from the enemy for the whole battle (range 1,050 to 1,450): they never fired. The server now brings
  the batteries the model leaves alone to their firing spot: smoothbores about 420 from the enemy beside a steady
  brigade of the line (canister range), rifled guns at 80 % of their range behind the line (`battery.auto_place`).
  A guard standing right beside a wide battery counts as its cover.
- Supply: the wagons stayed 1,000 to 3,000 from the enemy and used 4 % of their stock while the line fell to 50 %
  ammunition (128 trips refused). Wagons now wait 750 behind the line and drive up when two or more units of the
  line run low, behind them, 300+ from the enemy and behind a steady brigade; they go back once the units are
  refilled (`supply.park_distance`, `advance_*`). Infantry counts as low under 40 % (was 35 %).
- Rotation: a pulled-back brigade goes forward again from morale 0.75 on a quiet front, 0.7 in a fight, 0.65 in a
  crisis (`relief.return_morale`); brigades joining an assault (`assault.eve_morale`) or the final charge
  (`final_charge.min_morale`) need 0.8. A ROTATION line in the prompt gives the current values.
- Assaults: the weakest defender (morale, experience, men, support) is the WEAK POINT and the first target; the group
  stages on its flank when the game gives its facing. Charges are no longer kept for shaken targets: two or more fresh
  brigades (morale 0.8+, stamina 0.5+) good in melee (stars, assault perks or more men) charge a steady defender
  together, and a brigade on a target's flank or rear charges it. A launched brigade trading fire moves to the best
  covered spot in range, or fires where it stands, instead of chasing its target over open ground ("attack" orders
  of the group: 91 -> 20 on the replay of that battle).
- game_rules.md and strategy.md say the same.

March columns and roads (2026-11-11 14:35; server only, the DLL is unchanged; not tested in game)
- New `march.py`: infantry with 500 or more still to march and no known enemy within 750 is put in road column
  (`RoadColumn`), and goes back to `Line` when a known enemy (visible, or seen in the last 5 minutes) is within 600,
  or would be by the next state at the rate the gap is closing. A column also deploys when it loses men, when its
  march ends or is replaced by another order, and 150 from its destination. Settings in `march` (config.json).
  The model did not order `RoadColumn` once in the battle of 13:24; the ORDERS list now tells it that formations
  are the server's job. On the replay of that battle: 16 columns formed, 16 deployed (replayed units do not follow
  new orders). The speed gain of a road column is not measured, and the plugin does not report formations: the
  server remembers the columns it formed and does not see a formation changed by hand.
- A `formation` or `gait` order no longer clears the unit's march in the server's memory (as `limber`, `mount`).
- Roads: the game's tooltip for `Road` is the one for `Grass` (speed 100 %, cover 50 %, stealth 2.5 %) and the map
  of that battle has no road cell (0 of 20,824; another modder reports that no map uses them). On a map without
  road cells the system prompt no longer mentions roads (legend, guide, TERRAIN EFFECTS), and game_rules.md no
  longer asks for approach routes "along roads". `routes.road_preference` is kept: it only acts on road cells.

Tests: 67 smoke tests (12 more for the march columns and the road lines). Earlier: 42 smoke tests (18 new: call economy, lost answers and repair, assault command and losses, prisoners,
pending moves, end of battle, final charge, roster), then 13 more for the changes above: 55 in all.

## 0.1.3-beta (2026-11-10)
- Perk effects of J&P Rebalance 1.29.1 for all unit kinds (infantry, skirmishers, cavalry, artillery, corps) read
  from the mod's bonus files (`server/perks/`): a PERKS block in the cached system prompt, "perk roles" (fire,
  assault, steady, scout, cover, mobile, flexible) in the roster; assault group and scouting cavalry chosen with them.
  Effects limited to one unit kind are shown as such (cavalry "Skirmish" = dismounted only).
- Mounted / dismounted cavalry: state sent by the plugin, new `mount` order (dismount / mount) with the game's own
  restrictions (no shock cavalry, not in fortifications); no charges or riding down while dismounted.
- Generals: corps and command radius sent by the plugin, GENERALS block, `move` orders for generals kept away from
  the enemy, and generals moved by the server to keep their brigades inside their command radius.
- Plugin: UnitExtras.cs (mount state, CanDismount, SetMount, corps, commandRadius), Commands.cs (`mount`,
  `reflexes`), new Reflexes.cs, Snapshot.cs and Runner.cs (reflex events and tick): 12 classes.
- Reflexes in the plugin (`plugin/Reflexes.cs`), run every half second between two turns without calling the model:
  FACE (turn to a flank or rear threat), BRACE (stop and fire at a charger, cavalry meets a charge, counter-charge an
  enemy locked in melee), SAFETY (battery canister / step back, wagon and general move away, panic fallback).
- Reflex events shown to the model at the next turn (REFLEXES SINCE YOUR LAST TURN) and counted in the battle report.
- Turns in contact every 90 s instead of 60 while the reflexes run: about a third fewer model calls.
- Multi-phase battles (Shiloh): when the goals' objectives are not on this map, the plan targets this map's objective.
- Stop-loss: not before 5 min of contact nor on unseen fire; in an attack it pauses only the launch, not the staging.
- Faster assaults: launch at half the group with 2:1 superiority, and from minute 35 in any case.
- Terrain speed and stealth from the game's tooltips: staging away from woods, charges through slow ground turned into
  attacks, artillery and wagons kept out of woods, UNSEEN FIRE alerts with the nearest hiding place.
- Large armies: stop-loss, quiet-turn and minimum-casualty thresholds are shares of the AI army (floors kept);
  assault group, replacements, reserve commits and automatic orders per turn scale with the number of brigades.
- Configuration guide (`docs/configuration.md`): every setting, defaults, tuning and player profiles.
- Batteries still marching (plugin state inMove) are no longer unpacked by the server, which stopped their march.
- Cavalry ride-downs: not next to woods or through slow ground, at most 2 per 10 minutes; MARCHING units marked.
- Battle timer read from the game (TIME LEFT): the assault launches at the latest once 70 % of the timer is left.
- Assault members whose line of fire is blocked by a friendly unit sidestep to a clear lane ("lane blocked by #id");
  short sidesteps are exempt from the per-turn move caps (now 8 moves per turn).
- Unseen fire, for every kind of unit: losses while no visible enemy stands within the unit's own fire range (hidden
  in woods or wheat, camouflage perks, out-ranging shooters) are answered by the plugin's UNSEEN reflex and by the
  server according to the general's aggressiveness: charge a weak enemy in reach, close in, or open the distance.
- Mission timer read from the timer goals (the top panel's own timer is only the clock), with the battle clock and
  end of day; TEMPO line (launch deadline, march time, "behind schedule").
- Assault: staging timeout from the first arrival; hidden defenders seen recently still counted; launched brigades
  march to covered firing positions, keep their target, hold in cover in range, charge shaken defenders.
- Idle units trading fire from open ground step to cover nearby; mounted cavalry kept out of carbine duels.
- Routes: long moves sent as waypoints along the fastest ground and roads (new `routes.py`, plugin Commands.cs
  "path"); long marches no longer re-sent every 4 minutes; units outside the field at a new phase walk in first.
- Phase-relative minutes (launch, TEMPO, reserve commits); assault charges from 200 at most and together;
  aggressive doctrine keeps a single brigade in reserve.
- Mixed command: the model gives the macro command of up to 2 assaults ("assaults": objective, group, approach,
  launch now / wait / auto / release); the server keeps it and does the micro-management.
- The AI panel empties at the end of the battle and when the server disconnects; the AI's order arrows are hidden
  (`overlay.show_ai_orders` shows them for testing).
- Multi-phase battles: the map's own objectives (named by no goal) are targets too; two auto assaults when two
  objectives are to be taken; TIME LEFT in minutes.
- Cohesion (new `cohesion.py`): lone brigades brought back, no chasing of skirmishers or cavalry by the line.
- Battles left without an end screen are reported as "interrupted" (no points).
- Time as a share of the phase (timer left + time spent in the mission, plugin MissionGoals.cs
  "missionElapsedS"): TEMPO, assault deadline and reserve commits; right after loading a save too.
- Short battles: units far from every enemy get a short line (not batteries); no "facing enemy" flag.
- Cohesion: chases on a leash of 450 from friends; a stopped brigade under fire steps back out of reach.
- Fewer calls: the model is called for macro events only (sizeable new enemy force, brigade broken, morale
  drop 0.3, heavy losses), 2 quiet turns in a row at most, 330 s at most between calls.
- Lighter prompt: positions rounded to 10, defaults not written (full strength, full ammo, ammo auto, mounted),
  enemy equipment shortened, your units' fixed equipment only in the cached roster, short battery lines.
- Feedback and support: J&P Discord link in the README, the user guide and START_HERE.
- Synchronised assaults (pincer or two objectives); separate state per assault (no false release after losses).
- Charge distance by the ground (500 open, 200 slow); close charges at 200.
- Final charge (new `final_charge.py`): with 20 minutes left every fresh brigade closes in and all charge.
- Scouting perks: with the perk bonus files only the effects count (J&P "Recon_course" is a charge perk);
  `cavalry.scout_words` is the fallback for perks with unknown effects.
- `doctrine.aggressiveness` (0 to 1): one knob for the general's temper, driving attack, stop-loss, assault and
  fire-response settings.

## 0.1.2-beta (2026-11-10)
- Short and large battles (`scale` in config.json): from 40 combat units the prompt is compacted (short
  lines for units far from the fight, enemy detail only near your units, capped lists, orders by id).

## 0.1.1-beta (2026-11-10)
- Token usage printed after every model call and totalled in the battle report.
- Fixed equipment of your brigades given once in the cached system prompt (YOUR BRIGADES roster).
- Repeated explanations moved to READING THE STATE in the system prompt.
- `game_rules.md` and `strategy.md` merged and cleaned up (outdated stop-loss and TRADE rules fixed,
  mission-specific notes removed).
- Quiet turns skipped: no model call when nothing changed that needs a decision.

## 0.1-beta (2026-11-09)
- First public beta: plugin (11 classes) and planner server.
- Mission goals and briefing read from the game; ATTACK / DEFEND / TRADE plan; attack by default when the
  player holds the objective the AI needs; assault plan with staging area, assault group and launch.
- Server-side doctrine: morale relief and replacement, reserve commitment, stop-loss, artillery guard,
  canister, limbering (forced unpack after failed tries), supply wagons with safe routes, cavalry roles and
  riding down skirmishers.
- Battle reports, scoreboard per model, after-action review, in-game reasoning panel (F6).
