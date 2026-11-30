# Batch 7 report: parallel attempts under a deadline (H14 "Race")

Date: 2026-11-30. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 7" (written 2026-11-27, before any trial).
Harbor: branch `time-aware-plugin`, commit `927cb778` (v26). Analysis script: `subset/tools/race_report.py`.

## 1. Problem

A coding agent with a time budget often finishes early. Its result does not improve with the time that is left: in
our earlier runs, the hidden-clock arm on TUA solved 69, 85, 87 and 87 of 200 at 1200, 1800, 2400 and 3600 s. Recent
work (On the Clock, AgentTime) reports the same failure. The question for this study is how to turn spare wall-clock
time into more solved tasks.

Batch 7 tests one answer: spend the spare time on a second, parallel attempt, and keep the attempt that finishes
first. The idea came from an offline analysis of earlier Django runs (terminus-2, 900 s):

| Offline estimate (dev tasks, re-cut at 600 s) | Solved |
|---|---|
| One attempt | 77 of 180 |
| Two attempts, keep the first "done" | 97 of 180 |
| Two attempts, ideal choice (oracle) | 97 of 180 |

In that data, wrong "done" declarations came late (median 788 s), so the finish time looked like a free selector.
No verifier is needed.

## 2. Method

### 2.1 Harness: H14 "Race"

```
          one task container, one deadline (600 s or 900 s)
                 |                               |
       attempt 1 in /testbed          attempt 2 in /testbed-2
       (own chat, own terminal)       (git worktree, own chat)
                 |                               |
                 +---------- first confirmed "done" ----------+
                                    |
              winner's change -> /testbed, loser killed, trial ends
              (no done by the deadline: /testbed of attempt 1 is graded)
```

- Each attempt is the H7 time-aware terminus-2 agent: real-time clock, hard deadline, `git diff` saved at the stop,
  Ctrl-C at the stop, report request.
- The model sees the same text as a single attempt. It is not told that it races.
- A watcher inside the container kills the loser.

### 2.2 Design

| Item | Value |
|---|---|
| Model | qwen3.8-flash-next on a self-hosted vLLM server, which served only this study |
| Tasks | 20 Django dev tasks (`pilot/tasks.md`), SWE-bench style, graded by the task tests |
| Rounds | 3 per arm, so 60 trials per arm and 300 in all |
| Load | At most 4 model streams at once. A race trial uses 2 streams. Each group started after 10 quiet minutes |

| Arm | Attempts | Budget | Role |
|---|---|---|---|
| race600 | 2 | 600 s | Treatment |
| single600 | 1 | 600 s | Same wall clock |
| single1200 | 1 | 1200 s | Same stream-seconds as race600 (2 x 600) |
| race900 | 2 | 900 s | Treatment, longer budget |
| single900 | 1 | 900 s | Same wall clock |

### 2.3 Analysis (frozen before the run)

- Primary metric: solved (reward 1), x of 60. Primary comparison: race600 minus single600.
- Interval: paired bootstrap over the 20 tasks, 4000 resamples, seed 0, 95%.
- "Go" to confirmation: a point estimate of +3 or more, a lower bound above -3, and a P95 delivery lateness of 5 s
  or less in both race arms.
- "Kill": a point estimate of 0 or less at both budgets.
- Anything else: "uncertain".
- If race600 is not above single1200, the gain comes from the extra stream, not from the selection by finish time.

## 3. Findings

### 3.1 Primary result

| Arm | Solved |
|---|---|
| race600 | 43 of 60 |
| single600 | 41 of 60 |
| single1200 | 48 of 60 |
| race900 | 46 of 60 |
| single900 | 46 of 60 |

| Comparison | Difference of 60 (95% CI) |
|---|---|
| race600 - single600 (primary) | +2 (-2 to +6) |
| race900 - single900 | +0 (-6 to +5) |
| race600 - single1200 (same stream-seconds) | -5 (-12 to +2) |
| single1200 - single600 | +7 (+1 to +15) |

**Verdict by the frozen rule: uncertain.** The point estimate (+2) is below the +3 needed for "go". race600 is 5
below single1200: a second stream gives more as more time for one attempt than as a parallel attempt.

All 300 trials ran with 0 errors.

### 3.2 The mechanism works as designed

| Check | race600 | race900 |
|---|---|---|
| Worktree import failures | 0 of 60 | 0 of 60 |
| Winner-2 change failed to apply | 0 of 17 | 0 of 27 |
| Loser killed after the decision, max | 1.2 s | 0.4 s |
| Delivery lateness P95 (target 5 s) | 4.6 s | 6.4 s |
| Processes left after the stop | 0 of 60 | 0 of 60 |

