#!/usr/bin/env python3
"""Grade the H15 snapshots of finished runs (batch 8, spare-time Design 2): one Harbor job per (arm, round, t).

    cd ~/work/TUA-Bench
    python3 subset/tools/grade_snapshots.py <config> [<config> ...]      (WSL; jobs folder from $TUA_JOBS)

A config is a name under jobs/qwen38-flash-next/, or <folder>/<name> for another jobs folder (e.g. pilot/<self-test>).

For every finished job folder of each config (one per round) and every snapshot time t, the trials whose
`agent/snapshot-<t>.diff` is not empty are graded: the harbor agent `apply_diff` applies the diff in a fresh task
container and the task's verifier grades it. An empty snapshot is not graded (no change: the nop check scored 0 on
all 20 dev tasks); subset/tools/anytime_report.py counts it as 0. Output: `jobs/pilot/snapgrade-<config>-<job>-t<t>/`
(the generated `grade-config.yaml`, Harbor's output `harbor-run.log` and Harbor's job folder). The jobs run one after another, each with at most 4
containers at once. A (config, job, t) that already has a finished grading job is skipped, so a restart resumes.
Passes DOCKER_CONFIG and HARBOR_APT_MIRROR through to harbor (environment).
"""
import glob
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

JOBS = os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL = "qwen38-flash-next"
CONCURRENT = 4


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def finished(folder):
    """True if a Harbor job under `folder` finished with not every trial errored (as run_groups.sh)."""
    for p in glob.glob(f"{folder}/20*/result.json"):
        try:
            d = jload(p)
        except Exception:
            continue
        s = d.get("stats") or {}
        if d.get("finished_at") and s.get("n_errored_trials", 0) < (d.get("n_total_trials") or 1):
            return True
    return False


def snapshots(job):
    """{t: {task: diff path}} for the non-empty snapshots of one job folder."""
    out = {}
    for p in sorted(glob.glob(f"{job}/*__*/result.json")):
        trial = os.path.dirname(p)
        task = os.path.basename(trial).rsplit("__", 1)[0]
        md = (jload(p).get("agent_result") or {}).get("metadata") or {}
        for s in (md.get("contract") or {}).get("snapshots") or []:
            diff = os.path.join(trial, "agent", f"snapshot-{s['at_sec']:g}.diff")
            if os.path.exists(diff) and Path(diff).read_bytes().strip():
                out.setdefault(s["at_sec"], {})[task] = diff
    return out


def config_text(diffs):
    lines = ["n_attempts: 1", f"n_concurrent_trials: {CONCURRENT}", "datasets:",
             "- path: ../datasets/swe-bench-verified", "  task_names:"]
    lines += [f"  - {t}" for t in sorted(diffs)]
    lines += ["agents:", "- import_path: harbor.agents.apply_diff:ApplyDiffAgent", "  kwargs:", "    repo: /testbed",
              "    diffs:"]
    lines += [f"      {t}: {json.dumps(p)}" for t, p in sorted(diffs.items())]
    return "\n".join(lines) + "\n"


def say(msg):
    print(f"{datetime.now():%F %T} {msg}", flush=True)


def main():
    cfgs = sys.argv[1:]
    if not cfgs:
        sys.exit(__doc__)
    for arg in cfgs:
        model, cfg = arg.split("/", 1) if "/" in arg else (MODEL, arg)
        for res in sorted(glob.glob(f"{JOBS}/{model}/{cfg}/20*/result.json")):
            job = os.path.dirname(res)
            if not jload(res).get("finished_at"):
                say(f"skip unfinished job {cfg}/{os.path.basename(job)}")
                continue
            for t, diffs in sorted(snapshots(job).items()):
                name = f"snapgrade-{cfg}-{os.path.basename(job)}-t{t:g}"
                out = f"{JOBS}/pilot/{name}"
                if finished(out):
                    say(f"{name}: already graded")
                    continue
                os.makedirs(out, exist_ok=True)
                with open(f"{out}/grade-config.yaml", "w", encoding="utf-8") as f:
                    f.write(config_text(diffs))
                for attempt in (1, 2):
                    say(f"{name}: START {len(diffs)} snapshots (try {attempt})")
                    with open(f"{out}/harbor-run.log", "a", encoding="utf-8") as log:
                        rc = subprocess.call(["uv", "run", "--no-sync", "harbor", "run", "-c",
                                              f"{out}/grade-config.yaml", "-o", out, "--yes"], stdout=log, stderr=log)
                    say(f"{name}: END exit {rc}")
                    if finished(out):
                        break
    say("grading done")


if __name__ == "__main__":
    main()
