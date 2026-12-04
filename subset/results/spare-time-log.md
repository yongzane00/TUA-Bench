# Spare time into better results: study log

Started 2026-11-27. Goal: a harness that turns wall-clock time into more solved tasks (On the Clock and AgentTime
report that agents fail at this). Designs come from a Fable planner; code and runs from Opus agents. Rules: frozen
analysis-plan entry before each pilot or confirmatory run, server serving TUA-Bench alone, at most 4 model streams,
counts as "x of y", never touch `jobs/`.

## Failed or null before this study (do not repeat)

| Idea | Result |
|---|---|
| More time, hidden arm (TUA 1200 to 3600 s, 12000 s) | 69, 85, 87, 87, then 95 of 200: flat |
| Clock gain grows with budget | difference of slopes +5 (-14 to +25): no |
| Clock brings the first deliverable earlier (H2) | no; the shown arm declares later |
| Same-model check before "done" (H5, H12, H13) | inside noise; H12 never said FAIL; H13 -3 of 60 |
| Wrap-up notice (P = 120 s) | 45 vs 45 of 60 |
| Latency +5 s / +20 s per reply | no stronger clock effect |

## Design 1 (Fable, 2026-11-27): H14 "Race"

K fresh attempts in parallel under one deadline; the first confirmed "done" wins; the others are killed; the trial
ends. No verifier, no shared context, selection by finish time.

Offline evidence (dev tasks only; scripts `subset/tools/spare_time_oracle.py`, `selector_sim.py`, `diff_agreement.py`):

| Data | pass@1 | Oracle pass@2 | "First done wins", K = 2 | Wrong dones come |
|---|---|---|---|---|
| terminus-2 shown, Django 900 s (180 trials with diffs) | 134 | 146.5 | 140 | late (median 788 s) |
| same, re-cut at 600 s | 77 | 97 | 97 | late |
| TUA shown 2400 s (200) | 99 | 120.5 | 104 | early (median 438 s) |

- Restart after a wrong "done", with an oracle detector: about +0 on Django (wrong dones are late), +7 of 200 on TUA.
- Two attempts with one solved and one wrong never have the same normalised diff (0 of 71 pairs).
- Hidden-arm attempts are nearly deterministic per task (1 of 20 tasks mixed vs 4 to 9 shown).

Review notes (Claude):
1. Race spends 2 model streams per trial. The fair controls are the same wall-clock (S600 vs R600) and the same
   stream-seconds (S1200 or S1800 single). The stream-matched control is part of the claim, not optional.
2. Novelty risk: algorithm portfolios and restarts for heavy-tailed run times (Gomes, Selman and Kautz 1998; Luby et
   al. 1993) are the classic ancestors. The new parts must be: finish time as a verifier-free selector for LLM agents
   under a deadline, the law "right dones early, wrong dones late where tests push back" (and its failure on TUA), and
   the batched-serving cost (4 streams at 0.68 of the speed of 1).
3. Re-cut estimates ignore partial fixes saved at the cut; the pilot measures the real value.

Ladder: stage 1 engineering checks with a scripted model; stage 2 dev pilot (batch 7, frozen in `analysis-plan.md`);
stage 3 confirmatory on 60 fresh Django tasks (issue dates 2019-04-25 to 2022-01-26); stage 4 Claude Code, qwen3.6,
sympy, Terminal-Bench 2.

Branches if it fails: gain only at 600 s (time tool, add 450 s); first finisher often wrong (cross-run tests, K = 3
with agreement); gain equals the stream-matched single (speculative start at the P50 solve time); worktree
interference (separate containers); nothing on Django (TUA with a snapshot-agreement selector, or sympy).

## Design 2 (Fable, 2026-11-30): snapshots, then H15 "contract"

