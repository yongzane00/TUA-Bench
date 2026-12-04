"""Read-only: do independent attempts on the same task produce the same patch, and does agreement predict reward 1?

Usage: python -I diff_agreement.py <jobs root> <arm>[+<arm>...]
Reads agent/final.diff and result.json of every trial. Test files (paths with /tests/) are ignored.
Signatures: L1 = normalized +/- lines per file (exact functional edit), L2 = removed lines per file (what was
replaced), L3 = set of files changed.
"""
import json
import pathlib
import re
import sys
from itertools import combinations

root = pathlib.Path(sys.argv[1])


def load(arm):
    rows = []
    for job in sorted((root / arm).glob("20*")):
        for trial in sorted(job.iterdir()):
            rj = trial / "result.json"
            fd = trial / "agent" / "final.diff"
            if not rj.exists():
                continue
            r = json.loads(rj.read_text(encoding="utf-8"))
            task = r["task_name"].split("/")[-1]
            vr = (r.get("verifier_result") or {}).get("rewards") or {}
            reward = float(vr.get("reward") or 0.0)
            diff = fd.read_text(encoding="utf-8", errors="replace") if fd.exists() else ""
            rows.append(dict(task=task, reward=reward, diff=diff, name=trial.name))
    return rows


def signatures(diff):
    files = {}
    cur = None
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            m = re.search(r" b/(\S+)$", line)
            cur = m.group(1) if m else None
            if cur and ("/tests/" in cur or cur.startswith("tests/")):
                cur = None
            if cur:
                files[cur] = {"plus": set(), "minus": set()}
            continue
        if cur is None or line.startswith(("+++", "---", "@@", "index ")):
            continue
        if line.startswith("+"):
            s = re.sub(r"\s+", " ", line[1:]).strip()
            if s and not s.startswith("#"):
                files[cur]["plus"].add(s)
        elif line.startswith("-"):
            s = re.sub(r"\s+", " ", line[1:]).strip()
            if s and not s.startswith("#"):
                files[cur]["minus"].add(s)
    files = {f: v for f, v in files.items() if v["plus"] or v["minus"]}
    l1 = frozenset((f, frozenset(v["plus"]), frozenset(v["minus"])) for f, v in files.items())
    l2 = frozenset((f, frozenset(v["minus"])) for f, v in files.items())
    l3 = frozenset(files)
    return l1, l2, l3, bool(files)


rows = []
for a in sys.argv[2].split("+"):
    rows += load(a)
for r in rows:
    r["l1"], r["l2"], r["l3"], r["nonempty"] = signatures(r["diff"])
tasks = sorted({r["task"] for r in rows})
stats = {k: {"both1": [0, 0], "one1": [0, 0], "both0": [0, 0]} for k in ("l1", "l2", "l3")}
for t in tasks:
    trs = [r for r in rows if r["task"] == t and r["nonempty"]]
    for a, b in combinations(trs, 2):
        cls = "both1" if a["reward"] == 1 and b["reward"] == 1 else ("both0" if a["reward"] < 1 and b["reward"] < 1 else "one1")
        for k in ("l1", "l2", "l3"):
            stats[k][cls][1] += 1
            if a[k] == b[k]:
                stats[k][cls][0] += 1
print(f"{len(rows)} trials, {sum(r['nonempty'] for r in rows)} with a non-empty source diff, {len(tasks)} tasks")
print("pairs within task: agree / pairs")
for k in ("l1", "l2", "l3"):
    s = stats[k]
    print(f"  {k}: both solved {s['both1'][0]}/{s['both1'][1]}, one solved {s['one1'][0]}/{s['one1'][1]}, both wrong {s['both0'][0]}/{s['both0'][1]}")
# Selector simulation: draw 2 attempts (every ordered pair); if they agree at L1 -> commit (count solved if reward 1
# of the agreed; else pick the FIRST (earliest finished is unknown here, so just a) -> what is P(solved)?
for k in ("l1", "l2"):
    agree_solved = agree_total = 0
    for t in tasks:
        trs = [r for r in rows if r["task"] == t and r["nonempty"]]
        for a, b in combinations(trs, 2):
            if a[k] == b[k]:
                agree_total += 1
                agree_solved += int(a["reward"] == 1)
    print(f"  precision of '{k} agreement => solved': {agree_solved}/{agree_total}")
# pairs where exactly one is solved and the two disagree: a selector must choose; how often does the wrong one have
# a non-empty diff (so 'non-empty' alone cannot choose)?