A simulation of "first done wins" on pairs of real single-attempt trials gives 43.0 (race600) and 45.5 (race900).
The real races gave 43 and 46. So a race attempt is about as strong as a solo attempt. The shared CPU did not hurt.

### 3.3 Why the offline estimate was wrong: the model paces itself to its budget

The offline method cut 900 s trials at 600 s. That assumes a 600 s attempt behaves like the first 600 s of a 900 s
attempt. It does not.

| Arm | Solved and ended by 600 s |
|---|---|
| single600 (told 600 s) | 41 of 60 |
| single900 (told 900 s) | 23 of 60 |
| single1200 (told 1200 s) | 27 of 60 |

| Source of single600's 41 solved | Count |
|---|---|
| Solved by a "done" declaration | 32 |
| Solved by partial work saved at the cut | 9 |

The re-cut predicted 23 for single600; the real arm solved 41. Earlier "done" declarations add 9, and fixes saved at
the cut add 9.

### 3.4 Little room for any selector on this task set

| Arm | Tasks 3 of 3 | Mixed (1 or 2 of 3) | Tasks 0 of 3 |
|---|---|---|---|
| single600 | 12 | 3 | 5 |
| race600 | 13 | 2 | 5 |
| single1200 | 14 | 4 | 2 |

- A race can only gain on a mixed task. single600 has 3 mixed tasks, so the largest possible race gain is +4 of 60.
- The two race attempts are alike: the same change in 27 of 44 races at 600 s.
- No race lost a known-solved change by picking the wrong finisher.

### 3.5 Finish time separates right and wrong "done" declarations only in one arm

| Arm | Right dones, median end | Wrong dones, median end |
|---|---|---|
| single600 | 401 s (32) | 455 s (5) |
| single900 | 554 s (41) | 766 s (10) |
| single1200 | 427 s (43) | 424 s (6) |

"Right dones early, wrong dones late" holds only at 900 s. There, the race halves the wrong dones (10 of 51 to 5 of
46), but more race trials reach the deadline unsolved, so the net change is 0.

### 3.6 Time to delivery

| Arm | Median delivery time of solved trials | Solved by 600 s |
|---|---|---|
| race900 | 457 s | 31 of 60 |
| single900 | 610 s | 23 of 60 |

The race delivers the same 46 solves sooner. But a shorter announced budget is faster still: single600 has 41 solved
by 600 s.

## 4. Discussion

1. **Race is not a way to use spare time on this set.** With the same stream-seconds, one longer attempt beats two
   parallel short attempts (48 vs 43). The extra tasks single1200 solves (django-11087, 11141, 11149) need more than
   600 s of one continuous attempt; a second fresh attempt does not reach them.
2. **The offline re-cut is not a valid model of a shorter budget.** The agent changes its behaviour with the budget it
   is told. Any study that estimates "what if the budget were shorter" by cutting longer runs will overstate the loss
   from a short budget. This applies to our own earlier estimates.
3. **The budget the model is told sets its pace.** single600 delivered 41 solves by 600 s. single1200 delivered only
   27 by 600 s, but 48 by 1200 s. This suggests a model that works to the deadline it sees (Parkinson's law). If true,
   a harness can announce a short deadline first, take the early result, and then give more time. Batch 8 tests this.
4. **Finish time is a weak selector here.** It separated right and wrong dones only at 900 s. The earlier offline
   evidence for it came from the same re-cut method that 3.3 shows to be biased.
5. **Limits.**
   - 20 tasks, one model, one benchmark family (Django). Intervals are about +-6 of 60.
   - These are dev tasks, used in earlier batches. The 59 fresh Django tasks stay unused for confirmation.
   - Both race attempts share one container CPU, /tmp and git refs. The measured cost was small (3.2).
   - The 3.3 to 3.6 tables are diagnostic and not frozen; they have no intervals.

## 5. Conclusion

- The race mechanics work: correct worktree isolation, fast kills, and lateness inside the target at 600 s.
- The race does not beat a single attempt with the same compute: race600 43, single1200 48 of 60. Frozen verdict:
  uncertain, with no case for a confirmatory run.
- The main finding is about pacing: the agent's speed follows the budget it is told (41 vs 27 solved by 600 s for a
  600 s and a 1200 s budget). This makes offline re-cuts biased, and it is the basis of the next design.
- Next: batch 8a measures, with saved snapshots at 300, 600 and 900 s, how much a 1200 s attempt has really delivered
  at each time. If it holds work back (V(600) of 35 or less), batch 8b tests a "contract": tell 600 s first, then
  extend to 1200 s.
