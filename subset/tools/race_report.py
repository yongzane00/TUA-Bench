#!/usr/bin/env python3
"""Report of batch 7 (race pilot, H14) by its frozen entry in subset/results/analysis-plan.md, plus the diagnosis.

    python3 subset/tools/race_report.py [jobs dir]      (default: $TUA_JOBS or the C-drive jobs folder)

Read only. Merges every job folder of the five arms (one per round). Sections:
  1  solved x of 60 per arm; race minus single at 600 s (primary), at 900 s, race 600 minus single 1200, with the paired
     bootstrap over the 20 tasks of ablation_report.gap_ci (4000 resamples, seed 0); the frozen decision
  2  frozen secondary metrics: how races were decided, wrong first finishers (race won by a "done" with reward below 1)
     vs the single arms' wrong dones (trial ended by a confirmed "done" with reward below 1), trial end time, stream-
     seconds per solved (race: both attempts' run times added), delivery and work lateness of trials that reached the
     deadline, stops that left a process, worktree import-check failures, races won by attempt 2 and solved
  3  diagnosis: end-time distributions (single 600 vs 900, and the 900 s arm re-cut at 600 s); speed of each attempt
     (reply seconds and tok/s from the meter lines, turns, seconds per turn, time not spent in replies); agreement of
     the two attempts' changes (L1 signature of diff_agreement.py: normalised +/- lines per non-test file) and the
     loser's outcome inferred from an identical graded change of the same task in batch 7; "first done wins" simulated
     on pairs of real single-arm trials (independent attempts, no shared CPU); right vs wrong done times; per task
  4  delivery time of solved trials; solved by time t (solved and ended by t)
"""
import glob
import json
import os
import re
import statistics as stx
import sys
from collections import Counter, defaultdict
from itertools import permutations

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ablation_report import gap_ci  # noqa: E402  (paired bootstrap over tasks, 4000 resamples, seed 0)

JOBS = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
    "TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL = "qwen38-flash-next"
ARMS = [("race600", "swe-dev-race2-time600-rounds3"), ("single600", "swe-dev-single-time600-rounds3"),
        ("single1200", "swe-dev-single-time1200-rounds3"), ("race900", "swe-dev-race2-time900-rounds3"),
        ("single900", "swe-dev-single-time900-rounds3")]
METER = re.compile(r"last reply ([\d.]+) s at ([\d.]+) tok/s")
TIMES = [120, 240, 360, 480, 600, 720, 840, 900, 1200]


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def signature(diff):
    """L1 of diff_agreement.py: per non-test file, the sets of normalised added and removed lines."""
    files, cur = {}, None
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            m = re.search(r" b/(\S+)$", line)
            cur = m.group(1) if m else None
            if cur and ("/tests/" in cur or cur.startswith("tests/")):
                cur = None
            if cur:
                files[cur] = {"+": set(), "-": set()}
            continue
        if cur is None or line.startswith(("+++", "---", "@@", "index ")):
            continue
        if line[:1] in "+-":
            s = re.sub(r"\s+", " ", line[1:]).strip()
            if s and not s.startswith("#"):
                files[cur][line[0]].add(s)
    return frozenset((f, frozenset(v["+"]), frozenset(v["-"])) for f, v in files.items() if v["+"] or v["-"])


def read(p):
    return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""


def traj_stats(path):
    """Turns, reply seconds and tok/s from the meter lines, completion tokens."""
    if not os.path.exists(path):
        return dict(turns=0, reply=[], toks=[], out_tokens=0)
    steps = jload(path)["steps"]
    agent = [s for s in steps if s.get("source") == "agent"]
    reply, toks = [], []
    for s in agent:
        m = METER.search(str(s.get("observation") or ""))
        if m:
            reply.append(float(m.group(1)))
            toks.append(float(m.group(2)))
    return dict(turns=len(agent), reply=reply, toks=toks,
                out_tokens=sum((s.get("metrics") or {}).get("completion_tokens") or 0 for s in agent))


