# Batch 12 report: H16 Settle on TUA-Bench, simulated from the state hash (rule D120 k1), measurement only

Config `qwen38-flash-next/tua-settle-measure-time2400-rounds2`; rounds (finished job folders): 2 (2026-12-01__19-10-30, 2026-12-01__22-58-03); 80 trials on 40 tasks; trial errors 23; times 600, 1200, 1800, 2400 s; thresholds scaled by 80 / 80.

- Trial errors by type (counted as failures, reward 0 if missing): AgentTimeoutError 11, RuntimeError 12

## 1. Frozen pass rules

| Rule | Value | Pass rule | Pass |
|---|---|---|---|
| 1. Fired (settled) | 23 of 80 | at least 40 of 80 | no |
| 2. Deliverable known, of fired | 5 of 23 (0.22) | 0.60 or more | no |
| 3. Settle state = final state, of fired with final reward 1 | 3 of 6 (0.50) | 0.85 or more | no |
| 4. Unknown (fired, not known) | 18 of 80 | at most 15 of 80 | no |

**Decision: C2 not supported; failed rule(s): 1 (fired), 2 (known), 3 (settle state = final, solved), 4 (unknowns).**

## 2. Delivered value (reported, no pass rule)

| Measure | Value |
|---|---|
| Delivered AUC T - C, unknown as C (95% CI, paired bootstrap over tasks) | +0.5 (+0.0 to +1.2) per 80 |
| Delivered AUC T - C, worst case: unknown = 0 at s | -1.8 (-4.8 to +0.5) per 80 |
| Stream-seconds T / C (T: s for every fired trial) | 78545 s / 101542 s = 0.77 |
| Solved at the end: C; T (unknown as C); T worst case | 31 of 80; 31 of 80; 28 of 80 |
| Mean reward (partial credit): C; T; T worst case | 0.433; 0.433; 0.381 |

D(t): solved and ended by t + 10 s (x of n); reward-weighted: the sum of rewards of trials ended by t + 10 s.

| Arm | D(600) | D(1200) | D(1800) | D(2400) | AUC | R(600) | R(1200) | R(1800) | R(2400) | reward AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| C (as run) | 19 | 27 | 31 | 31 | 27.0 | 19.8 | 28.5 | 32.5 | 34.7 | 28.9 |
| T (unknown as C) | 21 | 27 | 31 | 31 | 27.5 | 21.8 | 28.5 | 32.5 | 34.7 | 29.4 |
| T (worst case) | 20 | 25 | 28 | 28 | 25.2 | 20.8 | 26.5 | 29.5 | 30.5 | 26.8 |

## 3. Secondary

| Tasks | Trials | Solved | Fired | Known | Known, of fired solved | Known, app internals too | Known, app internals, tabs and windows too | Hash never changed |
|---|---|---|---|---|---|---|---|---|
| all | 80 | 31 | 23 | 5 | 3 of 6 | 4 | 3 | 6 |
| graded on files or settings | 56 | 10 | 17 | 3 | 1 of 3 | 2 | 2 | 1 |
| graded on an open page or window (GUI_TASKS) | 24 | 21 | 6 | 2 | 2 of 3 | 2 | 1 | 5 |

