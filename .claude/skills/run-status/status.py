#!/usr/bin/env python3
"""Status of harbor benchmark runs (run in WSL with python3).

    status.py                      every unfinished run under jobs/, or the newest run if none
    status.py <model>/<variant>    newest run of that variant, e.g. qwen36-35b-a3b/harness0-attempt5
    status.py <run_dir>            a specific run folder

Reports progress, ETA, success so far, outcome mix, harness health signals (stalled model
calls, summarizations, H3 hook fallbacks), the harbor process and the model server's queue.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# TUA_JOBS overrides the jobs folder, e.g. a second drvfs mount when WSL's /mnt/c view goes stale
JOBS = Path(os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs"))
STALL_MS = 590_000  # a model call this long means litellm's 600 s request timeout fired


def parse_time(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.astimezone()  # naive stamps in result.json are local time


def runs_to_show(arg):
    if arg:
        p = Path(arg) if arg.startswith("/") else JOBS / arg
        if (p / "result.json").exists():
            return [p]
        cands = sorted(d for d in p.glob("20*") if (d / "result.json").exists())
        if not cands:
            sys.exit(f"no runs under {p}")
        return [cands[-1]]
    every = sorted((d for d in JOBS.glob("*/*/20*") if (d / "result.json").exists()), key=lambda d: d.stat().st_mtime)
    procs = " ".join(harbor_processes())
    # active = unfinished AND its harbor process is alive (unfinished without a process = interrupted)
    active = [d for d in every if not json.loads((d / "result.json").read_text()).get("finished_at")
              and str(d.parent.relative_to(JOBS)) in procs]
    return active or every[-1:]


def server_queue(api_base):
    try:
        base = api_base.rsplit("/v1", 1)[0]
        text = urllib.request.urlopen(base + "/metrics", timeout=5).read().decode()
        get = lambda name: sum(float(m) for m in re.findall(rf"^vllm:{name}\{{[^}}]*\}} ([0-9.e+]+)$", text, re.M))
        return f"running {get('num_requests_running'):.0f}, waiting {get('num_requests_waiting'):.0f}"
    except Exception as e:
        return f"unreachable ({type(e).__name__})"


def harbor_processes():
    out = subprocess.run(["pgrep", "-af", "harbor run"], capture_output=True, text=True).stdout
    return [ln for ln in out.splitlines() if ".venv/bin/harbor run" in ln]


def report(run):
    r = json.loads((run / "result.json").read_text())
    s = r["stats"]
    total = r["n_total_trials"]
    done, running, pending = s["n_completed_trials"], s["n_running_trials"], s["n_pending_trials"]
    cfg = json.loads((run / "config.json").read_text())
    agent = cfg["agents"][0]
    started = parse_time(r["started_at"])
    end = parse_time(r["finished_at"]) if r.get("finished_at") else datetime.now(timezone.utc)
    hours = (end - started).total_seconds() / 3600

    rel = run.relative_to(JOBS)
    print(f"\n=== {rel}")
    print(f"agent: {agent.get('import_path') or agent.get('name')}   model: {agent['model_name']}   "
          f"attempts {cfg['n_attempts']}   concurrency {cfg['n_concurrent_trials']}")
    alive = any(str(rel.parent) in p for p in harbor_processes())
    state = "FINISHED" if r.get("finished_at") else ("running" if alive else "INTERRUPTED")
    eta = ""
    if state == "running" and done:
        left_h = hours / done * (total - done)
        eta = f"   ETA ~{left_h:.1f} h (around {datetime.fromtimestamp(datetime.now().timestamp() + left_h * 3600):%a %H:%M})"
    print(f"{state}: {done}/{total} done, {running} running, {pending} queued   elapsed {hours:.1f} h{eta}")

    rows = []
    for f in run.glob("*__*/result.json"):
        d = json.loads(f.read_text())
        rw = next(iter(((d.get("verifier_result") or {}).get("rewards") or {}).values()), None) or 0.0
        md = (d.get("agent_result") or {}).get("metadata") or {}
        rows.append(dict(trial=f.parent.name, ok=rw == 1, exc=(d.get("exception_info") or {}).get("exception_type"),
                         summ=md.get("summarization_count") or 0,
                         stalls=sum(x >= STALL_MS for x in md.get("api_request_times_msec") or []),
                         ver=(d.get("agent_info") or {}).get("version")))
    if rows:
        n = len(rows)
        ok = sum(r_["ok"] for r_ in rows)
        mix = Counter("timeout" if r_["exc"] == "AgentTimeoutError" else (r_["exc"] or ("solved" if r_["ok"] else "wrong"))
                      for r_ in rows)
        note = "" if state == "FINISHED" else "  (partial: tasks finish unevenly, don't compare yet)"
        print(f"success (reward == 1): {ok}/{n} = {ok / n:.1%}{note}")
        print(f"outcomes: {dict(mix.most_common())}")
        print(f"agent versions: {dict(Counter(r_['ver'] for r_ in rows))}")
        st = [r_ for r_ in rows if r_["stalls"]]
        sm = [r_ for r_ in rows if r_["summ"]]
        print(f"health: stalled model calls (>=590 s) {sum(r_['stalls'] for r_ in st)} in {len(st)} trials;  "
              f"trials that summarized {len(sm)}" + (f" (max {max(r_['summ'] for r_ in sm)} times)" if sm else ""))
        hook = sum("Prompt hook" in (p.read_text(errors="ignore")) for p in run.glob("*__*/trial.log"))
        if "harness3" in str(agent.get("import_path") or ""):
            print(f"H3 hook fallbacks: {hook}")
        other = [r_ for r_ in rows if r_["exc"] and r_["exc"] != "AgentTimeoutError"]
        for r_ in other[:5]:
            print(f"   non-timeout error: {r_['trial']} {r_['exc']}")
    if state == "INTERRUPTED":
        print("harbor process: not running (harbor 0.6.3 cannot resume an interrupted job)")
    elif state == "running":
        print(f"model server {agent['kwargs'].get('api_base')}: {server_queue(agent['kwargs'].get('api_base', ''))}")


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    for run in runs_to_show(arg):
        report(run)
    procs = harbor_processes()
    print(f"\nharbor processes on this machine: {len(procs)}")
    for p in procs:
        print("   " + p[:160])


if __name__ == "__main__":
    main()
