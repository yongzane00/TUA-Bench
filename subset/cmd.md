> **Read `RUNNING.md` before launching anything.** On this machine every run needs:
>
> 1. **Run from ext4** — `cd ~/work/TUA-Bench`. Running from `/mnt/c` crashes the job
>    partway with `FileNotFoundError` (9p filesystem).
> 2. **Job output on `/mnt/c`** — `-o /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs/<name>`.
>    With output on ext4, all 18 `ubuntu:24.04` tasks finish **ungraded**
>    (`RewardFileNotFoundError`) because of a UID collision. Workaround until harbor is patched.
> 3. **No `--max-retries`.** Not part of the published protocol — it can hand an agent that
>    already ran a second attempt. See "Retries are not in the baseline" in `RUNNING.md`.
>
> The commands below predate this and use `-o jobs/...`. Change the `-o` before reusing them.
>
> ```bash
> cd ~/work/TUA-Bench
> uv run harbor run -c subset/variants/<model>/<variant>.yaml \
>   -o /mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs/<variant> \
>   --yes
> ```

1. Cmd to run 1 EASY, 1 MEDIUM, 1 HARD tests
```
uv run harbor run \
  -p tasks \
  -a terminus-2 \
  -m openai/Qwen/Qwen3.8-27B-FP8 \
  --agent-kwarg api_base=http://<qwen38-vllm-host>:8000/v1 \
  -i "*057-set-undo-steps-100" \
  -i "*080-convert-novel-epub" \
  -i "*019-prostate-red-overlay" \
  -o jobs/terminus2-stock-3tasks \
  --yes
```

<!-- 2. New cmd to run edited terminus-2
```
uv run harbor run \
  -p ../TUA-Bench/tasks \
  -a terminus-2 \
  -m openai/Qwen/Qwen3.8-27B-FP8 \
  --agent-kwarg api_base=http://<qwen38-vllm-host>:8000/v1 \
  -i "*057-set-undo-steps-100" \
  -i "*080-convert-novel-epub" \
  -i "*019-prostate-red-overlay" \
  -o ../TUA-Bench/jobs/terminus2-edited-3tasks \
  --yes
``` -->

2. Cmd to run 3 EASY test
```
uv run harbor run \
  -p tasks \
  -a terminus-2 \
  -m openai/Qwen/Qwen3.8-27B-FP8 \
  --agent-kwarg api_base=http://<qwen38-vllm-host>:8000/v1 \
  --agent-kwarg 'model_info={"max_input_tokens":262144,"max_output_tokens":32768, "litellm_provider":"openai","mode":"chat"}' \
  -i "*057-set-undo-steps-100" \
  -i "*028-civil-division-forms" \
  -i "*032-compare-iphones" \
  -o jobs/terminus2-stock-3tasks \
  --yes
```

3. Cmd to run 3 EASY test, 5 times
```
uv run harbor run \
  -p tasks \
  -a terminus-2 \
  -m openai/qwen3.8-flash-next \
  --agent-kwarg api_base=http://<qwen38-vllm-host>:8000/v1 \
  --agent-kwarg 'model_info={"max_input_tokens":262144,"max_output_tokens":32768, "litellm_provider":"openai","mode":"chat"}' \
  -k 5 \
  -i "*057-set-undo-steps-100" \
  -i "*028-civil-division-forms" \
  -i "*032-compare-iphones" \
  -o jobs/terminus2-passk-run2 \
  --yes
```

4. H0 (40 tasks, 1 attempt)
```
uv run harbor run -c subset/variants/qwen38-flash-next/harness0-attempt1.yaml -o jobs/qwen38-flash-next/harness0-attempt1 --yes
```
