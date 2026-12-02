"""usage: churn.py <server dir> <battle.jsonl> : replays and counts move re-issues between consecutive states."""
import sys, os, json, io, contextlib, math, collections
server, log = os.path.abspath(sys.argv[1]), sys.argv[2]
sys.path.insert(0, server); os.chdir(server)
import planner_server as P
rows = [json.loads(l) for l in open(log)]
answers = [r["payload"]["raw"] for r in rows if r["kind"] == "llm"]
class Stub:
    supports_schema = False
    def __init__(self): self.i, self.last_info = 0, {}
    def complete(self, system, user, **kw):
        a = answers[min(self.i, len(answers) - 1)]; self.i += 1; return a
cfg = P.load_config(os.path.join(server, "config.json"))
cfg["backend"] = "placeholder"; cfg["assessment"] = {"enabled": False}; cfg["dry_run"] = False
cfg.setdefault("doctrine", {})["aggressiveness"] = 0.8
import perks as perks_mod
pc = cfg.get("perks") or {}
if pc.get("folder"): perks_mod.load(pc.get("folder"), pc.get("label", ""))
cmd = P.Commander(cfg); cmd.backend = Stub(); cfg["backend"] = "claude_code"
P.record = lambda **k: {"battles": 0}; P.load_scoreboard = lambda: {"battles": 0}; P.log_event = lambda *a, **k: None
class F:
    def __init__(s): s.lines = []
    def write(s, t): s.lines.append(t)
    def flush(s): pass
prev = {}; same = collections.Counter(); diff = collections.Counter(); total = 0; who = collections.Counter()
kinds = {}
with contextlib.redirect_stdout(io.StringIO()):
    for r in rows:
        if r["kind"] not in ("terrain", "state", "event"): continue
        f = F(); P.handle(f, r["payload"], "/dev/null", cmd, cfg)
        if r["kind"] != "state": continue
        kinds.update({u["id"]: u["kind"] for u in r["payload"]["units"]})
        now = {}
        for l in "".join(f.lines).splitlines():
            o = json.loads(l)
            if o.get("cmd") in ("move", "attack", "charge", "fallback", "hold", "range_attack"):
                now[o["id"]] = o
        for i, o in now.items():
            total += 1
            p = prev.get(i)
            if p and p["cmd"] == o["cmd"] == "move":
                d = math.hypot(p["x"] - o["x"], p["z"] - o["z"])
                (same if d < 120 else diff)[kinds.get(i)] += 1
                who[(i, "auto" if o.get("auto") else "llm")] += 1
            elif p and p["cmd"] == o["cmd"] and p.get("target") == o.get("target") and o["cmd"] in ("attack", "charge", "range_attack"):
                same[o["cmd"]] += 1
        prev = now
print("orders", total, "| same-destination move re-issues:", dict(same), "| moved destination:", dict(diff))
print("top:", who.most_common(8))
