"""WIP26 (East Suffolk 2026-11-23, Marc: "it preferred the long-range exchange of fire to closing in to charge; it
tried to cross another position, unsupported, against one of my brigades a little further north, sending its
units one by one; they took heavy losses for nothing. It should have regrouped these brigades and sent them in at
the same time, concentrated").

Measured on battle-20261123-183845.jsonl: the model never used the assault column. Its "attack" orders on Hawkins
(1,300 men in InfantryTrench0, morale 0.95-0.99) went to 1-4 brigades at a time from 418 to 1,326 away (42.9,
45.9, 48.8, 76.2, 90.1 min), so they arrived one after the other. Near Walton (1,750 men, west of the stream) the
brigades came within 600 one or two at a time from 30.6 to 67 min; Walton lost about 25 men, the AI about 2,000
near him.

AttackMass.step(), after the model's orders (llm_plus and full mode), on the model's attack and charge orders of
infantry, grouped by target (targets within `cluster` of each other are one group):
  odds   the group's men must reach `ratio` x the target's men (`ratio_works` when he is in a field work; half of
         it when he is shaken, morale under `shaken`; no check on a target falling back or routing). Short of it,
         the attackers wait `wait_distance` from him (out of his rifles) and an ATTACK HELD line says how many men
         are missing: bring more brigades, or use the assault column.
  sync   when the attackers stand at very different distances (more than `spread` between the nearest and the
         farthest), the near ones wait (hold, or step back to `wait_distance` when closer) until the far ones are
         within `spread` of them, at most `sync_timeout_s`; then all attack in the same turn.
A group lasts until it attacks, its target is gone, or the model gives its brigades other orders.
"""
import math

from prompting import DEAD_STATUSES, unit_status

DEFAULT_ATTACK_MASS = {
    "enabled": True,
    "ratio": 1.5,
    "ratio_works": 2.0,       # Marc's doctrine: charge a unit in works only at 2 to 1
    "shaken": 0.5,
    "cluster": 300.0,
    "spread": 350.0,
    "wait_distance": 1100.0,   # WIP31: was 700, inside the dead zone (out of our range, inside his guns)
    "sync_timeout_s": 180.0,
    "held_timeout_s": 240.0,
}


def _d(a, b):
    return math.hypot(float(a["x"]) - float(b["x"]), float(a["z"]) - float(b["z"]))


