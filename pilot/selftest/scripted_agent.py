"""Self-test of the H7 stop mechanics in a real task container, with a scripted model (no model server).

The plan's engineering checks (p11: long tool cancellation, the saved deliverable when the budget runs out, the
hard stop) need a run where the timing is known in advance. Here the model is a script: each reply is a fixed
terminus JSON answer, returned after a fixed delay. Everything else is the real Harbor pipeline: Docker task
environment, tmux terminal with recording, budget meter, verifier.

Script "interrupt" (budget 20 s in pilot/selftest/selftest-interrupt.yaml):
  reply 1 after 2 s:  edit a file, start `sleep 900 &` (background), print the process tree into the pane log
                      (agent/terminus_2.pane), start `sleep 600` (foreground, waited 1 s)
  reply 2 after 60 s: still being written at the deadline, so the hard deadline cancels it
Expected metadata.budget: stop "time", cut_replies 1, stop_interrupt with sleep in the foreground before and none
after (stopped true, 1 Ctrl-C), the background sleep still listed, final_diff with 1 file changed.
Result on 2026-11-11 (django__django-11099): all as expected; work stopped at 21.7 s, cleanup 2.8 s, deliverable
final at 24.5 s (4.5 s past the 20 s budget).

    cd ~/work/TUA-Bench
    PYTHONPATH=pilot/selftest uv run --no-sync harbor run -c pilot/selftest/selftest-interrupt.yaml \
        -o <TUA-Bench on C:>/jobs/pilot/selftest-interrupt --yes
"""
import asyncio
import json

from harbor.agents.terminus_2.terminus_2 import Terminus2
from harbor.agents.terminus_2.terminus_2_harness7 import Terminus2Harness7
from harbor.agents.terminus_2.terminus_2_harness14 import RaceAttempt, Terminus2Harness14
from harbor.llms.base import BaseLLM, LLMResponse
from harbor.models.metric.usage_info import UsageInfo


def reply(commands, done=False):
    return json.dumps({"analysis": "scripted", "plan": "scripted",
                       "commands": [{"keystrokes": k, "duration": d} for k, d in commands],
                       "task_complete": done})