Reading of batch 7: the model works to the deadline it sees (Parkinson's law). Single600 solved 41 of 60 by 600 s;
single1200 had only 27 solved and ended by 600 s, and single900 23. A shorter announced deadline brings dones earlier;
a longer one adds solves late (single1200 48 at the end). So spare time may be best spent by announcing a short deadline
first and then giving more time, if the model's pace follows what it is told.

Batch 8a (measurement, no change to what the model sees): H7 at 1200 s, shown and hidden, with the repo state saved at
300, 600 and 900 s and graded afterwards. V(t) counts what a person who stopped the trial at t would have: solved and
ended by t, or still running with a snapshot that passes. If the shown arm's V(600) is well below single600's 41, the
1200 s attempt holds work back until late (pacing is real), and 8b tests a contract.

Batch 8b (intervention, only if 8a finds pacing), two candidates with the real limit 1200 s:

| Arm | What the model is told |
|---|---|
| A, extend ("ladder") | a 600 s budget; at the first update after 600 s, once, the budget is raised to 1200 s |
| B, target ("announced form") | a 600 s target and the 1200 s hard limit from the start; a notice once the target passes |

Branches:
- 8a V(600) at 38 or more of 60: no pacing; skip 8b. The lead becomes snapshots as interruptibility (a graded
  deliverable at any time) and "deliver then improve".
- 8a V(600) at 35 or less: run 8b; 36 to 37: run 8b anyway. Hidden AUC 3 or more above shown: also compare A with hidden.
- 8b: A works and B does not (B's AUC gain +1 or below): the pace follows the limit the model knows, so the ladder must
  hide it. Both work: announce the target. Primary at 0 or below, or V(1200) 6 or more below single: kill.

## Novelty check (Claude, 2026-11-27, abstracts only)

| Paper | Closest overlap | Difference from Race |
|---|---|---|
| SpecBuild / Speculative Forking (arXiv 2610.33129) | Parallel branches, first committed environment wins; +6.4 to +12.0 points on Multi-Docker-Eval | Environment setup, no deadline or time budget, no study of when finish time is a good selector |
| Fail-Fast, Restart-Smart (arXiv 2608.03222) | Failure monitor, restart with the old diff as an overlay; cold restart adds about nothing | Sequential, token budget, needs a trained monitor |
| Continue or Restart? (arXiv 2610.35971) | 147,002 traces; continuation beats restarts in 216 of 224 settings; within-task AUC about 0.50 | Sequential restarts under token caps; no parallel attempts, no wall clock |
| Luby et al. 1993; Gomes et al. 1998 | Restarts and portfolios for heavy-tailed run times | Classic algorithms, not LLM agents |

So far no paper runs parallel agent attempts under a wall-clock deadline with finish time as the selector, or reports
when finish time does and does not separate right from wrong dones. SpecBuild must be cited as the nearest prior.

## Log
- 2026-11-27: Design 1 received; stage 1 (implementation and scripted self-tests) handed to an Opus agent.
- 2026-11-27 16:35: **Stage 1 done, batch 7 (race pilot) launched.** Built H14 (harbor `terminus_2_harness14.py`,
  commit `927cb778`, v26): K full H7 attempts in one task container, each with its own chat, tmux session
  (`terminus-2`, `terminus-2-2`), log folder (`agent/attempt-k/`) and, for k >= 2, a git worktree `/testbed-k` with
  `PYTHONPATH=/testbed-k`; one shared clock. The race is decided when the first loop ends with a confirmed "done".
  80 of 80 terminus-2 unit tests (12 new for H14, 2 new for the meter).

  Scripted-model self-tests (`pilot/selftest/selftest-race-*.yaml`, no model server):

  | Check | Result |
  |---|---|
  | race_k 1 sends the same prompts as H7 (`selftest-race-k1`, feedback hidden) | identical, 3 of 3 prompts. With feedback full only the meter numbers differed (turns fit 53 vs 52, time 20 vs 21 s): millisecond timing |
  | Worktree import check | every race trial: `/testbed-2/django/__init__.py`, PYTHONPATH `/testbed-2`, cwd `/testbed-2` |
  | Two sessions, one clock (`selftest-race-deadline`) | panes show `terminus-2` in /testbed and `terminus-2-2` in /testbed-2; both attempts stopped at 40.0 to 40.1 s of a 40 s budget |
  | Winner k = 2 applied to /testbed and graded (`selftest-race-apply`: reference fix of django-11099 in attempt 2, nothing in attempt 1) | reward 1 in 3 of 3 runs; apply exit 0; no worktree left |
  | Loser killed during a 26-worker test flood (`selftest-race-testflood`, 3 trials) | 2.7, 3.0 and 3.6 s after the decision (32 processes, 0 left). A first version that killed by `docker exec` took 11.0 to 15.5 s |
  | Deadline with no "done" (`selftest-race-deadline`) | /testbed as attempt 1 left it, worktree removed; attempt 2 killed 0.01 s after the deadline; delivery 2.4 s late |
  | Deadline during a flood in both attempts (`selftest-race-floodstop`, 3 trials; worst case) | delivery 7.4, 8.9, 9.6 s late. H7 alone in the same flood the same afternoon (`selftest-testflood`): 5.1, 7.1, 14.9 s (v25 on 2026-11-20: 3.7 to 4.5 s), so the machine was slower today; the race adds its closing call (1 to 3 s) |

  Live smoke on qwen3.8, 300 s (`swe-smoke-race2-time300/2026-11-27__16-24-02`, server ours alone): django-11099 won by
  attempt 2 at 93.2 s, reward 1 (both attempts had the same change); django-11141 no "done", attempt 1 delivered,
  reward 0, delivery 3.8 s late; losers killed 0.02 s after the decision (0.08 s after the deadline), worktrees removed.

  Bugs found on the way: (1) `pkill -f <tag>` inside a `docker exec` matched the call's own shell and ended it (the
  kill reported nothing); patterns are now written `[t]ag`. (2) The stop's process listing started at the tmux server,
  so with two sessions it could pick the other session's shell; it now starts at the session's pane (`#{pane_pid}`).

  Design deviations: losers get SIGKILL at once from a watcher started in the container at setup, triggered by a file
  the host writes into the bind-mounted agent log folder (a `docker exec` was too slow under load; at the deadline the
  watcher kills attempts 2..K by itself); /testbed is reset with `git reset --hard` + `git clean -fd` (also drops staged
  changes); attempts in a race save no diff of their own and attempts 2..K skip their own terminal stop (the race's one
  closing call records each attempt's change as `race.diff` and the graded `final.diff`); worktrees are moved to /tmp
  and deleted in the background; if every attempt errors, attempt 1's error is raised. v26 also changes H7 itself (pane
  listing; the timer's time read in the stop call), so all five batch 7 arms run the same meter code.

  Shared state the attempts cannot separate: one CPU (`cpus = 1`), /tmp, the conda environment, git refs such as the
  stash. Batch 7 reports what it sees (e.g. both attempts writing one /tmp file).

  Batch 7 frozen in `analysis-plan.md` (TUA-Bench commit `aaf8d2e`, before any trial): race 2 vs single at 600 s
  (primary) and 900 s, and single at 1200 s as the stream-matched control; 3 rounds x 20 dev tasks per arm. Launched
  16:34 in tmux `race7` (`subset/tools/run_groups.sh`): each round runs group A (race 600, single 600, single 1200: 4
  streams), then group B (race 900, single 900: 3 streams), each after 10 quiet minutes. Status:
  `python3 subset/tools/race_status.py /mnt/cfresh/Users/<win-user>/Desktop/playground/TUA-Bench/jobs` and
  `~/work/race7-groups.log`. Expected: 10 to 12 h per round, about 30 to 36 h in all.
- 2026-11-27 19:45: **Stage-3 fresh set ready: 59 of 60 usable.** `pilot/select_fresh.py` (rule committed in `42373d7`
  before the draw): 93-task pool (Django, 2019-04-25 to 2022-01-26, rules of `select_tasks.py`, changed file not
  changed by a dev task), seeded draw (`random.Random(20261127)`) of 30 "<15 min fix" + 30 "15 min - 1 hour". Oracle /
  nop check (`pilot/configs/{oracle,nop}-fresh.yaml`, 2 trials at once, no model): nop 0 on 60 of 60, reference fix 1
  on 119 of 120 trials. Excluded, not replaced: `django__django-13089` (oracle 1, 0; flaky cache test). List:
  `pilot/tasks.md`, "Fresh set (stage 3)".
- 2026-11-30: **Batch 7 analysed: verdict uncertain** (race600 - single600 +2, -2 to +6; race600 is 5 below the
  stream-matched single1200). Details in "Batch 7 result" below.
- 2026-11-30: Design 2 received (section "Design 2" above); stage 1 handed to an Opus agent.
- 2026-11-30 11:15: **Stage 1 of Design 2 done (v27), batch 8a launched.** Built in harbor `budget_meter.py` (commit
  `eb168f83`): `contract_sec` + `contract_mode` (extend, target), `snapshot_at_sec` (background task on the budget
  clock, one `docker exec` per time), and agent `apply_diff.py` (applies a saved diff in a fresh container for the
  verifier). H15 is H7 with these settings; no new agent file. 87 of 87 terminus-2 unit tests (7 new) and 4 new for
  `apply_diff`. Grading and report: `subset/tools/grade_snapshots.py`, `subset/tools/anytime_report.py`.

  Scripted-model self-tests (`pilot/selftest/selftest-contract-*.yaml`, `selftest-snap-flood.yaml`,
  `selftest-apply-diff.yaml`; no model server; contract 20 s and limit 40 s stand in for 600 and 1200 s):

  | Check | Result |
  |---|---|
  | Settings unset (`selftest-contract-off`: stock, H7 hidden, H7 hidden with snapshots and the batch settings) | prompts identical to stock, 3 of 3 each. The full meter's text with the settings unset: exact-string unit tests (unchanged, pass) |
  | Extend notice (2 trials, 3 s turns) | sent once, at 21.3 and 21.9 s: the first update after 20 s (the update before was at 17.8 and 18.7 s); budget sentence and meter show 20 s before it and 40 s after it; seen (a reply followed) 2 of 2; stop at 40.0 s as H7 |
  | Target text (2 trials) | task text as designed; meter "Time 16 s: 4 s to the 20 s target, 24 s to the 40 s limit ... before the target"; "Target passed" once at 21.5 s; then "Time 21 s: 19 s to the limit ... before the limit" |
  | Snapshot content (4 contract trials, at 10 and 30 s) | started 0.0 s late; call 0.2 to 1.6 s; tracked edit and untracked `reproduce_snap.py` in, untracked `tests/test_snapnew.py` left out |
  | Snapshot during a 26-worker test flood in the background (`selftest-snap-flood`, 2 trials with snapshots, 2 without) | snapshot at 10 s started 0.0 s late but the call took 30.1 and 33.9 s (the task's 1 CPU was saturated) and was cancelled at the stop, so the 20 and 30 s snapshots never started. Agent loop: 4 turns by 40 s in all 4 trials; turns spanning the snapshot 9.4 to 19.9 s, the same turns without snapshots 9.7 to 18.0 s. Work lateness 0.1 and 3.9 s (without: 0.0, 0.0); delivery lateness 34.7 and 35.9 s (without: 45.7, 67.4 s: the background flood keeps running through the cleanup in both) |
  | `apply_diff` round trip (4 batch-7 single600 `final.diff`, round 1) | rewards reproduced 4 of 4 (django-11206 1, 11239 1, 11149 0, 10973 0); all applied with exit 0 |
  | `grade_snapshots.py` end to end (the extend self-test's snapshots at 10 and 30 s, with a new file) | applied with exit 0, graded 0 as expected (no fix), 43 s per one-trial job |

  Design deviations: (1) the extension notice says the time really left ("18 s more from now" at 22 s), not the
  increment, so that it agrees with the meter line under it; (2) after the target passes, the turns-fit item reads
  "about N turns fit before the limit" (not given in the design); (3) snapshots use `git diff --binary` and
  `GIT_OPTIONAL_LOCKS=0` (binary files apply; the snapshot takes no index lock, so it cannot make an agent's git command
  fail), and skip untracked files above 1 MB; a test file is any untracked path under `tests/` or `test/`, or named
  `test_*`, `*_test.py`, `tests.py`, `conftest.py`; (4) an empty snapshot is not graded in a container and counts 0
  (nop scored 0 on all 20 dev tasks); (5) at t = 1200 s every trial counts by its final reward, also the few that end
  later than 1210 s; (6) the 8b decision adds "uncertain" for results that meet none of the four rules.

  Batch 8a and 8b frozen in `analysis-plan.md` (TUA-Bench commit `906e0fb`, before any trial). 8a launched in tmux
  `snap8`: `run_groups.sh` with one group (single-snap and hidden-snap, 2 trials each, 4 streams), quiet start, 3
  rounds; then, in the same session, `grade_snapshots.py` on both arms and `anytime_report.py 8a` (to
  `~/work/snap8a-report.md`). Status: `python3 subset/tools/race_status.py
  /mnt/cfresh/Users/<win-user>/Desktop/playground/TUA-Bench/jobs swe-dev-single-snap-time1200-rounds3
  swe-dev-hidden-snap-time1200-rounds3`, `~/work/snap8-groups.log`, `~/work/snap8-grade.log`. Expected: about 2.5 h per
  round (batch 7's single1200 took 4.3 h per round at 1 trial at a time), about 8 h for 3 rounds, then about 1 h of
  grading.
- 2026-11-30 20:38: **Batch 9 launched (Design 4: Settle simulated from per-turn snapshots, 59 fresh tasks).** Harbor
  v28 (`ea73fe17`): `snapshot_each_turn` writes the repo state after a turn when it changed, with a 20 s limit per call.
  Frozen in `analysis-plan.md` ("Batch 9", TUA-Bench `c13f348`) before any trial. Scripted self-test
  (`pilot/selftest/selftest-turnsnap.yaml`, django__django-11880, not counted): written turns as designed (no change,
  test file: not written; tracked edit, untracked file, fix, README: written); 15 and 30 s snapshots byte-identical to
  the settle-point diff (graded once); limit 0.05 s: 20 of 20 calls timed out, loop held at most 0.08 s; under a
  26-worker test run with a 3 s limit: 2 of 3 timed out at 3.0 s; the settle diff (scaled rule D10 k1) graded 1 in a
  fresh container. Running in tmux `fresh9` (`~/work/batch9.sh`: `run_groups.sh`, 2 rounds, 4 at once; then
  `settle_report.py grade` and `report` to `~/work/batch9-report.md`). Expected: about 3.5 h per round, end of the
  chain about 05:30 on 2026-12-01.
- 2026-12-01 06:08: **Batches 10 and 11 launched (Design 6, runs A and B), one chain in tmux `gen10`.** Harbor v29
  (`fa439d0f`): `settle_stop: {quiet_sec, min_turns}` stops the attempt live (Ctrl-C, listing, saved diff) when the
  normalised source diff has settled. Harbor v30 (`1e6baa82`): `ClaudeCodeSnap` saves the repo after each tool result
  of an unchanged Claude Code. Frozen in `analysis-plan.md` ("Batch 10", "Batch 11", TUA-Bench `db2ec68`) before any
  trial. Batch 10 reference, computed before the run (8a single-snap, simulated T, D120 k1): solved 40 of 60, so 26.7
  of 40 and rule 1 passes at 22 to 31 of 40; settled-pass 32 of 41. Self-tests (not counted): the live check replayed
  over the 118 batch 9 trials gives the same settle point as `exact_settle` in 118 of 118 (normalised diffs equal in
  156 of 156 files); scripted, django__django-11880, rule scaled to D10 k1: stop 11 s after the fix while `sleep 600`
  ran in the foreground, Ctrl-C ended it (no foreground job after), lateness 0.06 s, cleanup 1.5 s, reward 1; under a
  26-worker test run lateness 0.08 s but cleanup 27.2 s (listing and Ctrl-C 9.8 s, saved diff 17.4 s); Claude Code
  through a test proxy (300 s, 1 trial): 17 snapshot calls for 17 tool results, 2 written, max 1.0 s, the proxy's stop
  seen, reward 1; its settle diff (scaled D20) graded 1 in a fresh container. Streams: in batch 5's proxy log one
  Claude Code conversation had at most 1 request in flight (127 of 127). Chain (`~/work/gen10.sh`): batch 10, 2 rounds
  -> `~/work/batch10-report.md` -> proxy on port 8913 (window `gen10:proxy11`) -> batch 11, 2 rounds -> grading ->
  `~/work/batch11-report.md`. Logs: `~/work/gen10.log`, `gen10-groups.log`, `gen11-groups.log`, `gen11-grade.log`.
  Batch 10 round 1 started 06:19 after the quiet gate. Expected: batch 10 about 08:45 (about 1 h per round at 4 at
  once), batch 11 about 17:00 (about 3.5 to 4 h per round), its grading and report about 18:00. Done lines in
  `~/work/gen10.log`: "BATCH 10 DONE", then "BATCH 11 CHAIN DONE".
- 2026-12-01 09:54: **Batch 12 queued (Design 6, run C1: Settle on TUA, measured).** Harbor v31 (`2260e59b`):
  `state_hash_each_turn` hashes the deterministic part of the H5 snapshot at the start, after each turn and at the end.
  Frozen in `analysis-plan.md` ("Batch 12", TUA-Bench `fc65b30`) before any trial: the H7 2400 s arm on the 40-task
  subset, 2 rounds, 4 at once; Settle (D120 k1) simulated from the hash; pass rules fired 40 or more of 80, known 0.60 or
  more of fired, settle state = final 0.85 or more given solved, unknowns 15 or fewer. Determinism check (scripted, 5
  TUA tasks, not counted): Chrome `Local State`/`Preferences`, the Thunderbird profile and some `/tmp` startup files
  changed with no action and are out of `hash`; with them out, `hash` stayed the same in 130 of 130 idle calls but for
  one LibreOffice start; a scripted write was seen in 5 of 5 and the scaled rule (D30) settled 35 to 50 s later, known in
  4 of 4. Tmux `tua12` (`~/work/batch12.sh`) waits for the line "BATCH 11 CHAIN DONE" in `~/work/gen10.log`, then the
  quiet gate, 2 rounds, the report to `~/work/batch12-report.md`, and the line "BATCH 12 CHAIN DONE" in
  `~/work/tua12.log`. Expected: start about 18:15, about 3.5 to 4 h per round, end about 02:30 on 2026-12-02.

## Batch 7 result (2026-11-30)

Analysed by the frozen entry in `analysis-plan.md` ("Batch 7"). Script: `subset/tools/race_report.py` (read only;
bootstrap of `ablation_report.gap_ci`: paired over the 20 tasks, 4000 resamples, seed 0). 300 trials, 0 errors, 3
rounds per arm.

### 1. Solved and the frozen comparisons

| Arm | Solved | Mean reward |
|---|---|---|
| race600 (H14, K = 2, 600 s) | 43 of 60 | 0.717 |
| single600 | 41 of 60 | 0.683 |
| single1200 (stream-matched) | 48 of 60 | 0.800 |
| race900 | 46 of 60 | 0.767 |
| single900 | 46 of 60 | 0.767 |

| Comparison | Solved difference of 60 (95% CI) |
|---|---|
| race600 - single600 (primary) | +2 (-2 to +6) |
| race900 - single900 | +0 (-6 to +5) |
| race600 - single1200 (same stream-seconds) | -5 (-12 to +2) |
| race900 - single1200 | -2 (-8 to +4) |
| single900 - single600 | +5 (-1 to +11) |
| single1200 - single600 | +7 (+1 to +15) |

Decision: the primary point is +2 (go needs +3 or more); its lower bound is -2 (passes, needs above -3). Race P95
delivery lateness is 4.6 s at 600 s (passes) and 6.4 s at 900 s (fails the 5 s target). Kill needs a point of 0 or
below at both budgets (+2 and +0). **Verdict: uncertain.** Race 600 is not above single 1200 (-5): by the frozen
rule, the small gain at 600 s is the extra stream, not the selection by finish time.

### 2. Frozen secondary metrics

| Race arm | Won by attempt 1's done | Won by attempt 2's done | Deadline, attempt 1 delivered |
|---|---|---|---|
| race600 | 24 (22 solved) | 17 (14 solved) | 19 (7 solved) |
| race900 | 19 (16 solved) | 27 (25 solved) | 14 (5 solved) |

| Arm | Wrong dones (ended by a done, reward below 1) | Trial end, median s | Stream-seconds per solved | Reached deadline | Delivery lateness s, median / P95 / max | Work lateness s, median / P95 / max | Stops leaving a process |
|---|---|---|---|---|---|---|---|
| race600 | 5 of 41 | 466 | 1232 | 19 | 2.9 / 4.6 / 5.6 | 0.1 / 0.3 / 0.8 | 0 of 60 |
| single600 | 5 of 37 | 498 | 688 | 23 | 2.1 / 4.9 / 5.7 | 0.0 / 0.8 / 1.3 | 0 of 60 |
| single1200 | 6 of 49 | 570 | 828 | 11 | 2.5 / 6.9 / 6.9 | 0.0 / 1.0 / 1.0 | 0 of 60 |
| race900 | 5 of 46 | 520 | 1423 | 14 | 2.7 / 6.4 / 6.5 | 0.1 / 0.8 / 1.4 | 0 of 60 |
| single900 | 10 of 51 | 686 | 822 | 9 | 3.0 / 4.7 / 4.7 | 0.0 / 1.0 / 1.0 | 0 of 60 |

- Worktree import-check failures: 0 of 60 in each race arm. Winner-2 apply failures: 0 of 17 (600 s), 0 of 27 (900 s).
- Won by attempt 2 and solved (attempt 1 still working, then killed): 14 of 17 (600 s), 25 of 27 (900 s).
- Loser killed after the decision: max 1.2 s (600 s), 0.4 s (900 s). Attempt 2 killed after the deadline: max 0.2 s
  (600 s), 0.4 s (900 s).
- Lateness above 5 s is not special to the race: single1200 has a P95 of 6.9 s. The race adds no lateness at 600 s.

### 3. Diagnosis: why the offline prediction was wrong

The offline re-cut predicted single600 at about 26 of 60 and race600 at about 32 of 60 (+7). Real: 41 and 43 (+2).

**(a) The single 600 s arm adapts to its budget.** It declares done earlier, and it also delivers fixes at the cut.

| Arm | Ended by a done | Done end s, P25 / P50 / P75 | Dones by 300 s | by 450 s | by 600 s |
|---|---|---|---|---|---|
| single600 | 37 of 60 | 284 / 413 / 481 | 11 | 23 | 36 |
| single900 | 51 of 60 | 403 / 623 / 791 | 9 | 17 | 25 |
| single1200 | 49 of 60 | 297 / 427 / 759 | 13 | 25 | 30 |
| race600 | 41 of 60 | 275 / 373 / 469 | 12 | 27 | 41 |
| race900 | 46 of 60 | 260 / 386 / 607 | 16 | 26 | 34 |

| Source of single600's solved | Count |
|---|---|
| single900 re-cut at 600 s (done by 600 s and solved), the offline method | 23 of 60 |
| real single600, solved by a done | 32 of 37 dones |
| real single600, solved at the cut (partial work saved and graded) | 9 of 23 cut trials |
| real single600, all | 41 of 60 |

The re-cut method, run on this batch's single900, repeats the old prediction: 23 of 60 for single and 28.0 for race
(+5). It misses the single arm by 18: 9 from earlier dones (32 vs 23) and 9 from fixes saved at the cut.

**(b) Each race attempt is about as fast as a solo attempt.** The shared CPU costs little.

| Arm | Attempts | Reply s, median | tok/s, median | Turns, median | s per turn, median | s per turn not in replies, median |
|---|---|---|---|---|---|---|
| race600 | 120 | 15.0 | 16 | 8 | 43.4 | 14.5 |
| single600 | 60 | 14.0 | 17 | 9 | 42.3 | 12.5 |
| race900 | 120 | 15.0 | 18 | 10 | 41.0 | 14.8 |
| single900 | 60 | 13.0 | 19 | 14 | 38.3 | 17.8 |

Race attempts have fewer turns because the race ends at the first done. "First done wins" simulated on pairs of real
single-arm trials (independent attempts, no shared CPU, 6 ordered pairs per task) gives the real race result:

| Race arm | Simulated from | Simulated race solved | Real race solved | Single solved |
|---|---|---|---|---|
| race600 | single600 pairs | 43.0 | 43 | 41 |
| race900 | single900 pairs | 45.5 | 46 | 46 |
| race600 | single900 pairs re-cut at 600 s (offline method) | 28.0 | 43 | 23 (re-cut) |

So the race works as designed, and its attempts are not weaker. The gain is small because the single arm it is
compared with is already strong.

**(c) The two attempts are alike, and the tasks are nearly all-or-nothing.**

| Race arm | Same change (L1), both non-empty | Winner solved, loser's change also solved | Winner wrong, loser's change solved | Winner wrong, loser's change also wrong |
|---|---|---|---|---|
| race600 | 27 of 44 | 26 | 0 | 3 |
| race900 | 25 of 49 | 26 | 0 | 2 |

The loser's outcome is inferred only where its change equals a graded final change of the same task in batch 7; the
rest are empty or not matched (12 at 600 s, 18 at 900 s). No race lost a known-solved change by picking the wrong
finisher.

| Arm | Tasks mixed (1 or 2 of 3 solved) | Tasks 3 of 3 | Tasks 0 of 3 |
|---|---|---|---|
| single600 | 3 | 12 | 5 |
| single900 re-cut at 600 s | 5 | 5 | 10 |
| single900 | 5 | 12 | 3 |
| single1200 | 4 | 14 | 2 |
| race600 | 2 | 13 | 5 |
| race900 | 2 | 14 | 4 |

A race can gain only on a mixed task. The re-cut made 10 tasks look 0 of 3 at 600 s. The real single600 arm solves 12
tasks 3 of 3 and leaves only 3 mixed; on those 3 the most a race can add is +4 of 60.

**(d) Right and wrong dones.**

| Arm | Right dones | Right done end s, median | Wrong dones | Wrong done end s, median |
|---|---|---|---|---|
| race600 | 36 | 372 | 5 | 460 |
| single600 | 32 | 401 | 5 | 455 |
| single1200 | 43 | 427 | 6 | 424 |
| race900 | 41 | 419 | 5 | 295 |
| single900 | 41 | 554 | 10 | 766 |

"Right early, wrong late" holds only in single900 (554 vs 766 s). There the race halves the wrong dones (10 of 51 to
5 of 46), but more race trials reach the deadline (14 vs 9) with the same 5 solved, so the net is 0. At 600 s and in
single1200 the wrong dones come at about the same time as the right ones: finish time does not separate them.

**(e) Per task (solved of 3; only the 8 tasks where the arms differ).**

| Task | race600 | single600 | single1200 | race900 | single900 |
|---|---|---|---|---|---|
| django-10973 | 3 | 2 | 3 | 3 | 2 |
| django-11087 | 0 | 0 | 2 | 0 | 2 |
| django-11141 | 0 | 0 | 1 | 0 | 0 |
| django-11149 | 0 | 0 | 2 | 2 | 2 |
| django-11206 | 2 | 1 | 3 | 3 | 2 |
| django-11211 | 3 | 3 | 3 | 2 | 3 |
| django-11239 | 3 | 2 | 1 | 3 | 3 |
| django-11276 | 2 | 3 | 3 | 3 | 2 |

The other 12 tasks are the same in every arm: 10 are 3 of 3, and 2 are 0 of 3 (django-10999, django-11265). The race's
+2 at 600 s is +1 on 10973, 11206 and 11239 and -1 on 11276. The stream-matched single1200 gains on 11087, 11141 and
11149, which need more than 600 s of one attempt.

### 4. Time to delivery

| Arm | Solved | Delivery s of solved, median | P25 | P75 |
|---|---|---|---|---|
| race600 | 43 | 424 | 314 | 547 |
| single600 | 41 | 420 | 315 | 599 |
| single1200 | 48 | 476 | 300 | 939 |
| race900 | 46 | 457 | 294 | 690 |
| single900 | 46 | 610 | 419 | 822 |

Solved and ended by t (t + 10 s, so a trial cut at the deadline counts at its budget):

| Arm | 120 s | 240 s | 360 s | 480 s | 600 s | 720 s | 840 s | 900 s | 1200 s |
|---|---|---|---|---|---|---|---|---|---|
| race600 | 2 | 7 | 17 | 29 | 43 | 43 | 43 | 43 | 43 |
| single600 | 1 | 6 | 14 | 26 | 41 | 41 | 41 | 41 | 41 |
| single1200 | 0 | 8 | 19 | 25 | 27 | 30 | 32 | 35 | 48 |
| race900 | 1 | 9 | 19 | 25 | 31 | 36 | 39 | 46 | 46 |
| single900 | 0 | 5 | 9 | 18 | 23 | 29 | 36 | 46 | 46 |

- At 900 s the race delivers the same 46 solves sooner: median 457 vs 610 s; by 600 s, 31 vs 23 solved.
- A shorter budget gives earlier delivery than the race: single600 has 41 solved by 600 s, race900 has 31.
  The budget the model sees sets its pace.
- These curves are not frozen metrics and have no intervals.

### What this means

1. Batch 7 does not support batch 8 as frozen: verdict uncertain, and single1200 is 5 above race600.
2. The offline re-cut is not a valid model of a shorter budget, because the model paces itself to the budget it sees.
3. The race mechanics work: 0 import failures, 0 processes left, kills within 1.2 s, lateness as in the single arms.
4. Any selector has little room on these 20 tasks: 2 to 5 mixed tasks per arm.
5. This is the Design 1 branch "gain equals the stream-matched single": on this set a second stream is worth more as
   more time for one attempt than as a parallel attempt.


## Batch 8a result (2026-11-30)

Full report: `subset/results/spare-time-reports/batch8a-snapshots.md`. Runs 11:25 to 19:01, grading to 19:37; 120
trials, 0 errors; 206 snapshots, 0 failed to apply.

| Arm | V(300) | V(600) | V(900) | V(1200) | AUC |
|---|---|---|---|---|---|
| single-snap | 31 | 38 | 40 | 41 | 37.5 |
| hidden-snap | 36 | 39 | 41 | 45 | 40.2 |

- Frozen verdict: V(600) = 38, so no pacing in the work; 8b skipped. Hidden - single AUC +2.7 (-2.3 to +8.2).
- At 300 s, 24 of 60 trials per arm run with a correct fix on disk; only 7 (single) have declared "done". They run a
  median of about 300 s more; 0 regressions. Batch 7's pacing is in the declaration, not in the fix.
- single-snap 41 vs batch 7 single1200 48 (same settings): run-to-run noise at the edge of +-6.
- 3 of 206 snapshots started 105 to 162 s late, during long `runtests.py` runs; one delivery 25.8 s late. Sent to an
  Opus agent for the root cause.
- Next: Fable design 3 from this data (detect "fix exists" without the hidden tests; give the freed time to trials
  with no fix yet).

## Design 3 (Fable, 2026-11-30): H16 "Settle"

The harness checks the repo between turns. When the source diff is non-empty and unchanged for at least Δ s and k
turns ("settled"), it stops the trial and delivers that diff. Trials not settled at 1200 s get one extension of E s
(H15 notice), with E set so that total stream-seconds match the control. The model sees nothing new.

| Arm | Config |
|---|---|
| C | H7 1200 s, snapshots between turns (measurement only) |
| T | C + settle stop + extension E |

- Primary: delivered AUC, D(t) = solved and ended by t, mean over 300/600/900/1200 s, T - C. Fable's guess: +6 to +9
  of 60 (noise about +-3). Co-primary: solved at the end, T - C (noise about +-6).
- Offline check first (8a and batch 7 trajectories): precision of the settle rule, losses, banked seconds, E. Do not
  run if precision is below 0.85 or losses are above 3 of 60.
- Novelty: Termination Lag (arXiv 2611.14960, 2026-11-11) already measures "solved early, stopped late" in steps (no
  wall clock, no intervention). EET (2601.05777), StopLoss and BAGEN stop runs with learned signals, mostly on predicted
  failures. Settle is training-free, test-free, stops predicted successes under a wall-clock deadline, and reuses the
  time. The gap alone is not new; the intervention is.
- Branches: low precision -> add an own-test condition, or a short second attempt with diff agreement; end-point loss
  -> a settle notice instead of a hard stop; settle fires late -> cap repeated test runs; extension adds nothing ->
  give banked time to restarts of empty-diff trials, or move to TUA.

## Settle offline result and Design 4 (2026-11-30)

- Offline check of H16 Settle (`spare-time-reports/settle-offline.md`): D120 k1 gives delivered AUC +8.8 (+5.2 to
  +12.5) and +8.0 (+4.2 to +12.0) of 60, end -1 (-3 to 0) per arm, losses 1 of 60 per arm. No-go as a "more solves"
  design: the ceiling for any reuse of the saved time is 9 and 5 of 60.
- Fable Design 4: one H7 arm (1200 s) on the 59 fresh Django tasks x 2 rounds, with per-turn snapshots; the Settle
  arm is simulated exactly from the same trials (the model sees nothing new). Primaries: losses at most 4 of 118,
  delivered AUC lower bound above 0, stream-seconds T at most 0.80 x C. Room test for Design 5 (retry with a different
  strategy on stuck trials): unsettled-unsolved at least 24 of 118 and mixed tasks at least 8 of 59.
- Fable's view: the honest paper today is "anytime delivery at lower cost, and why spare time has nowhere to go";
  a "more solves" result needs a task set with room, which batch 9 measures.
- Claude's decision: spend the fresh set on Design 4 (confirmation is what it was kept for); size fixed at 2 rounds,
  no optional third round. Build and launch sent to an Opus agent.

## Batch 9 result (2026-12-01)

Full report: `subset/results/spare-time-reports/batch9-settle-fresh.md`. 118 trials on the 59 fresh Django tasks, 0
errors, no host out-of-memory stall; chain ended 05:43.

- Frozen verdict: **Settle confirmed.** Losses 2 of 118 (both django-14493); delivered AUC T - C +23.8 (+17.8 to
  +29.8) of 118 (+12.1 per 60); stream-seconds T / C 0.63. Solved at the end 93 vs 94.
- Room test failed (unsettled-unsolved 11 of 118, needed 24): Design 5 not run. 13 of 24 unsolved are wrong dones.
- Next: Fable Design 6 (generality: other agent-model pairs, a second benchmark, one live Settle arm).

## Design 6 (Fable, 2026-12-01): generality of Settle

| Run | Setup | Frozen pass rule (short) |
|---|---|---|
| A, batch 10 | terminus-2 + qwen3.8, 20 dev tasks, live settle stop, 40 trials | solved within +-5 of the simulated T; P95 stop lateness 5 s or less |
| B, batch 11 | Claude Code + qwen3.8 through the proxy, 59 fresh tasks, 118 trials, T simulated | losses 4 or fewer; AUC lower bound above 0; stream-seconds 0.80 or less |
| C1, C2 | TUA, state hash of the H5 snapshot as the signal; measure first, then live | see Fable's plan |
| D | terminus-2 + qwen3.6, 33 undrawn Django tasks | as B, scaled |
| E | Terminal-Bench 2 (optional) | as B |

- Fable: a pass on A and B plus one of C2 or D supports "a training-free, test-free stop on state stability, across
  3 agent-model pairs and 2 benchmarks, at about 0.65 of the server time and no loss of solves".
- Wrong dones (13 of 24 unsolved in batch 9) are left as the ceiling: without a verifier, the saved time cannot fix
  them (batch 7: no race rescued a wrong done).
- Claude's decisions: A and B now (built and launched by an Opus agent); C1 before D.

## Batch 10 result (2026-12-01)

Report: `spare-time-reports/batch10-settle-live.md`. 40 trials, 0 errors, no out-of-memory stall.
- Frozen verdict: **live Settle behaves as simulated.** Solved 29 of 40 (predicted 26.7); settled-pass 28 of 32; P95
  stop lateness 0.2 s; 0 processes left. Live - 8a simulated AUC +0.3 (-3.1 to +3.8) per 40.

## Batch 11 result (2026-12-01): Settle transfers to Claude Code

Frozen rule: all 4 primaries pass. Losses 1 of 118; delivered AUC T - C +17.5 (+12.5 to +22.8) of 118; stream-seconds
T / C 0.78; settled-pass given solved 83 of 84. Solved 101 vs 101. D(600) C 20, T 43. Saving smaller than terminus-2
(0.63). 18 of 118 trials ran during host out-of-memory stalls (flagged, kept). Room test 12 of 118: no Design 5.
Report: `spare-time-reports/batch11-settle-claude-code.md`. Batch 12 (TUA, C1) started its quiet gate at 18:59.

## Batch 12 result (2026-12-02): Settle does not carry over to TUA desktop tasks

Frozen rule: all 4 rules fail (fired 23 of 80; known 5 of 23; settle state = final given solved 3 of 6; unknowns 18 of
80). C2 not run. 12 of 80 trials failed at the Docker build (Ubuntu package servers not reachable; the apt mirror setting does not apply to builds); the verdict holds on
the 68 valid trials. The state changed again after the settle point in 18 of 23 fired trials; solved trials end at a
median of 444 s; 14 of 68 valid trials ran to 2400 s, none solved. Settle is scoped to coding agents (diff deliverable).
Report: `spare-time-reports/batch12-settle-tua.md`. Next: D (terminus-2 + qwen3.6, 33 undrawn Django tasks).

## Batch 13 queued (2026-12-02): Design 6 run D, Settle with terminus-2 + qwen3.6

- Frozen in `analysis-plan.md` ("Batch 13", TUA-Bench `7e4dc56`) before any trial: batch 9's arm with qwen3.6
  (output cap 32768 tokens) on the 33 undrawn fresh-pool Django tasks (pool 93 minus the seed-20261127 draw of 60;
  oracle 66 of 66 scored 1, nop 33 of 33 scored 0, none excluded), 2 rounds x 33 = 66 trials, 4 at once; batch 11's
  four primaries, losses at most 2 of 66. Self-test against a mock server (not counted): snapshots written, all 4
  requests with `max_tokens: 32768`. Django images need no apt at build; the agent's tmux install used the aarnet
  mirror without error (batch 12's build failures came from TUA Dockerfiles reaching archive.ubuntu.com directly).
- Tmux `d13` (`~/work/batch13.sh`): quiet gate, 2 rounds, grading, report to `~/work/batch13-report.md`, final line
  "BATCH 13 CHAIN DONE" in `~/work/d13.log`. At 03:59 the qwen3.6 server did not answer (connection refused); the gate
  waits for it. Expected: about 5 to 6 h after the server returns.
