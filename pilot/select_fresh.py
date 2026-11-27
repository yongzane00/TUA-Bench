#!/usr/bin/env python3
"""Pick the fresh confirmatory set for the Race study (stage 3): 60 Django tasks never used before.

    python3 pilot/select_fresh.py <swe-bench-verified dir>      (prints the "Fresh set (stage 3)" section of tasks.md)

The rule is fixed here (2026-11-27), before any check or agent run on these tasks, so the set cannot follow results:
  1. The same filters as select_tasks.py rules 1-3: repo django/django; difficulty "<15 min fix" or "15 min - 1 hour";
     the reference patch changes exactly one file under django/; at least one FAIL_TO_PASS test.
  2. Issue date 2019-04-25 to 2022-01-26 (inclusive): after the 20 dev tasks, before the 40 held-out tasks, so no
     task is in either list (asserted below).
  3. As for the held-out set (select_tasks.py rule 5): the changed file is not a file that a dev task changes.
  4. Sort the pool by (issue date, task name). With one random.Random(20261127), draw 30 "<15 min fix" tasks with
     rng.sample(pool_lt15, 30), then 30 "15 min - 1 hour" tasks with rng.sample(pool_15to60, 30) (same rng, in this
     order). The set is listed by issue date.
  5. Each drawn task is checked with the oracle (reference patch must score 1, 2 attempts) and nop (no change must
     score 0) configs, as the held-out set was (pilot/configs/oracle-fresh.yaml, nop-fresh.yaml; check_tasks.py).
     A task that fails is listed in pilot/excluded.md and is NOT replaced: the set shrinks. pilot/excluded.md is
     therefore not used to build the pool here (it would change the draw); it only marks drawn tasks as excluded.
"""
import json
import pathlib
import random
import re
import sys

SEED = 20261127
START, END = "2019-04-25", "2022-01-26"
N_PER_DIFF = 30
DIFFS = ("<15 min fix", "15 min - 1 hour")

here = pathlib.Path(__file__).resolve().parent
root = pathlib.Path(sys.argv[1])

tasks_md = (here / "tasks.md").read_text(encoding="utf-8")
block = tasks_md.split("```text", 1)[1].split("```", 1)[0]
dev = block.split("# dev", 1)[1].split("# held-out", 1)[0].split()
held = block.split("# held-out", 1)[1].split("#", 1)[0].split()
assert len(dev) == 20 and len(held) == 40, (len(dev), len(held))
excluded_md = (here / "excluded.md").read_text(encoding="utf-8")
excluded = set(re.findall(r"^\| `([^`]+)`", excluded_md, flags=re.M))


def info(d):
    c = json.loads((d / "tests" / "config.json").read_text())
    if c["repo"] != "django/django" or c["difficulty"] not in DIFFS:
        return None
    files = sorted(set(re.findall(r"^diff --git a/(\S+) ", c["patch"], flags=re.M)))
    f2p = json.loads(c["FAIL_TO_PASS"]) if isinstance(c["FAIL_TO_PASS"], str) else c["FAIL_TO_PASS"]
    if len(files) != 1 or not files[0].startswith("django/") or not f2p:
        return None
    parts = files[0].split("/")[1:-1]
    return dict(task=d.name, date=c["created_at"][:10], diff=c["difficulty"], file=files[0],
                family="/".join(parts[:2]) if parts else "(top)", f2p=len(f2p))


rows = {r["task"]: r for r in (info(d) for d in sorted(root.iterdir()) if (d / "tests" / "config.json").exists()) if r}
dev_files = {rows[t]["file"] for t in dev}
pool = sorted((r for r in rows.values() if START <= r["date"] <= END and r["file"] not in dev_files),
              key=lambda r: (r["date"], r["task"]))
assert not ({r["task"] for r in pool} & (set(dev) | set(held))), "pool overlaps dev or held-out"

rng = random.Random(SEED)
drawn = []
for diff in DIFFS:
    sub = [r for r in pool if r["diff"] == diff]
    drawn += rng.sample(sub, N_PER_DIFF)
    print(f"Pool {diff!r}: {len(sub)} tasks", file=sys.stderr)
drawn.sort(key=lambda r: (r["date"], r["task"]))
bad = [r["task"] for r in drawn if r["task"] in excluded]

print(f"Pool after the rules: {len(pool)} tasks ({sum(r['diff'] == DIFFS[0] for r in pool)} \"<15 min fix\", "
      f"{sum(r['diff'] == DIFFS[1] for r in pool)} \"15 min - 1 hour\"), issue dates {START} to {END}, changed file "
      f"not changed by a dev task. Draw: random.Random({SEED}), 30 of each difficulty ({DIFFS[0]!r} first). "
      f"Usable after the oracle/nop check: {len(drawn) - len(bad)} of {len(drawn)}; excluded tasks are not replaced.\n")
print("| # | Task | Issue date | Difficulty | File changed by the reference patch | Family | Tests that must turn to pass |")
print("|---|---|---|---|---|---|---|")
for i, r in enumerate(drawn, 1):
    mark = " (excluded)" if r["task"] in bad else ""
    print(f"| {i} | `{r['task']}`{mark} | {r['date']} | {r['diff']} | `{r['file']}` | {r['family']} | {r['f2p']} |")
print("\n```text")
print("# fresh (stage 3), usable")
print("\n".join(r["task"] for r in drawn if r["task"] not in bad))
if bad:
    print("# fresh (stage 3), excluded, not replaced")
    print("\n".join(bad))
print("```")