class AttackMass:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_ATTACK_MASS, **(cfg or {})}
        self.reset()

    def reset(self):
        self.groups = []          # {"target", "members", "since", "cmd", "held"}
        self.last_lines = []

    def lines(self):
        return list(self.last_lines)

    def _wait_order(self, u, t):
        c = self.cfg
        d = _d(u, t)
        if d >= c["wait_distance"] - 30.0:
            return {"cmd": "hold", "id": u["id"], "auto": True, "attack_mass": True}
        k = (c["wait_distance"] - d) / max(d, 1.0)
        x = float(u["x"]) + (float(u["x"]) - float(t["x"])) * k
        z = float(u["z"]) + (float(u["z"]) - float(t["z"])) * k
        return {"cmd": "move", "id": u["id"], "x": round(x, 1), "z": round(z, 1), "fx": round(float(t["x"]), 1),
                "fz": round(float(t["z"]), 1), "auto": True, "attack_mass": True}

    def step(self, state, orders, stats=None):
        c = self.cfg
        self.last_lines = []
        if not c["enabled"]:
            return orders
        me = state.get("playerSide")
        now = float(state.get("time", 0.0))
        units = {u["id"]: u for u in state.get("units") or []}
        ours = {i: u for i, u in units.items() if u.get("side") != me}

        def bump(k, n=1):
            if stats is not None:
                stats[k] = stats.get(k, 0) + n

        # new groups from the model's orders of this turn
        fresh = [o for o in orders if o.get("cmd") in ("attack", "charge") and not o.get("auto")
                 and o.get("id") in ours and ours[o["id"]].get("kind") == "Infantry" and o.get("target") in units
                 and units[o["target"]].get("side") == me]
        ordered = {o["id"] for o in orders if not o.get("auto")}
        for g in self.groups:                      # the model's new orders take its brigades out of old groups
            g["members"] = [m for m in g["members"] if m not in ordered]
        clusters = []
        for o in fresh:
            t = units[o["target"]]
            for cl in clusters:
                if _d(units[cl["target"]], t) <= c["cluster"]:
                    cl["members"].append(o["id"])
                    break
            else:
                clusters.append({"target": o["target"], "members": [o["id"]], "since": now, "cmd": o["cmd"],
                                 "held": False})
        self.groups = [g for g in self.groups if g["members"]] + clusters
        out = [o for o in orders if not (o.get("cmd") in ("attack", "charge") and o.get("id") in
                                         {m for g in clusters for m in g["members"]})]
        keep_groups, rows = [], []
        for g in self.groups:
            t = units.get(g["target"])
            members = [ours[m] for m in g["members"] if m in ours and unit_status(ours[m]) not in DEAD_STATUSES
                       and unit_status(ours[m]) not in ("fallback",)]
            if t is None or unit_status(t) in DEAD_STATUSES or not members:
                continue
            tst = unit_status(t)
            need = float(t.get("hp", 0)) * (c["ratio_works"] if t.get("fort") else c["ratio"])
            if float(t.get("morale", 1.0)) < c["shaken"]:
                need *= 0.5
            if tst in ("fallback", "routing"):
                need = 0.0
            have = sum(float(m.get("hp", 0)) for m in members)
            if have < need:
                if now - g["since"] > c["held_timeout_s"]:
                    continue                       # the model did not bring more: the group lapses
                for m in members:
                    out.append(self._wait_order(m, t))
                g["held"] = True
                keep_groups.append(g)
                bump("attacks held: not enough men against the target (they wait out of his rifles)")
                rows.append(f"ATTACK HELD on {t['name']} (#{t['id']}{', in a field work' if t.get('fort') else ''}): "
                            f"{', '.join('#' + str(m['id']) for m in members)} have {have:.0f} men, "
                            f"{need:.0f} needed ({c['ratio_works'] if t.get('fort') else c['ratio']:.1f} to 1"
                            f"{', halved: he is shaken' if float(t.get('morale', 1.0)) < c['shaken'] else ''}); they "
                            f"wait {c['wait_distance']:.0f} from him. Add brigades to the same attack order, or "
                            "use the assault column")
                continue
            ds = {m["id"]: _d(m, t) for m in members}
            far = max(ds.values())
            near = min(ds.values())
            if far - near > c["spread"] and now - g["since"] < c["sync_timeout_s"]:
                for m in members:
                    if ds[m["id"]] < far - c["spread"]:
                        out.append(self._wait_order(m, t))
                    else:
                        out.append({"cmd": g["cmd"], "id": m["id"], "target": t["id"], "auto": True,
                                    "attack_mass": True})
                keep_groups.append(g)
                bump("attacks synchronised: the near brigades wait for the far ones")
                rows.append(f"ATTACK FORMING on {t['name']} (#{t['id']}): "
                            f"{', '.join('#' + str(m['id']) for m in members)}, the near ones wait until the far "
                            f"ones are within {c['spread']:.0f} of them (arrivals {near:.0f} to {far:.0f} away)")
                continue
            for m in members:
                out.append({"cmd": g["cmd"], "id": m["id"], "target": t["id"], "auto": True, "attack_mass": True})
            bump("attacks launched together (one target, every brigade in the same turn)")
            if len(members) > 1 or g["held"]:
                print(f"  Attack together: {', '.join(m['name'] for m in members)} on {t['name']} (#{t['id']})")
        self.groups = keep_groups
        if rows:
            self.last_lines = ["; ".join(rows) + "."]
        return out
