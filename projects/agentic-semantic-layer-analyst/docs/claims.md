# Claims behind the README

App runs used a copy of the project with the "Run it" commands (port 47812 instead of 8080) on Python 3.13 and Node 22; `python3 -m pytest -q` gave 10 passed. The model path was broken with a local stub gateway that returned chosen plans. The Try it steps were also done on the live address in Chromium, and one question was sent there with the model on.

- "The model plans; code writes the SQL." | src/semanticagent/semantic.py:60 | Stub returned `"region": ["West' OR 1=1 --"]`: rejected with "region has no value". Returned a `run_sql` tool: rejected with "unknown tool". Returned an extra `sql` key: ignored, compiled query ran.
- "A test plan with SQL in a filter is rejected." | tests/test_agent.py:36 | `python3 -m pytest -q` passed; the same plan through the stub was rejected
- "A plan with an unknown metric or filter value is replaced, and the page says so." | src/semanticagent/agent.py:65 | Stub returned metric `churn` and the SQL filter value: planner "rules", note "Model plan rejected by the semantic layer (...)". Unknown dimension, tool, order and period Q9 did the same
- "Limit: a reply with empty content, or a plan of the wrong shape, can make the request fail with no answer shown." | src/semanticagent/semantic.py:80 | Stub returned `"limit":"abc"`, `"filters":null`, a list as filters, a list as metric, a comparison with no `by`: HTTP 500 each, as did `"content": null`. web/src/App.tsx:45 shows no result for a failed request (read, not clicked)
- "Each figure is compared with the values in the returned rows and the row count, and the result is shown on the page." | src/semanticagent/agent.py:96 | `test_ungrounded_number_is_caught` passed; a failed check only sets `ok` to false
- "Limit: a figure from the wrong row would pass, so do whole numbers from 1 to 4, and a failed check does not withhold the answer." | src/semanticagent/agent.py:107 | Read: one set of allowed values for all rows, plus 1.0 to 4.0
- "The rule planner refuses a question that names no known metric." | src/semanticagent/planner.py:35 | "What is the weather?" was refused. Break attempt: "revenue by store" returned $8,530,293, the total
- "Limit: this is exact word matching." | src/semanticagent/planner.py:30 | "Forecast revenue" refused; "Revenue forecasts for next year" and "Revenue from our customers" returned the total
- "With the model planner on, a refusal from the model is accepted, and its reason is shown unchecked." | src/semanticagent/planner.py:64 | Stub returned a refusal with reason "Revenue was $999,999.": shown in the answer
- "A test fails when the evaluation drops below 90%." | tests/test_agent.py:55 | `python3 -m pytest -q` passed; page shows 16/16. `_expected` calls `sl.run`, hence the limit
- "A period comparison runs, and the page names East as the biggest move, up 11.9%." | src/semanticagent/agent.py:34 | Pressed the button, live and local: "biggest move is East at +11.9%"
- "It lists 16 questions, each marked pass or fail, against a 90% gate." | src/semanticagent/evals.py:8 | Pressed the button, live and local: "16/16 passed (100%) · gate 90% met"

## Not run

- A real model on a local run: a stub gateway stood in. The live address answered one model-planned question.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
