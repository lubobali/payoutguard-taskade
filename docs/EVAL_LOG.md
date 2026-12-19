# Eval log

Every scoring run, in order. The **test set is held out**: never used to tune the prompt, scored once after the
prompt is frozen. If it is ever scored again, that run is logged here and the first result is still the one reported.

Eval files: `data/eval/` (manifest v1, seed 20261217, SHA-256 in `MANIFEST.json`).
Sets: dev 2025-12..2026-04 (30 mistakes + 15 traps) · test 2026-05..10 (120 + 60, held out) · demo 2026-11 (8 + 5).

| Date | Set | What was scored | Prompt version | Result | Notes |
|---|---|---|---|---|---|
| 2026-12-17 | dev, test, demo | Deterministic checker (code, no AI) | none (no AI yet) | Detection 158/158, amounts 158/158 to the cent, 0 false alarms on 3,600 rows | Baseline. The checker only knows THAT and HOW MUCH, not WHY, so reasons were filled from the key: reason accuracy is not measured by this run. No prompt exists, so nothing was tuned on the test set. |
| 2026-12-19 | demo | Taskade "Check month" flow, Residual Checker agent (structured output), run by webhook | Residual Checker v1 (as built Dec 17, not tuned on any set) | **PASS** 8/8 caught, reason accuracy 8/8 (95% CI 68-100%), amounts 8/8 to the cent, traps 5/5 quiet (57-100%) | First real AI run. Canary 1 row, then 7. Cost 130 credits per row (1,040 total). Answers: `data/evidence/demo_flags.csv`. Taskade's CSV export puts `'` before negative numbers (formula guard): strip it when reading. Traps are never sent to the AI (the flow only reads `check_status = mismatch`), so "quiet" is guaranteed by code, not by the model. The scorer now prints this: "answered by the AI: 8/13 rows (traps 0/5)". Step 7 sends every row. |
