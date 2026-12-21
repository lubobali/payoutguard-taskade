# PayoutGuard

**An AI payout portal built on Taskade Genesis** for PennyPerfect Payments, a fictional payments company with 300
sales agents. All data is synthetic.

Every month each sales agent earns a residual: their share of the fees from the merchants they signed. Today an
agent emails finance "why did I earn less?" and someone checks spreadsheets by hand. PayoutGuard puts AI checks,
a dashboard, approvals and a private agent portal on top of the back office, so the answer is fast and right to
the cent.

**What it proves**
- **The AI is tested like a product.** On 180 held-out statements it never saw while I built it, it caught 120/120
  planted mistakes with the right reason and the exact dollar amount, and raised 0 false alarms on 60 tricky rows.
- **Every number is checked.** Dashboard totals equal the StarRocks back office to the cent (acceptance test 2).
- **It is safe by design.** Each agent sees only their own statement (enforced by Taskade, not the page), a
  stranger sees nothing, and no correction leaves the app without a finance approval.

**Watch the demo (2 min):** [PayoutGuard on YouTube](https://www.youtube.com/watch?v=-uXKJwtxJOE)

**Try it:** [clone the app into your own Taskade workspace](https://www.taskade.com/app/payout-close-portal-igvgifz6frvlj64e)
(free App Kit). You get the screens, the 3 agents and the 3 flows. The statement rows do not come with it (they are
private entries), webhook flows start off, and no tokens are copied. The live demo itself is invite-only.

## Screens

| Finance: November close | Finance: AI review queue |
|---|---|
| ![Finance dashboard](docs/img/01_finance_dashboard.jpg) | ![Review queue](docs/img/02_review_queue.jpg) |
| Totals match StarRocks to the cent. 8 mismatches surfaced. | The Residual Checker agent gives each mismatch a reason and the exact amount. Finance approves or rejects. |

| Approved correction | Sales agent: own statement only | Outsider: nothing |
|---|---|---|
| ![Correction Outbox](docs/img/03_correction_outbox.png) | ![Agent portal](docs/img/04_agent_sees_own_row.jpg) | ![Outsider](docs/img/05_outsider_sees_nothing.jpg) |
| After two admin approvals the note lands in the Correction Outbox. Nothing is emailed automatically. | Sofia signs in and sees one statement: hers. | A login with no linked statement sees nothing. |

## How it works

```mermaid
flowchart LR
    SR[(StarRocks back office<br/>295M transactions)] -->|read-only export| PY[This repo, Python<br/>export, plant mistakes,<br/>answer key, evals]
    PY -->|month-end webhook<br/>Bearer token| CM[Taskade flow<br/>Check month]
    CM --> RC[Residual Checker agent<br/>reason + explanation]
    RC --> RQ[Review queue<br/>finance approves]
    RQ -->|approved twice| OB[Correction Outbox]
    CM --> DB[Finance dashboard]
    AG[Sales agent sign-in] -->|own row only| AP[Agent portal]
    PY -->|eval webhook| EV[Eval run flow] --> RC
    EV -->|answers by API| SC[Scorer vs hidden key]
```

- **Code finds, AI explains.** The deterministic checker finds every mismatch and the dollar amount. The agent picks
  the reason from a fixed list and writes a short explanation for finance. It never does money math.
- **Least privilege.** The Residual Checker has 0 tools. Only the flow writes 4 review fields. The webhook rejects a
  missing or wrong token (401).

| How the AI check runs in Taskade |
|---|
| ![Eval run flow](docs/img/06_eval_flow.png) |
| Webhook -> find unanswered rows -> for each row ask the Residual Checker -> write only the review fields. |

## AI eval results (Dec 19 2026)

The Residual Checker runs inside Taskade on every eval row (mistakes and clean "trap" rows). Answers are pulled
back by API and scored against a hidden answer key. Pass bar: every mistake caught, right reason, exact amount to the
cent, no false alarms.

| Set | Rows | Mistakes: caught, right reason, exact amount | Traps left alone | Result |
|---|---|---|---|---|
| dev (used to check the prompt) | 45 | 30/30 (95% CI 89-100%) | 15/15 | PASS |
| **test (held out, scored once)** | 180 | **120/120** (95% CI 97-100%) | **60/60** (incl. 43/43 leading questions) | **PASS** |

- Prompt v1 was frozen after dev with no tuning, and the test set was imported only after that.
- Honest limits: the AI also sees `check_status` from the deterministic checker, so it explains and classifies, it
  does not detect on its own. The model is Taskade's auto router (TSK-Auto). The Agent Support chat answers from the
  payout rules only; it does not read statements yet. Full log: [docs/EVAL_LOG.md](docs/EVAL_LOG.md).
- Cost: about 130 Taskade credits per row (23,280 for the test set).

## What I learned about Taskade

[FIELD_NOTES.md](FIELD_NOTES.md): 3 things a real customer would hit, with a fix for each, and 2 things Taskade does
really well. The full build diary is in [docs/BUILD_LOG.md](docs/BUILD_LOG.md).

## The parts

| Part | Job |
|---|---|
| [StarRocks back office](https://github.com/lubobali/starrocks-payments-poc) | Raw transactions -> monthly residual per agent |
| This repo (Python) | Export, plant known mistakes + answer key, webhook sender, evals that score the AI |
| Taskade Genesis app | Dashboard, AI Residual Checker, review queue, Correction Outbox, agent sign-in (own rows only) |

## Run the checks
```
make install
make check        # ruff + 160+ tests, incl. 6 acceptance tests
```

Plan and decisions: [PLAN.md](PLAN.md). Security: [SECURITY.md](SECURITY.md). All data is fictional.
