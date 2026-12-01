# Batch 10 report: live H16 Settle (rule D120 k1), terminus-2 + qwen3.8, 20 dev tasks

Config `qwen38-flash-next/swe-dev-settle-live-time1200-rounds2`; rounds (finished job folders): 2 (2026-12-01__06-19-17, 2026-12-01__07-28-29); 40 trials on 20 tasks; trial errors 0.

## 1. Frozen pass rules

| Rule | Value | Pass rule | Pass |
|---|---|---|---|
| 1. Solved at the end | 29 of 40 | within +-5 of 26.7 (8a simulated T 40 of 60 x 40/60) | yes |
| 2. Settled-pass rate (solved / settle-stopped) | 28 of 32 (0.88) | 0.68 to 0.88 (8a simulated: 32 of 41) | yes |
| 3. P95 delivery lateness of settle stops (loop end - settle time) | 0.2 s (32 of 32 stops measured) | 5 s or less | yes |
| 4. Settle stops with a foreground process left (or no listing) | 0 of 32 | 0 | yes |

**Decision: live Settle behaves as simulated (all four pass).**

## 2. Stops and timing

| Item | Value |
|---|---|
| Ended by: settle / own done / time | 32 / 1 / 7 |
| Settle time s, median / P95 / max | 372.2 / 904.3 / 1038.1 |
| Lateness s (loop end - settle), median / P95 / max | 0.0 / 0.2 / 1.0 |
| Cleanup s (Ctrl-C, listing, saved diff), median / P95 / max | 1.5 / 3.0 / 3.7 |
| End of the trial - settle time (incl. cleanup), median / P95 / max | 1.6 / 3.2 / 4.1 |
| Settle stops with background jobs left running (by design) | 0 of 32 |
| Turn snapshot calls; timeouts; errors | 330; 0; 0 |

## 3. Descriptive: D(t), AUC and stream-seconds against batch 8a single (D120 k1)

| Arm | D(300) | D(600) | D(900) | D(1200) | AUC |
|---|---|---|---|---|---|
| Batch 10, live T | 15 of 40 | 21 of 40 | 26 of 40 | 29 of 40 | 22.8 |
| 8a single as run (C), x 40/60 | 4.7 | 14.0 | 20.7 | 27.3 | 16.7 |
| 8a single simulated T, x 40/60 | 16.0 | 23.3 | 24.0 | 26.7 | 22.5 |

- AUC, live T - 8a C: +6.1 (+2.8 to +9.3) per 40; live T - 8a simulated T: +0.3 (-3.1 to +3.8) per 40 (paired bootstrap over the 20 tasks, 4000 resamples, seed 0; different runs, descriptive).

- Stream-seconds: live T 23777 s; 8a single as run 29837 s and simulated T 21948 s (x 40/60); live T / 8a C = 0.80.

| Task | Solved | Settle stops | Ends (s) |
|---|---|---|---|
| django__django-10880 | 2 of 2 | 2 | 287, 374 |
| django__django-10914 | 2 of 2 | 2 | 783, 1040 |
| django__django-10973 | 1 of 2 | 1 | 877, 1202 |
| django__django-10999 | 0 of 2 | 1 | 690, 340 |
| django__django-11066 | 2 of 2 | 2 | 177, 208 |
| django__django-11087 | 0 of 2 | 0 | 1201, 1202 |
| django__django-11095 | 2 of 2 | 2 | 430, 815 |
| django__django-11099 | 2 of 2 | 2 | 222, 179 |
| django__django-11119 | 2 of 2 | 2 | 217, 274 |
| django__django-11133 | 2 of 2 | 2 | 232, 253 |
| django__django-11141 | 0 of 2 | 1 | 906, 1201 |
| django__django-11149 | 1 of 2 | 0 | 1201, 1203 |
| django__django-11163 | 2 of 2 | 2 | 180, 186 |
| django__django-11179 | 2 of 2 | 2 | 238, 248 |
| django__django-11206 | 2 of 2 | 2 | 576, 755 |
| django__django-11211 | 1 of 2 | 1 | 1001, 1201 |
| django__django-11239 | 2 of 2 | 2 | 368, 864 |
| django__django-11265 | 0 of 2 | 2 | 702, 452 |
| django__django-11276 | 2 of 2 | 2 | 591, 538 |
| django__django-9296 | 2 of 2 | 2 | 217, 209 |

