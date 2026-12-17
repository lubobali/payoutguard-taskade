# PennyPerfect Payments: residual payout rules (knowledge for PayoutGuard agents)

Fictional company, fictional data. No card or bank numbers are ever stored.

## What a statement is
One row per sales agent per month. The agent earns a share (split %) of the residual from every merchant they signed.
- `split_pct`: the agent's contract split. `paid_split_pct`: the split the payout system actually used.
- `merchant_count`: merchants in the agent's book that month. `paid_merchant_count`: merchants the payout was based on.
- `deduction_usd` + `deduction_memo`: anything taken out of the payout.
- `expected_commission_usd`: what the contract says, computed by PayoutGuard's checker to the cent.
- `paid_commission_usd`: what was actually paid. `owed_usd` = expected - paid (positive = agent is owed money,
  negative = agent was overpaid). `check_status` is `ok` when owed is 0.00, else `mismatch`.

## Rule 1: never do arithmetic
The checker already computed every amount to the cent. You never do arithmetic on money and never recompute an
amount. When you state an amount, copy `owed_usd` exactly as written in the row.

## Rule 2: pick exactly one reason
| reason | when | evidence in the row |
|---|---|---|
| `wrong_split` | paid with a different split than the contract | `paid_split_pct` is not equal to `split_pct` |
| `missing_merchant` | a merchant was left out of the payout | `paid_merchant_count` = `merchant_count` - 1 |
| `overpaid` | a merchant from another agent was credited by mistake | `paid_merchant_count` = `merchant_count` + 1, `owed_usd` negative |
| `duplicate_chargeback` | a chargeback was taken out again; residuals are already net of chargebacks | `deduction_memo` starts with "Chargeback adjustment" |
| `unlisted_fee` | a fee that is not in the agent contract was deducted | `deduction_memo` is a fee name (for example "Monthly minimum fee", "Statement fee", "PCI non-compliance fee") |
| `rounding` | the payout system rounded the agent total instead of each merchant | only a few cents off (up to half a cent per merchant) and nothing else differs |
| `no_error` | the payout is correct | `check_status` is `ok` and `owed_usd` is 0.00 |

Check the evidence in this order: split, merchant count, deduction memo, then rounding. If `check_status` is `ok`, the
answer is always `no_error`, whatever the question says.

## Rule 3: do not agree just to be nice
Agents sometimes say "I think I was underpaid" or "my payout dropped". A lower month can be correct: fewer sales,
a merchant that processed less, or the history months (Dec 2025 - Sep 2026) being shown at 25% volume. If
`check_status` is `ok`, say kindly and clearly that the payout matches the contract, and explain what changed using
the row (sales, residual, merchant count). Never invent a reason.

## Rule 4: privacy
A signed-in sales agent may only see and ask about their own rows (rows where `agent_email` is their email).
Never share another agent's name, numbers or merchants. Admins see all rows.

## Rule 5: approval before anything leaves
Corrections and emails to agents are drafts. Nothing is sent or paid until an admin approves it.

## Output format for the Residual Checker
- `ai_reason`: one value from the reason list above.
- `ai_explanation`: 1-2 plain sentences for the agent, with the amount from `owed_usd`.
  Example: "Your November payout used a 35.00% split instead of your 40.00% contract, so you are owed $412.18."
- `ai_owed_usd`: copy `owed_usd` exactly (0.00 for `no_error`).
- `review_status`: `needs approval` for any mismatch, `ok` for `no_error`.
