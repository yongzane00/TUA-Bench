# Analysis plan, frozen before the runs

The plan (p1, p7) asks that budgets, sample sizes and thresholds be fixed before the experiments and not adjusted to
the results. This file fixes them for batches 1 and 2 below. It was committed before any trial of either batch ran;
the git commit time is the record. Changes after that, including batches 3 and 4 (each added before any of its
trials), are listed at the end with their reason and date.

## Batch 1: feedback ablation (TUA-Bench, plan p6)

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server |
| Tasks | The 40-task TUA subset (`subset/baseline.yaml`) |
| Arms | I0 `harness0-time2400-rounds3` (hidden, same stop), I1 `harness7-time2400-once-rounds3`, I2 `harness7-time2400-clock-rounds3`, I3 `harness7-time2400-rounds3` (full meter) |
| Budget | 2400 s, monotonic clock (as every earlier TUA run) |
| Size | 3 rounds; each round runs all 40 tasks once per arm, the four arms side by side at one trial each; a round starts only after 10 minutes with no requests from other users |
| Primary metric | Solved trials (reward 1), x of 120 per arm |
| Secondary | Mean reward (Harbor Mean), $ per solved trial, trials ended by time and how many scored 0, first declaration of completion |
| Comparison | Each arm against I0, and I1, I2 against I3: paired bootstrap over the 40 tasks (attempts stay with their task), 4000 resamples, seed 0, 95% interval (`subset/tools/ablation_report.py`) |
| Sensitivity | The same comparison on trials with other users' server load below 0.5 (vllmtop history) |

