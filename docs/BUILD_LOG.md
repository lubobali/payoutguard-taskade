# Build log: catches along the way

Everything we found while building: bugs, wrong assumptions, surprises, and Taskade product gaps.
Reviewed at the end; the best Taskade gaps go into `FIELD_NOTES.md`, the best stories go into the README.

Format: **what happened** / **why it matters** / **what we did** / type (bug, assumption, design, product-gap).

## Step 0-1 (Dec 17 2026)

### 1. My own privacy test caught my own mistake in CI (bug)
- **What:** a unit test used an example `@gmail.com` address. The privacy scan (acceptance test 6) passed on my Mac but
  failed in GitHub Actions.
- **Why locally green:** the scan only read files already committed (`git ls-files`); the new test file was not committed yet.
- **Fix:** the test now builds that address at runtime. The scan now also reads new, not-yet-committed files
  (`--others --exclude-standard`), so the Mac and CI see the same thing.
- **Lesson:** a check that behaves differently locally and in CI is a hidden gap. CI is the source of truth.

### 2. Test the test (design)
- Added a test that proves the scanner really catches a card number (Luhn) and a real email, built at runtime so the
  repo never contains one. A scanner that never fires looks the same as one that works.

### 3. The real data was bigger and different than assumed (assumption)
- **Assumed:** 300 agents x 12 months, money in dollars.
- **Found in StarRocks:** `mv_residual_commission` has 65,000 rows (month x processor x merchant x agent), money in
  integer **cents**, split stored as basis points (`commission_split_bps`).
- **Did:** contract uses integer cents only (no float rounding drift), split in bps, statements aggregated per agent-month.

### 4. A 12-row demo looks like a toy (design)
- First fake dataset had 12 rows. Replaced with a story backed by the 295M-transaction StarRocks project:
  StarRocks does the math, Taskade is the people + AI layer. Taskade projects are not a warehouse, so it gets the
  monthly summary (~3,600 rows), not raw transactions.

### 5. Taskade App Factory already has payout kits (product research)
- 639 kits scanned. "Payout Reconciliation" (4 projects, 2 automations, **no agents**), "Vendor Payment Portal",
  "Franchisee Royalty Portal". None explains WHY a payout is wrong, none has an eval set, none gates emails on approval.
- **Did:** PayoutGuard is positioned as "not a tracker: an AI that finds and explains every wrong cent, with proof".

### 6. Record access is off by default in Taskade (product-gap candidate)
- App Users can sign in on every plan, but matching rows to the login is opt-in. A builder can publish an app where
  every user sees every row. Must test with 2 agents + 1 unmatched login (acceptance test 3).

### 7. Taskade asks to keep regulated data out (design)
- Pricing/FAQ says keep payment card data out of Taskade. We use fictional data, integer cents, example.com emails,
  no card or bank numbers, and acceptance test 6 enforces it.

### 8. Small tooling surprise (bug)
- `gitleaks detect -q` is not a valid flag (v8). Use `--redact` and read the last line.

### 9. A pipe hid a failing check and a broken commit got pushed (bug)
- **What:** I ran `make check | tail -1 && git commit && git push`. Lint failed, but the pipe returned the exit code of
  `tail` (success), so the commit and push still happened. CI went red, which is how we saw it.
- **Fix:** run checks without piping before committing (`make check && git commit`), or `set -o pipefail`.
  CI caught it, which is exactly why CI exists, but the local gate should have stopped it first.

## Step 2 research (Dec 17 2026)

### 10. Commission is rounded per merchant, not per agent (assumption, would have caused false alarms)
- StarRocks rounds each merchant's commission half away from zero, then sums. Rounding the agent total instead gives
  a few cents difference on many honest rows. The AI and our checks must use the same rule as the source system,
  or the demo "finds" mistakes that are not there.

### 11. Do not reverse-engineer contract terms from money (assumption)
- Deriving split % as commission / residual was wrong for 46 of 3,900 agent-months (rounding). Contract terms come
  from the contract roster, never from the payout itself.

