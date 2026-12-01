#!/usr/bin/env python3
"""Batch 9 (spare-time Design 4): grade and report the simulated H16 "Settle" arm from per-turn snapshots.

    cd ~/work/TUA-Bench
    python3 subset/tools/settle_report.py grade  [<config>] [--D 120] [--k 1] [--times 300,600,900,1200]   (WSL)
    python3 subset/tools/settle_report.py report [<config>] [--D 120] [--k 1] [--times 300,600,900,1200]   (read only)

<config>: a name under jobs/qwen38-flash-next/ (default swe-fresh-single-turnsnap-time1200-rounds2), or <folder>/<name>
for another jobs folder (e.g. pilot/selftest-turnsnap). Jobs folder from $TUA_JOBS. Only finished job folders count
(one per round). The frozen entry is "Batch 9" in subset/results/analysis-plan.md.

`--batch 11` (Claude Code through the proxy, harbor v30 `ClaudeCodeSnap`, cc-fresh-full-turnsnap-time1200-rounds2):
the frozen entry "Batch 11": the same report plus primary 4 (settled diff passes given the final is solved, 0.90 or
more) and the decision "Settle transfers" when all four pass. Its trials have no fixed-time snapshots (V(t) of C is
not measured) and no terminus-2 keystrokes (no classifier cross-check); their clock starts at the `claude` launch.

`--batch 13` (terminus-2 + qwen3.6 on the qwen3.6 server, swe-undrawn-single-turnsnap-time1200-rounds2 under
jobs/qwen36-35b-a3b/, the default config for this batch): the frozen entry "Batch 13": batch 9's arm and report with
batch 11's four primaries; the loss rule scales with the trials (4 of 118, so at most floor(4 x n / 118)); decision
"Settle transfers to qwen3.6" when all four pass, "Settle does not transfer to qwen3.6" when primary 1 or 4 fails,
else "uncertain". Primary 4 is judged only with 10 or more settled trials whose final is solved (else "not judged", and
the decision cannot be "transfers").

Arm C = the trials as run (H7 shown, 1200 s, harbor v28 `snapshot_each_turn`). Arm T = C with the settle stop,
simulated from `agent/turn-snapshots/index.json` (every turn: elapsed s on the budget clock, whether the repo snapshot
changed; a changed one is written as `<turn>-<s>.diff`):
- Normalised source diff of a snapshot = settle_offline.norm_diff: tracked files only, test files and new (untracked)
  files left out. A turn whose snapshot call timed out or failed has an unknown state and counts as a change.
- Rule D k (frozen: D120 k1): the first turn j with a non-empty normalised diff, unchanged since turn e (the last
  change), with j - e >= k and elapsed(j) - elapsed(e) >= D. Settle time s = elapsed(j) + that call's seconds (the
  harness knows only after the call), and only if s is before the trial ended (end - 1 s) and not past the limit.
- Deliverable = the snapshot in effect at turn j (the last written file at or before j: the whole repo state, with
  untracked non-test files). Its grade: from a fresh container (`grade`), or the trial's own reward when it equals the
  final state (it is the last written snapshot, the normalised diff equals that of agent/final.diff and the untracked
  non-test files are the same paths as in agent/final.status).
- D(t) = solved and ended by t + 10 s; at the limit every trial counts by its (T: deliverable's) grade. T ends at s with
  the deliverable's grade if settled, else as C. AUC = mean of D over the times. Comparisons: paired bootstrap over the
  tasks (ablation_report.gap_ci, 4000 resamples, seed 0); its point and bounds are counts over all trials (per 118),
  also given per 60.
- Stream-seconds: C = the loop's end (`stopped_at_sec`; else elapsed); T = s if settled, else C.
- V(t) (anytime value of C, as batch 8a): ended by t + 10 s and solved, or still running and the fixed-time snapshot
  at t graded 1.

`grade`: grades in fresh containers (harbor agent apply_diff, at most 4 at once) every distinct settle-point
deliverable that is not the final state, and the 300/600/900 s snapshots of trials still running at t + 10 s.
Identical diffs of a task (sha256 of the stripped bytes) are graded once; an empty diff counts 0 without a container.
The diffs are put in layers (layer i = the i-th new diff of each task), one Harbor job per layer, in
`jobs/pilot/settlegrade-<config>-<hash>/` (with `layer.json`: task -> key, path). Diffs already graded in a finished
folder are skipped, so a restart resumes and a later round adds only its own diffs.
"""
import argparse
import glob
import hashlib
import json
import os
import statistics as stx
import subprocess
import sys
from datetime import datetime, timezone

ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["grade", "report"])
ap.add_argument("config", nargs="?", default=None)
ap.add_argument("--D", type=float, default=120.0)
ap.add_argument("--k", type=int, default=1)
ap.add_argument("--times", default="300,600,900,1200")
ap.add_argument("--batch", default="9", choices=["9", "11", "13"])
ARGS = ap.parse_args()
if ARGS.config is None:
    ARGS.config = ("qwen36-35b-a3b/swe-undrawn-single-turnsnap-time1200-rounds2" if ARGS.batch == "13" else
                   "swe-fresh-single-turnsnap-time1200-rounds2")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settle_offline as so  # noqa: E402  (clears sys.argv; arguments are parsed above)
