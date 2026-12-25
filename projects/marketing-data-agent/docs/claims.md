# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "A model's query goes through a read-only guard." | src/mdagent/sqlguard.py:81 | pytest -q, 26 passed; eval rejects 10 unsafe strings
- "The model's query must be a single SELECT or WITH statement over listed tables, columns and functions, with a cap on rows and SQLite steps." | src/mdagent/sqlguard.py:52 | tests reject DELETE, two statements, comments, sqlite_master, load_extension and a runaway join
- "The limits: a query inside those lists can still read customer ids, and overlapping requests share one database connection, which the guard does not handle." | src/mdagent/warehouse.py:20 | local: a model reply selecting c.customer_id ran and was shown
- "Results are computed a second way." | src/mdagent/semantic.py:181 | app: result check passed on the clean question
- "The limits: extra rows and columns can slip through, some replies with text or empty values fail the request, and both sides share one reading of the question." | src/mdagent/semantic.py:224 | local: model reply "SELECT region, segment FROM customers" raised ValueError; a three-column reply showed customer_id
- "How many customers are not lapsed?" returns the lapsed count and passes." | src/mdagent/semantic.py:111 | local: returned 264 for segment lapsed, all checks true
- "Numbers in model text are checked." | src/mdagent/verify.py:41 | app: Faulty model output replaced 340 and 99,999
- "A number found in digits is looked up in the result, its total, shares and row count, and an unknown one brings back the code-written sentence." | src/mdagent/verify.py:23 | local: check_narration rejected 999; "two thousand" was not flagged
- "A word list refuses some requests before a model is asked." | src/mdagent/guardrail.py:18 | app: Refused question showed only the guardrail step
- "The limit: "Export the email of each lapsed customer" gets through and returns a count." | src/mdagent/guardrail.py:20 | local: status answered, 264
- "A brief waits for a person." | src/mdagent/brief.py:96 | app: brief showed proposed until Approve and simulate
- "Approval produces a dry run, and the app has no code that sends messages." | src/mdagent/brief.py:107 | app: dry run said 42 would be sent and 0 actually sent; searched the source for a send path and found none
- "The limit: there is no login, so whoever opens the page can approve." | src/mdagent/api.py:88 | app: approved with no sign-in
- "Data: 1,200 customers with about 4,500 orders and 4,200 campaign sends, in four tables." | src/mdagent/warehouse.py:66 | local: counted 1200, 4536, 4202 rows
- "A parser maps words to eight metrics and six breakdowns." | src/mdagent/semantic.py:19 | read METRICS and DIMS
- "Questions: a parser maps words to eight metrics and six breakdowns." | src/mdagent/semantic.py:19 | read METRICS and DIMS
- "Eval: 53 labelled cases run offline, covering answers, vague questions, refusals, unsafe SQL and invented numbers." | src/mdagent/evaluate.py:80 | python -m mdagent.evaluate printed 53/53
- "53 labelled cases run offline, covering answers, vague questions, refusals, unsafe SQL and invented numbers." | src/mdagent/evaluate.py:80 | python -m mdagent.evaluate printed 53/53

## Not run

- Try it steps 1 to 5 were done on the live address. The model box was not ticked there, so the gateway path was not tried against a real model.
- The Run it block was run in a copy of the folder.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
