# Batch 9 report: Settle, confirmed on 59 fresh tasks

Date: 2026-12-01. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 9" (written and committed before any trial).
Harbor: branch `time-aware-plugin`, commit `ea73fe17` (v28). Report script: `subset/tools/settle_report.py`; its
output: `batch9-frozen-output.md`. Earlier reports: `batch7-race.md`, `batch8a-snapshots.md`, `settle-offline.md`.

## 1. Problem

Batch 8a showed that a coding agent often has a correct fix on disk long before it ends its attempt:

| Batch 8a, shown clock, 60 trials | 300 s | 600 s |
|---|---|---|
| Solved and declared "done" | 7 | 21 |
| Correct fix on disk (graded snapshot) | 31 | 38 |

The time after the fix is spare time. It costs server time and delays delivery, and in batch 8a it did not change
the outcome. The offline check (`settle-offline.md`) proposed a stop rule, H16 "Settle", and estimated on the same
8a data that it delivers sooner with no loss. That estimate was optimistic: the rule was chosen and scored on the
same trials.

Batch 9 asks: on tasks that were not used to design the rule, does Settle

1. deliver solved results sooner,
2. use less compute, and
3. lose almost no solves?

## 2. Method

### 2.1 The rule: H16 "Settle"

```
 after every turn: save the repo diff (source files, test files excluded)
          |
          v
 diff non-empty, unchanged for >= 120 s and >= 1 turn?   (rule D120 k1)
          |                                   |
         yes                                  no
          |                                   |
 stop the attempt; deliver that diff     continue (the normal H7 stop
                                         at 1200 s still applies)
```

- The model is told nothing about the rule. It sees the normal H7 clock and the 1200 s budget.
- The rule needs no tests, no training and no second model call.
- The rule was frozen before the run (D = 120 s, k = 1 turn).

### 2.2 Simulation from one run

Because the model never sees the rule, an attempt with Settle is identical to an attempt without it up to the moment
of the stop. So one run gives both arms:

| Arm | How it is measured |
|---|---|
| C, control | The attempt as run: H7, shown clock, 1200 s |
| T, Settle | The same attempt, cut at its settle point; the settled diff is graded in a fresh container by the task's tests |

The harness saved the diff after every turn (harbor v28, `snapshot_each_turn`). So the settle point is exact.

One difference from a live run: a live stop frees a server stream, so other trials would run a little faster.
This can only help T.

### 2.3 Design

| Item | Value |
|---|---|
| Model | qwen3.8-flash-next on a self-hosted vLLM server, which served only this study |
| Agent | terminus-2 with H7 (shown clock, hard deadline 1200 s, Ctrl-C at the stop, saved diff) |
| Tasks | 59 fresh Django tasks, drawn by a rule fixed before the draw, never used before |
| Size | 2 rounds x 59 tasks = 118 trials, 4 at once, each round after 10 quiet minutes |

### 2.4 Frozen pass rules

| Primary | Pass rule |
|---|---|
| 1. Losses: the settled diff fails, but the full attempt ends solved | 4 or fewer of 118 |
| 2. Delivered AUC, T - C (D(t) = solved and ended by t, mean over 300, 600, 900, 1200 s) | 95% lower bound above 0 |
| 3. Stream-seconds (model-server time used) | T at most 0.80 x C |

All three pass: "Settle confirmed". The interval is a paired bootstrap over the 59 tasks (4000 resamples, seed 0).

A room test for a follow-up design (a retry with a different strategy on stuck trials) was also frozen. It needed
24 or more of 118 trials that are unsettled and unsolved, and 8 or more of 59 mixed tasks.

## 3. Findings

All 118 trials ran with 0 errors. The kernel log has no out-of-memory stall in the run window.

### 3.1 Primary result

| Primary | Result | Pass rule | Pass |
|---|---|---|---|
| 1. Losses | 2 of 118 | 4 or fewer | yes |
| 2. Delivered AUC, T - C | +23.8 (+17.8 to +29.8) of 118 | lower bound above 0 | yes |
| 3. Stream-seconds | T 61886 s vs C 98624 s (T / C = 0.63) | 0.80 or less | yes |

**Verdict by the frozen rule: Settle confirmed.** Per 60 trials, the AUC gain is +12.1 (+9.0 to +15.1). The offline
estimate on 8a was +8.8. So the gain on new tasks is not smaller than the estimate.

### 3.2 Solved results delivered over time

| Arm | Solved and ended by 300 s | by 600 s | by 900 s | by 1200 s |
|---|---|---|---|---|
| C (as run) | 9 | 30 | 55 | 94 |
| T (Settle) | 37 | 69 | 84 | 93 |

