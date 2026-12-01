#!/usr/bin/env python3
"""Batch 12 (spare-time run C1): H16 "Settle" on TUA-Bench, simulated from the per-turn state hash (measurement only).

    cd ~/work/TUA-Bench
    python3 subset/tools/settle_tua_report.py [<config>] [--D 120] [--k 1] [--times 600,1200,1800,2400] [--only <job>]
    (read only)

<config>: a name under jobs/qwen38-flash-next/ (default tua-settle-measure-time2400-rounds2), or <folder>/<name> for
another jobs folder (e.g. pilot/selftest-statehash). Jobs folder from $TUA_JOBS. Only finished job folders count
(one per round). The frozen entry is "Batch 12" in subset/results/analysis-plan.md.

Arm C = the trials as run (H7 shown, 2400 s, harbor v31 `state_hash_each_turn`). Each trial's
`agent/state-hash/index.json` lists the state-hash calls: turn 0 (the start, before the first model request), one per
turn, and the final one (`final: true`, after the loop ended, before the verifier). Times are wall-clock seconds from
the attempt's start (`wall_sec`). A call without a hash (timed out or failed) is an unknown state.
- Rule D k (frozen: D120 k1): the first per-turn call j whose hash is known, differs from the start hash, and is the
  same as at call e (the last change: a different hash, or an unknown state), with j - e >= k and
  wall(j) - wall(e) >= D. Settle time s = wall(j) + that call's seconds, only if s is before the trial's end (end - 1 s)
  and before the limit. A trial with no start hash never settles (listed).
- The hash is `hash` (the state without application internals, h5_snapshot.STATE_APP_PROFILE); `ihash` (with them)
  and `vhash` (tab URLs, window titles) give the secondary "known" columns.
- Known: every later call, the final call included, has the same hash as call j (and the final call exists). Then T's
  grade = the trial's final reward. Otherwise unknown: the state changed after j ("changed") or a later call has no
  hash or the final call is missing ("no hash"). TUA end states cannot be graded again later.
- Pass rules (frozen): 1. fired (settled) in at least 40 of 80; 2. known in at least 0.60 of the fired; 3. among
  trials with final reward 1 that fired, the fraction whose settle state equals the final state (= known), 0.85 or
  more; 4. unknown (fired and not known) at most 15 of 80. Thresholds scale with the trial count (n / 80).
- T: a fired and known trial ends at s with the final grade; not fired: as C. A fired unknown trial: as C (primary
  view; it is not credited with an earlier end) and, as the worst case, ends at s with grade 0.
- D(t) = solved (reward 1) and ended by t + 10 s; at the limit every trial counts by its grade. AUC = the mean over
  the times. T - C: paired bootstrap over the tasks (ablation_report.gap_ci, 4000 resamples, seed 0), counts per n.
- C's end = the agent loop's end on the wall clock (`state_hash.loop_end_wall_sec`; else the agent execution time).
  Stream-seconds: C = the sum of C's ends; T = s for every fired trial (known or not), else C's end.
- Partial credit: mean reward and the reward-weighted AUC (reward instead of solved), C and T (both views).
"""
import argparse
import glob
import json
import os
import statistics as stx
import subprocess
import sys
from datetime import datetime

ap = argparse.ArgumentParser()
ap.add_argument("config", nargs="?", default="tua-settle-measure-time2400-rounds2")
ap.add_argument("--D", type=float, default=120.0)
ap.add_argument("--k", type=int, default=1)
ap.add_argument("--times", default="600,1200,1800,2400")
ap.add_argument("--only", default="", help="comma-separated job folder names to use (default: every finished one)")
ARGS = ap.parse_args()
sys.argv = sys.argv[:1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ablation_report import gap_ci  # noqa: E402

JOBS = os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL_DIR, CFG = ARGS.config.split("/", 1) if "/" in ARGS.config else ("qwen38-flash-next", ARGS.config)
TIMES = [float(x) for x in ARGS.times.split(",")]
LIMIT, GRACE = TIMES[-1], 10.0
D, K = ARGS.D, ARGS.k
RULE = f"D{D:g} k{K}"
# Tasks graded on a page, tab or window left open (instruction text, frozen before batch 12): their graded state is
# not in the hash (tabs and windows are left out), so "known" there assumes the open page did not change either.
GUI_TASKS = {"029-natural-products-page", "030-womens-nike-jerseys", "034-turn-off-dark-mode", "038-zurich-rental-car",
             "039-manchester-forecast", "042-black-sale-coffee-makers", "044-etsy-saved-passwords",
             "045-united-bag-fee-page", "046-restore-tripadvisor-tab", "048-tamiflu-side-effects",
             "052-vignette-filter-window", "109-setup-outlook-account"}


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(f * (len(xs) - 1))))] if xs else None


