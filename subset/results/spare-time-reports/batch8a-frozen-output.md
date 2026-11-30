# Batch 8a report (anytime value)

Rounds: single 3 (60 trials), hidden 3 (60 trials)

## 1. V(t): solved by t, counting graded snapshots of running trials (x of n)

| Arm | Trials | V(300) | V(600) | V(900) | V(1200) | AUC |
|---|---|---|---|---|---|---|
| single | 60 | 31 | 38 | 40 | 41 | 37.5 |
| hidden | 60 | 36 | 39 | 41 | 45 | 40.2 |
| single600 (batch 7) | 60 | - | 41 | - | - | - |

## 2. Comparisons (difference of x of 60, 95% CI)

| Comparison | Difference (95% CI) |
|---|---|
| AUC hidden - single | +2.7 (-2.3 to +8.2) |
| V(300) hidden - single | +5.0 (+0.0 to +11.0) |
| V(600) hidden - single | +1.0 (-7.0 to +9.0) |
| V(900) hidden - single | +1.0 (-4.0 to +6.0) |
| V(1200) hidden - single | +4.0 (-2.0 to +11.0) |

## 3. Frozen decision

- single-snap graded V(600) = 38 of 60 (reference: batch 7 single600 41 of 60): no pacing: skip 8b (lead: snapshots as interruptibility, deliver then improve)
- hidden AUC - single AUC = +2.7: below 3

## 4. Declaration-only profile (ended by a confirmed done by t + 10 s with reward 1)

| Arm | by 300 s | by 600 s | by 900 s | by 1200 s |
|---|---|---|---|---|
| single | 7 | 21 | 31 | 36 |
| hidden | 12 | 26 | 36 | 36 |
| single600 (batch 7) | 10 | 32 | 32 | 32 |

## 5. Snapshots: graded outcome of trials still running, regressions

| Arm | t | Running | Graded 1 | Graded 0 | Empty | Apply failed | Missing | Regressions (1, final < 1) |
|---|---|---|---|---|---|---|---|---|
| single | 300 | 51 | 24 | 3 | 24 | 0 | 0 | 0 |
| single | 600 | 34 | 17 | 5 | 12 | 0 | 0 | 0 |
| single | 900 | 24 | 9 | 6 | 9 | 0 | 0 | 0 |
| hidden | 300 | 45 | 24 | 5 | 16 | 0 | 0 | 0 |
| hidden | 600 | 29 | 13 | 5 | 11 | 0 | 0 | 0 |
| hidden | 900 | 19 | 5 | 5 | 9 | 0 | 0 | 0 |

## 6. Mechanics: snapshot calls, dones, lateness

| Arm | Snapshot calls | Errors | Cancelled | Lateness s, median / P95 / max | Call s, median / P95 / max | Wrong dones | Reached limit | Delivery lateness s, median / P95 / max | Trial errors |
|---|---|---|---|---|---|---|---|---|---|
| single | 112 | 0 | 1 | 0.0 / 0.7 / 162.4 | 1.0 / 4.3 / 10.2 | 7 of 43 | 17 | 1.6 / 5.4 / 8.8 | 0 |
| hidden | 94 | 0 | 0 | 0.0 / 0.6 / 105.7 | 1.0 / 6.0 / 45.3 | 5 of 41 | 19 | 2.1 / 6.7 / 25.8 | 0 |

