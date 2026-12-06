"""0.1.4 WIP16: the ASSAULT COLUMN, a macro command of the model executed by the server in llm_plus mode.

Thoroughfare Gap (2026-11-15 11:42, llm_plus): at 36-47 min the AI had 15,800 men against 10,300 seen, yet never
more than 4 brigades within 900 of the Gap; one melee in three hours. The game's own AI on the same map (dry run,
2026-11-13 14:31) closed in from 4-6 directions with 4-7 brigades within 900, 13 melees in the hour, took the Gap
at 62 min. Marc's design: gather a large force (about 80 % of the infantry), one or two brigades in front to take
the fire, the charging brigades behind; advance so that all arrive together; at 500-600 from the objective every
unit charges except the exhausted; prepare with the guns when the advantage is not certain; skirmishers on the
flanks, cavalry behind for the exploitation. Several approach points split the column into groups that arrive
together from several sides (envelopment).

The model sends, in its answer:
  "assault_column": {"objective": "<name>" | [x, z], "from": [x, z] | [[x, z], [x, z]], "go": true}
  "assault_column": {"cancel": true}
Phases: gather (out of range, in two ranks per group) -> advance (step by step, every group on the same line, the
next step only when the units have closed up) -> prepare (at the charge line, fire until the zone verdict is GO,
for at most prepare_max_s) -> charge (every unit with morale and stamina 0.5+ charges the nearest enemy) -> done.
Cancelled by the model, when the column's average morale drops under cancel_morale, or when the zone count stays
TOO FEW / RECONSIDER for too long at the charge line: the column then falls back to its gather line.
"""
import math

from prompting import DEAD_STATUSES, charge_zone, split_units, unit_status
from ratio import ratio_text

DEFAULT_COLUMN = {
    "enabled": True,
    "share": 0.8,               # share of the fit infantry taken into the column (the rest is the reserve)
    "fit_morale": 0.6,          # a brigade is fit for the column with this morale...
    "fit_stamina": 0.5,         # ...and this stamina
    "gather_distance": 1250.0,  # front rank of the gather line, from the objective (out of rifle range)
    "gather_clear": 700.0,      # WIP18: no visible enemy within this of a group's gather spots...
    "gather_step_back": 100.0,  # ...else its line steps back along the approach by this...
    "gather_max_back": 600.0,   # ...up to this much
    "rank_gap": 160.0,          # the charging rank stands this far behind the front rank
    "file_gap": 190.0,          # brigades side by side this far apart
    "screen_count": 1,          # brigades in the front rank per group (2 for groups of 6 or more)
    "gather_ready": 0.75,       # share of the units within gather_tolerance of their spot to start the advance
    "gather_tolerance": 160.0,
    "gather_timeout_s": 600.0,  # the advance starts after this, without the late ones (WIP22: 720 before, and waited)
    "gather_loss_go": 0.06,     # WIP22: the column lost this share of its men while gathering: it goes at once
    "step": 200.0,              # the column advances by this much per step (WIP29: 150; doctrine 150 + 100 x aggr.)
    "step_ready": 0.8,          # share of the units within step_tolerance of the current step line to go on
    "step_tolerance": 150.0,
    "step_timeout_s": 150.0,    # a step is forced after this, without the stragglers (WIP29: 180; WIP22: 150: 1 unit/s,
                                # the median infantry speed, so half the column fell behind at every step)
    "take_guns": "smoothbore",  # WIP29: the smoothbore batteries go with the groups (close support, canister range);
                                # the rifled ones stay in the grand battery (WIP22: False, all to the grand battery)
    "max_join": 1500.0,         # WIP22: only brigades within this of a gather spot join the column
    "max_brigades": 16,         # WIP22: at most this many brigades (Stones River: 25-40, too many to move together)
    "straggler": 700.0,         # WIP22: at a forced step (or the gather timeout) members farther than this from their
                                # spot leave the column (they become the reserve) instead of being waited for
    "cancel_back": 300.0,       # WIP22: a cancelled column steps back this much, not to the gather line
    "charge_floor": 0.75,       # WIP22: at the charge line, TOO FEW for cancel_wait_s: it still charges with this share of
                                # the defenders' men (doctrine: 1 - 0.5 x aggressiveness)
    "charge_distance": 550.0,   # the front rank's line when the charge is judged (500-600 from the objective)
    "prepare_max_s": 300.0,     # fire at most this long at the charge line before deciding
    "charge_min_morale": 0.5,   # units under this morale or stamina do not charge (they hold)
    "charge_min_stamina": 0.5,
    "cancel_morale": 0.45,      # the column's average morale under this: cancelled, back to the gather line
    "cancel_wait_s": 180.0,     # TOO FEW or RECONSIDER this long at the charge line: cancelled
    "skirmish_out": 260.0,      # skirmishers this far out on each flank of the front rank
    "cavalry_back": 450.0,      # cavalry this far behind the charging rank
    "battery_line": 1100.0,     # batteries of the column this far from the objective, on the flanks (take_guns true)
    # WIP29 (Gettysburg day 2, 2026-12-05, Marc: "the server only walks its troops forward in an assault without
    # deploying them to fire or charge; a charge is called off at the first losses, so the AI hardly attacks; be
    # faster and more decisive, accept losses to win an objective, above all a bold general; smoothbores closer to
    # the infantry"). Measured: the column walked 1,250 -> 550 in 150 steps under fire without firing; its charge at
    # 117 min (6 brigades) was walked back 60-240 s later by the strike module (any charge counted as a "strike" to
    # walk back), and the column had ended at the charge, so nothing pressed it home.
    "contact": 650.0,           # an enemy foot unit this near a front-rank brigade: the column stops and fires (PREPARE)
                                # (WIP31: 400 -> 650; the front rank then CLOSES to fire_line from it, see below)
    "advance_fire": 350.0,      # a member with enemy foot or horse this near fires instead of walking on
    "gun_tolerance": 300.0,     # a column battery fires from where it stands while within this of its spot
    "press_s": 300.0,           # after the charge the column PRESSES this long (doctrine 120 + 300 x aggressiveness)...
    "press_morale": 0.3,        # ...with the members above this morale: charge again the nearest enemy...
    "press_radius": 500.0,      # ...within this of the unit and 700 of the objective, else walk onto the objective
    "cancel_lock": False,       # bold or reckless general (doctrine): the model's cancel is refused in ADVANCE/PREPARE...
    "cancel_lock_loss": 0.3,    # ...unless the column has lost this share of its men or its morale is near cancel_morale
    # WIP31 (Gettysburg campaign phases, 2026-12-05 evening): 16 brigades (about 12,000 men) stood 650-1,100 from
    # Cemetery Hill and 450-950 from its defenders, out of their own musket range; the zone count saw 4,258 of them
    # (only those within 710 of the contact point) against 12,500 and the column was cancelled. 3 of 8 columns ended
    # that way, 5 by the model's cancel, after which the brigades stayed where they stood, under fire.
    "fire_line": 260.0,         # in PREPARE the front rank closes to this from the defender it faces, and fires
    "close_tolerance": 80.0,    # ...within this of fire_line it fires instead of walking
    "count_reach": 1200.0,      # the zone count takes every fit member within this of the contact point (or objective)
    "reinforce_reach": 1600.0,  # TOO FEW at the charge line: fit brigades outside the column within this join it...
    "reinforce_max": 4,         # ...at most this many per column...
    "reinforce_every_s": 60.0,  # ...one batch per this; the cancel wait restarts after a reinforcement
    "withdraw_to": 1150.0,      # a cancelled column steps back out of the enemy's fire (or into cover nearer)
}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xz(u):
    return (u["x"], u["z"])


