#!/usr/bin/env python3
"""Offline check of a proposed H16 "Settle" stop on the batch 8a snapshot runs, with batch 7 as the hold-out.

    python3 subset/tools/settle_offline.py        (jobs from $TUA_JOBS; read only)

H16 (not built): between turns the harness reads the repo. "Settled" = the normalised source diff (tracked files,
test files excluded by budget_meter.SNAP_TEST_GLOBS) is non-empty and unchanged for >= D s and >= k turns (optionally:
the agent's last own test command, at or after the last edit, printed success). Then a hard stop; the settled diff is
the deliverable. The model sees nothing.

Offline, the repo is known only at the snapshots (300/600/900 s, batch 8a) and at the end (agent/final.diff). Between
them, each turn of agent/trajectory.json is classified from its keystrokes: edit (changes a tracked non-test file, or a
target that cannot be told), test, read, other. Turn i runs its commands in [end(i-1) + reply(i), end(i)] on the budget
clock (step timestamp - agent_execution.started_at; equals the "[Time N" meter).

1. Classifier check: for each pair of consecutive repo states of a trial (start = empty, snapshots, final), a changed
   normalised diff with no edit turn between = a miss; an unchanged diff with an edit turn between = an extra edit.
2. Rule grid D x k x own-test. Settle time s = the end of the first turn j after the last edit e with no edit in
   (e, j], end(j) - end(e) >= D, j - e >= k, s before the trial's end. The deliverable is the repo after edit e. Its
   grade is known if a graded state (snapshot or final) lies between end(e) and the next edit; else unknown.
   Simulated T = C with the settle stop, no extension. D(t) = solved and ended by t + 10 s (t = 300/600/900/1200;
   at 1200 every trial counts), AUC = mean of the 4. CIs: ablation_report.gap_ci (tasks, 4000 resamples, seed 0).
3. Trials not settled when they reach the limit; extension E = banked s / those trials.
4. Batch 7 single1200 / single900: how often an edit follows the settle point, and the final outcome then.
"""
import fnmatch
import json
import os
import re
import statistics as stx
import sys
from datetime import datetime

sys.argv = sys.argv[:1]  # anytime_report reads its own argv at import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ablation_report import gap_ci  # noqa: E402
from anytime_report import ARMS, GRACE, LIMIT, TIMES, jload, load, table  # noqa: E402

B7 = {"single1200": "swe-dev-single-time1200-rounds3", "single900": "swe-dev-single-time900-rounds3"}
TEST_GLOBS = "tests/*|*/tests/*|test/*|*/test/*|test_*|*/test_*|*_test.py|tests.py|*/tests.py|conftest.py|*/conftest.py"
DELTAS, KS = [60, 90, 120, 180], [1, 2, 3]
RULES = [(d, k, ot) for ot in (False, True) for d in DELTAS for k in KS]
ROOT_FILES = {"setup.py", "setup.cfg", "tox.ini", "MANIFEST.in", "AUTHORS", "README.rst", "package.json"}

# ---------------------------------------------------------------- diffs


def is_test_path(p):
    p = p.lstrip("./")
    if p.startswith("testbed/"):
        p = p[len("testbed/"):]
    return any(fnmatch.fnmatch(p, g) for g in TEST_GLOBS.split("|"))


def norm_diff(text):
    """Tracked non-test files only: {path: (-/+ lines)}. New files (untracked in a snapshot) are left out."""
    out, path, lines, new = {}, None, [], False

    def flush():
        if path and not new and not is_test_path(path) and lines:
            out[path] = tuple(lines)
    for ln in (text or "").splitlines():
        if ln.startswith("diff --git "):
            flush()
            m = re.match(r"diff --git a/(\S+) b/", ln)
            path, lines, new = (m.group(1) if m else ln), [], False
        elif ln.startswith("new file mode") or ln.startswith("--- /dev/null"):
            new = True
        elif ln.startswith(("+++", "---", "index ", "@@")):
            continue
        elif ln[:1] in "+-" or ln.startswith("Binary files"):
            lines.append(ln)
    flush()
    return out


# ---------------------------------------------------------------- keystroke classifier

HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?")
TEST_RE = re.compile(r"runtests\.py|\bpytest\b|-m\s+(pytest|unittest|django\s+test)|manage\.py\s+test|django-admin\s+test")
PATH_RE = re.compile(r"[\w./-]+\.(?:py|txt|html|js|css|po|json|cfg|ini|rst|yaml|yml|xml|sql|tpl)\b")
WRITE_PY = re.compile(r"open\([^)]*['\"](?:w|a|r\+|wb|ab)['\"]|\.write_text\(|\.write_bytes\(|os\.replace|shutil\.(copy|move)"
                      r"|os\.remove|os\.unlink|\.write\(")
GIT_TREE = re.compile(r"\bgit\s+(checkout|stash|restore|reset\s+--hard|apply|am|cherry-pick|revert|mv|rm|pull|merge)\b")
EDITORS = re.compile(r"(^|[;&|]\s*)(vi|vim|nano|ed|ex|emacs)\s")
FILE_CMDS = re.compile(r"(^|[;&|(]\s*)(sed\s+(-\w*\s+)*-i|perl\s+(-\w*\s+)*-\w*i|patch\b|cp\b|mv\b|rm\b|truncate\b|touch\b"
                       r"|2to3\s.*-w|black\b|isort\b|autopep8\b)")


def split_heredocs(ks):
    """(shell text without heredoc bodies, [(head line, body)])."""
    lines, shell, docs, i = ks.split("\n"), [], [], 0
    while i < len(lines):
        ln = lines[i]
        shell.append(ln)
        m = HEREDOC.search(ln)
        i += 1
        if m:
            body = []
            while i < len(lines) and lines[i].strip() != m.group(1):
                body.append(lines[i])
                i += 1
            i += 1
            docs.append((ln, "\n".join(body)))
    return "\n".join(shell), docs


def target_kind(p, cwd):
    """'none' (outside the repo), 'test', 'scratch' (a new root-level file, untracked), 'src'."""
    if p.startswith(("/tmp", "/dev", "/root", "~", "/var", "/etc", "/usr", "/opt")):
        return "none"
    full = p if p.startswith("/") else os.path.normpath(os.path.join(cwd, p))
    if not full.startswith("/testbed"):
        return "none"
    rel = full[len("/testbed"):].lstrip("/")
    if is_test_path(rel):
        return "test"
    if "/" not in rel and rel not in ROOT_FILES:
        return "scratch"
    return "src"


def py_kinds(body, cwd):
    """Targets of a Python body that writes files (quoted repo-like paths; unknown target = src)."""
    if not WRITE_PY.search(body):
        return []
    paths = [p for q in re.findall(r"['\"]([^'\"\n]+)['\"]", body) for p in PATH_RE.findall(q) if p == q.strip()]
    return [target_kind(p, cwd) for p in paths] or ["src"]


def edit_kind(ks, cwd, scripts):
    """'src' if the command can change a tracked non-test file (or the target is unknown), else None.
    `scripts` (path -> body) remembers files written by heredocs, so that running one later counts its writes.
    Paths are tried from both working directories: before the keystrokes and after a `cd` inside them."""
    after = new_cwd(ks, cwd)
    k = edit_kind1(ks, cwd, scripts)
    return k if k or after == cwd else edit_kind1(ks, after, scripts)


