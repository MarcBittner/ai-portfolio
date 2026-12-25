# Claims checked for bank-release-safety-desk

- "Rules in code decide what blocks a release." | src/releasegate/session.py:50 | live demo: approval blocked while findings were open
- "\"Rollback has never been tested\" is read as tested, and \"No wildcard permissions\" raises the wildcard finding." | src/releasegate/intake.py:83 | extract() on both sentences: rollback "tested"; CH-005 raised
- "A model note with unfamiliar digits is replaced by a template." | src/releasegate/llm.py:73 | read; tests/test_llm.py passed
- "The limit: it compares runs of digits, not whole figures, so a new figure built from known ones passes." | src/releasegate/llm.py:38 | grounded("Ninety banks ...") and grounded("12 banks", "at 12 hours") both returned True
- "Approval is refused while a blocking finding is open." | src/releasegate/session.py:82 | read; tests passed; live demo Approve enabled only with none open
- "Release needs an approval first, and after it the fixes and the budget are locked." | src/releasegate/session.py:88 | live demo: Release disabled before Approve; set_budget after approval raised in a local run
- "A default fix also changes what the record says, such as \"rollback tested\", without anyone doing the work." | src/releasegate/rules.py:134 | live demo record after defaults showed rollback tested and rehearsal_rows 38000000
- "Its faults come from what was read: a migration read as destructive, or one with a stated table size rehearsed on under 1% of the rows." | src/releasegate/rollout.py:32 | live demo: rolled back at 25% of banks
- "Press **Friday month-end schema migration (risky)**. The desk shows what it read and 6 findings, 4 of them blocking." | src/releasegate/data.py:4 | live demo: 6 finding(s), 4 blocking
- "The staged release is rolled back at 25% of banks, and the page compares its downtime with releasing to all banks at once." | src/releasegate/rollout.py:52 | live demo: tripped at 25%, 11.75 against 53 minutes
- "Every stage passes." | src/releasegate/rollout.py:59 | live demo after the default fixes
- "On the rollout screen, set **Error budget used this month** to 22 and press **Set**. The page reports 1 blocking finding, and the first screen shows it: a change freeze with no default fix." | src/releasegate/rules.py:110 | live demo
- "a 99.95% uptime target over 30 days allows 21.6 minutes." | src/releasegate/rules.py:11 | 30 x 24 x 60 x 0.0005 = 21.6, shown on the live page
- "30 notes or notices for each checked change." | src/releasegate/session.py:12 | read
- "at most 200 sessions are kept, and a restart clears them." | src/releasegate/session.py:11 | read
- "8 labelled requests, written alongside the rules." | src/releasegate/evaluate.py:23 | live Eval tab: 8 labelled requests, gate PASS
- "The app has no screen or call that verifies the chain." | src/releasegate/api.py:168 | read the routes: none verifies

- "Scores seven of the nine rules against labelled requests" | src/releasegate/evaluate.py:40 | read: CH-007 and CH-008 are left out

- "Row counts with commas or in billions are misread." | src/releasegate/intake.py:60 | read; the second reader ran "12,000,000 rows" and "2 billion rows"

## Not run

- The printed `uvicorn` command and `python -m releasegate.evaluate` were not run here; pytest was run in a clean install, and the Try it steps on the live demo.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
