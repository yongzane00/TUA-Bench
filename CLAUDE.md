# TUA-Bench harness experiments — working notes

## Where things live

Two copies of this repo, kept in sync by hand:

| Copy | Path | Role |
|---|---|---|
| WSL | `/home/<win-user>/work/TUA-Bench` (`~/work/TUA-Bench`) | **Benchmarks run here.** `uv run harbor run ...` from this directory. |
| Windows | `C:\Users\<win-user>\Desktop\playground\TUA-Bench` (= `/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench` in WSL) | Claude Code sessions open here. **Job results are saved here.** |

- harbor (0.6.3, editable fork) is at `~/work/harbor`; the venv is `~/work/TUA-Bench/.venv`.
  Custom agents live in `~/work/harbor/src/harbor/agents/terminus_2/` (`terminus_2_harness1.py`, `terminus_2_harness3.py`).
- Runs write to the C drive because writing `reward.txt` fails under the WSL path. Always pass
  `-o /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs/<model>/<variant>`.
- From Windows tools, run WSL commands as `wsl -e bash -lc '...'` (Git Bash needs `MSYS_NO_PATHCONV=1`).
- When editing `subset/`, change the WSL copy and mirror it to the Windows copy.
- Git pushes go from the Windows copy (fork: `<win-user>ane00/TUA-Bench`). A local git filter `redact` (`.gitattributes` +
  `.git/config`) replaces the server IPs and the Windows username in `subset/` and `.claude-visuals/` with
  `<qwen38-vllm-host>`, `<qwen38-vllm-host-2>` (the `.146` server, added 2026-11-11), `<qwen36-vllm-host>`, `<win-user>` on commit and restores them on checkout. Files on disk keep the
  real values; don't "fix" the placeholders seen in `git show` or on GitHub.

## Folder layout: one folder per model

```
subset/variants/<model>/<variant>.yaml       config
jobs/<model>/<variant>/<timestamp>/          results (on the C drive)
```

| `<model>` | Model | Server |
|---|---|---|
| `qwen38-flash-next` | `openai/qwen3.8-flash-next` | `http://<qwen38-vllm-host-2>:8000/v1` since 2026-10-23 (shared, 256K context); the old `<qwen38-vllm-host>` no longer answers (2026-11-11) and is still the one in `baseline.yaml`, so pass `agents.0.kwargs.api_base=http://<qwen38-vllm-host-2>:8000/v1` to `make_variant.py` |
| `qwen36-35b-a3b` | `openai/nvidia/Qwen3.6-35B-A3B-NVFP4` | `http://<qwen36-vllm-host>:8000/v1` (262K context since 2026-10-02) |
| `agnes-2.5-flash` | `openai/agnes-2.5-flash` | `https://apihub.agnes-ai.com/v1`, key in `.env.agnes`, run with `--env-file .env.agnes` |
| `gpt55-chatgpt` | `chatgpt/gpt-5.5` (Responses API, xhigh) | ChatGPT subscription via litellm OAuth (`~/.config/litellm/chatgpt/auth.json`); run with `CHATGPT_DEFAULT_INSTRUCTIONS="You are a helpful assistant."` or litellm prepends the Codex CLI system prompt; harbor `cost_usd` uses API prices ($5 / $30 per M) from `model_info`, not what the subscription bills. The account serves only `gpt-5.5` (and the internal `codex-auto-review`). Needs the harbor fork patch in `llms/lite_llm.py` `_call_responses` that turns off `previous_response_id` chaining for `chatgpt/` models (the backend runs `store=False` and rejects turn 2 with "Input must be a list") |

Generate configs with `subset/make_variant.py <model>/<variant> key=value ...` (from `baseline.yaml`,
which is the qwen3.8-flash-next protocol). Each model folder has `test.yaml` (3 tasks × 1 attempt:
012, 061, 003) and full 40-task × 5-attempt variants. Budget harnesses carry their budget in the
name, so several budgets of one harness can sit side by side: `harness6-turns40-attempt5`,
`harness7-time2400-attempt5`, `harness8-cost0.048-attempt5`, `harness9-time2400-cost0.048-attempt5`.
A time budget above 2400 s also needs `agents.0.override_timeout_sec` ≥ the budget. In the plot, label such runs
`H8-cost0.048` etc. (`plot_attempts.py` colours by the `H8` part).