def edit_kind1(ks, cwd, scripts):
    kinds = []
    m = re.search(r"python3?\s+(?:-\w+\s+)*-c\s", ks)
    if m:  # python -c "...": the rest of the keystrokes is the body
        kinds += py_kinds(ks[m.end():], cwd)
        ks = ks[:m.start()]
    shell, docs = split_heredocs(ks)
    for head, body in docs:
        if re.search(r"\bpython3?\b", head):
            kinds += py_kinds(body, cwd)
        w = re.search(r"(?:>|\btee\s+)\s*([^\s;|&<>()]+)", head)
        if w:
            scripts[os.path.normpath(os.path.join(cwd, w.group(1).strip("'\"")))] = body
    for m in re.finditer(r"\b(?:python3?|sh|bash)\s+(?:-\w+\s+)*([\w./~-]+\.(?:py|sh))\b", shell):
        p = os.path.normpath(os.path.join(cwd, m.group(1)))
        if p in scripts:
            kinds += py_kinds(scripts[p], cwd) if p.endswith(".py") else (["src"] if re.search(r"sed\s+-i|>", scripts[p]) else [])
    # redirections and tee in the shell text
    for m in re.finditer(r"(?<![0-9&<>])>>?\s*([^\s;|&<>()]+)", shell):
        kinds.append(target_kind(m.group(1).strip("'\""), cwd))
    for m in re.finditer(r"\btee\s+(?:-a\s+)?([^\s;|&]+)", shell):
        kinds.append(target_kind(m.group(1), cwd))
    net_stash = re.search(r"git\s+stash\s+pop", shell) and re.search(r"git\s+stash(\s*(&&|;|\n)|\s+push|\s*$)", shell)
    for m in GIT_TREE.finditer(shell):
        rest = re.split(r"[;&|\n]", shell[m.end():])[0]
        if (m.group(1) == "checkout" and rest.lstrip().startswith("-b")) or "--check" in rest \
                or (m.group(1) == "stash" and (net_stash or re.match(r"\s*(list|show)", rest))):
            continue  # no change to the tree (a stash and its pop in one command leave it as it was)
        kinds += [target_kind(p, cwd) for p in PATH_RE.findall(rest)] or ["src"]
    if EDITORS.search(shell) or re.search(r"makemigrations", shell):
        kinds.append("src")
    for m in FILE_CMDS.finditer(shell):
        rest = re.split(r"[;&|\n]", shell[m.end():])[0]
        paths = PATH_RE.findall(rest)
        if m.group(2).startswith(("cp", "mv")) and paths:
            paths = paths[-1:]  # the destination
        if m.group(2).startswith("touch"):
            continue  # touch changes nothing in a diff
        kinds += [target_kind(p, cwd) for p in paths] or ["src"]
    return "src" if "src" in kinds else None


def new_cwd(ks, cwd):
    for m in re.finditer(r"(?:^|[;&|]\s*)cd\s+([^\s;&|]+)", ks, re.M):
        p = m.group(1).strip("'\"")
        cwd = p if p.startswith("/") else os.path.normpath(os.path.join(cwd, p))
    return cwd


def test_ok(text):
    if re.search(r"FAILED|\bfailed\b|Traceback|\bError\b|ERROR", text):
        return False
    return bool(re.search(r"^OK\b|\d+ passed", text, re.M))


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def turns_of(t):
    """[{start, end, edit, test, test_ok, done}] on the budget clock."""
    r = jload(os.path.join(t["dir"], "result.json"))
    t0 = ts(r["agent_execution"]["started_at"])
    api = ((r.get("agent_result") or {}).get("metadata") or {}).get("api_request_times_msec") or []
    tj = os.path.join(t["dir"], "agent", "trajectory.json")
    steps = [s for s in jload(tj)["steps"] if s.get("source") == "agent"] if os.path.exists(tj) else []
    out, prev, cwd, scripts = [], 0.0, "/testbed", {}
    for i, s in enumerate(steps):
        end = ts(s["timestamp"]) - t0
        obs = json.dumps(s.get("observation") or {})
        m = re.search(r"last reply (\d+) s", obs)
        reply = float(m.group(1)) if m else (api[i] / 1000 if len(api) == len(steps) else 0.0)
        start = min(end, prev + reply)
        tcs = s.get("tool_calls") or []
        kss = [tc["arguments"].get("keystrokes", "") for tc in tcs if tc.get("function_name") == "bash_command"]
        edit = False
        for k in kss:
            if edit_kind(k, cwd, scripts):
                edit = True
            cwd = new_cwd(k, cwd)
        test = any(TEST_RE.search(k) for k in kss)
        out.append(dict(start=start, end=end, edit=edit, test=test, ok=test and test_ok(obs.replace("\\n", "\n")),
                        stash=any(re.search(r"git\s+stash", k) for k in kss),
                        done=any(tc.get("function_name") == "mark_task_complete" for tc in tcs)))
        prev = end
    return out


def states_of(t):
    """Known repo states [(time, norm diff, grade)]: start (empty), snapshots taken, final. grade: 1, 0 or None.
    A snapshot taken while a `git stash` command ran is left out (it shows the stashed, temporary tree)."""
    out = [(0.0, {}, 0)]
    for at, sn in sorted(t["snaps"].items()):
        p = os.path.join(t["dir"], "agent", f"snapshot-{at:g}.diff")
        x = sn.get("taken_sec", at)
        if not os.path.exists(p) or any(u["stash"] and u["start"] - 5 <= x <= u["end"] for u in t["turns"]):
            continue
        g = {"1": 1, "0": 0, "empty": 0, "apply-failed": 0}.get(t["snap"].get(at))
        out.append((x, norm_diff(open(p, encoding="utf-8", errors="replace").read()), g))
    fp = os.path.join(t["dir"], "agent", "final.diff")
    final = norm_diff(open(fp, encoding="utf-8", errors="replace").read()) if os.path.exists(fp) else None
    out.append((t["end"], final, 1 if t["solved"] else 0))
    return out


