---
name: run-status
description: Check the status of TUA-Bench harbor benchmark runs — progress, ETA, success so far, timeouts, stalled model calls, summarizations, H3 hook fallbacks, whether harbor is still alive, and the model server queue. Use when the user asks "check status", "how is my run", "is H0/H3 done", or how long a run has left.
---

# Run status

Runs execute in WSL; results live on the C drive under
`/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs/<model>/<variant>/<timestamp>/` (see CLAUDE.md).

## Steps

1. Run the status script in WSL (from Windows tools, Git Bash needs `MSYS_NO_PATHCONV=1`):

   ```
   MSYS_NO_PATHCONV=1 wsl -e python3 /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/.claude/skills/run-status/status.py [target]
   ```

   - no target: every run whose harbor process is alive (or the newest run if none is)
   - `<model>/<variant>`, e.g. `qwen36-35b-a3b/harness0-attempt5`: newest run of that variant
   - an absolute run folder: that run

2. Report to the user, briefly:
   - state (running / FINISHED / INTERRUPTED), done/total, queued, elapsed, ETA
   - success so far, with the caveat that partial runs are unbalanced across tasks
   - outcome mix; any non-timeout errors by trial name
   - health flags: stalled calls (≥590 s means litellm's 600 s timeout fired; on qwen36 it meant
     runaway reasoning), summarizations, H3 hook fallbacks, agent version string as expected
   - whether the harbor process is alive and the server queue

3. If something looks wrong, look before concluding: the trial's `trial.log`, `result.json`
   `exception_info`, and `agent/trajectory.json`. Don't stop, restart or delete anything without
   the user asking.

## Notes

- `INTERRUPTED` = unfinished and no harbor process; harbor 0.6.3 cannot resume it.
- Never delete Docker containers; other users' containers (`cvat_*`, `gvt*`) run on this machine.
- `jobs/qwen38-flash-next/harness2-attempt5/2026-09-29__17-27-49` is an excluded accidental re-run.
- `jobs/qwen38-flash-next/harness7-time1800-attempt5/2026-10-11__06-00-37` is a retired run (replaced by `2026-10-23__09-25-02`).
- `jobs/qwen38-flash-next/harness0-time1800-attempt5/2026-10-11__22-58-31` is a retired run (replaced by `2026-10-24__11-36-12`).
