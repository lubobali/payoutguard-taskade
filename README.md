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

## Run the checks
```
make install
make check
```

Security: see [SECURITY.md](SECURITY.md). All data is fictional.