SCRIPTS = {
    "interrupt": [
        (2.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5),
                     ("sleep 900 &\n", 0.5),
                     ("ps -eo pid,ppid,pgid,sid,tty,tpgid,stat,comm,args | cut -c1-150\n", 1.0),
                     ("sleep 600\n", 1.0)])),
        (60.0, reply([("", 1.0)])),
    ],
    # Stop during a flood of test output (the case behind batch 3's late stops, 2026-11-19): a parallel Django test
    # run with 26 workers and verbose output, waited 120 s, so the 40 s deadline (selftest-testflood.yaml) cuts the
    # wait while the workers still print. Checks v22 (no screen read after the cut) and v23 (Ctrl-C, then SIGKILL).
    "testflood": [
        (2.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5),
                     ("cd /testbed/tests && python runtests.py --parallel 26 -v 2 admin_views admin_inlines "
                      "model_forms forms_tests\n", 120.0)])),
        (60.0, reply([("", 1.0)])),
    ],
    # H14 race checks (pilot/selftest/selftest-race-*.yaml). "probe": show the attempt's session, folder, PYTHONPATH and
    # Django in its pane log, then wait past the deadline. "quickdone": confirmed done at about 23 s (during the flood of
    # the other attempt). "refdone": the reference fix of django__django-11099 in the attempt's own folder, then done.
    # "idle": replies that take 300 s (cut by the deadline or cancelled when the other attempt wins).
    "probe": [
        (2.0, reply([("tmux display-message -p 'session=#S'; pwd; echo pythonpath=$PYTHONPATH; "
                      "python -c 'import django; print(django.__file__)'\n", 2.0),
                     ("sleep 300\n", 120.0)])),
        (300.0, reply([("", 1.0)])),
    ],
    "quickdone": [
        (20.0, reply([("echo quick\n", 0.5)], done=True)),
        (2.0, reply([("echo quick-confirmed\n", 0.5)], done=True)),
    ],
    "refdone": [
        (2.0, reply([(r"perl -pi -e 's/\+\$\x27$/+\\Z\x27/' django/contrib/auth/validators.py" + "\n", 0.5),
                     ("git diff --stat\n", 0.5)], done=True)),
        (2.0, reply([("echo ref-confirmed\n", 0.5)], done=True)),
    ],
    "idle": [(300.0, reply([("", 1.0)]))] * 3,
    # H15 contract checks (pilot/selftest/selftest-contract-*.yaml, contract 20 s, limit 40 s): a tracked edit, an
    # untracked file (in the snapshots) and an untracked test file (left out), then 3 s turns that never say done.
    "contract": [
        (1.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5),
                     ("echo 'print(1)' > /testbed/reproduce_snap.py\n", 0.5),
                     ("echo 'x = 1' > /testbed/tests/test_snapnew.py\n", 0.5)])),
    ] + [(2.0, reply([("echo tick\n", 0.5)]))] * 30,
    # Snapshots during a test flood (selftest-snap-flood.yaml): the 26-worker Django test run of "testflood" in the
    # background, and 2 s turns that keep reading its log, so a snapshot that held up the loop would show as a long turn.
    "snapflood": [
        (1.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5),
                     ("(cd /testbed/tests && python runtests.py --parallel 26 -v 2 admin_views admin_inlines "
                      "model_forms forms_tests > /tmp/flood.log 2>&1 &)\n", 0.5)])),
    ] + [(2.0, reply([("tail -c 300 /tmp/flood.log\n", 0.5)]))] * 30,
    # Per-turn snapshots (v28, selftest-turnsnap.yaml, django__django-11880, limit 60 s): turn 1 changes nothing (not
    # written); 2 a tracked edit (written); 3 an untracked file (written; the normalised source diff is unchanged); 4 an
    # untracked test file (left out of the snapshot: not written); 5 undoes the edit of turn 2 and applies the reference
    # fix (written); then 8 quiet turns (the settle point, with a scaled D of 10 s, falls among them); then a README edit
    # (written; so the settle diff differs from the final state and is graded in a container); then quiet turns.
    "turnsnap": [
        (1.0, reply([("echo tick\n", 0.5)])),
        (1.0, reply([("sed -i '1i # selftest partial' /testbed/django/forms/fields.py\n", 0.5)])),
        (1.0, reply([("echo 'print(1)' > /testbed/reproduce_ts.py\n", 0.5)])),
        (1.0, reply([("echo 'x = 1' > /testbed/tests/test_tsnew.py\n", 0.5)])),
        (1.0, reply([("sed -i '1d' /testbed/django/forms/fields.py && sed -i 's/^        result.widget = "
                      "copy.deepcopy(self.widget, memo)$/&\\n        result.error_messages = self.error_messages.copy()/' "
                      "/testbed/django/forms/fields.py\n", 0.5)])),
    ] + [(2.0, reply([("echo tick\n", 0.5)]))] * 8 + [
        (1.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5)])),
    ] + [(2.0, reply([("echo tick\n", 0.5)]))] * 30,
    # Live settle stop (v29, selftest-settle.yaml, django__django-11880, settle rule scaled to D10 k1): the first five
    # turns of "turnsnap" (the reference fix at turn 5), then `sleep 600` in the foreground (waited 1 s) and quiet
    # turns: the settle stop comes about 10 s after the fix, while the sleep runs, so its Ctrl-C must end it.
    # The README edit of "turnsnap" never comes: the settled diff is the reference fix (reward 1).
    "settle": [
        (1.0, reply([("echo tick\n", 0.5)])),
        (1.0, reply([("sed -i '1i # selftest partial' /testbed/django/forms/fields.py\n", 0.5)])),
        (1.0, reply([("echo 'print(1)' > /testbed/reproduce_ts.py\n", 0.5)])),
        (1.0, reply([("echo 'x = 1' > /testbed/tests/test_tsnew.py\n", 0.5)])),
        (1.0, reply([("sed -i '1d' /testbed/django/forms/fields.py && sed -i 's/^        result.widget = "
                      "copy.deepcopy(self.widget, memo)$/&\\n        result.error_messages = self.error_messages.copy()/' "
                      "/testbed/django/forms/fields.py\n", 0.5)])),
    ] + [(1.0, reply([("sleep 600\n", 1.0)]))] + [
        (2.0, reply([("", 1.0)]))] * 30 + [(1.0, reply([("echo '# selftest' >> /testbed/README.rst\n", 0.5)]))],
    # State hash (harbor v31, selftest-statehash.yaml, TUA tasks, limit 480 s): the determinism check and the
    # simulated settle. Phase A (about 130 s): 8 idle turns, each saving the full H5 snapshot (mtimes, processes,
    # ports, tabs, windows, packages) to the agent log folder, outside the snapshot roots. Phase B (about 100 s): start
    # every desktop app the image has (Chrome, LibreOffice, Thunderbird), then 6 idle turns with full snapshots.
    # Phase C: write /app/selftest-state.txt (~/ if /app is not writable; a state change), then 6 idle turns (about 95 s): the settle rule scaled
    # to D30 k1 fires about 30 s after the change (subset/tools/settle_tua_report.py --D 30). Then done.
    "statecheck": [
        (15.0, reply([("python3 /tmp/.h5_snapshot.py > /logs/agent/full-A$(date +%s).json 2>/dev/null\n", 3.0)]))
    ] * 8 + [
        (2.0, reply([("for a in google-chrome libreoffice thunderbird; do command -v $a >/dev/null && "
                      "(nohup $a >/dev/null 2>&1 &); done; echo launched\n", 5.0)])),
    ] + [
        (15.0, reply([("python3 /tmp/.h5_snapshot.py > /logs/agent/full-B$(date +%s).json 2>/dev/null\n", 3.0)]))
    ] * 6 + [
        (2.0, reply([("echo selftest > /app/selftest-state.txt 2>/dev/null || echo selftest > ~/selftest-state.txt\n",
                      0.5)])),
    ] + [(15.0, reply([("echo tick\n", 0.5)]))] * 6 + [
        (1.0, reply([("echo done\n", 0.5)], done=True)),
        (1.0, reply([("echo done\n", 0.5)], done=True)),
    ],
    # Plugin-off check: the same short conversation for stock terminus-2 and for H7 with each feedback level.
    # Commands with fixed output (no progress meters); 8 s replies so that concurrent trials overlap.
    "baseline": [
        (8.0, reply([("ls /testbed | head -3\n", 1.0), ("python -c 'print(6*7)'\n", 1.0)])),
        (8.0, reply([("echo selftest-done\n", 0.5)], done=True)),
    ],
}