def prep(trials):
    for t in trials:
        t["turns"] = turns_of(t)
        t["states"] = states_of(t)
    return trials


# ---------------------------------------------------------------- 1. classifier validation


def validate(trials):
    miss = extra = same = changed = 0
    miss_list = []
    for t in trials:
        st = [s for s in t["states"] if s[1] is not None]
        for (ta, da, _), (tb, db, _) in zip(st, st[1:]):
            ed = any(u["edit"] and u["end"] > ta and u["start"] < tb for u in t["turns"])
            if da != db:
                changed += 1
                if not ed:
                    miss += 1
                    miss_list.append((os.path.basename(t["dir"]), round(ta), round(tb)))
            else:  # an edit turn wholly between the two states, yet the same diff
                same += 1
                extra += any(u["edit"] and u["start"] >= ta and u["end"] <= tb for u in t["turns"])
    return dict(changed=changed, miss=miss, same=same, extra=extra, miss_list=miss_list)


# ---------------------------------------------------------------- 2. settle rule


def state_after(t, e):
    """(known, diff, grade) of the repo after edit turn e (before the next edit)."""
    lo = t["turns"][e]["end"]
    nxt = [u["start"] for u in t["turns"][e + 1:] if u["edit"]]
    hi = nxt[0] if nxt else float("inf")
    for (x, d, g) in t["states"]:
        if lo <= x <= hi and d is not None:
            return True, d, g
    return False, None, None


def settle(t, d, k, own):
    """{s, e, known, grade, later_edit} or None."""
    tu = t["turns"]
    last_e = None
    for j, u in enumerate(tu):
        if u["edit"]:
            last_e = j
            continue
        if last_e is None:
            continue
        e = last_e
        if u["end"] - tu[e]["end"] < d or j - e < k:
            continue
        if own:
            tests = [m for m in range(e, j + 1) if tu[m]["test"]]
            if not tests or not tu[tests[-1]]["ok"]:
                continue
        if u["end"] >= t["end"] - 1 or u["end"] > LIMIT:
            return None
        known, diff, g = state_after(t, e)
        if known and not diff:
            continue  # settled on an empty diff: not a deliverable
        return dict(s=u["end"], e=e, known=known, grade=g, later_edit=any(v["edit"] for v in tu[j + 1:]))
    return None


def dvals(end, solved):
    v = {x: (1.0 if solved and (x >= LIMIT or end <= x + GRACE) else 0.0) for x in TIMES}
    return v, stx.mean(v.values())


def simulate(trials, rule, unknown="final"):
    rows = []
    for t in trials:
        f = settle(t, *rule)
        if f:
            g = f["grade"] if f["known"] else (1 if (unknown == "final" and t["solved"]) else 0)
            end, solved = f["s"], g == 1
        else:
            end, solved = t["end"], t["solved"]
        tv, ta = dvals(end, solved)
        cv, ca = dvals(t["end"], t["solved"])
        rows.append(dict(task=t["task"], t=t, f=f, sT=solved, vT=tv, aT=ta, vC=cv, aC=ca))
    return rows


