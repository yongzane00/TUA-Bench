#!/usr/bin/env python3
"""Batch 10 (spare-time run A): report of the live H16 Settle arm by its frozen entry in analysis-plan.md.

    cd ~/work/TUA-Bench
    python3 subset/tools/settle_live_report.py [<config>]      (read only; jobs from $TUA_JOBS)

<config>: a name under jobs/qwen38-flash-next/ (default swe-dev-settle-live-time1200-rounds2), or <folder>/<name> for
another jobs folder (e.g. pilot/selftest-settle). Only finished job
folders count (one per round). The reference is batch 8a's single-snap arm with the settle stop simulated by
`settle_offline.py` (rule D120 k1, keystroke classifier), scaled from 60 to the trials here.

Frozen pass rules (analysis-plan.md, "Batch 10"):
1. Solved at the end within +-5 of the 8a simulated T scaled to the trials here (40: 26.7, so 22 to 31 of 40).
2. Settled-pass rate = solved trials among the settle-stopped trials (`budget.stop == "settle"`): 0.68 to 0.88.
3. P95 delivery lateness of the settle stops (metadata `settle.lateness_sec`: the agent loop's end minus the settle
   time, both on the budget clock) at most 5 s.
4. Processes left after a settle stop: 0 trials whose terminal still had a foreground job after the stop's Ctrl-C (and
   SIGKILL) (`budget.stop_interrupt.foreground_after` not empty, or the listing failed).
Descriptive: stream-seconds (sum of `stopped_at_sec`), D(t) and AUC against 8a single (as run and simulated T).
"""
import glob
import json
import os
import statistics as stx
import sys

CFG = sys.argv[1] if len(sys.argv) > 1 else "swe-dev-settle-live-time1200-rounds2"
sys.argv = sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settle_offline as so  # noqa: E402
from ablation_report import gap_ci  # noqa: E402

JOBS = os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL, CFG = CFG.split("/", 1) if "/" in CFG else ("qwen38-flash-next", CFG)
TIMES = [300.0, 600.0, 900.0, 1200.0]
LIMIT, GRACE = 1200.0, 10.0
RULE = (120, 1, False)
REF_T = 40  # batch 8a single, simulated T solved at the end, of 60 (computed 2026-12-01 before batch 10; checked below)


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(f * (len(xs) - 1))))] if xs else None


def f1(x):
    return "-" if x is None else f"{x:.1f}"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def ci(r):
    return "n/a" if r is None else f"{r[0]:+.1f} ({r[1]:+.1f} to {r[2]:+.1f})"


def dvals(end, solved):
    return {x: (1.0 if solved and (x >= LIMIT or end <= x + GRACE) else 0.0) for x in TIMES}


