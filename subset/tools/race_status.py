#!/usr/bin/env python3
"""Status of the batch 7 race pilot: per arm and round, trials finished, solved (reward 1), errors, and for H14 arms
how the race was decided (first done by attempt 1 or 2, or the deadline) and the losers' kill time. Other arms (batch 8)
can be named after the jobs folder.

    python3 subset/tools/race_status.py [jobs dir] [arm ...]      (default: $TUA_JOBS or the C-drive jobs folder)
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

ARMS = ["swe-dev-single-time600-rounds3", "swe-dev-race2-time600-rounds3", "swe-dev-single-time1200-rounds3",
        "swe-dev-single-time900-rounds3", "swe-dev-race2-time900-rounds3"]
ARMS = sys.argv[2:] or ARMS
jobs = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
    "TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")) / "qwen38-flash-next"


def load(p: Path) -> dict:
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


for arm in ARMS:
    runs = sorted(d for d in (jobs / arm).glob("20*") if d.is_dir()) if (jobs / arm).exists() else []
    print(f"{arm}: {len(runs)} job folder(s)")
    for run in runs:
        job = load(run / "result.json")
        trials = [load(t / "result.json") for t in sorted(run.glob("*__*")) if (t / "result.json").exists()]
        done = [t for t in trials if t.get("finished_at")]
        solved = sum(1 for t in done if ((t.get("verifier_result") or {}).get("rewards") or {}).get("reward") == 1)
        errors = Counter((t.get("exception_info") or {}).get("exception_type") for t in done if t.get("exception_info"))
        line = (f"  {run.name}: {len(done)} of {job.get('n_total_trials', '?')} finished, solved {solved}, "
                f"errors {sum(errors.values())}{' ' + dict(errors).__repr__() if errors else ''}"
                f"{'' if job.get('finished_at') else '  (running)'}")
        races = [((t.get("agent_result") or {}).get("metadata") or {}).get("race") for t in done]
        races = [r for r in races if r]
        if races:
            how = Counter(f"won by {r['winner']}" if r["winner"] else "deadline" for r in races)
            kills = sorted(r["kill"].get("in_container_sec") or r["kill"].get("sec") or 0 for r in races if r.get("kill"))
            line += f"\n    {dict(how)}; loser kill s max {max(kills):.1f}" if kills else f"\n    {dict(how)}"
        print(line)