def summary(trials, rule):
    rows = simulate(trials, rule)
    fired = [r for r in rows if r["f"]]
    known = [r for r in fired if r["f"]["known"]]
    passed = sum(1 for r in known if r["f"]["grade"] == 1)
    loss = sum(1 for r in known if r["f"]["grade"] != 1 and r["t"]["solved"])
    gain = sum(1 for r in known if r["f"]["grade"] == 1 and not r["t"]["solved"])
    unk_solved = sum(1 for r in fired if not r["f"]["known"] and r["t"]["solved"])
    banked = sum(r["t"]["end"] - r["f"]["s"] for r in fired)
    auc = gap_ci([dict(task=r["task"], solved=r["aT"]) for r in rows], [dict(task=r["task"], solved=r["aC"]) for r in rows])
    endc = gap_ci([dict(task=r["task"], solved=r["sT"]) for r in rows],
                  [dict(task=r["task"], solved=r["t"]["solved"]) for r in rows])
    pess = simulate(trials, rule, unknown="zero")
    auc0 = sum(r["aT"] - r["aC"] for r in pess)
    fs = [r for r in known if r["t"]["solved"]]
    return dict(n=len(rows), fired=len(fired), known=len(known), passed=passed, loss=loss, gain=gain,
                fs=len(fs), fs_pass=len(fs) - loss, wrong=sum(1 for r in known if not r["t"]["solved"]),
                losses=[(os.path.basename(r["t"]["dir"]), round(r["f"]["s"]), round(r["t"]["end"]))
                        for r in known if r["f"]["grade"] != 1 and r["t"]["solved"]],
                unknown=len(fired) - len(known), unk_solved=unk_solved, banked=banked, auc=auc, endc=endc,
                auc0=auc0, prec=(passed / len(known)) if known else None, rows=rows,
                dT=[sum(r["vT"][x] for r in rows) for x in TIMES], dC=[sum(r["vC"][x] for r in rows) for x in TIMES])


def ci(r):
    return "n/a" if r is None else f"{r[0]:+.1f} ({r[1]:+.1f} to {r[2]:+.1f})"


def rname(rule):
    d, k, own = rule
    return f"D{d} k{k}" + (" +test" if own else "")


# ---------------------------------------------------------------- main


