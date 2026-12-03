"""Server reflex: cavalry that comes under infantry fire fights on foot, then
remounts to get away quickly.

Routine for one cavalry brigade (states in brackets):

    mounted, under enemy foot fire, on cover ground
        -> "mount dismount"                                  [DISMOUNTING]
    on foot                                                  [ON_FOOT]
        fight from cover; when it must go (morale, ammo, losses, enemy too
        close, or any fallback ordered by the model or another module):
        -> short "fallback" on foot (keeps facing and firing) [FALLBACK]
    fallback over, or contact broken
        -> "mount mount"                                     [REMOUNTING]
    back in the saddle
        -> "move" to the supply wagon (low ammo) or to a rally point behind,
           a protected move that no other module may turn into a fallback
                                                             [RIDING]
    arrived (and rearmed when at the wagon)
        -> released, with a cooldown before the next dismount

Other cases:
    - on foot and the fire has stopped for a while: quiet remount, released.
    - a long "move" given to a brigade on foot (model or module): the move
      is held back, the brigade remounts first, then the move is sent.
    - mounted, under enemy foot fire, in the open: no dismount (doctrine:
      never dismount in the open in front of steady infantry); the brigade
      rides straight to its rally point instead.

Integration (planner_server.Commander.cavalry_foot_pass, modes full and llm_plus):
    reflex = CavalryFoot(config)                # once per battle / map
    extra = reflex.step(state)                  # every state, before the planner orders
    orders = reflex.filter_orders(orders, state)  # last step before sending
    reflex.is_protected(unit_id)                # discipline/relief must not touch these
    reflex.prompt_lines()                       # optional short block for the model
"""

from __future__ import annotations

import logging
import math
from collections import deque

log = logging.getLogger("ugcw.cavalry_foot")

# Default settings; the "cavalry_foot" block of config.json overrides any key.
DEFAULTS = {
    "enabled": True,
    # Under fire: losses in the window, with enemy foot in its own range of us.
    "fire_window_s": 60.0,
    "fire_loss_men": 8.0,          # men lost in the window ...
    "fire_loss_frac": 0.01,        # ... or this share of full strength, whichever is lower
    "range_margin": 60.0,          # added to the enemy's own fire range
    # Dismount guards.
    "dismount_min_morale": 0.5,
    "dismount_min_ammo": 0.2,
    # WIP20 (Fredericksburg 2026-11-21, second session): 11 regiments dismounted, none fell back: they were
    # remnants (25 to 40 % of their men) in a long firefight at 400 to 460, losing 3 to 5 men a minute, and 7 were
    # shattered on foot with morale 0.35 to 0.59 and ammunition 0.3 to 0.7 (no WIP19 threshold was reached)
    "dismount_min_strength": 0.4,  # under this share of its men it rides back instead of dismounting
    "retreat_strength": 0.3,       # on foot, it leaves under this share of its men...
    "retreat_loss_since": 0.15,    # ...or after losing this share of the men it had when it dismounted...
    "retreat_local_ratio": 2.0,    # ...or with this many enemy foot (men) for one of ours within local_radius
    "local_radius": 600.0,
    "enemy_cavalry_block": 600.0,  # no dismount with mounted enemy cavalry this close
    # terrain names of terrain.py whose cover beats open ground (cover 1.15 to 2.0 against 0.5 for Grass)
    "cover_terrains": ["Forest", "DenseForest", "Fortifications", "Wheatfield"],
    "unknown_ground_ok": True,     # no terrain callback / unknown cell: allow dismount
    "open_ground": "ride",         # "ride" (leave mounted) or "dismount" (dismount anyway)
    # Leaving the fight on foot.
    "retreat_morale": 0.45,
    "retreat_ammo": 0.12,
    "retreat_loss_frac": 0.08,     # share of full strength lost within fire_window_s
    "close_danger": 200.0,         # enemy foot this close: go before the charge
    "fallback_s": 20.0,            # first fallback on foot, kept short
    "contact_broken_gap": 150.0,   # beyond enemy range + this, the fallback can stop early
    # Quiet remount.
    "quiet_remount_s": 120.0,
    "quiet_gap": 200.0,            # no enemy foot within its range + this
    # Mount changes.
    "mount_timeout_s": 75.0,       # the change took under one logged state (57 s) for the enemy
    "mount_retries": 1,
    # Ride after remounting.
    "rally_dist": 600.0,           # straight away from the nearest enemy foot
    "resupply_ammo": 0.5,          # below this, ride to the wagon instead
    "wagon_fraction": 0.6,         # stop within this share of the wagon's supply range
    "wagon_max_dist": 2500.0,      # farther than this, use the rally point
    "arrive_dist": 120.0,
    "ride_timeout_s": 240.0,
    "rearm_ammo": 0.9,
    "rearm_timeout_s": 240.0,
    # After a full routine.
    "redismount_cooldown_s": 120.0,
    # Long moves given to a brigade on foot.
    "long_move": 250.0,
}

