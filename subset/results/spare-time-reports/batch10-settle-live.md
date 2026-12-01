# Batch 10 report: a live Settle stop behaves as the simulation predicts

Date: 2026-12-01. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 10" (committed before any trial, `db2ec68`).
Harbor: branch `time-aware-plugin`, commit `fa439d0f` (v29, live `settle_stop`). Report script:
`subset/tools/settle_live_report.py`; its output: `batch10-frozen-output.md`. Earlier: `batch9-settle-fresh.md`.

## 1. Problem

Batch 9 confirmed H16 "Settle" on 59 fresh tasks, but its Settle arm was simulated. The model never sees the rule,
so the attempt is the same as the control up to the stop. A reader can still ask whether a real stop behaves the same:

- Does the stop land on time, even during a long command?
- Does the harness clean up (stop the command, save the diff) without losing the fix?
- Does the solved count match the simulation?

## 2. Method

### 2.1 Live stop

Harbor v29 adds `settle_stop` to the H7 agent. After each turn it saves the repo diff (as in batch 9). When the
normalised source diff is non-empty and unchanged for at least 120 s and 1 turn (rule D120 k1, frozen in batch 9),
the harness stops the attempt with its existing hard-stop path: Ctrl-C, a process listing, the saved diff. The model
is told nothing.

### 2.2 Design

| Item | Value |
|---|---|
| Agent, model | terminus-2 with H7 (shown clock, 1200 s), qwen3.8-flash-next, self-hosted, serving only this study |
| Tasks | The 20 Django dev tasks of batch 8a |
| Size | 2 rounds x 20 tasks = 40 trials, 4 at once, quiet start |
| Reference | Batch 8a single-snap arm (same agent and tasks), Settle simulated with the same rule: 40 of 60 solved, 26.7 per 40 |

### 2.3 Frozen pass rules

| Rule | Pass |
|---|---|
| 1. Solved at the end | within +-5 of 26.7 of 40 |
| 2. Settled-pass rate (solved / settle-stopped) | 0.68 to 0.88 (8a simulated: 32 of 41) |
| 3. P95 delivery lateness of settle stops | 5 s or less |
| 4. Settle stops that leave a foreground process | 0 |

All four pass: "live Settle behaves as simulated".

## 3. Findings

40 trials, 0 errors, no out-of-memory stall in the run window.

### 3.1 Frozen rules

| Rule | Result | Pass |
|---|---|---|
| 1. Solved at the end | 29 of 40 (reference 26.7) | yes |
| 2. Settled-pass rate | 28 of 32 (0.88) | yes |
| 3. P95 lateness of settle stops | 0.2 s (max 1.0 s) | yes |
| 4. Foreground processes left | 0 of 32 | yes |

**Verdict by the frozen rule: live Settle behaves as simulated.**

### 3.2 How trials ended

| Item | Value |
|---|---|
| Ended by settle / own "done" / time limit | 32 / 1 / 7 |
| Settle time, median / P95 | 372 / 904 s |
| Trial end minus settle time (stop and cleanup), median / P95 / max | 1.6 / 3.2 / 4.1 s |
| Turn snapshot calls; timeouts; errors | 330; 0; 0 |

Settle ended 32 of 40 trials. Only 1 trial reached its own "done" first: the rule fires before the agent declares.

### 3.3 Comparison with batch 8a (different runs, descriptive)

| Arm (per 40 trials) | D(300) | D(600) | D(900) | D(1200) | AUC |
|---|---|---|---|---|---|
| Batch 10, live Settle | 15 | 21 | 26 | 29 | 22.8 |
| Batch 8a, simulated Settle | 16.0 | 23.3 | 24.0 | 26.7 | 22.5 |
| Batch 8a, control as run | 4.7 | 14.0 | 20.7 | 27.3 | 16.7 |

D(t) = solved and ended by t.

| Comparison (paired over the 20 tasks) | AUC difference per 40 (95% CI) |
|---|---|
| Live Settle - 8a simulated Settle | +0.3 (-3.1 to +3.8) |
| Live Settle - 8a control | +6.1 (+2.8 to +9.3) |

| Stream-seconds (per 40 trials) | Value |
|---|---|
| Live Settle | 23777 s |
| 8a simulated Settle | 21948 s |
| 8a control as run | 29837 s |

## 4. Discussion

1. **The simulation is faithful.** The live curve matches the simulated one (AUC +0.3, -3.1 to +3.8). So the batch 9
   result, which used simulation, describes what a deployed Settle does.
2. **The stop is fast and clean.** Delivery lateness has a P95 of 0.2 s, and cleanup ends within 4.1 s of the
   settle point. No stop left a running command. The self-test case of 27.2 s cleanup under a 26-worker test run did
   not happen in real trials.
3. **Live stream-seconds are higher than simulated** (23777 vs 21948 s per 40, ratio 0.80 vs 0.74 of control). One
   cause is the extra 1.6 s per stop for cleanup. Another is run-to-run noise: the control is a different run. The
   batch 9 ratio (0.63) used the same trials for both arms and is the better estimate.
4. **Limits.**
   - 40 trials on 20 dev tasks, compared with a different run (batch 8a), so the comparisons are descriptive.
   - Rule 2's band (0.68 to 0.88) is wide; the result sits at its upper edge, 0.88.

## 5. Conclusion

- The frozen verdict is "live Settle behaves as simulated": 29 of 40 solved (predicted 26.7), settled-pass rate 28 of
  32, P95 lateness 0.2 s, 0 processes left.
- This removes the main objection to batch 9: a real stop gives the same curve as the simulated one.
- Next: batch 11 (Claude Code through the proxy, 59 fresh tasks, Settle simulated), running now.
