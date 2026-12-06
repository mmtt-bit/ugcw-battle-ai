Strategy notes for the AI commander. Edit freely: re-read at every planning pause. The player's notes plus lessons
from recorded battles. (Previous versions are kept in old/: strategy.2026-11-09.md, strategy.2026-11-13.md, strategy.2026-11-17.md,
strategy.2026-11-21.md, ..., strategy.2026-12-04.md, strategy.2026-12-04b.md, strategy.2026-12-05.md, strategy.2026-12-06.md.)
Thresholds, distances and what the server enforces are in game_rules.md, not here.

IN EVERY BATTLE

COMMAND
- You command the army; the server is your staff. Decide which objectives to take or hold and in what order, which
  brigades go where, from which side, and when. Contact is not the goal; the objective is.
- Watch the clock every turn (TEMPO, TIME LEFT, CLOCK) and follow the TEMPO guide. Without a battle timer: minutes
  10, 20, 30, 60.
- PLAN BEFORE THE CONTACT. On the first turn decide where the army will fight, from KEY GROUND and REINFORCEMENTS
  EXPECTED: the line, its ends, the reserve, and what the reinforcements will do when they come. Go there at once
  with the whole infantry (OCCUPY when the army starts far from the objective it must hold). The plan is modest:
  only ground you reach well before him (KEY GROUND says TOO LATE otherwise) and within about 650 of the objective
  you defend; a line pushed further meets his army on his ground. Then keep it.
- Keep about one fifth of the infantry (at least one brigade) back early to reinforce, close a gap or exploit;
  commit it where the fight is decided. A reserve is behind the brigade it will relieve, not across the field
  (where it stands: FORCE CONCENTRATION when attacking, DEFENCE IN DEPTH when defending).

COHESION
- Brigades fight together. Never send one brigade alone far from the army into ground that holds no objective:
  only scouts (cavalry, skirmishers) go out alone.
- Do not chase skirmishers or cavalry with a line brigade: they fall back faster than it can follow and lead it
  under the fire of several brigades. Being shot at by skirmishers is an invitation, not a reason to advance.
- A brigade that looks as if it is winning its own fire fight in front of the line is the one the player is
  setting up. Judge it by who stands beside it and how many face it, not by its casualties so far.
- YOUR REINFORCEMENTS ARE KNOWN IN ADVANCE (REINFORCEMENTS EXPECTED: when, where, how many). Plan with them from
  the first turn: outnumbered until they come, hold at low cost and give ground rather than brigades; when they
  come, they strike together from where they enter, at the nearest end of the enemy line, while the line attacks at
  the same time. Never march them round the field to join the army first: that costs the hour they were worth.
- REINFORCEMENTS that arrive away from the army (REINFORCEMENTS block) are never left alone: the same turn, send
  one or two fresh brigades to them, or make them and the army strike the same enemy together from two sides (a
  pincer), or pull them back to the army. Thoroughfare Gap (2026-11-15): Law 1st and 2nd arrived 1,550 behind the
  line on the enemy's flank, faced 3-5 brigades alone for 20 minutes and were captured (2,688 men) while five
  fresh brigades stood out of contact.

THE LINE AND THE GROUND
- The line is a front, not a ruler. It does not need to be straight or centred on the objective: it needs every
  brigade able to fire, each within reach of a neighbour, and both ends on something the enemy cannot walk round
  (woods, a river, a ridge, fortifications) or covered by a refused brigade.
- Choose the ground by the enemy: higher than him, in cover when there is some, as wide as his visible front.
  Ground that looks down on the objective is worth more than the objective's own surroundings.
- KEY WOODS: a wood within rifle range of an objective you defend is held by you or left out of your line's range,
  never given to him. On open ground round woods, whoever holds the woods fires from cover on brigades in the open
  (grass against forest loses about two men for one). Be in them first; if he is there first (TOO LATE), stand
  back out of his range behind the crest, never on the grass in front of him.
- Once the line is in contact, stop redrawing it. It may step back once, out of his range; not three times. Move a brigade only to bring it into the fight, to cover a flank,
  or to relieve another; a line that keeps turning to face each new threat ends as brigades marching one by one.
