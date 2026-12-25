# Claims behind the README

App runs used the "Run it" commands on Python 3.13 and Node 22, driven in a local Chromium. The model path was tried with a local stub gateway that returned chosen plans.

- "The model plans; code writes the SQL." | src/semanticagent/semantic.py:60 | Stub gateway returned `"region": ["West' OR 1=1 --"]`: rejected with "region has no value". Returned a `run_sql` tool: rejected with "unknown tool". Returned an extra `sql` key: ignored, compiled query ran.
- "A test plan with SQL hidden in a filter was rejected." | tests/test_agent.py:36 | `python3 -m pytest -q` passed; same plan through the stub gateway was rejected
- "A plan with unknown names is replaced, and the page says so." | src/semanticagent/agent.py:65 | Stub returned metric `churn`: planner "rules", note "Model plan rejected by the semantic layer (unknown metric 'churn')"
- "A plan with text where the row limit belongs, or a comparison with no dimension, makes the request fail." | src/semanticagent/semantic.py:80 | Stub returned `"limit":"abc"`, then `compare_periods` without `by`: HTTP 500 both times
- "Figures in the answer are compared with the returned rows." | src/semanticagent/agent.py:96 | `test_ungrounded_number_is_caught` passed; the code path sets the check to false and still returns the answer
- "A question with no known metric is refused." | src/semanticagent/planner.py:35 | "What is the weather?" refused in the evaluation; attempt to break it: "revenue by store" returned $8,530,293, the total, which is the stated limit
- "A test fails when the evaluation drops below 90%." | tests/test_agent.py:55 | `python3 -m pytest -q` passed; page shows 16/16. `_expected` calls `sl.run`, the same builder, hence the limit
- "A second tool runs, and the page names the region that moved most: East, up 11.9%." | src/semanticagent/agent.py:34 | Pressed the button: "biggest move is East at +11.9%"
- "The page lists 16 questions, each marked pass or fail, against a gate of 90%." | src/semanticagent/evals.py:8 | Pressed the button: "16/16 passed (100%) · gate 90% met"

## Not run

- The live address: this network refuses the host. The Try it steps were done on a local run instead.
- A real model behind `LLM_GATEWAY_URL`: none was available, so a stub gateway stood in.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