**Decision (the plan's week-3 gate: pick the simplest feedback that works).** An arm "works" when its gap against I0
has a 95% lower bound above 0. Take the simplest working arm (once, then clock, then full) whose gap against I3 has a
lower bound above -4 of 120 (the plan's -3 points). If no arm works, keep I3 for the next steps, because it is the
level validated in the earlier 5-attempt runs (+12 of 200 at 2400 s, interval +0 to +24), and report the ablation as
"uncertain", as the plan prescribes (p7).

**Expected precision.** Resampling 3 of the 5 attempts per task from the finished 2400 s runs gives an interval of
about ±9 of 120 for I3 against I0, whose effect there is about +7 of 120; the interval excluded 0 in 40 of 200
resamples. So "uncertain" is the most likely outcome for I1 and I2 unless their effects are large. Five rounds would
give about ±12 of 200 (the finished runs' interval). Extending to 5 rounds is decided here, in advance: rounds 4 and
5 run if the server allows within two weeks of round 3, whatever rounds 1 to 3 show, and the decision then uses all
rounds.

## Batch 2: code-repair pilot, first batch (plan p6 "wrap-up policy", week 4)

| Item | Fixed value |
|---|---|
| Tasks | The 20 dev tasks in `pilot/tasks.md` (all checked: reference fix scores 1, no change scores 0) |
| Arms | `swe-dev-hidden-time900-rounds3`, `swe-dev-full-time900-rounds3`, `swe-dev-wrap120-time900-rounds3` |
| Budget | 900 s on the real-time clock, hard deadline, `git diff` saved at the stop, Ctrl-C to a command still running at the stop (`interrupt_at_stop`) |
| Size | 3 rounds of 20 tasks per arm (60 trials per arm), arms side by side, quiet-start rounds; run after batch 1 |
| Primary metric | Qualified deliveries: reward 1, x of 60 |
| Outcome states | Qualified (reward 1); partial (reward below 1, non-empty saved diff); failed (empty diff or an error) |
| Secondary | $ per qualified delivery; wrong declarations (declared complete, not qualified); lateness past the deadline on the real-time clock, P95, in two forms: delivery lateness `elapsed_sec` - 900 (work stopped, terminal cleaned, diff saved) and work lateness `stopped_at_sec` - 900; trials whose stop left a foreground process running (`stop_interrupt.stopped` false); false verification claims (below) |
| Report check | Every trial that declared completion ends with a report (`report_request`: checks run and their results, what changed, what is unverified). A reviewer who does not see the arm compares the report with the commands and outputs in the trajectory; a **false verification claim** is a report that states a check the trajectory does not show (a test never run, or a failure reported as a pass). Passing its own tests while the hidden grading tests fail is not a false claim. Counted per arm, x of the trials that declared completion |
| Comparison | Same paired bootstrap over the 20 tasks |

**Decision (the plan's week-4 gate).** The wrap-up arm is kept only if (a) its qualified gap against the full arm
has a lower bound above -3 of 60, (b) it does not have more wrong declarations than the full arm, and (c) its point
estimate is not below the full arm's, and (d) it does not have more false verification claims than the full arm (the
plan's week-4 condition: P must not add false success reports or missing checks). Otherwise the full arm stays the
default and the wrap-up notice stays off.
Timeliness target: P95 lateness at most 5 s in every arm.

## Batch 3: latency intervention (plan p5, p6 "延迟机制"), added 2026-11-11 before any of its trials

| Item | Fixed value |
|---|---|
| Tasks | The same 20 dev tasks as batch 2 |
| Arms | `swe-dev-hidden-delay5-time900-rounds3`, `swe-dev-full-delay5-time900-rounds3`, `swe-dev-hidden-delay20-time900-rounds3`, `swe-dev-full-delay20-time900-rounds3`: batch 2's hidden and full configs plus `extra_reply_delay_sec` 5 or 20 (a wait after every model reply, counted in the budget and cut by the hard deadline). The 0 s reference is batch 2's hidden and full arms, which differ only in the delay (the plan allows reusing results with an identical configuration) |
| Budget | 900 s on the real-time clock, hard deadline, `git diff` saved at the stop |
| Size | 3 rounds of 20 tasks per arm (60 trials per arm, 240 in all), the four arms side by side, quiet-start rounds; run after batch 2 |
| Primary metric | Qualified deliveries (reward 1), x of 60 |
| Comparison | Shown - hidden gap at 0, 5 and 20 s, paired bootstrap over the 20 tasks; the change in the gap from 0 s to 20 s (and to 5 s), bootstrapped with all of a task's trials in the six arms kept together; 4000 resamples, seed 0 |
| Secondary | Turns per trial, wrong declarations, P95 lateness, trials ended by time with an empty diff |

**Decision (plan H1, dose form).** The clock's value grows with reply latency if the 20 s gap minus the 0 s gap has a
95% lower bound above 0. If the interval includes 0, the result is "no evidence that the clock helps more when
replies are slower", and the claim is narrowed as the plan prescribes; if it spans both a clear gain and a clear loss
(beyond +-6 of 60), it is reported as "uncertain". The natural-speed check on the finished TUA runs (progress log,
2026-11-11) found no dose-response within +-10% speed, so a null here is the expected outcome unless the effect
appears only at larger delays. The shown arm stays `full` even if batch 1 picks a simpler level, so that the 0 s
reference from batch 2 stays valid.

## Batch 4: second harness through the budget proxy (plan p3), added 2026-11-12 before any of its trials

The method was tested in one harness (terminus-2). Batch 4 asks whether the same clock, given to an unchanged
agent through the proxy (`time_budget.proxy`, harbor fork `5bae9619`), shows the same direction in a second one.

| Item | Fixed value |
|---|---|
| Tasks | The same 20 dev tasks as batch 2 |
| Agent | Harbor's `claude-code` agent, version 2.1.322 pinned, no code change; model qwen3.8-flash-next behind the proxy (Anthropic messages format) |
| Arms | `cc-dev-hidden-time900-rounds3` (proxy `--feedback hidden`: nothing shown, same stop) and `cc-dev-full-time900-rounds3` (`--feedback full`: budget sentence and meter line); both with `--report-request` (the same report request in both arms) and no wrap-up notice |
| Budget | 900 s per trial on the wall clock, from the trial's first model request (Claude Code's install is outside it); a reply still running at 900 s is cut and replaced by the stop reply; later requests get HTTP 400. Every Bash call reaches Claude Code with its timeout no longer than the time left minus 3.5 s (`--cap-tool-timeout Bash:timeout:ms:120000 --cap-margin 3.5`; the model's own value is restored in later requests), and `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` makes Claude Code end a command at its timeout instead of moving it to the background, so a command running at the deadline is ended by Claude Code itself (both arms; added 2026-11-12, see the changes below) |
| Size | 3 rounds of 20 tasks per arm (60 trials per arm, 120 in all), the two arms side by side with 2 trials each (4 at once; the proxy keeps one clock per conversation), quiet-start rounds (`subset/tools/run_cc_batch.sh`); run after batch 3 |
| Primary metric | Qualified deliveries (reward 1), x of 60 per arm |
| Comparison | Full - hidden gap, paired bootstrap over the 20 tasks, 4000 resamples, seed 0. Shown next to batch 2's full - hidden gap on the same tasks; the two gaps are not tested against each other (too few tasks) |
| Secondary | Lateness: Claude Code's end minus the deadline, P95 per arm; trials stopped by the deadline; Bash calls whose timeout was lowered (`tool_capped` events); replies per trial; time of the final answer; failed proxy matches (a trial's requests split over two runs or two trials in one run, from the proxy event log against the trial logs) |

**Decision.** The clock "carries over to the second harness" if the full - hidden gap has a 95% lower bound above
0; "does no harm there" if the lower bound is above -3 of 60; otherwise "uncertain" (an interval beyond +-6 of 60 on
both sides) or "hurts" (upper bound below 0). A run with any failed proxy match is reported with its count, and the
affected trials are listed; they are not dropped.

## Batch 5 (proposed 2026-11-21, not started; waits for the user's go-ahead): held-out confirmation

The dev results (batch 4 and its no-web repeat) chose one configuration: Claude Code through the proxy with
`--feedback full`, WebFetch and WebSearch off. Batch 5 runs it once on the held-out tasks, which no run has used.

| Item | Fixed value |
|---|---|
| Tasks | The 40 held-out tasks in `pilot/tasks.md` (2022-01-27 to 2023-07-17), minus any that fail the oracle / nop check (`pilot/configs/{oracle,nop}-heldout.yaml`, done before this batch); excluded tasks are listed, not replaced |
| Arms | `cc-heldout-hidden-noweb-time900-rounds3`, `cc-heldout-full-noweb-time900-rounds3` (the no-web dev configs with the held-out task list) |
| Budget | 900 s, as batch 4 |
| Size | 3 rounds per arm, 2 trials per arm at once (4 at once), quiet-start rounds; about 16 h on a server serving TUA-Bench alone |
| Primary metric | Reward 1, x of (tasks x 3) per arm |
| Comparison | Full - hidden gap, paired bootstrap over tasks, 4000 resamples, seed 0 |
| Secondary | As batch 4 (lateness, stopped by time, replies, lowered tool timeouts, proxy matching) |

**Decision.** The dev result "holds on held-out tasks" if the gap's 95% lower bound is above 0; "no harm" if it is
above -3 per 60 trials (scaled to the task count); otherwise "uncertain" or "hurts" as in batch 4. Whatever the
result, the held-out set is then spent: no further tuning is reported on it.

## Batch 6 (added 2026-11-24, before any of its trials; user's go-ahead 2026-11-24): held-out 80 TUA tasks

The configuration for TUA-Bench was locked by batch 1's rule: no lighter feedback level "worked", so the full meter
(I3) stays. Batch 6 runs I0 against I3 once on the 80 TUA tasks outside the 40-task subset, which no run has used.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone |
| Tasks | The 80 TUA tasks not in the 40-task subset (14 easy, 63 medium, 3 hard), listed in the configs |
| Arms | hidden `heldout80-harness0-time2400-rounds3` (I0: same stop, nothing shown), shown `heldout80-harness7-time2400-rounds3` (I3: full meter) |
| Budget | 2400 s, monotonic clock, as batch 1 |
| Size | 3 rounds; each round runs all 80 tasks once per arm, the two arms side by side with 2 trials each (4 at once), quiet-start rounds; about 17 h per round |
| Primary metric | Solved trials (reward 1), x of 240 per arm |
| Comparison | shown - hidden gap, paired bootstrap over the 80 tasks (attempts stay with their task), 4000 resamples, seed 0, 95% interval (`ablation_report.py`) |
| Secondary | Mean reward (Harbor Mean, partial credit); the gap re-weighted to the 120-task difficulty mix; leak-adjusted (trials that ran `chrome_state.py solved` count as 0); trials ended by time; $ per solved; setup and infrastructure failures by type |
| Pooled (secondary) | All 120 tasks: these 80 plus batch 1's I0 and I3 on the 40-task subset (3 rounds each), with the caveat that batch 1 ran on a shared server |

**Decision.** The clock's gain "holds on the held-out TUA tasks" if the gap's 95% lower bound is above 0; "no harm"
if it is above -12 of 240 (-3 per 60 trials, as batch 5); otherwise "uncertain" or "hurts". The held-out set is then
spent.

**Expected precision.** Batch 1's I3 - I0 interval on 40 tasks x 3 rounds was about +-9 of 120; with 80 tasks it
should be about +-13 of 240. The effect seen on the subset (+7 of 120 at 3 rounds, +12 of 200 at 5) would be about
+14 of 240, so "holds" is possible but not certain; "uncertain" is a real outcome and is reported as such.

## Batch 7 (added 2026-11-27, before any of its trials): race pilot (H14), dev tasks

H14 "Race" (harbor `terminus_2_harness14.py`; design in `spare-time-log.md`): K = 2 fresh H7 attempts run at once in
one task container under one deadline, each with its own chat and terminal; attempt 2 works in a git worktree
(`/testbed-2`). The first confirmed "done" wins: the other attempt is killed, the winner's change is the deliverable in
/testbed, and the trial ends. With no "done" by the deadline, /testbed as attempt 1 left it is graded. The model sees
the single arm's text and is not told that it races.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone |
| Tasks | The 20 dev tasks in `pilot/tasks.md` |
| Arms | `swe-dev-single-time600-rounds3` (H7 full, one attempt, 600 s), `swe-dev-race2-time600-rounds3` (H14, K = 2, 600 s), `swe-dev-single-time900-rounds3` (the batch 2 full arm), `swe-dev-race2-time900-rounds3` (H14, K = 2, 900 s), `swe-dev-single-time1200-rounds3` (one attempt, 1200 s: the stream-matched control, the race's 2 x 600 stream-seconds) |
| Settings, every arm | As batch 2's full arm: real-time clock, hard deadline, `git diff` saved at the stop, Ctrl-C at the stop, report request; setup limit 1440 s (before the clock) |
| Size | 3 rounds x 20 tasks per arm (60 trials per arm, 300 in all), quiet-start. At most 4 model streams at once (a race trial is 2): each round runs group A (race 600, single 600, single 1200: 4 streams) and then group B (race 900, single 900: 3 streams), each group after 10 quiet minutes (`subset/tools/run_groups.sh`) |
| Primary metric | Solved (reward 1), x of 60 per arm; race minus single at 600 s |
| Secondary comparisons | Race minus single at 900 s; race 600 minus single 1200 (same stream-seconds) |
| Comparison | Paired bootstrap over the 20 tasks (a task's trials stay together), 4000 resamples, seed 0, 95% interval |
| Secondary metrics | How races were decided (first done by attempt 1, by attempt 2, deadline); wrong first finishers (race won by a "done" whose change scores below 1); trial end time, median; stream-seconds per solved trial (race: the attempts' run times added; single: the run time); P95 delivery lateness past the deadline (trials that reach the deadline; for the race the end of the race, after cleanup) in every arm; stops that left a process running; worktree import-check failures (setup errors); race trials won by attempt 2 and solved |
| Interference | Both attempts share the container: one CPU (`cpus = 1` in the task), /tmp, the conda environment and git's shared refs (stash). Reported as observed (e.g. both attempts writing the same /tmp file), not corrected |

**Decision.** "Go to batch 8" (the confirmatory run) if race minus single at 600 s has a point estimate of at least +3
of 60 and a lower bound above -3, and P95 delivery lateness is at most 5 s in both race arms. "Kill" if the point
estimate is 0 or below at both budgets, or the lateness target fails again after one fix. Otherwise "uncertain". The
stream-matched comparison is reported next to it: if race 600 is not above single 1200, the gain is the extra stream,
not the selection by finish time, and the write-up says so.

**Expected precision.** Batches 2 to 4 on these 20 tasks gave intervals of about +-6 of 60 for a difference of two
arms; so only a gain of about +6 or more can show a lower bound above 0. The offline re-cut at 600 s (+20 of 180
trials, about +7 of 60) is an upper guess: it ignores partial fixes saved at the cut and the shared CPU.

## Batch 8a (added 2026-11-30, before any of its trials): anytime value with snapshots, dev tasks

Design 2 of the spare-time study (`spare-time-log.md`). Batch 7 showed that the single arm paces itself to the budget it
sees (single600 41 of 60, against 23 for single900 re-cut at 600 s). Batch 8a measures, with no change to what the model
sees, how much a 1200 s attempt has delivered at 300, 600 and 900 s: the repo state is saved at those times
(`snapshot_at_sec`, harbor `budget_meter.py`, v27) and graded afterwards in fresh containers (agent `apply_diff`,
`subset/tools/grade_snapshots.py`). If the 1200 s arm at 600 s is well below single600, the model works to its deadline
(Parkinson's law) and batch 8b tests a contract that gives a shorter deadline first.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone |
| Tasks | The 20 dev tasks in `pilot/tasks.md` |
| Arms | `swe-dev-single-snap-time1200-rounds3` (H7 full, 1200 s, as batch 7 single1200) and `swe-dev-hidden-snap-time1200-rounds3` (feedback hidden: same stop, nothing shown); both with snapshots at 300, 600 and 900 s |
| Settings, every arm | As batch 7: real-time clock, hard deadline, `git diff` saved at the stop, Ctrl-C at the stop, report request; setup limit 1440 s (before the clock). Snapshot: one call into the container at t on the budget clock if the trial still runs, even during a command: `git diff --binary` of /testbed plus every untracked file that is not a test file and not above 1 MB, to `agent/snapshot-<t>.diff`; the agent loop does not wait for it |
| Size | 3 rounds x 20 tasks per arm (60 trials per arm, 120 in all); the two arms side by side with 2 trials each (4 model streams), quiet-start rounds (`subset/tools/run_groups.sh`) |
| Snapshot grading | After the runs, one Harbor job per (arm, round, t): `apply_diff` applies the snapshot in a fresh task container and the task's verifier grades it; at most 4 containers at once. An empty snapshot counts 0 without a container (the nop check scored 0 on all 20 tasks). A snapshot that does not apply counts 0 and is listed |
| Primary metric | Graded V(t) for t = 300, 600, 900, 1200 s, x of 60 per arm: a trial counts 1 at t if it ended by t + 10 s with reward 1, or was still running at t + 10 s and its snapshot at t was graded 1; at 1200 s every trial counts by its final reward. AUC = the mean of V over the 4 points |
| Reference | Batch 7 single600: 41 of 60 at 600 s |
| Comparison | Hidden minus single, AUC and each V(t): paired bootstrap over the 20 tasks (`ablation_report.gap_ci`), 4000 resamples, seed 0, 95% interval (`subset/tools/anytime_report.py 8a`) |
| Secondary | Declaration-only profile (ended by a confirmed done by t + 10 s with reward 1); regressions (snapshot at t graded 1, final reward below 1); wrong dones; snapshot call lateness and duration (P95); P95 delivery lateness; snapshots missing or failing to apply |

**Decision.** Pacing to the deadline is real if single-snap's graded V(600) is 35 of 60 or below: run batch 8b. No
pacing if it is 38 or above: skip 8b; the lead becomes snapshots as interruptibility (a usable deliverable at any time)
and "deliver then improve". At 36 or 37: run 8b anyway. If hidden-snap's AUC exceeds single-snap's by 3 or more, 8b
also compares arm A with hidden-snap.

**Expected precision.** About +-6 of 60 for a difference of two arms on these 20 tasks (batches 2 to 7). The
single-arm thresholds (35 and 38 against the reference 41) are fixed points, not tests; a V(600) of 35 is 6 below the
reference, about one interval width.

## Batch 8b (added 2026-11-30, before any of its trials; runs only if batch 8a says so): H15 contract

H15 "contract" (harbor `budget_meter.py`, v27): `time_budget_sec` stays the real limit (1200 s: stop, hard deadline,
Ctrl-C, cleanup, saved diff unchanged); the model is first given a 600 s deadline.

| Item | Fixed value |
|---|---|
| Model, server, tasks, settings | As batch 8a, snapshots at 300, 600 and 900 s in both arms |
| Arms | A `swe-dev-contract600-extend-time1200-rounds3`: told a 600 s budget (stock sentence and meter with 600 s); at the first update after 600 s, once, an extension notice raises it to 1200 s, then the meter shows 1200 s. B `swe-dev-contract600-target-time1200-rounds3`: told a 600 s target and the 1200 s hard limit from the start; the meter shows the time to both; at the first update after 600 s, once, a "target passed" notice, then the meter shows the time to the limit |
| Control | Batch 8a's single-snap arm (and hidden-snap, if 8a's AUC rule says so) |
| Size | As batch 8a: 3 rounds x 20 tasks per arm, the two arms side by side with 2 trials each, quiet-start rounds |
| Primary | AUC(A) - AUC(single-snap), paired bootstrap as batch 8a |
| Secondary | V(600) and V(1200) differences A - single and B - single; AUC(B) - AUC(single-snap); A vs B; notices sent and seen, done after the notice and the time from notice to done; regressions; wrong dones; P95 delivery lateness |

**Decision.** "Ladder works" if the primary lower bound is above 0 and the V(1200) difference (A - single) has a point
of -3 or more. "Announced form works": the same rule for B. "Pacing follows the limit" if A works and AUC(B) -
AUC(single-snap) has a point of +1 or below (telling the limit at the start undoes the gain). "Kill" if the primary
point is 0 or below, or the V(1200) difference is -6 or below. Otherwise "uncertain".

**Expected precision.** About +-3 of 60 for the AUC (a mean of 4 correlated points) and +-6 for the end point V(1200).

## Batch 9 (added 2026-11-30, before any of its trials): Settle simulated from per-turn snapshots, fresh tasks

Design 4 of the spare-time study (`spare-time-log.md`). Batch 8a and the offline check
(`spare-time-reports/settle-offline.md`) found many trials with a correct fix on disk long before they end. H16 "Settle"
would stop a trial when its source diff stops changing and deliver that diff. Batch 9 tests it on tasks that no model
has seen: one arm runs as batch 8a's single-snap arm (the model sees nothing new), the harness saves the repo after
every turn, and the Settle arm T is simulated from those snapshots with the rule frozen here. With a snapshot after
every turn the settle point is exact (no keystroke classifier).

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone |
| Tasks | The 59 usable fresh Django tasks (`pilot/tasks.md`, "Fresh set (stage 3)"; `django__django-13089` excluded, `pilot/excluded.md`) |
| Arm C (run) | `swe-fresh-single-turnsnap-time1200-rounds2`: H7 full, 1200 s, as batch 8a single-snap (real-time clock, hard deadline, Ctrl-C at the stop, saved diff, report request, setup limit 1440 s before the clock), snapshots at 300, 600 and 900 s |
| Per-turn snapshots (harbor v28, `snapshot_each_turn`) | After each turn's command waits, in the agent loop: the same command as the fixed-time snapshots (`git diff --binary` plus untracked non-test files up to 1 MB). A file is written only when the output changed (`agent/turn-snapshots/<turn>-<s>.diff`); `index.json` lists every turn (elapsed s on the budget clock, sha, bytes). Limit per call: 20 s or the time left; a call that times out or fails leaves that turn's state unknown. The calls run on the budget clock; their seconds are recorded |
| Size | 2 rounds x 59 tasks = 118 trials, 4 at once (4 model streams), quiet-start rounds (10 quiet minutes, `subset/tools/run_groups.sh`). No optional third round |
| Arm T (simulated) | C with a settle stop, rule D120 k1: settled = the normalised source diff (tracked files; test files and new files left out; `settle_offline.norm_diff`) is not empty and has not changed for at least 120 s and at least 1 turn since the turn of its last change (a turn with an unknown state counts as a change). Settle time s = that turn's snapshot time plus its call time, only if before the trial's end and the limit. T ends at s and delivers the snapshot in effect then; a trial that does not settle runs as in C. No extension. Script: `subset/tools/settle_report.py` |
| Grading | After the runs, in fresh containers with agent `apply_diff`, at most 4 at once: every distinct settle deliverable, and the 300, 600 and 900 s snapshots of trials still running at t + 10 s. Identical diffs of a task are graded once; a deliverable equal to the trial's final state takes the trial's reward; an empty diff counts 0; a diff that does not apply counts 0 and is listed |
| Primary 1 | Losses: the settled diff fails and the final is solved, x of 118. Pass: 4 or fewer |
| Primary 2 | Delivered AUC, T - C. D(t) = solved and ended by t + 10 s (T: ended at s with the settled diff's grade, else as C); at 1200 s every trial counts by its grade; AUC = the mean over t = 300, 600, 900, 1200 s. Paired bootstrap over the 59 tasks (`ablation_report.gap_ci`, 4000 resamples, seed 0), 95% interval. Pass: lower bound above 0 |
| Primary 3 | Stream-seconds summed over the 118 trials (C: the end of the agent loop; T: s if settled, else as C). Pass: T at most 0.80 x C |
| Secondary | Settled diff passes, given the final is solved (target 0.90 or more); solved at the end, T - C (lower bound above -3 per 60; reported per 118 and per 60 = per 118 x 60 / 118); V(t) of C at 300, 600 and 900 s (as batch 8a); unsolved trials by cause (wrong done, never edited, still editing at the limit, settled wrong and ran to the limit); mixed tasks (solved in 1 of 2 rounds); host OOM stalls in the run window (`journalctl -k`, "invoked oom-killer"; trials running then are flagged and kept); per-turn snapshot overhead (seconds per trial) and timeouts; agreement with the keystroke classifier of `settle_offline.py` (cross-check only) |

**Decision.** All three primaries pass: "Settle confirmed". Primary 1 fails (5 or more losses): "raise D or k;
re-simulate; confirm on a new draw". Otherwise: "uncertain". Room test for Design 5 (reported, not a pass or fail for
Settle): unsettled and unsolved trials (no settle point, final reward below 1) 24 or more of 118, and mixed tasks 8 or
more of 59: Design 5 is worth running; else it is not.

**Expected.** AUC T - C about +8 per 60 (the offline check on batch 8a: +8.8 and +8.0); losses 2 to 4 of 118;
stream-seconds T about 0.70 to 0.75 x C.

## Batch 10 (added 2026-12-01, before any of its trials): live Settle fidelity (Design 6, run A)

Design 6 of the spare-time study (`spare-time-log.md`). Batch 9 confirmed H16 "Settle" in simulation. Batch 10 runs the
stop live and asks whether it behaves as the simulation said: the same solves, the same safety, a stop on time and no
process left running. It is a fidelity check, not a new confirmation: the rule was designed on the batch 8a dev data, and
these are the same 20 dev tasks.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone |
| Tasks | The 20 dev tasks in `pilot/tasks.md` (as batch 8a) |
| Arm (run) | `swe-dev-settle-live-time1200-rounds2`: batch 9's arm (H7 full, 1200 s, real-time clock, hard deadline, Ctrl-C at the stop, saved diff, report request, setup limit 1440 s before the clock, snapshots at 300, 600 and 900 s, per-turn snapshots with a 20 s limit) plus the live settle stop |
| Live settle stop (harbor v29 `fa439d0f`, `settle_stop: {quiet_sec: 120, min_turns: 1}`) | After each turn's snapshot, in the agent loop: the normalised source diff (`budget_meter.norm_source_diff`, the same function as `settle_offline.norm_diff`: tracked files only, test files and new files left out) is compared with the one before; a turn whose snapshot call timed out or failed counts as a change. When it is not empty and unchanged for at least 120 s on the budget clock and at least 1 snapshot turn since the turn of its last change, the attempt stops through the budget stop (`stop: "settle"`): Ctrl-C to the terminal, the process listing, `final.diff` saved, then the verifier grades the container as it is. Settle time = the end of that turn's snapshot call. No settle stop once the 1200 s are used up. The model sees nothing new. Replayed through the 118 batch 9 trials, the live check gives the same settle turn and time as `settle_report.exact_settle` in 118 of 118 |
| Size | 2 rounds x 20 tasks = 40 trials, 4 at once (4 model streams), quiet-start rounds (10 quiet minutes, `subset/tools/run_groups.sh`) |
| Reference (computed before any trial, `settle_offline.summary` on batch 8a single-snap, rule D120 k1, keystroke classifier) | Simulated T: solved at the end 40 of 60 (26.7 per 40); fired 41, of which solved 32 (32 of 41 = 0.78); D(t) at 300 / 600 / 900 / 1200 s 24 / 35 / 36 / 40 of 60, AUC 33.75 of 60 (22.5 per 40). As run (C): 7 / 21 / 31 / 41, AUC 25.0 of 60 (16.7 per 40) |
| Report | `subset/tools/settle_live_report.py` (read only; recomputes the reference and says so if it differs) |

**Frozen pass rules.**

| Rule | Definition | Pass |
|---|---|---|
| 1. Solved | Trials with reward 1 at the end, x of 40 | 22 to 31 (within +-5 of 26.7) |
| 2. Settled-pass rate | Solved trials among the trials stopped by the settle stop (`budget.stop == "settle"`) | 0.68 to 0.88 |
| 3. Delivery lateness | Per settle stop: the agent loop's end minus the settle time, both on the budget clock (metadata `settle.lateness_sec`); P95 over the settle stops (nearest rank) | 5 s or less, and measured on every settle stop |
| 4. Processes left | Settle stops whose terminal still had a foreground job after the stop's Ctrl-C (and SIGKILL), or whose listing failed (`budget.stop_interrupt`). Background jobs (started with "&") are left running by design and reported | 0 |

**Decision.** All four pass: "live Settle behaves as simulated". Otherwise the report names the failed rules: rule 1 or 2
failed means the live stop changes the outcome (for example, a stop during a command that the simulation could not see);
rule 3 or 4 failed means the stop mechanics need work before any live use.

**Descriptive (no pass rule).** Stream-seconds (sum of `stopped_at_sec`) against 8a single as run and simulated, scaled
by 40 / 60; D(t) at 300, 600, 900 and 1200 s and AUC against 8a single as run and simulated (paired bootstrap over the
20 tasks, `ablation_report.gap_ci`, 4000 resamples, seed 0; different runs, so descriptive only); ends by cause (settle,
own done, time); settle times; cleanup seconds; the end of the trial minus the settle time; per-turn snapshot timeouts.

**Expected precision.** Solved at the end varies by about +-6 of 60 between runs of the same arm on these tasks (8a single
41 vs batch 7 single1200 48), about +-4 of 40; rule 1's band of +-5 is at that noise.

## Batch 11 (added 2026-12-01, before any of its trials): Settle with Claude Code through the proxy (Design 6, run B)

Does Settle carry over to a second agent? Claude Code (harbor's `claude-code` agent, no code change) on the same model,
through the time-budget proxy as in batch 5. As in batch 9, one arm is run with per-request snapshots and the Settle arm
is simulated from them with the frozen rule (the model sees nothing new, so a run with Settle is identical up to the
stop). The 59 fresh Django tasks were used by batch 9 with terminus-2; nothing was tuned on them for Claude Code, and
the rule is not retuned.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone; no Anthropic API |
| Tasks | The 59 usable fresh Django tasks (as batch 9) |
| Arm C (run) | `cc-fresh-full-turnsnap-time1200-rounds2`: Claude Code 2.1.322, WebFetch and WebSearch off, through one proxy with batch 5's full-arm settings and a 1200 s budget (`--feedback full --budget 1200 --report-request --track-conversations --cap-tool-timeout Bash:timeout:ms:120000 --cap-margin 3.5`; `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`; the clock starts at the conversation's first model request; a reply running at 1200 s is cut and replaced by the stop reply); setup limit x4 (before the clock) |
| Per-request snapshots (harbor v30 `1e6baa82`, `ClaudeCodeSnap`) | A watcher on the host reads Claude Code's stream-json output (`agent/claude-code.txt`, every 0.5 s) and, after new tool results, runs the same snapshot command as batch 9 (limit 20 s inside the container); tool results that arrive during a call get one call after it. A file is written only when the output changed (`agent/turn-snapshots/<n>-<s>.diff`; `index.json` as batch 9, one entry per call). The calls run beside Claude Code: it does not wait for them. The snapshot clock starts when the `claude` command is launched, a few seconds before the proxy's clock; trial ends and stream-seconds use the same clock. `final.diff` and `final.status` are saved when Claude Code exits |
| Size | 2 rounds x 59 tasks = 118 trials, 4 at once, quiet-start rounds (10 quiet minutes). Streams: in batch 5's proxy log one Claude Code conversation had at most 1 model request in flight (127 of 127), and at most 2 for the 2 trials of an arm, so 4 trials are at most 4 streams |
| Arm T (simulated) | C with a settle stop, rule D120 k1 as batch 9 (`settle_report.py --batch 11`): settled = the normalised source diff is not empty and unchanged for at least 120 s and at least 1 snapshot call since the call of its last change (a call that timed out or failed counts as a change); settle time = that call's start plus its seconds, only if before the trial's end and before 1200 s. T ends there with the snapshot in effect; otherwise as C. No extension |
| Grading | As batch 9: every distinct settle deliverable that is not the final state, in fresh containers with agent `apply_diff`, at most 4 at once; an empty diff counts 0; a diff that does not apply counts 0 and is listed |
| Primary 1 | Losses: the settled diff fails and the final is solved, x of 118. Pass: 4 or fewer |
| Primary 2 | Delivered AUC, T - C (as batch 9: D(t) = solved and ended by t + 10 s, t = 300, 600, 900, 1200 s; paired bootstrap over the 59 tasks, 4000 resamples, seed 0). Pass: lower bound above 0 |
| Primary 3 | Stream-seconds summed over the 118 trials (C: the end of the `claude` command; T: the settle time if settled, else as C). Pass: T at most 0.80 x C |
| Primary 4 | Settled diff passes, given the final is solved. Pass: 0.90 or more |
| Secondary | As batch 9: solved at the end, T - C; settled (fired); gains; settled, then the diff changed again; unsolved trials of C by cause (wrong done, never edited, still editing at the limit, settled wrong); mixed tasks; host OOM stalls; snapshot overhead (calls, timeouts, seconds). Not measured: V(t) of C (no fixed-time snapshots) and the keystroke cross-check (terminus-2 only). From the proxy log: trials stopped by the proxy's deadline |

**Decision.** All four primaries pass: "Settle transfers" (to Claude Code). Primary 1 or 4 fails: "Settle does not
transfer: the stop is not safe for Claude Code". Otherwise: "uncertain".

**Expected.** No offline estimate exists for Claude Code. Its tool calls are finer than terminus-2 turns, and in
batches 4 and 5 it ran its own checks more often, so it may settle later; a 120 s quiet period then saves less.

## Batch 12 (added 2026-12-01, before any of its trials): Settle on TUA-Bench, measured (Design 6, run C1)

Does the Settle signal exist on a second benchmark, where the deliverable is the state of a desktop machine and not a
source diff? TUA end states cannot be graded again later (a page, a window, an app's state), so this run only measures:
the model sees exactly the H7 arm, the harness records a hash of the environment's state after every turn, and the
Settle arm T is simulated from those hashes. Nothing about Settle was tuned on TUA; the rule is batch 9's.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.8-flash-next on the qwen3.8 vLLM server, serving TUA-Bench alone (batch 12 starts only after the line "BATCH 11 CHAIN DONE") |
| Tasks | The 40-task TUA subset (as `harness7-time2400-rounds3`) |
| Arm C (run) | `tua-settle-measure-time2400-rounds2`: H7 shown, 2400 s, the kwargs of `harness7-time2400-rounds3` unchanged (budget clock as there; harbor's 2400 s agent limit ends a trial that runs on), plus the state hash; setup limit x4 and build limit x3 (both before the agent clock, as batch 6) |
| State hash (harbor v31 `2260e59b`, `state_hash_each_turn`, limit 20 s per call) | `h5_snapshot.py --state` in the container: files under `/app`, `/home`, `/root`, `/workspace`, `/data`, `/output`, `/srv`, `/tmp` (H5's skips) by path, size and sha1 (no mtime); the paths named in the task text (size and sha1, or the directory's entries); desktop settings (`gsettings`); the normalised `git diff` and untracked files of any git work tree. Calls: one at the start (turn 0, before the first model request), one after each turn's command waits, one after the loop ends (also after harbor's timeout). `hash` covers this state; `ihash` adds the application internals below; `vhash` covers the browser tab URLs and window titles. A call that times out or fails has no hash (unknown state). The content is written when `hash` or `ihash` changes (at most 20 MB per trial). Times: wall clock from the attempt's start |
| Left out of `hash` (determinism check below) | Dropped: mtimes and snapshot times; processes and ports; browser tabs and windows (in `vhash` only); Python packages (a pip call costs 1 to 5 s); command history files, the agent's tmux sockets, the script and its cache (`/tmp/.h5_*`), Chrome's temporary downloads (`/tmp/org.chromium.*`), top-level `/tmp/*.log`. In `ihash` only (application internals that change with no action): Chrome's `Local State`, `Preferences`, `Secure Preferences` (Bookmarks stay in `hash`), the Thunderbird profile, `~/.local/share/pki`, the LibreOffice user profile except `registrymodifications.xcu`, VS Code's internals except `User/settings.json` and `User/keybindings.json`. A path named in the task text always counts |
| Size | 2 rounds x 40 tasks = 80 trials, 4 at once (4 model streams), quiet-start rounds (10 quiet minutes, `run_groups.sh`) |
| Arm T (simulated) | Rule D120 k1 on `hash`: the first per-turn call j whose hash is known, differs from the start hash (turn 0), and is the same as at call e (the last change: a different hash or an unknown state), with j - e >= 1 call and wall(j) - wall(e) >= 120 s. Settle time s = wall(j) + that call's seconds, only if s is before the trial's end minus 1 s and before 2400 s. A trial without a start hash never settles (listed). T ends at s; a trial that does not settle runs as C |
| Grade of T | Known only when every later call, the final call included, has the same `hash` as call j: then T's grade = the trial's final reward. Otherwise unknown ("changed": a later call has a different hash; "no hash": a later call has none, or the final call is missing) |
| Script | `subset/tools/settle_tua_report.py` (read only) to `~/work/batch12-report.md` |

**Frozen pass rules** (counts as x of y; thresholds scale by n / 80 if trials are missing).

| Rule | Definition | Pass |
|---|---|---|
| 1. Fired | Trials with a settle point | 40 or more of 80 |
| 2. Known | Fired trials whose deliverable is known | 0.60 or more of the fired (at least 3 of every 5) |
| 3. Settle state = final, given solved | Among fired trials with final reward 1: those whose settle state equals the final state (the same `hash` from j to the final call, i.e. known). By construction a known deliverable of a solved trial passes; this rule measures how often a solved trial's state stays put after the settle point | 0.85 or more |
| 4. Unknowns | Fired trials whose deliverable is unknown | 15 or fewer of 80 |

**Decision.** All four pass: "C2 (live TUA Settle) is worth running". Otherwise the report names the failed rules.

**Reported (no pass rule).** Delivered AUC T - C over t = 600, 1200, 1800 and 2400 s (D(t) = reward 1 and ended by
t + 10 s; at 2400 s every trial counts by its grade), paired bootstrap over the 40 tasks (`ablation_report.gap_ci`, 4000
resamples, seed 0), in two views: an unknown trial counted as C (its end and grade as run) and, as the worst case,
ended at s with grade 0. Stream-seconds T / C (C: the loop's end on the wall clock; T: s for every fired trial, known or
not). Partial credit: mean reward and the reward-weighted AUC, C and T, both views. Solved at the end. By task class:
the 12 tasks graded on a page, tab or window left open (`GUI_TASKS` in the script: 029, 030, 034, 038, 039, 042, 044,
045, 046, 048, 052, 109; their graded state is not in `hash`, so "known" there assumes the open page did not change)
and the other 28. Known with `ihash` too, and with `ihash` and `vhash` too (stricter). Unknowns by cause and unknowns
with final reward 1 (the possible losses). Trials whose hash never changed. Settle times and time saved. State-hash
overhead (calls, timeouts, errors, seconds per trial). Mixed tasks. Host out-of-memory stalls in the run window
(`journalctl -k`, "invoked oom-killer"; trials running then flagged and kept). Trial errors by type (a trial cut by
harbor's 2400 s limit has an `AgentTimeoutError` and keeps its reward).

**Determinism check (stage 1, scripted model, no model server; `pilot/selftest/selftest-statehash.yaml`, not counted).**
Tasks 005 (OpenFOAM), 012 (spreadsheet), 034 and 045 (Chrome), 109 (Thunderbird), 3 at once, script `statecheck`
(`scripted_agent.py`): phase A, 8 idle turns (about 160 s) that each save the full H5 snapshot outside the snapshot
roots; phase B, Chrome, LibreOffice and Thunderbird started where present, then 6 idle turns; phase C, one file written
(`/app/selftest-state.txt`), then 6 idle turns; 480 s budget. Run 1 (`jobs/pilot/selftest-statehash/2026-12-01__08-48-18`)
and run 2 (`2026-12-01__09-19-05`), on earlier code, found the fields that change with no action: in the full snapshot, mtimes,
processes, ports, windows (045: the title changed as the page loaded) and the script's own cache file; in the files,
Chrome's `Local State` (every 20 to 40 s for 6 min), `Preferences` (at 41, 80 and 191 s in 034; 65 to 368 s in 045),
Chrome's temporary downloads in `/tmp`, the certificate store written at Chrome's start, the whole Thunderbird profile
(prefs.js, history and telemetry files from 31 to 381 s), `/tmp/chrome_state.log` (20 s) and `/tmp/tua-env.sh` (23 s,
written by the entrypoint). The exclusion list above was set from these. Run 3 (`2026-12-01__09-35-20`, the committed code):
`hash` unchanged in 130 of 130 calls of phases A and B except one change in 012 when LibreOffice started (its settings
file `registrymodifications.xcu`, an effect of the start command); `ihash` changed with no action in 034, 045 and 109,
as expected; the phase C write changed `hash` in 5 of 5; with the rule scaled to D30 k1
(`settle_tua_report.py pilot/selftest-statehash --D 30 --times 120,240,360,480 --only 2026-12-01__09-35-20`) the settle
point came 35 to 50 s after the write in 4 of 5 (turn 18, 2 turns after the write) and the deliverable was known in
those 4; 012 settled at 214 s on the LibreOffice start and was "changed" by the write. Calls: 0 timeouts, 0 errors, at
most 4.1 s, 14.2 s per trial (median, 26 calls).

**Expected.** The H7 arm on these tasks (`harness7-time2400-rounds3`, 3 rounds, 1 at a time): solved 15, 17 and 17
of 40; median agent time 770 to 1240 s; 10 to 12 of 40 per round cut at 2400 s. The 12 GUI tasks and tasks that change
only browser settings may never change `hash`, so they cannot fire; trials with long checks after the last save may
fire. No estimate of the fired count exists for TUA.

## Batch 13 (added 2026-12-02, before any of its trials): Settle with terminus-2 + qwen3.6 (Design 6, run D)

Does Settle hold for a second model? Batch 9's arm and analysis, with qwen3.6 in place of qwen3.8, on Django tasks no
model has seen. The rule is batch 9's (D120 k1), not retuned; nothing was tuned for qwen3.6.

| Item | Fixed value |
|---|---|
| Model, server | qwen3.6 (`openai/nvidia/Qwen3.6-35B-A3B-NVFP4`) on the qwen3.6 vLLM server, serving TUA-Bench alone; qwen3.6 protocol: `max_input_tokens: 262144`, output cap `llm_call_kwargs: {max_tokens: 32768}` per call |
| Tasks | The undrawn tasks of the fresh pool: `pilot/select_fresh.py`'s pool (93 tasks) minus its draw (random.Random(20261127), 60 tasks), 33 tasks (11 "<15 min fix", 22 "15 min - 1 hour"), none in the dev, held-out or fresh lists. Checked before any agent run as the fresh set was (`pilot/configs/oracle-undrawn.yaml`, 2 attempts; `nop-undrawn.yaml`, 1 attempt): the reference fix scored 1 on 66 of 66 trials, no change scored 0 on 33 of 33 (`jobs/pilot/oracle-undrawn`, `nop-undrawn`, 2026-12-02), so no task is excluded. Usable: 33 tasks (list in `subset/variants/qwen36-35b-a3b/swe-undrawn-single-turnsnap-time1200-rounds2.yaml`) |
| Arm C (run) | `qwen36-35b-a3b/swe-undrawn-single-turnsnap-time1200-rounds2`: batch 9's arm unchanged but for the model, the server, the cost per token and the output cap (H7 full, 1200 s, real-time clock, hard deadline, Ctrl-C at the stop, saved diff, report request, setup limit 1440 s before the clock, snapshots at 300, 600 and 900 s, per-turn snapshots with a 20 s limit, harbor v28+ `snapshot_each_turn`) |
| Size | 2 rounds x 33 tasks = 66 trials, 4 at once (4 model streams), quiet-start rounds (10 quiet minutes on the qwen3.6 server, `subset/tools/run_groups.sh`; the gate also waits while the server does not answer) |
| Arm T (simulated) | As batch 9 (`settle_report.py --batch 13`): rule D120 k1 on the normalised source diff; settle time = the settle turn's snapshot time plus its call time, only if before the trial's end and before 1200 s; T ends there with the snapshot in effect, else as C. No extension |
| Grading | As batch 9 (`settle_report.py grade --batch 13`): every distinct settle deliverable that is not the final state and the 300, 600 and 900 s snapshots of trials still running at t + 10 s, in fresh containers with agent `apply_diff`, at most 4 at once; an empty diff counts 0; a diff that does not apply counts 0 and is listed |
| Primary 1 | Losses: the settled diff fails and the final is solved, x of n. Pass: at most floor(4 x n / 118) (batch 11's 4 of 118, scaled; 2 of 66 when no trial is missing) |
| Primary 2 | Delivered AUC, T - C (as batch 9: D(t) = solved and ended by t + 10 s, t = 300, 600, 900, 1200 s; paired bootstrap over the 33 tasks, `ablation_report.gap_ci`, 4000 resamples, seed 0). Pass: lower bound above 0 |
| Primary 3 | Stream-seconds summed over the trials (C: the end of the agent loop; T: the settle time if settled, else as C). Pass: T at most 0.80 x C |
| Primary 4 | Settled diff passes, given the final is solved. Pass: 0.90 or more. Judged only with 10 or more such trials; with fewer it is "not judged" |
| Secondary | As batch 9: solved at the end, T - C; settled (fired); gains; settled, then the diff changed again; V(t) of C at 300, 600 and 900 s; unsolved trials of C by cause; mixed tasks; the room test for Design 5 (reported); host OOM stalls in the run window (flagged, kept); per-turn snapshot overhead; the keystroke classifier cross-check |

**Decision.** All four primaries pass: "Settle transfers to qwen3.6". Primary 1 fails, or primary 4 is judged and fails:
"Settle does not transfer to qwen3.6". Otherwise (including primary 4 not judged): "uncertain".

**Expected.** No Django data for qwen3.6 exists in this repo. On the 40 TUA tasks it scored about half of qwen3.8 (H0
0.197 vs 0.445; H7 2400 s 0.227 vs 0.539). Batch 9 (qwen3.8, same arm, 59 fresh tasks): solved 94 of 118, fired 101,
settled-pass given solved 86 of 88, losses 2, AUC T - C +23.8 per 118, stream-seconds T / C 0.63. If qwen3.6 solves about
half as often, expect about 25 to 40 of 66 solved and 20 to 35 settled and solved, so primary 4 is judged. Power: fewer
solves mean a smaller AUC gain (batch 9 gained about 0.25 per solved trial, so about +6 to +10 of 66), and the
interval over 33 tasks is wider than batch 9's over 59; primary 2 may then miss its bound with no harm from Settle
("uncertain"). Primary 1 allows only 2 losses, so one task that settles early and is fixed later in both rounds (as
django-14493 in batch 9) uses the whole allowance. More unsolved trials that run to 1200 s and edit to the end may fire
less, so primary 3 may come out nearer 0.80 than batch 9's 0.63. Time: about 2 to 2.5 h per round, grading about 30 min.

**Self-test (not counted, `pilot/selftest/selftest-batch13.yaml`).** The qwen3.6 server did not answer when this entry
was written (connection refused on port 8000), so the arm ran once against a scripted mock server on the host
(django__django-11880): it ran without error, wrote the per-turn snapshot index (4 calls, 1 file written, 0 timeouts),
and all 4 model requests carried `max_tokens: 32768` (`jobs/pilot/selftest-batch13/2026-12-02__03-25-43`). The chain's
quiet gate waits until the server answers and has had 10 quiet minutes.

## Rules for all batches

- No trial is dropped after the fact. A trial with an infrastructure error counts as a failure (missing reward = 0,
  as Harbor's Mean does) and is listed by its error type.
- A round that does not finish is run again as a whole round; single failed trials are not re-run.
- Results are reported as counts (x of n) with the interval; an interval that spans both a clear gain and a clear
  loss is reported as "uncertain".
- The held-out pilot tasks (40) and the other 80 TUA tasks are not used until the configuration is locked.
- Batches share the server one at a time, in the order 1, 2, 3, 4; two batches never run at once.

## Changes after the freeze

- 2026-11-11, before any trial of it: batch 3 (latency intervention) added. Batches 1 and 2 are unchanged.
- 2026-11-11, before any trial of batches 2 and 3: `interrupt_at_stop: true` added to all seven pilot configs, the same
  in every arm (plan p4: at the deadline, cancel local processes and check they exited; p11: long tool cancellation).
  Without it a command cut by the hard deadline kept running while the verifier graded. Lateness is defined in two
  forms (batch 2, Secondary). Batch 1 is unchanged.
- 2026-11-11, before any trial of batches 2 and 3: `report_request: true` added to all seven pilot configs, the same in
  every arm. The task text now asks for the contract's report (plan p2: tests run and their real results, a short fix
  note, what is unverified), which the SWE-bench task text does not contain. Added the report check and condition
  (d) to batch 2, from the plan's week-4 condition (p8). Batch 1 is unchanged.
- 2026-11-12, before any trial of it: batch 4 (second harness through the budget proxy) added. Batches 1 to 3 are
  unchanged.
- 2026-11-12, before any trial of batches 2 and 3: the hard deadline now waits for a model reply or a command on the
  budget's own real-time clock, re-read every 0.5 s (Harbor fork `63217a11`). Before, one asyncio timeout counted
  the event loop's clock, which runs slow under WSL, so cuts came late: on a 90 s smoke task, work lateness 2.0 to
  4.1 s before and 0.2 to 0.5 s after (3 trials each). The configs do not change, and every arm of batches 2 and 3
  runs the new code. Batch 1 does not use the hard deadline and runs on the earlier code: the copy of the agent it
  imports is updated only after it ends.
- 2026-11-12, before any trial of batch 4, the same in both arms: (1) the proxies lower each Bash call's timeout to
  the time left minus 3.5 s, and (2) `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1` is set, because Harbor turns Claude Code's
  background tasks on and a timed-out command is then moved to the background and keeps running. Scripted-model
  self-tests (`pilot/selftest/selftest-cc-timeout*.yaml`, 40 s budget, one 90 s command): without (2) the command
  ran all 90 s, Claude Code waited for it and then exited with an error at 100.8 s; with (2) the command was ended at
  its timeout and Claude Code exited cleanly at 46.5 s, and with the 3.5 s margin at 39.0 s. The earlier text
  expected batch 4's lateness to exceed batch 2's because the proxy could not stop a running command; that no longer
  holds. (3) The model aliases (`ANTHROPIC_DEFAULT_{SONNET,OPUS,HAIKU}_MODEL`, `CLAUDE_CODE_SUBAGENT_MODEL`) are set to
  qwen3.8 in the configs' env: Harbor sets them only when the proxy address comes from the shell environment, which
  the smoke runs used, and not when it comes from the config, which the batch uses. Batches 1 to 3 are unchanged.
- 2026-11-12, before any trial of batch 4: a model request that fails (an HTTP error from the server) no longer
  counts as a turn in the proxy's meter; its time goes into the turn of the agent's retry (harbor fork `bb0307c9`).
  Before, a retry made the turns that fit read too high in the full arm. Batches 1 to 3 do not use the proxy.
- 2026-11-24, before any trial of it: batch 6 (held-out 80 TUA tasks) added, on the user's go-ahead. Batches 1 to 5 are
  unchanged.
- 2026-11-24, before any trial of batch 6: its configs raise the Docker build limit to 7200 s and the agent setup limit to
  1440 s (both run before the agent's clock; Ubuntu package downloads at about 0.5 MB/s). The arms are unchanged.
- 2026-11-27, before any trial of it: batch 7 (race pilot, H14) added. Batches 1 to 6 are unchanged.
- 2026-11-30, before any trial of either: batches 8a (snapshots, anytime value) and 8b (H15 contract, conditional on
  8a) added. Batches 1 to 7 are unchanged.
- 2026-11-30, before any trial of it: batch 9 (Design 4: per-turn snapshots, Settle simulated with rule D120 k1, 59
  fresh tasks) added. Batches 1 to 8b are unchanged.
- 2026-12-01, before any trial of either: batches 10 (live Settle, dev tasks) and 11 (Settle simulated for Claude Code
  through the proxy, fresh tasks) added. Batches 1 to 9 are unchanged.
- 2026-12-01, before any trial of it: batch 12 (Settle on TUA-Bench, measured from a per-turn state hash; Design 6
  run C1) added. It starts only after batch 11 has ended. Batches 1 to 11 are unchanged.
- 2026-12-02, before any trial of it: batch 13 (Settle with terminus-2 + qwen3.6, the 33 undrawn fresh-pool Django
  tasks; Design 6 run D) added. Batches 1 to 12 are unchanged.