def load():
    trials, jobs = [], []
    for res in sorted(glob.glob(f"{JOBS}/{MODEL}/{CFG}/20*/result.json")):
        if not jload(res).get("finished_at"):
            continue
        job_dir = os.path.dirname(res)
        jobs.append(os.path.basename(job_dir))
        for p in sorted(glob.glob(f"{job_dir}/*__*/result.json")):
            r = jload(p)
            md = (r.get("agent_result") or {}).get("metadata") or {}
            b = md.get("budget") or {}
            t = dict(task=os.path.basename(os.path.dirname(p)).rsplit("__", 1)[0], dir=os.path.dirname(p),
                     reward=((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0,
                     error=(r.get("exception_info") or {}).get("exception_type"), stop=b.get("stop"),
                     end=b.get("elapsed_sec"), loop_end=b.get("stopped_at_sec"), intr=b.get("stop_interrupt"),
                     cleanup=b.get("cleanup_sec"), settle=md.get("settle") or {},
                     tsnap=(md.get("contract") or {}).get("turn_snapshots") or {})
            t["solved"] = t["reward"] >= 1
            t["end"] = t["end"] if t["end"] is not None else LIMIT
            t["loop_end"] = t["loop_end"] if t["loop_end"] is not None else t["end"]
            t["v"] = dvals(t["end"], t["solved"])
            t["auc"] = stx.mean(t["v"].values())
            trials.append(t)
    return trials, jobs


def main():
    trials, jobs = load()
    n = len(trials)
    if not n:
        print(f"no finished trials for {CFG}")
        return
    tasks = sorted({t["task"] for t in trials})
    ref = so.prep(so.load(so.ARMS["single"]))
    sim = so.summary(ref, RULE)
    ref_t = sum(r["sT"] for r in sim["rows"])
    scale = n / len(ref)
    target = ref_t * scale
    st = [t for t in trials if t["stop"] == "settle"]
    solved = sum(t["solved"] for t in trials)
    sp = sum(t["solved"] for t in st)
    rate = sp / len(st) if st else None
    late = [t["settle"].get("lateness_sec") for t in st if t["settle"].get("lateness_sec") is not None]
    p95 = q(late, .95)
    left = [t for t in st if not t["intr"] or t["intr"].get("error") or t["intr"].get("foreground_after")]
    p1 = abs(solved - target) <= 5
    p2 = rate is not None and 0.68 <= rate <= 0.88
    p3 = p95 is not None and p95 <= 5.0 and len(late) == len(st)
    p4 = not left

    print("# Batch 10 report: live H16 Settle (rule D120 k1), terminus-2 + qwen3.8, 20 dev tasks\n")
    print(f"Config `{MODEL}/{CFG}`; rounds (finished job folders): {len(jobs)} ({', '.join(jobs)}); {n} trials on "
          f"{len(tasks)} tasks; trial errors {sum(1 for t in trials if t['error'])}"
          + (f" ({', '.join(sorted({t['error'] for t in trials if t['error']}))})" if any(t['error'] for t in trials)
             else "") + ".\n")
    if ref_t != REF_T:
        print(f"- Note: the 8a simulated T computed now is {ref_t} of {len(ref)}; the frozen entry used {REF_T}.\n")

    print("## 1. Frozen pass rules\n")
    table(["Rule", "Value", "Pass rule", "Pass"], [
        ["1. Solved at the end", f"{solved} of {n}",
         f"within +-5 of {target:.1f} (8a simulated T {ref_t} of {len(ref)} x {n}/{len(ref)})", "yes" if p1 else "no"],
        ["2. Settled-pass rate (solved / settle-stopped)", f"{sp} of {len(st)}" + (f" ({rate:.2f})" if st else ""),
         "0.68 to 0.88 (8a simulated: 32 of 41)", "yes" if p2 else "no"],
        ["3. P95 delivery lateness of settle stops (loop end - settle time)",
         f"{f1(p95)} s ({len(late)} of {len(st)} stops measured)", "5 s or less", "yes" if p3 else "no"],
        ["4. Settle stops with a foreground process left (or no listing)", f"{len(left)} of {len(st)}", "0",
         "yes" if p4 else "no"]])
    fails = [x for x, ok in (("1", p1), ("2", p2), ("3", p3), ("4", p4)) if not ok]
    print("**Decision: " + ("live Settle behaves as simulated (all four pass)." if not fails else
                            f"rule(s) {', '.join(fails)} failed; live Settle does not match the simulation there.")
          + "**\n")
    if left:
        print("Processes left: " + ", ".join(os.path.basename(t["dir"]) for t in left) + "\n")

    print("## 2. Stops and timing\n")
    stops = {}
    for t in trials:
        stops[t["stop"] or "done"] = stops.get(t["stop"] or "done", 0) + 1
    ss = [t["settle"].get("settle_at_sec") for t in st]
    cl = [t["cleanup"] for t in st if t["cleanup"] is not None]
    deliv = [t["end"] - t["settle"]["settle_at_sec"] for t in st if t["settle"].get("settle_at_sec") is not None]
    bg = sum(1 for t in st if t["intr"] and t["intr"].get("background_after"))
    table(["Item", "Value"], [
        ["Ended by: settle / own done / time", " / ".join(str(stops.get(k, 0)) for k in ("settle", "done", "time"))
         + "".join(f"; {k} {v}" for k, v in stops.items() if k not in ("settle", "done", "time"))],
        ["Settle time s, median / P95 / max", f"{f1(q(ss, .5))} / {f1(q(ss, .95))} / {f1(max(ss, default=None))}"],
        ["Lateness s (loop end - settle), median / P95 / max",
         f"{f1(q(late, .5))} / {f1(p95)} / {f1(max(late, default=None))}"],
        ["Cleanup s (Ctrl-C, listing, saved diff), median / P95 / max",
         f"{f1(q(cl, .5))} / {f1(q(cl, .95))} / {f1(max(cl, default=None))}"],
        ["End of the trial - settle time (incl. cleanup), median / P95 / max",
         f"{f1(q(deliv, .5))} / {f1(q(deliv, .95))} / {f1(max(deliv, default=None))}"],
        ["Settle stops with background jobs left running (by design)", f"{bg} of {len(st)}"],
        ["Turn snapshot calls; timeouts; errors",
         f"{sum(t['tsnap'].get('calls', 0) for t in trials)}; {sum(t['tsnap'].get('timeouts', 0) for t in trials)}; "
         f"{sum(t['tsnap'].get('errors', 0) for t in trials)}"]])

    print("## 3. Descriptive: D(t), AUC and stream-seconds against batch 8a single (D120 k1)\n")
    dl = [sum(t["v"][x] for t in trials) for x in TIMES]
    rows = [["Batch 10, live T"] + [f"{x:.0f} of {n}" for x in dl] + [f"{stx.mean(dl):.1f}"]]
    for name, dv in (("8a single as run (C)", sim["dC"]), ("8a single simulated T", sim["dT"])):
        rows.append([f"{name}, x {n}/{len(ref)}"] + [f"{x * scale:.1f}" for x in dv] + [f"{stx.mean(dv) * scale:.1f}"])
    table(["Arm"] + [f"D({x:g})" for x in TIMES] + ["AUC"], rows)
    simrows = {r["t"]["dir"]: r for r in sim["rows"]}
    a = [dict(task=t["task"], solved=t["auc"]) for t in trials]
    bC = [dict(task=r["task"], solved=r["aC"]) for r in simrows.values()]
    bT = [dict(task=r["task"], solved=r["aT"]) for r in simrows.values()]
    print(f"- AUC, live T - 8a C: {ci(gap_ci(a, bC))} per {n}; live T - 8a simulated T: {ci(gap_ci(a, bT))} per {n} "
          f"(paired bootstrap over the {len(tasks)} tasks, 4000 resamples, seed 0; different runs, descriptive).\n")
    s_live = sum(t["loop_end"] for t in trials)
    s_c = sum(r["t"]["end"] for r in sim["rows"]) * scale
    s_t = sum(r["f"]["s"] if r["f"] else r["t"]["end"] for r in sim["rows"]) * scale
    print(f"- Stream-seconds: live T {s_live:.0f} s; 8a single as run {s_c:.0f} s and simulated T {s_t:.0f} s "
          f"(x {n}/{len(ref)}); live T / 8a C = {s_live / s_c:.2f}.\n")
    by = {x: [t for t in trials if t["task"] == x] for x in tasks}
    table(["Task", "Solved", "Settle stops", "Ends (s)"],
          [[x, f"{sum(t['solved'] for t in ts_)} of {len(ts_)}", sum(1 for t in ts_ if t["stop"] == "settle"),
            ", ".join(f"{t['end']:.0f}" for t in ts_)] for x, ts_ in by.items()])


if __name__ == "__main__":
    main()
