# Batch 12 report: Settle does not carry over to desktop tasks (TUA-Bench)

Date: 2026-12-02. Study: spare time into better results (`subset/results/spare-time-log.md`).
Frozen analysis plan: `subset/results/analysis-plan.md`, section "Batch 12" (committed before any trial, `fc65b30`).
Harbor: branch `time-aware-plugin`, commit `2260e59b` (v31, `state_hash_each_turn`). Report script:
`subset/tools/settle_tua_report.py`; its output: `batch12-frozen-output.md`. Earlier: `batch9-settle-fresh.md`,
`batch10-settle-live.md`, `batch11-settle-claude-code.md`.

## 1. Problem

Settle passed on Django coding tasks with two agents (batches 9 to 11). There, the deliverable is a source diff, and
"the diff did not change for 120 s" is a clear signal that the fix is done.

TUA-Bench tasks are different. The deliverable is the state of a desktop machine: files, settings, an open page or a
window. There is no diff. Batch 12 asks:

1. Does a state signal exist on TUA: does the machine state stop changing once the work is done?
2. If yes, is a live Settle stop on TUA (run C2) worth building?

## 2. Method

### 2.1 State hash

Harbor v31 takes a **state hash** after every turn. A state hash is one short fingerprint of the machine state:

| Part | Content |
|---|---|
| `hash` (used by the rule) | Files in the work folders by path, size and content hash; paths named in the task; desktop settings; the git diff |
| `ihash` (reported only) | `hash` plus application internals that change with no action (Chrome and Thunderbird profiles, LibreOffice and VS Code internals) |
| `vhash` (reported only) | Browser tab URLs and window titles |

A self-test with a scripted agent (no model) checked that `hash` stays the same when nothing happens: in 130 of 130
idle calls it did, except one change when LibreOffice started. One file write changed it in 5 of 5.

### 2.2 Simulation and its limit

As in batch 9, the model sees the normal H7 arm (shown clock, 2400 s); arm T is simulated with rule D120 k1 on `hash`.

TUA end states cannot be graded again later: an open page or a window is gone when the trial ends. So the settled
deliverable is **known** only when the hash did not change from the settle point to the end; then its grade is the
trial's final grade. Otherwise it is **unknown**.

### 2.3 Design

| Item | Value |
|---|---|
| Agent, model | terminus-2 with H7 (shown clock, 2400 s), qwen3.8-flash-next, self-hosted, serving only this study |
| Tasks | The 40-task TUA subset |
| Size | 2 rounds x 40 tasks = 80 trials, 4 at once, quiet start |

### 2.4 Frozen pass rules

| Rule | Pass |
|---|---|
| 1. Fired: trials with a settle point | 40 or more of 80 |
| 2. Known: fired trials with a known deliverable | 0.60 or more of fired |
| 3. Settle state = final state, given solved | 0.85 or more |
| 4. Unknowns | 15 or fewer of 80 |

All four pass: C2 (live TUA Settle) is worth running.

## 3. Findings

### 3.1 Frozen rules

| Rule | Result | Pass |
|---|---|---|
| 1. Fired | 23 of 80 | no |
| 2. Known, of fired | 5 of 23 (0.22) | no |
| 3. Settle state = final, given solved | 3 of 6 (0.50) | no |
| 4. Unknowns | 18 of 80 | no |

**Verdict by the frozen rule: C2 is not supported. All four rules fail.**

### 3.2 Infrastructure failures

12 of 80 trials failed before the agent started. The Docker image build could not install packages (for example
`tmux`, `xvfb`, `tesseract-ocr`): the TUA Dockerfiles fetch them directly from `archive.ubuntu.com` and
`security.ubuntu.com`, and these servers did not answer at the time. The harness's apt mirror setting does not apply
to Docker builds. These trials have no state hash.

The verdict does not depend on them:

| Rule | Result on the 68 valid trials | Needed (scaled to 68) | Pass |
|---|---|---|---|
| 1. Fired | 23 of 68 | 34 | no |
| 2. Known, of fired | 5 of 23 | 0.60 | no |
| 4. Unknowns | 18 of 68 | 13 or fewer | no |

Even if all 12 lost trials had fired, rule 1 would have 35 of 80, below 40.

### 3.3 Why the signal fails on TUA

| Observation | Value |
|---|---|
| Fired trials whose state changed again after the settle point | 18 of 23 |
| Of those, the trial ended solved (possible losses) | 3 |
| Valid trials whose hash never changed | 6 of 68 |
| Solved trials: end time, median | 444 s (of 2400 s) |
| Valid trials that ran to the 2400 s limit | 14 of 68, none solved (3 with partial credit) |

1. **A 120 s pause is not "done" on TUA.** In 18 of 23 fired trials, the agent changed the state again later. Desktop
   tasks are built in steps (open, read, edit, save, check), and the agent often spends more than 120 s between two
   state changes.
2. **Solved trials already end early.** Solved trials end at a median of 444 s. With the H7 clock, the agent declares
   done soon after success. So there is little spare time after a success to save.
3. **The spare time on TUA is in failed trials.** 14 of 68 valid trials ran to the limit, and none was solved. This
   time is spent on work that fails, not on work that is already done.
4. **For tasks graded on an open page or window, the deliverable is not in `hash`.** 5 of 24 such trials never
   changed the hash.

### 3.4 Delivered value (reported, no pass rule)

| Measure (per 80 trials) | Value |
|---|---|
| Delivered AUC T - C, unknown counted as C | +0.5 (+0.0 to +1.2) |
| Delivered AUC T - C, worst case (unknown = 0 at the settle time) | -1.8 (-4.8 to +0.5) |
| Solved at the end: C; T worst case | 31; 28 |
| Stream-seconds T / C (if every fired trial stops) | 0.77 |

The possible gain is near zero, and the worst case loses 3 solves.

### 3.5 Measurement quality

| Item | Value |
|---|---|
| State-hash calls; timeouts; errors | 1147; 0; 0 |
| Seconds per trial, median / max | 4.2 / 86.9 |
| Out-of-memory stalls in the run window | none |

## 4. Discussion

1. **Settle is a property of coding tasks, not of all agent tasks.** On code, the work ends with one artifact that
   is edited and then checked, and the agent keeps working after the artifact is final. On TUA, the work has many
   steps with long pauses between them, and the agent stops soon after success.
2. **The deliverable's place matters.** Settle needs a signal that changes when the deliverable changes. For a diff
   this is simple. For a desktop, part of the deliverable is an open page or a window, which the hash does not cover.
3. **The spare time on TUA is in failing trials.** A rule that stops these trials earlier (a give-up rule) is a
   different problem. Learned early-stop methods (EET, StopLoss) already study it, so it is not a new direction here.
4. **Limits.**
   - 12 of 80 trials were lost to build failures (Ubuntu package servers not reachable during the Docker build). The
     next TUA run needs prebuilt images or a mirror in the Dockerfiles.
   - The settled deliverable cannot be graded on TUA, so "unknown" mixes real losses and no-change cases.
   - One agent and one model on TUA.

## 5. Conclusion

- The frozen verdict: C2 (live Settle on TUA) is not supported. All four rules fail, with or without the 12 build
  failures.
- A stable-state stop does not carry over from code to desktop tasks: the state changes again after a 120 s pause in
  18 of 23 fired trials, and solved trials already end early (median 444 s).
- Settle's claim is now scoped: coding agents, where the deliverable is a diff. It holds for two agents on that task
  family (batches 9 to 11).
- Next: D, terminus-2 with a second model (qwen3.6) on the 33 Django tasks not used yet, to test the model axis.
