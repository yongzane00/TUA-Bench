# Batch 8a report: how much a 1200 s attempt has delivered at each moment

Date: 2026-11-30. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 8a" (written before any trial).
Harbor: branch `time-aware-plugin`, commit `eb168f83` (v27). Scripts: `subset/tools/grade_snapshots.py`,
`subset/tools/anytime_report.py 8a` (its output: `batch8a-frozen-output.md`). Previous report: `batch7-race.md`.

## 1. Problem

Batch 7 found that the agent ends sooner when it is told a shorter budget:

| Batch 7 arm | Solved and ended by 600 s |
|---|---|
| told 600 s | 41 of 60 |
| told 1200 s | 27 of 60 |

There are two explanations for this:

| Explanation | What it predicts for the 1200 s arm at 600 s |
|---|---|
| A. The agent works to its deadline (Parkinson's law): with more time, it is slower to reach a fix | Few correct fixes on disk at 600 s |
| B. The agent reaches a fix at the same speed, but it is slower to declare "done" | Many correct fixes on disk at 600 s, not yet declared |

Under A, a harness can gain by telling a short deadline first and extending it later (the "contract", batch 8b).
Under B, that lever does nothing, and the spare time is the time between "fix exists" and "done".

## 2. Method

### 2.1 Measurement: snapshots

The agent itself is unchanged. While it runs, the harness saves the repository state at 300, 600 and 900 s of the
budget clock: `git diff --binary` plus new non-test files under 1 MB, to `agent/snapshot-<t>.diff`. The agent does
not see this, and its loop does not wait for it. After the runs, each snapshot is applied in a fresh task container
(agent `apply_diff`) and graded by the task's own tests.

**Anytime value V(t)**: the number of trials that a person who stopped every trial at time t would have solved.

- A trial that ended by t + 10 s counts with its final reward.
- A trial still running at t counts 1 if its snapshot at t passes the tests.
- At 1200 s every trial counts with its final reward.
- AUC is the mean of V(300), V(600), V(900) and V(1200).

### 2.2 Design

| Item | Value |
|---|---|
| Model | qwen3.8-flash-next on a self-hosted vLLM server, which served only this study |
| Tasks | The same 20 Django dev tasks as batch 7 |
| Arms | single-snap: H7, clock shown, 1200 s. hidden-snap: same stop at 1200 s, nothing shown |
| Size | 3 rounds x 20 tasks x 2 arms = 120 trials; 4 model streams; each round after 10 quiet minutes |
| Reference | Batch 7 single600: 41 of 60 at 600 s |

### 2.3 Decision rule (frozen)

| single-snap V(600) | Meaning | Next step |
|---|---|---|
| 35 or less | Explanation A (pacing in the work) | Run 8b (contract) |
| 36 or 37 | Unclear | Run 8b |
| 38 or more | No pacing in the work | Skip 8b; new lead: snapshots as interruptibility, "deliver then improve" |

Comparison hidden minus single: paired bootstrap over the 20 tasks, 4000 resamples, seed 0, 95% interval.

## 3. Findings

All 120 trials ran with 0 trial errors. 206 snapshots were taken: 0 failed, 0 missing, 0 failed to apply.

### 3.1 Primary result

| Arm | V(300) | V(600) | V(900) | V(1200) | AUC |
|---|---|---|---|---|---|
| single-snap (shown) | 31 | 38 | 40 | 41 | 37.5 |
| hidden-snap | 36 | 39 | 41 | 45 | 40.2 |
| batch 7 single600 (told 600 s) | - | 41 | - | - | - |

**Verdict by the frozen rule: no pacing in the work (V(600) = 38). Batch 8b is skipped.** The 1200 s attempt has
38 of 60 solved at 600 s if it is stopped there; the 600 s attempt had 41. The difference of 3 is inside the noise.

| Comparison, hidden - single | Difference of 60 (95% CI) |
|---|---|
| AUC | +2.7 (-2.3 to +8.2) |
| V(300) | +5 (0 to +11) |
| V(600) | +1 (-7 to +9) |
| V(900) | +1 (-4 to +6) |
| V(1200) | +4 (-2 to +11) |

The hidden arm is not worse here at any time point. No difference is clear of the noise.

### 3.2 The fix exists long before the agent says "done"

| Time t | Declared "done" and solved by t (single) | V(t), including undeclared fixes on disk (single) |
|---|---|---|
| 300 s | 7 | 31 |
| 600 s | 21 | 38 |
| 900 s | 31 | 40 |
| 1200 s | 36 | 41 |

At 300 s, 24 trials in each arm were still running with a correct fix already on disk.

| Arm, t | Running | Snapshot passes | Then ended by "done" / by the limit | Final solved | Median time from t to the end |
|---|---|---|---|---|---|
| single, 300 s | 51 | 24 | 22 / 2 | 24 | 300 s |
| single, 600 s | 34 | 17 | 14 / 3 | 17 | 259 s |
| hidden, 300 s | 45 | 24 | 23 / 1 | 24 | 290 s |
| hidden, 600 s | 29 | 13 | 9 / 4 | 13 | 180 s |

- **Regressions: 0.** No trial with a passing snapshot ended unsolved.
- So the time after the fix was spent on checks (re-running tests, reading the diff). In these trials, that time did
  not change the outcome.
- This explains batch 7: a shorter announced budget makes the agent declare sooner. It does not make it fix sooner.

### 3.3 Run-to-run noise

single-snap has the same settings as batch 7 single1200, plus snapshots. It solved 41 of 60; batch 7 single1200
solved 48 of 60.

| Task (solved of 3) | batch 7 single1200 | single-snap | hidden-snap |
|---|---|---|---|
| django-11087 | 2 | 0 | 2 |
| django-11149 | 2 | 0 | 2 |
| django-11206 | 3 | 1 | 1 |
| django-10973 | 3 | 2 | 1 |
| django-11239 | 1 | 2 | 3 |

The hidden arm, which also takes snapshots, solved 2 of 3 on 11087 and 11149. So the snapshots are not a likely
cause. A difference of 7 between two runs of one setting is at the edge of the expected noise (about +-6 of 60).

### 3.4 Mechanics

| Item | single-snap | hidden-snap |
|---|---|---|
| Snapshot calls | 112 | 94 |
| Snapshot start lateness, median / P95 / max | 0.0 / 0.7 / 162.4 s | 0.0 / 0.6 / 105.7 s |
| Snapshot call time, median / P95 | 1.0 / 4.3 s | 1.0 / 6.0 s |
| Wrong "done" declarations | 7 of 43 | 5 of 41 |
| Trials that reached the limit | 17 | 19 |
| Delivery lateness at the limit, median / P95 / max | 1.6 / 5.4 / 8.8 s | 2.1 / 6.7 / 25.8 s |

Three snapshots started 105 to 162 s late, and one hard-deadline delivery was 25.8 s late. Root cause (2026-11-30):
the WSL host ran out of memory, not a harbor bug.

- The WSL journal shows every process stalled from 18:43:38 to 18:47:22 local time (about 3.7 min). At 18:47:22 the
  kernel's out-of-memory killer stopped a `python` process of 20.7 GB in a container that was not a TUA-Bench trial
  (TUA-Bench trial containers have a 4 GiB cap).
- All 4 late events woke between 18:47:14 and 18:47:23, in two separate harbor processes. An unrelated metrics
  scraper also has no data for that window.
- So the 4 events measure a host stall, not the harness. Without the stall window, the worst snapshot lateness is
  9.7 s and every delivery lateness is below 10 s.
- The same host log has 37 out-of-memory kills since 2026-11-01. From now on, each run report checks
  `journalctl | grep oom-killer` for its run window.
- The 3 affected snapshot points belong to trials that the stall also delayed. They are kept in the frozen counts.

## 4. Discussion

1. **The spare time is the gap between "fix exists" and "done".** By 300 s, 24 of 60 trials have a correct fix, but
   only 7 have declared it. The agent spends a median of about 300 s more on them. This is not visible in the usual
   metrics (final reward, time to "done").
2. **Telling a shorter deadline is not a lever for the work.** It moves the declaration, not the fix. The contract
   design (8b) would mostly change when the agent says "done", so it was skipped as the frozen rule says.
3. **Snapshots make the agent interruptible at no cost.** With snapshots, a user who stops at 600 s keeps 38 solved,
   against 21 from declarations alone. No snapshot regressed. The call takes about 1 s. This is an anytime
   deliverable in the sense of Dean and Boddy (1988), applied to a coding agent.
4. **The time after the fix is the resource to reuse.** On a shared server, the about 300 s per fixed trial could go
   to other trials that have no fix yet. That needs a way to tell, without the hidden tests, that a fix exists. The
   next design (from the Fable planner) starts from this.
5. **The clock shown did not help on this set.** hidden-snap is 4 above single-snap at 1200 s (inside noise).
   Earlier batches found a gain for the shown clock on TUA and with Claude Code; on these 20 Django tasks with
   terminus-2 the result has varied between runs.
6. **Limits.**
   - 20 dev tasks, one model, 3 rounds per arm. Intervals are about +-6 of 60.
   - The tests grade a snapshot. A real user without the tests cannot see which snapshot is right.
   - A snapshot taken during a command can catch a half-written file. In this batch that never made a correct fix
     look wrong at the end (0 regressions), but some "graded 0" snapshots can be half-written files.

## 5. Conclusion

- The frozen verdict is "no pacing in the work": the 1200 s attempt had 38 of 60 solved at 600 s, against 41 for a
  600 s attempt. Batch 8b is skipped.
- The agent reaches a correct fix much earlier than it declares it: 24 of 60 trials have a correct fix by 300 s,
  only 7 have declared it, and they run a median of about 300 s more.
- No trial lost a correct fix after it was on disk (0 regressions).
- Next: a design that detects "fix exists" without the hidden tests, and gives the freed time to trials that have
  no fix yet. Then fix the late snapshots during long test runs.
