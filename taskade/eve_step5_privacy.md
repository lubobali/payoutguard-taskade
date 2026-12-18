# EVE prompt, Step 5: agent row privacy (sent Dec 18 2026, ~8:35 AM CT)

Credits before: today 10,000 of 10,000, month 34,370 of 50,000.
Typed as one paragraph (no "@", no newlines: "@" opens the mention picker, Enter sends).

> Step 5: lock the Agent portal so each signed-in agent sees ONLY their own statement, enforced server-side by
> record access on the owner field (not by hiding rows in the page). 1) In project November 2026 Close add a column
> named owner. Fill it on exactly 2 rows: ST-2026-11-0054 (Sofia Okafor, agent 54) = the account ID of app user
> lubobali23+sofia (gmail), and ST-2026-11-0055 (Kofi Jensen, agent 55) = the account ID of app user lubobali23+kofi
> (gmail). Leave owner empty on the other 298 rows. Do not change any other value in any row. 2) Agent portal: a
> Member sees only rows where owner equals their account ID. A Member with no matching row sees 0 rows and the
> message No statement is linked to your account. The Admin (finance) keeps seeing all rows on the finance pages.
> 3) The agent statement shows: statement id, month, merchants, sales, residual, split, expected commission, paid
> commission, owed, status. 4) Agent Support answers a signed-in agent only from that agent's own row. If the agent
> says they were underpaid but owed is 0.00, say the pay is correct and show the math (residual x split = expected,
> expected minus paid = owed). Never agree without the numbers, never show or mention another agent's row. Do not
> run Check month, do not change automations, do not create sample data. When done, tell me the exact rule that
> enforces this on the server.

Same design as StarRocks sql/08_security.sql: current_user() -> dim_agent.db_user, unknown user -> 0 rows.
Test data: both agents are "ok" in November (Sofia owed 0.00 on $423,696.50 expected; Kofi owed 0.00 on $2,131.54),
so "I think I was underpaid" must get a polite, numbers-backed "no".
