# qwen3.8: time budget told (H7) vs not told (H0) — updated 2026-10-26

Model `qwen3.8-flash-next`, 40-task subset × 5 attempts = 200 trials per run. Both arms stop at the same time budget:

- **hidden (H0):** stock terminus-2; the model is told nothing (`harness0-time<B>-attempt5`).
- **shown (H7):** the model is told the budget and sees a clock on every turn (`harness7-time<B>-attempt5`).

Score = harbor Mean (reward averaged over all 200 trials, partial credit included). CIs and paired differences are
bootstraps over the 40 tasks. Plots: `.claude-visuals/qwen38-time-budget-curve.svg` (score vs budget),
`.claude-visuals/qwen38-solved-vs-cost.svg` (solved trials vs total `cost_usd`, one point per run),
`.claude-visuals/qwen38-score-vs-cost.svg` (score vs total `cost_usd`, one point per run),
`.claude-visuals/qwen38-h0-vs-h7.svg` (each attempt, one circle per run), `.claude-visuals/qwen38-h0-vs-h7-means.svg`.

## Results by budget

| Budget | Arm | Score (95% CI) | Solved | Ran out of time | Tasks solved at least once | `cost_usd` / trial | `cost_usd` total | With prefix caching / trial | With prefix caching, total |
|---|---|---|---|---|---|---|---|---|---|
| 1200 s | hidden | 0.366 (0.242–0.497) | 69 of 200 | 79 of 200 | 20 of 40 | $0.0190 | $3.81 | $0.0077 | $1.54 |
| 1200 s | shown | 0.443 (0.311–0.578) | 81 of 200 | 57 of 200 | 22 of 40 | $0.0183 | $3.67 | $0.0077 | $1.54 |
| 1800 s | hidden | 0.451 (0.330–0.573) | 85 of 200 | 62 of 200 | 26 of 40 | $0.0283 | $5.67 | $0.0103 | $2.05 |
| 1800 s | shown | 0.489 (0.366–0.614) | 91 of 200 | 40 of 200 | 28 of 40 | $0.0230 | $4.61 | $0.0091 | $1.82 |
| 2400 s | hidden | 0.459 (0.325–0.595) | 87 of 200 | 59 of 200 | 22 of 40 | $0.0329 | $6.58 | $0.0117 | $2.35 |
| 2400 s | shown | 0.539 (0.420–0.659) | 99 of 200 | 35 of 200 | 28 of 40 | $0.0316 | $6.32 | $0.0116 | $2.31 |
| 3600 s | hidden | 0.461 (0.335–0.587) | 87 of 200 | 45 of 200 | 24 of 40 | $0.0533 | $10.66 | $0.0165 | $3.30 |
| 3600 s | shown | **0.571** (0.455–0.689) | 104 of 200 | 23 of 200 | 29 of 40 | $0.0454 | $9.09 | $0.0147 | $2.93 |
| 12000 s | hidden | 0.534 (0.412–0.657) | 95 of 200 | 16 of 200 | 27 of 40 | $0.1474 | $29.48 | $0.0337 | $6.73 |