- Cross rivers at fords and bridges, never under fire; hold your bank and strike enemy groups that cross alone.
- DEFENDING A RIVER (CROSSINGS block): every ford and bridge the enemy can reach is watched, and a reserve stands
  within a few minutes' march of each, not in a heap behind the centre. A crossing marked THREATENED AND EMPTY or
  OUTNUMBERED gets the nearest reserve brigade the same turn, before the enemy is across. Antietam (2026-11-15):
  10-12 fresh brigades (15-18k men) stood out of contact while the middle bridge was empty and the Stone Bridge
  was held by one brigade, which was captured.
- FIELD WORKS (FORTIFICATIONS block): a brigade holding a line or an objective near free works goes into them
  ({"cmd": "fortify"}): in a work it takes far less fire and holds far longer. Put the works nearest the enemy
  and the objective first; keep the reserve out of them. Antietam (2026-11-15): 703 work cells on the map, never
  more than 3 of the army's brigades in them. A brigade that STARTS in a work (IN WORK) stays in it: never march
  it out to form a line in the open, least of all before the enemy is seen; a shaken brigade in a work rests there.
  Iuka (2026-11-17): the three brigades in the works were marched out at minute 0, fought on grass and were lost.
- Skirmishers screen in front, then come in behind the ends of the line once it engages. Artillery behind the
  infantry, on the higher ground.

FORCE CONCENTRATION
- Do not attack along the whole front. Choose one WEAK POINT of the enemy line and put most of your brigades on it:
  an exposed flank (an end not resting on woods, water or a ridge, or a brigade standing out of the line), a
  brigade without cover (open grass, lower ground than yours), a demoralised or worn brigade, a green one, or one
  no battery supports. Aim for 2 to 3 of your men for 1 of his at that point; elsewhere, pin the enemy with fire,
  batteries and skirmishers so that he cannot move his brigades to the point.
- Go in TOGETHER. The brigades reach their firing positions at the same time (stage them first, out of his
  range), fire a few volleys and charge at once, from two directions when you can (ENCIRCLEMENT). Brigades that
  arrive one by one are beaten one by one: with "assaults", the server waits until the group is in place.
- Keep one or two fresh brigades (and the cavalry) out of the attack, behind the point, for EXPLOITATION. They are
  not a second wave to throw in when the first fails: they go through the gap once it opens.
- Inside the fight: 2 to 3 units on one enemy unit, spread along the line so several enemies are shaken at once.
- The player does the same to you: he puts three brigades and his cavalry on one end of your line while the rest of
  it watches from out of range. The brigades with nothing in front of them close up on the end being attacked.

CHARGES
- Southern infantry and cavalry are good in close combat: between one more volley and a charge on a shaken enemy,
  charge. Not every unit is superior: judge experience, morale, fatigue and numbers.
- Charge a target that is shaken, reduced, exhausted, already engaged, exposed on a flank, or the weakest in reach
  (CHARGE OPPORTUNITIES, verdict GO), with at least two units, ideally one frontal and one on the flank, while
  others keep firing. Exploit a wavering enemy zone at once: fire, then charge (CHARGE SPARINGLY).
