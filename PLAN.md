# PayoutGuard: plan

AI residual portal on Taskade Genesis for PennyPerfect Payments (fictional company, synthetic data).
StarRocks does the math on 295M transactions. PayoutGuard puts AI checks, dashboards, chat and approvals on top.

Big picture first. Each step gets its detailed plan **just before** we start it (rolling plan).
A step is done only when its tests pass and CI is green.

## The story
PennyPerfect Payments has ~300 sales agents who earn monthly **residuals** (their share of fees from the merchants they
signed). Every month the residuals must be right to the cent. Today agents email finance "why did I earn less?" and
finance checks spreadsheets by hand.

## Roles
| Part | Job |
|---|---|
| StarRocks (repo `starrocks-payments-poc`) | Back office: raw transactions -> monthly residual per agent (300 agents x 12 months) |
| This repo (Python) | Export, plant known mistakes + answer key, send month-end file by webhook, score the AI (evals) |
| Taskade Genesis app | Front office: dashboard, AI Residual Checker, Agent Support chat, approvals, agent sign-in with own rows only, App Kit |

## Order of work (senior order: safety and tests before features)
| # | Step | Done when |
|---|---|---|
| 0 ✅ | **Foundations**: repo layout, uv, ruff, pytest, pre-commit, secret scanning, CI, security rules | CI green on main, secret scan passes, `make check` runs everything |
| 1 ✅ | **Acceptance tests + eval harness first (TDD)**: write the tests that define "done" before any feature | Tests exist and fail for the right reason (nothing built yet) |
| 2 ✅ | **Data export** from StarRocks (read-only user) -> monthly residual CSV, with schema checks | Export tests pass; totals match StarRocks to the cent |
| 3 | **Plant known mistakes** + `answer_key.csv` (fixed seed, reproducible) | Planting tests pass; every planted row is in the key |
| 4 | **Build the Taskade app** with EVE: projects, dashboard, 3 agents, rules doc as knowledge | App runs in a "PayoutGuard (dev)" copy |
| 5 | **Security in Taskade**: App Users sign-in, record access, "Keep agents inside this app", consent, approvals | Agent A cannot see Agent B; unmatched login sees nothing; no email without approval |
| 6 | **Webhook pipeline**: month-end file -> Taskade webhook with Bearer token -> check runs -> admin summary | Wrong token rejected; right token triggers the check |
| 7 | **Evals**: read the AI's flags back, score vs answer key (precision, recall, reasons) | All planted mistakes caught, 0 false alarms (or gaps documented honestly) |
| 8 | **Ship**: publish App Kit, README for recruiters, architecture diagram, 60-90 sec video, FIELD_NOTES.md (3 product gaps) | Public links work from a logged-out browser |
| 9 | **Send**: LinkedIn DM to Taskade, LinkedIn Featured, lubobali.com | Sent |

## Acceptance tests (the definition of done)
1. Every planted mistake is flagged with the right reason; no clean row is flagged.
2. Dashboard totals equal StarRocks totals to the cent.
3. Agent A cannot see Agent B's rows; a login with no match sees nothing.
4. No correction or email goes out without an admin approval.
5. Webhook with a missing or wrong token is rejected.
6. No secrets, real people, card or bank numbers anywhere in the repo or the app.

## Security rules (apply to every step)
- Fictional data only. No card numbers, no bank numbers, no real people. Emails use example.com.
- Secrets (Taskade webhook token, API keys, StarRocks password) live in `.env` (gitignored). `.env.example` has names only.
- Secret scanning runs in pre-commit AND in CI (gitleaks). CI fails on any finding.
- StarRocks export uses a read-only connection to localhost. Never write to StarRocks from this repo.
- Least privilege in Taskade: agents only get the tools they need; outbound actions need approval.
- Public repo: author is name + GitHub no-reply email only.

## Links
- Job: https://www.taskade.com/jobs/ai-forward-deployed-engineer
- Method: Anthropic, The path to an AI-native SDLC: https://claude.com/resources/articles/the-path-to-an-ai-native-sdlc-where-and-how-to-start
- StarRocks back office: https://github.com/lubobali/starrocks-payments-poc