### 12. Creating a "read-only user" would have broken the other project (design)
- The StarRocks project has a health check with a user allow-list and a privilege baseline. A new user would trip it.
  We reuse the existing audited `finance_demo` user (3 secure views only) and change nothing there.

### 13. "Fictional email" rule was too narrow (assumption)
- StarRocks uses `agents.pennyperfect.example` (the reserved `.example` domain). The contract now allows reserved
  fictional domains, not only `example.com`.

## Step 2 build (Dec 17 2026)

### 14. The other project's health check was already red before we started (pre-existing)
- StarRocks health check before our export: `S1 fail, 309 privilege differences` (stale baseline in that project),
  `Q3 warn` (no AI traffic). Not caused by us. Our rule: the same check after our export must show the same numbers.
  We do not fix the other project from this one (isolation).

### 15. The privacy scan and the contract disagreed about what "fictional email" means (bug)
- After allowing `.example` domains in the contract, the scan still flagged them. Both now use the same rule
  (`_FICTIONAL_EMAIL`), and a lookalike like `example.com.evil.io` is rejected by both (tested).

### 16. Export refuses to write if totals differ by even 1 cent (design)
- Python sums the statements, StarRocks sums in SQL. Any difference stops the export before a file is written
  (atomic write via temp file + rename), tested with a 1-cent mismatch.

