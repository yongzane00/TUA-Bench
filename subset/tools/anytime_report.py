#!/usr/bin/env python3
"""Report of batch 8 (spare-time Design 2: snapshots and H15 contract) by its frozen entries in analysis-plan.md.

    python3 subset/tools/anytime_report.py [8a|8b] [jobs dir]      (default 8a; jobs from $TUA_JOBS)

Read only. Merges every finished job folder of each arm (one per round) and the snapshot grades of
subset/tools/grade_snapshots.py (`jobs/pilot/snapgrade-<arm>-<job>-t<t>/`).

V(t), t in 300, 600, 900, 1200 s: a trial counts 1 at t if it ended by t + 10 s with reward 1, or was still running
at t + 10 s and its snapshot at t was graded 1. At t = 1200 s (the limit) every trial counts by its final reward. An
empty snapshot counts 0; a running trial with no snapshot or no grade counts 0 and is listed. AUC = the mean of V over
the 4 points. Comparisons: paired bootstrap over the 20 tasks of ablation_report.gap_ci (4000 resamples, seed 0).

Sections: V(t) and AUC per arm (with batch 7 single600 = 41 at 600 s as the reference); comparisons and the frozen
decision; declaration-only profile (ended by a confirmed done by t + 10 s with reward 1); regressions (snapshot at t
graded 1, final reward below 1); wrong dones; delivery lateness; snapshot mechanics (calls, lateness, duration, empty,
apply failures, missing); for 8b the extension / target notices and the time from the notice to the done.
"""
import glob
import json
import os
import statistics as stx
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ablation_report import gap_ci  # noqa: E402  (paired bootstrap over tasks, 4000 resamples, seed 0)

BATCH = sys.argv[1] if len(sys.argv) > 1 else "8a"
JOBS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get(
    "TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL = "qwen38-flash-next"
ARMS = {"single": "swe-dev-single-snap-time1200-rounds3", "hidden": "swe-dev-hidden-snap-time1200-rounds3",
        "extend": "swe-dev-contract600-extend-time1200-rounds3", "target": "swe-dev-contract600-target-time1200-rounds3"}
USE = ["single", "hidden"] + (["extend", "target"] if BATCH == "8b" else [])
REF7 = ("single600 (batch 7)", "swe-dev-single-time600-rounds3")
TIMES = [300, 600, 900, 1200]
GRACE = 10.0
LIMIT = 1200


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(f * (len(xs) - 1))))] if xs else None


def f1(x):
    return "-" if x is None else f"{x:.1f}"


def fmt_ci(r):
    return "n/a" if r is None else f"{r[0]:+.1f} ({r[1]:+.1f} to {r[2]:+.1f})"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def grades(cfg, job):
    """{(t, task): (reward, apply ok)} from the newest finished grading job of each snapshot time."""
    out = {}
    for folder in glob.glob(f"{JOBS}/pilot/snapgrade-{cfg}-{job}-t*"):
        t = float(folder.rsplit("-t", 1)[1])
        for res in sorted(glob.glob(f"{folder}/20*/*__*/result.json")):
            r = jload(res)
            task = os.path.basename(os.path.dirname(res)).rsplit("__", 1)[0]
            ad = ((r.get("agent_result") or {}).get("metadata") or {}).get("apply_diff") or {}
            reward = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0
            out[(t, task)] = (reward, ad.get("ok"))
    return out


