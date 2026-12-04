# Handover: moving TUA-Bench work to a new PC (2026-12-04)

Read this first on the new PC, then `CLAUDE.md` and `.claude/checklist.md`.

## 1. State on 2026-12-04

| Item | State |
|---|---|
| TUA-Bench and harbor commits (branch `time-aware-plugin`) | All pushed to GitHub |
| Spare-time study | Batches 7 to 12 done; reports in `subset/results/spare-time-reports/` (open `index.html`) |
| Main result | Settle stop: same solves, delivered about twice as early, 0.63 to 0.78 of the server time, on Django coding tasks with 2 agents (batches 9 to 11). Not on TUA desktop tasks (batch 12) |
| Batch 13 (Settle with qwen3.6, 33 new Django tasks x 2) | Frozen in `subset/results/analysis-plan.md` (commit `7e4dc56`), never started: the qwen3.6 server (`.220`, port 8000) has not answered since 2026-12-02. The waiting queue (tmux `d13`) was stopped on 2026-12-04 for the move |
| Old tmux sessions `fresh9`, `gen10`, `race7`, `snap8`, `tua12` | Finished runs; nothing to move |

## 2. What git does not hold, and must be copied

| Item | Path on the old PC | Note |
|---|---|---|
| Run results | `C:\Users\<win-user>\Desktop\playground\TUA-Bench\jobs\` | Ignored by git; large. Never edit its contents |
| Untracked project files | `CLAUDE.md`, `.claude/checklist.md`, `.claude/skills/`, `.claude/mermaid/`, `.claude-visuals/{archive,qwen36,qwen38,report-figures}/`, `subset/cmd.md`, `subset/results/prof-update-2026-11-26/`, `subset/tools/{diff_agreement,selector_sim,spare_time_oracle}.py`, `.vscode/` | Copy the whole repo folder, or commit them first |
| Uncommitted edits | 13 modified files (`git status`) | Copy the whole repo folder |
| Claude settings, skills, memory | `C:\Users\<win-user>\.claude\` | Memory for this project: `projects\c--Users-<win-user>-Desktop-playground-TUA-Bench\memory\` (16 files). The folder name comes from the project path, so keep the same path on the new PC, or rename the folder to match the new path |
| Harbor git copy | `C:\Users\<win-user>\Desktop\playground\harbor` | Pushed; clone or copy |
| WSL home (Ubuntu) | `/home/<win-user>/work/` (158 MB without the two repo copies), `~/.config/litellm/` (ChatGPT login), `~/.local/bin/uv` | Easiest: export the whole distro (section 3) |
| Secrets | `.env.agnes` in the repo copies | Copy by hand; never commit |
| Docker images | Django and TUA task images | Not needed: harbor rebuilds them. Do not touch other users' images |

## 3. Set up the new PC

Option A (simplest): move the WSL distro as a whole.

```
# old PC, PowerShell: writes one file with all of Ubuntu (repos, venv, ~/work, litellm login)
wsl --export Ubuntu D:\ubuntu-tua.tar
# new PC, PowerShell
wsl --import Ubuntu C:\WSL\Ubuntu D:\ubuntu-tua.tar
```

Then set the default user to `<win-user>` (`/etc/wsl.conf`, `[user] default=<win-user>`). Install Docker Desktop with WSL
integration.

Option B: rebuild WSL.

```
git clone -b time-aware-plugin https://github.com/<win-user>ane00/TUA-Bench ~/work/TUA-Bench
git clone -b time-aware-plugin https://github.com/<win-user>ane00/harbor.git ~/work/harbor   # pyproject expects ../harbor
curl -LsSf https://astral.sh/uv/install.sh | sh
cd ~/work/TUA-Bench && uv sync                                    # venv with editable harbor
mkdir -p ~/work/docker-config && echo '{"credsStore": "desktop.exe"}' > ~/work/docker-config/config.json
sudo apt install tmux
```

In both options:
- A fresh `git clone` shows placeholders such as `<qwen36-vllm-host>` and `<win-user>`: the local `redact` filter
  (`git config --get-regexp filter.redact` on the old PC) restores them. Copying the repo folder keeps it in `.git/config`;
  after a fresh clone, add both filter lines to `.git/config` and run `git checkout -- .`.
- Windows copy of the repo at `C:\Users\<user>\Desktop\playground\TUA-Bench` (results go there, see `CLAUDE.md`).
- If the Windows user or path changes, update `CLAUDE.md`, the redact filter (`.gitattributes`, `.git/config`) and
  `TUA_JOBS` in the run scripts.
- `/mnt/cfresh` was a workaround for a broken `/mnt/c` on the old PC. On the new PC, try `/mnt/c` first; set
  `TUA_JOBS=/mnt/c/Users/<user>/Desktop/playground/TUA-Bench/jobs`.
- Check the model servers answer from the new PC (`curl http://<server>:8000/v1/models`). The new PC must be on the
  same network.

## 4. Restart batch 13 on the new PC

The script was `~/work/batch13.sh` (kept in the WSL export). Its core, run in tmux `d13`, with output to `~/work/d13.log`:

```
cd ~/work/TUA-Bench
export PATH=$HOME/.local/bin:$PATH TUA_JOBS=<jobs path> DOCKER_CONFIG=$HOME/work/docker-config \
       HARBOR_APT_MIRROR=http://mirror.aarnet.edu.au/pub/ubuntu/archive
B13=swe-undrawn-single-turnsnap-time1200-rounds2
bash subset/tools/run_groups.sh d13 qwen36-35b-a3b 2 "$B13"
python3 subset/tools/settle_report.py grade --batch 13 | tee -a ~/work/d13-grade.log
python3 subset/tools/settle_report.py report --batch 13 > ~/work/batch13-report.md
echo "BATCH 13 CHAIN DONE"
```

Start it only when the qwen3.6 server answers and no other user loads it (the quiet gate in `run_groups.sh` waits for
10 quiet minutes). Then apply the frozen "Batch 13" rule, write the report (five sections) and its HTML
(`python subset/tools/report_html.py`).

## 5. Next steps of the study (after batch 13)

1. Batch 13 verdict and report.
2. A single combined write-up of batches 7 to 13 (offered to the user, not yet agreed).
3. Before any new TUA run: the TUA Dockerfiles fetch from the Ubuntu servers directly (12 of 80 builds failed in
   batch 12); prebuild the images or add a mirror to the Dockerfiles.