def objective_point(spec, state):
    """(name, x, z) of the objective named or given as [x, z]; None if not found."""
    if isinstance(spec, (list, tuple)) and len(spec) >= 2:
        try:
            return ("point", float(spec[0]), float(spec[1]))
        except (TypeError, ValueError):
            return None
    name = str(spec or "").strip().lower()
    for o in state.get("objectives") or []:
        if name and name in (str(o.get("name") or "").lower(), str(o.get("id") or "").lower()):
            return (o.get("name"), float(o["x"]), float(o["z"]))
    objs = state.get("objectives") or []
    if not name and len(objs) == 1:
        o = objs[0]
        return (o.get("name"), float(o["x"]), float(o["z"]))
    return None


def parse_directive(data):
    """The cleaned "assault_column" of an answer dict, or None when absent."""
    raw = data.get("assault_column") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return None
    if raw.get("cancel"):
        return {"cancel": True}
    if raw.get("add"):
        add = raw.get("add")
        return {"add": add if isinstance(add, (list, tuple)) else [add]}
    out = {"objective": raw.get("objective"), "go": bool(raw.get("go", True))}
    pts = raw.get("from")
    froms = []
    if isinstance(pts, (list, tuple)) and pts:
        if isinstance(pts[0], (list, tuple)):
            cand = pts[:3]
        else:
            cand = [pts]
        for p in cand:
            try:
                froms.append([float(p[0]), float(p[1])])
            except (TypeError, ValueError, IndexError):
                pass
    out["from"] = froms
    return out


def fit(u, cfg):
    return (u["kind"] == "Infantry" and unit_status(u) == "" and u["morale"] >= float(cfg["fit_morale"])
            and float(u.get("fatigue", 1.0)) >= float(cfg["fit_stamina"]))