class ScriptedLLM(BaseLLM):
    def __init__(self, script: str):
        super().__init__()
        self._script = list(SCRIPTS[script])

    async def call(self, prompt: str, **kwargs) -> LLMResponse:
        delay, text = self._script.pop(0) if self._script else (0.0, reply([], done=True))
        await asyncio.sleep(delay)
        return LLMResponse(content=text, model_name="scripted",
                           usage=UsageInfo(prompt_tokens=len(prompt) // 4, completion_tokens=len(text) // 4,
                                           cache_tokens=0, cost_usd=0.0))

    def get_model_context_limit(self) -> int:
        return 131072

    def get_model_output_limit(self) -> int | None:
        return 8192


class ScriptedStock(Terminus2):
    def __init__(self, *args, script: str = "baseline", **kwargs):
        super().__init__(*args, **kwargs)
        self._llm = ScriptedLLM(script)

    def version(self) -> str | None:
        return (super().version() or "") + "-scripted"


class ScriptedH7(Terminus2Harness7):
    def __init__(self, *args, script: str = "interrupt", **kwargs):
        super().__init__(*args, **kwargs)
        self._llm = ScriptedLLM(script)

    def version(self) -> str | None:
        return super().version() + "-scripted"


class ScriptedRace(Terminus2Harness14):
    """H14 with one script per attempt: `scripts: "testflood,quickdone"` gives attempt 1 the first, attempt 2 the second."""

    def __init__(self, *args, scripts: str = "baseline", **kwargs):
        self._scripts = scripts.split(",")
        super().__init__(*args, **kwargs)

    def _attempt_class(self):
        scripts = self._scripts

        class Attempt(RaceAttempt):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._llm = ScriptedLLM(scripts[self.attempt - 1])

        return Attempt

    def version(self) -> str | None:
        return super().version() + "-scripted"