def load(cfg):
    out = []
    for p in sorted(glob.glob(f"{JOBS}/{MODEL}/{cfg}/20*/*__*/result.json")):
        d = os.path.dirname(p)
        r = jload(p)
        md = (r.get("agent_result") or {}).get("metadata") or {}
        b = md.get("budget") or {}
        race = md.get("race")
        t = dict(task=os.path.basename(d).rsplit("__", 1)[0], job=os.path.basename(os.path.dirname(d)), dir=d,
                 reward=((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0,
                 error=(r.get("exception_info") or {}).get("exception_type"), budget=b, race=race,
                 tb=b.get("time_budget_sec"), end=b.get("elapsed_sec"), stop=b.get("stop"),
                 final_sig=signature(read(os.path.join(d, "agent", "final.diff"))))
        t["solved"] = t["reward"] >= 1
        if race:
            t["attempts"] = []
            for a in race["attempts"]:
                k = a["attempt"]
                st = traj_stats(os.path.join(d, "agent", f"attempt-{k}", "trajectory.json"))
                st.update(k=k, outcome=a["outcome"], done=a["done_sec"], run=(a["end_sec"] or 0) - (a["start_sec"] or 0),
                          sig=signature(read(os.path.join(d, "agent", f"attempt-{k}", "race.diff"))))
                t["attempts"].append(st)
            t["stream_sec"] = sum(a["run"] for a in t["attempts"])
            t["done_end"] = race["reason"] == "first_done"
        else:
            st = traj_stats(os.path.join(d, "agent", "trajectory.json"))
            st.update(k=1, outcome="done" if t["stop"] is None else "cut", done=t["end"] if t["stop"] is None else None,
                      run=t["end"], sig=t["final_sig"])
            t["attempts"] = [st]
            t["stream_sec"] = t["end"]
            t["done_end"] = t["stop"] is None and not t["error"]
        out.append(t)
    return out


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(f * (len(xs) - 1))))] if xs else None


def f1(x):
    return "-" if x is None else f"{x:.1f}"


def fmt_ci(r):
    return "n/a" if r is None else f"{r[0]:+.0f} ({r[1]:+.0f} to {r[2]:+.0f})"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def sim_first_done(ts, budget, recut=False):
    """'First done wins', K = 2, on ordered pairs of real trials of one task (attempt 1 = first of the pair).
    A trial counts as a done at its end time if it ended by a confirmed done by the budget; with no done in the
    pair, attempt 1's delivered change (its reward) counts, or 0 with recut (the offline re-cut: the change at the
    cut is unknown). Returns expected solved per len(ts) trials."""
    by = defaultdict(list)
    for t in ts:
        by[t["task"]].append(t)
    tot = n = 0
    for task, xs in by.items():
        for a, b in permutations(xs, 2):
            da = a["end"] if a["done_end"] and a["end"] <= budget else None
            db = b["end"] if b["done_end"] and b["end"] <= budget else None
            if da is None and db is None:
                tot += 0 if recut else a["solved"]
            elif db is None or (da is not None and da <= db):
                tot += a["solved"]
            else:
                tot += b["solved"]
            n += 1
    return tot / n * len(ts) if n else None