class AssaultColumn:
    """One running column (or none)."""

    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_COLUMN, **(cfg or {})}
        self.reset()

    def reset(self):
        self.active = None       # dict while a column runs
        self.last = None         # short text of how the last column ended
        self.pending_back = []   # WIP31: step-back orders of a column the model cancelled

    # ---- starting and stopping -------------------------------------------------------------------------------
    def command(self, directive, state):
        """Apply the model's directive. Returns a text for the server log."""
        if directive is None or not self.cfg["enabled"]:
            return ""
        if directive.get("add"):
            return self.add(directive.get("add"), state)
        if directive.get("cancel"):
            if self.active:
                lock = self._cancel_locked(state)
                if lock:
                    self.active["refused"] = lock
                    return "Assault column: the model's cancel refused (" + lock + ")"
                mine, _ = split_units(state)
                by_id = {u["id"]: u for u in mine if unit_status(u) not in DEAD_STATUSES}
                _, self.pending_back = self._back(state, self.members(), by_id)
                self._end(state, "cancelled by you")
                return "Assault column cancelled by the model (its brigades step back out of the enemy's fire)"
            return ""
        if self.active and not directive.get("go", True):
            return ""
        obj = objective_point(directive.get("objective"), state)
        if obj is None:
            return f"Assault column ignored: objective {directive.get('objective')!r} not found"
        if self.active and self.active["objective"][0] == obj[0]:
            # WIP22 (Stones River 2026-11-22): a new "from" on the running column restarted it from the gather line
            # (at 186 and 216 min, both times in the middle of the advance). The running column is kept; cancel it
            # first to change its approach.
            if [g["from"] for g in self.active["groups"]] == (directive.get("from") or [g["from"] for g in self.active["groups"]]):
                return ""                               # the same column, already running
            return (f"Assault column on {obj[0]} kept ({self.active['phase']}): a new approach needs a cancel first")
        mine, foes = split_units(state)
        o = (obj[1], obj[2])
        froms = directive.get("from") or []
        if not froms:
            # straight from the army's centre
            inf = [u for u in mine if u["kind"] == "Infantry" and unit_status(u) not in DEAD_STATUSES]
            if not inf:
                return "Assault column ignored: no infantry"
            cx = sum(u["x"] for u in inf) / len(inf)
            cz = sum(u["z"] for u in inf) / len(inf)
            froms = [[cx, cz]]
        # WIP22: only brigades within max_join of a gather spot (Stones River: columns of 28-40 brigades with half of
        # them 2,000-5,000 away; the steps went on by timeout and 1,600-3,100 men of 40,000 reached the charge line)
        spots0 = []
        for f in froms:
            dx, dz = f[0] - o[0], f[1] - o[1]
            nn = math.hypot(dx, dz) or 1.0
            spots0.append((o[0] + dx / nn * float(self.cfg["gather_distance"]), o[1] + dz / nn * float(self.cfg["gather_distance"])))
        cands = sorted((u for u in mine if fit(u, self.cfg)
                        and min(_d(_xz(u), sp) for sp in spots0) <= float(self.cfg["max_join"])),
                       key=lambda u: _d(_xz(u), o))
        n = max(1, int(round(len([u for u in mine if u["kind"] == "Infantry"
                                  and unit_status(u) not in DEAD_STATUSES]) * float(self.cfg["share"]))))
        chosen = cands[:min(n, int(self.cfg.get("max_brigades", n)))]
        if len(chosen) < 2 * len(froms):
            return f"Assault column ignored: only {len(chosen)} fit brigades for {len(froms)} approach(es)"
        groups = [{"from": f, "inf": [], "skirm": [], "cav": [], "guns": []} for f in froms]
        dirs = []
        for f in froms:
            dx, dz = f[0] - o[0], f[1] - o[1]
            nn = math.hypot(dx, dz) or 1.0
            dirs.append((dx / nn, dz / nn))
        # each brigade to the group whose approach line is nearest, keeping the groups balanced
        for u in sorted(chosen, key=lambda u: -float(u["hp"])):
            order = sorted(range(len(groups)), key=lambda i: _d(_xz(u), (o[0] + dirs[i][0] * 1250,
                                                                     o[1] + dirs[i][1] * 1250)))
            cap = math.ceil(len(chosen) / len(groups))
            for i in order:
                if len(groups[i]["inf"]) < cap:
                    groups[i]["inf"].append(u["id"])
                    break
        taken = {u["id"] for u in chosen}
        for u in mine:
            if u["id"] in taken or unit_status(u) in DEAD_STATUSES:
                continue
            gi = min(range(len(groups)), key=lambda i: _d(_xz(u), (o[0] + dirs[i][0] * 1250, o[1] + dirs[i][1] * 1250)))
            if u["kind"] == "Skirmish" and len(groups[gi]["skirm"]) < 2:
                groups[gi]["skirm"].append(u["id"])
            elif u["kind"] == "Cavalry" and len(groups[gi]["cav"]) < 2:
                groups[gi]["cav"].append(u["id"])
            elif u["kind"] == "Artillery" and len(groups[gi]["guns"]) < 2 and self._takes_gun(u):
                groups[gi]["guns"].append(u["id"])
        now = float(state.get("time", 0.0))
        for g, dd in zip(groups, dirs):
            g["dir"] = dd
            by_id = {u["id"]: u for u in mine}
            # the front rank: the biggest brigades (they take the fire)
            screens = 2 if len(g["inf"]) >= 6 else int(self.cfg["screen_count"])
            ranked = sorted(g["inf"], key=lambda i: -float(by_id[i]["hp"]))
            g["front"] = ranked[:screens]
            g["back"] = ranked[screens:]
        self.active = {"objective": obj, "groups": groups, "phase": "gather", "since": now, "line": None,
                       "start": now, "charged": [],
                       "men0": sum(float(u["hp"]) for u in mine if u["id"] in taken)}
        return (f"Assault column on {obj[0]}: {len(chosen)} brigades in {len(groups)} group(s), gathering at "
                f"{self.cfg['gather_distance']:.0f}")

    def _cancel_locked(self, state):
        """WIP29: a bold general's column in ADVANCE or PREPARE goes on: the model's cancel is refused while the
        column keeps its morale and has lost less than cancel_lock_loss of its men. Returns the reason, or ''."""
        a = self.active
        if not (a and self.cfg.get("cancel_lock") and a["phase"] in ("advance", "prepare", "charge", "press")):
            return ""                                   # WIP31: the lock covers the charge and the pressing too
        mine, _ = split_units(state)
        ids = {i for g in a["groups"] for i in g["inf"]}
        inf = [u for u in mine if u["id"] in ids and unit_status(u) not in DEAD_STATUSES]
        if not inf:
            return ""
        men = sum(float(u["hp"]) for u in inf)
        avg = sum(float(u["morale"]) for u in inf) / len(inf)
        lost = 1.0 - men / float(a.get("men0") or men or 1.0)
        if lost >= float(self.cfg["cancel_lock_loss"]) or avg < float(self.cfg["cancel_morale"]) + 0.1:
            return ""
        if a["phase"] in ("prepare", "charge", "press"):
            # WIP31 (Marc): the cancel stays possible when the attackers have become too weak to take the objective
            z = self.zone(state, a.get("contact"))
            if z["enemy"] > 0 and z["own"] < float(self.cfg["charge_floor"]) * z["enemy"]:
                return ""
        return (f"bold general: the column goes on, {lost * 100:.0f} % of its men lost, morale {avg:.2f}; it stops "
                f"by itself at {float(self.cfg['cancel_lock_loss']) * 100:.0f} % lost or morale "
                f"{float(self.cfg['cancel_morale']) + 0.1:.2f}")

    def _takes_gun(self, u):
        """WIP29: take_guns true (every battery), "smoothbore" (only smoothbores, for close support) or false."""
        tg = self.cfg.get("take_guns", True)
        if isinstance(tg, str):
            if tg.strip().lower() != "smoothbore":
                return False
            from battery import is_smoothbore
            return is_smoothbore(u) and unit_status(u) == ""
        return bool(tg)

    def _end(self, state, why):
        a = self.active
        self.active = None
        self.last = f"{why} at {float(state.get('time', 0.0)) / 60:.0f} min" + (f" (on {a['objective'][0]})" if a else "")

    def members(self):
        if not self.active:
            return set()
        out = set()
        for g in self.active["groups"]:
            out |= set(g["inf"]) | set(g["skirm"]) | set(g["cav"]) | set(g["guns"])
        return out

    # ---- geometry ----------------------------------------------------------------------------------------------
    def _spots(self, g, dist, live_ids):
        """{unit id: (x, z, facing_x, facing_z)} with the front rank at dist from the objective."""
        o = (self.active["objective"][1], self.active["objective"][2])
        dx, dz = g["dir"]
        px, pz = -dz, dx                                  # along the rank
        fg, rg = float(self.cfg["file_gap"]), float(self.cfg["rank_gap"])
        spots = {}

        def rank(ids, d):
            ids = [i for i in ids if i in live_ids]
            for k, i in enumerate(ids):
                off = (k - (len(ids) - 1) / 2.0) * fg
                spots[i] = (o[0] + dx * d + px * off, o[1] + dz * d + pz * off, o[0], o[1])
            return len(ids)

        nf = rank(g["front"], dist)
        nb = rank(g["back"], dist + rg)
        half = (max(nf, nb) - 1) / 2.0 * fg + float(self.cfg["skirmish_out"])
        sk = [i for i in g["skirm"] if i in live_ids]
        for k, i in enumerate(sk):
            side = -1 if k % 2 == 0 else 1
            spots[i] = (o[0] + dx * dist + px * side * half, o[1] + dz * dist + pz * side * half, o[0], o[1])
        cv = [i for i in g["cav"] if i in live_ids]
        for k, i in enumerate(cv):
            off = (k - (len(cv) - 1) / 2.0) * fg
            d = dist + rg + float(self.cfg["cavalry_back"])
            spots[i] = (o[0] + dx * d + px * off, o[1] + dz * d + pz * off, o[0], o[1])
        gn = [i for i in g["guns"] if i in live_ids]
        close = isinstance(self.cfg.get("take_guns"), str)
        for k, i in enumerate(gn):
            side = -1 if k % 2 == 0 else 1
            if close:
                # WIP29: smoothbores on the flanks of the ranks, just behind the front: in canister range with it
                d, lat = dist + rg / 2.0, half + 80.0
            else:
                d, lat = max(float(self.cfg["battery_line"]), dist + rg), half - 60
            spots[i] = (o[0] + dx * d + px * side * lat, o[1] + dz * d + pz * side * lat, o[0], o[1])
        return spots

    # ---- each state --------------------------------------------------------------------------------------------
    def orders(self, state, model_orders, terrain=None, stats=None, pending_moves=None):
        """(ids taken over, orders) for this state. Model orders for column members are replaced, except
        fallback (a broken brigade may always step back). WIP22: a member already marching to its spot gets no
        new move (a re-sent move restarts the game's path finding: 99 moves for one brigade in one phase)."""
        a = self.active
        if not a:
            return self.after_cancel(model_orders)     # WIP31: a cancelled column steps back out of the fire
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        by_id = {u["id"]: u for u in mine if unit_status(u) not in DEAD_STATUSES}
        live_ids = set(by_id)
        members = [i for i in self.members() if i in live_ids]
        inf = [by_id[i] for g in a["groups"] for i in g["inf"] if i in live_ids]
        if len(inf) < 2:
            self._end(state, "dissolved (too few brigades left)")
            return set(), []
        avg = sum(u["morale"] for u in inf) / len(inf)
        o = (a["objective"][1], a["objective"][2])

        def bump(k):
            if stats is not None:
                stats[k] = stats.get(k, 0) + 1

        if avg < float(self.cfg["cancel_morale"]) and a["phase"] not in ("charge", "press"):
            back = self._back(state, members, by_id, terrain)
            self._end(state, f"cancelled: the column's morale fell to {avg:.2f}")
            bump("assault columns cancelled (morale)")
            return back
        keep = {o_["id"] for o_ in model_orders if o_["cmd"] == "fallback"}
        take = [i for i in members if i not in keep]
        out = []

        def to_spots(dist, allow_fire=False, groups=None):
            res = []
            reached = total = 0
            for g in (groups or a["groups"]):
                for i, (x, z, fx, fz) in self._spots(g, dist, live_ids).items():
                    if i in keep:
                        continue
                    u = by_id[i]
                    total += 1 if u["kind"] == "Infantry" else 0
                    near = math.hypot(u["x"] - x, u["z"] - z)
                    if u["kind"] == "Infantry" and near <= float(self.cfg["step_tolerance"]):
                        reached += 1
                    if u["kind"] == "Artillery" and allow_fire:
                        # WIP29: the nearest enemy in its range; it fires while within gun_tolerance of its spot (a
                        # battery re-sent 150 forward at every step spent the advance limbering)
                        rng = float(u.get("range") or 900.0)
                        inr = [e for e in foes if e["kind"] != "General" and unit_status(e) not in DEAD_STATUSES
                               and _d(_xz(e), _xz(u)) <= rng]
                        tgt = min(inr, key=lambda e: _d(_xz(e), _xz(u)), default=None)
                        if tgt is not None and near <= float(self.cfg["gun_tolerance"]):
                            res.append({"cmd": "range_attack", "id": i, "target": tgt["id"], "auto": True})
                            continue
                    if near > 40:
                        pm = (pending_moves or {}).get(i)
                        if pm is not None and math.hypot(float(pm[0]) - x, float(pm[1]) - z) <= 40:
                            res.append({"cmd": "_keep", "id": i})      # marching there: taken over, nothing sent
                            continue
                        res.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1),
                                    "fx": round(fx, 1), "fz": round(fz, 1), "auto": True})
            return res, reached, total

        def release_stragglers(dist_of_group):
            """WIP22: members farther than `straggler` from their spot leave the column (the reserve)."""
            gone = []
            for g in a["groups"]:
                sp = self._spots(g, dist_of_group(g), live_ids)
                for i in list(g["inf"]):
                    if i in sp and i in by_id and math.hypot(by_id[i]["x"] - sp[i][0], by_id[i]["z"] - sp[i][1]) > \
                            float(self.cfg["straggler"]):
                        for key in ("inf", "front", "back"):
                            if i in g[key]:
                                g[key].remove(i)
                        gone.append(i)
                if g["inf"] and not g["front"]:
                    g["front"] = [max(g["inf"], key=lambda j: float(by_id[j]["hp"]) if j in by_id else 0.0)]
                    g["back"] = [j for j in g["inf"] if j not in g["front"]]
            if gone:
                bump("assault-column stragglers left behind as the reserve")
            return gone

        if a["phase"] == "gather":
            # WIP18 (Perryville 2026-11-17): the gather line was chosen before any enemy was seen and lay 400-600
            # from brigades in the woods: the west group marched flank-on under their fire. A group's line steps
            # back along its approach until no visible enemy is within gather_clear of its spots.
            clear, step, most = (float(self.cfg["gather_clear"]), float(self.cfg["gather_step_back"]),
                                 float(self.cfg["gather_max_back"]))
            # WIP22: enemies last seen count too (Stones River: gather lines in front of a line hidden in the woods)
            from supply import known_enemies
            live_foes = [e for e in known_enemies(foes) if unit_status(e) not in DEAD_STATUSES and e["kind"] != "Supply"]
            for g in a["groups"]:
                extra = float(g.get("extra", 0.0))
                while extra < most:
                    spots = self._spots(g, float(self.cfg["gather_distance"]) + extra, live_ids).values()
                    if not any(math.hypot(e["x"] - sx, e["z"] - sz) < clear for (sx, sz, _, _) in spots
                               for e in live_foes):
                        break
                    extra = min(most, extra + step)
                if extra > float(g.get("extra", 0.0)):
                    g["extra"] = extra
                    bump("assault-column gather lines stepped back from the enemy")

            def gather_spots():
                res_, reached_, total_ = [], 0, 0
                for g in a["groups"]:
                    r, re_, to_ = to_spots(float(self.cfg["gather_distance"]) + float(g.get("extra", 0.0)),
                                           allow_fire=True, groups=[g])
                    res_ += r
                    reached_ += re_
                    total_ += to_
                return res_, reached_, total_

            res, reached, total = gather_spots()
            ready = total and reached / total >= float(self.cfg["gather_ready"])
            men = sum(float(by_id[i]["hp"]) for g in a["groups"] for i in g["inf"] if i in live_ids)
            bleeding = a.get("men0") and men < (1.0 - float(self.cfg["gather_loss_go"])) * float(a["men0"])
            if bleeding and not ready:
                bump("assault columns sent in early: gathering under fire cost more than going")
            if not ready and not bleeding and now - a["since"] >= float(self.cfg["gather_timeout_s"]):
                release_stragglers(lambda g: float(self.cfg["gather_distance"]) + float(g.get("extra", 0.0)))
                if len([i for g in a["groups"] for i in g["inf"] if i in live_ids]) < 2:
                    self._end(state, "dissolved (its brigades did not reach the gathering line)")
                    return set(), []
            if ready or bleeding or now - a["since"] >= float(self.cfg["gather_timeout_s"]):
                start = float(self.cfg["gather_distance"]) + max(float(g.get("extra", 0.0)) for g in a["groups"])
                for g in a["groups"]:
                    g["extra"] = 0.0
                a["phase"], a["since"], a["line"] = "advance", now, start
                bump("assault columns gathered and advancing")
            out += res
        fire_foes = [e for e in foes if e["kind"] in ("Infantry", "Cavalry") and unit_status(e) not in DEAD_STATUSES]

        def near_enemy(u, r):
            return min((e for e in fire_foes if _d(_xz(e), _xz(u)) <= r), key=lambda e: _d(_xz(e), _xz(u)),
                       default=None)

        def fire_instead(res):
            """WIP29: a member with enemy foot or horse within advance_fire fires instead of walking on."""
            out_ = []
            for o_ in res:
                u = by_id.get(o_["id"])
                e = near_enemy(u, float(self.cfg["advance_fire"])) if u and u["kind"] == "Infantry" else None
                if o_["cmd"] == "move" and e is not None:
                    out_.append({"cmd": "range_attack", "id": o_["id"], "target": e["id"], "auto": True})
                    bump("assault-column brigades firing on contact instead of walking on")
                else:
                    out_.append(o_)
            return out_

        if a["phase"] == "advance":
            # WIP29: the front rank in contact: stop and fire now (PREPARE), not at a fixed 550 from the objective
            fronts = [by_id[i] for g in a["groups"] for i in g["front"] if i in live_ids]
            hit = [near_enemy(u, float(self.cfg["contact"])) for u in fronts]
            hit = [e for e in hit if e is not None]
            if hit:
                a["phase"], a["since"] = "prepare", now
                # the charge is judged where the enemy stands, not at the objective (he is out in front of it)
                a["contact"] = (sum(e["x"] for e in hit) / len(hit), sum(e["z"] for e in hit) / len(hit))
                bump("assault columns in contact: preparing by fire before the charge line")
        if a["phase"] == "advance":
            res, reached, total = to_spots(a["line"], allow_fire=True)
            closed = total and reached / total >= float(self.cfg["step_ready"])
            if not closed and now - a["since"] >= float(self.cfg["step_timeout_s"]):
                release_stragglers(lambda g: a["line"])
                left = [i for g in a["groups"] for i in g["inf"] if i in live_ids]
                if len(left) < 2:
                    self._end(state, "dissolved (its brigades could not keep up)")
                    return set(), []
                res, _, _ = to_spots(a["line"], allow_fire=True)
            if closed or now - a["since"] >= float(self.cfg["step_timeout_s"]):
                nxt = max(float(self.cfg["charge_distance"]), a["line"] - float(self.cfg["step"]))
                if a["line"] <= float(self.cfg["charge_distance"]):
                    a["phase"], a["since"] = "prepare", now
                else:
                    a["line"], a["since"] = nxt, now
                    res, _, _ = to_spots(a["line"], allow_fire=True)
                    bump("assault column steps (every group on the same line)")
            out += fire_instead(res)
        if a["phase"] == "prepare":
            if a.get("contact") is None:
                # WIP31: at the charge line without contact: the defenders nearest the objective are the contact
                near_o = [e for e in fire_foes if _d(_xz(e), o) <= 700.0]
                if near_o:
                    a["contact"] = (sum(e["x"] for e in near_o) / len(near_o), sum(e["z"] for e in near_o) / len(near_o))
            zone = self.zone(state, a.get("contact"))
            waited = now - max(a["since"], float(a.get("reinforced_at", -1e9)))
            if zone["verdict"] in ("TOO FEW", "RECONSIDER") and \
                    now - float(a.get("reinforced_at", -1e9)) >= float(self.cfg["reinforce_every_s"]) and \
                    int(a.get("reinforced", 0)) < int(self.cfg["reinforce_max"]):
                # WIP31: more brigades before giving up (Marc: "or add brigades to the assault wave to make up")
                added = self._reinforce(state, by_id, zone, a.get("contact") or o, model_orders)
                if added:
                    a["reinforced_at"] = now
                    a["reinforced"] = int(a.get("reinforced", 0)) + len(added)
                    live_ids |= set(added)
                    bump("assault columns reinforced at the charge line (too few)")
                    waited = 0.0
            # WIP31: the charging rank must have closed up behind the front (else the charge goes in piecemeal),
            # unless the preparation time is over
            tx_, tz_ = a.get("contact") or o
            closed_up = True
            for g in a["groups"]:
                fr = [_d(_xz(by_id[i]), (tx_, tz_)) for i in g["front"] if i in live_ids and i in by_id]
                bk = [_d(_xz(by_id[i]), (tx_, tz_)) for i in g["back"] if i in live_ids and i in by_id]
                lim = sum(fr) / len(fr) + float(self.cfg["rank_gap"]) + 150.0 if fr else 0.0
                if fr and bk and sum(1 for x_ in bk if x_ <= lim) < float(self.cfg["step_ready"]) * len(bk):
                    closed_up = False
            timed_out = now - a["since"] >= float(self.cfg["prepare_max_s"])
            if zone["verdict"] == "GO" and (closed_up or timed_out) or timed_out and \
                    zone["own"] >= 0.75 * zone["enemy"]:
                a["phase"] = "charge"
            elif zone["verdict"] in ("TOO FEW", "RECONSIDER") and waited >= float(self.cfg["cancel_wait_s"]) \
                    and zone["own"] >= float(self.cfg["charge_floor"]) * zone["enemy"]:
                a["phase"] = "charge"                       # WIP22: the temperament's floor (bold: 0.55, careful: 0.85)
                bump("assault columns charging on the temperament's floor")
            elif zone["verdict"] in ("TOO FEW", "RECONSIDER") and waited >= float(self.cfg["cancel_wait_s"]):
                back = self._back(state, members, by_id, terrain)
                self._end(state, f"cancelled at the charge line: {zone['verdict']} "
                                 f"({zone['own']:.0f} vs {zone['enemy']:.0f} men)")
                bump("assault columns cancelled (zone count)")
                return back
            else:
                # WIP31: the front rank CLOSES to fire_line from the defender it faces and fires there (it stood at
                # 550 from the objective, 450-570 from the defenders, out of its own range); the charging rank
                # follows rank_gap behind it instead of holding back
                targets = [e for e in foes if e["kind"] in ("Infantry", "Cavalry", "Artillery", "Skirmish")
                           and unit_status(e) not in DEAD_STATUSES]
                fl, tol, rg = float(self.cfg["fire_line"]), float(self.cfg["close_tolerance"]), float(self.cfg["rank_gap"])
                for g in a["groups"]:
                    fpos = []
                    for i in g["front"]:
                        if i in live_ids and i not in keep:
                            u = by_id[i]
                            tgt = min(targets, key=lambda e: _d(_xz(e), _xz(u)), default=None)
                            if tgt is None:
                                continue
                            d = _d(_xz(tgt), _xz(u))
                            if d <= fl + tol or d <= float(u.get("range") or 400.0) - 40.0:
                                out.append({"cmd": "range_attack", "id": i, "target": tgt["id"], "auto": True})
                                fpos.append(_xz(u))
                            else:
                                k_ = (d - fl) / d
                                x, z = u["x"] + (tgt["x"] - u["x"]) * k_, u["z"] + (tgt["z"] - u["z"]) * k_
                                out.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1),
                                            "fx": round(tgt["x"], 1), "fz": round(tgt["z"], 1), "auto": True})
                                fpos.append((x, z))
                                bump("assault-column front ranks closing to musket range of the defenders")
                    if fpos:
                        cx, cz = sum(p_[0] for p_ in fpos) / len(fpos), sum(p_[1] for p_ in fpos) / len(fpos)
                        tx, tz = a.get("contact") or o
                        dd = _d((cx, cz), (tx, tz)) or 1.0
                        bx, bz = cx - (tx - cx) / dd * rg, cz - (tz - cz) / dd * rg
                        px_, pz_ = -(tz - cz) / dd, (tx - cx) / dd
                        back = [i for i in g["back"] if i in live_ids and i not in keep]
                        for k_, i in enumerate(back):
                            off = (k_ - (len(back) - 1) / 2.0) * float(self.cfg["file_gap"])
                            x, z = bx + px_ * off, bz + pz_ * off
                            u = by_id[i]
                            if _d(_xz(u), (x, z)) > 120.0:
                                pm = (pending_moves or {}).get(i)
                                if pm is None or _d((float(pm[0]), float(pm[1])), (x, z)) > 60.0:
                                    out.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1),
                                                "fx": round(tx, 1), "fz": round(tz, 1), "auto": True})
                            else:
                                out.append({"cmd": "hold", "id": i, "auto": True})
                    else:
                        for i in g["back"]:
                            if i in live_ids and i not in keep:
                                out.append({"cmd": "hold", "id": i, "auto": True})
                    for i in g["guns"]:
                        if i in live_ids and i not in keep:
                            tgt = min(foes, key=lambda e: _d(_xz(e), o), default=None)
                            if tgt is not None:
                                out.append({"cmd": "range_attack", "id": i, "target": tgt["id"], "auto": True})
                bump("assault column preparing by fire at the charge line")
        if a["phase"] == "charge":
            live_foes = [e for e in foes if unit_status(e) not in DEAD_STATUSES and e["kind"] != "General"]
            n = 0
            for g in a["groups"]:
                for i in g["front"] + g["back"] + g["cav"]:
                    if i not in live_ids or i in keep:
                        continue
                    u = by_id[i]
                    if u["morale"] < float(self.cfg["charge_min_morale"]) or \
                            float(u.get("fatigue", 1.0)) < float(self.cfg["charge_min_stamina"]):
                        out.append({"cmd": "hold", "id": i, "auto": True})
                        continue
                    tgt = min(live_foes, key=lambda e: math.hypot(e["x"] - u["x"], e["z"] - u["z"]), default=None)
                    if tgt is None:
                        continue
                    out.append({"cmd": "charge", "id": i, "target": tgt["id"], "auto": True})
                    n += 1
            bump("assault column general charges")
            if stats is not None:
                stats["brigades charging in an assault column"] = stats.get("brigades charging in an assault column", 0) + n
            # WIP29: the column does not end at the charge: it PRESSES (charge again, walk onto the objective)
            a["phase"], a["since"], a["charged_n"] = "press", now, n
            a["pressed"] = {o_["id"]: (o_.get("target"), now) for o_ in out if o_["cmd"] == "charge"}
        elif a["phase"] == "press":
            ours = any(str(ob.get("name")) == str(a["objective"][0]) and ob.get("side") not in (None, "", "None")
                       and ob.get("side") != state.get("playerSide") and ob.get("side") in ("North", "South")
                       for ob in state.get("objectives") or [])
            if ours or avg < float(self.cfg["press_morale"]) or now - a["since"] >= float(self.cfg["press_s"]):
                why = ("pressed home: the objective is ours" if ours else
                       f"pressed until its morale fell to {avg:.2f}" if avg < float(self.cfg["press_morale"]) else
                       "pressed for its time")
                bump("assault columns pressed home" if ours else "assault columns ended after pressing")
                self._end(state, f"charged with {a.get('charged_n', 0)} units, {why}")
                return set(), []
            live_foes = [e for e in fire_foes if _d(_xz(e), o) <= 700.0]
            pressed = a.setdefault("pressed", {})
            k = 0
            for g in a["groups"]:
                for i in g["front"] + g["back"] + g["cav"]:
                    if i not in live_ids or i in keep:
                        continue
                    u = by_id[i]
                    if unit_status(u) == "melee":
                        continue
                    if u["morale"] < float(self.cfg["press_morale"]):
                        out.append({"cmd": "hold", "id": i, "auto": True})
                        continue
                    tgt = min((e for e in live_foes if _d(_xz(e), _xz(u)) <= float(self.cfg["press_radius"])),
                              key=lambda e: _d(_xz(e), _xz(u)), default=None)
                    if tgt is not None:
                        last = pressed.get(i)
                        if last is None or last[0] != tgt["id"] or now - last[1] >= 60.0:
                            out.append({"cmd": "charge", "id": i, "target": tgt["id"], "auto": True})
                            pressed[i] = (tgt["id"], now)
                            bump("assault-column charges renewed while pressing")
                    elif not live_foes:
                        off = (k - 1) * 90.0
                        k += 1
                        out.append({"cmd": "move", "id": i, "x": round(o[0] + off, 1), "z": round(o[1], 1),
                                    "auto": True})
        ids = {o_["id"] for o_ in out}
        return ids | set(take), [o_ for o_ in out if o_["cmd"] != "_keep"]

    def _back(self, state, members, by_id, terrain=None):
        """On a cancel (called before the column is cleared): every member steps back out of the enemy's fire
        (WIP31: deadzone.back_spot, beyond withdraw_to or into cover; before, `cancel_back` 300 from the line, which
        left it 600-900 from the defenders, under their guns)."""
        from deadzone import DEFAULT_DEADZONE, _enemies, back_spot
        _, foes = split_units(state)
        enemies = _enemies(foes)
        dz = dict(DEFAULT_DEADZONE, back_to=float(self.cfg["withdraw_to"]))
        out = []
        line = self.active.get("line") or float(self.cfg["gather_distance"])
        for g in self.active["groups"]:
            for i, (x, z, fx, fz) in self._spots(g, float(line) + float(self.cfg["cancel_back"]), set(by_id)).items():
                u = by_id.get(i)
                spot = back_spot(_xz(u), enemies, terrain, dz) if u is not None and enemies else None
                if spot is not None:
                    far = lambda q: min(_d(_xz(e), q) for e in enemies)
                    if far(spot) > far((x, z)):
                        x, z = spot
                out.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1),
                            "fx": round(fx, 1), "fz": round(fz, 1), "auto": True})
        return {o["id"] for o in out}, out

    def _reinforce(self, state, by_id, zone, at, model_orders):
        """WIP31: fit brigades outside the column within reinforce_reach of the contact point join its charging rank
        (nearest first) until the zone would read 1:1, at most reinforce_max in all. Returns the ids added."""
        a = self.active
        mine, _ = split_units(state)
        taken = self.members() | {o_["id"] for o_ in model_orders or [] if not o_.get("auto")
                                  and o_.get("cmd") in ("attack", "charge", "fallback")}
        room = int(self.cfg["reinforce_max"]) - int(a.get("reinforced", 0))
        cands = sorted((u for u in mine if fit(u, self.cfg) and u["id"] not in taken
                        and _d(_xz(u), at) <= float(self.cfg["reinforce_reach"])), key=lambda u: _d(_xz(u), at))
        own, need, added = float(zone["own"]), float(zone["enemy"]), []
        for u in cands:
            if room <= 0 or own >= need:
                break
            g = min(a["groups"], key=lambda g_: _d(_xz(u), (at[0] + g_["dir"][0] * 400, at[1] + g_["dir"][1] * 400)))
            g["inf"].append(u["id"])
            g["back"].append(u["id"])
            by_id[u["id"]] = u
            added.append(u["id"])
            own += float(u["hp"])
            room -= 1
        if added:
            a["men0"] = float(a.get("men0") or 0.0) + sum(float(by_id[i]["hp"]) for i in added)
        return added

    def add(self, ids, state):
        """WIP31: the model sends brigades into the running column ("assault_column": {"add": [ids]})."""
        a = self.active
        if not a:
            return "Assault column: nothing to add to (no column running)"
        mine, _ = split_units(state)
        by_id = {u["id"]: u for u in mine if unit_status(u) not in DEAD_STATUSES}
        have = self.members()
        o = (a["objective"][1], a["objective"][2])
        added = []
        for i in ids or []:
            try:
                i = int(i)
            except (TypeError, ValueError):
                continue
            u = by_id.get(i)
            if u is None or i in have or u["kind"] not in ("Infantry", "Cavalry"):
                continue
            g = min(a["groups"], key=lambda g_: _d(_xz(u), (o[0] + g_["dir"][0] * 1000, o[1] + g_["dir"][1] * 1000)))
            g["inf" if u["kind"] == "Infantry" else "cav"].append(i)
            if u["kind"] == "Infantry":
                g["back"].append(i)
            a["men0"] = float(a.get("men0") or 0.0) + float(u["hp"])
            added.append(i)
        return ("Assault column: the model added " + ", ".join(f"#{i}" for i in added)) if added else ""

    def after_cancel(self, model_orders):
        """WIP31: the step-back orders of a column the model cancelled, for the members it gave no order of its own
        (a cancel used to leave them where they stood, 450-900 from the defenders)."""
        pending, self.pending_back = getattr(self, "pending_back", []), []
        own = {o_["id"] for o_ in model_orders or [] if not o_.get("auto")}
        out = [o_ for o_ in pending if o_["id"] not in own]
        return {o_["id"] for o_ in out}, out

    def zone(self, state, at=None):
        """The zone count of charge_zone for the defenders (enemy within 600 of the objective, their morale, fresh
        reserves), with YOUR side counted as the whole column at the charge line (its charging rank stands 160
        behind the front rank, so beyond 600 of the objective)."""
        from prompting import NO_CHARGE_MORALE, zone_verdict
        a = self.active
        mine, foes = split_units(state)
        o = {"x": a["objective"][1], "z": a["objective"][2], "kind": "Point", "hp": 0, "morale": 0.0, "id": -1}
        # WIP31: the whole column counts (its ranks and stragglers spread 650-1,100 from the objective)
        reach = float(self.cfg["count_reach"])
        if at is not None:                                # WIP29: in contact: the zone round the enemy met
            o = dict(o, x=float(at[0]), z=float(at[1]))
        z = charge_zone(o, mine, foes)
        ids = self.members()
        own = sum(float(u["hp"]) for u in mine if u["id"] in ids and u["kind"] in ("Infantry", "Cavalry")
                  and unit_status(u) not in DEAD_STATUSES and u["morale"] >= NO_CHARGE_MORALE
                  and math.hypot(u["x"] - o["x"], u["z"] - o["z"]) <= reach)
        z["own"] = max(z["own"], own)
        z["verdict"] = zone_verdict(z["own"], z["enemy"], z["morale"], z["reserves"])
        return z

    # ---- what the model reads ----------------------------------------------------------------------------------
    def lines(self, state, offer=None):
        out = []
        a = self.active
        if a:
            mine, _ = split_units(state)
            live = {u["id"] for u in mine if unit_status(u) not in DEAD_STATUSES}
            desc = []
            for g in a["groups"]:
                desc.append(f"from ({g['from'][0]:.0f}, {g['from'][1]:.0f}): front "
                            + ", ".join(f"#{i}" for i in g["front"] if i in live)
                            + "; charging rank " + (", ".join(f"#{i}" for i in g["back"] if i in live) or "none"))
            line = f", front rank {a['line']:.0f} from it" if a.get("line") else ""
            extra = ""
            if a["phase"] == "press":
                extra = (" PRESSING after the charge: the brigades charge again the nearest defenders and walk onto "
                         "the objective; send your fresh brigades in behind them.")
            if a["phase"] == "prepare":
                extra += (" PREPARING: the front rank closes to musket range of the defenders and fires, the "
                          "charging rank right behind it; too few: the server adds nearby fresh brigades before it "
                          "gives up (you can add some: \"assault_column\": {\"add\": [ids]}).")
            if self.cfg.get("cancel_lock") and a["phase"] in ("advance", "prepare", "charge", "press"):
                extra += (" BOLD GENERAL: your cancel is refused unless the column has lost "
                          f"{float(self.cfg['cancel_lock_loss']) * 100:.0f} % of its men, its morale falls under "
                          f"{float(self.cfg['cancel_morale']) + 0.1:.2f}, or it has become too weak for the defence "
                          f"(under {float(self.cfg['charge_floor']):.2f} of its men at the charge line).")
            if a.get("refused"):
                extra += f" (Your last cancel was refused: {a['refused']}.)"
            out.append(f"ASSAULT COLUMN on {a['objective'][0]}: phase {a['phase'].upper()}{line}. Groups: "
                       + " | ".join(desc) + ". The server moves these units; send \"assault_column\": "
                       "{\"cancel\": true} to stop it. A fallback order of yours still applies." + extra)
        elif self.last:
            out.append(f"ASSAULT COLUMN: the last one ended ({self.last}).")
        if offer and not a:
            out.append(offer)
        return out


