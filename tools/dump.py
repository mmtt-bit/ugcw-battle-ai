"""usage: dump.py <server dir> <battle.jsonl> <call index> -> prints the user prompt of that call (stub replay)"""
import sys, os, json, io, contextlib
server, log, idx = os.path.abspath(sys.argv[1]), sys.argv[2], int(sys.argv[3])
sys.path.insert(0, server); os.chdir(server)
import planner_server as P
rows = [json.loads(l) for l in open(log)]
answers = [r["payload"]["raw"] for r in rows if r["kind"] == "llm"]
class Stub:
    supports_schema = False
    def __init__(self): self.calls, self.systems, self.i, self.last_info = [], [], 0, {}
    def complete(self, system, user, **kw):
        self.calls.append(user); self.systems.append(system)
        a = answers[min(self.i, len(answers) - 1)]; self.i += 1
        return a
cfg = P.load_config(os.path.join(server, "config.json"))
cfg["backend"] = "placeholder"; cfg["assessment"] = {"enabled": False}; cfg["dry_run"] = False
cfg.setdefault("doctrine", {})["aggressiveness"] = 0.8
import perks as perks_mod
pc = cfg.get("perks") or {}
if pc.get("folder"): perks_mod.load(pc.get("folder"), pc.get("label", ""))
cmd = P.Commander(cfg); cmd.backend = Stub(); cfg["backend"] = "claude_code"
P.record = lambda **k: {"battles": 0}; P.load_scoreboard = lambda: {"battles": 0}; P.log_event = lambda *a, **k: None
class F:
    def write(self, s): pass
    def flush(self): pass
with contextlib.redirect_stdout(io.StringIO()):
    for r in rows:
        if r["kind"] in ("terrain", "state", "event"): P.handle(F(), r["payload"], "/dev/null", cmd, cfg)
b = cmd.backend
if idx == -99: print(b.systems[-1])
else: print(b.calls[idx])
