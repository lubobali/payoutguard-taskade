# PayoutGuard

**A customer deployment on Taskade Genesis, done the forward deployed way: learn the workflow, build it live, ship
it, send the gaps back to engineering.** Built in 3 days for the Taskade AI Forward Deployed Engineer role.

🌐 **[Project page](https://lubobali.com/projects/payoutguard)** · ▶️ **[Watch the 7 min demo](https://www.youtube.com/watch?v=-uXKJwtxJOE)** · 🧩 **[Clone the App Kit](https://www.taskade.com/app/payout-close-portal-igvgifz6frvlj64e)** · 📝 **[Field notes for engineering](FIELD_NOTES.md)**

## The customer

**PennyPerfect Payments** (fictional, all data synthetic) pays 300 sales agents a monthly residual: their share of
the fees from the merchants they signed. Today an agent emails finance "why did I earn less?" and someone checks
spreadsheets by hand. One cent wrong, and the agent calls you angry.

**What I shipped for them:** a live Taskade Genesis app where finance closes the month and every agent sees only
their own statement.
- **Month-end close:** $3.7M expected vs paid, 8 mismatches found, totals equal the warehouse to the cent.
- **AI review queue:** code finds the mismatch, the Residual Checker agent explains why, from the payout rules doc.
- **Human in the loop:** an approved correction is drafted, approved a second time, and waits in an Outbox. Nothing
  is emailed by itself.
- **Private sign-in:** finance admins see every row, each agent sees only their own, a stranger sees nothing.
  Enforced by Taskade's server, not by the page.

**Results**
- **The AI is tested like a product.** On 180 held-out statements it never saw while I built it, it caught 120/120
  planted mistakes with the right reason and the exact dollar amount, and raised 0 false alarms on 60 tricky rows.
- **Every number is checked.** Dashboard totals equal the StarRocks back office to the cent (acceptance test 2).
- **166 tests** run in CI on every push, plus secret scanning.

## The job, done

Every line of the role, and where it happens in this project.

| What the role asks | What I did here |
|---|---|
| Scope a customer workflow and build it live in Genesis with EVE | Mapped the month-end payout close, built it with EVE as a live app: dashboard, review queue, Outbox, agent portal |
| Custom AI agents with knowledge from customer docs | 3 agents. The Residual Checker uses the payout rules doc as knowledge, has 0 tools (least privilege) and gives structured answers |
| Automations, webhooks, REST API | 3 flows: Check month (webhook with Bearer token, 401 on a wrong one), Send correction, Eval run. Python reads results back with the Taskade REST API |
| App User sign-in, record access, test with a second account | Private entries with an owner field, admins see every row. Tested with a second agent and an outsider before launch ([screens](#screens)) |
| Publish an App Kit for other teams | [Free App Kit](https://www.taskade.com/app/payout-close-portal-igvgifz6frvlj64e), listed publicly. Private rows and tokens stay out |
| Send product gaps to engineering, write guides | [FIELD_NOTES.md](FIELD_NOTES.md): 4 gaps with a fix for each. Full diary: [BUILD_LOG.md](docs/BUILD_LOG.md) |
| Shipped LLM apps to real users, Python, APIs | Python pipeline + evals in this repo; the AI is scored against a hidden answer key, not trusted |
| Good judgment on fast prototypes | Safety and tests first, features second ([PLAN.md](PLAN.md)). Money math stays in code, the AI only explains |
| Explain it to an engineer and a business owner | The [demo video](https://www.youtube.com/watch?v=-uXKJwtxJOE) for the business owner, this README and the eval log for the engineer |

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

[FIELD_NOTES.md](FIELD_NOTES.md): 4 things a real customer would hit, with a fix for each, and 2 things Taskade does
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
make check        # ruff + 166 tests, incl. 6 acceptance tests
```

Plan and decisions: [PLAN.md](PLAN.md). Security: [SECURITY.md](SECURITY.md). All data is fictional.

## About me

I'm Lubo Bali, a data and AI engineer from payments: I built residual and reconciliation systems for a payments
company, so this customer problem is one I know from the inside. I like the forward deployed work: sit with the
team, build the thing in days, and bring back what the product should do better.

I also build with MCP: my LuBot MCP server (connects AI assistants to your own analytics and files) is approved
in the ChatGPT app directory.

[LinkedIn](https://www.linkedin.com/in/lubo-bali/) · [lubobali.com](https://lubobali.com/) · [GitHub](https://github.com/lubobali)
