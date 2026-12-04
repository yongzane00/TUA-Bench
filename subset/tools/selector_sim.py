"""Read-only: simulate the quorum selector on existing independent attempts (pairs and triples within a task).

Policy: (1) two candidates with equal normalized source diffs (L1) -> commit that patch;
        (2) else the earliest candidate that finished on its own; (3) else attempt 1 (the first listed).
Usage: python -I selector_sim.py <jobs root> <arm>[+<arm>...]   (BUDGET env, default 900)
"""
import json
import os
import pathlib
import re
import sys
from datetime import datetime
from itertools import combinations

BUDGET = float(os.environ.get("BUDGET", "900"))
ORIG = float(os.environ.get("ORIG", BUDGET))  # the budget the runs were made with
root = pathlib.Path(sys.argv[1])


def parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def sig(diff):
    files, cur = {}, None
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            m = re.search(r" b/(\S+)$", line)
            cur = m.group(1) if m else None
            if cur and ("/tests/" in cur or cur.startswith("tests/")):
                cur = None
            if cur:
                files[cur] = (set(), set())
            continue
        if cur is None or line.startswith(("+++", "---", "@@", "index ")):
            continue
        s = re.sub(r"\s+", " ", line[1:]).strip()
        if not s or s.startswith("#"):
            continue
        if line.startswith("+"):
            files[cur][0].add(s)
        elif line.startswith("-"):
            files[cur][1].add(s)
    files = {f: v for f, v in files.items() if v[0] or v[1]}
    return frozenset((f, frozenset(p), frozenset(m)) for f, (p, m) in files.items()) if files else None


rows = []
for arm in sys.argv[2].split("+"):
    for job in sorted((root / arm).glob("20*")):
        for trial in sorted(job.iterdir()):
            rj = trial / "result.json"
            if not rj.exists():
                continue
            r = json.loads(rj.read_text(encoding="utf-8"))
            ae = r.get("agent_execution") or {}
            if not ae.get("started_at") or not ae.get("finished_at"):
                continue
            dur = (parse(ae["finished_at"]) - parse(ae["started_at"])).total_seconds()
            vr = (r.get("verifier_result") or {}).get("rewards") or {}
            md = (r.get("agent_result") or {}).get("metadata") or {}
            cut = bool((md.get("budget") or {}).get("stop")) or dur >= BUDGET - 5
            reward = float(vr.get("reward") or 0.0)
            if ORIG > BUDGET and dur > BUDGET:  # re-cut a longer run at a shorter budget: the state at the cut is unknown
                cut, reward = True, 0.0
            fd = trial / "agent" / "final.diff"
            diff = fd.read_text(encoding="utf-8", errors="replace") if fd.exists() else ""
            rows.append(dict(task=r["task_name"].split("/")[-1], reward=reward, dur=dur, cut=cut, sig=sig(diff)))
tasks = sorted({r["task"] for r in rows})


def pick(cands):
    for a, b in combinations(cands, 2):
        if a["sig"] is not None and a["sig"] == b["sig"]:
            return a, "quorum", max(a["dur"], b["dur"])
    fin = [c for c in cands if not c["cut"]]
    if fin:
        c = min(fin, key=lambda c: c["dur"])
        return c, "earliest", BUDGET
    return cands[0], "attempt1", BUDGET


n = len(rows)
solved1 = sum(r["reward"] == 1 for r in rows)
print(f"{n} trials, {len(tasks)} tasks, pass@1 {solved1} of {n}")
for k in (2, 3):
    tot = wins = cnt = quorum = qsolved = 0.0
    qtimes = []
    oracle = 0.0
    earliest_only = 0.0
    for t in tasks:
        trs = [r for r in rows if r["task"] == t]
        combos = list(combinations(trs, k))
        if not combos:
            continue
        w = len(trs) / len(combos)  # weight so each task counts its trials
        for c in combos:
            chosen, how, tfin = pick(list(c))
            tot += w * (chosen["reward"] == 1)
            oracle += w * any(x["reward"] == 1 for x in c)
            fin = [x for x in c if not x["cut"]]
            e = min(fin, key=lambda x: x["dur"]) if fin else c[0]
            earliest_only += w * (e["reward"] == 1)
            cnt += w
            if how == "quorum":
                quorum += w
                qsolved += w * (chosen["reward"] == 1)
                qtimes.append(tfin)
    qtimes.sort()
    med = qtimes[len(qtimes) // 2] if qtimes else None
    print(f"K={k}: policy solved {tot:.1f} of {cnt:.0f} (oracle {oracle:.1f}; earliest-only {earliest_only:.1f}); "
          f"quorum formed in {quorum:.1f}, of which solved {qsolved:.1f}; quorum time median {med and int(med)} s")