**Current focus (since 2026-10-21): qwen3.8 H0 vs H7 time budget.** The one live write-up is
`subset/results/qwen38-h0-vs-h7.md`; live plots are `.claude-visuals/qwen38-time-budget-curve.svg`, `.claude-visuals/qwen38-solved-vs-cost.svg`,
`.claude-visuals/qwen38-score-vs-cost.svg` (`plot_solved_cost.py ... --score`), `.claude-visuals/qwen38-h0-vs-h7.svg` and `-means.svg`. Everything else (leaderboard, shared harness-compare plots, other
findings, run tracker) is in `subset/results/archive/` and `.claude-visuals/archive/`. Report counts as "x of y", never
percentages. Never move or edit anything under `jobs/` when tidying.

**Run tracker (archived):** `subset/results/archive/run-tracker.md` lists every planned run (budget sweep: H6 turns, H7 time, H8 cost
at tight / medium / loose budgets, each with the H0-cut-at-budget reference score) and its status. Refresh it with
`wsl -e bash -lc 'python3 /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/subset/tools/run_tracker.py'`; add runs to
`PLAN` in that script.
The budget sweep runs every budget (0.5× / 0.75× / 1× / 1.5× / 2× of 40 turns, 2400 s, H0 mean `cost_usd`) in two
arms: shown (H6/H7/H8) and hidden (`harness0-<budget>-attempt5`: same stop, nothing told to the model;
`show_budget: false` on H7/H8, stock `max_turns` for turns). Grid, configs and run order: `subset/tools/budget_grid.py`;
two queues (`subset/queue/<model>.txt`) run by `subset/tools/run_queue.sh <model>` in tmux sessions `q38` / `q36`.

## Harness variants (all terminus-2, 40-task subset × 5 attempts)