def settle(t):
    """The settle point from the state-hash index, or None. Sets t['no_start'] when the start hash is missing."""
    calls = [x for x in t["index"] if not x.get("final")]
    if not calls or calls[0].get("turn") != 0 or "hash" not in calls[0]:
        t["no_start"] = True
        return None
    start = cur = calls[0]["hash"]
    e_i, e_t = 0, calls[0]["wall_sec"]
    for i, x in enumerate(calls[1:], 1):
        h = x.get("hash")
        if h is None or h != cur:
            cur, e_i, e_t = h, i, x["wall_sec"]
            continue
        if h == start or i - e_i < K or x["wall_sec"] - e_t < D:
            continue
        s = x["wall_sec"] + x.get("exec_sec", 0.0)
        if s >= min(t["end"] - 1.0, LIMIT):
            return None
        return {"j": i, "s": s, "hash": h, "ihash": x.get("ihash"), "vhash": x.get("vhash"), "turn": x["turn"],
                "change_turn": calls[e_i]["turn"], "change_sec": e_t}
    return None


def known(t, f):
    """'known', 'changed' or 'no hash' for the settle point f."""
    calls = [x for x in t["index"] if not x.get("final")]
    final = [x for x in t["index"] if x.get("final")]
    later = calls[f["j"] + 1:] + final[:1]
    if any(x.get("hash") not in (None, f["hash"]) for x in later):
        return "changed"
    if not final or any("hash" not in x for x in later):
        return "no hash"
    return "known"


def same_after(t, f, key):
    """The hash `key` (ihash: state and application internals; vhash: tab URLs and window titles) is the same at every
    later call, the final one included, as at the settle point."""
    calls = [x for x in t["index"] if not x.get("final")]
    final = [x for x in t["index"] if x.get("final")]
    return bool(final) and all(x.get(key) == f[key] for x in calls[f["j"] + 1:] + final[:1])


