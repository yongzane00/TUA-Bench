#!/usr/bin/env bash
# Run arms in groups, in quiet-start rounds, so that the model streams in flight stay under a limit (batch 7: an H14
# race trial with 2 attempts is 2 streams). For each round, each group in turn waits until the model server has had no
# running or waiting request for IDLE_MIN minutes (as run_gate.sh), then runs its configs side by side (one harbor run
# each, 60 s apart so image builds do not coincide) and waits for all of them. A run that ends unfinished is tried once
# more. Restarting skips the rounds an arm has already finished (job folders with finished_at and not every trial errored).
#
#   cd ~/work/TUA-Bench
#   bash subset/tools/run_groups.sh <session> <model> <rounds> "<cfgA1> <cfgA2> ..." "<cfgB1> ..." ...
#
# Run it inside tmux. Log: ~/work/<session>-groups.log; each harbor run's output: ~/work/<session>-<config>.log.
# Passes TUA_JOBS, DOCKER_CONFIG, HARBOR_APT_MIRROR through to harbor as run_parallel.sh does.

session=$1; model=$2; rounds=$3; shift 3
[ $# -gt 0 ] && [ "$rounds" -ge 1 ] 2>/dev/null || { echo "usage: run_groups.sh <session> <model> <rounds> \"<cfg> ...\" ..."; exit 1; }
export PATH="$HOME/.local/bin:$PATH"
cd ~/work/TUA-Bench || exit 1
IDLE_MIN=${IDLE_MIN:-10}
JOBS=${TUA_JOBS:-/mnt/c/Users/<win-user>/Desktop/playground/TUA-Bench/jobs}  # TUA_JOBS=/mnt/cfresh/... when /mnt/c gives I/O errors (CLAUDE.md)
log=~/work/$session-groups.log
say() { echo "$(date '+%F %T') $*" | tee -a "$log"; }
for group in "$@"; do for cfg in $group; do
  [ -f "subset/variants/$model/$cfg.yaml" ] || { echo "missing config $model/$cfg"; exit 1; }
done; done
finished() {  # as run_one.sh
  python3 - "$JOBS/$model/$1" <<'PY'
import glob, json, sys
n = 0
for p in glob.glob(sys.argv[1] + "/*/result.json"):
    try:
        d = json.load(open(p))
    except Exception:
        continue
    s = d.get("stats") or {}
    n += bool(d.get("finished_at")) and s.get("n_errored_trials", 0) < (d.get("n_total_trials") or 1)
print(n)
PY
}
first=$(echo "$1" | awk '{print $1}')
url=$(grep -m1 -oE 'api_base: *[^ ]+' "subset/variants/$model/$first.yaml" | awk '{print $2}')
murl="${METRICS_URL:-${url%/v1}/metrics}"
case "$murl" in http*) ;; *) say "no model-server metrics URL (set METRICS_URL)"; exit 1;; esac
load() {  # prints "running waiting", or nothing if the server does not answer
  curl -sf -m 20 "$murl" | awk '/^vllm:num_requests_running\{/ {r += $2} /^vllm:num_requests_waiting\{/ {w += $2}
                                END {if (NR) print r + 0, w + 0}'
}
wait_quiet() {
  say "round $1 group $2: waiting for $IDLE_MIN quiet minutes on $murl"
  local quiet=0 last="" l
  while [ $quiet -lt $((IDLE_MIN * 2)) ]; do
    l=$(load)
    if docker info >/dev/null 2>&1 && [ "$l" = "0 0" ]; then quiet=$((quiet + 1)); else quiet=0; fi
    [ "$l" != "$last" ] && say "server running/waiting: ${l:-no answer}"; last=$l
    sleep 30
  done
}
run_cfg() {  # <round> <cfg> <delay>
  sleep "$3"
  for try in 1 2; do
    say "round $1: START $model/$2 (try $try)"
    uv run --no-sync harbor run -c "subset/variants/$model/$2.yaml" -o "$JOBS/$model/$2" --yes >> ~/work/$session-$2.log 2>&1
    say "round $1: END $model/$2 (exit $?, finished runs $(finished "$2"))"
    [ "$(finished "$2")" -ge "$1" ] && return
  done
  say "round $1: UNFINISHED $model/$2 after 2 tries (restart run_groups.sh to run it again)"
}

for r in $(seq 1 "$rounds"); do
  g=0
  for group in "$@"; do
    g=$((g + 1))
    todo=""
    for cfg in $group; do [ "$(finished "$cfg")" -ge "$r" ] || todo="$todo $cfg"; done
    if [ -z "$todo" ]; then say "round $r group $g already finished"; continue; fi
    wait_quiet "$r" "$g"
    say "round $r group $g: GO ($todo )"
    delay=0
    for cfg in $todo; do run_cfg "$r" "$cfg" "$delay" & delay=$((delay + 60)); done
    wait
    say "round $r group $g: done"
  done
done
say "all $rounds rounds done"