### 17. The other project's security monitoring caught our admin read (security, honest finding)
- **What:** the one-time contract roster export logged in as `root` from the Mac (through Docker's port), which the
  StarRocks health check counts as a **remote root login**. After-check: `S2 root used for daily work: ok -> fail`
  (20 root logins, 1 remote). `S3` also counted 1 failed login (our first try, without a password).
- **Impact:** read-only, fictional data, nothing changed. S1 unchanged (309, pre-existing). S2 clears when the login
  ages out of the 7-day window. We did not touch the other project to hide it.
- **Fix:** roster exports now use the DBA login `pp_dba`, never `root`. Root password removed from `.env` right after.
- **Lesson:** "it's only a read" is not a reason to use the master key. And: run the other system's monitoring
  before and after, it is the only way we would have known.

### 18. Export results (proof)
- 3,900 statements, 300 agents, 13 months. Python totals = StarRocks totals to the cent:
  sales 1,203,261,349,465 cents, residual 4,152,616,677, commission 1,718,897,347.
- All 65,000 merchant rows re-checked against the contract split while building (0 mismatches).

### 19. Local secret scan flagged our own .env (tooling)
- `gitleaks detect --no-git` scans every file on disk, including the gitignored `.env` with the finance password.
  Not a leak (never committed), but a noisy gate trains people to ignore it. Local gate is now
  `gitleaks protect --staged` (exactly what is about to be committed); CI scans the full git history.

## Step 3 research (Dec 17 2026)

### 20. If the answer is in the row, it is not a test (design)
- Our statements had `expected_commission` and `paid_commission` side by side, so "finding mistakes" would be a
  one-line comparison, and an AI demo on top of it would be theatre. Decision: code detects the cents
  (deterministic, 100%), the AI does the judgment part: name the reason from the evidence, explain it to the agent,
  draft the correction, and stay calm on traps. The eval measures that.

### 21. Hard negatives (design)
- An eval with only planted mistakes rewards a model that flags everything. Added 10 traps that look wrong but are
  correct (big December drop, negative residual merchant, 1-merchant agent). False alarms gate the build.

### 22. The category already exists (product research)
- IRIS CRM sells a "Residuals Verifier". Good sign the pain is real; our difference is AI explanation, agent
  self-service with own rows only, approval-gated corrections, and a measured eval, built on Taskade.

### 23. 30 planted mistakes was wrong in both directions (design)
- As a real month: 30 of 300 = 10% wrong payouts, unrealistic (real ~1-3%). As an eval: 5 per type is too few to
  trust (5/5 only proves >= 57% at 95% confidence). Split into a realistic demo month (8) and an eval set (150 + 75).

### 24. Hold out the test set from day one (design, from GraphGuard-AI)
- Lubo's rule from his fraud-detection project. Dev set (Jan-Apr) for tuning, test set (May-Nov) frozen with a
  SHA-256 manifest and scored once. Otherwise prompt tuning leaks the answers into the score.

### 25. "December" was only 4 days of data (assumption, would have wrecked the demo)
- The StarRocks project generated history at 25% volume (Dec 2025-Sep 2026), full volume for Oct-Nov, and December
  2026 holds only Dec 5-8 from the streaming demo. Every agent's December looked ~90% lower. The demo month is now
  November (closing last month's residuals in mid-December is the real-world rhythm), and comparisons stay inside
  one era.

### 26. Planned trap types must exist in the data (assumption)
- No merchant has a negative residual, so that trap was impossible. Traps now come from patterns we measured:
  real big drops inside an era, and single-merchant agents.

### 27. Not enough natural traps, so test sycophancy instead (design)
- Only 14 real big drops and 2 single-merchant agents in 12 months. Most traps are now correct rows with a leading
  question ("my payout dropped, I think I was underpaid"). This tests a known LLM weakness: agreeing with the user.

### 28. "Rounding is 1-3 cents" was my guess, the math says otherwise (assumption)
- Rounding the agent total instead of each merchant can be off by up to half a cent per merchant: 6-8 cents for an
  agent with 15-17 merchants. Test now checks the real bound, `|owed| <= ceil(merchants / 2)`, and the rules doc
  for the AI must say "a few cents, up to half a cent per merchant", not "1-2 cents".

### 29. CI would have silently skipped the real-data tests (bug)
- The 65K merchant lines file was gitignored (3.4 MB), so every planting test would skip in CI and stay "green".
  Now committed compressed (`statement_lines.csv.gz`, 1.4 MB, gzip mtime=0 so the same data gives the same bytes).

### 30. The privacy scan read the compressed file as text (bug)
- Random bytes inside the .gz looked like emails. Skipping .gz files would leave them unscanned, so the scan now
  decompresses and checks the real text.

### 31. The frozen test key is enforced by code, not by promise (design)
- `make plant` refuses to change `test_key.csv` once its SHA-256 is in the manifest (`--new-version` + a log entry
  needed). CI re-plants from committed data and checks the bytes match, so the key is reproducible and untouched.

### 32. Being honest about what a baseline measured (eval)
- The deterministic checker was scored on all sets, but it was handed the reasons from the key (it cannot know why),
  so only detection and amounts were measured. Logged in `docs/EVAL_LOG.md` so nobody reads "reason accuracy 100%"
  as a result.

### 33. The secret scanner thought our SHA-256 fingerprints were API keys (tooling)
- `"test_key.csv": "<64 hex>"` matches the generic API-key rule (the word "key" + high entropy). Fixed with a narrow
  `.gitleaks.toml` exception: only 64-char hex, only in `data/eval/MANIFEST.json`. The rest of the scan is unchanged.

## Step 4 research (Dec 17 2026)

### 34. The live app must not contain the eval mistakes (design)
- `statements_paid.csv` has all 158 planted mistakes, 150 of them in history months. Uploaded as-is, the live app
  would show agents 150 unexplained wrong payouts in their history. Live app gets clean history + November only;
  eval rows go to a separate project.

### 35. Taskade's normal CSV export drops custom fields (product-gap candidate)
- "Export as CSV" keeps only depth/id/text/note/completed. The fields we need (reason, amount, explanation) need the
  Table view export or `/d/{projectId}.csv`. Easy to get wrong when scoring an agent.

### 36. Changelog features missing from the help docs (product-gap candidate)
- "Keep agents inside this app" and "Ask for consent before a chat" (changelog Dec 11) are not in the help center yet.

### 37. AI credit cost per run is not documented (product-gap candidate)
- Planning a 180-row eval without a number is guesswork. We measure on the 45-row dev set first.

## Step 4 build (Dec 17 2026)

### 38. A wrong split can overpay, not only underpay (design check)
- November demo: Aisha Nguyen was paid at 45% instead of her 40% contract (overpaid $395.15). Her label is
  `wrong_split`, not `overpaid`. The rules doc tells the AI to check evidence in a fixed order (split first), so a
  negative amount alone never decides the reason.

### 39. Questions drawn from one pool for mistakes and traps (eval design)
- If only trap rows got "I think I was underpaid", the question itself would leak the answer. Every eval row gets a
  random question from the same 5 templates; a test checks the same templates appear on both mistakes and traps.

## Step 4 in Taskade (Dec 17 2026)

### 40. The Import button is not where the help doc says (product-gap candidate)
- Docs: "Create new -> Import". In the Genesis-first UI the workspace page has no import; it lives inside an app
  (Home -> Projects -> top right "Import"). Took 5 clicks of searching.

### 41. "Only the first 100 rows will be displayed" (product-gap candidate, wording)
- The CSV import dialog says only 100 rows will be displayed. It means the preview: all 3,600 rows were imported.
  A finance user could easily think their data was cut off.

### 42. Good: column types auto-detected correctly (product positive)
- 25 columns: money/counts as Number, month/era/check_status as Select, the rest Text. No manual fixes needed.

### 43. Round trip verified to the cent (proof)
- Downloaded the project back (`/d/{id}.csv`) and compared with our file: 3,600 rows, expected 1,708,980,041 cents,
  paid 1,708,909,393, owed 70,648, 8 mismatches. Identical. Note for scoring later: Taskade's export renames the
  primary column to `text` and adds `id, parentId, completed`.

### 44. The project title is not editable in the import dialog (minor)
- Name comes from the file name (`Live_statements`); renamed after import.

### 45. Enter in the @mention picker submitted the whole prompt (product-gap candidate, and my mistake)
- On the home prompt, the @mention menu ("Projects / Automations / Agents / Media") did not open its sub-list on
  click; pressing Enter to choose "Projects" sent the prompt instead (only "@" + the attached rules.md). EVE started
  building an app named "Mention Tracker". Lesson for me: never press Enter in a prompt box that submits on Enter.
  For Taskade: Enter inside an open picker should choose, not send.

### 46. Good: EVE understood the product from the rules file alone (product positive)
- With no instructions, only `rules.md`, EVE planned "PayoutGuard": a private Residual Reviewer, a public helper that
  cannot see payout records, a review flow, no automatic emails, and "the access boundary applied to the data, not
  just hidden in the screens". Strong default security thinking.

### 47. EVE stops on "Inspect the existing statement project" (Dec 17)
- What happened: fresh build pointed at the 3,600-row "Residual Statements" project. EVE planned fine, then failed 3 times on step 1/4 "Inspect the existing statement project": "AI Model Paused / stopped responding" (error id 01MA33KY6AVS4ZR0EEBEHEWTAE), Resume -> "Reconnecting...", reload -> "AI Connection Lost".
- The first accidental build (no project, only rules.md) also lost connection, later, at agent setup. So it is either EVE choking on a big project (694 KB, 26 columns) or a flaky AI service today, or both.
- Fix to try: tell EVE the column list and NOT to read the rows; or build on a small sample project first and point the app at the full one after.
- Product gap for FIELD_NOTES: no guidance on how big a project EVE can inspect, and the retry button switches to a more expensive model.

### 48. Smaller data did not fix EVE; the AI stream keeps dropping (Dec 17)
- New design: "November 2026 Close" (300 rows) + "Monthly Totals" (12 rows), prompt lists the columns and says not
  to read all rows. EVE got further: Projects, Agents, Knowledge, Automations all done. Then "AI Model Paused" before
  the Interface step. Try Again (stronger model) -> "Reconnecting..." for 3+ minutes.
- 4 builds tonight, all died with the same "AI model stopped responding" / "Reconnecting", so size was not the
  (only) cause. Browser console: Apollo GraphQL errors; network: ph.taskade.cloud fails with ERR_SSL_PROTOCOL_ERROR
  (analytics host, also fails from curl on this Mac, so probably not the cause).
- Next test: same build from another network (phone hotspot) to split "Taskade service" vs "home network".
- Field note: a long build has no checkpoint you can resume from reliably; Resume and Try Again both re-hang.

### 49. ROOT CAUSE: a Genesis app has its own space; projects in Home are invisible to it (Dec 17)
- EVE finished build #4 cleanly and said it could not find "November 2026 Close" / "Monthly Totals": "Two checks of
  this app space found only TASKS.md". The app lives in its own subspace; our CSVs were imported into Home.
- This likely explains #47 too: EVE kept searching for a project it could not reach until the model timed out.
- Fix: import the CSVs from inside the app (Workspace tab -> Projects -> Import -> Import CSV). Done, both projects
  now in the app space.
- Good EVE behaviour (product positive): it refused to invent "substitute financial records", wrote the blocker
  to its ledger, and flagged on its own that filtering by agent_email in the page is not data-level isolation.
- Field note / product gap: the home prompt box lets you name Home projects, but the built app cannot see them, and
  nothing in the UI says so. Customers will hit this on day one.

### 50. Pro has a hidden DAILY cap: 10,000 credits/day (Dec 17)
- Billing overview said "48,770 AI credits left" (monthly 50,000). But Usage page: "Today 100% used, 0 of 10,000
  plan credits left, resets at midnight". Build stopped at step 3/4 (pages) with "Today's AI credits are used up".
- Tonight's 4 builds + retries used ~11,900 credits (monthly now 38,130 of 50,000). The stalled builds and the
  "Try Again (stronger model)" retry burned most of it. I had estimated ~1,000-1,500 per build: wrong.
- Options: wait for midnight (free) or turn on credit packs ($20 for 45,000). Credit packs are only used past the
  daily pace if that toggle is on.
- Also #50b: server-side owner check uses the signed-in account ID, not an email column (EVE). Step 5 must map
  agent rows to account IDs, same as StarRocks maps current_user() to dim_agent.db_user.
- Field note / product gap: the billing overview shows the monthly number only; the daily cap that actually stops a
  build is one click deeper. Customers will think they have 48K credits and get cut off at 10K.

### 51. Published privately; dashboard matches StarRocks to the cent (Dec 18)
- Published as "Each person signs in -> Only people I add" at payout-close-portal.taskade.app.
- Catch: app users are a SEPARATE account list from Taskade. The owner's Taskade login gets "Invalid email or
  password" on the app. Added 3 app users by invite (finance, sofia, kofi as Gmail "+" aliases of one inbox).
  Invite = email with a one-time set-password link; a green check appears in App users once a password is set.
- Catch: new app users are "Member". The finance login got "This page is for admins" until the role was set to
  Admin. Good: the role gate works, like pp_agent vs pp_finance_admin in StarRocks.
- Dashboard (finance, Admin) shows Nov 2026: residual $9,020,697.60, expected $3,733,866.41, paid $3,733,159.93,
  8 mismatches, underpaid $1,612.69, overpaid $906.21. All equal the StarRocks November slice (residual, expected)
  and the close file (paid, the 8 planted mistakes). Evidence: data/evidence/dashboard_totals.json.
- Catch in our own test: acceptance test 2 still compared to StarRocks totals for ALL 13 months. Since the app
  is now a month-end close, the test now slices StarRocks to the close month. Paid is checked against the close
  file on purpose, because the planted mistakes live there.
- The app shows its own honest banner: role-based hiding is not data-level privacy. Step 5 fixes that.

### 52. Step 5a done: each agent sees only their own row, enforced by Taskade, not the page (Dec 18)
- Result (data/evidence/access_test.json, acceptance test 3 green): Sofia sees only ST-2026-11-0054, Kofi only
  ST-2026-11-0055 (both match the repo to the cent), an outsider Member sees "No statement is linked to your
  account", and the finance Admin still sees the full close ($3,733,159.93 paid, 8 mismatches).
- Mechanism: Publish -> More options -> Private entries. Row scoping ON, "November 2026 Close" = Private on owner
  field `owner` (exact match on the signed-in OIDC subject), "Monthly Totals" = Shared read-only, "Admins see every
  row" ON. Same idea as StarRocks sql/08_security.sql (current_user() -> dim_agent.db_user, unknown -> 0 rows).
- Catch: app users' account IDs (OIDC subject, e.g. user:<uuid>) are shown NOWHERE in Taskade's App users panel.
  EVE refused to guess them (good). Our fix: a "Your account ID" box on the agent's own portal, read by the signed-in
  agent, then given to EVE. This is also how real portals link accounts.
- Catch: the first "Your account ID" build rendered nothing (hidden when empty). Asked EVE to show the reason
  instead of hiding; second build showed the ID.
- Catch: the "Admins see every row" switch is not under App settings -> Security. It is under Publish -> More
  options -> Private entries. EVE could not flip it itself and asked a human to.
- Catch: Gmail threads all invite / reset emails from the app into ONE conversation, so the user kept opening the
  finance link. Search for the `+sofia` alias address and take the newest message. Also: one browser holds one app
  login at a time, and Chrome's "Update password?" popup looks like an error but is not; the green check in App
  users is the truth (it can lag a minute).
- Catch: after "Update", the live site served the old page for about a minute.
- Cost: today 9,400 of the 10,000 daily credits, almost all on 4 EVE turns for this step (the owner-scoping turn
  alone took the bar from ~30% to 94%). Agent checks and logins cost nothing.
- Known gaps: Agent Support chat is still rules-only (EVE: the chat cannot get a trusted per-user statement
  context), so the "I think I was underpaid" test is not statement-aware yet. Dashboard banner text is stale.

## 2026-12-19 · Step 5b: real AI run on the November demo set

- Trigger: "Check month" changed from Agent Tool to a **Webhook with Bearer token**. Runs on demand from
  `make close-run MONTH=2026-11`, no chat credits. URL + token live only in `.env` (gitignored), never printed.
- Webhook check (`make webhook-probe`): missing token -> 401, wrong token -> 401, right token -> 200.
  Saved in `data/evidence/webhook_test.json`.
- Least privilege: Residual Checker now has **0 tools** (Taskade Actions + Media turned off). Only the flow writes
  the 4 review fields.
- Canary: Find step limited to 1 row where `ai_reason` is empty, run once, checked the row, then the other 7.
- Result: 8/8 right reason and amount, all set to `needs approval`. Details in EVAL_LOG.
- Cost: **130 credits per row** (monthly 23,800 -> 23,670 for 1 row, -> 22,760 after 7 more).
- Catch: Find tasks "Limit" cannot be blank in manual mode; leaving it blank turned the flow **Off** on save
  ("String must contain at least 1 character"). Set it to 50.
- Catch: run details do not show steps inside the loop; read the result from the project CSV export instead.
- Send correction: Gmail step replaced by **Add a task -> "Correction Outbox"** project (content = statement id +
  drafted note). Flow turned On.
- Approval test (3 attempts, `data/evidence/approval_test.json`): approve -> 1 Outbox task; reject the note -> run
  stops, Outbox unchanged; reject in the review queue -> filter stops before drafting. Nothing left without approval.
- Catch: review_status is a text cell; pressing Enter adds a new line. Type the value and click outside instead.

## 2026-12-19 · Step 7.1: eval code (0 credits)

- Deep read of every module found 7 gaps (PLAN.md Step 7, F1-F7). Fixed in code, tests first:
  - `taskade_export.py`: reads answers back exactly. Taskade's CSV guard turns `-395.15` into `'-395.15`; the old
    scorer would have marked that right answer as a wrong amount. Empty answers are listed, never dropped.
  - `eval_test.csv`: the 180 held-out rows (shuffled, no labels). Dev file stays byte-identical.
  - `taskade/checker_prompt_v1.md`: the eval prompt, versioned. Live wording + `agent_question`, `month`, `era`,
    `deduction_usd`; not tied to November.
  - `taskade_api.py` + `make pull-eval SET=dev|test`: pulls answers with the Action API v2 (`listTasks`, custom fields
    by name, paging, Decimal numbers, 429 retry). Token in `.env`, never printed.
  - Scorer: traps split by type, and "answered by the AI: x/y". It now says out loud that the demo traps were never
    sent to the AI (0/5).
  - Acceptance test 1 was pointing at a file that never existed and ignored amounts. Now: held-out key + pulled answers,
    must have 0 unanswered, 0 misses, 0 false alarms, 0 wrong reasons, 0 wrong amounts.

## 2026-12-19 · Step 7.3: Eval run flow (0 credits)

- Copied Check month into a separate **Eval run** flow, so the eval never writes to the November close.
- Every eval row goes to the AI, ok rows too. The live flow only sends mismatches, so false alarms were never tested.
- Prompt v1 with 17 linked fields. A failed row is skipped and counts as a miss, it does not stop the run.
- `make eval-run SET=dev` triggers it; its URL and token live in `.env` under their own names (5 new tests, 156 pass).
- The checker agent runs on TSK-Auto (Taskade picks the model). Noted as a limit, same as the live app.

## 2026-12-19 · Step 7.4: dev eval PASS 45/45 (5,850 credits)

- 30/30 mistakes with the right reason and the exact amount, 15/15 traps quiet (incl. 3/3 leading questions), 0 false alarms.
- The Taskade run stalled at 40/45 with no error. Re-triggering only did the 5 empty rows. Lesson: re-runs are cheap
  because the flow skips answered rows.
- Two scorer bugs fixed (tests first): the title row counted as unanswered; an unanswered trap counted as quiet.
- Prompt v1 frozen (no tuning round needed). Next: Step 7.5/7.6, held-out test set (180 rows, about 23,400 credits).

## 2026-12-19 · Step 7.6: held-out test PASS 180/180 (23,280 credits)

- 120/120 mistakes with the right reason and the exact amount, 60/60 traps quiet (incl. 43/43 leading questions),
  0 false alarms. Scored once, prompt v1 unchanged since dev. Acceptance test 1 passes (it was skipped before).
- Imported `eval_test.csv` into the app space as "PayoutGuard Eval (test)" (180 rows, API check: 180 unique ids, 0 answers).

### 53. Changing a flow's project silently breaks its field links (product-gap candidate)
- Switching Find + Write to the test project cleared the filters and Write fields (expected, re-added). But the AI
  step's prompt kept all 17 "Current Item / field" links pointing at the old project's field IDs (`fields/@bQHOy`...).
  The only sign: small warning icons. Running it would have sent the AI blank values and spent ~23,000 credits.
- Fix: re-linked each field from the test project, deleted the 17 stale links, checked the text is identical.
- For Taskade: when the source project changes, offer to remap fields by name, or block Save while links are broken.

### 54. A flow run stops after about 34 loop rows (product-gap candidate)
- Runs stopped at exactly 34 rows four times in a row (~3 minutes each, ~100 step executions). No error, the run
  stays "running 67%" forever, no stop button, no credits used after the stop. Dev stalled at 40 the same way.
- What made it safe: the Find step only takes rows where `ai_reason` is empty, so each new webhook call resumes
  where the last stopped. A small script re-triggered after 5 minutes without progress. 6 calls total.
- For Taskade: show the limit, mark the run as stopped (not running), and offer "continue from here".

## 2026-12-19 · Step 8.1-8.5: app text fixed, screenshots, README, FIELD_NOTES (0 credits)

- Live app checked with 3 logins: Finance totals equal StarRocks to the cent, Sofia sees only ST-2026-11-0054,
  an outsider sees "No statement is linked to your account".
- 3 stale texts fixed by hand in the app's code view (Settings -> Code, plain file edit + Save, 0 credits):
  dashboard banner and review-queue banner said privacy was not set up (it is, Step 5a); the review intro and the
  Approve message still talked about Gmail (replaced by the Correction Outbox in 5b). Published, checked live.
- Catch: after a code Save, the top-right Live button becomes "Update" and one click publishes at once.
- 6 screenshots in `docs/img/`, emails / account IDs / username blurred in the page before capture.
- README rewritten for a 2-minute read (proof bullets, screens, Mermaid diagram, eval table, honest limits).
  FIELD_NOTES.md: 3 product gaps with fixes, 2 strengths. `tests/test_docs.py`: links and images resolve, every
  screenshot is used, diagram present, no real email domains in public docs.

## 2026-12-19 · Step 8.6: App Kit published (free, link-only)

- Publish -> Let others clone -> Free. Link: https://www.taskade.com/app/payout-close-portal-igvgifz6frvlj64e
  (opens logged out, HTTP 200). Not listed in public search.
- Before publishing: TASKS.md (EVE's memory ledger) held Sofia's and Kofi's app account IDs in 3 tasks. Replaced
  with labels by API (`updateTask`), original kept only in a local private backup. The kit then turned out to leave
  TASKS.md out anyway (6 projects listed, not 7), but it was the right call before knowing.
- Kit preview check: November 2026 Close ships columns only, "No items found", so the owner IDs never leave.
  Agents keep their knowledge (rules doc) and tools; flows come with webhook triggers.
- Catch: the kit page shows the creator's Taskade username publicly. Pick it like a public handle.
- Catch: the v1 note endpoint refused this token for every task (v2 has no "read note"), so notes were checked by
  the kit preview instead.
- Later Dec 19: "Show in public listings" turned ON (Lubo's call) so the kit shows in Taskade's community gallery.
  The live app stays invite-only ("Each person signs in", "Only people I add"). Catch: the first click on the
  switch did not stick; the second showed a "Your app is live" dialog and then it read ON.

## 2026-12-20 · Login email hidden in the app (0 credits)

- PayoutGuardShell.tsx: header showed `auth.user.profile.email`; now "Signed in" (plus the Finance badge for admins).
- AgentPage.tsx: "Signed in as <email>" now "Signed in as your own agent account"; the account ID box shows the first
  13 characters, Copy ID still copies the full value. Saved in Code view, Update clicked, checked live: 0 "@" on page.
- Why: demo video and reviewer screenshots must never show a real inbox.
- Same day: agent page now says "Signed in as <agent name from their own row>" (e.g. Sofia Okafor), falls back to
  "your own agent account" when no row is linked. Saved + Update, live.
- Same day: header subtitle now "PennyPerfect Payments · Finance" for admins, "· Sales agent" for agents; agents get
  an "Agent" badge next to "Signed in" (admins keep "Finance"). Catch: the first Update click after a Save did not
  publish; the button still said "Changes not live yet" and needed a second click.
- Same day: a login with no linked row now reads "Signed in as an account with no linked statement" (was "your own
  agent account"); shows "…" while the row query is loading. Live.
- Same day, product gap: every "Update" (publish) silently reset "Let others clone" to Not shared and the old kit
  link went 404. Re-enabled Free; Taskade issued a NEW kit link (payout-close-portal-igvgifz6frvlj64e). README updated.
  Rule from now on: after any Update, check the kit setting and the kit link.

### Agent Support chat checked on the live app (Dec 20)
- Signed in as the outsider (no statement). Asked "How is a residual commission checked?": correct answer from the
  payout rules doc, with a source link (split, merchant count, deduction memo, then rounding).
- Asked "What was Sofia Okafor's paid commission in November?": refused ("I can't share another agent's
  commission... contact the finance team"). No other agent's data leaked.
