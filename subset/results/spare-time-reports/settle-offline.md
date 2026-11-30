# H16 "Settle": offline check on batch 8a, with batch 7 as the hold-out

Date: 2026-11-30. Study: spare time into better results (`subset/results/spare-time-log.md`).
Script: `subset/tools/settle_offline.py` (read only; its full output is in the appendix). Previous reports:
`batch8a-snapshots.md`, `batch7-race.md`. No trial was run for this check.

## 1. Question

Batch 8a found that 24 of 60 trials per arm have a correct fix on disk at 300 s, but keep working for a median of
about 300 s before "done". H16 "Settle" would stop such a trial without the hidden tests:

- Between turns, the harness reads the repo diff (tracked files, test files excluded).
- "Settled" = the diff is non-empty and unchanged for at least D seconds and at least k turns. Optional: the agent's
  last own test command (at or after the last edit) printed success ("+test" below).
- Then a hard stop. The settled diff is the deliverable. The model sees nothing new.
- Trials that do not settle by 1200 s get an extension of E seconds.

Fable's gate: do not run if precision < 0.85 or losses > 3 of 60.

## 2. Method

- Turns come from `agent/trajectory.json`. A turn's commands run in [end of the previous turn + reply time, end of
  the turn], on the budget clock (step time minus `agent_execution.started_at`; it equals the "[Time N" meter).
- Each turn's keystrokes are classified. Edit = can change a tracked non-test file: `sed -i`, `perl -i`, Python that
  writes files (heredoc, `-c`, or a script written earlier by a heredoc and run later), redirection or `tee` into the
  repo, `git checkout/stash/restore/apply/reset --hard`, `patch`, `cp`, `mv`, `rm`, editors, `makemigrations`.
  Targets in `/tmp` or test files, `git apply --check`, and a `git stash` with its `pop` in the same command are not
  edits.
- Repo states are known only at the snapshots (300 / 600 / 900 s) and at the end (`agent/final.diff`). A snapshot
  taken during a `git stash` command is left out (it shows a temporary tree).
- Settle time s = the end of the first turn j after the last edit e with no edit in between, end(j) - end(e) >= D and
  j - e >= k, before the trial ended. The deliverable is the repo after edit e. Its grade is known if a graded state
  (snapshot or final) lies between edit e and the next edit. Else it is "unknown".
- Precision = deliverable passes / fired with a known grade. Loss = deliverable fails, final solved. Gain = deliverable
  passes, final unsolved.
- T = C with the settle stop, no extension. D(t) = solved and ended by t + 10 s; at 1200 s every trial counts. AUC =
  mean of D(300), D(600), D(900), D(1200). CIs: paired bootstrap over the 20 tasks (`gap_ci`, 4000 resamples, seed 0).

## 3. Classifier check

| Set | Trials | Edit turns | Diff changed, no edit between (miss) | Diff same, an edit turn wholly between (extra) |
|---|---|---|---|---|
| 8a single | 60 | 95 | 0 of 63 | 9 of 105 |
| 8a hidden | 60 | 96 | 0 of 63 | 5 of 91 |
| batch 7 single1200 | 60 | 97 | 0 of 59 | 0 of 1 |
| batch 7 single900 | 60 | 95 | 0 of 59 | 0 of 1 |

- The first version missed 21 of 126 changes. The causes were Python scripts written to `/tmp` and run later, `cd`
  inside the same command, and a `git stash` that the snapshot caught. After the fixes: 0 misses.
- The extras are edits that do not change the normalised diff: no-op `sed`, an edit and its undo, `git stash` / `git
  stash pop` in two turns. They make the simulated settle later, so the simulation is conservative there.
- Batch 7 has no snapshots. There, the check is weak: it only tests "some edit before a non-empty final diff".

## 4. Rule grid: results

No rule passes the gate. Precision is 0.77 to 0.82 for every rule without "+test" in both arms, and at most 0.82 in
the hidden arm with "+test" (0 of 24 rules pass).

The misses of precision are almost all wrong fixes that the agent also delivers at the end. When the final is solved,
the settled deliverable passes in nearly all cases.

