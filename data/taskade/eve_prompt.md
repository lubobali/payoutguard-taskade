Build "PayoutGuard": an AI residual payout portal for PennyPerfect Payments (fictional company, fictional data).

Use my existing project "Residual Statements" as the data. One row = one sales agent's commission statement for one
month. Money columns ending in _usd are dollars, columns ending in _cents are the same numbers in cents.
Never change the numbers in it, they come from our data warehouse and are already checked to the cent.

Users:
1. Admin (finance team): sees every row.
2. Sales agents: sign in with their email and see ONLY rows where agent_email equals their sign-in email.
   Turn on row matching on agent_email. Admins see every row.

Pages:
1. Admin dashboard for the month being closed (November 2026, month = 2026-11): total residual_usd, total
   expected_commission_usd, total paid_commission_usd, number of rows with check_status = mismatch, total owed_usd
   (owed to agents) and total overpaid (negative owed_usd), a table of all mismatch rows, and a chart of paid
   commission by month. Mark months 2025-12 to 2026-09 as "history (25% volume)" so nobody compares them with
   October and November.
2. Review queue: mismatch rows with ai_reason, ai_explanation, ai_owed_usd and review_status, with Approve / Reject.
3. Agent portal: the signed-in agent's own statements by month, and a chat with the Agent Support agent.

AI agents (all use the knowledge file "rules.md" I will attach; follow it strictly):
1. Residual Checker: for every row of the selected month with check_status = mismatch, fill ai_reason (one value
   from the list in rules.md), ai_explanation (1-2 sentences with the amount copied from owed_usd), ai_owed_usd
   (copied, never calculated) and set review_status to "needs approval". It never does arithmetic.
2. Agent Support: chats with a signed-in sales agent about their own rows only. Explains lower months from the row.
   If check_status is ok it says the payout matches the contract, even if the agent insists they were underpaid.
3. Escalation: for each approved mismatch, drafts a short correction note to the agent. Nothing is sent without
   an admin approval step.

Automations:
1. "Check month": runs the Residual Checker over all mismatch rows of a chosen month (loop over the rows).
2. "Send correction": when a row is approved, wait for admin approval of the drafted note, then email it.

Style: clean, dark, professional finance look. Money always shown as dollars with 2 decimals.
