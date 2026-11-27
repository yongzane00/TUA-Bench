# Excluded tasks

Tasks that fail the reproducibility check (`check_tasks.py`): the reference fix must score 1 and no change must score
0. `select_tasks.py` skips every task listed here and takes the next candidate by its own rule. The fresh stage-3 set
(`select_fresh.py`) does not replace its excluded tasks: the set shrinks.

| Task | Oracle (reference fix) | Nop (no change) | Why it cannot measure a fix |
|---|---|---|---|
| `django__django-7530` | 1, 1 | 1 | Its one FAIL_TO_PASS test (`test_squashmigrations_initial_attribute`) already passes on the untouched repo; first seen when a smoke trial scored 1 without changing any file |
| `django__django-10097` | 0, 0 | 0 | The reference fix itself fails (438 required tests, 475 s to grade), so no agent can pass it |
| `django__django-13089` | 1, 0 | 0 | Fresh set (stage 3), not replaced. The reference fix scored 0 in 1 of 2 attempts: the PASS_TO_PASS test `test_view_decorator (cache.tests.CacheMiddlewareTest)` failed once (`b'Hello World 11' != b'Hello World 1'`, a timing-dependent cache test), so a correct fix can score 0 (oracle-fresh `2026-11-27__17-55-08`) |
