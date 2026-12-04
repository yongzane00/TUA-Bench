#!/usr/bin/env python3
"""Compare finished harbor runs on the 40-task subset (run in WSL with the repo venv).

    analyze.py KEY=<model>/<variant>[/<timestamp>] [KEY=...] [--include-excluded] [--tasks]

The first KEY is the baseline; every other run is compared with it, paired by task.
A <model>/<variant> without a timestamp resolves to its newest run that is not excluded.
Runs listed in EXCLUDED are skipped unless --include-excluded is given.

Example:
    analyze.py H0=qwen38-flash-next/harness0-attempt5 H3=qwen38-flash-next/harness3-attempt5
"""
import json
import os
import random
import statistics as stx
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "/home/<win-user>/work/TUA-Bench/subset/tools")
import plot_harness_compare as P  # noqa: E402  (difficulty strata, leak check, scoring)

# TUA_JOBS overrides the jobs folder, e.g. a second drvfs mount when WSL's /mnt/c view goes stale
JOBS = Path(os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs"))
EXCLUDED = {"qwen38-flash-next/harness2-attempt5/2026-09-29__17-27-49",  # accidental H2 re-run
            "qwen38-flash-next/harness7-time1800-attempt5/2026-10-11__06-00-37",  # retired uneven H7 1800 s run
            "qwen38-flash-next/harness0-time1800-attempt5/2026-10-11__22-58-31",  # retired hidden 1800 s run (network dropouts)
            "qwen38-flash-next/harness0-time3600-attempt5/2026-10-15__15-17-05"}  # retired hidden 3600 s run (replaced by the Oct 25 re-run)
STALL_MS = 590_000
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))


def resolve(spec, include_excluded):
    p = JOBS / spec
    if (p / "result.json").exists():
        if str(p.relative_to(JOBS)) in EXCLUDED and not include_excluded:
            sys.exit(f"{spec} is excluded from analysis (pass --include-excluded to use it)")
        return p
    runs = [d for d in sorted(p.glob("20*")) if (d / "result.json").exists()
            and (include_excluded or str(d.relative_to(JOBS)) not in EXCLUDED)]
    if not runs:
        sys.exit(f"no usable run under {p}")
    return runs[-1]


def load(run):
    cfg = json.loads((run / "config.json").read_text())
    mi = cfg["agents"][0]["kwargs"].get("model_info") or {}
    pin, pout = mi.get("input_cost_per_token", 0), mi.get("output_cost_per_token", 0)
    rows = []
    for t in sorted(run.glob("*__*")):
        if not (t / "result.json").exists():
            continue
        d = json.loads((t / "result.json").read_text())
        rw = next(iter(((d.get("verifier_result") or {}).get("rewards") or {}).values()), None) or 0.0
        ae, ar = d.get("agent_execution") or {}, d.get("agent_result") or {}
        md = ar.get("metadata") or {}
        times = md.get("api_request_times_msec") or []
        steps = []
        tj = t / "agent" / "trajectory.json"
        if tj.exists():
            steps = [s for s in json.loads(tj.read_text())["steps"] if s.get("source") == "agent"]
        waits = []  # gap between consecutive steps minus that step's model call = terminal wait + overhead
        for j in range(1, min(len(steps), len(times))):
            g = (ts(steps[j]["timestamp"]) - ts(steps[j - 1]["timestamp"])).total_seconds() - times[j] / 1000
            if -5 < g < 4000:
                waits.append(g)
        empty = sum(1 for s in steps if (s.get("tool_calls") or []) and not any(
            str((c.get("arguments") or {}).get("keystrokes", "")).strip() for c in s["tool_calls"] if isinstance(c.get("arguments"), dict)))
        i, o = ar.get("n_input_tokens") or 0, ar.get("n_output_tokens") or 0
        rows.append(dict(
            task=t.name.rsplit("__", 1)[0], reward=rw, ok=rw == 1, exc=(d.get("exception_info") or {}).get("exception_type"),
            secs=(ts(ae["finished_at"]) - ts(ae["started_at"])).total_seconds() if ae.get("finished_at") else None,
            api=sum(times) / 1000, turns=len(steps), out=o, inp=i, cost=i * pin + o * pout,
            peak=max(((s.get("metrics") or {}).get("prompt_tokens") or 0) for s in steps) if steps else 0,
            summ=md.get("summarization_count") or 0, stalls=sum(x >= STALL_MS for x in times),
            waits=waits, empty=empty, leak=P.ran_solved(t)))
    return rows


def by_task(rows, field="ok"):
    b = defaultdict(list)
    for r in rows:
        b[r["task"]].append(float(r[field]))
    return b


def paired(a, b, reps=10000):
    tasks = sorted(set(a) & set(b))
    rnd = random.Random(0)
    diff = lambda ts_: stx.mean(stx.mean(b[t]) - stx.mean(a[t]) for t in ts_)
    boots = sorted(diff([rnd.choice(tasks) for _ in tasks]) for _ in range(reps))
    return diff(tasks), boots[int(.025 * reps)], boots[int(.975 * reps)], sum(x <= 0 for x in boots) / reps, len(tasks)


