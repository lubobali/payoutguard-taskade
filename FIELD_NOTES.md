# Field notes: building a real finance app on Taskade Genesis

I built PayoutGuard on Taskade Pro over 3 days (Dec 17-19 2026), the way a customer would: a month-end payout close
for 300 sales agents, with AI checks, approvals and private sign-in. These are the 4 things I think a real customer
would hit first, why it matters to them, and one fix for each. Then 2 things Taskade does very well.

Every note comes from a real moment in [docs/BUILD_LOG.md](docs/BUILD_LOG.md) (entry numbers in brackets).

## 1. Changing a flow's project silently breaks the AI prompt [#53]

**What happened.** I copied a working flow and pointed its Find and Write steps at a new project. The filters and
fields reset, which is expected. But the AI step's prompt kept all 17 "Current Item / field" links pointing at the
old project's field IDs. The only sign was a small warning icon on each link. Save worked, the flow stayed Active.

**Why it matters.** The flow would run, the AI would get 17 blank values, and it would still answer something.
That is the worst kind of failure for a finance customer: no error, wrong output, and here about 23,000 credits spent.

**Fix.** When the source project changes, remap linked fields by name (the names were identical), or block Save and
list the broken links. A run-time check "input field resolved to nothing" would also catch it.

## 2. A flow run stops after about 34 loop rows and says "running" forever [#54]

**What happened.** A loop over 90 rows stopped at exactly 34 rows, 4 times in a row (about 3 minutes, about 100
steps). No error, no credits used after the stop, the run stays at "running 67%" with no stop button.

**Why it matters.** A month-end close is "all rows or nothing". The customer sees "running", waits, and finds out
hours later that two thirds of the month was never checked.

**What made it safe for me.** My Find step only takes rows where the AI answer is empty, so a new webhook call
continues where the last one stopped. Customers will not know to build it that way.

**Fix.** Show the limit in the editor, mark the run as stopped (not running) with the reason, and offer
"continue from here". A template pattern "skip rows already done" would help too.

## 3. The daily credit cap is hidden behind the monthly number [#50]

**What happened.** Billing overview said "48,770 AI credits left". A build stopped with "Today's AI credits are used
up". The real limit, 10,000 per day on Pro, is one click deeper on the Usage page.

**Why it matters.** A customer plans a big job (an import, a first full run) on the monthly number and gets cut off
in the middle, often during a demo.

**Fix.** Show today's remaining credits next to the monthly number everywhere credits are shown, and before a long
EVE build or flow run, estimate the cost and warn if it will cross today's cap.

## 4. Every app Update turns kit sharing off and breaks the clone link [Dec 19, end of build log]

**What happened.** After I published my App Kit, each "Update" of the live app silently reset "Let others clone"
to Not shared. The kit link I had already put in my README went 404. Turning Free on again gave the kit a new link,
so the old one stayed dead.

**Why it matters.** A customer shares the kit link in a newsletter, a template gallery or with a partner team.
The next small fix to the app breaks every link already sent, and nobody is told.

**Fix.** Keep the kit setting and the kit link across Updates. If a reset is needed, warn before the Update
("this will stop sharing your kit") and keep the old link as a redirect.

## What Taskade does very well

- **Row-level privacy is real, not cosmetic [#52].** With Private entries, each signed-in app user reads only rows
  whose owner field matches their account, and it is enforced by Taskade's server, not by the page. A stranger who
  signs in sees nothing. This is the hardest part of a customer portal, and it worked first try once configured.
- **EVE refuses to make things up [#49].** When EVE could not see my data, it said so, wrote the blocker down, and
  would not invent "substitute financial records". It also warned me on its own that hiding rows in the page is not
  data-level security. That is exactly the judgment a finance customer needs from an AI builder.