FOOT_KINDS = ("Infantry", "Skirmish")
ON_FOOT = ("dismounted", "dismounting")
BLOCKING_STATUS = ("routing", "shattered", "melee")

S_DISMOUNTING = "DISMOUNTING"
S_ON_FOOT = "ON_FOOT"
S_FALLBACK = "FALLBACK"
S_REMOUNTING = "REMOUNTING"
S_RIDING = "RIDING"
S_REARMING = "REARMING"
S_REMOUNT_THEN_MOVE = "REMOUNT_THEN_MOVE"


def _dist(a, b):
    return math.hypot(a["x"] - b["x"], a["z"] - b["z"])


def _is_enemy_foot(u):
    if u["kind"] in FOOT_KINDS:
        return True
    return u["kind"] == "Cavalry" and u.get("mount") in ON_FOOT


class _Track:
    """Server-side memory for one cavalry brigade in the routine."""

    def __init__(self, state, t):
        self.state = state
        self.since = t
        self.tries = 0
        self.target = None        # (x, z) of the ride
        self.wagon_id = None
        self.pending = None       # held-back move order
        self.reason = ""
        self.hp0 = None           # men when it dismounted (WIP20)

    def go(self, state, t, reason=""):
        self.state = state
        self.since = t
        self.tries = 0
        if reason:
            self.reason = reason


