"""Read-only sizing of 'spare time after done' and oracle upper bounds on the finished 900 s Django runs.

Usage: python -I spare_time_oracle.py <jobs root> <arm folder> [<arm folder> ...]
Reads result.json (and trajectory.json for the first mark_task_complete) of every trial.
"""
import json
import pathlib
import sys
from datetime import datetime

import os
BUDGET = float(os.environ.get("BUDGET", "900"))
CUT_AT = BUDGET - 5.0  # a trial whose agent ran at least this long counts as cut by the deadline


def parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def first_done(trial):
    tj = trial / "agent" / "trajectory.json"
    if not tj.exists():
        return None
    try:
        t = json.loads(tj.read_text(encoding="utf-8"))
    except Exception:
        return None
    steps = t.get("steps", [])
    t0 = None
    for s in steps:
        ts = s.get("timestamp")
        if ts and t0 is None:
            t0 = parse(ts)
        for c in s.get("tool_calls") or []:
            if c.get("function_name") == "mark_task_complete" and ts and t0:
                return (parse(ts) - t0).total_seconds()
    return None


def load(root, arm):
    rows = []
    for job in sorted((root / arm).glob("20*")):
        for trial in sorted(job.iterdir()):
            rj = trial / "result.json"
            if not rj.exists():
                continue
            r = json.loads(rj.read_text(encoding="utf-8"))
            task = r["task_name"].split("/")[-1]
            ae = r.get("agent_execution") or {}
            if not ae.get("started_at") or not ae.get("finished_at"):
                rows.append(dict(task=task, reward=0.0, dur=None, cut=False, error=True, done=None))
                continue
            dur = (parse(ae["finished_at"]) - parse(ae["started_at"])).total_seconds()
            vr = (r.get("verifier_result") or {}).get("rewards") or {}
            reward = float(vr.get("reward") or 0.0)
            md = (r.get("agent_result") or {}).get("metadata") or {}
            stop = (md.get("budget") or {}).get("stop")
            cut = bool(stop) or dur >= CUT_AT
            rows.append(dict(task=task, reward=reward, dur=dur, cut=cut, error=False, done=first_done(trial)))
    return rows


def summarize(name, rows):
    n = len(rows)
    solved = sum(r["reward"] == 1 for r in rows)
    cut = [r for r in rows if r["cut"]]
    own = [r for r in rows if not r["cut"] and not r["error"]]
    own_solved = [r for r in own if r["reward"] == 1]
    own_wrong = [r for r in own if r["reward"] < 1]
    print(f"\n== {name}: {n} trials, solved {solved}, cut {len(cut)} (solved {sum(r['reward']==1 for r in cut)}), "
          f"finished on own {len(own)} (solved {len(own_solved)}, wrong {len(own_wrong)}), errors {sum(r['error'] for r in rows)}")

    def q(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None

    for lab, grp in (("finished+solved", own_solved), ("finished+wrong", own_wrong)):
        d = [r["dur"] for r in grp]
        if d:
            print(f"  {lab}: end time median {q(d,.5):.0f} s, P25 {q(d,.25):.0f}, P75 {q(d,.75):.0f}; "
                  f"spare (900-end) median {900-q(d,.5):.0f} s; ended by 300 s: {sum(x<=300 for x in d)}, by 450 s: {sum(x<=450 for x in d)}, by 600 s: {sum(x<=600 for x in d)}")
    # per task
    tasks = sorted({r["task"] for r in rows})
    by = {t: [r for r in rows if r["task"] == t] for t in tasks}
    rates = {t: sum(r["reward"] == 1 for r in by[t]) / len(by[t]) for t in tasks}
    print(f"  tasks {len(tasks)}: always solved {sum(v==1 for v in rates.values())}, never {sum(v==0 for v in rates.values())}, "
          f"mixed {sum(0<v<1 for v in rates.values())}")

    # Oracle bounds (leave-one-out within task).
    # A: restart after a wrong 'done' with an oracle detector: second fresh attempt gets 900 - d; it counts if it
    #    finishes on its own with reward 1 within that time (estimated from the task's other trials).
    # B: two independent attempts within 900 s with oracle selection: first runs to its own end d (or cut);
    #    if cut or wrong -> second attempt gets 900 - d (0 if cut).  Same as A plus nothing for cut.
    # C: fixed split 450/450 with oracle selection: P(solve within 450) for two independent tries.
    # D: pass@2 at 900 s each (two full budgets, oracle selection) = the unlimited-time reference.
    gainA = 0.0
    gainA_n = 0
    for t in tasks:
        trs = by[t]
        for i, r in enumerate(trs):
            if r["cut"] or r["error"] or r["reward"] == 1:
                continue
            left = BUDGET - r["dur"]
            others = [o for j, o in enumerate(trs) if j != i and not o["error"]]
            if not others:
                continue
            p = sum(1 for o in others if o["reward"] == 1 and not o["cut"] and o["dur"] <= left) / len(others)
            gainA += p
            gainA_n += 1
    print(f"  Oracle A (restart only after a wrong done, oracle detector): wrong dones {gainA_n}, expected extra solved {gainA:.1f} of {n}")

    # C and D
    def p_within(trs, limit):
        return sum(1 for o in trs if o["reward"] == 1 and not o["cut"] and o["dur"] <= limit) / len(trs)

    expC = 0.0
    expD = 0.0
    expD3 = 0.0
    exp1 = 0.0
    for t in tasks:
        trs = [r for r in by[t] if not r["error"]]
        if not trs:
            continue
        p450 = p_within(trs, BUDGET / 2)
        p900 = sum(1 for o in trs if o["reward"] == 1) / len(trs)
        expC += (1 - (1 - p450) ** 2) * len(by[t])
        expD += (1 - (1 - p900) ** 2) * len(by[t])
        expD3 += (1 - (1 - p900) ** 3) * len(by[t])
        exp1 += p900 * len(by[t])
    print(f"  pass@1 (observed) {solved} of {n}; oracle C (two half-budget tries) {expC:.1f}; "
          f"oracle D (pass@2, two full budgets) {expD:.1f}; pass@3 {expD3:.1f}")
    # wrong dones by time of the done
    wd = sorted(r["dur"] for r in own_wrong)
    if wd:
        print(f"  wrong dones at: {[int(x) for x in wd]}")
    # E: sequential with oracle selection, first attempt to its own end, second gets what is left (includes right dones:
    #    no second needed). = solved + gainA  (cut trials get nothing)
    print(f"  Oracle E (= observed + A): {solved + gainA:.1f} of {n}")


root = pathlib.Path(sys.argv[1])
for arm in sys.argv[2:]:
    rows = []
    for a in arm.split("+"):
        rows += load(root, a)
    summarize(arm, rows)