def load(cfg):
    trials = []
    for res in sorted(glob.glob(f"{JOBS}/{MODEL}/{cfg}/20*/result.json")):
        if not jload(res).get("finished_at"):
            continue
        job_dir = os.path.dirname(res)
        job = os.path.basename(job_dir)
        g = grades(cfg, job)
        for p in sorted(glob.glob(f"{job_dir}/*__*/result.json")):
            r = jload(p)
            d = os.path.dirname(p)
            md = (r.get("agent_result") or {}).get("metadata") or {}
            b, c = md.get("budget") or {}, md.get("contract") or {}
            t = dict(task=os.path.basename(d).rsplit("__", 1)[0], job=job, dir=d,
                     reward=((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0,
                     error=(r.get("exception_info") or {}).get("exception_type"), end=b.get("elapsed_sec"),
                     stop=b.get("stop"), contract=c, snaps={s["at_sec"]: s for s in c.get("snapshots") or []})
            t["solved"] = t["reward"] >= 1
            t["done"] = t["stop"] is None and not t["error"]
            t["end"] = t["end"] if t["end"] is not None else float(LIMIT)  # an errored trial: counted at the limit
            t["snap"] = {}  # t -> "1", "0", "empty", "missing", "apply-failed"
            for at in TIMES[:-1]:
                if t["end"] <= at + GRACE:
                    continue
                diff = os.path.join(d, "agent", f"snapshot-{at:g}.diff")
                if not os.path.exists(diff):
                    t["snap"][at] = "missing"
                elif not open(diff, "rb").read().strip():
                    t["snap"][at] = "empty"
                elif (float(at), t["task"]) not in g:
                    t["snap"][at] = "missing"
                else:
                    reward, ok = g[(float(at), t["task"])]
                    t["snap"][at] = "apply-failed" if ok is False else ("1" if reward >= 1 else "0")
            t["v"] = {at: v_at(t, at) for at in TIMES}
            t["auc"] = stx.mean(t["v"].values())
            trials.append(t)
    return trials


def v_at(t, at):
    if at >= LIMIT or t["end"] <= at + GRACE:
        return 1.0 if t["solved"] else 0.0
    return 1.0 if t["snap"].get(at) == "1" else 0.0


def pseudo(trials, key):
    return [dict(task=t["task"], solved=key(t)) for t in trials]


def diff_ci(a, b, key):
    return gap_ci(pseudo(a, key), pseudo(b, key))


def main():
    arms = {k: load(ARMS[k]) for k in USE}
    ref = load(REF7[1])
    print(f"# Batch {BATCH} report (anytime value)\n")
    print("Rounds: " + ", ".join(f"{k} {len({t['job'] for t in ts})} ({len(ts)} trials)" for k, ts in arms.items()))
    print()

    print("## 1. V(t): solved by t, counting graded snapshots of running trials (x of n)\n")
    rows = [[k, len(ts)] + [f"{sum(t['v'][x] for t in ts):.0f}" for x in TIMES] +
            [f"{sum(t['auc'] for t in ts):.1f}"] for k, ts in arms.items()]
    rows.append([REF7[0], len(ref), "-", sum(t["solved"] for t in ref), "-", "-", "-"])
    table(["Arm", "Trials"] + [f"V({x})" for x in TIMES] + ["AUC"], rows)

    print("## 2. Comparisons (difference of x of 60, 95% CI)\n")
    s = arms["single"]
    comps = [("AUC hidden - single", arms["hidden"], s, lambda t: t["auc"])]
    comps += [(f"V({x}) hidden - single", arms["hidden"], s, lambda t, x=x: t["v"][x]) for x in TIMES]
    if BATCH == "8b":
        for k in ("extend", "target"):
            comps.append((f"AUC {k} - single", arms[k], s, lambda t: t["auc"]))
            comps += [(f"V({x}) {k} - single", arms[k], s, lambda t, x=x: t["v"][x]) for x in (600, 1200)]
        comps.append(("AUC extend - target", arms["extend"], arms["target"], lambda t: t["auc"]))
        comps.append(("AUC extend - hidden", arms["extend"], arms["hidden"], lambda t: t["auc"]))
    res = {}
    rows = []
    for name, a, b, key in comps:
        res[name] = diff_ci(a, b, key)
        rows.append([name, fmt_ci(res[name])])
    table(["Comparison", "Difference (95% CI)"], rows)

    print("## 3. Frozen decision\n")
    v600 = sum(t["v"][600] for t in s)
    gap_auc = res["AUC hidden - single"][0] if res["AUC hidden - single"] else None
    if BATCH == "8a":
        verdict = ("pacing real: run 8b" if v600 <= 35 else
                   "no pacing: skip 8b (lead: snapshots as interruptibility, deliver then improve)" if v600 >= 38 else
                   "between 36 and 37: run 8b anyway")
        print(f"- single-snap graded V(600) = {v600:.0f} of {len(s)} (reference: batch 7 single600 41 of 60): {verdict}")
        if gap_auc is not None:
            print(f"- hidden AUC - single AUC = {gap_auc:+.1f}: "
                  + ("3 or more, so 8b also compares arm A with hidden" if gap_auc >= 3 else "below 3"))
    else:
        p, v12 = res["AUC extend - single"], res["V(1200) extend - single"]
        b_auc = res["AUC target - single"]
        ladder = p and p[1] > 0 and v12[0] >= -3
        announced = b_auc and b_auc[1] > 0 and res["V(1200) target - single"][0] >= -3
        print(f"- primary AUC(A) - AUC(single) = {fmt_ci(p)}; V(1200) difference {fmt_ci(v12)}")
        print(f"- ladder works: {'yes' if ladder else 'no'}; announced form works: {'yes' if announced else 'no'}")
        if ladder:
            print(f"- pacing follows the limit: {'yes' if b_auc[0] <= 1 else 'no'} (AUC(B) - AUC(single) "
                  f"{b_auc[0]:+.1f}, needs +1 or below)")
        print(f"- kill: {'yes' if p and (p[0] <= 0 or v12[0] <= -6) else 'no'} (primary point 0 or below, or V(1200) "
              f"difference -6 or below)")
    print()

    print("## 4. Declaration-only profile (ended by a confirmed done by t + 10 s with reward 1)\n")
    rows = [[k] + [sum(1 for t in ts if t["done"] and t["solved"] and t["end"] <= x + GRACE) for x in TIMES]
            for k, ts in arms.items()]
    rows.append([REF7[0]] + [sum(1 for t in ref if t["done"] and t["solved"] and t["end"] <= x + GRACE)
                             for x in TIMES])
    table(["Arm"] + [f"by {x} s" for x in TIMES], rows)

    print("## 5. Snapshots: graded outcome of trials still running, regressions\n")
    rows = []
    for k, ts in arms.items():
        for x in TIMES[:-1]:
            st = [t["snap"][x] for t in ts if x in t["snap"]]
            reg = sum(1 for t in ts if t["snap"].get(x) == "1" and not t["solved"])
            rows.append([k, x, len(st), st.count("1"), st.count("0"), st.count("empty"), st.count("apply-failed"),
                         st.count("missing"), reg])
    table(["Arm", "t", "Running", "Graded 1", "Graded 0", "Empty", "Apply failed", "Missing", "Regressions (1, final < 1)"],
          rows)

    print("## 6. Mechanics: snapshot calls, dones, lateness\n")
    rows = []
    for k, ts in arms.items():
        snaps = [sn for t in ts for sn in t["snaps"].values()]
        late = [sn["late_sec"] for sn in snaps]
        dur = [sn["exec_sec"] for sn in snaps if not sn.get("cancelled")]
        errs = sum(1 for sn in snaps if sn.get("error"))
        cut = [t["end"] - LIMIT for t in ts if t["stop"] == "time"]
        wrong = sum(1 for t in ts if t["done"] and not t["solved"])
        rows.append([k, len(snaps), errs, sum(1 for sn in snaps if sn.get("cancelled")),
                     f"{f1(q(late, .5))} / {f1(q(late, .95))} / {f1(max(late, default=None))}",
                     f"{f1(q(dur, .5))} / {f1(q(dur, .95))} / {f1(max(dur, default=None))}",
                     f"{wrong} of {sum(t['done'] for t in ts)}", len(cut),
                     f"{f1(q(cut, .5))} / {f1(q(cut, .95))} / {f1(max(cut, default=None))}",
                     sum(1 for t in ts if t["error"])])
    table(["Arm", "Snapshot calls", "Errors", "Cancelled", "Lateness s, median / P95 / max",
           "Call s, median / P95 / max", "Wrong dones", "Reached limit", "Delivery lateness s, median / P95 / max",
           "Trial errors"], rows)

    if BATCH == "8b":
        print("## 7. Notices (H15)\n")
        rows = []
        for k in ("extend", "target"):
            ts = arms[k]
            sent = [t for t in ts if t["contract"].get("notice_at_sec") is not None]
            seen = [t for t in sent if t["contract"].get("notice_seen")]
            after = [t["end"] - t["contract"]["notice_at_sec"] for t in seen if t["done"]]
            rows.append([k, len(sent), len(seen), f"{len(after)} ({sum(t['solved'] for t in seen if t['done'])} solved)",
                         f"{f1(q(after, .25))} / {f1(q(after, .5))} / {f1(q(after, .75))}",
                         sum(1 for t in seen if t["stop"] == "time")])
        table(["Arm", "Notices sent", "Seen (a reply followed)", "Then done", "Notice to done s, P25 / P50 / P75",
               "Then reached the limit"], rows)


if __name__ == "__main__":
    main()