def main():
    arms = {k: prep(load(ARMS[k])) for k in ("single", "hidden")}
    arms["pooled"] = arms["single"] + arms["hidden"]
    b7 = {k: prep(load(c)) for k, c in B7.items()}

    print("# H16 Settle: offline check\n")
    print("## 1. Classifier check (consecutive known repo states of a trial)\n")
    rows = []
    for k, ts_ in list(arms.items())[:2] + list(b7.items()):
        v = validate(ts_)
        rows.append([k, len(ts_), sum(len(t["turns"]) for t in ts_), sum(u["edit"] for t in ts_ for u in t["turns"]),
                     f"{v['miss']} of {v['changed']}", f"{v['extra']} of {v['same']}"])
        if v["miss_list"]:
            print(f"- {k} misses: " + ", ".join(f"{a} ({b}-{c} s)" for a, b, c in v["miss_list"]))
    print()
    table(["Set", "Trials", "Turns", "Edit turns", "Changed diff, no edit between (miss)",
           "Same diff, edit between (extra)"], rows)

    print("## 2. Rule grid (C with the settle stop, no extension)\n")
    res = {k: {r: summary(ts_, r) for r in RULES} for k, ts_ in arms.items()}
    for k in arms:
        print(f"### {k}\n")
        rows = []
        for r in RULES:
            s = res[k][r]
            rows.append([rname(r), s["fired"], f"{s['passed']} of {s['known']}",
                         "-" if s["prec"] is None else f"{s['prec']:.2f}", f"{s['fs_pass']} of {s['fs']}",
                         s["wrong"], s["loss"], s["gain"],
                         f"{s['unknown']} ({s['unk_solved']} final solved)", f"{s['banked']:.0f}",
                         ci(s["auc"]), f"{s['auc0']:+.1f}", ci(s["endc"])])
        table(["Rule", "Fired", "Deliverable passes (known)", "Precision", "Passes, when the final is solved",
               "Fired on a trial whose final fails", "Losses", "Gains", "Unknown",
               "Banked s", "AUC T - C (CI)", "AUC T - C, unknown = 0", "End T - C (CI)"], rows)
    for a in ("single", "hidden"):
        ls = sorted({x for r in RULES for x in res[a][r]["losses"]})
        print(f"- {a} losses (trial, settle s, end s), any rule: " + (", ".join(f"{n} ({s}, {e})" for n, s, e in ls)
                                                                      or "none"))
    print()

    gate = [r for r in RULES if all(res[a][r]["prec"] is not None and res[a][r]["prec"] >= .85 and res[a][r]["loss"] <= 3
                                    for a in ("single", "hidden"))]
    print(f"## 3. Gate (precision >= 0.85 and losses <= 3 of 60, in both arms): {len(gate)} of {len(RULES)} rules pass"
          + (": " + ", ".join(rname(r) for r in gate) if gate else "") + "\n")
    print("Shown: the 4 rules with the highest pooled AUC gain when unknown deliverables count 0, among rules with "
          "losses <= 3 in both arms, plus the best rule with the own-test condition"
          + (" and the gate-passing rules" if gate else "") + ".\n")
    ok = [r for r in RULES if all(res[a][r]["loss"] <= 3 for a in ("single", "hidden"))]
    best = sorted([r for r in ok if not r[2]], key=lambda r: -res["pooled"][r]["auc0"])[:4]
    best += sorted([r for r in ok if r[2]], key=lambda r: (-res["pooled"][r]["prec"], -res["pooled"][r]["auc0"]))[:1]
    best += [r for r in gate if r not in best]
    rows = []
    for r in best:
        for a in ("single", "hidden", "pooled"):
            s = res[a][r]
            rows.append([rname(r), a, s["fired"], f"{s['prec']:.2f}", s["loss"], s["gain"], s["unknown"],
                         f"{s['banked']:.0f}", " / ".join(f"{x:.0f}" for x in s["dT"]),
                         " / ".join(f"{x:.0f}" for x in s["dC"]), ci(s["auc"]), f"{s['auc0']:+.1f}", ci(s["endc"])])
    table(["Rule", "Arm", "Fired", "Precision", "Losses", "Gains", "Unknown", "Banked s", "D(t) T", "D(t) C",
           "AUC T - C (CI)", "AUC, unknown = 0", "End T - C (CI)"], rows)

    print("## 4. Trials not settled at the limit; extension E\n")
    rows = []
    for r in best:
        for a in ("single", "hidden", "pooled"):
            s = res[a][r]
            lim = [x for x in s["rows"] if x["t"]["stop"] == "time"]
            uns = [x for x in lim if not x["f"]]
            last = []
            for x in uns:
                ed = [u["end"] for u in x["t"]["turns"] if u["edit"]]
                last.append(LIMIT - ed[-1] if ed else None)
            editing = sum(1 for g in last if g is not None and g < r[0])
            never = sum(1 for g in last if g is None)
            e_sec = s["banked"] / len(uns) if uns else None
            rows.append([rname(r), a, len(lim), len(uns), sum(x["t"]["solved"] for x in uns), editing,
                         len(uns) - editing - never, never,
                         "-" if e_sec is None else f"{e_sec:.0f}"])
    table(["Rule", "Arm", "Reached limit", "Not settled", "Of these solved", "Last edit < D before limit (editing)",
           "Quiet >= D but not fired (k or test)", "No edit at all", "E = banked s / not settled"], rows)

    print("## 5. Batch 7 hold-out: settle point followed by an edit\n")
    rows = []
    for r in best:
        for a, ts_ in b7.items():
            fs = [(t, settle(t, *r)) for t in ts_]
            fired = [(t, f) for t, f in fs if f]
            later = [(t, f) for t, f in fired if f["later_edit"]]
            rows.append([rname(r), a, len(ts_), sum(t["solved"] for t in ts_), len(fired),
                         f"{sum(t['solved'] for t, f in fired if not f['later_edit'])} of {len(fired) - len(later)}",
                         len(later), f"{sum(t['solved'] for t, f in later)} of {len(later)}",
                         f"{sum(t['end'] - f['s'] for t, f in fired):.0f}"])
    table(["Rule", "Set", "Trials", "Solved", "Fired", "No later edit: solved (deliverable = final)",
           "Edit after settle", "Of these final solved (possible loss)", "Banked s"], rows)

    print("## 6. 8a: settle point followed by an edit (same measure, for comparison)\n")
    rows = []
    for r in best:
        for a in ("single", "hidden"):
            later = [x for x in res[a][r]["rows"] if x["f"] and x["f"]["later_edit"]]
            kn = [x for x in later if x["f"]["known"]]
            rows.append([rname(r), a, res[a][r]["fired"], len(later), f"{sum(x['t']['solved'] for x in later)} of {len(later)}",
                         f"{sum(x['f']['grade'] == 1 for x in kn)} of {len(kn)}"])
    table(["Rule", "Arm", "Fired", "Edit after settle", "Final solved", "Settled deliverable passes (known)"], rows)


if __name__ == "__main__":
    main()