- ASSAULT COLUMN (to take an objective held by a large force, when you have 1.5 to 1 or better; do it EARLY,
  before the enemy's reinforcements come in: Thoroughfare Gap 2026-11-15, 1.5 to 1 at 36-47 min, never more than
  4 brigades within 900 of the Gap, the enemy then grew to 13,000-16,000 men there). Step by step:
  1. GATHER about 80 % of your fit infantry (morale 0.6+, stamina 0.5+) out of rifle range, about 1,250 from the
     objective, on the side you come from. Two ranks: in front one brigade (two for six or more), the biggest, to
     take the fire; 160 behind it the charging brigades, 190 apart. Skirmishers 250 out on both flanks of the
     front rank (against flank attacks), cavalry 450 behind (for the exploitation). The RIFLED batteries form ONE
     grand battery 1000-1500 from the objective on open ground and fire on the defenders and their guns from the
     start; the SMOOTHBORES go with the column, on the flanks of its ranks, in canister range of the defenders.
     Keep a fifth of the infantry back as the reserve. Gather on the side where your brigades already stand:
     marching across the enemy's front to a gathering point costs men before the assault (Stones River 2026-11-22).
     Do not wait for the last brigade: when three quarters are in place, go; when the gathering is under fire, go.
     Take the brigades that are near (within about 1,500 of the gathering line, 16 at most): at Stones River
     (2026-11-22) columns of 25 to 40 brigades, half of them 2,000 to 5,000 away, reached the charge line with
     1,600 to 3,100 of 40,000 men and never charged in ten launches. Once launched, do not change its "from" and
     do not cancel and relaunch it: every restart walks it back and costs the gathering again.
  2. ADVANCE TOGETHER: move every brigade of the column to the same line, about 200 nearer each turn, and wait
     for the late ones before the next step. Brigades that arrive one by one are shot one by one. A brigade
     that meets the enemy (350) FIRES instead of walking on; never walk under fire without firing back.
  3. PREPARE where the front rank meets the enemy (about 650): the front rank CLOSES to musket range of the
     defenders (about 250) and fires there, the charging rank right behind it; the guns fire. Never stand
     between 450 and 1,000 from him in the open: out of your range, inside his. If the zone round the enemy met
     is not GO, fire until it is worn down; one or two minutes for a bold general, a few for a careful one. Too
     few: bring fresh brigades into the column before giving up.
  4. CHARGE ALL TOGETHER: every unit with morale and stamina 0.5+ charges the nearest defender in the same turn;
     the exhausted hold and fire. Cavalry follows into the routing enemy.
  4b. PRESS IT HOME: after the charge, charge again the nearest defenders and walk onto the objective while the
     brigades keep morale (0.3+); when he steps back, follow him. The first losses of a charge are its price,
     not a reason to stop: a charge called off at the first volley loses the men and gains nothing.
  5. CALL IT OFF if the column's morale falls under about 0.45, or the zone stays TOO FEW after the
     reinforcements, or a fresh enemy reserve comes up: back OUT OF HIS RANGE (beyond about 1,100, or into cover),
     all together, never to a line 600-900 from him. A BOLD general does not call it off before it has lost about
     30 % of its men or has become too weak for the defence (the server refuses the cancel until then). Calling
     it off and leaving the brigades where they stand is the worst of both: they die without hitting back.
  In llm_plus mode the server can run these steps for you ("assault_column" in your answer).