class CavalryFoot:
    def __init__(self, config=None, ground_at=None):
        """config: the whole config.json dict or just its "cavalry_foot" block.
        ground_at: optional callable (x, z) -> terrain name or None."""
        block = (config or {}).get("cavalry_foot", config or {})
        self.cfg = dict(DEFAULTS)
        self.cfg.update({k: v for k, v in block.items() if k in DEFAULTS})
        self.ground_at = ground_at
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self):
        self.tracks = {}       # unit id -> _Track
        self.hp_log = {}       # unit id -> deque[(t, hp)]
        self.last_fire = {}    # unit id -> last time seen under enemy foot fire
        self.cooldown = {}     # unit id -> time before which it does not dismount
        self.t = 0.0
        self.busy = set()
        self.own = []
        self.counts = {"dismount": 0, "fallback": 0, "remount": 0, "ride": 0,
                       "quiet_remount": 0, "ride_no_dismount": 0, "held_move": 0,
                       "intercepted_fallback": 0, "aborted": 0}

    # --------------------------------------------------------------- helpers
    def _order(self, cmd, u, **kw):
        o = {"cmd": cmd, "id": u["id"], "auto": True, "reflex": "cavalry_foot"}
        o.update(kw)
        return o

    def _ground_ok(self, u):
        if self.ground_at is None:
            return self.cfg["unknown_ground_ok"]
        try:
            g = self.ground_at(u["x"], u["z"])
        except Exception:  # never let a terrain lookup break the turn
            log.exception("cavalry_foot: ground lookup failed")
            g = None
        if not g:
            return self.cfg["unknown_ground_ok"]
        return g in self.cfg["cover_terrains"]

    def _loss(self, uid, t, window):
        q = self.hp_log.get(uid)
        if not q:
            return 0.0
        old = [hp for (ts, hp) in q if ts >= t - window]
        if not old:
            return 0.0
        return max(0.0, max(old) - q[-1][1])

    def _nearest(self, u, units):
        best, bd = None, float("inf")
        for e in units:
            d = _dist(u, e)
            if d < bd:
                best, bd = e, d
        return best, bd

    def _in_enemy_range(self, u, foot):
        m = self.cfg["range_margin"]
        return [e for e in foot if _dist(u, e) <= e.get("range", 450.0) + m]

    def _under_fire(self, u, foot, t):
        if not self._in_enemy_range(u, foot):
            return False
        need = min(self.cfg["fire_loss_men"], self.cfg["fire_loss_frac"] * u.get("maxHp", u["hp"]))
        return self._loss(u["id"], t, self.cfg["fire_window_s"]) >= max(1.0, need)

    def _rally_point(self, u, foot, wagons):
        cfg = self.cfg
        if u.get("ammo", 1.0) < cfg["resupply_ammo"] and wagons:
            w, wd = self._nearest(u, wagons)
            if wd <= cfg["wagon_max_dist"]:
                stop = cfg["wagon_fraction"] * w.get("supplyRange", 450.0)
                if wd <= stop:
                    return (u["x"], u["z"]), w["id"]
                k = (wd - stop) / wd
                return (u["x"] + (w["x"] - u["x"]) * k, u["z"] + (w["z"] - u["z"]) * k), w["id"]
        e, ed = self._nearest(u, foot)
        if e is None or ed < 1.0:
            dx, dz = -u.get("dx", 0.0), -u.get("dz", 1.0)   # straight back from its facing
        else:
            dx, dz = (u["x"] - e["x"]) / ed, (u["z"] - e["z"]) / ed
        n = math.hypot(dx, dz) or 1.0
        r = cfg["rally_dist"]
        return (u["x"] + dx / n * r, u["z"] + dz / n * r), None

    # ------------------------------------------------------------------ step
    def step(self, state, busy_ids=()):
        """Read one game state; return the reflex orders for it.
        busy_ids: brigades another module is driving on purpose (raid, charge,
        assault, scouting); they are not dismounted while busy."""
        self.busy = set(busy_ids)
        if not self.cfg["enabled"]:
            return []
        t = float(state.get("time", 0.0))
        self.t = t
        me = state.get("playerSide")
        units = state.get("units", [])
        own = [u for u in units if u.get("side") != me]
        enemy = [u for u in units if u.get("side") == me]
        foot = [e for e in enemy if _is_enemy_foot(e) and e.get("status") not in ("routing", "shattered")]
        enemy_cav = [e for e in enemy if e["kind"] == "Cavalry" and e.get("mount") == "mounted"
                     and e.get("status") not in ("routing", "shattered")]
        wagons = [u for u in own if u["kind"] == "Supply"]
        cav = {u["id"]: u for u in own if u["kind"] == "Cavalry" and not u.get("offmap")}
        self.own = [u for u in own if u["kind"] in ("Infantry", "Cavalry", "Skirmish")
                    and u.get("status") not in ("routing", "shattered", "captured")]

        # hit-point memory
        for u in cav.values():
            q = self.hp_log.setdefault(u["id"], deque())
            q.append((t, u["hp"]))
            while q and q[0][0] < t - 2 * self.cfg["fire_window_s"]:
                q.popleft()
            if self._under_fire(u, foot, t):
                self.last_fire[u["id"]] = t

        # brigades gone from the field leave the routine
        for uid in list(self.tracks):
            if uid not in cav:
                del self.tracks[uid]

        out = []
        for u in cav.values():
            tr = self.tracks.get(u["id"])
            if tr is None:
                out += self._idle(u, foot, enemy_cav, wagons, t)
            else:
                out += self._advance(u, tr, foot, wagons, t)
        return out

    # mounted brigade outside the routine
    def _idle(self, u, foot, enemy_cav, wagons, t):
        cfg = self.cfg
        if u.get("mount") != "mounted" or not u.get("canDismount", False):
            return []
        if u["id"] in self.busy:
            return []
        if u.get("status") in BLOCKING_STATUS or u.get("status") == "fallback" or u.get("fort"):
            return []
        if self.last_fire.get(u["id"]) != t:          # not under enemy foot fire now
            return []
        if t < self.cooldown.get(u["id"], -1.0):
            return []
        shaken = (u.get("morale", 1.0) < cfg["dismount_min_morale"] or u.get("ammo", 1.0) < cfg["dismount_min_ammo"]
                  or u["hp"] < cfg["dismount_min_strength"] * max(u.get("maxHp", u["hp"]), 1.0))
        cav_near = any(_dist(u, e) <= cfg["enemy_cavalry_block"] for e in enemy_cav)
        lr = cfg["local_radius"]   # WIP20: no dismount where it would have to leave at once (2 to 1 or worse)
        theirs = sum(e["hp"] for e in foot if _dist(u, e) <= lr)
        ours = sum(m["hp"] for m in self.own if _dist(u, m) <= lr) or u["hp"]
        shaken = shaken or theirs >= cfg["retreat_local_ratio"] * ours
        covered = self._ground_ok(u)
        if not shaken and not cav_near and (covered or cfg["open_ground"] == "dismount"):
            tr = _Track(S_DISMOUNTING, t)
            tr.reason = "under foot fire"
            tr.hp0 = u["hp"]
            self.tracks[u["id"]] = tr
            self.counts["dismount"] += 1
            log.info("cavalry_foot: #%s %s dismounts under infantry fire (morale %.2f, ammo %.2f)",
                     u["id"], u.get("name"), u.get("morale", 0), u.get("ammo", 0))
            return [self._order("mount", u, value="dismount")]
        # cannot fight on foot here: ride away at once
        why = "shaken or dry" if shaken else ("enemy cavalry near" if cav_near else "open ground")
        return self._start_ride(u, foot, wagons, t, why, counted="ride_no_dismount")

    def _start_ride(self, u, foot, wagons, t, why, counted="ride"):
        target, wid = self._rally_point(u, foot, wagons)
        tr = self.tracks.get(u["id"]) or _Track(S_RIDING, t)
        tr.go(S_RIDING, t, why)
        tr.target, tr.wagon_id = target, wid
        self.tracks[u["id"]] = tr
        self.counts[counted] += 1
        dest = f"wagon #{wid}" if wid else "rally point"
        log.info("cavalry_foot: #%s %s rides to %s at %.0f,%.0f (%s)",
                 u["id"], u.get("name"), dest, target[0], target[1], why)
        return [self._order("move", u, x=round(target[0], 1), z=round(target[1], 1))]

    def _must_go(self, u, foot, t, tr=None, own=()):
        cfg = self.cfg
        full = max(u.get("maxHp", u["hp"]), 1.0)
        if u["hp"] < cfg["retreat_strength"] * full:
            return "strength %.0f%%" % (100.0 * u["hp"] / full)
        if tr is not None and tr.hp0 and u["hp"] <= (1.0 - cfg["retreat_loss_since"]) * tr.hp0:
            return "lost %.0f%% on foot" % (100.0 * (1.0 - u["hp"] / tr.hp0))
        lr = cfg["local_radius"]
        theirs = sum(e["hp"] for e in foot if _dist(u, e) <= lr)
        ours = sum(m["hp"] for m in own if _dist(u, m) <= lr) or u["hp"]
        if theirs >= cfg["retreat_local_ratio"] * ours:
            return "outnumbered %.1f to 1 within %.0f" % (theirs / max(ours, 1.0), lr)
        if u.get("status") == "melee":
            return "melee"
        if u.get("morale", 1.0) < cfg["retreat_morale"]:
            return "morale %.2f" % u.get("morale", 0)
        if u.get("ammo", 1.0) < cfg["retreat_ammo"]:
            return "ammo %.2f" % u.get("ammo", 0)
        if self._loss(u["id"], t, cfg["fire_window_s"]) >= cfg["retreat_loss_frac"] * u.get("maxHp", u["hp"]):
            return "heavy losses"
        e, ed = self._nearest(u, foot)
        if e is not None and ed <= cfg["close_danger"]:
            return "enemy foot at %.0f" % ed
        return None

    def _contact_broken(self, u, foot):
        gap = self.cfg["contact_broken_gap"]
        return all(_dist(u, e) > e.get("range", 450.0) + gap for e in foot)

    def _release(self, u, t, why):
        self.tracks.pop(u["id"], None)
        self.cooldown[u["id"]] = t + self.cfg["redismount_cooldown_s"]
        log.info("cavalry_foot: #%s %s released (%s)", u["id"], u.get("name"), why)

    def _advance(self, u, tr, foot, wagons, t):
        cfg = self.cfg
        mount = u.get("mount")
        status = u.get("status")
        age = t - tr.since

        if tr.state == S_DISMOUNTING:
            if mount == "dismounted":
                tr.go(S_ON_FOOT, t)
                return self._advance(u, tr, foot, wagons, t)   # judge it on foot this same state
            if mount == "dismounting":
                return []
            if age >= cfg["mount_timeout_s"]:
                if tr.tries < cfg["mount_retries"] and status not in BLOCKING_STATUS:
                    tr.tries += 1
                    tr.since = t
                    return [self._order("mount", u, value="dismount")]
                self.counts["aborted"] += 1
                self._release(u, t, "dismount refused")
            return []

        if tr.state == S_ON_FOOT:
            if tr.hp0 is None:
                tr.hp0 = u["hp"]
            if mount == "mounted":                      # remounted by hand or by the game
                self._release(u, t, "already mounted")
                return []
            if status == "routing":
                tr.go(S_FALLBACK, t, "routing")         # wait for the rout to end, then remount
                return []
            why = self._must_go(u, foot, t, tr, self.own)
            if why:
                tr.go(S_FALLBACK, t, why)
                self.counts["fallback"] += 1
                log.info("cavalry_foot: #%s %s falls back on foot (%s)", u["id"], u.get("name"), why)
                return [self._order("fallback", u, duration=cfg["fallback_s"])]
            quiet = t - self.last_fire.get(u["id"], tr.since)
            gap = cfg["quiet_gap"]
            if quiet >= cfg["quiet_remount_s"] and all(_dist(u, e) > e.get("range", 450.0) + gap for e in foot):
                self.counts["quiet_remount"] += 1
                tr.go(S_REMOUNTING, t, "quiet")
                tr.target = None
                log.info("cavalry_foot: #%s %s remounts, fire stopped %.0f s ago", u["id"], u.get("name"), quiet)
                return [self._order("mount", u, value="mount")]
            return []

        if tr.state == S_FALLBACK:
            if status in ("routing", "shattered", "melee"):
                return []                               # nothing to do until the game lets go
            done = age >= cfg["fallback_s"] and status != "fallback"
            if done or (status != "fallback" and self._contact_broken(u, foot)) or age >= 3 * cfg["fallback_s"]:
                if mount == "mounted":
                    return self._start_ride(u, foot, wagons, t, tr.reason)
                tr.go(S_REMOUNTING, t)
                tr.target = "ride"
                self.counts["remount"] += 1
                log.info("cavalry_foot: #%s %s remounts to get away", u["id"], u.get("name"))
                return [self._order("mount", u, value="mount")]
            return []

        if tr.state in (S_REMOUNTING, S_REMOUNT_THEN_MOVE):
            if mount == "mounted":
                if tr.state == S_REMOUNT_THEN_MOVE and tr.pending:
                    o = dict(tr.pending)
                    self.tracks.pop(u["id"], None)
                    log.info("cavalry_foot: #%s %s mounted, sends the held move", u["id"], u.get("name"))
                    return [o]
                if tr.target == "ride":
                    return self._start_ride(u, foot, wagons, t, tr.reason)
                self._release(u, t, "remounted")
                return []
            if mount == "mounting":
                return []
            if age >= cfg["mount_timeout_s"]:
                if tr.tries < cfg["mount_retries"] and status not in BLOCKING_STATUS:
                    tr.tries += 1
                    tr.since = t
                    return [self._order("mount", u, value="mount")]
                self.counts["aborted"] += 1
                pending = tr.pending if tr.state == S_REMOUNT_THEN_MOVE else None
                self._release(u, t, "remount refused")
                return [dict(pending)] if pending else []
            return []

        if tr.state == S_RIDING:
            tx, tz = tr.target
            arrived = math.hypot(u["x"] - tx, u["z"] - tz) <= cfg["arrive_dist"]
            if arrived and tr.wagon_id is not None and u.get("ammo", 1.0) < cfg["rearm_ammo"]:
                tr.go(S_REARMING, t)
                return []
            if arrived or age >= cfg["ride_timeout_s"]:
                self._release(u, t, "arrived" if arrived else "ride timeout")
            return []

        if tr.state == S_REARMING:
            if u.get("ammo", 1.0) >= cfg["rearm_ammo"] or age >= cfg["rearm_timeout_s"]:
                self._release(u, t, "rearmed %.2f" % u.get("ammo", 0))
            return []

        return []

    # ------------------------------------------------------- order filtering
    def filter_orders(self, orders, state=None):
        """Last pass on the orders about to be sent (model + every module).
        - drops orders for a brigade inside the routine, except this module's;
        - a fallback for a brigade on foot starts the routine (fallback on
          foot, then remount and ride) instead of a plain fallback;
        - a long move for a brigade on foot is held until it has remounted."""
        if not self.cfg["enabled"]:
            return orders
        pos = {}
        if state:
            pos = {u["id"]: u for u in state.get("units", [])}
        kept = []
        for o in orders:
            uid = o.get("id")
            if o.get("reflex") == "cavalry_foot":
                kept.append(o)
                continue
            tr = self.tracks.get(uid)
            u = pos.get(uid)
            on_foot = (u is not None and u.get("kind") == "Cavalry" and u.get("mount") in ON_FOOT)
            if tr is None and not on_foot:
                kept.append(o)
                continue
            cmd = o.get("cmd")
            if tr is not None and tr.state == S_REMOUNT_THEN_MOVE and cmd == "move":
                tr.pending = o                          # newest move wins, still after the remount
                log.info("cavalry_foot: #%s held move replaced by a newer one", uid)
                continue
            if tr is not None and cmd == "charge" and tr.state in (S_RIDING, S_REARMING):
                self.tracks.pop(uid, None)              # back in the saddle: a charge ordered on purpose wins
                kept.append(o)
                continue
            if tr is not None and tr.state != S_ON_FOOT:
                log.info("cavalry_foot: dropped %s for #%s (routine state %s)", cmd, uid, tr.state)
                continue
            # brigade on foot (in the routine or dismounted by the model)
            if cmd == "fallback":
                tr = tr or _Track(S_ON_FOOT, self.t)
                self.tracks[uid] = tr
                tr.go(S_FALLBACK, self.t, "fallback ordered")
                o = dict(o)
                o["duration"] = min(float(o.get("duration", self.cfg["fallback_s"])), self.cfg["fallback_s"])
                self.counts["intercepted_fallback"] += 1
                log.info("cavalry_foot: #%s fallback kept on foot, remount follows", uid)
                kept.append(o)
                continue
            if cmd == "move" and u is not None and "x" in o and "z" in o:
                if math.hypot(o["x"] - u["x"], o["z"] - u["z"]) >= self.cfg["long_move"]:
                    tr = tr or _Track(S_ON_FOOT, self.t)
                    tr.go(S_REMOUNT_THEN_MOVE, self.t, "long move")
                    tr.pending = o
                    self.tracks[uid] = tr
                    self.counts["held_move"] += 1
                    log.info("cavalry_foot: #%s long move held, remounting first", uid)
                    kept.append(self._order("mount", u, value="mount"))
                    continue
            if cmd == "mount" and o.get("value") == "mount" and tr is not None:
                self.tracks.pop(uid, None)              # the model remounts it: leave it alone
            kept.append(o)
        return kept

    # ------------------------------------------------------------- queries
    def is_protected(self, unit_id):
        """True while the brigade is in a step that other modules must not
        override (fallback, remount, ride, rearm). Discipline/relief code must
        not replace its orders with a fallback or a rally."""
        tr = self.tracks.get(unit_id)
        return tr is not None and tr.state != S_ON_FOOT

    def prompt_lines(self):
        """Short block for the model; empty when no brigade is in the routine."""
        if not self.tracks:
            return []
        names = {S_DISMOUNTING: "dismounting", S_ON_FOOT: "on foot, holding",
                 S_FALLBACK: "falling back on foot", S_REMOUNTING: "remounting",
                 S_REMOUNT_THEN_MOVE: "remounting for your move",
                 S_RIDING: "riding back", S_REARMING: "rearming at the wagon"}
        parts = [f"#{uid} {names.get(tr.state, tr.state)}" for uid, tr in sorted(self.tracks.items())]
        return ["CAVALRY ON FOOT (server reflex; orders for these are ignored until done, except "
                "fallback and long moves on foot, which it handles): " + ", ".join(parts)]
