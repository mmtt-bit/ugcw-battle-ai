"""Token estimator calibrated on the logged prompts (user text -> cache_creation_input_tokens)."""
import json, glob, os, re
import numpy as np
A = "/mnt/user-data/attachments/1eb371b4-d2f8-5c0f-a1c9-9049ae9313f9"

def feats(t):
    words = re.findall(r"[A-Za-z]+", t)
    digits = re.findall(r"\d+", t)
    return [len(words), sum(len(w) for w in words), len(digits), sum(len(d) for d in digits),
            len(re.findall(r"[^\sA-Za-z0-9]", t)), t.count("\n"), 1.0]

def samples():
    X, y = [], []
    seen = set()
    for f in sorted(glob.glob(A + "/*battle-*.jsonl")):
        if "1794242540523" in f:
            continue
        for l in open(f):
            r = json.loads(l)
            if r["kind"] != "llm":
                continue
            p = r["payload"]; u = (p.get("info") or {}).get("usage") or {}
            if u.get("cache_read_input_tokens", 0) > 0 and u.get("cache_creation_input_tokens", 0) > 0:
                X.append(feats(p["user"])); y.append(u["cache_creation_input_tokens"])
    return np.array(X, float), np.array(y, float)

def fit():
    X, y = samples()
    w, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ w
    return w, float(np.mean(np.abs(pred - y) / y)), len(y)

W = None
def tokens(t):
    global W
    if W is None:
        W = fit()[0]
    f = feats(t); f[-1] = 0.0          # no constant for a fragment
    return float(np.dot(W, f))

if __name__ == "__main__":
    w, err, n = fit()
    print("n", n, "mean abs rel error", round(err, 4)); print("weights", [round(x, 3) for x in w])
