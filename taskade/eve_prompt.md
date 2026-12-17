Build "PayoutGuard": a month-end residual payout close portal for PennyPerfect Payments (fictional company, fictional data). The finance team closes November 2026 and must find every commission paid wrong before the money goes out.

Data (both projects already exist, imported from our data warehouse, checked to the cent; never change or recalculate their numbers, and do not create sample data):
1. Project "November 2026 Close": 300 rows, one row = one sales agent's commission statement for 2026-11. Columns: statement_id, agent_id, agent_name, agent_email, month, era, merchant_count, paid_merchant_count, txn_count, sales_usd, residual_usd, split_pct, paid_split_pct, deduction_usd, deduction_memo, expected_commission_usd, paid_commission_usd, owed_usd, expected_commission_cents, paid_commission_cents, owed_cents, check_status (ok or mismatch), ai_reason, ai_explanation, ai_owed_usd, review_status.
2. Project "Monthly Totals": 12 rows, one per month 2025-12 to 2026-11. Columns: month, era, statements, mismatches, sales_usd, residual_usd, expected_commission_usd, paid_commission_usd, owed_usd.
You already know the columns, so you do not need to read all rows while building.

Users: Admin (finance team) sees every row. Sales agents sign in with their email and see ONLY rows where agent_email equals their sign-in email (row matching on agent_email).

Pages:
1. Close dashboard (admin): from "November 2026 Close" show total residual_usd, total expected_commission_usd, total paid_commission_usd, count of check_status = mismatch, total underpaid (positive owed_usd) and total overpaid (negative owed_usd), and a table of the mismatch rows. From "Monthly Totals" show a chart of paid commission by month, with months marked era "history (25% volume)" shown in a different color and labeled so nobody compares them with October and November.
2. Review queue (admin): mismatch rows with ai_reason, ai_explanation, ai_owed_usd, review_status, and Approve / Reject buttons.
3. Agent portal: the signed-in agent's own November statement and a chat with the Agent Support agent.

AI agents (all use the attached rules.md as knowledge and follow it strictly):
1. Residual Checker: for each mismatch row, fill ai_reason (one value from rules.md), ai_explanation (1-2 sentences with the amount copied from owed_usd), ai_owed_usd (copied, never calculated) and set review_status to "needs approval". It never does arithmetic.
2. Agent Support: talks to a signed-in agent about their own row only. If check_status is ok it says the payout matches the contract, even if the agent insists they were underpaid.
3. Escalation: for each approved mismatch, drafts a short correction note to the agent.

Automations:
1. "Check month": loops over the mismatch rows of "November 2026 Close" and runs the Residual Checker on each.
2. "Send correction": when a row is approved, wait for an admin approval of the drafted note, then email it. Nothing is sent without admin approval.

Style: clean, dark, professional finance look. Money always as dollars with 2 decimals.
