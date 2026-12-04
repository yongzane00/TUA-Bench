---
name: analyze-results
description: Analyse and compare finished TUA-Bench harbor runs — accuracy with confidence intervals, stratified S, leak-adjusted score, paired per-task differences against a baseline, time, turns, tokens, cost, waiting time and outcome mix. Use when the user asks to analyse results, compare harnesses (H0/H1/H2/H3...) or models, or asks whether a change helped.
---

# Analyse results

## Steps

1. Pick the runs. The first one is the baseline. Use `KEY=<model>/<variant>`; without a timestamp
   it resolves to the newest non-excluded run of that variant. Known runs are listed in CLAUDE.md.

2. Run in WSL with the repo venv (it imports the scoring helpers in `subset/tools/plot_harness_compare.py`):

   ```
   MSYS_NO_PATHCONV=1 wsl -e bash -lc 'cd ~/work/TUA-Bench && .venv/bin/python \
     /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/.claude/skills/analyze-results/analyze.py \
     H0=qwen38-flash-next/harness0-attempt5 H3=qwen38-flash-next/harness3-attempt5'
   ```

   Options: `--tasks` prints every task's per-run successes; `--include-excluded` allows excluded runs.
   Reading hundreds of trial folders over `/mnt/c` takes several minutes; run it in the background
   if it exceeds the tool timeout.

3. Update the shared plot, always this file (never a new one): `subset/results/harness-compare-accuracy-cost.svg`.
   Include every finished, non-excluded run so the plot stays the full picture, not just the runs compared:

   ```
   MSYS_NO_PATHCONV=1 wsl -e bash -c 'J=<jobs root>; cd /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench && \
     python3 subset/tools/plot_attempts.py subset/results/harness-compare-accuracy-cost.svg \
     "qwen38|H0|$J/qwen38-flash-next/harness0-attempt5/<ts>" "qwen36|H0|$J/qwen36-35b-a3b/harness0-attempt5/<ts>" ...'
   ```

   Encoding (the user's spec): small marks = each attempt 1–5 as its own run; translucent circle = the
   smallest circle holding that run's five attempt marks, with a + at all five pooled; color = harness,
   shape = model (circle qwen38, diamond qwen36); the run circle is always a circle. New models or harnesses need an entry in `PRICE` / `MODEL_NAME` / `HARNESS_NAME` /
   `COLOR` in the script. `--from-json` re-draws from the saved `.json` without re-reading the runs.
   Then redraw the means-only companion from the same data (one solid mark per run, same colors and shapes):
   `python3 subset/tools/plot_attempts.py subset/results/harness-compare-mean-accuracy-cost.svg --means subset/results/harness-compare-accuracy-cost.json`.
   Render both (Edge headless `--screenshot`) and look at them before reporting.

4. Save the findings in `subset/results/` (Windows copy, mirror to WSL): update `leaderboard.md`
   (one row per finished run; same columns as now) and add or update a findings note for the comparison.

5. Report, diagram first, then plain words:
   - score (harbor Mean) table with 95% CIs, then the paired difference vs baseline with its CI.
     Say plainly when a difference is inside the noise: two identical qwen3.8 H2 runs differed by
     about 0.016, and per-task swings of 2 of 5 attempts happen between identical runs.
   - what changed mechanically (time, waiting, turns, tokens, timeouts) — often the real effect
   - per-task movers only if they tell a story; check them against the other runs first
   - a one-line bottom line and, if useful, the next experiment

## Rules

- **Exclude `jobs/qwen38-flash-next/harness2-attempt5/2026-09-29__17-27-49`** (accidental H2 re-run)
  unless the user explicitly asks to include it. The script enforces this.
- **Exclude `jobs/qwen38-flash-next/harness7-time1800-attempt5/2026-10-11__06-00-37`** (retired 2026-10-24: uneven
  attempts; replaced by `2026-10-23__09-25-02`). The script enforces this too.
- **Exclude `jobs/qwen38-flash-next/harness0-time1800-attempt5/2026-10-11__22-58-31`** (retired 2026-10-25: network
  dropouts, 71 merged re-run trials; replaced by `2026-10-24__11-36-12`). The script enforces this too.
- Ignore `jobs/qwen36-35b-a3b/aborted/`.
- **The score is harbor's Mean** (the user's choice): the reward averaged over every trial, partial
  credit included, a missing reward counted as 0 — the number harbor prints at the end of a run.
  Report "reward == 1" (fully solved) only as a secondary column. Stratified S re-weights reward to the
  120-task difficulty mix. Leak-adjusted counts trials that ran `chrome_state.py solved` as 0.
- Compare runs of different models only with the protocol differences stated (qwen36 has a
  262K context and a 32,768-token output cap; qwen3.8 runs had neither cap).
- Cost is a proxy from each run's `model_info` prices; cached prompt tokens are charged at the full
  input price.
