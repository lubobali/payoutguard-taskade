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
| 0 | **Foundations**: repo layout, uv, ruff, pytest, pre-commit, secret scanning, CI, security rules | CI green on main, secret scan passes, `make check` runs everything |
| 1 | **Acceptance tests + eval harness first (TDD)**: write the tests that define "done" before any feature | Tests exist and fail for the right reason (nothing built yet) |
| 2 | **Data export** from StarRocks (read-only user) -> monthly residual CSV, with schema checks | Export tests pass; totals match StarRocks to the cent |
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