def column_offer(state, cfg=None):
    """An ASSAULT COLUMN suggestion when the objective is the enemy's, the fit infantry outnumbers the enemy seen
    within 1,200 of it by 1.5 to 1 or more, and at least 4 brigades are fit."""
    cfg = {**DEFAULT_COLUMN, **(cfg or {})}
    me = "North" if state.get("playerSide") == "South" else "South"
    mine, foes = split_units(state)
    fitb = [u for u in mine if fit(u, cfg)]
    if len(fitb) < 4:
        return None
    best = None
    for o in state.get("objectives") or []:
        if str(o.get("side")) == me:
            continue
        p = (float(o["x"]), float(o["z"]))
        # WIP20 (Fredericksburg 2026-11-21): enemies out of sight count where last seen, and only the fit
        # brigades within reach of the objective (11 "fit brigades" 6 km away were offered against "0 enemy men
        # seen" on Telegraph Road, 15 minutes after 12 to 17 enemy units stood there)
        from supply import known_enemies
        from pocket import DEFAULT_POCKET
        enemy = sum(float(e["hp"]) for e in known_enemies(foes) if e["kind"] in ("Infantry", "Cavalry")
                    and unit_status(e) not in DEAD_STATUSES and _d(_xz(e), p) <= 1200.0)
        near = [u for u in fitb if _d(_xz(u), p) <= float(DEFAULT_POCKET["reach_max"])]
        if len(near) < 4:
            continue
        own = sum(float(u["hp"]) for u in near) * float(cfg["share"])
        if enemy <= 0 or own / enemy >= 1.5:
            r = own / enemy if enemy > 0 else 99.0
            if best is None or r > best[0]:
                best = (r, o, own, enemy)
    if not best:
        return None
    from pocket import DEFAULT_POCKET
    r, o, own, enemy = best
    near = [u for u in fitb if _d(_xz(u), (float(o["x"]), float(o["z"]))) <= float(DEFAULT_POCKET["reach_max"])]
    return (f"ASSAULT COLUMN possible on {o.get('name')}: {int(len(near) * float(cfg['share']) + 0.5)} fit brigades "
            f"(about {own:.0f} men) against {enemy:.0f} enemy men seen (or last seen) within 1200 of it"
            + (f" ({ratio_text(own, enemy)})" if r < 99 else "") + ". Send \"assault_column\": {\"objective\": \""
            + str(o.get("name")) + "\", \"from\": [[x, z], [x, z]], \"go\": true} with one approach point (or two or "
            "three for an envelopment) on the sides to come from.")


