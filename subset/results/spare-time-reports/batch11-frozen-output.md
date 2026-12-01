# Batch 11 report: H16 Settle simulated from per-turn snapshots (rule D120 k1), Claude Code + qwen3.8 through the time-budget proxy

Config `qwen38-flash-next/cc-fresh-full-turnsnap-time1200-rounds2`; rounds (finished job folders): 2 (2026-12-01__08-42-57, 2026-12-01__13-50-57); 118 trials on 59 tasks; trial errors 0; times 300, 600, 900, 1200 s.

## 1. Primary metrics (frozen)

| Metric | Value | Pass rule | Pass |
|---|---|---|---|
| 1. Losses: settled diff fails, final solved | 1 of 118 | 4 or fewer | yes |
| 2. Delivered AUC T - C (95% CI) | +17.5 (+12.5 to +22.8) per 118; +8.9 (+6.4 to +11.6) per 60 | lower bound above 0 | yes |
| 3. Stream-seconds T vs C | 88278 s vs 113313 s (T / C = 0.78) | T at most 0.80 x C | yes |
| 4. Settled diff passes, given the final is solved | 83 of 84 (0.99) | 0.90 or more | yes |

**Decision: Settle transfers.**

Room test for Design 5 (reported, not a test of Settle): unsettled and unsolved 12 of 118 (needs 24 of 118); mixed tasks (solved in some rounds, not all) 13 of 59 (needs 8 of 59): **Design 5 is not worth running**.

## 2. D(t): solved and ended by t + 10 s (x of n)

| Arm | D(300) | D(600) | D(900) | D(1200) | AUC |
|---|---|---|---|---|---|
| C (as run) | 5 | 20 | 36 | 101 | 40.5 |
| T (settle D120 k1) | 21 | 43 | 67 | 101 | 58.0 |

## 3. Secondary metrics (frozen)

| Metric | Value |
|---|---|
| Settled diff passes, given the final is solved | 83 of 84 (0.99; target 0.90 or more) |
| Solved at the end, T - C (95% CI) | +0.0 (-3.0 to +3.0) per 118; +0.0 (-1.5 to +1.5) per 60 (lower bound above -3 per 60 wanted) |
| Settled (fired) | 89 of 118 |
| Gains (settled diff passes, final fails) | 1 of 118 |
| Settled, then the normalised diff changed again | 15 of 89 |
| Settle deliverable graded: in a container / same as the final state / missing | 44 / 45 / 0 |
| Settle deliverables that did not apply | 0 |
| Stopped by the proxy's deadline (its stop reply in Claude Code's output) | 33 of 118 |

Losses: django__django-12039__jezmZuP (settled 460 s, ended 1005 s)

Gains: django__django-12276__Bwx2hoT (settled 256 s)

### V(t) of C: not measured (no fixed-time snapshots in batch 11)

### Unsolved trials of C, by cause

| Cause | Trials |
|---|---|
| infrastructure error | 0 of 17 |
| wrong done (ended by its own done) | 4 of 17 |
| never edited (empty normalised diff), reached the limit | 8 of 17 |
| still editing at the limit (last change less than D before the end) | 2 of 17 |
| settled wrong and ran to the limit | 1 of 17 |
| settled right, then broke it (gain) | 1 of 17 |
| other | 1 of 17 |

Other: django__django-15098__AoKKriA

Unsettled and unsolved: 12 of 118. Mixed tasks: 13 of 59.

### Host OOM stalls in the run window

- Window 2026-12-01 08:43:01 to 2026-12-01 18:42:36: 22 `invoked oom-killer` lines, at 10:30, 10:32, 11:36, 11:37, 11:40, 11:53, 11:56, 11:58, 12:01, 12:04, 12:07, 12:10, 12:12, 12:14, 12:27, 13:49. Trials running then (flagged, kept): 18 of 118: django__django-11490__WTRkRW7, django__django-11964__HXNwroF, django__django-12193__TysSe2g, django__django-12209__Wiozp2Y, django__django-12262__GZZHKwU, django__django-12965__QpVGxWL, django__django-13109__iXZZ9yF, django__django-13297__UkJkBD9, django__django-13410__3DzD34M, django__django-13569__7AVFe7Y, django__django-13658__4J4NJ55, django__django-13807__L8p554w, django__django-14034__F7ocwMx, django__django-14053__2xuwmfD, django__django-14140__X8su7fR, django__django-14349__uYsPeNf, django__django-14580__bLuEczj, django__django-14608__sGktHSy

### Per-turn snapshot overhead

| Item | Value |
|---|---|
| Trials with turn snapshots | 118 of 118 |
| Calls; files written | 2654; 315 |
| Timeouts; errors | 0; 0 |
| Trials with a timeout | 0 |
| Call s, median / P95 / max | 0.3 / 1.5 / 8.1 |
| Seconds per trial, median / P95 / max | 9.8 / 18.4 / 30.3 |
| All calls vs all stream-seconds of C | 1255 s of 113313 s |