| Name | Change vs stock | qwen38 run |
|---|---|---|
| H0 | stock terminus-2 | `harness0-attempt5/2026-09-23__14-45-40` |
| H1 | completion check restates the instruction | `harness1-attempt5/2026-09-25__09-28-28` |
| H2 | `interleaved_thinking: true` (reasoning kept in history) | `harness2-attempt5/2026-09-26__22-52-05` |
| H3 "Listen" | waits for bash's completion signal (PROMPT_COMMAND hook), max 180 s; has a `pkill -f` self-kill bug | `harness3-attempt5/2026-10-01__10-53-39` |
| H4 | rolling window: last 3 terminal outputs verbatim, older ones summarized (`terminus_2_harness4.py`) | `harness4-none-attempt5/2026-10-05__10-16-38` |
| H5 "Snapshot verifier" | environment snapshot before the agent starts (kept on the host) and at every "done"; the diff (files, task paths, processes, ports, browser tabs, windows, settings, packages) + task text go to a verifier call with no history (same model by default). PASS → graded; FAIL → reasons + diff back to the agent; max 2 checks, then graded. Logs: `agent/env-before.json`, `env-after-N.json`, `verifier-checks.json` (`terminus_2_harness5.py` + `h5_snapshot.py`; design in `.claude/mermaid/H5.md`) | `harness5-attempt5/2026-10-06__17-30-32` (qwen36: `2026-10-06__17-30-29`); score +0.011 / −0.005 vs H0, inside noise (`subset/results/archive/harness5-findings.md`) |
| H6 "Turn budget" | `max_turns: 40`, "[Turn N of 40]" shown on every update (`terminus_2_harness6.py`) | `harness6-turns40-attempt5`: qwen36 `2026-10-07__17-17-03` (4 build failures re-run and merged) score 0.174 vs 0.197 at 28% of the cost; the model rarely mentions the budget and does not pace by it (`subset/results/archive/qwen36-harness6-findings.md`); qwen38 `2026-10-07__17-45-47` score 0.476 vs 0.445, inside noise; the cap rarely binds, but qwen3.8 plans with the counter while timing out on the 2400 s clock (`subset/results/archive/qwen38-harness6-findings.md`) |
| H7 "Time budget" | budget sentence + a meter line on every update: time used/left, last reply seconds and tok/s, turns that fit at the recent pace; stops when `time_budget_sec` is used (`terminus_2_harness7.py`) | `harness7-time2400-attempt5`: qwen38 `2026-10-08__15-37-09` score **0.539 vs 0.445 (+0.094, CI +0.040 to +0.151), the first gain outside the noise**, same cost; timeouts 64 → 35 as the model wraps up in the last 10 min; still +0.062 vs H6 at the same server speed. qwen36 `2026-10-08__15-36-41` 0.227 vs 0.197, inside noise; notices the clock only in its last ~250 s. Harness stop never fires at 2400 s (harbor's limit ends trials first) (`subset/results/archive/harness7-findings.md`) |
| H8 "Cost budget" | same, for dollars: spend used/left (harbor's `cost_usd`, helper calls included), tokens, context fill, turns that fit; stops when `cost_budget_usd` is spent. Start: qwen38 $0.048, qwen36 $0.26 (H0 solved-trial p90) (`terminus_2_harness8.py`) | `harness8-cost0.048-attempt5`, not run yet |
| H9 "All budget" | H7 + H8 + turn number (not capped); meter names the budget that runs out first (`terminus_2_harness9.py`). H7–H9 share `budget_meter.py`; a stop ends the loop at the next turn (spend can pass the budget by one turn) and is recorded in `agent_result.metadata.budget` | `harness9-time2400-cost0.048-attempt5`, not run yet |
| H0 long timeout | stock terminus-2 with `override_timeout_sec: 12000` (5× the 2400 s agent limit) | `harness0-timeout12000-attempt5`, not run yet |

qwen36-35b-a3b protocol: `max_input_tokens: 262144` (matches the server) and
`llm_call_kwargs: {max_tokens: 32768}`, an output cap the qwen3.8 runs did not have. The cap stops
runaway reasoning loops: without it, 3 test requests generated >131K tokens each and hung for 600 s.
The first H0 attempt (64K context setting, no cap) was stopped and moved to
`jobs/qwen36-35b-a3b/aborted/`; ignore it. The H0 run is `harness0-attempt5/2026-10-02__21-45-56`
(console log: `~/work/qwen36-harness0-attempt5.console.log`). Analyse per-trial results, not the
job-level `result.json` stats.

**Exclude `jobs/qwen38-flash-next/harness2-attempt5/2026-09-29__17-27-49` from every analysis.**
It is an accidental re-run of H2 (190/200 trials, cut short by a shutdown). Include it only when the
user explicitly asks for it.

**Also exclude `jobs/qwen38-flash-next/harness7-time1800-attempt5/2026-10-11__06-00-37` (retired 2026-10-24).** Its five
attempts were uneven (19, 13, 14, 20, 21 of 40 solved; chance P 0.009); the H7 1800 s run is now `2026-10-23__09-25-02`.
**Also exclude `jobs/qwen38-flash-next/harness0-time1800-attempt5/2026-10-11__22-58-31` (retired 2026-10-25).** Network
dropouts forced 71 of its trials to be re-run and merged; the hidden 1800 s run is now `2026-10-24__11-36-12` (no dropouts).
**Also exclude `jobs/qwen38-flash-next/harness0-time3600-attempt5/2026-10-15__15-17-05` (retired 2026-10-26).** Replaced by
the re-run `2026-10-25__17-48-16` (0.461 vs 0.434, +0.027, inside the noise).
The folders stay in `jobs/`; `analyze.py` skips them, and the plot scripts pick the newest run.

## Scoring conventions

- **Score = harbor's Mean**: reward averaged over every trial, partial credit included, missing reward = 0
  (what harbor prints at the end of a run); bootstrap over tasks. "Reward == 1" (fully solved) is secondary.
- Stratified S re-weights to the 120-task difficulty mix (22 easy / 90 medium / 8 hard).
- Leak-adjusted: trials whose commands ran `chrome_state.py solved` count as 0.
- Helpers: `subset/tools/plot_harness_compare.py` (score, bootstrap, leak check), `subset/tools/llm_speed.py`.

## Constraints

- Never delete Docker containers or images on this machine; other users' containers run here. Stop only.
- The model servers are shared; don't restart them, and keep load moderate (3–4 concurrent trials).
- Don't run `wsl --shutdown` (it would stop the other users' containers).
- WSL can show folders on the C drive as `d?????????` after a rename done while VS Code watches them.
  The data is fine on Windows. Moving folders between directories from WSL (`mv`, `shutil.move`)
  triggers it, and the stale name persists until WSL restarts. Workaround without restarting:
  a second mount (`wsl -u root -e bash -c 'mkdir -p /mnt/cfresh && mount -t drvfs C: /mnt/cfresh -o uid=1000,gid=1000'`)
  and `TUA_JOBS=/mnt/cfresh/Users/<win-user>/Desktop/playground/TUA-Bench/jobs` for the skill scripts.
  Since 2026-11-22 20:17 `/mnt/c` also returns `Errno 5` on many writes (not only stale names); `/mnt/cfresh` is
  mounted and works. Runs go through it: `TUA_JOBS=/mnt/cfresh/Users/<win-user>/Desktop/playground/TUA-Bench/jobs`
  (read by `run_parallel.sh`, `run_gate.sh`, `run_one.sh`). A WSL restart clears it, but `/mnt/cfresh` is then gone.