def med(xs):
    xs = [x for x in xs if x is not None]
    return stx.median(xs) if xs else 0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if not args:
        sys.exit(__doc__)
    runs = {}
    for a in args:
        key, spec = a.split("=", 1) if "=" in a else (a, a)
        runs[key] = resolve(spec, "--include-excluded" in flags)
    D = {k: load(v) for k, v in runs.items()}
    base = next(iter(D))

    print("=== runs")
    for k, v in runs.items():
        print(f"  {k:<6} {v.relative_to(JOBS)}   {len(D[k])} trials")

    print("\n=== 1. score = harbor Mean: reward averaged over all trials, partial credit, missing = 0 (95% CI, bootstrap over tasks)")
    for k, rows in D.items():
        b = by_task(rows, "reward")
        lo, hi = P.bootstrap(b, "success", 4000)  # equal-task mean of the given values
        adj = defaultdict(list)
        for r in rows:
            adj[r["task"]].append(0.0 if r["leak"] else float(r["reward"]))
        S = P.score(b, "stratified")
        print(f"  {k:<6} score {stx.mean(r['reward'] for r in rows):.3f} [{lo:.3f}, {hi:.3f}]   leak-adjusted {P.score(adj, 'success'):.3f}   "
              f"stratified S {S:.3f}   reward == 1: {P.score(by_task(rows), 'success'):.1%}")

    if len(D) > 1:
        print(f"\n=== 2. paired difference in score vs {base} (bootstrap over shared tasks)")
        for k in list(D)[1:]:
            o, lo, hi, p, n = paired(by_task(D[base], "reward"), by_task(D[k], "reward"))
            print(f"  {k} - {base}: {o:+.3f}  95% CI [{lo:+.3f}, {hi:+.3f}]  P(diff <= 0) = {p:.2f}   ({n} tasks)")
        print("  scale: two identical qwen3.8 H2 runs differed by about 0.016; per-task swings of 2/5 attempts are common noise")

        print(f"\n=== 3. per task vs {base}: fully solved (reward == 1) out of attempts, tasks that moved by >= 2")
        bb = by_task(D[base])
        for k in list(D)[1:]:
            kb = by_task(D[k])
            mv = [(t, sum(bb[t]), sum(kb[t])) for t in bb if t in kb]
            print(f"  {k}: up {sum(b > a for _, a, b in mv)}, down {sum(b < a for _, a, b in mv)}, same {sum(a == b for _, a, b in mv)}")
            for t, a, b in sorted(mv, key=lambda x: x[2] - x[1]):
                if abs(b - a) >= 2 or "--tasks" in flags:
                    print(f"     {t:<34} {base} {a:.0f}  {k} {b:.0f}")

    print("\n=== 4. time, turns, tokens, cost per trial (medians; mean in brackets)")
    for k, rows in D.items():
        s = [r["secs"] for r in rows if r["secs"]]
        non = [r["secs"] - r["api"] for r in rows if r["secs"] and r["api"]]
        print(f"  {k:<6} agent {med(s) / 60:5.1f} min ({stx.mean(s) / 60:4.1f})   model {med([r['api'] for r in rows]) / 60:5.1f} min   "
              f"non-model {med(non) / 60:4.1f} min   turns {med([r['turns'] for r in rows]):3.0f} ({stx.mean([r['turns'] for r in rows]):4.1f})   "
              f"out {med([r['out'] for r in rows]) / 1e3:5.1f}k   in {med([r['inp'] for r in rows]) / 1e3:5.0f}k   "
              f"peak prompt {med([r['peak'] for r in rows]) / 1e3:4.0f}k   "
              f"tok/s {sum(r['out'] for r in rows) / max(sum(r['api'] for r in rows), 1):5.1f}   cost ${stx.mean([r['cost'] for r in rows]):.4f}")

    print("\n=== 5. waiting per turn (gap between steps minus the model call, seconds) and empty 'wait' turns")
    for k, rows in D.items():
        w = sorted(x for r in rows for x in r["waits"])
        turns = sum(r["turns"] for r in rows)
        if w:
            print(f"  {k:<6} median {w[len(w) // 2]:5.1f}   p90 {w[int(.9 * len(w))]:5.1f}   total {sum(w) / 3600:4.1f} h   "
                  f"empty-wait turns {sum(r['empty'] for r in rows)} ({sum(r['empty'] for r in rows) / max(turns, 1):.1%})")

    print("\n=== 6. outcomes and health")
    for k, rows in D.items():
        mix = Counter("timeout" if r["exc"] == "AgentTimeoutError" else (r["exc"] or ("solved" if r["ok"] else "wrong")) for r in rows)
        print(f"  {k:<6} {dict(mix.most_common())}   timeouts that still scored 1: {sum(r['ok'] and r['exc'] == 'AgentTimeoutError' for r in rows)}   "
              f"summarized {sum(r['summ'] > 0 for r in rows)}   stalled calls {sum(r['stalls'] for r in rows)}")


if __name__ == "__main__":
    main()
