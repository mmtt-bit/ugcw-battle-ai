"""Replay a battle log through the cavalry_foot reflex.

usage: python tools/cavalry_foot_replay.py <battle.jsonl> [phase]

The game did not run the reflex, so the replay fakes only the mount state
(a dismount order shows "dismounted" at the next state, a mount order
"mounted"). Losses, positions and statuses are the real ones: the counts
say when and how often the reflex would act, not what it would change.
Ground comes from the model's unit table (ground/height column) when the
unit was listed there; otherwise it is unknown.
"""

import json
import logging
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
from cavalry_foot import CavalryFoot  # noqa: E402


def main(path, phase=None):
    lines = [json.loads(x) for x in open(path, encoding="utf-8")]
    ground = {}            # unit id -> last ground name seen in the model's table
    fake_mount = {}        # unit id -> mount state the reflex asked for
    current = {"units": []}

    def ground_at(x, z):
        for u in current["units"]:
            if abs(u["x"] - x) < 1 and abs(u["z"] - z) < 1:
                return ground.get(u["id"])
        return None

    reflex = CavalryFoot({}, ground_at=ground_at)
    totals = Counter()
    reasons = Counter()

    class Grab(logging.Handler):
        def emit(self, rec):
            m = rec.getMessage()
            if "falls back on foot (" in m:
                reasons[m.split("(", 1)[1].split(" ")[0].rstrip(")")] += 1

    logging.getLogger("ugcw.cavalry_foot").addHandler(Grab())
    logging.getLogger("ugcw.cavalry_foot").setLevel(logging.INFO)
    acts = []
    ph = 1
    for d in lines:
        kind, p = d["kind"], d["payload"]
        if kind == "event" and p.get("type") == "phase_end":
            ph += 1
            totals.update(reflex.counts)
            reflex.reset()
            fake_mount.clear()
            continue
        if kind == "llm":
            for row in p.get("user", "").split("\n"):
                f = [c.strip() for c in row.split("|")]
                if len(f) > 8 and f[0].isdigit() and f[2] == "Cavalry" and f[7] not in ("", "-"):
                    ground[int(f[0])] = f[7].split("/")[0]
            continue
        if kind != "state" or len(p.get("units", [])) < 10:
            continue
        if phase is not None and ph != phase:
            continue
        for u in p["units"]:
            if u["id"] in fake_mount:
                u["mount"] = fake_mount[u["id"]]
        current["units"] = p["units"]
        for o in reflex.step(p):
            if o["cmd"] == "mount":
                fake_mount[o["id"]] = "dismounted" if o["value"] == "dismount" else "mounted"
            acts.append((round(p["time"] / 60), o["id"], o["cmd"], o.get("value", ""), ground.get(o["id"], "?")))
    by_cmd = Counter((a[2], a[3]) for a in acts)
    print("orders:", dict(by_cmd))
    totals.update(reflex.counts)
    print("counters:", dict(totals))
    print("fallback reasons:", dict(reasons))
    print("dismount ground:", dict(Counter(a[4] for a in acts if a[3] == "dismount")))
    print("ride-away ground:", dict(Counter(a[4] for a in acts if a[2] == "move")))
    for a in acts[:40]:
        print("  min %4d  #%s  %s %s  (%s)" % a)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