---

## Step 0 (detailed): Foundations
Goal: a clean, safe repo where every later step plugs in, and CI proves it on every push.

Files:
- `pyproject.toml` (uv): Python 3.12+, dev deps pytest, pytest-cov, ruff. Ruff lint + format, pytest config.
- `src/payoutguard/__init__.py` (package), `src/payoutguard/config.py` (reads settings from env, never prints secrets)
- `tests/test_config.py` (TDD: written first)
- `.env.example` (names only), `.gitignore` (+ .env, data/private/, *.local.csv)
- `.pre-commit-config.yaml`: ruff, ruff-format, gitleaks, end-of-file, trailing whitespace, no large files
- `.github/workflows/ci.yml`: lint, tests with coverage, gitleaks secret scan. Least-privilege `permissions: contents: read`.
- `.github/dependabot.yml`: weekly updates for pip and GitHub Actions
- `SECURITY.md`: fictional data, how secrets are handled, how to report
- `Makefile`: `make check` = lint + tests

Tests first (`tests/test_config.py`):
- settings load from env; missing optional values do not crash
- the webhook token is never shown in `repr()` or `str()` of the settings
- a token that looks like a placeholder ("changeme", empty) is reported as not set

Done when: `make check` passes locally and CI is green on main.

---

## Step 1 (detailed): Acceptance tests + eval harness first (TDD)
Goal: lock down what "done" means and how we score the AI, before any feature exists.

### What StarRocks really has (checked Dec 17, local container `pennyperfect-sr`)
- `pennyperfect.mv_residual_commission`: 65,000 rows (month x processor x merchant x agent), 300 agents.
  Money columns are integer **cents**: sales, refunds, chargebacks, merchant_fee, processor_cost, net, residual, commission.
- `pennyperfect.dim_agent`: agent_id, agent_name, agent_email, commission_split_bps, status.

### Data contract: one "residual statement" per agent per month (~300 x 12 = 3,600 rows)
`statement_id, agent_id, agent_name, agent_email, month, merchant_count, txn_count, sales_cents, net_cents,
residual_cents, split_bps, expected_commission_cents, paid_commission_cents`
- All money is integer cents, never float (no rounding drift). Shown as dollars only in the app.
- `expected_commission_cents` = what the contract says. `paid_commission_cents` = what was actually paid
  (equal unless a mistake was planted). The AI must find the rows where they differ and say why.

### Mistake types (reason codes used everywhere: planter, answer key, AI flags, scorer)
| code | what happened |
|---|---|
| `wrong_split` | paid with a different split % than the agent's contract |
| `missing_merchant` | one merchant left out of the agent's book that month |
| `duplicate_chargeback` | a chargeback was deducted twice |
| `unlisted_fee` | a flat fee not in the contract was deducted |
| `rounding` | off by 1-2 cents |
| `overpaid` | agent was paid more than the contract says |

### Files (tests written first, then code)
- `src/payoutguard/contract.py`: the column list, reason codes, and `validate_statements(rows)` (required columns,
  integer cents, unique statement_id, known reason codes).
- `src/payoutguard/evals.py`: `score(answer_key, flags)` -> recall, precision, reason accuracy, list of missed rows,
  list of false alarms. `passes(result, min_recall=1.0, max_false_alarms=0)`.
- `evals/score.py` (CLI): `uv run python evals/score.py answer_key.csv flags.csv` prints a report, exit 1 if it fails.
- `tests/test_contract.py`, `tests/test_evals.py`: unit tests with tiny hand-made examples (CI).
- `tests/acceptance/`: the 6 acceptance tests from the top of this plan, written now. Each one checks a real
  artifact (export file, answer key, flags exported from Taskade, access-test log). Until that artifact exists the
  test is **skipped with the step number that unlocks it**, so CI stays green and the list shows what is left.

### Scorer rules (decided now so nobody can move the goalposts later)
- Match on `statement_id`. A flag on a clean row = false alarm. A planted row with no flag = miss.
- Recall must be 100%, false alarms must be 0. Reason accuracy is reported (target 100%, a wrong reason is a finding
  for FIELD_NOTES, not a silent pass).