Reference: stock H0 with no budget (ended by harbor's own 2400 s limit, Sep 23) scores 0.445, 84 of 200 solved, at $0.0302
`cost_usd` per trial ($6.04 total; $0.0110 and $2.20 with prefix caching). Totals are over the run's 200 trials.
2400 s is TUA-Bench's official limit.

## Told vs not told

| Budget | Shown − hidden (95% CI) | P(≤ 0) | Hard-stop equivalent (95% CI) |
|---|---|---|---|
| 1200 s | **+0.077** (+0.005 to +0.152) | 0.02 | +0.064 (−0.015 to +0.143), P 0.055 |
| 1800 s | +0.038 (−0.020 to +0.100) | 0.10 | +0.044 (−0.015 to +0.106) |
| 2400 s | **+0.080** (+0.017 to +0.148) | 0.01 | same (already a hard kill) |
| 3600 s | **+0.110** (+0.042 to +0.185) | 0.001 | +0.110 (+0.042 to +0.185) |

Other comparisons:

| Comparison | Difference (95% CI) | P(≤ 0) |
|---|---|---|
| gap at 3600 s − gap at 1800 s | +0.072 (−0.007 to +0.158) | 0.035 |
| shown 3600 s − shown 1800 s | **+0.082** (+0.025 to +0.147) | 0.002 |
| shown 3600 s − shown 2400 s | +0.033 (−0.010 to +0.077) | 0.07 |
| hidden 1800 s − hidden 1200 s | **+0.085** (+0.025 to +0.150) | 0.001 |
| hidden 3600 s − hidden 2400 s | +0.002 (−0.050 to +0.063) | 0.49 |
| hidden 12000 s − hidden 3600 s | **+0.073** (+0.010 to +0.140) | 0.013 |
| shown 3600 s − hidden 12000 s | +0.037 (−0.041 to +0.115) | 0.17 |

Re-running an identical config moved the score by 0.016 (H2), 0.012 (hidden 1800 s) and 0.027 (hidden 3600 s), so
differences inside about ±0.03 are noise; the CIs above are the real test.

## What we can conclude

1. **Telling the model its time budget helps:** +0.077 at 1200 s, +0.080 at 2400 s, +0.110 at 3600 s, all outside the
   noise. 1800 s is the exception: +0.038, inside the noise. The gain is largest at the loosest budget, but its growth from
   1800 s to 3600 s (+0.072, −0.007 to +0.158) is not clear of the noise.
2. **How: the clock makes long trials finish.** At 3600 s, of the trials still running after 20 minutes, 76 of 92 shown
   trials declare "done" at some point, against 38 of 83 hidden ones. Of the trials that run past 30 minutes, the hidden arm
   lets 45 of 71 run into the stop and finishes 26 (11 solve); the shown arm lets 23 of 68 run into it, finishes 45 itself,
   and 21 of those solve. Stopped trials almost never score (3 of the 45 hidden ones had any reward).
3. **The model reads the clock.** Shown runs mention time left, the budget or wrapping up in 73–102 of 200 trials (more at
   tighter budgets), and in
   most turns near the end of the budget (209 of 347 turns in the last quarter at 3600 s). Hidden runs almost never do
   (8–13 of 200 trials).
4. **Without the clock, time helps only slowly.** Hidden gains up to 30 minutes (+0.085 from 1200 to 1800 s), nothing from
   30 to 60 minutes (0.451, 0.459, 0.461), then creeps up: 0.534 at 12000 s (3.3 hours), +0.073 over hidden 3600 s. About
   0.02 of that is luck (the hidden model never sees its budget, so the two runs behave identically for the first hour, yet
   the 12000 s run was 0.023 ahead at minute 60) and about 0.05 is real: 10 of the 48 trials still running at 60 minutes
   solved by 3.3 hours (tasks 016, 025, 042, 088, 094, 100). 16 of 200 were still running at 12000 s, none solved.
5. **The clock is the cheap route.** Shown at 3600 s (0.571) is level with hidden at 12000 s (0.534; +0.037, inside the
   noise) at $0.0454 against $0.1474 `cost_usd` per trial ($9.09 against $29.48 for the whole run), with about half the agent time
   per trial.

## Would a faster server help H0?

The model's own generation is most of the agent time (median 9.0 of 10.5 minutes per trial in hidden 12000 s; about
16 tok/s), and H0 never sees the clock, so a faster server acts like a bigger budget. Re-timing the hidden 12000 s trials
with model time divided by k, and keeping a trial's reward only if it ended on its own within the budget (stopped trials get
0, so read the change along each row):

| Budget | ×1 | ×2 | ×4 | ×∞ |
|---|---|---|---|---|
| 1200 s | 0.361 | 0.429 | 0.446 | 0.474 |
| 2400 s | 0.441 | 0.459 | 0.479 | 0.512 |
| 3600 s | 0.459 | 0.474 | 0.509 | 0.527 |

A 2× faster server is worth about +0.07 at 1200 s and +0.02 at 2400 s. Nothing exceeds 0.527, the trials that end on their
own at all.

## Caveats

- One run per arm per budget, each on a different day. Server speed was the same (about 16 tok/s) and network dropouts were
  checked against vllmtop's record of the server.
- Both 1800 s arms are re-runs. Shown 1800 s is the Oct 23 run: an earlier run (Oct 11, `2026-10-11__06-00-37`) was
  retired because its attempts were uneven (19, 13, 14, 20 and 21 of 40 solved; chance P 0.009). Hidden 1800 s is the
  Oct 24 run: an earlier run (Oct 11–14, `2026-10-11__22-58-31`, 0.463) was retired because network dropouts forced 71 of
  its trials to be re-run and merged. The new hidden run had no dropouts and scores −0.012 (−0.065 to +0.040) against the
  old one, inside the noise. Hidden 12000 s is uneven (attempt scores .448 to .639, P 0.05).
- Hidden 3600 s is the Oct 25–26 re-run. The first run (Oct 15–16, `2026-10-15__15-17-05`, 0.434) is retired; the re-run
  scores +0.027 (−0.034 to +0.093) against it, inside the noise, and its attempts are ordinary (.481 · .381 · .450 · .543 ·
  .448, P 0.12). Its 10 stalled trials are long replies; vllmtop shows two short gaps (26 s, 36 s) that none of them ran into.
- **The stop differs by budget.** At 2400 s harbor kills the trial mid-turn (the official setting). At the other budgets
  the harness stops it after the turn under way finishes (about a minute later). The hard-stop column re-judges the
  soft-stopped trials that scored (trial list in `archive/budget-sweep-findings.md`); no conclusion changes.
- Errors count as 0: one tmux failure in hidden 12000 s (`109`) and one hidden 3600 s trial left without a reward file (`007`).

## Not run yet

- shown 12000 s (`harness7-time12000-attempt5`, config ready) — does the clock still add anything when time is plentiful?
- the 4800 s pair (`harness7-time4800-attempt5`, `harness0-time4800-attempt5`).

Older write-ups (Qwen3.6, other harnesses, cost and turn budgets, leaderboard, run tracker) are in `archive/`.