def main():
    data = {label: load(cfg) for label, cfg in ARMS}
    n_tasks = len({t["task"] for ts in data.values() for t in ts})

    print("## 1. Solved and the frozen comparisons\n")
    table(["Arm", "Trials", "Errors", "Solved", "Mean reward"],
          [(lb, len(ts), sum(bool(t["error"]) for t in ts), f"{sum(t['solved'] for t in ts)} of {len(ts)}",
            f"{stx.mean(t['reward'] for t in ts):.3f}") for lb, ts in data.items()])
    comps = [("race600 - single600 (primary)", "race600", "single600"),
             ("race900 - single900", "race900", "single900"),
             ("race600 - single1200 (same stream-seconds)", "race600", "single1200"),
             ("race900 - single1200", "race900", "single1200"),
             ("single900 - single600", "single900", "single600"),
             ("single1200 - single600", "single1200", "single600")]
    res = {}
    rows = []
    for name, a, b in comps:
        r = gap_ci(data[a], data[b])
        res[(a, b)] = r
        rows.append((name, fmt_ci(r), r[3]))
    table(["Comparison", "Solved difference of 60 (95% CI)", "Tasks"], rows)

    lat = {}
    for lb in ("race600", "race900"):
        xs = [t["end"] - t["tb"] for t in data[lb] if t["stop"] == "time"]
        lat[lb] = q(xs, .95)
    p, lo = res[("race600", "single600")][0], res[("race600", "single600")][1]
    p9 = res[("race900", "single900")][0]
    lat_ok = all(v is not None and v <= 5 for v in lat.values())
    if p >= 3 and lo > -3 and lat_ok:
        verdict = "go to batch 8"
    elif p <= 0 and p9 <= 0:
        verdict = "kill"
    else:
        verdict = "uncertain"
    print(f"Decision rule: primary point {p:+.0f} (needs >= +3), lower bound {lo:+.0f} (needs > -3), race P95 "
          f"delivery lateness {', '.join(f'{k} {f1(v)} s' for k, v in lat.items())} (needs <= 5 s); kill needs the "
          f"point <= 0 at both budgets (600 s {p:+.0f}, 900 s {p9:+.0f}). Verdict: **{verdict}**.\n")

    print("## 2. Frozen secondary metrics\n")
    rows = []
    for lb in ("race600", "race900"):
        ts = data[lb]
        c = Counter((t["race"]["reason"], t["race"]["winner"]) for t in ts)
        by = lambda k: [t for t in ts if t["race"]["winner"] == k]
        dl = [t for t in ts if t["race"]["reason"] != "first_done"]
        rows.append((lb, f"{len(by(1))} ({sum(t['solved'] for t in by(1))} solved)",
                     f"{len(by(2))} ({sum(t['solved'] for t in by(2))} solved)",
                     f"{len(dl)} ({sum(t['solved'] for t in dl)} solved)"))
    table(["Race arm", "Won by attempt 1's done", "Won by attempt 2's done", "Deadline, attempt 1 delivered"], rows)

    rows = []
    for lb, ts in data.items():
        dones = [t for t in ts if t["done_end"]]
        wrong = [t for t in dones if not t["solved"]]
        ends = [t["end"] for t in ts]
        solved = sum(t["solved"] for t in ts)
        cut = [t for t in ts if t["stop"] == "time"]
        dlat = [t["end"] - t["tb"] for t in cut]
        wlat = [t["budget"]["stopped_at_sec"] - t["tb"] for t in cut if t["budget"].get("stopped_at_sec") is not None]
        left = [t for t in cut if (t["budget"].get("stop_interrupt") or {}).get("stopped") is False]
        left += [t for t in ts if t["race"] and (t["race"].get("kill") or {}).get("left")]
        rows.append((lb, f"{len(wrong)} of {len(dones)}", f"{stx.median(ends):.0f}",
                     f"{sum(t['stream_sec'] for t in ts) / solved:.0f}" if solved else "-",
                     f"{len(cut)}", f"{f1(stx.median(dlat)) if dlat else '-'} / {f1(q(dlat, .95))} / {f1(max(dlat) if dlat else None)}",
                     f"{f1(stx.median(wlat)) if wlat else '-'} / {f1(q(wlat, .95))} / {f1(max(wlat) if wlat else None)}",
                     f"{len(left)} of {len(ts)}"))
    table(["Arm", "Wrong dones (ended by a done, reward < 1)", "Trial end, median s", "Stream-seconds per solved",
           "Reached deadline", "Delivery lateness s, median / P95 / max", "Work lateness s, median / P95 / max",
           "Stops leaving a process"], rows)

    for lb in ("race600", "race900"):
        ts = data[lb]
        chk = [t for t in ts if not all(c.get("ok") for c in ((t["race"].get("setup") or {}).get("checks") or {}).values())
               or not (t["race"].get("setup") or {}).get("checks")]
        kill = [t["race"]["kill"]["watcher"].get("after_decision_sec") for t in ts if t["race"]["reason"] == "first_done"
                and (t["race"].get("kill") or {}).get("watcher")]
        k2dl = [t["race"]["kill"]["watcher"].get("after_deadline_sec") for t in ts if t["race"]["reason"] != "first_done"
                and (t["race"].get("kill") or {}).get("watcher")]
        apply_bad = [t for t in ts if t["race"]["winner"] == 2 and not (t["race"].get("finish") or {}).get("apply_ok")]
        w2 = [t for t in ts if t["race"]["winner"] == 2]
        w2s = [t for t in w2 if t["solved"]]
        a1_running = [t for t in w2s if t["attempts"][0]["outcome"] in ("cancelled", "cut")]
        print(f"- {lb}: import-check failures {len(chk)} of {len(ts)}; winner-2 apply failures {len(apply_bad)} of "
              f"{len(w2)}; won by attempt 2 and solved {len(w2s)} of {len(w2)} (attempt 1 still working and cut in "
              f"{len(a1_running)}); loser kill after the decision max {f1(max(kill) if kill else None)} s; "
              f"attempt 2 kill after the deadline max {f1(max(k2dl) if k2dl else None)} s")
    print()

    print("## 3. Diagnosis\n")
    print("### (a) End times: did the 600 s single arm adapt?\n")
    rows = []
    for lb in ("single600", "single900", "single1200", "race600", "race900"):
        ts = data[lb]
        dn = sorted(t["end"] for t in ts if t["done_end"])
        rows.append((lb, f"{len(dn)} of {len(ts)}", f1(q(dn, .25)), f1(q(dn, .5)), f1(q(dn, .75)),
                     *(f"{sum(1 for x in dn if x <= c)}" for c in (300, 450, 600))))
    table(["Arm", "Ended by a done", "Done end s, P25", "P50", "P75", "Done by 300 s", "by 450 s", "by 600 s"], rows)
    s9 = data["single900"]
    recut = [t for t in s9 if t["done_end"] and t["end"] <= 600]
    print(f"Re-cut of this batch's single900 at 600 s (done by 600 s and solved): {sum(t['solved'] for t in recut)} of 60 "
          f"(dones by 600 s: {len(recut)}). Real single600: {sum(t['solved'] for t in data['single600'])} of 60, of "
          f"which ended by a done {sum(t['solved'] for t in data['single600'] if t['done_end'])} and solved at the cut "
          f"{sum(t['solved'] for t in data['single600'] if not t['done_end'])}.\n")
    rows = []
    for lb in data:
        ts = data[lb]
        cut = [t for t in ts if not t["done_end"]]
        rows.append((lb, f"{sum(t['solved'] for t in ts if t['done_end'])} of {sum(t['done_end'] for t in ts)}",
                     f"{sum(t['solved'] for t in cut)} of {len(cut)}"))
    table(["Arm", "Solved among trials ended by a done", "Solved among trials cut at the deadline"], rows)

    print("### (b) Speed of each attempt\n")
    rows = []
    for lb, ts in data.items():
        att = [a for t in ts for a in t["attempts"]]
        reply = [x for a in att for x in a["reply"]]
        toks = [x for a in att for x in a["toks"]]
        turns = [a["turns"] for a in att]
        spt = [a["run"] / a["turns"] for a in att if a["turns"]]
        env = [(a["run"] - sum(a["reply"])) / a["turns"] for a in att if a["turns"] and a["reply"]]
        rows.append((lb, len(att), f"{stx.median(reply):.1f}", f"{stx.median(toks):.0f}",
                     f"{stx.median(turns):.0f}", f"{stx.median(spt):.1f}", f"{stx.median(env):.1f}",
                     f"{stx.median([a['run'] for a in att]):.0f}"))
    table(["Arm", "Attempts", "Reply s, median", "tok/s, median", "Turns per attempt, median",
           "s per turn, median", "s per turn not in replies, median", "Attempt run s, median"], rows)

    print("### (c) Are the two attempts alike?\n")
    graded = defaultdict(lambda: defaultdict(set))
    for ts in data.values():
        for t in ts:
            if t["final_sig"]:
                graded[t["task"]][t["final_sig"]].add(t["reward"] >= 1)
    rows = []
    for lb in ("race600", "race900"):
        ts = data[lb]
        both = [t for t in ts if t["attempts"][0]["sig"] and t["attempts"][1]["sig"]]
        same = [t for t in both if t["attempts"][0]["sig"] == t["attempts"][1]["sig"]]
        inf = Counter()
        for t in ts:
            if t["race"]["reason"] != "first_done":
                continue
            loser = t["attempts"][2 - t["race"]["winner"]]
            s = graded[t["task"]].get(loser["sig"]) if loser["sig"] else None
            lo_ = "empty" if not loser["sig"] else ("unknown" if not s or len(s) > 1 else ("solved" if True in s else "wrong"))
            inf[("W solved" if t["solved"] else "W wrong", lo_)] += 1
        rows.append((lb, f"{len(same)} of {len(both)}",
                     inf[("W solved", "solved")], inf[("W solved", "wrong")], inf[("W solved", "unknown")] + inf[("W solved", "empty")],
                     inf[("W wrong", "solved")], inf[("W wrong", "wrong")], inf[("W wrong", "unknown")] + inf[("W wrong", "empty")]))
    table(["Race arm", "Same change (L1), both non-empty", "Winner solved: loser's change solved",
           "loser wrong", "loser empty or not matched", "Winner wrong: loser's change solved", "loser wrong",
           "loser empty or not matched"], rows)
    print("Loser outcome: inferred only where its change (L1) equals a graded final change of the same task in batch 7 "
          "with one outcome.\n")
    rows = []
    for lb, lbs, b in (("race600", "single600", 605), ("race900", "single900", 905)):
        rows.append((lb, f"{lbs} pairs", f"{sim_first_done(data[lbs], b):.1f}", f"{sum(t['solved'] for t in data[lb])}",
                     f"{sum(t['solved'] for t in data[lbs])}"))
    s9 = data["single900"]
    rows.append(("race600", "single900 pairs re-cut at 600 s (the offline method)", f"{sim_first_done(s9, 605, True):.1f}",
                 sum(t["solved"] for t in data["race600"]),
                 f"{sum(t['solved'] for t in s9 if t['done_end'] and t['end'] <= 605)} (re-cut)"))
    table(["Race arm", "Simulated from", "Simulated race solved of 60", "Real race solved", "Single solved"], rows)
    print("Simulation: every ordered pair of two different trials of a task in the single arm (6 per task); a pair "
          "with no done by the budget delivers attempt 1's change (re-cut: counts 0, its change at 600 s is unknown).\n")
    rows = []
    recut_arm = [dict(t, solved=t["solved"] and t["done_end"] and t["end"] <= 605) for t in data["single900"]]
    for lb, ts in (("single600", data["single600"]), ("race600", data["race600"]),
                   ("single900 re-cut at 600 s", recut_arm), ("single900", data["single900"]),
                   ("race900", data["race900"]), ("single1200", data["single1200"])):
        p_task = defaultdict(list)
        for t in ts:
            p_task[t["task"]].append(t["solved"])
        mixed = sum(1 for v in p_task.values() if 0 < sum(v) < len(v))
        rows.append((lb, mixed, sum(1 for v in p_task.values() if all(v)), sum(1 for v in p_task.values() if not any(v))))
    table(["Arm", "Tasks mixed (1 or 2 of 3)", "Tasks 3 of 3", "Tasks 0 of 3"], rows)

    print("### (d) Right and wrong dones: when do they come?\n")
    rows = []
    for lb, ts in data.items():
        dn = [t for t in ts if t["done_end"]]
        r_ = [t["end"] for t in dn if t["solved"]]
        w_ = [t["end"] for t in dn if not t["solved"]]
        rows.append((lb, f"{len(r_)}", f1(stx.median(r_)) if r_ else "-", f"{len(w_)}", f1(stx.median(w_)) if w_ else "-"))
    table(["Arm", "Right dones", "Right done end s, median", "Wrong dones", "Wrong done end s, median"], rows)

    print("### (e) Per task: solved of 3\n")
    per = defaultdict(dict)
    for lb, ts in data.items():
        for t in ts:
            per[t["task"]].setdefault(lb, []).append(t["solved"])
    rows = []
    for task in sorted(per):
        v = {lb: sum(per[task].get(lb, [])) for lb in data}
        rows.append((task.replace("django__", ""), *(v[lb] for lb in data),
                     f"{v['race600'] - v['single600']:+d}", f"{v['race900'] - v['single900']:+d}"))
    table(["Task", *data.keys(), "R600 - S600", "R900 - S900"], rows)

    print("## 4. Delivery time and solved by time\n")
    rows = []
    for lb, ts in data.items():
        s = [t["end"] for t in ts if t["solved"]]
        rows.append((lb, f"{len(s)}", f1(stx.median(s)), f1(q(s, .25)), f1(q(s, .75))))
    table(["Arm", "Solved", "Delivery s of solved, median", "P25", "P75"], rows)
    rows = []
    for lb, ts in data.items():
        rows.append((lb, *(f"{sum(1 for t in ts if t['solved'] and t['end'] <= c + 10)}" for c in TIMES)))
    table(["Arm (solved of 60, ended by t + 10 s)", *(f"{c} s" for c in TIMES)], rows)
    print(f"({n_tasks} tasks; the +10 s lets a trial cut at the deadline count at its budget.)")


if __name__ == "__main__":
    main()