- At 600 s, Settle has delivered 69 solved results; the control has 30.
- At the end, the counts are equal within noise: 93 vs 94. Solved T - C: -1 (-6 to +3) of 118.

### 3.3 Safety of the stop

| Item | Result |
|---|---|
| Settle fired | 101 of 118 |
| Settled diff passes, given the full attempt ends solved | 86 of 88 |
| Losses (settled diff fails, full attempt solved) | 2 of 118, both on task django-14493 |
| Gains (settled diff passes, full attempt fails: the agent broke a fix later) | 1 of 118 |
| Diff changed again after the settle point | 17 of 101 |
| Settled diffs that did not apply in a fresh container | 0 |

Both losses are the same task. The agent left a partial fix unchanged for more than 120 s and completed it later
(settled at 215 s and 276 s, ended at 932 s and 1160 s).

### 3.4 Where the unsolved trials are

| Cause (control arm) | Trials |
|---|---|
| Wrong "done": the agent declared done with a wrong fix | 13 of 24 |
| Never edited a file, reached the limit | 6 of 24 |
| Settled on a wrong fix and ran to the limit | 2 of 24 |
| Still editing at the limit | 1 of 24 |
| Settled right, then broke it | 1 of 24 |
| Other | 1 of 24 |

Room test: 11 of 118 unsettled and unsolved (needed 24), 8 of 59 mixed tasks (needed 8). **The follow-up design is
not worth running.** More time on these trials has little to work with: most failures are wrong fixes the agent
believes are right.

### 3.5 Cost of the measurement

| Item | Value |
|---|---|
| Snapshot calls; files written (only when the diff changed) | 1855; 234 |
| Call time, median / P95 | 0.2 / 1.0 s |
| All snapshot calls vs all stream-seconds of C | 678 s of 98624 s |
| Timeouts (20 s limit) | 2, in 1 trial |

A live Settle needs only this snapshot after each turn. Its cost is small compared with the time it saves (about
36700 stream-seconds over 118 trials).

## 4. Discussion

1. **The spare time is real and large.** In the control arm, about 37 of every 100 stream-seconds went to work after
   the fix was already stable. Settle removes that time and loses 2 of 118 solves.
2. **Settle confirms out of sample.** The rule was frozen on the dev tasks and tested on 59 new tasks. The AUC gain
   (+12.1 per 60) is at least as large as the offline estimate (+8.8 per 60).
3. **Settle is an anytime result, not a "more solves" result.** The end count does not change. The "spare time to
   better results" question has a clear answer on this task family: the best use of the spare time is to stop and
   deliver. Nothing found so far turns it into more solves. Race (batch 7) and the retry room test (batch 9) both
   show why: failures are mostly wrong fixes that the model believes are right, and fresh attempts repeat the same fix.
4. **Novelty position.**

   | Prior work | What it does | What Settle adds |
   |---|---|---|
   | Termination Lag (arXiv 2611.14960) | Measures "solved early, stopped late" in steps | An intervention, on a wall-clock deadline, with graded deliverables |
   | EET (2601.05777), StopLoss (2610.25525) | Stop runs with learned signals, mostly predicted failures | No training, no tests; stops predicted successes |
   | Anytime algorithms (Dean and Boddy 1988) | Interruptible algorithms with a usable answer at any time | The same property for an LLM coding agent, from the repo state alone |

5. **Limits.**
   - One agent (terminus-2), one model (qwen3.8), one task family (Django). Fable's view: a top-venue claim needs
     at least 3 agent-model pairs and 2 benchmarks.
   - T is simulated. It is exact up to the stop, but a live run has not yet shown it.
   - The rule depends on a code diff. Tasks without a repository (for example the TUA desktop tasks) need another
     state signal.
   - 2 rounds per task. Mixed tasks (8 of 59) are few, so per-task variation is small here.

## 5. Conclusion

- The frozen rule says "Settle confirmed": 2 of 118 losses, delivered AUC +23.8 (+17.8 to +29.8) of 118, and 0.63 of
  the control's stream-seconds.
- A test-free, training-free stop on "diff unchanged for 120 s" gives the same solves (93 vs 94 of 118), delivers
  them much sooner (69 vs 30 by 600 s), and saves 37 of every 100 server seconds.
- The room for more solves from the spare time is small on this task family, so the retry design is not run.
- Next: generality. Settle with other agent-model pairs (Claude Code through the time-budget proxy with a
  self-hosted model, qwen3.6) and a second benchmark, plus one live (not simulated) Settle arm. The Fable planner
  is ordering these runs.