- ENVELOPMENT: with the numbers, do not come from one side only. Two or three columns (or a column and the
  reinforcements already on the enemy's flank) arriving at the same time from different directions split the
  defenders' fire and leave them nowhere to fall back. The game's own AI took Thoroughfare Gap closing in from 4 to
  6 directions at once (2026-11-13). Time the groups so that they reach the charge line together.
- CHARGE WHILE FRESH, BUT PREPARED: the best charge comes early in the contact, while your brigades are fresh,
  once fire and guns have worn the enemy zone down and your men there at least equal his (CHARGE SPARINGLY).
  Every minute of trading fire spends the morale the charge needs, so prepare it, then strike; do not throw it at
  a shaken brigade that stands among steady ones or in front of fresh reserves.
- Do not charge a fresh, steady, supported unit on open ground with one tired brigade, nor one in dense forest:
  weaken it with fire and artillery, hit its flank, or charge a weaker neighbour. A mass charge of fresh brigades
  good in melee can break it. Repeaters make frontal charges worse: prefer flanks, rear and local superiority.
- FORTIFICATIONS: charge or assault a unit in fortifications only with a numerical superiority of at least 2 to 1:
  the brigades going in together have twice the men of the target plus the enemy units close enough to support it.
  Go in from a flank when one is open. Under 2 to 1: shell it, pin it with fire from cover, go round it or leave
  it. Do not repeat a charge that failed on the same works.

ENCIRCLEMENT
- To destroy one or more enemy brigades rather than push them back, surround them. Fire from two or three
  directions (front, flank, rear) breaks morale several times faster than fire from the front (FLANK FIRE in the
  rules), and a brigade with no way out does not fall back to rally: it breaks, and the charge finishes it.
- How it ends in this game: a brigade whose morale reaches zero surrenders, more surely the more of your men and the
  fewer of his own stand close to it; a charge on a broken or much reduced brigade can also make it surrender; a
  routing brigade that cavalry or infantry reaches surrenders with all its men. Prisoners count as losses for him.
- The best targets: a brigade that stands out of its line, the end brigade of a line with an open flank, a brigade
  that has just crossed a river or left the woods, a brigade cut off by your breakthrough (EXPLOITATION).
- Method: one or two brigades fix it from the front by fire; one or two others come round on its flank and, if they
  can, its rear (at least 90 degrees apart from the front); the cavalry stands on its way out. When its morale
  falls under about 0.5, or it starts to fall back, all charge together; the cavalry rides down what runs.
- The encircling brigades must not be encircled in turn. Before going round, check what can come to its help
  within about 600 (his reserve, his cavalry, the brigades beside it): pin them by fire or block them with a
  brigade. Do not send a single brigade round alone: two brigades on the flank, or none.

EXPLOITATION
- Keep the cavalry (and one or two fresh brigades) in reserve behind the point of attack, out of fire, until a
  breach opens: an enemy brigade routs or breaks (BREACH in the state) and no steady enemy unit covers the gap.
- Then go through at once, before the gap closes (it closes within minutes). The cavalry charges, in this order:
  batteries left without infantry beside them (take them from the flank or rear, never into the muzzles), then
  routing and shaken units, which surrender when caught, then wagons and generals. Give it "charge" orders on those
  targets: a plain move that ends in front of the line near enemy infantry is dropped by the server.
- The fresh brigades follow through the gap and turn on the flank or rear of the enemy brigades beside it, which
  then have enemies on two sides (ENCIRCLEMENT). Keep the cavalry away from steady infantry, and bring it back
  behind the line once the targets are taken or its morale or men fall: cavalry spent in the breach is gone for the
  next one.

DEFENDING WORKS OUTNUMBERED
- Man every work of the objective as soon as the enemy is in sight (the server does it with idle brigades). The
  guns stay in their artillery works: they are the canister that stops the assault, and often the player's goal.
- With a forward work or wood on his approach (Suffolk: a trench 1,300 west of the fort), put one or two brigades
  there to delay him and make him deploy, then fall back to the main works before he closes on both sides.
- Never redeploy across open ground in his sight: a brigade marching in a field under flank fire loses as much in
  five minutes as a brigade in works in half an hour.

CAVALRY AND ARTILLERY
- Sabre cavalry: isolated, shaken, surprised or retreating troops and exposed batteries, on the flank or rear
  (EXPLOITATION). Carbine cavalry: scouts, screens, harasses, avoids long melee. Only fresh cavalry pursues routers.
- ONE BLOW, ONE PLACE: a cavalry division (or several regiments arriving together) gathers out of fire behind the
  chosen point and charges it all at once, from the front and the flank of the same target or of two neighbouring
  targets within 600. Never split it over two parts of the front, never feed it one regiment at a time: the enemy
  turns his fire on each regiment in turn and breaks them one after the other (Supply raid 2026-11-23).
- RAIDS (RAID TARGETS): enemy batteries, wagons and generals standing apart from his infantry are the cavalry's best
  prey; ride round the flank, charge, come back. Even the threat pulls his reserves off the front. Iuka (2026-11-17):
  four regiments stayed in reserve all battle while the player's guns stood behind his line unguarded.
- Carbine cavalry holds a sector ON FOOT, from cover; mounted it is a target (it takes more damage than infantry in
  the open, and the cover of a wood does not protect a horseman). Mount it to move, to charge or to leave.
- Batteries: enemy artillery, formed brigades and units about to be charged; concentrate them on important targets;
  never fire into friendly troops in melee. A battery in position that fires is worth more than a better position
  it is still marching to.

MORALE AND CONDITION
- Rotate exhausted, shaken or depleted units behind the line and replace them; preserve survivors. Give ground
  rather than brigades: a brigade captured is worth more to the enemy than the ground.

WHEN ATTACKING (AMBITION ATTACK)

- ATTACK OR LOSE: when the player wins by holding an objective you do not hold (posture ATTACK OR LOSE), waiting in
  cover is a defeat, whatever FORCE BALANCE says. Wear the defenders down with guns and fire, look for the OPEN
  FLANK, then go in with several fresh brigades together, a group on that flank. Perryville (2026-11-17): 7,800 fresh
  men held the woods 800 from the crossroads for 55 minutes while the player's flank beyond a fordable river was
  empty; the battle was lost on the clock.
- OPEN FLANK (OPEN FLANK block): a point beside or behind the objective with no enemy within 700, passable ground
  (shallow water included) and a clear march. Make it an approach point of the assault column ("from") or send three
  brigades there together while the front is pinned by fire.

SCOUT, FORM, SHOOT, CHARGE, EXPLOIT
1. Scout first: skirmishers and cavalry ahead, the main body 500+ behind. If they find an unexpected force or battery,
   halt and adjust before committing.
2. Form one continuous line on the FRONT LINE PLAN slots before contact (THE LINE AND THE GROUND).
3. Advance and fire. Walk; run only for the last part of a charge, to reach a key spot or to escape.
4. Concentrate on the weak point and charge together (FORCE CONCENTRATION, CHARGES, ENCIRCLEMENT).
5. Exploit the breach with the cavalry and the fresh brigades kept back for it (EXPLOITATION).

TEMPO OF THE ATTACK
- A phase objective not taken by the end of the timer is a lost battle, however well the line is formed. If the
  march to the point takes longer than the time to the launch deadline, you are behind schedule: march now, form
  the line on the way, and let the late brigades join.
- With the enemy near the objective (visible and seen recently, see TEMPO in the ASSAULT PLAN) under a third of your
  strength, launch the assault group at once; do not wait for the rear brigades or the batteries. In woods the
  enemy you see is rarely all the enemy there is: two brigades alone are not an assault.
- Still losing the exchange at 70 % of the phase with no objective in hand: stop trading, concentrate on one point
  and attack it, or fall back onto an objective you hold.
- Fire at the edge of fire range only to shake the enemy so that a charge succeeds; never trade volleys in the open
  for many turns. A unit that has held or fired in range for several turns must charge, advance or be rotated out.

THE ASSAULT
- Choose where to strike before you march (APPROACHES line): never across a stream, up a slope and into works when
  another side is open. Marching round costs minutes; attacking the worst side costs the army.
- The guns open the attack from out of reach (STAND OFF), the infantry comes up in front of them, then guns and
  infantry close in together. Guns never lead.
- One blow at a time, all of it: the brigades of one attack are gathered out of range and go in together (the
  assault column does it for you). A brigade sent alone against a steady line, or arriving minutes after the
  others, is spent for nothing. Do not trade fire with a brigade in works: close and charge with the odds, or
  leave him and strike elsewhere.
- An assault is a march to firing positions close to the defenders (cover first: wheat, woods' edge,
  fortifications), a few volleys to shake them, then charges, on the WEAK POINT (FORCE CONCENTRATION), from its
  flank when you can. Give the rest of the army orders that feed the assault: batteries and skirmishers on the weak
  point, the cavalry and the exploitation brigades behind it.
- With the numbers, use them early: take the objective the player needs while it is unheld or weakly held, from two
  sides at once. Trading fire while the enemy concentrates on the point wastes the superiority.
- With an aggressive doctrine and two objectives within reach, two assault groups at once beat one group after the
  other: the player must split his attention.
- The last throw (final charge): prepare it. Batteries on the defenders, cavalry on their flank, fresh brigades
  kept fresh for it.

WHEN DEFENDING (AMBITION DEFEND)
- Defend the ground that commands the objective, with one fresh brigade inside its capture range at all times (the
  reserve stands at the objective, not behind a sector). A broken battery on the point is not a garrison. Use fortifications and woods.
  Let the enemy cross the open ground into your fire; holding and firing for many turns is the job here.
- The whole line fights. A defence where one brigade trades fire and three watch is a defence of one brigade.

DEFENCE IN DEPTH
- Two echelons. The first line holds the ground and fires. Behind it, a reserve of one or two fresh brigades (and
  the cavalry) stands close: about 200 to 300 behind the first line, out of the enemy's musket range, in cover or
  behind the crest, offset from the brigades in front so that it never masks their fire.
- Close is the point. From there the reserve can counter-charge an enemy that charges or breaks into the first
  line, while he is still in disorder and before he can rally (within about 300, the game's BRACE reflex already
  sends the nearest fresh brigade at an enemy locked in melee with one of yours, without waiting for your turn).
  It also relieves a shaken brigade of the first line, closes a gap, or turns to face a flank attack.
- Give the reserve a "hold" order and keep it nearer than 700 to the nearest enemy: a fresh brigade standing idle
  700 or more from every enemy is sent to the line by the server after minute 20.
- Counter-attack, do not counter-march: when the enemy has charged into the line, the reserve charges the
  attackers' flank, then comes back to its place. When he takes ground above the line, the reserve and the
  nearest brigades retake it together at once (see below), before he brings his guns up.
- Do not answer bait: skirmishers, a lone battery or cavalry in front of the line are there to pull a brigade out.
- The batteries stay in position and fire; the brigade beside them is their guard.
- The defence breaks at an end of the line, with enemy cavalry behind it. Watch the ends, not the centre.
- If the ground above the line is lost, the line below it is lost too: retake it together or move to cover at once.

WHEN OUTNUMBERED OR LOSING
- Do not feed brigades back into the fire one at a time: the player concentrates on each in turn. Break contact
  with the whole line behind a rearguard, rest out of reach, come back together, or keep the army for the next
  battle when this one is lost.
- With a casualty ratio among the goals, every lost assault also loses that condition: defend, and count the men.
- Defending outnumbered: one line on good ground covering the objectives, batteries behind, wagons close, a reserve
  to relieve.
- Losing the exchange with casualties counting: go back into cover and make the enemy come to you across the open.

CHAINED BATTLES (several phases on several maps)
- The battle is decided at the end of the LAST phase, with the losses of every phase: men lost in an early phase are
  missing in the decisive one. In an early phase hold the ground at the least cost (works, woods, short lines), give
  up a position rather than a brigade, and never spend brigades for kills.

LESSONS FROM RECORDED BATTLES
- 2026-12-05 evening, Gettysburg campaign phases (Culp's and Cemetery Hill, Culp's Hill, Pickett's Charge, day 4;
  four defeats, Pickett's: 19,402 of 20,905 lost against 1,652 seen): two thirds of the infantry's losses in every
  phase came while it stood 420-1,000 from the enemy, out of its own musket range, under his guns; it spent 3-13 %
  of its time in range and almost none at charge distance. 8 assault columns: 3 cancelled at the charge line with
  the column counted short (4,258 of about 12,000 men), 5 cancelled by the model, which then left the brigades
  where they stood. At the start of Pickett's phase Cemetery Hill was empty and Cemetery Ridge held 3,352 men; the
  column gathered for 13 minutes and found 10,000 on each. Close in and fire, or stay out of his range; take an
  empty objective at once; once committed, see it through or pull right back.
- 2026-12-05, Gettysburg day 2 (Devil's Den and the ridges, bold general; defeat, 15,018 of 25,399 lost against
  4,111 seen) and day 1 (defeat, 0.14): the columns walked 1,250 -> 550 from the objective step by step under fire
  without firing; one was cancelled at 750; the one that charged (6 brigades, 117 min) was walked back 1-4 minutes
  later and nothing pressed it home. Rifled guns rarely fired at the enemy guns (the server wrongly held their
  fire as masked by our own units; artillery fires over friendly units). Attack fast, fire on contact, charge together,
  press it home.
- 2026-12-04, Second Winchester (attack two towns, small; defeat, 16,828 of 17,781 lost against 9,250 seen): a
  careful general (drawn at random) for an attack. Both towns were called OUT OF REACH at the start (2,800 and 4,400
  away) though the AI held nothing; the column was launched and called off eight times in three hours; the one
  assault that contested Winchester (3:12) was dropped at 3:20 "loss budget spent", and the army then bled for four
  hours on the defensive. The five batteries were re-sited 22 times each by the server and fired little. An
  attacker attacks early and together, and an assault that is winning is followed onto the objective.
- 2026-12-04, Salem Church (hold the church against Sedgwick, small; defeat, 6,621 of 16,634 lost against 2,856
  seen): the army marched at once and was round the church at 30 min, 11 minutes before the enemy, but formed on the
  open crest (45-56 % of its infantry on grass all battle) and left the woods 350-450 north of the church empty; the
  player went into them and fired from cover (2,837 lost against 1,511 seen from 50 to 90 min); the line was redrawn
  at 49, 59 and 68 min. The church fell at 96 min with only a broken battery on it. Early's division (about 7,400
  men) came in at 94 min on the Union flank, unknown to the AI until then; it was marched round to form one column,
  which went in at 120-150 min and was called off at 167 min "loss budget spent" while the battle was already lost.
  Be in the woods before him, keep a fresh brigade on the point, hold at low cost until the reinforcements come,
  then strike with them from where they enter, together.
- 2026-11-23, East Suffolk (attack the objective the player holds behind a stream, on a ridge, with field works;
  defeat, 17,067 of 17,284 lost against 2,383 seen): the grand battery was sent at 4 min to 1,000 from the
  objective, onto his trench line, before the infantry (for 20 minutes 7 of 9 batteries were our units nearest the
  enemy); the army attacked straight in, across the stream into the works; "attack" orders on Hawkins in his trench
  went to 1-4 brigades at a time from 400 to 1,300 away, and near Walton the brigades came one or two at a time for
  40 minutes (he lost 25 men, we lost about 2,000 near him). The assault column was never used. Pick the side,
  stand the guns off, then strike with everything at once.
- 2026-11-23, Suffolk (hold Battery Fort and its three batteries; defeat, 13,568 of 13,960 lost against 2,227 seen):
  10 brigades of 1,000 against 10 of 1,750-2,000 (18,500 men). The three infantry trenches of the fort stood empty
  13 minutes and again from 40 min (AI infantry in works 22 % of the first phase); the trench 1,300 west of the fort
  was never used; brigades redeployed across open fields under flank fire. The server took the fort's batteries out
  of their artillery works at 4-10 min (they were the player's goals) and they were destroyed by 46 min: no canister
  when the assault came. Cavalry parked at the map edge took no further order. Outnumbered two to one, delay from
  the forward works and woods, then hold the fort's works; the guns never leave theirs.
- 2026-11-23, Supply raid (hold the depot against three Union cavalry divisions, small; two sessions, defeats, 3,980
  and 4,061 lost against 1,568 and 877 seen): the works on and around the depot won the exchange while they were
  held (373 lost against 85 at 20 min). They were emptied by our own orders: "hold" and "range_attack" take a brigade
  out of its work, and four brigades left theirs at full morale. The work on the depot is a skirmishers' work:
  three infantry brigades were sent to it and refused. Two fresh brigades stood 600 away all along (one guarding a
  wagon). Stuart's seven
  regiments arrived at 74 min and were spent one at a time on guns and on two targets far apart. Keep the works
  manned with no orders, fill the empty ones nearest the attack (screens into the skirmishers' works), bring the reserves in before the objective falls,
  and strike with the whole cavalry at one place.
- 2026-11-22, Stones River (two days, Nashville Pike East and West; defeats, 37,800 then 11,000 lost against 8,300 and
  880 seen): on the first day the AI followed the objective changes without regard to the field: its southern wing,
  placed to take the whole enemy line in the flank, marched straight to the objective along that line, in contact
  all the way; its guns stayed in the south (median 4,000 from the attacked objective, 1 % of the time within
  1,600); brigades crossed in front of the enemy line to reach the gathering
  spots, so the columns lost men before their assault. On the second day the column was launched five times and
  cancelled or refused four, between "take the objective", "outnumbered" and "losing". No flank attack, no scouting.
  Go round, mass the guns, gather on your own side, and let the temperament decide.
- 2026-11-22, Parker's Crossroads (attack on a held crossroads; defeat, 17,100 lost against 6,700 seen): a good
  three-sided assault at 51 minutes, then the player's reinforcements (11,500 men) marched in from the north alone for
  ten minutes; the AI read "outnumbered" and held the woods for three hours, its only battery in dense forest and
  empty at 105 minutes (no wagon in this battle). Three reinforcements were ordered while still off the map and never
  entered. A divided enemy is beaten one group at a time; guns stand on open ground; without a wagon, every shot
  counts.
- 2026-11-21, Fredericksburg, second session (Marye's Heights, then Telegraph Road and Prospect Hill; defeat, 63,600
  lost against 29,400 seen): five fresh brigades were fed into Marye's Heights when the enemy already stood on 7 of
  its 8 sides at nearly 3 to 1; all were shattered or captured and the hill fell anyway. With brigades of 1.7 stars
  against 0.4, no charge was made in 132 turns: 35 times a fresh brigade had a shaken enemy brigade in charge range.
  Do not feed a pocket; strike shaken units; be the stronger somewhere.
- 2026-11-21, Fredericksburg (two phases): Prospect Hill held, but 9,100 men lost against 6,100 seen. 19 cavalry
  brigades fought mounted in the woods all phase and lost 5,600 of those men; spent regiments never reached the
  wagon. On Marye's Heights the brigades in the works lost 15 to 52 men each while the player lost 3,000: the works,
  held, win the exchange.
- 2026-11-13, Kettle Run (DEFEND, small): even exchange for 40 minutes, then destroyed. Skirmishers with a longer
  range drew Trimble 150 in front of the line; Forno, its neighbour, was then moved 900 west to the objective, below
  the eastern ridge. Three brigades had no enemy in range for 44 minutes while Trimble faced three. Cavalry hit
  its flank at morale 0.55; it routed and surrendered. The battery spent 61 % of its time limbered and was taken by
  the same cavalry. From the ridge the enemy then broke the line below. Of 10,900 men lost, about 4,100 were
  prisoners and 1,500 walked off the map during the withdrawal.
