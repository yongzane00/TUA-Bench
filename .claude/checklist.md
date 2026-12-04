# Checklist: TUA-Bench time-aware harness (spare-time study)

Updated 2026-12-04 by Claude. Keep this file current; `where-was-i` rewrites it.

## You act on
- [ ] The qwen3.6 server (`.220`, port 8000) does not answer since at least 2026-12-02 03:59; batch 13 waits for it. Ask its owner to start it, if you can
- [ ] Push TUA-Bench commit `a14d8f3` (HANDOVER.md) before the move
- [ ] Say whether to commit the 3 offline scripts in `subset/tools/`, the report folder `subset/results/prof-update-2026-11-26/` and the new `subset/results/spare-time-reports/`

## Running
nothing (batch 13 queue stopped 2026-12-04 for the PC move; restart steps in `HANDOVER.md`)

## Pending (Claude, in order)
1. [ ] **(now)** PC move: follow `HANDOVER.md`; then restart batch 13 when the qwen3.6 server answers
2. [ ] Before any new TUA run: TUA Docker builds fetch from the Ubuntu servers directly (12 of 80 failed in batch 12); prebuild images or add a mirror

## Done (newest first, last 14 days)
- [x] 2026-12-02 Batch 12 (TUA, state hash, 80 trials): **Settle does not carry over**; all 4 rules fail (fired 23 of 80, known 5 of 23); 12 of 80 lost to Docker build failures (Ubuntu servers not reachable); C2 not run. Report: `spare-time-reports/batch12-settle-tua.html`
- [x] 2026-12-01 Batch 11 (Claude Code via proxy, 118 trials, 0 errors): **Settle transfers**; losses 1 of 118, AUC +17.5 (+12.5 to +22.8), stream-seconds 0.78, solved 101 vs 101. Report: `spare-time-reports/batch11-settle-claude-code.md`
- [x] 2026-12-01 Batch 12 built and frozen: harbor v31 state hash per turn (`2260e59b`, 110 of 110 tests); plan `fc65b30`; self-test saw the file write in 5 of 5
- [x] 2026-12-01 Batch 10 (live Settle, 40 trials, 0 errors): behaves as simulated; 29 of 40 solved (predicted 26.7), P95 stop lateness 0.2 s. Report: `spare-time-reports/batch10-settle-live.md`
- [x] 2026-12-01 Batch 9 (59 fresh tasks, 118 trials, 0 errors): **Settle confirmed**; losses 2 of 118, delivered AUC +23.8 (+17.8 to +29.8), stream-seconds 0.63 of control, solved 93 vs 94; room test failed (no Design 5). Report: `spare-time-reports/batch9-settle-fresh.md`
- [x] 2026-11-30 Settle offline check: AUC +8.8 / +8.0 of 60, end -1 per arm; no-go for more solves. `spare-time-reports/settle-offline.md`
- [x] 2026-11-30 Late snapshots: host out-of-memory stall (20.7 GB process, not ours), not a harness bug; added to the 8a report
- [x] 2026-11-30 Batch 8a (snapshots, 120 trials, 0 errors): V(600) single-snap 38 of 60, so no pacing, 8b skipped; 24 of 60 trials have a correct fix at 300 s but only 7 declared; 0 regressions. Report: `subset/results/spare-time-reports/batch8a-snapshots.md`
- [x] 2026-11-30 Batch 7 report: `subset/results/spare-time-reports/batch7-race.md`
- [x] 2026-11-30 H15 contract and snapshots built (harbor `eb168f83`, v27); 8a and 8b frozen in `analysis-plan.md`
- [x] 2026-11-30 Batch 7 verdict (frozen rule): uncertain. race600 43, single600 41, single1200 48 of 60; race600 - single600 +2 (-2 to +6); the model paces itself to its budget (41 vs 27 solved by 600 s)
- [x] 2026-11-28 Batch 7 runs, Race pilot: 300 trials, 0 errors
- [x] 2026-11-27 Stage 3 fresh set: 60 Django tasks drawn (seed 20261127), 59 usable; `django-13089` excluded (timing-dependent test)
- [x] 2026-11-27 H14 Race built (harbor `927cb778`, v26): 80 of 80 tests; loser killed 2.7 to 3.6 s in a test flood
- [x] 2026-11-27 Fable design 1 (Race) and novelty check: nearest prior is SpecBuild (no deadline); `subset/results/spare-time-log.md`
- [x] 2026-11-26 Progress report PDF and email for Prof. Bo An (`subset/results/prof-update-2026-11-26/`)
- [x] 2026-11-26 Batch 6, held-out 80 TUA tasks: shown 106, hidden 95 of 240, +11 (-1 to +24): "no harm"; pooled 120 tasks +14 (+0 to +28) of 360
- [x] 2026-11-26 Marshmallow check: 6 of 8 mined tasks reproduce
- [x] 2026-11-24 H13 (clock + tested check before "done"): -3 of 60; dropped
- [x] 2026-11-23 Batch 5, held-out Claude Code: full 102, hidden 87 of 120, +15 (+6 to +24): holds
- [x] 2026-11-21 H12 (check before "done"): +1 of 60, check never said FAIL
- [x] 2026-11-20 Batch 4, Claude Code through the proxy: +9 of 60 (+2 to +17)

Plan items vs the professor's PDF: table at the top of `subset/results/deployment-plan-progress.md`.