from ablation_report import gap_ci  # noqa: E402

JOBS = os.environ.get("TUA_JOBS", "/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs")
MODEL = "qwen38-flash-next"
MODEL_DIR, CFG = ARGS.config.split("/", 1) if "/" in ARGS.config else (MODEL, ARGS.config)
TIMES = [float(x) for x in ARGS.times.split(",")]
LIMIT = TIMES[-1]
GRACE = 10.0
D, K = ARGS.D, ARGS.k
RULE = f"D{D:g} k{K}"
CONCURRENT = 4


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def rbytes(p):
    with open(p, "rb") as f:
        return f.read()


def key_of(p):
    return hashlib.sha256(rbytes(p).strip()).hexdigest()[:16]


_norm = {}


def norm_of(p):
    if p not in _norm:
        _norm[p] = so.norm_diff(rbytes(p).decode("utf-8", "replace")) if p else {}
    return _norm[p]


def new_files(p):
    out, path = set(), None
    for ln in rbytes(p).decode("utf-8", "replace").splitlines():
        if ln.startswith("diff --git "):
            path = ln.split(" b/", 1)[-1]
        elif ln.startswith("new file mode") and path:
            out.add(path)
    return out


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(f * (len(xs) - 1))))] if xs else None


def f1(x):
    return "-" if x is None else f"{x:.1f}"


# ---------------------------------------------------------------- trials and the settle point


def exact_settle(t):
    """The settle point of a trial from its per-turn index, or None."""
    cur, prev, e_i, e_time = None, {}, None, 0.0
    idx = t["index"]
    for i, x in enumerate(idx):
        if x.get("written"):
            cur = os.path.join(t["dir"], "agent", "turn-snapshots", x["file"])
        if "sha" not in x:  # timed out or failed: unknown state, counts as a change
            prev, e_i, e_time = None, i, x["elapsed_sec"]
            continue
        norm = norm_of(cur)
        if norm != prev:
            prev, e_i, e_time = norm, i, x["elapsed_sec"]
            continue
        if not norm or i - e_i < K or x["elapsed_sec"] - e_time < D:
            continue
        s = x["elapsed_sec"] + (x.get("exec_sec") or 0.0)
        if s >= t["end"] - 1 or s > LIMIT:
            return None
        later = False
        for y in idx[i + 1:]:
            if "sha" not in y or (y.get("written") and norm_of(os.path.join(t["dir"], "agent", "turn-snapshots",
                                                                             y["file"])) != norm):
                later = True
                break
        return dict(s=s, turn=x["turn"], change_turn=idx[e_i]["turn"], change_sec=e_time, file=cur, later=later)
    return None


def last_change(t):
    """Elapsed s of the last change of the normalised diff (or unknown state); None if it never left empty."""
    cur, prev, last = None, {}, None
    for x in t["index"]:
        if x.get("written"):
            cur = os.path.join(t["dir"], "agent", "turn-snapshots", x["file"])
        if "sha" not in x:
            prev, last = None, x["elapsed_sec"]
            continue
        n = norm_of(cur)
        if n != prev:
            prev, last = n, x["elapsed_sec"]
    return last


