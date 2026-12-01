# Batch 11 report: Settle transfers to a second agent (Claude Code)

Date: 2026-12-01. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 11" (committed before any trial, `db2ec68`).
Harbor: branch `time-aware-plugin`, commit `1e6baa82` (v30, `ClaudeCodeSnap`). Report script:
`subset/tools/settle_report.py --batch 11`; its output: `batch11-frozen-output.md`. Earlier: `batch9-settle-fresh.md`,
`batch10-settle-live.md`.

## 1. Problem

Batches 9 and 10 showed that H16 "Settle" works for one agent, terminus-2. A stop rule that only works for one agent
is a property of that agent, not a general method. Claude Code is a different agent:

- it makes many small tool calls instead of a few large turns;
- in batches 4 and 5 it ran its own checks more often, so it could settle later or change its fix after a pause.

Batch 11 asks: with the rule frozen and not retuned, is the Settle stop still safe for Claude Code, and does it still
deliver sooner with less server time?

## 2. Method

### 2.1 Agent and simulation

| Item | Value |
|---|---|
| Agent | Claude Code 2.1.322 (harbor `claude-code`, no code change), WebFetch and WebSearch off |
| Model | qwen3.8-flash-next, self-hosted, through the time-budget proxy (batch 5 full-arm settings, 1200 s budget) |
| Tasks | The 59 fresh Django tasks of batch 9; nothing was tuned on them for Claude Code |
| Size | 2 rounds x 59 tasks = 118 trials, 4 at once, quiet start |
| Snapshots | Harbor v30 reads Claude Code's output stream on the host and saves the repo diff after new tool results |
| Arm C | The attempt as run |
| Arm T | The same attempt, cut at its settle point (rule D120 k1, as batch 9); the settled diff is graded in a fresh container |

The model never sees the rule, so T is exact up to the stop (batch 10 showed a live stop matches the simulation for
terminus-2).

### 2.2 Frozen pass rules

| Primary | Pass rule |
|---|---|
| 1. Losses: the settled diff fails, the full attempt ends solved | 4 or fewer of 118 |
| 2. Delivered AUC, T - C (paired bootstrap over 59 tasks) | 95% lower bound above 0 |
| 3. Stream-seconds | T at most 0.80 x C |
| 4. Settled diff passes, given the full attempt ends solved | 0.90 or more |

All four pass: "Settle transfers". Primary 1 or 4 fails: "does not transfer".

## 3. Findings

118 trials, 0 errors.

### 3.1 Primary result

| Primary | Result | Pass |
|---|---|---|
| 1. Losses | 1 of 118 | yes |
| 2. Delivered AUC, T - C | +17.5 (+12.5 to +22.8) of 118 | yes |
| 3. Stream-seconds | T 88278 s vs C 113313 s (0.78) | yes |
| 4. Settled-pass given solved | 83 of 84 (0.99) | yes |

**Verdict by the frozen rule: Settle transfers to Claude Code.**

### 3.2 Solved results delivered over time

| Arm | D(300) | D(600) | D(900) | D(1200) | AUC |
|---|---|---|---|---|---|
| C (as run) | 5 | 20 | 36 | 101 | 40.5 |
| T (Settle) | 21 | 43 | 67 | 101 | 58.0 |

Solved at the end, T - C: +0 (-3 to +3) of 118.

### 3.3 Comparison with terminus-2 (batch 9, same 59 tasks, same rule)

| Item (of 118) | terminus-2 (batch 9) | Claude Code (batch 11) |
|---|---|---|
| Solved at the end, C | 94 | 101 |
| Settle fired | 101 | 89 |
| Losses | 2 | 1 |
| Settled-pass given solved | 86 of 88 | 83 of 84 |
| AUC gain T - C | +23.8 | +17.5 |
| D(600), C vs T | 30 vs 69 | 20 vs 43 |
| Stream-seconds T / C | 0.63 | 0.78 |
| Settled, then the diff changed again | 17 of 101 | 15 of 89 |

### 3.4 Other results

| Item | Value |
|---|---|
| Gains (settled diff passes, final fails) | 1 of 118 |
| Stopped by the proxy's deadline | 33 of 118 |
| Snapshot calls; timeouts; errors | 2654; 0; 0 |
| Snapshot call time, median / P95 | 0.3 / 1.5 s |
| All snapshot calls vs stream-seconds of C | 1255 s of 113313 s |
| Unsolved trials of C | 17 of 118: 8 never edited, 4 wrong done, 2 still editing, 3 other |
| Room test (unsettled and unsolved) | 12 of 118 (needed 24): Design 5 not worth running |

The one loss: django-12039, settled at 460 s, ended at 1005 s.

### 3.5 Host out-of-memory stalls

The kernel log has 22 out-of-memory events between 10:30 and 13:49, from processes outside this study. 18 of 118
trials ran during them. They are flagged and kept, as the frozen plan says. A stall pauses every process on the host,
so it slows both arms of a trial in the same way. It can delay a snapshot, which makes a settle point later, not
earlier. So the stalls can only make T look worse. The loss and the gain trials are not among the 18.

## 4. Discussion

1. **The rule carries over without retuning.** The same 120 s quiet period works for an agent with a different
   action style. The safety numbers are as good as for terminus-2 (1 loss, 83 of 84 settled-pass).
2. **The saving is smaller.** Stream-seconds fall to 0.78 of C (terminus-2: 0.63), close to the 0.80 limit. Settle
   fires less often (89 vs 101 of 118). A likely cause (not measured here): Claude Code ends by itself sooner after
   its fix is stable, so less of its time is spare.
3. **Claude Code is a stronger baseline.** It solves 101 of 118 vs 94 for terminus-2, and fewer of its failures are
   wrong dones (4 vs 13). Its main failure is never editing a file (8 of 17).
4. **Spare time into more solves is still not available.** As in batch 9, the end count does not change and the
   room test fails. Settle turns spare time into earlier delivery and lower server cost, not into extra solves.
5. **Limits.**
   - T is simulated; the live check (batch 10) was for terminus-2 only.
   - One model and one task family. The second benchmark (TUA, batch 12) is running now.
   - 18 of 118 trials ran during host stalls (Section 3.5).

## 5. Conclusion

- The frozen verdict is "Settle transfers": 1 loss of 118, delivered AUC +17.5 (+12.5 to +22.8), 0.78 of the server
  time, settled-pass 83 of 84.
- With Claude Code, Settle delivers 43 solved results by 600 s instead of 20, with the same end count (101 vs 101).
- The saving is smaller than for terminus-2 (0.78 vs 0.63 of server time), because Claude Code has less spare time.
- Two agents now pass. Next: batch 12, Settle on the TUA desktop tasks with a state hash instead of a code diff.
