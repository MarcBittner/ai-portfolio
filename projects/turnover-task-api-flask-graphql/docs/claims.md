# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**The model suggests and a person creates.** A suggestion is only shown. It becomes a task when someone presses the button. This holds for the page: a program that calls the API can create tasks directly." | src/turnover_api/static/app.js:70 | Pressed Suggest a task in the local app: totals unchanged. Pressed Create the task: task 31 was made and the open total went from 15 to 16. POST /api/tasks also creates one without the page (test_create_and_update_roundtrip).
- "**A reply outside the allowed values is dropped.** The type and priority must be on the same lists the task service uses, and the title must not be empty. Keyword rules answer instead. The check covers the form and not the judgement: a wrong but allowed type gets through." | src/turnover_api/triage.py:35 | Fake gateway answered type "explode", priority "HIGH" and an empty title: keyword rules answered each time. A message about a leak answered as "cleaning, low" was accepted, which is the limit named.
- "**The page says who answered.** The label names the model, or the keyword rules and why they stepped in. The rules cover refused calls, timeouts and bad JSON. A gateway reply with no message in it is not handled and ends in an error." | src/turnover_api/triage.py:69 | Fake gateway: valid reply gave "model (Test model)", bad type gave "keyword rules (model reply was not valid)", HTTP 500 and no gateway gave "keyword rules (model unavailable)". A null message and an empty choices list both gave a 500.
- "**The cost of a request is visible.** The server counts SQL statements and returns the number in the `X-DB-Queries` header. It counts statements and says nothing about how long they took." | src/turnover_api/app.py:43 | Read the header with curl on list (1), patch (3), property tree (2). The count comes from an event on each cursor execution.
- "**Related rows are joined when a query names them.** The GraphQL task list reads the selected fields and joins property and assignee in one statement. A query that names them inside a fragment misses the join and costs more statements." | src/turnover_api/gql.py:48 | Sent the nested query for 30 tasks: 1 statement. Sent the same fields inside a fragment: 12 statements.
- "The table shows up to 12 tasks." | src/turnover_api/static/app.js:29 | Set the filter to open: 16 open tasks in the totals, 12 rows in the table.
- "The answer nests tasks inside each property and cost 2 SQL statements." | src/turnover_api/service.py:33 | Ran Property tree in the page: "2 SQL statement(s)".
- "The table stops at 12 rows, so the new task is not in it." | src/turnover_api/static/app.js:29 | Created task 31 and looked for it on the board with and without the open filter: it is not listed, although the page says it is on the board.
- "Three ready queries and a box to write your own, with the statement count" | src/turnover_api/static/app.js:44 | Ran all three in the page.
- "Four examples or your own text, a suggested task, and a button to create it" | src/turnover_api/static/app.js:62 | Counted Example 1 to Example 4 in the page.
- "A query with a syntax error returns a plain server error." | src/turnover_api/gql.py:58 | Sent `{tasks(` with curl: HTTP 500.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above. The step "Suggest a task" was seen with both the stand-in and the keyword rules.
- The container: no image was built. `TURNOVER_DB` with a file is covered by test_file_database_persists_between_app_instances.
- `pytest -q`: 19 passed. `ruff check src tests`: passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
