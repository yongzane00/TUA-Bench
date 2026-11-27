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