- Duplicate flags for the same row count once. Unknown reason codes are an error, not ignored.

Done when: unit tests pass, acceptance tests show as "skipped: needs step N", CI green.

---

## Step 2 (detailed): Export from StarRocks
Goal: turn the StarRocks back office into ~3,900 monthly residual statements that match StarRocks to the cent,
without changing anything in the StarRocks project.

### What the research found (local `pennyperfect-sr`, Dec 17)
- 13 months (2025-12 to 2026-12) x 5,000 merchants = 65,000 merchant-month rows, 300 agents, 3 processors.
  -> **300 x 13 = 3,900 statements.** 2026-12 is the "month being closed" in the demo; the other 12 are history.
- Commission is computed **per merchant row**, rounded half away from zero, then summed per agent:
  `commission = (residual * split_bps * 2 + 10000) DIV 20000`. So expected = SUM(per-merchant commission),
  **not** ROUND(SUM(residual) x split). Using the wrong rule makes honest rows look a few cents off (false alarms).
- Split cannot be derived from the money: commission / residual gave the wrong split for 46 of 3,900 agent-months.
- The finance user `finance_demo` (role `pp_finance`) can SELECT only 3 secure views (`pp_secure.sv_fin_*`), every
  read is audited. It can NOT see `dim_agent` (split %, email).
- The StarRocks project has a health check with an allow-list of user names and a privilege baseline.
  **Creating a new `payoutguard_ro` user would trip it.** So we create nothing there.
- Agent emails use `agents.pennyperfect.example` (reserved `.example` domain), not `example.com`.

### Decisions
1. **Money comes from `finance_demo` + `pp_secure.sv_fin_earnings`**: least privilege, audited, zero changes to StarRocks.
   The password lives only in our `.env` (Lubo copies it; Claude never reads it).
2. **Agent contracts (name, split_bps) are a separate roster**, like a real company where contracts live in HR/CRM,
   not the warehouse. One-time export by the DBA (`pp_dba`) to `data/agent_roster.csv`. In Taskade this becomes the
   "Agent Contracts" project the AI checks against.
3. **Two independent totals must agree**: StarRocks computes grand totals in SQL (`data/starrocks_totals.json`);
   Python sums the statements. Acceptance test 2 and a unit test compare them to the cent.
4. Contract change: allow reserved fictional domains (`example.com`, `*.example`). Real test logins for Step 5 are
   mapped outside the repo.
5. Code-level read-only guard: the exporter refuses any SQL that is not a single SELECT, even with a read-only user.

### Files
- `src/payoutguard/starrocks.py`: connect (pymysql, from Settings), `run_select(sql)` with the SELECT-only guard.
- `src/payoutguard/statements.py`: pure function `build_statements(lines, roster)` -> statement rows (contract columns).
  `expected = paid = SUM(per-merchant commission)`; merchant_count, txn_count, sales, net, residual summed.
- `export/export_statements.py` (`make export`): writes `data/statements.csv`, `data/starrocks_totals.json`,
  `data/statement_lines.csv` (65K merchant rows, gitignored, reproducible; Step 3 needs it for `missing_merchant`).
- `export/export_roster.py` (`make roster`, run once by the DBA): writes `data/agent_roster.csv`.

### Tests (first)
- Unit (CI): SELECT-only guard (rejects INSERT, GRANT, `;` second statement, comments hiding a write);
  `build_statements` on hand-made lines (sums, per-merchant rounding kept, negative residual, agent with 1 merchant,
  agent missing from roster = error); totals cross-check; output passes `validate_statements`.
- Integration (marked `starrocks`, skipped in CI, run with `make export`): real export has 3,900 statements,
  300 agents, 13 months, and Python totals == StarRocks totals to the cent.
- Acceptance tests 2 (StarRocks half) and "statements match contract" stop skipping.

- Before/after: run the StarRocks project's own health check (`uv run python -m health --no-write`) before and after
  the export; results must be identical (proof we changed nothing there).

Done when: unit + integration pass, the two totals match to the cent, nothing changed in StarRocks, CI green.
