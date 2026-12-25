# Claims checked for the README

- "Claim figures are computed by code." | src/dataroom/claims.py:82 | ran diligence offline and on the live page: nine verdicts from compute_all
- "The limit: with **model plans the tool call** ticked, a model writes the query, and a query can hold its own numbers." | src/dataroom/api.py:88 | fake gateway replied SELECT 777: the page answer was 777
- "A model summary is checked for digits." | src/dataroom/llm.py:39 | fake gateway: "ARR is $150M." not shown; "ARR is ninety million." shown, as the limit states
- "Bad billing rows are set aside with a reason." | src/dataroom/ingest.py:217 | pressed the ingestion button on the live page: blank row, month 13 and total row listed
- "In the billing file these are blank rows, total rows and unreadable months or amounts." | src/dataroom/ingest.py:236 | same run
- ""Cannot check" is a verdict." | src/dataroom/claims.py:88 | diligence: CAC payback no_data, receivables needs review
- "The limit: only the ARR and receivables claims test set-aside rows." | src/dataroom/claims.py:96 | read check()
- "The query tool is read-only." | src/dataroom/sqltool.py:42 | posted DELETE, two statements, a comment, sqlite_master and WITH UPDATE: each 422
- "It refuses writes, comments and a second statement, reads four tables and returns at most 40 rows." | src/dataroom/sqltool.py:15 | SELECT * FROM billing returned 40 rows, truncated
- "Of nine claims, four are confirmed, three contradicted, one needs review and one cannot be checked." | src/dataroom/evalrun.py:36 | pressed Run diligence on the live page
- "The computed value is 109.8%." | src/dataroom/evalrun.py:32 | pressed Run diligence on the live page
- "Eval: 48 cases in six classes." | src/dataroom/evalrun.py:90 | ./run.sh eval printed 10, 8, 9, 5, 2 and 14 cases

## Not run

Nothing. The Try it steps were run on the live address in Chromium. The setup, test (29 passing) and eval commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