- Unknown by cause: changed after the settle point 18, a later call without a hash or no final call 0; unknown with final reward 1 (possible losses) 3.
- No start hash (cannot settle): 12 of 80.
- Settle times s: median 523 s, P10 329 s, P90 1402 s; time saved (C's end - s) median 951 s.
- State-hash calls: 1147, timeouts 0, errors 0; seconds per trial median 4.2, max 86.9; per call max 15.0 s; content written 15.2 MB.
- Mixed tasks (solved in some rounds, not all): 7 of 40.
- Out-of-memory stalls, window 2026-12-01 19:10:34 to 2026-12-02 03:15:30: no `invoked oom-killer` line in the kernel log.

## 4. Per trial

| Task | Job | Reward | C end s | Calls | Distinct hashes | Settle s | Deliverable | Error |
|---|---|---|---|---|---|---|---|---|
| 003-rebuild-energy-model | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 003-rebuild-energy-model | 22-58-03 | 0.00 | 2400 | 18 | 10 | 1710 (turn 15) | changed | AgentTimeoutError |
| 005-optimize-cold-plate | 19-10-30 | 0.33 | 2400 | 9 | 4 | - | - | AgentTimeoutError |
| 005-optimize-cold-plate | 22-58-03 | 0.00 | 2400 | 3 | 1 | - | - | AgentTimeoutError |
| 007-reconstruct-prostate-obj | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 007-reconstruct-prostate-obj | 22-58-03 | 0.66 | 2321 | 20 | 15 | - | - |  |
| 009-repair-org-chart-layout | 19-10-30 | 0.00 | 1341 | 14 | 5 | 374 (turn 4) | changed |  |
| 009-repair-org-chart-layout | 22-58-03 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 012-hide-na-budget-values | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 012-hide-na-budget-values | 22-58-03 | 1.00 | 444 | 10 | 4 | - | - |  |
| 016-count-invoice-pivot | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 016-count-invoice-pivot | 22-58-03 | 0.00 | 1549 | 14 | 4 | 894 (turn 6) | changed |  |
| 018-calculate-total-earnings | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 018-calculate-total-earnings | 22-58-03 | 1.00 | 555 | 13 | 5 | 393 (turn 7) | changed |  |
| 020-calculate-period-rate | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 020-calculate-period-rate | 22-58-03 | 0.00 | 295 | 7 | 2 | - | - |  |
| 021-fill-ramp-chart | 19-10-30 | 1.00 | 270 | 9 | 4 | - | - |  |
| 021-fill-ramp-chart | 22-58-03 | 0.00 | 171 | 8 | 2 | - | - |  |
| 025-product-channel-pivots | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 025-product-channel-pivots | 22-58-03 | 0.00 | 2400 | 19 | 9 | - | - | AgentTimeoutError |
| 029-natural-products-page | 19-10-30 | 1.00 | 342 | 13 | 3 | - | - |  |
| 029-natural-products-page | 22-58-03 | 1.00 | 187 | 9 | 1 | - | - |  |
| 030-womens-nike-jerseys | 19-10-30 | 1.00 | 148 | 9 | 1 | - | - |  |
| 030-womens-nike-jerseys | 22-58-03 | 1.00 | 192 | 9 | 2 | - | - |  |
| 033-prostate-volume-est | 19-10-30 | 0.66 | 2400 | 24 | 19 | 378 (turn 8) | changed | AgentTimeoutError |
| 033-prostate-volume-est | 22-58-03 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 034-turn-off-dark-mode | 19-10-30 | 1.00 | 850 | 18 | 8 | - | - |  |
| 034-turn-off-dark-mode | 22-58-03 | 1.00 | 1018 | 19 | 11 | - | - |  |
| 038-zurich-rental-car | 19-10-30 | 1.00 | 1281 | 33 | 24 | - | - |  |
| 038-zurich-rental-car | 22-58-03 | 1.00 | 1651 | 31 | 18 | - | - |  |
| 039-manchester-forecast | 19-10-30 | 1.00 | 748 | 20 | 2 | 385 (turn 8) | known |  |
| 039-manchester-forecast | 22-58-03 | 1.00 | 189 | 10 | 2 | - | - |  |
| 042-black-sale-coffee-makers | 19-10-30 | 1.00 | 124 | 10 | 1 | - | - |  |
| 042-black-sale-coffee-makers | 22-58-03 | 1.00 | 1402 | 17 | 12 | - | - |  |
| 043-load-hello-extension | 19-10-30 | 1.00 | 482 | 11 | 5 | - | - |  |
| 043-load-hello-extension | 22-58-03 | 1.00 | 245 | 12 | 5 | - | - |  |
| 044-etsy-saved-passwords | 19-10-30 | 1.00 | 981 | 17 | 11 | - | - |  |
| 044-etsy-saved-passwords | 22-58-03 | 1.00 | 994 | 15 | 6 | 523 (turn 6) | changed |  |
| 045-united-bag-fee-page | 19-10-30 | 1.00 | 675 | 13 | 3 | 636 (turn 9) | known |  |
| 045-united-bag-fee-page | 22-58-03 | 1.00 | 520 | 13 | 6 | - | - |  |
| 046-restore-tripadvisor-tab | 19-10-30 | 1.00 | 304 | 14 | 1 | - | - |  |
| 046-restore-tripadvisor-tab | 22-58-03 | 1.00 | 190 | 11 | 1 | - | - |  |
| 048-tamiflu-side-effects | 19-10-30 | 1.00 | 177 | 8 | 2 | - | - |  |
| 048-tamiflu-side-effects | 22-58-03 | 1.00 | 141 | 10 | 2 | - | - |  |
| 050-mri-png-slices | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 050-mri-png-slices | 22-58-03 | 1.00 | 1620 | 12 | 7 | 509 (turn 4) | changed |  |
| 052-vignette-filter-window | 19-10-30 | 0.00 | 2400 | 35 | 4 | 478 (turn 11) | changed |  |
| 052-vignette-filter-window | 22-58-03 | 0.00 | 2400 | 31 | 6 | 480 (turn 5) | changed | AgentTimeoutError |
| 054-prostate-label-obj | 19-10-30 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 054-prostate-label-obj | 22-58-03 | 0.50 | 2400 | 19 | 10 | 555 (turn 8) | changed | AgentTimeoutError |
| 059-make-summary-slide | 19-10-30 | 0.00 | 2400 | 23 | 9 | 1402 (turn 13) | known | AgentTimeoutError |
| 059-make-summary-slide | 22-58-03 | 0.00 | 2010 | 16 | 9 | - | - |  |
| 061-insert-features-table | 19-10-30 | 0.00 | 114 | 8 | 2 | - | - |  |
| 061-insert-features-table | 22-58-03 | 0.00 | 125 | 8 | 2 | - | - |  |
| 067-align-slide-textboxes | 19-10-30 | 0.00 | 203 | 9 | 2 | - | - |  |
| 067-align-slide-textboxes | 22-58-03 | 0.00 | 2400 | 0 | 0 | - | - | RuntimeError |
| 069-linux-ls-tutorial | 19-10-30 | 0.00 | 872 | 19 | 8 | 329 (turn 7) | changed |  |
| 069-linux-ls-tutorial | 22-58-03 | 0.00 | 631 | 15 | 3 | 552 (turn 11) | known |  |
| 071-paste-image-docx | 19-10-30 | 0.00 | 280 | 11 | 3 | 197 (turn 4) | changed |  |
| 071-paste-image-docx | 22-58-03 | 0.00 | 248 | 12 | 3 | - | - |  |
| 088-extract-presenter-photos | 19-10-30 | 0.00 | 2400 | 20 | 13 | - | - | AgentTimeoutError |
| 088-extract-presenter-photos | 22-58-03 | 0.00 | 2400 | 26 | 16 | 1449 (turn 17) | changed | AgentTimeoutError |
| 089-install-recommended-exts | 19-10-30 | 1.00 | 1019 | 21 | 2 | 153 (turn 4) | known |  |
| 089-install-recommended-exts | 22-58-03 | 0.00 | 1695 | 30 | 7 | 1220 (turn 19) | changed |  |
| 094-author-homepage-bookmarks | 19-10-30 | 0.00 | 1684 | 37 | 2 | - | - |  |
| 094-author-homepage-bookmarks | 22-58-03 | 0.00 | 2302 | 24 | 13 | - | - |  |
| 095-save-apple-searching-page | 19-10-30 | 0.75 | 1036 | 18 | 10 | - | - |  |
| 095-save-apple-searching-page | 22-58-03 | 0.75 | 560 | 11 | 5 | - | - |  |
| 096-first-author-table | 19-10-30 | 0.00 | 315 | 18 | 2 | - | - |  |
| 096-first-author-table | 22-58-03 | 0.00 | 291 | 13 | 2 | - | - |  |
| 099-professor-contact-info | 19-10-30 | 1.00 | 363 | 12 | 2 | - | - |  |
| 099-professor-contact-info | 22-58-03 | 0.00 | 2051 | 34 | 7 | 596 (turn 17) | changed |  |
| 100-name-mountain-photos | 19-10-30 | 0.00 | 2400 | 38 | 12 | 423 (turn 10) | changed |  |
| 100-name-mountain-photos | 22-58-03 | 0.00 | 2386 | 48 | 17 | 758 (turn 21) | changed |  |
| 109-setup-outlook-account | 19-10-30 | 1.00 | 411 | 17 | 8 | - | - |  |
| 109-setup-outlook-account | 22-58-03 | 0.00 | 2399 | 30 | 18 | 624 (turn 14) | changed | AgentTimeoutError |
| 115-remove-explorer-find-key | 19-10-30 | 0.00 | 88 | 8 | 3 | - | - |  |
| 115-remove-explorer-find-key | 22-58-03 | 0.00 | 145 | 8 | 2 | - | - |  |
| 119-tabstop-sentence-split | 19-10-30 | 1.00 | 870 | 17 | 6 | - | - |  |
| 119-tabstop-sentence-split | 22-58-03 | 1.00 | 438 | 9 | 2 | - | - |  |

