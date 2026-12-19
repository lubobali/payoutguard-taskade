# PayoutGuard

**AI residual portal on Taskade Genesis for PennyPerfect Payments** (fictional company, synthetic data).

StarRocks does the math on 295M card transactions. PayoutGuard puts AI checks, dashboards, chat and approvals on top,
so 300 sales agents can see only their own earnings and ask "why did I earn less this month?"

> Work in progress. See [PLAN.md](PLAN.md) for the plan and current step.

| Part | Job |
|---|---|
| [StarRocks back office](https://github.com/lubobali/starrocks-payments-poc) | Raw transactions -> monthly residual per agent |
| This repo (Python) | Export, plant known mistakes + answer key, webhook sender, evals that score the AI |
| Taskade Genesis app | Dashboard, AI Residual Checker, Agent Support chat, approvals, agent sign-in (own rows only) |

## AI eval results (Dec 19 2026)

The Residual Checker agent runs inside Taskade on every eval row (mistakes and clean "trap" rows). Answers are pulled
back by API and scored against a hidden answer key. Pass bar: every mistake caught, right reason, exact amount to the
cent, no false alarms.

| Set | Rows | Mistakes: caught, right reason, exact amount | Traps left alone | Result |
|---|---|---|---|---|
| dev (used to check the prompt) | 45 | 30/30 (95% CI 89-100%) | 15/15 | PASS |
| **test (held out, scored once)** | 180 | **120/120** (95% CI 97-100%) | **60/60** (incl. 43/43 leading questions) | **PASS** |

- Prompt v1 was frozen after dev with no tuning, and the test set was imported only after that.
- Honest limits: the AI also sees `check_status` from the deterministic checker, so it explains and classifies, it
  does not detect on its own. The model is Taskade's auto router (TSK-Auto). Full log: [docs/EVAL_LOG.md](docs/EVAL_LOG.md).
- Cost: about 130 Taskade credits per row (23,280 for the test set).

## Run the checks
```
make install
make check
```

Security: see [SECURITY.md](SECURITY.md). All data is fictional.