def same_as_final(t, f):
    """The settle deliverable equals the final state the trial itself graded."""
    written = [x for x in t["index"] if x.get("written")]
    if not written or os.path.basename(f["file"]) != written[-1]["file"]:
        return False
    fd, fs = (os.path.join(t["dir"], "agent", n) for n in ("final.diff", "final.status"))
    if not os.path.exists(fd) or not os.path.exists(fs):
        return False
    if so.norm_diff(rbytes(fd).decode("utf-8", "replace")) != norm_of(f["file"]):
        return False
    unt = [ln[3:].strip() for ln in rbytes(fs).decode("utf-8", "replace").splitlines() if ln.startswith("??")]
    if any(p.endswith("/") for p in unt):
        return False  # an untracked folder: its files are not listed one by one
    return {p for p in unt if not so.is_test_path(p)} == new_files(f["file"])


def load():
    trials = []
    for res in sorted(glob.glob(f"{JOBS}/{MODEL_DIR}/{CFG}/20*/result.json")):
        if not jload(res).get("finished_at"):
            continue
        job_dir = os.path.dirname(res)
        for p in sorted(glob.glob(f"{job_dir}/*__*/result.json")):
            r = jload(p)
            d = os.path.dirname(p)
            md = (r.get("agent_result") or {}).get("metadata") or {}
            b, c = md.get("budget") or {}, md.get("contract") or {}
            t = dict(task=os.path.basename(d).rsplit("__", 1)[0], job=os.path.basename(job_dir), dir=d,
                     reward=((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0,
                     error=(r.get("exception_info") or {}).get("exception_type"), end=b.get("elapsed_sec"),
                     loop_end=b.get("stopped_at_sec"), stop=b.get("stop"), started=r.get("started_at"),
                     finished=r.get("finished_at"), snaps={s["at_sec"]: s for s in c.get("snapshots") or []},
                     tsnap=c.get("turn_snapshots") or {})
            t["solved"] = t["reward"] >= 1
            t["done"] = t["stop"] is None and not t["error"]
            t["end"] = t["end"] if t["end"] is not None else LIMIT  # an errored trial: counted at the limit
            t["loop_end"] = t["loop_end"] if t["loop_end"] is not None else t["end"]
            ip = os.path.join(d, "agent", "turn-snapshots", "index.json")
            t["index"] = jload(ip) if os.path.exists(ip) else []
            t["settle"] = exact_settle(t)
            if t["settle"]:
                t["settle"]["reuse"] = same_as_final(t, t["settle"])
            trials.append(t)
    return trials


def fixed_snap(t, at):
    p = os.path.join(t["dir"], "agent", f"snapshot-{at:g}.diff")
    return p if os.path.exists(p) else None


def candidates(trials):
    """[(task, key, path)] that need a container grade (non-empty, not the final state)."""
    out = []
    for t in trials:
        f = t["settle"]
        if f and not f["reuse"]:
            out.append((t["task"], key_of(f["file"]), f["file"]))
        for at in TIMES[:-1]:
            p = fixed_snap(t, at)
            if t["end"] > at + GRACE and p and rbytes(p).strip():
                out.append((t["task"], key_of(p), p))
    return out


# ---------------------------------------------------------------- grading


def grade_dirs():
    return sorted(glob.glob(f"{JOBS}/pilot/settlegrade-{CFG}-*"))


def finished(folder):
    for p in glob.glob(f"{folder}/20*/result.json"):
        try:
            d = jload(p)
        except Exception:
            continue
        s = d.get("stats") or {}
        if d.get("finished_at") and s.get("n_errored_trials", 0) < (d.get("n_total_trials") or 1):
            return True
    return False


def grades():
    """{(task, key): (reward, apply ok, folder)} from finished grading folders (newest result per task)."""
    out = {}
    for folder in grade_dirs():
        lp = os.path.join(folder, "layer.json")
        if not os.path.exists(lp) or not finished(folder):
            continue
        layer = jload(lp)
        for res in sorted(glob.glob(f"{folder}/20*/*__*/result.json")):
            r = jload(res)
            task = os.path.basename(os.path.dirname(res)).rsplit("__", 1)[0]
            if task not in layer or not r.get("finished_at"):
                continue
            ad = ((r.get("agent_result") or {}).get("metadata") or {}).get("apply_diff") or {}
            reward = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0
            out[(task, layer[task]["key"])] = (reward, ad.get("ok"), os.path.basename(folder))
    return out


def say(msg):
    print(f"{datetime.now():%F %T} {msg}", flush=True)


def grade():
    trials = load()
    done = grades()
    todo = {}
    for task, key, path in candidates(trials):
        if (task, key) not in done:
            todo.setdefault(task, {}).setdefault(key, path)
    n = sum(len(v) for v in todo.values())
    say(f"{len(trials)} trials; {n} distinct diffs to grade ({len(done)} already graded)")
    layers = []
    while todo:
        layer = {}
        for task in sorted(todo):
            key = sorted(todo[task])[0]
            layer[task] = {"key": key, "path": todo[task].pop(key)}
            if not todo[task]:
                del todo[task]
        layers.append(layer)
    for layer in layers:
        h = hashlib.sha256(json.dumps(layer, sort_keys=True).encode()).hexdigest()[:8]
        out = f"{JOBS}/pilot/settlegrade-{CFG}-{h}"
        if finished(out):
            say(f"{os.path.basename(out)}: already graded")
            continue
        os.makedirs(out, exist_ok=True)
        with open(f"{out}/layer.json", "w", encoding="utf-8") as f:
            json.dump(layer, f, indent=1, sort_keys=True)
        lines = ["n_attempts: 1", f"n_concurrent_trials: {CONCURRENT}", "datasets:",
                 "- path: ../datasets/swe-bench-verified", "  task_names:"]
        lines += [f"  - {t}" for t in sorted(layer)]
        lines += ["agents:", "- import_path: harbor.agents.apply_diff:ApplyDiffAgent", "  kwargs:", "    repo: /testbed",
                  "    diffs:"]
        lines += [f"      {t}: {json.dumps(v['path'])}" for t, v in sorted(layer.items())]
        with open(f"{out}/grade-config.yaml", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        for attempt in (1, 2):
            say(f"{os.path.basename(out)}: START {len(layer)} diffs (try {attempt})")
            with open(f"{out}/harbor-run.log", "a", encoding="utf-8") as log:
                rc = subprocess.call(["uv", "run", "--no-sync", "harbor", "run", "-c", f"{out}/grade-config.yaml",
                                      "-o", out, "--yes"], stdout=log, stderr=log)
            say(f"{os.path.basename(out)}: END exit {rc}")
            if finished(out):
                break
    say("grading done")


# ---------------------------------------------------------------- report


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def dvals(end, solved):
    return {x: (1.0 if solved and (x >= LIMIT or end <= x + GRACE) else 0.0) for x in TIMES}


def ci(r, n, per=None):
    if r is None:
        return "n/a"
    s = f"{r[0]:+.1f} ({r[1]:+.1f} to {r[2]:+.1f}) per {n}"
    if per:
        f = per / n
        s += f"; {r[0] * f:+.1f} ({r[1] * f:+.1f} to {r[2] * f:+.1f}) per {per}"
    return s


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


def report():
    trials = load()
    g = grades()
    n = len(trials)
    tasks = sorted({t["task"] for t in trials})
    jobs = sorted({t["job"] for t in trials})
    missing = []
    for t in trials:
        f = t["settle"]
        if f:
            if f["reuse"]:
                f["grade"], f["src"] = (1 if t["solved"] else 0), "trial"
            else:
                r = g.get((t["task"], key_of(f["file"])))
                f["grade"], f["src"] = ((1 if r[0] >= 1 else 0), "container") if r else (0, "missing")
                f["apply_ok"] = r[1] if r else None
                if not r:
                    missing.append(f"{os.path.basename(t['dir'])} settle")
        t["snap"] = {}
        for at in TIMES[:-1]:
            if t["end"] <= at + GRACE or (ARGS.batch == "11" and not t["snaps"]):  # batch 11: no fixed-time snapshots
                continue
            p = fixed_snap(t, at)
            if not p:
                t["snap"][at] = "missing"
            elif not rbytes(p).strip():
                t["snap"][at] = "empty"
            else:
                r = g.get((t["task"], key_of(p)))
                t["snap"][at] = ("missing" if not r else "apply-failed" if r[1] is False else
                                 "1" if r[0] >= 1 else "0")
                if not r:
                    missing.append(f"{os.path.basename(t['dir'])} t{at:g}")
        f = t["settle"]
        t["sT"] = (f["grade"] == 1) if f else t["solved"]
        t["eT"] = f["s"] if f else t["end"]
        t["vC"], t["vT"] = dvals(t["end"], t["solved"]), dvals(t["eT"], t["sT"])
        t["aucC"], t["aucT"] = stx.mean(t["vC"].values()), stx.mean(t["vT"].values())
        t["streamC"] = t["loop_end"]
        t["streamT"] = f["s"] if f else t["loop_end"]
        t["V"] = {at: (1.0 if t["solved"] else 0.0) if at >= LIMIT or t["end"] <= at + GRACE else
                  (1.0 if t["snap"].get(at) == "1" else 0.0) for at in TIMES}

    def pseudo(key):
        return [dict(task=t["task"], solved=key(t)) for t in trials]

    per = 60 if n != 60 else None
    print(f"# Batch {ARGS.batch} report: H16 Settle simulated from per-turn snapshots (rule {RULE})"
          + (", Claude Code + qwen3.8 through the time-budget proxy" if ARGS.batch == "11" else
             ", terminus-2 + qwen3.6" if ARGS.batch == "13" else "") + "\n")
    print(f"Config `{MODEL_DIR}/{CFG}`; rounds (finished job folders): {len(jobs)} ({', '.join(jobs)}); "
          f"{n} trials on {len(tasks)} tasks; trial errors {sum(1 for t in trials if t['error'])}; times "
          f"{', '.join(f'{x:g}' for x in TIMES)} s.\n")
    if missing:
        print(f"- Grades missing (counted 0): {len(missing)}: {', '.join(missing[:20])}\n")

    settled = [t for t in trials if t["settle"]]
    loss = [t for t in settled if t["settle"]["grade"] != 1 and t["solved"]]
    gain = [t for t in settled if t["settle"]["grade"] == 1 and not t["solved"]]
    auc = gap_ci(pseudo(lambda t: t["aucT"]), pseudo(lambda t: t["aucC"]))
    endc = gap_ci(pseudo(lambda t: 1.0 if t["sT"] else 0.0), pseudo(lambda t: 1.0 if t["solved"] else 0.0))
    sC, sT = sum(t["streamC"] for t in trials), sum(t["streamT"] for t in trials)
    loss_max = int(4 * n / 118) if ARGS.batch == "13" else 4  # batch 13: 4 of 118, scaled to its trials
    p1, p2, p3 = len(loss) <= loss_max, bool(auc and auc[1] > 0), sT <= 0.80 * sC
    fs0 = [t for t in settled if t["solved"]]
    fsp0 = sum(1 for t in fs0 if t["settle"]["grade"] == 1)
    p4 = bool(fs0) and fsp0 / len(fs0) >= 0.90
    p4_judged = ARGS.batch != "13" or len(fs0) >= 10  # batch 13: primary 4 needs 10 or more settled solved trials

    print("## 1. Primary metrics (frozen)\n")
    rows = [
        ["1. Losses: settled diff fails, final solved", f"{len(loss)} of {n}", f"{loss_max} or fewer", "yes" if p1 else "no"],
        ["2. Delivered AUC T - C (95% CI)", ci(auc, n, per), "lower bound above 0", "yes" if p2 else "no"],
        ["3. Stream-seconds T vs C", f"{sT:.0f} s vs {sC:.0f} s (T / C = {sT / sC:.2f})" if sC else "-",
         "T at most 0.80 x C", "yes" if p3 else "no"],
    ]
    if ARGS.batch in ("11", "13"):
        rows.append(["4. Settled diff passes, given the final is solved", f"{fsp0} of {len(fs0)}" + (
            f" ({fsp0 / len(fs0):.2f})" if fs0 else ""), "0.90 or more" + (
            " (judged when 10 or more)" if ARGS.batch == "13" else ""),
                     ("yes" if p4 else "no") if p4_judged else "not judged"])
    table(["Metric", "Value", "Pass rule", "Pass"], rows)
    if ARGS.batch == "13":
        verdict = ("Settle transfers to qwen3.6" if p1 and p2 and p3 and p4 and p4_judged else
                   "Settle does not transfer to qwen3.6" if not p1 or (p4_judged and not p4) else "uncertain")
    elif ARGS.batch == "11":
        verdict = ("Settle transfers" if p1 and p2 and p3 and p4 else
                   "Settle does not transfer: the stop is not safe for Claude Code" if not (p1 and p4) else "uncertain")
    elif p1 and p2 and p3:
        verdict = "Settle confirmed"
    elif not p1:
        verdict = "raise D or k; re-simulate; confirm on a new draw"
    else:
        verdict = "uncertain"
    print(f"**Decision: {verdict}.**\n")

    unsettled_unsolved = sum(1 for t in trials if not t["settle"] and not t["solved"])
    by_task = {x: [t for t in trials if t["task"] == x] for x in tasks}
    mixed = sum(1 for x, ts_ in by_task.items() if 0 < sum(t["solved"] for t in ts_) < len(ts_))
    room = unsettled_unsolved >= 24 * n / 118 and mixed >= 8 * len(tasks) / 59
    print(f"Room test for Design 5 (reported, not a test of Settle): unsettled and unsolved {unsettled_unsolved} of {n} "
          f"(needs 24 of 118); mixed tasks (solved in some rounds, not all) {mixed} of {len(tasks)} (needs 8 of 59): "
          f"**Design 5 {'is worth running' if room else 'is not worth running'}**.\n")

    print("## 2. D(t): solved and ended by t + 10 s (x of n)\n")
    table(["Arm"] + [f"D({x:g})" for x in TIMES] + ["AUC"], [
        ["C (as run)"] + [f"{sum(t['vC'][x] for t in trials):.0f}" for x in TIMES] +
        [f"{sum(t['aucC'] for t in trials):.1f}"],
        [f"T (settle {RULE})"] + [f"{sum(t['vT'][x] for t in trials):.0f}" for x in TIMES] +
        [f"{sum(t['aucT'] for t in trials):.1f}"]])

    print("## 3. Secondary metrics (frozen)\n")
    fs = [t for t in settled if t["solved"]]
    fsp = sum(1 for t in fs if t["settle"]["grade"] == 1)
    rows = [["Settled diff passes, given the final is solved", f"{fsp} of {len(fs)}" + (
        f" ({fsp / len(fs):.2f}; target 0.90 or more)" if fs else "")],
            ["Solved at the end, T - C (95% CI)", ci(endc, n, per) + " (lower bound above -3 per 60 wanted)"],
            ["Settled (fired)", f"{len(settled)} of {n}"],
            ["Gains (settled diff passes, final fails)", f"{len(gain)} of {n}"],
            ["Settled, then the normalised diff changed again", f"{sum(1 for t in settled if t['settle']['later'])}"
                                                               f" of {len(settled)}"],
            ["Settle deliverable graded: in a container / same as the final state / missing",
             " / ".join(str(sum(1 for t in settled if t["settle"]["src"] == s)) for s in ("container", "trial",
                                                                                         "missing"))],
            ["Settle deliverables that did not apply", sum(1 for t in settled if t["settle"].get("apply_ok") is False)]]
    if ARGS.batch == "11":
        rows.append(["Stopped by the proxy's deadline (its stop reply in Claude Code's output)",
                     f"{sum(1 for t in trials if t['stop'] == 'time')} of {n}"])
    table(["Metric", "Value"], rows)
    def name(t):
        return os.path.basename(t["dir"])

    lost = [f"{name(t)} (settled {t['settle']['s']:.0f} s, ended {t['end']:.0f} s)" for t in loss]
    print(f"Losses: {', '.join(lost) or 'none'}\n")
    if gain:
        print("Gains: " + ", ".join(f"{name(t)} (settled {t['settle']['s']:.0f} s)" for t in gain) + "\n")

    if ARGS.batch == "11":
        print("### V(t) of C: not measured (no fixed-time snapshots in batch 11)\n")
    else:
        print("### V(t) of C: anytime value with the fixed-time snapshots (as batch 8a)\n")
        table([f"V({x:g})" for x in TIMES], [[f"{sum(t['V'][x] for t in trials):.0f} of {n}" for x in TIMES]])
        rows = []
        for at in TIMES[:-1]:
            st = [t["snap"][at] for t in trials if at in t["snap"]]
            rows.append([f"{at:g}", len(st), st.count("1"), st.count("0"), st.count("empty"), st.count("apply-failed"),
                         st.count("missing"), sum(1 for t in trials if t["snap"].get(at) == "1" and not t["solved"])])
        table(["t", "Running at t + 10 s", "Graded 1", "Graded 0", "Empty", "Apply failed", "Missing",
               "Regressions (1, final < 1)"], rows)

    print("### Unsolved trials of C, by cause\n")
    uns = [t for t in trials if not t["solved"]]
    cats = {"infrastructure error": [], "wrong done (ended by its own done)": [],
            "never edited (empty normalised diff), reached the limit": [],
            "still editing at the limit (last change less than D before the end)": [],
            "settled wrong and ran to the limit": [], "settled right, then broke it (gain)": [], "other": []}
    for t in uns:
        lc = last_change(t)
        if t["error"]:
            c = "infrastructure error"
        elif t["done"]:
            c = "wrong done (ended by its own done)"
        elif t["settle"]:
            c = ("settled right, then broke it (gain)" if t["settle"]["grade"] == 1 else
                 "settled wrong and ran to the limit")
        elif lc is None:
            c = "never edited (empty normalised diff), reached the limit"
        elif t["end"] - lc < D:
            c = "still editing at the limit (last change less than D before the end)"
        else:
            c = "other"
        cats[c].append(t)
    table(["Cause", "Trials"], [[c, f"{len(v)} of {len(uns)}"] for c, v in cats.items()])
    if cats["other"]:
        print("Other: " + ", ".join(os.path.basename(t["dir"]) for t in cats["other"]) + "\n")
    print(f"Unsettled and unsolved: {unsettled_unsolved} of {n}. Mixed tasks: {mixed} of {len(tasks)}.\n")

    print("### Host OOM stalls in the run window\n")
    win, ev = oom_events(trials)
    if not ev:
        print(f"- Window {win}: no `invoked oom-killer` line in the kernel log.\n")
    else:
        hit = [t for t in trials if t["started"] and t["finished"] and any(ts(t["started"]) <= e <= ts(t["finished"])
                                                                          for e in ev)]
        print(f"- Window {win}: {len(ev)} `invoked oom-killer` lines, at "
              f"{', '.join(sorted({datetime.fromtimestamp(e).strftime('%H:%M') for e in ev}))}. Trials running then "
              f"(flagged, kept): {len(hit)} of {n}" + (f": {', '.join(os.path.basename(t['dir']) for t in hit)}"
                                                        if hit else "") + "\n")

    print("### Per-turn snapshot overhead\n")
    tot = [t["tsnap"].get("total_sec") or 0.0 for t in trials if t["tsnap"]]
    calls = [x for t in trials for x in t["index"]]
    secs = [x.get("exec_sec") or 0.0 for x in calls]
    table(["Item", "Value"], [
        ["Trials with turn snapshots", f"{len(tot)} of {n}"],
        ["Calls; files written", f"{len(calls)}; {sum(1 for x in calls if x.get('written'))}"],
        ["Timeouts; errors", f"{sum(1 for x in calls if x.get('timeout'))}; {sum(1 for x in calls if x.get('error'))}"],
        ["Trials with a timeout", sum(1 for t in trials if any(x.get('timeout') for x in t['index']))],
        ["Call s, median / P95 / max", f"{f1(q(secs, .5))} / {f1(q(secs, .95))} / {f1(max(secs, default=None))}"],
        ["Seconds per trial, median / P95 / max", f"{f1(q(tot, .5))} / {f1(q(tot, .95))} / {f1(max(tot, default=None))}"],
        ["All calls vs all stream-seconds of C", f"{sum(tot):.0f} s of {sC:.0f} s"]])

    if ARGS.batch == "11":
        return
    print("### Cross-check: keystroke classifier (settle_offline) vs the exact settle point\n")
    both = only_x = only_c = 0
    dif = []
    for t in trials:
        try:
            t["turns"] = so.turns_of(t)
            t["states"] = so.states_of(t)
            c = so.settle(t, D, K, False)
        except Exception:
            c = None
        x = t["settle"]
        if x and c:
            both += 1
            dif.append(abs(c["s"] - x["s"]))
        elif x:
            only_x += 1
        elif c:
            only_c += 1
    table(["Both fired", "Exact only", "Classifier only", "Neither", "|s classifier - s exact|, median / max"],
          [[both, only_x, only_c, n - both - only_x - only_c, f"{f1(q(dif, .5))} / {f1(max(dif, default=None))}"]])


if __name__ == "__main__":
    grade() if ARGS.mode == "grade" else report()