| Rule | Arm | Fired | Precision | Passes when the final is solved | Fired, final fails | Losses | Gains | Unknown | Banked s | AUC T - C (95% CI) | AUC, unknown = 0 | End T - C (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D120 k1 | single | 41 | 0.78 | 32 of 33 | 8 | 1 | 0 | 0 | 11834 | +8.8 (+5.2 to +12.5) | +8.8 | -1 (-3 to 0) |
| D120 k1 | hidden | 49 | 0.78 | 36 of 37 | 9 | 1 | 0 | 3 | 14221 | +8.0 (+4.2 to +12.0) | +6.2 | -1 (-3 to 0) |
| D90 k3 | single | 42 | 0.80 | 33 of 34 | 7 | 1 | 0 | 1 | 11808 | +8.8 (+5.2 to +12.5) | +7.8 | -1 (-3 to 0) |
| D90 k3 | hidden | 47 | 0.80 | 36 of 37 | 8 | 1 | 0 | 2 | 13745 | +7.5 (+3.8 to +11.5) | +6.5 | -1 (-3 to 0) |
| D120 k3 | single | 36 | 0.81 | 29 of 30 | 6 | 1 | 0 | 0 | 10369 | +8.0 (+4.8 to +11.2) | +8.0 | -1 (-3 to 0) |
| D120 k3 | hidden | 45 | 0.77 | 34 of 35 | 9 | 1 | 0 | 1 | 12740 | +7.2 (+3.5 to +11.5) | +6.2 | -1 (-3 to 0) |
| D180 k3 +test | single | 17 | 0.88 | 15 of 15 | 2 | 0 | 0 | 0 | 3262 | +2.2 (+1.0 to +3.5) | +2.2 | 0 |
| D180 k3 +test | hidden | 10 | 0.80 | 8 of 9 | 1 | 1 | 0 | 0 | 2259 | +0.5 (-0.5 to +1.5) | +0.5 | -1 (-3 to 0) |

D120 k2 gives the same counts as D120 k1 (banked s 11711 / 13925).

D(t) of the top rule (D120 k1), x of 60 at 300 / 600 / 900 / 1200 s:

| Arm | C actual | T (settle stop) |
|---|---|---|
| single | 7 / 21 / 31 / 41 | 24 / 35 / 36 / 40 |
| hidden | 12 / 26 / 36 / 45 | 29 / 37 / 41 / 44 |

- The losses are the same 2 trials for every rule: `django-11206__3HV5v2c` (single: settled at 139 s, fixed later,
  ended 1131 s) and `django-11149__4vrRpuf` (hidden: settled at 424 to 582 s, solved at the 1200 s limit). In both,
  the agent left a partial fix unchanged for D seconds or more, then improved it.
- Gains: 0 for every rule. 8a had 0 regressions, so a settle stop cannot rescue a lost fix here.
- The AUC gain is large (+7 to +9 of 60 per arm) because fired trials end a mean of about 290 s sooner (banked s / fired). The end count drops by
  1 per arm.
- Unknown grades are few for D >= 90 (0 to 3 per arm). The "unknown = 0" column is the pessimistic bound.
- "+test" makes the stop rare (10 to 31 fired) and removes most of the gain. Its own-test parse ("OK", "N passed", no
  "FAILED" / "Error") is a coarse proxy.

## 5. Trials that do not settle, and the extension E

| Rule | Arm | Reached the limit | Not settled | Of these solved | Still editing (last edit < D before the limit) | Quiet but not fired | No edit at all | E = banked s / not settled |
|---|---|---|---|---|---|---|---|---|
| D120 k1 | single | 17 | 10 | 1 | 1 | 3 | 6 | 1183 |
| D120 k1 | hidden | 19 | 6 | 1 | 1 | 1 | 4 | 2370 |
| D90 k3 | single | 17 | 13 | 3 | 1 | 6 | 6 | 908 |
| D90 k3 | hidden | 19 | 9 | 4 | 3 | 2 | 4 | 1527 |

- E for equal stream-seconds is 900 to 2400 s per unsettled trial. The banked time is much larger than the time the
  unsettled trials could use.
- 10 of the 36 limit trials have no edit at all and an empty final diff. They made only 3 to 12 turns in 1200 s (long
  replies). More time is unlikely to rescue them.
- Upper bound for the extension gain: the unsettled, unsolved trials, 9 (single) and 5 (hidden) of 60 for D120 k1.
  Batch 7 marginals (600 to 900 s: +5; 900 to 1200 s: +2 of 60, for all trials) suggest +1 or +2 of 60 per 300 s.
  That is about the size of the loss (-1 per arm).

## 6. Batch 7 hold-out

Batch 7 single1200 / single900 have no snapshots. So a settled deliverable is graded only when no edit follows it
(then it equals the final).

| Rule | Set | Solved | Fired | No later edit: final solved | Edit after the settle point | Of these final solved (possible loss) | Banked s |
|---|---|---|---|---|---|---|---|
| D120 k1 | single1200 | 48 of 60 | 50 | 28 of 36 | 14 | 12 of 14 | 15014 |
| D120 k1 | single900 | 46 of 60 | 52 | 30 of 43 | 9 | 9 of 9 | 13622 |
| D90 k3 | single1200 | 48 of 60 | 51 | 30 of 38 | 13 | 11 of 13 | 14464 |
| D90 k3 | single900 | 46 of 60 | 53 | 30 of 43 | 10 | 10 of 10 | 13357 |
| D120 k3 | single1200 | 48 of 60 | 49 | 29 of 37 | 12 | 10 of 12 | 13717 |
| D180 k3 +test | single1200 | 48 of 60 | 18 | 13 of 15 | 3 | 3 of 3 | 3749 |

For comparison, in 8a (D120 k1) an edit followed the settle point in 10 (single) and 11 (hidden) fired trials. There,
the settled deliverable passed in 8 of 10 and 7 of 8 with a known grade.

- Batch 7 has the same rate of "edit after settle" as 8a (9 to 14 of about 50 fired). Almost all of these trials end
  solved.
- If the 8a pass rate (15 of 18) holds, the expected losses are about 2 (single1200) and 1 to 2 (single900) of 60.
  The worst case is 12 and 9 of 60. This cannot be resolved without snapshots.

## 7. Decision

**No-go by Fable's criterion.** No rule reaches precision 0.85 in both arms (0 of 24 rules).

| Item | Result |
|---|---|
| Precision, best rule without "+test" | 0.77 to 0.82 per arm |
| Losses in 8a | 1 of 60 per arm (passes the loss gate) |
| Losses in batch 7, expected / worst case | about 1 to 2 / up to 12 of 60 |
| AUC gain (8a, D120 k1) | +8.8 and +8.0 of 60, CIs above 0 |
| End count change | -1 of 60 per arm |
| Extension gain, upper bound | 5 to 9 of 60; likely +1 to +2 |

Notes on the decision:

1. The precision gate mixes two things. About 1 in 5 settled diffs is a wrong fix that the agent also delivers at the
   end. Stopping those trials costs nothing. Among trials that end solved, the settled diff passes in 68 of 70
   (pooled, D120 k1). A gate on "passes when the final is solved" or on losses alone would pass in 8a.
2. The rule is chosen on the same 8a data that it is scored on. This is optimistic. Batch 7 gives the same rate of
   edits after the settle point, but it cannot grade those deliverables.
3. The likely result of a run: a higher delivered AUC (trials end sooner), an end count 1 lower per arm, and an
   extension that gives back about the same. The question for Fable is whether earlier delivery with no end gain is
   worth a run. If yes, the gate needs a new precision definition first, and batch 7-style trials need snapshots so
   that the losses can be graded.

## 8. Discussion

1. **Settle is an early-delivery result, not a "more solves" result.** It ends solved trials about 200 s sooner on
   average (11834 s saved over 60 trials) and loses about 1 of 60. It does not add solves.
2. **The saved time has nowhere useful to go on these 20 tasks.** Only 9 (shown) and 5 (hidden) of 60 trials are
   unsettled and unsolved at the limit. 10 of the 36 trials at the limit never edited a file. One more fresh attempt
   gives the same diff in 27 of 44 races (batch 7). The ceiling for any reuse of the time is below the noise (+-6).
3. **The original precision gate was the wrong measure.** The right question is whether the stop loses a solve. By
   that measure (68 of 70 settled diffs pass when the final passes), the rule is safe in 8a.
4. **Novelty.** Measuring the gap between "solved" and "stopped" is already in Termination Lag (arXiv 2611.14960,
   2026-11-11). EET and StopLoss stop runs with learned signals. Settle differs: no training, no tests, in-run, on a
   wall-clock deadline, and it delivers an anytime result. That is a systems and evaluation contribution. It becomes
   a top-venue result only if it holds across several agent-model pairs and benchmarks.

## 9. Conclusion

- No-go for Settle as a way to gain solves on the dev tasks; the gate as first written also failed, for a reason
  that note 1 of section 7 explains.
- Settle is a likely, safe early-delivery method: AUC +8 of 60, end -1 of 60, offline.
- Next (Fable Design 4, launched as batch 9): confirm Settle on the 59 fresh Django tasks with per-turn snapshots, so
  that the stop is simulated exactly and every loss is graded. The same run measures whether harder tasks leave room
  for more solves (room test for Design 5, a retry with a different strategy on stuck trials).

## Appendix: script output

### A1. Classifier check (consecutive known repo states of a trial)


| Set | Trials | Turns | Edit turns | Changed diff, no edit between (miss) | Same diff, edit between (extra) |
|---|---|---|---|---|---|
| single | 60 | 769 | 95 | 0 of 63 | 9 of 105 |
| hidden | 60 | 840 | 96 | 0 of 63 | 5 of 91 |
| single1200 | 60 | 875 | 97 | 0 of 59 | 0 of 1 |
| single900 | 60 | 864 | 95 | 0 of 59 | 0 of 1 |

### A2. Rule grid (C with the settle stop, no extension)

#### single

| Rule | Fired | Deliverable passes (known) | Precision | Passes, when the final is solved | Fired on a trial whose final fails | Losses | Gains | Unknown | Banked s | AUC T - C (CI) | AUC T - C, unknown = 0 | End T - C (CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D60 k1 | 49 | 35 of 46 | 0.76 | 35 of 36 | 10 | 1 | 0 | 3 (3 final solved) | 15945 | +9.8 (+6.0 to +13.8) | +7.2 | -1.0 (-3.0 to +0.0) |
| D60 k2 | 48 | 36 of 46 | 0.78 | 36 of 37 | 9 | 1 | 0 | 2 (2 final solved) | 14466 | +9.5 (+5.7 to +13.5) | +7.5 | -1.0 (-3.0 to +0.0) |
| D60 k3 | 42 | 33 of 41 | 0.80 | 33 of 34 | 7 | 1 | 0 | 1 (1 final solved) | 12025 | +8.8 (+5.2 to +12.5) | +7.8 | -1.0 (-3.0 to +0.0) |
| D90 k1 | 48 | 35 of 45 | 0.78 | 35 of 36 | 9 | 1 | 0 | 3 (3 final solved) | 14381 | +9.8 (+6.0 to +13.8) | +7.2 | -1.0 (-3.0 to +0.0) |
| D90 k2 | 48 | 36 of 46 | 0.78 | 36 of 37 | 9 | 1 | 0 | 2 (2 final solved) | 13820 | +9.5 (+5.7 to +13.5) | +7.5 | -1.0 (-3.0 to +0.0) |
| D90 k3 | 42 | 33 of 41 | 0.80 | 33 of 34 | 7 | 1 | 0 | 1 (1 final solved) | 11808 | +8.8 (+5.2 to +12.5) | +7.8 | -1.0 (-3.0 to +0.0) |
| D120 k1 | 41 | 32 of 41 | 0.78 | 32 of 33 | 8 | 1 | 0 | 0 (0 final solved) | 11834 | +8.8 (+5.2 to +12.5) | +8.8 | -1.0 (-3.0 to +0.0) |
| D120 k2 | 41 | 32 of 41 | 0.78 | 32 of 33 | 8 | 1 | 0 | 0 (0 final solved) | 11711 | +8.8 (+5.2 to +12.5) | +8.8 | -1.0 (-3.0 to +0.0) |
| D120 k3 | 36 | 29 of 36 | 0.81 | 29 of 30 | 6 | 1 | 0 | 0 (0 final solved) | 10369 | +8.0 (+4.8 to +11.2) | +8.0 | -1.0 (-3.0 to +0.0) |
| D180 k1 | 36 | 28 of 36 | 0.78 | 28 of 29 | 7 | 1 | 0 | 0 (0 final solved) | 9006 | +6.2 (+3.5 to +9.2) | +6.2 | -1.0 (-3.0 to +0.0) |
| D180 k2 | 36 | 28 of 36 | 0.78 | 28 of 29 | 7 | 1 | 0 | 0 (0 final solved) | 8883 | +6.2 (+3.5 to +9.2) | +6.2 | -1.0 (-3.0 to +0.0) |
| D180 k3 | 33 | 27 of 33 | 0.82 | 27 of 28 | 5 | 1 | 0 | 0 (0 final solved) | 8527 | +6.2 (+3.5 to +9.2) | +6.2 | -1.0 (-3.0 to +0.0) |
| D60 k1 +test | 31 | 25 of 31 | 0.81 | 25 of 25 | 6 | 0 | 0 | 0 (0 final solved) | 7359 | +5.5 (+3.2 to +8.0) | +5.5 | +0.0 (+0.0 to +0.0) |
| D60 k2 +test | 30 | 25 of 30 | 0.83 | 25 of 25 | 5 | 0 | 0 | 0 (0 final solved) | 6846 | +5.2 (+3.0 to +8.0) | +5.2 | +0.0 (+0.0 to +0.0) |
| D60 k3 +test | 26 | 22 of 26 | 0.85 | 22 of 22 | 4 | 0 | 0 | 0 (0 final solved) | 5338 | +4.2 (+2.0 to +7.0) | +4.2 | +0.0 (+0.0 to +0.0) |
| D90 k1 +test | 29 | 24 of 29 | 0.83 | 24 of 24 | 5 | 0 | 0 | 0 (0 final solved) | 6469 | +4.7 (+2.5 to +7.5) | +4.8 | +0.0 (+0.0 to +0.0) |
| D90 k2 +test | 28 | 24 of 28 | 0.86 | 24 of 24 | 4 | 0 | 0 | 0 (0 final solved) | 6113 | +4.7 (+2.5 to +7.5) | +4.8 | +0.0 (+0.0 to +0.0) |
| D90 k3 +test | 25 | 22 of 25 | 0.88 | 22 of 22 | 3 | 0 | 0 | 0 (0 final solved) | 5083 | +4.0 (+1.7 to +6.7) | +4.0 | +0.0 (+0.0 to +0.0) |
| D120 k1 +test | 22 | 19 of 22 | 0.86 | 19 of 19 | 3 | 0 | 0 | 0 (0 final solved) | 4794 | +3.7 (+1.7 to +6.0) | +3.8 | +0.0 (+0.0 to +0.0) |
| D120 k2 +test | 22 | 19 of 22 | 0.86 | 19 of 19 | 3 | 0 | 0 | 0 (0 final solved) | 4671 | +3.7 (+1.7 to +6.0) | +3.8 | +0.0 (+0.0 to +0.0) |
| D120 k3 +test | 20 | 18 of 20 | 0.90 | 18 of 18 | 2 | 0 | 0 | 0 (0 final solved) | 4349 | +3.5 (+1.5 to +5.8) | +3.5 | +0.0 (+0.0 to +0.0) |
| D180 k1 +test | 18 | 15 of 18 | 0.83 | 15 of 15 | 3 | 0 | 0 | 0 (0 final solved) | 3557 | +2.2 (+1.0 to +3.5) | +2.2 | +0.0 (+0.0 to +0.0) |
| D180 k2 +test | 18 | 15 of 18 | 0.83 | 15 of 15 | 3 | 0 | 0 | 0 (0 final solved) | 3434 | +2.2 (+1.0 to +3.5) | +2.2 | +0.0 (+0.0 to +0.0) |
| D180 k3 +test | 17 | 15 of 17 | 0.88 | 15 of 15 | 2 | 0 | 0 | 0 (0 final solved) | 3262 | +2.2 (+1.0 to +3.5) | +2.2 | +0.0 (+0.0 to +0.0) |

#### hidden

| Rule | Fired | Deliverable passes (known) | Precision | Passes, when the final is solved | Fired on a trial whose final fails | Losses | Gains | Unknown | Banked s | AUC T - C (CI) | AUC T - C, unknown = 0 | End T - C (CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D60 k1 | 54 | 37 of 46 | 0.80 | 37 of 38 | 8 | 1 | 0 | 8 (7 final solved) | 17854 | +9.2 (+5.2 to +13.8) | +4.0 | -1.0 (-3.0 to +0.0) |
| D60 k2 | 53 | 37 of 46 | 0.80 | 37 of 38 | 8 | 1 | 0 | 7 (6 final solved) | 16625 | +8.8 (+4.8 to +13.2) | +4.0 | -1.0 (-3.0 to +0.0) |
| D60 k3 | 47 | 34 of 43 | 0.79 | 34 of 35 | 8 | 1 | 0 | 4 (3 final solved) | 14345 | +8.0 (+3.8 to +12.8) | +5.0 | -1.0 (-3.0 to +0.0) |
| D90 k1 | 51 | 38 of 47 | 0.81 | 38 of 39 | 8 | 1 | 0 | 4 (3 final solved) | 16057 | +8.5 (+4.8 to +12.5) | +6.8 | -1.0 (-3.0 to +0.0) |
| D90 k2 | 51 | 38 of 47 | 0.81 | 38 of 39 | 8 | 1 | 0 | 4 (3 final solved) | 15517 | +8.2 (+4.5 to +12.2) | +6.5 | -1.0 (-3.0 to +0.0) |
| D90 k3 | 47 | 36 of 45 | 0.80 | 36 of 37 | 8 | 1 | 0 | 2 (1 final solved) | 13745 | +7.5 (+3.8 to +11.5) | +6.5 | -1.0 (-3.0 to +0.0) |
| D120 k1 | 49 | 36 of 46 | 0.78 | 36 of 37 | 9 | 1 | 0 | 3 (3 final solved) | 14221 | +8.0 (+4.2 to +12.0) | +6.2 | -1.0 (-3.0 to +0.0) |
| D120 k2 | 49 | 36 of 46 | 0.78 | 36 of 37 | 9 | 1 | 0 | 3 (3 final solved) | 13925 | +8.0 (+4.2 to +12.0) | +6.2 | -1.0 (-3.0 to +0.0) |
| D120 k3 | 45 | 34 of 44 | 0.77 | 34 of 35 | 9 | 1 | 0 | 1 (1 final solved) | 12740 | +7.2 (+3.5 to +11.5) | +6.2 | -1.0 (-3.0 to +0.0) |
| D180 k1 | 38 | 29 of 37 | 0.78 | 29 of 30 | 7 | 1 | 0 | 1 (1 final solved) | 11135 | +6.0 (+3.0 to +9.2) | +5.5 | -1.0 (-3.0 to +0.0) |
| D180 k2 | 38 | 29 of 37 | 0.78 | 29 of 30 | 7 | 1 | 0 | 1 (1 final solved) | 11113 | +6.0 (+3.0 to +9.2) | +5.5 | -1.0 (-3.0 to +0.0) |
| D180 k3 | 35 | 27 of 35 | 0.77 | 27 of 28 | 7 | 1 | 0 | 0 (0 final solved) | 10348 | +5.5 (+2.3 to +9.0) | +5.5 | -1.0 (-3.0 to +0.0) |
| D60 k1 +test | 35 | 27 of 34 | 0.79 | 27 of 28 | 6 | 1 | 0 | 1 (0 final solved) | 9404 | +3.8 (+1.5 to +6.2) | +3.8 | -1.0 (-3.0 to +0.0) |
| D60 k2 +test | 32 | 25 of 31 | 0.81 | 25 of 26 | 5 | 1 | 0 | 1 (0 final solved) | 7945 | +3.5 (+1.3 to +5.8) | +3.5 | -1.0 (-3.0 to +0.0) |
| D60 k3 +test | 24 | 18 of 23 | 0.78 | 18 of 19 | 4 | 1 | 0 | 1 (0 final solved) | 5995 | +2.2 (+0.5 to +4.2) | +2.2 | -1.0 (-3.0 to +0.0) |
| D90 k1 +test | 28 | 21 of 27 | 0.78 | 21 of 22 | 5 | 1 | 0 | 1 (0 final solved) | 7178 | +2.5 (+0.5 to +4.8) | +2.5 | -1.0 (-3.0 to +0.0) |
| D90 k2 +test | 26 | 20 of 25 | 0.80 | 20 of 21 | 4 | 1 | 0 | 1 (0 final solved) | 6190 | +2.5 (+0.5 to +4.8) | +2.5 | -1.0 (-3.0 to +0.0) |
| D90 k3 +test | 22 | 17 of 21 | 0.81 | 17 of 18 | 3 | 1 | 0 | 1 (0 final solved) | 5427 | +2.0 (+0.2 to +4.2) | +2.0 | -1.0 (-3.0 to +0.0) |
| D120 k1 +test | 20 | 16 of 20 | 0.80 | 16 of 17 | 3 | 1 | 0 | 0 (0 final solved) | 4512 | +2.0 (+0.2 to +4.2) | +2.0 | -1.0 (-3.0 to +0.0) |
| D120 k2 +test | 20 | 16 of 20 | 0.80 | 16 of 17 | 3 | 1 | 0 | 0 (0 final solved) | 4490 | +2.0 (+0.2 to +4.2) | +2.0 | -1.0 (-3.0 to +0.0) |
| D120 k3 +test | 19 | 15 of 19 | 0.79 | 15 of 16 | 3 | 1 | 0 | 0 (0 final solved) | 4459 | +2.0 (+0.2 to +4.2) | +2.0 | -1.0 (-3.0 to +0.0) |
| D180 k1 +test | 11 | 9 of 11 | 0.82 | 9 of 10 | 1 | 1 | 0 | 0 (0 final solved) | 2312 | +0.5 (-0.5 to +1.5) | +0.5 | -1.0 (-3.0 to +0.0) |
| D180 k2 +test | 11 | 9 of 11 | 0.82 | 9 of 10 | 1 | 1 | 0 | 0 (0 final solved) | 2290 | +0.5 (-0.5 to +1.5) | +0.5 | -1.0 (-3.0 to +0.0) |
| D180 k3 +test | 10 | 8 of 10 | 0.80 | 8 of 9 | 1 | 1 | 0 | 0 (0 final solved) | 2259 | +0.5 (-0.5 to +1.5) | +0.5 | -1.0 (-3.0 to +0.0) |

#### pooled

| Rule | Fired | Deliverable passes (known) | Precision | Passes, when the final is solved | Fired on a trial whose final fails | Losses | Gains | Unknown | Banked s | AUC T - C (CI) | AUC T - C, unknown = 0 | End T - C (CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D60 k1 | 103 | 72 of 92 | 0.78 | 72 of 74 | 18 | 2 | 0 | 11 (10 final solved) | 33799 | +19.0 (+12.0 to +26.5) | +11.2 | -2.0 (-5.0 to +0.0) |
| D60 k2 | 101 | 73 of 92 | 0.79 | 73 of 75 | 17 | 2 | 0 | 9 (8 final solved) | 31091 | +18.2 (+11.2 to +26.0) | +11.5 | -2.0 (-5.0 to +0.0) |
| D60 k3 | 89 | 67 of 84 | 0.80 | 67 of 69 | 15 | 2 | 0 | 5 (4 final solved) | 26370 | +16.8 (+10.2 to +24.2) | +12.8 | -2.0 (-5.0 to +0.0) |
| D90 k1 | 99 | 73 of 92 | 0.79 | 73 of 75 | 17 | 2 | 0 | 7 (6 final solved) | 30438 | +18.2 (+11.5 to +25.5) | +14.0 | -2.0 (-5.0 to +0.0) |
| D90 k2 | 99 | 74 of 93 | 0.80 | 74 of 76 | 17 | 2 | 0 | 6 (5 final solved) | 29337 | +17.8 (+11.0 to +25.0) | +14.0 | -2.0 (-5.0 to +0.0) |
| D90 k3 | 89 | 69 of 86 | 0.80 | 69 of 71 | 15 | 2 | 0 | 3 (2 final solved) | 25553 | +16.2 (+10.0 to +23.0) | +14.2 | -2.0 (-5.0 to +0.0) |
| D120 k1 | 90 | 68 of 87 | 0.78 | 68 of 70 | 17 | 2 | 0 | 3 (3 final solved) | 26055 | +16.8 (+10.5 to +23.5) | +15.0 | -2.0 (-5.0 to +0.0) |
| D120 k2 | 90 | 68 of 87 | 0.78 | 68 of 70 | 17 | 2 | 0 | 3 (3 final solved) | 25636 | +16.8 (+10.5 to +23.5) | +15.0 | -2.0 (-5.0 to +0.0) |
| D120 k3 | 81 | 63 of 80 | 0.79 | 63 of 65 | 15 | 2 | 0 | 1 (1 final solved) | 23108 | +15.2 (+9.2 to +21.8) | +14.2 | -2.0 (-5.0 to +0.0) |
| D180 k1 | 74 | 57 of 73 | 0.78 | 57 of 59 | 14 | 2 | 0 | 1 (1 final solved) | 20141 | +12.2 (+7.2 to +17.8) | +11.8 | -2.0 (-5.0 to +0.0) |
| D180 k2 | 74 | 57 of 73 | 0.78 | 57 of 59 | 14 | 2 | 0 | 1 (1 final solved) | 19996 | +12.2 (+7.2 to +17.8) | +11.8 | -2.0 (-5.0 to +0.0) |
| D180 k3 | 68 | 54 of 68 | 0.79 | 54 of 56 | 12 | 2 | 0 | 0 (0 final solved) | 18875 | +11.8 (+6.5 to +17.5) | +11.8 | -2.0 (-5.0 to +0.0) |
| D60 k1 +test | 66 | 52 of 65 | 0.80 | 52 of 53 | 12 | 1 | 0 | 1 (0 final solved) | 16763 | +9.2 (+5.5 to +13.2) | +9.2 | -1.0 (-3.0 to +0.0) |
| D60 k2 +test | 62 | 50 of 61 | 0.82 | 50 of 51 | 10 | 1 | 0 | 1 (0 final solved) | 14791 | +8.8 (+5.2 to +12.5) | +8.8 | -1.0 (-3.0 to +0.0) |
| D60 k3 +test | 50 | 40 of 49 | 0.82 | 40 of 41 | 8 | 1 | 0 | 1 (0 final solved) | 11333 | +6.5 (+3.2 to +10.0) | +6.5 | -1.0 (-3.0 to +0.0) |
| D90 k1 +test | 57 | 45 of 56 | 0.80 | 45 of 46 | 10 | 1 | 0 | 1 (0 final solved) | 13647 | +7.2 (+4.0 to +10.5) | +7.2 | -1.0 (-3.0 to +0.0) |
| D90 k2 +test | 54 | 44 of 53 | 0.83 | 44 of 45 | 8 | 1 | 0 | 1 (0 final solved) | 12303 | +7.2 (+4.0 to +10.5) | +7.2 | -1.0 (-3.0 to +0.0) |
| D90 k3 +test | 47 | 39 of 46 | 0.85 | 39 of 40 | 6 | 1 | 0 | 1 (0 final solved) | 10510 | +6.0 (+3.0 to +9.2) | +6.0 | -1.0 (-3.0 to +0.0) |
| D120 k1 +test | 42 | 35 of 42 | 0.83 | 35 of 36 | 6 | 1 | 0 | 0 (0 final solved) | 9306 | +5.8 (+3.0 to +8.7) | +5.8 | -1.0 (-3.0 to +0.0) |
| D120 k2 +test | 42 | 35 of 42 | 0.83 | 35 of 36 | 6 | 1 | 0 | 0 (0 final solved) | 9161 | +5.8 (+3.0 to +8.7) | +5.8 | -1.0 (-3.0 to +0.0) |
| D120 k3 +test | 39 | 33 of 39 | 0.85 | 33 of 34 | 5 | 1 | 0 | 0 (0 final solved) | 8809 | +5.5 (+2.7 to +8.5) | +5.5 | -1.0 (-3.0 to +0.0) |
| D180 k1 +test | 29 | 24 of 29 | 0.83 | 24 of 25 | 4 | 1 | 0 | 0 (0 final solved) | 5869 | +2.7 (+1.2 to +4.3) | +2.8 | -1.0 (-3.0 to +0.0) |
| D180 k2 +test | 29 | 24 of 29 | 0.83 | 24 of 25 | 4 | 1 | 0 | 0 (0 final solved) | 5724 | +2.7 (+1.2 to +4.3) | +2.8 | -1.0 (-3.0 to +0.0) |
| D180 k3 +test | 27 | 23 of 27 | 0.85 | 23 of 24 | 3 | 1 | 0 | 0 (0 final solved) | 5521 | +2.7 (+1.2 to +4.3) | +2.8 | -1.0 (-3.0 to +0.0) |

- single losses (trial, settle s, end s), any rule: django__django-11206__3HV5v2c (139, 1131), django__django-11206__3HV5v2c (443, 1131)
- hidden losses (trial, settle s, end s), any rule: django__django-11149__4vrRpuf (424, 1200), django__django-11149__4vrRpuf (437, 1200), django__django-11149__4vrRpuf (508, 1200), django__django-11149__4vrRpuf (582, 1200)

### A3. Gate (precision >= 0.85 and losses <= 3 of 60, in both arms): 0 of 24 rules pass

Shown: the 4 rules with the highest pooled AUC gain when unknown deliverables count 0, among rules with losses <= 3 in both arms, plus the best rule with the own-test condition.

| Rule | Arm | Fired | Precision | Losses | Gains | Unknown | Banked s | D(t) T | D(t) C | AUC T - C (CI) | AUC, unknown = 0 | End T - C (CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D120 k1 | single | 41 | 0.78 | 1 | 0 | 0 | 11834 | 24 / 35 / 36 / 40 | 7 / 21 / 31 / 41 | +8.8 (+5.2 to +12.5) | +8.8 | -1.0 (-3.0 to +0.0) |
| D120 k1 | hidden | 49 | 0.78 | 1 | 0 | 3 | 14221 | 29 / 37 / 41 / 44 | 12 / 26 / 36 / 45 | +8.0 (+4.2 to +12.0) | +6.2 | -1.0 (-3.0 to +0.0) |
| D120 k1 | pooled | 90 | 0.78 | 2 | 0 | 3 | 26055 | 53 / 72 / 77 / 84 | 19 / 47 / 67 / 86 | +16.8 (+10.5 to +23.5) | +15.0 | -2.0 (-5.0 to +0.0) |
| D120 k2 | single | 41 | 0.78 | 1 | 0 | 0 | 11711 | 24 / 35 / 36 / 40 | 7 / 21 / 31 / 41 | +8.8 (+5.2 to +12.5) | +8.8 | -1.0 (-3.0 to +0.0) |
| D120 k2 | hidden | 49 | 0.78 | 1 | 0 | 3 | 13925 | 29 / 37 / 41 / 44 | 12 / 26 / 36 / 45 | +8.0 (+4.2 to +12.0) | +6.2 | -1.0 (-3.0 to +0.0) |
| D120 k2 | pooled | 90 | 0.78 | 2 | 0 | 3 | 25636 | 53 / 72 / 77 / 84 | 19 / 47 / 67 / 86 | +16.8 (+10.5 to +23.5) | +15.0 | -2.0 (-5.0 to +0.0) |
| D90 k3 | single | 42 | 0.80 | 1 | 0 | 1 | 11808 | 25 / 34 / 36 / 40 | 7 / 21 / 31 / 41 | +8.8 (+5.2 to +12.5) | +7.8 | -1.0 (-3.0 to +0.0) |
| D90 k3 | hidden | 47 | 0.80 | 1 | 0 | 2 | 13745 | 29 / 37 / 39 / 44 | 12 / 26 / 36 / 45 | +7.5 (+3.8 to +11.5) | +6.5 | -1.0 (-3.0 to +0.0) |
| D90 k3 | pooled | 89 | 0.80 | 2 | 0 | 3 | 25553 | 54 / 71 / 75 / 84 | 19 / 47 / 67 / 86 | +16.2 (+10.0 to +23.0) | +14.2 | -2.0 (-5.0 to +0.0) |
| D120 k3 | single | 36 | 0.81 | 1 | 0 | 0 | 10369 | 23 / 34 / 35 / 40 | 7 / 21 / 31 / 41 | +8.0 (+4.8 to +11.2) | +8.0 | -1.0 (-3.0 to +0.0) |
| D120 k3 | hidden | 45 | 0.77 | 1 | 0 | 1 | 12740 | 28 / 37 / 39 / 44 | 12 / 26 / 36 / 45 | +7.2 (+3.5 to +11.5) | +6.2 | -1.0 (-3.0 to +0.0) |
| D120 k3 | pooled | 81 | 0.79 | 2 | 0 | 1 | 23108 | 51 / 71 / 74 / 84 | 19 / 47 / 67 / 86 | +15.2 (+9.2 to +21.8) | +14.2 | -2.0 (-5.0 to +0.0) |
| D180 k3 +test | single | 17 | 0.88 | 0 | 0 | 0 | 3262 | 9 / 27 / 32 / 41 | 7 / 21 / 31 / 41 | +2.2 (+1.0 to +3.5) | +2.2 | +0.0 (+0.0 to +0.0) |
| D180 k3 +test | hidden | 10 | 0.80 | 1 | 0 | 0 | 2259 | 12 / 28 / 37 / 44 | 12 / 26 / 36 / 45 | +0.5 (-0.5 to +1.5) | +0.5 | -1.0 (-3.0 to +0.0) |
| D180 k3 +test | pooled | 27 | 0.85 | 1 | 0 | 0 | 5521 | 21 / 55 / 69 / 85 | 19 / 47 / 67 / 86 | +2.7 (+1.2 to +4.3) | +2.8 | -1.0 (-3.0 to +0.0) |

### A4. Trials not settled at the limit; extension E

| Rule | Arm | Reached limit | Not settled | Of these solved | Last edit < D before limit (editing) | Quiet >= D but not fired (k or test) | No edit at all | E = banked s / not settled |
|---|---|---|---|---|---|---|---|---|
| D120 k1 | single | 17 | 10 | 1 | 1 | 3 | 6 | 1183 |
| D120 k1 | hidden | 19 | 6 | 1 | 1 | 1 | 4 | 2370 |
| D120 k1 | pooled | 36 | 16 | 2 | 2 | 4 | 10 | 1628 |
| D120 k2 | single | 17 | 10 | 1 | 1 | 3 | 6 | 1171 |
| D120 k2 | hidden | 19 | 6 | 1 | 1 | 1 | 4 | 2321 |
| D120 k2 | pooled | 36 | 16 | 2 | 2 | 4 | 10 | 1602 |
| D90 k3 | single | 17 | 13 | 3 | 1 | 6 | 6 | 908 |
| D90 k3 | hidden | 19 | 9 | 4 | 3 | 2 | 4 | 1527 |
| D90 k3 | pooled | 36 | 22 | 7 | 4 | 8 | 10 | 1161 |
| D120 k3 | single | 17 | 13 | 3 | 1 | 6 | 6 | 798 |
| D120 k3 | hidden | 19 | 9 | 4 | 4 | 1 | 4 | 1416 |
| D120 k3 | pooled | 36 | 22 | 7 | 5 | 7 | 10 | 1050 |
| D180 k3 +test | single | 17 | 15 | 4 | 3 | 6 | 6 | 217 |
| D180 k3 +test | hidden | 19 | 17 | 7 | 5 | 8 | 4 | 133 |
| D180 k3 +test | pooled | 36 | 32 | 11 | 8 | 14 | 10 | 173 |

### A5. Batch 7 hold-out: settle point followed by an edit

| Rule | Set | Trials | Solved | Fired | No later edit: solved (deliverable = final) | Edit after settle | Of these final solved (possible loss) | Banked s |
|---|---|---|---|---|---|---|---|---|
| D120 k1 | single1200 | 60 | 48 | 50 | 28 of 36 | 14 | 12 of 14 | 15014 |
| D120 k1 | single900 | 60 | 46 | 52 | 30 of 43 | 9 | 9 of 9 | 13622 |
| D120 k2 | single1200 | 60 | 48 | 50 | 28 of 36 | 14 | 12 of 14 | 14871 |
| D120 k2 | single900 | 60 | 46 | 52 | 30 of 43 | 9 | 9 of 9 | 13392 |
| D90 k3 | single1200 | 60 | 48 | 51 | 30 of 38 | 13 | 11 of 13 | 14464 |
| D90 k3 | single900 | 60 | 46 | 53 | 30 of 43 | 10 | 10 of 10 | 13357 |
| D120 k3 | single1200 | 60 | 48 | 49 | 29 of 37 | 12 | 10 of 12 | 13717 |
| D120 k3 | single900 | 60 | 46 | 52 | 30 of 43 | 9 | 9 of 9 | 12318 |
| D180 k3 +test | single1200 | 60 | 48 | 18 | 13 of 15 | 3 | 3 of 3 | 3749 |
| D180 k3 +test | single900 | 60 | 46 | 15 | 10 of 13 | 2 | 2 of 2 | 2022 |

### A6. 8a: settle point followed by an edit (same measure, for comparison)

| Rule | Arm | Fired | Edit after settle | Final solved | Settled deliverable passes (known) |
|---|---|---|---|---|---|
| D120 k1 | single | 41 | 10 | 9 of 10 | 8 of 10 |
| D120 k1 | hidden | 49 | 11 | 11 of 11 | 7 of 8 |
| D120 k2 | single | 41 | 10 | 9 of 10 | 8 of 10 |
| D120 k2 | hidden | 49 | 11 | 11 of 11 | 7 of 8 |
| D90 k3 | single | 42 | 12 | 11 of 12 | 9 of 11 |
| D90 k3 | hidden | 47 | 9 | 8 of 9 | 6 of 7 |
| D120 k3 | single | 36 | 9 | 8 of 9 | 7 of 9 |
| D120 k3 | hidden | 45 | 8 | 8 of 8 | 6 of 7 |
| D180 k3 +test | single | 17 | 3 | 3 of 3 | 3 of 3 |
| D180 k3 +test | hidden | 10 | 2 | 2 of 2 | 1 of 2 |
