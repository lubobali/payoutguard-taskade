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