def load():
    trials = []
    for res in sorted(glob.glob(f"{JOBS}/{MODEL_DIR}/{CFG}/20*/result.json")):
        job_dir = os.path.dirname(res)
        if not jload(res).get("finished_at") or (ARGS.only and os.path.basename(job_dir) not in ARGS.only.split(",")):
            continue
        for p in sorted(glob.glob(f"{job_dir}/*__*/result.json")):
            r = jload(p)
            d = os.path.dirname(p)
            md = (r.get("agent_result") or {}).get("metadata") or {}
            sh = md.get("state_hash") or {}
            ae = r.get("agent_execution") or {}
            end = sh.get("loop_end_wall_sec")
            if end is None and ae.get("started_at") and ae.get("finished_at"):
                end = ts(ae["finished_at"]) - ts(ae["started_at"])
            t = dict(task=os.path.basename(d).rsplit("__", 1)[0], job=os.path.basename(job_dir), dir=d,
                     reward=float(((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0),
                     error=(r.get("exception_info") or {}).get("exception_type"), sh=sh,
                     started=r.get("started_at"), finished=r.get("finished_at"),
                     end=min(end, LIMIT) if end is not None else LIMIT, no_start=False)
            t["solved"] = t["reward"] >= 1
            ip = os.path.join(d, "agent", "state-hash", "index.json")
            t["index"] = jload(ip) if os.path.exists(ip) else []
            t["settle"] = settle(t)
            if t["settle"]:
                t["settle"]["known"] = known(t, t["settle"])
                kn_ = t["settle"]["known"] == "known"
                t["settle"]["incl"] = kn_ and same_after(t, t["settle"], "ihash")
                t["settle"]["strict"] = t["settle"]["incl"] and same_after(t, t["settle"], "vhash")
            trials.append(t)
    return trials


def dvals(end, value):
    return {x: (value if x >= LIMIT or end <= x + GRACE else 0.0) for x in TIMES}


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def ci(r, n):
    return "n/a" if r is None else f"{r[0]:+.1f} ({r[1]:+.1f} to {r[2]:+.1f}) per {n}"


def oom_events(trials):
    st = [ts(t["started"]) for t in trials if t["started"]]
    en = [ts(t["finished"]) for t in trials if t["finished"]]
    if not st or not en:
        return None, []
    since = datetime.fromtimestamp(min(st)).strftime("%Y-%m-%d %H:%M:%S")
    until = datetime.fromtimestamp(max(en)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        out = subprocess.run(["journalctl", "-k", "-o", "short-iso", "--since", since, "--until", until],
                             capture_output=True, text=True, timeout=120).stdout
    except Exception as e:
        return f"journalctl not available ({type(e).__name__})", []
    ev = []
    for ln in out.splitlines():
        if "invoked oom-killer" in ln:
            try:
                ev.append(datetime.fromisoformat(ln.split()[0]).timestamp())
            except ValueError:
                pass
    return f"{since} to {until}", ev


def main():
    trials = load()
    n = len(trials)
    if not n:
        print(f"# Batch 12 report\n\nNo finished trials under {JOBS}/{MODEL_DIR}/{CFG}.")
        return
    tasks = sorted({t["task"] for t in trials})
    jobs = sorted({t["job"] for t in trials})
    sc = n / 80
    for t in trials:
        f = t["settle"]
        kn = bool(f) and f["known"] == "known"
        # primary view: unknown as C; worst case: unknown ends at s with grade 0
        t["eT"], t["rT"] = (f["s"], t["reward"]) if kn else (t["end"], t["reward"])
        t["eW"], t["rW"] = (f["s"], t["reward"] if kn else 0.0) if f else (t["end"], t["reward"])
        sol = lambda r: 1.0 if r >= 1 else 0.0  # noqa: E731
        t["vC"], t["vT"], t["vW"] = (dvals(t["end"], sol(t["reward"])), dvals(t["eT"], sol(t["rT"])),
                                     dvals(t["eW"], sol(t["rW"])))
        t["pC"], t["pT"], t["pW"] = dvals(t["end"], t["reward"]), dvals(t["eT"], t["rT"]), dvals(t["eW"], t["rW"])
        for a in "CTW":
            t["auc" + a] = stx.mean(t["v" + a].values())
            t["pauc" + a] = stx.mean(t["p" + a].values())
        t["streamT"] = f["s"] if f else t["end"]

    def pseudo(key):
        return [dict(task=t["task"], solved=key(t)) for t in trials]

    fired = [t for t in trials if t["settle"]]
    kn = [t for t in fired if t["settle"]["known"] == "known"]
    unk = [t for t in fired if t["settle"]["known"] != "known"]
    fs = [t for t in fired if t["solved"]]
    fsk = [t for t in fs if t["settle"]["known"] == "known"]
    p1 = len(fired) >= 40 * sc
    p2 = bool(fired) and len(kn) >= 0.60 * len(fired)
    p3 = bool(fs) and len(fsk) >= 0.85 * len(fs)
    p4 = len(unk) <= 15 * sc
    sC, sT = sum(t["end"] for t in trials), sum(t["streamT"] for t in trials)
    auc = gap_ci(pseudo(lambda t: t["aucT"]), pseudo(lambda t: t["aucC"]))
    aucw = gap_ci(pseudo(lambda t: t["aucW"]), pseudo(lambda t: t["aucC"]))

    print(f"# Batch 12 report: H16 Settle on TUA-Bench, simulated from the state hash (rule {RULE}), measurement only\n")
    print(f"Config `{MODEL_DIR}/{CFG}`; rounds (finished job folders): {len(jobs)} ({', '.join(jobs)}); {n} trials on "
          f"{len(tasks)} tasks; trial errors {sum(1 for t in trials if t['error'])}; times "
          f"{', '.join(f'{x:g}' for x in TIMES)} s; thresholds scaled by {n} / 80.\n")
    errs = {}
    for t in trials:
        if t["error"]:
            errs[t["error"]] = errs.get(t["error"], 0) + 1
    if errs:
        print("- Trial errors by type (counted as failures, reward 0 if missing): "
              + ", ".join(f"{k} {v}" for k, v in sorted(errs.items())) + "\n")

    print("## 1. Frozen pass rules\n")
    table(["Rule", "Value", "Pass rule", "Pass"], [
        ["1. Fired (settled)", f"{len(fired)} of {n}", f"at least {40 * sc:g} of {n}", "yes" if p1 else "no"],
        ["2. Deliverable known, of fired", f"{len(kn)} of {len(fired)}" + (f" ({len(kn) / len(fired):.2f})"
                                                                           if fired else ""),
         "0.60 or more", "yes" if p2 else "no"],
        ["3. Settle state = final state, of fired with final reward 1", f"{len(fsk)} of {len(fs)}" + (
            f" ({len(fsk) / len(fs):.2f})" if fs else ""), "0.85 or more", "yes" if p3 else "no"],
        ["4. Unknown (fired, not known)", f"{len(unk)} of {n}", f"at most {15 * sc:g} of {n}", "yes" if p4 else "no"],
    ])
    failed = [name for name, p in (("1 (fired)", p1), ("2 (known)", p2), ("3 (settle state = final, solved)", p3),
                                   ("4 (unknowns)", p4)) if not p]
    verdict = "C2 (live TUA Settle) is worth running" if not failed else "C2 not supported; failed rule(s): " + \
        ", ".join(failed)
    print(f"**Decision: {verdict}.**\n")

    print("## 2. Delivered value (reported, no pass rule)\n")
    table(["Measure", "Value"], [
        ["Delivered AUC T - C, unknown as C (95% CI, paired bootstrap over tasks)", ci(auc, n)],
        ["Delivered AUC T - C, worst case: unknown = 0 at s", ci(aucw, n)],
        ["Stream-seconds T / C (T: s for every fired trial)",
         f"{sT:.0f} s / {sC:.0f} s = {sT / sC:.2f}" if sC else "-"],
        ["Solved at the end: C; T (unknown as C); T worst case",
         f"{sum(t['solved'] for t in trials)} of {n}; {sum(t['rT'] >= 1 for t in trials)} of {n}; "
         f"{sum(t['rW'] >= 1 for t in trials)} of {n}"],
        ["Mean reward (partial credit): C; T; T worst case",
         f"{stx.mean(t['reward'] for t in trials):.3f}; {stx.mean(t['rT'] for t in trials):.3f}; "
         f"{stx.mean(t['rW'] for t in trials):.3f}"],
    ])
    print("D(t): solved and ended by t + 10 s (x of n); reward-weighted: the sum of rewards of trials ended by t + 10 s.\n")
    rows = []
    for a, name in (("C", "C (as run)"), ("T", "T (unknown as C)"), ("W", "T (worst case)")):
        rows.append([name] + [f"{sum(t['v' + a][x] for t in trials):.0f}" for x in TIMES]
                    + [f"{sum(t['auc' + a] for t in trials):.1f}"]
                    + [f"{sum(t['p' + a][x] for t in trials):.1f}" for x in TIMES]
                    + [f"{sum(t['pauc' + a] for t in trials):.1f}"])
    table(["Arm"] + [f"D({x:g})" for x in TIMES] + ["AUC"] + [f"R({x:g})" for x in TIMES] + ["reward AUC"], rows)

    print("## 3. Secondary\n")
    gui = [t for t in trials if t["task"] in GUI_TASKS]
    rows = []
    for name, ts_ in (("all", trials), ("graded on files or settings", [t for t in trials if t not in gui]),
                      ("graded on an open page or window (GUI_TASKS)", gui)):
        fi = [t for t in ts_ if t["settle"]]
        k_ = [t for t in fi if t["settle"]["known"] == "known"]
        f_s = [t for t in fi if t["solved"]]
        rows.append([name, len(ts_), sum(t["solved"] for t in ts_), len(fi), len(k_),
                     f"{sum(1 for t in f_s if t['settle']['known'] == 'known')} of {len(f_s)}",
                     sum(1 for t in k_ if t["settle"]["incl"]), sum(1 for t in k_ if t["settle"]["strict"]),
                     sum(1 for t in ts_ if not t["no_start"] and len({x["hash"] for x in t["index"] if "hash" in x}) == 1)])
    table(["Tasks", "Trials", "Solved", "Fired", "Known", "Known, of fired solved", "Known, app internals too",
           "Known, app internals, tabs and windows too", "Hash never changed"], rows)
    print(f"- Unknown by cause: changed after the settle point {sum(1 for t in unk if t['settle']['known'] == 'changed')}"
          f", a later call without a hash or no final call {sum(1 for t in unk if t['settle']['known'] == 'no hash')}; "
          f"unknown with final reward 1 (possible losses) {sum(1 for t in unk if t['solved'])}.")
    print(f"- No start hash (cannot settle): {sum(1 for t in trials if t['no_start'])} of {n}.")
    st = [t["settle"]["s"] for t in fired]
    if st:
        print(f"- Settle times s: median {q(st, .5):.0f} s, P10 {q(st, .1):.0f} s, P90 {q(st, .9):.0f} s; time saved "
              f"(C's end - s) median {q([t['end'] - t['settle']['s'] for t in fired], .5):.0f} s.")
    calls = [x for t in trials for x in t["index"]]
    per = [sum(x.get("exec_sec", 0) for x in t["index"]) for t in trials]
    print(f"- State-hash calls: {len(calls)}, timeouts {sum(1 for x in calls if x.get('timeout'))}, errors "
          f"{sum(1 for x in calls if x.get('error'))}; seconds per trial median {q(per, .5):.1f}, max "
          f"{max(per):.1f}; per call max {max((x.get('exec_sec', 0) for x in calls), default=0):.1f} s; content "
          f"written {sum(t['sh'].get('bytes_written', 0) or 0 for t in trials) / 1e6:.1f} MB.")
    by_task = {x: [t for t in trials if t["task"] == x] for x in tasks}
    print(f"- Mixed tasks (solved in some rounds, not all): "
          f"{sum(1 for ts_ in by_task.values() if 0 < sum(t['solved'] for t in ts_) < len(ts_))} of {len(tasks)}.")
    win, ev = oom_events(trials)
    if win is None:
        print("- Out-of-memory stalls: no trial times.\n")
    elif not ev:
        print(f"- Out-of-memory stalls, window {win}: no `invoked oom-killer` line in the kernel log.\n")
    else:
        hit = [t for t in trials if t["started"] and t["finished"]
               and any(ts(t["started"]) <= e <= ts(t["finished"]) for e in ev)]
        print(f"- Out-of-memory stalls, window {win}: {len(ev)} `invoked oom-killer` lines; trials running then "
              f"(flagged, kept): {len(hit)} of {n}.\n")

    print("## 4. Per trial\n")
    rows = []
    for t in sorted(trials, key=lambda t: (t["task"], t["job"])):
        f = t["settle"]
        rows.append([t["task"], t["job"][-8:], f"{t['reward']:.2f}", f"{t['end']:.0f}", len(t["index"]),
                     len({x.get('hash') for x in t['index'] if x.get('hash')}),
                     f"{f['s']:.0f} (turn {f['turn']})" if f else "-", f["known"] if f else "-",
                     t["error"] or ""])
    table(["Task", "Job", "Reward", "C end s", "Calls", "Distinct hashes", "Settle s", "Deliverable", "Error"], rows)


if __name__ == "__main__":
    main()