def reinforcement_lines(state, arrived, window_s=1800.0, apart=800.0, enemy_near=1000.0):
    """WIP16 REINFORCEMENTS: brigades of yours that arrived during the battle (arrived: id -> battle time first
    seen) and stand apart from the army with the enemy near (Thoroughfare Gap 2026-11-15: Law 1st and 2nd arrived
    1,550 behind the line at 66 min, faced 3-5 enemy brigades alone and were captured while 5 fresh brigades were
    out of contact)."""
    now = float(state.get("time", 0.0))
    mine, foes = split_units(state)
    live = [u for u in mine if unit_status(u) not in DEAD_STATUSES]
    inf = [u for u in live if u["kind"] == "Infantry"]
    enemy = [e for e in foes if e["kind"] in ("Infantry", "Cavalry") and unit_status(e) not in DEAD_STATUSES]
    new = [u for u in inf if u["id"] in arrived and now - arrived[u["id"]] <= window_s]
    new_ids = {u["id"] for u in new}
    rows = []
    for u in new:
        others = [x for x in inf if x["id"] not in new_ids]
        if not others:
            continue
        df = min(_d(_xz(x), _xz(u)) for x in others)
        if df < apart:
            continue
        near = [e for e in enemy if _d(_xz(e), _xz(u)) <= enemy_near]
        if not near:
            continue
        free = [x for x in others if x["morale"] >= 0.8 and unit_status(x) == ""
                and all(_d(_xz(e), _xz(x)) > 700.0 for e in enemy)]
        rows.append(f"- #{u['id']} {u['name']} ({u['hp']:.0f} men, morale {u['morale']:.2f}) arrived "
                    f"{(now - arrived[u['id']]) / 60:.0f} min ago, {df:.0f} from your army, "
                    f"{len(near)} enemy brigade(s) ({sum(float(e['hp']) for e in near):.0f} men) within "
                    f"{enemy_near:.0f}; fresh brigades of yours out of contact: "
                    + (", ".join(f"#{x['id']}" for x in free[:4]) or "none"))
    if rows:
        rows.insert(0, "REINFORCEMENTS cut off from the army (decide this turn: join them with one or two fresh "
                       "brigades, strike the same enemy together from both sides as a pincer, or pull them back "
                       "to the army; never leave them alone):")
    return rows
