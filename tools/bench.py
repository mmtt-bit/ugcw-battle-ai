"""Replays a recorded battle log against a server folder: recorded states and events in order, recorded model
answers as the stub backend. Prints calls, prompt sizes and system-prompt rewrites.
usage: bench.py <server dir> <battle.jsonl> [key=value config overrides ...]"""
import sys, os, json, io, contextlib, time, collections
server, log = sys.argv[1], sys.argv[2]
over = [a.split("=", 1) for a in sys.argv[3:]]
sys.path.insert(0, server); os.chdir(server)
import planner_server as P
rows = [json.loads(l) for l in open(log)]
answers = [r["payload"]["raw"] for r in rows if r["kind"] == "llm"]
class Stub:
    supports_schema = False
    def __init__(self): self.calls, self.systems, self.i, self.last_info = [], [], 0, {}
    def complete(self, system, user, **kw):
        self.calls.append(len(user)); self.systems.append(system)
        a = answers[min(self.i, len(answers) - 1)] if answers else '{"reasoning":"x","orders":[]}'
        self.i += 1
        return a
cfg = P.load_config(os.path.join(server, "config.json"))
cfg["backend"] = "placeholder"; cfg["assessment"] = {"enabled": False}; cfg["dry_run"] = False
cfg.setdefault("doctrine", {})["aggressiveness"] = 0.8
for k, v in over:
    blk, key = k.split(".")
    cfg.setdefault(blk, {})[key] = json.loads(v)
import perks as perks_mod
pc = cfg.get("perks") or {}
if pc.get("folder"): perks_mod.load(pc.get("folder"), pc.get("label", ""))
cmd = P.Commander(cfg); cmd.backend = Stub(); cfg["backend"] = "claude_code"
P.record = lambda **k: {"battles": 0}
P.load_scoreboard = lambda: {"battles": 0}
P.log_event = lambda *a, **k: None
class F:
    def write(self, s): pass
    def flush(self): pass
out = io.StringIO(); states = 0; t0 = time.time(); worst = 0.0
with contextlib.redirect_stdout(out):
    for r in rows:
        k, p = r["kind"], r["payload"]
        if k == "terrain": P.handle(F(), p, "/dev/null", cmd, cfg)
        elif k == "state":
            t1 = time.time(); P.handle(F(), p, "/dev/null", cmd, cfg); worst = max(worst, time.time() - t1); states += 1
        elif k == "event": P.handle(F(), p, "/dev/null", cmd, cfg)
b = cmd.backend
rewrites = sum(1 for i, s in enumerate(b.systems) if i == 0 or s != b.systems[i - 1])
sys_chars = sum(len(s) for i, s in enumerate(b.systems) if i == 0 or s != b.systems[i - 1])
R = 0.568   # tokens per character measured on the real prompts
tot = sum(b.calls)
print(f"{os.path.basename(log)[-22:]:22s} states={states:3d} calls={len(b.calls):3d} avg_user_chars={tot // max(1, len(b.calls)):6d} "
      f"user_tok~{int(tot * R):7d} system_rewrites={rewrites} (~{int(sys_chars * 0.42):6d} tok written) "
      f"total_write~{int(tot * R + sys_chars * 0.42):7d} | server time total {time.time() - t0:.1f}s worst state {worst:.2f}s")
if os.environ.get("BENCH_OUT"): open(os.environ["BENCH_OUT"], "w").write(out.getvalue())
if os.environ.get("BENCH_STATS"): print({k: v for k, v in sorted(cmd.stats.items())} if hasattr(cmd, "stats") else "")
