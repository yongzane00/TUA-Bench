# Batch 9 report: H16 Settle simulated from per-turn snapshots (rule D120 k1)

Config `qwen38-flash-next/swe-fresh-single-turnsnap-time1200-rounds2`; rounds (finished job folders): 2 (2026-11-30__20-48-36, 2026-12-01__00-58-24); 118 trials on 59 tasks; trial errors 0; times 300, 600, 900, 1200 s.

## 1. Primary metrics (frozen)

| Metric | Value | Pass rule | Pass |
|---|---|---|---|
| 1. Losses: settled diff fails, final solved | 2 of 118 | 4 or fewer | yes |
| 2. Delivered AUC T - C (95% CI) | +23.8 (+17.8 to +29.8) per 118; +12.1 (+9.0 to +15.1) per 60 | lower bound above 0 | yes |
| 3. Stream-seconds T vs C | 61886 s vs 98624 s (T / C = 0.63) | T at most 0.80 x C | yes |

**Decision: Settle confirmed.**

Room test for Design 5 (reported, not a test of Settle): unsettled and unsolved 11 of 118 (needs 24 of 118); mixed tasks (solved in some rounds, not all) 8 of 59 (needs 8 of 59): **Design 5 is not worth running**.

## 2. D(t): solved and ended by t + 10 s (x of n)

| Arm | D(300) | D(600) | D(900) | D(1200) | AUC |
|---|---|---|---|---|---|
| C (as run) | 9 | 30 | 55 | 94 | 47.0 |
| T (settle D120 k1) | 37 | 69 | 84 | 93 | 70.8 |

## 3. Secondary metrics (frozen)

| Metric | Value |
|---|---|
| Settled diff passes, given the final is solved | 86 of 88 (0.98; target 0.90 or more) |
| Solved at the end, T - C (95% CI) | -1.0 (-6.0 to +3.0) per 118; -0.5 (-3.1 to +1.5) per 60 (lower bound above -3 per 60 wanted) |
| Settled (fired) | 101 of 118 |
| Gains (settled diff passes, final fails) | 1 of 118 |
| Settled, then the normalised diff changed again | 17 of 101 |
| Settle deliverable graded: in a container / same as the final state / missing | 39 / 62 / 0 |
| Settle deliverables that did not apply | 0 |

Losses: django__django-14493__GHhKfQa (settled 215 s, ended 932 s), django__django-14493__DuxPoB9 (settled 276 s, ended 1160 s)

Gains: django__django-14053__UGcDmVV (settled 695 s)

### V(t) of C: anytime value with the fixed-time snapshots (as batch 8a)

| V(300) | V(600) | V(900) | V(1200) |
|---|---|---|---|
| 61 of 118 | 79 of 118 | 93 of 118 | 94 of 118 |

| t | Running at t + 10 s | Graded 1 | Graded 0 | Empty | Apply failed | Missing | Regressions (1, final < 1) |
|---|---|---|---|---|---|---|---|
| 300 | 109 | 52 | 12 | 45 | 0 | 0 | 0 |
| 600 | 85 | 49 | 11 | 24 | 1 | 0 | 1 |
| 900 | 57 | 38 | 6 | 13 | 0 | 0 | 1 |

### Unsolved trials of C, by cause

| Cause | Trials |
|---|---|
| infrastructure error | 0 of 24 |
| wrong done (ended by its own done) | 13 of 24 |
| never edited (empty normalised diff), reached the limit | 6 of 24 |
| still editing at the limit (last change less than D before the end) | 1 of 24 |
| settled wrong and ran to the limit | 2 of 24 |
| settled right, then broke it (gain) | 1 of 24 |
| other | 1 of 24 |

Other: django__django-15098__TusQDbx

Unsettled and unsolved: 11 of 118. Mixed tasks: 8 of 59.

### Host OOM stalls in the run window

- Window 2026-11-30 20:48:41 to 2026-12-01 04:53:10: no `invoked oom-killer` line in the kernel log.

### Per-turn snapshot overhead

| Item | Value |
|---|---|
| Trials with turn snapshots | 118 of 118 |
| Calls; files written | 1855; 234 |
| Timeouts; errors | 2; 0 |
| Trials with a timeout | 1 |
| Call s, median / P95 / max | 0.2 / 1.0 / 21.6 |
| Seconds per trial, median / P95 / max | 4.7 / 9.8 / 79.9 |
| All calls vs all stream-seconds of C | 678 s of 98624 s |

### Cross-check: keystroke classifier (settle_offline) vs the exact settle point

| Both fired | Exact only | Classifier only | Neither | |s classifier - s exact|, median / max |
|---|---|---|---|---|
| 100 | 1 | 0 | 17 | 0.0 / 187.9 |

