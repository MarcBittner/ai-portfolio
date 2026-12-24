# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium. "Fake gateway" is a small local server that returned a chosen reply.

- "Press finance and raise it again: the budget goes to $66,000." | src/spend/static/index.html:56 | after a reset: engineer gave "Refused (403): finance role required", finance changed $60,000 to $66,000
- "Accepted savings go from $0 to $9,800." | src/spend/engine.py:150 | Agent: propose action, then Approve on the first spike; the accepted total showed $9,800
- "Captured savings show $8,330." | src/spend/static/index.html:64 | Mark implemented, then Mark verified on R1; the page sends 85 percent of the estimate, captured showed $8,330
- "Eight added GPUs cost $23,944 a month and are blocked." | src/spend/engine.py:158 | Review the diff with the text already on the page: block, $23,944 (4.1 x 8 x 730)
- "Choose **web-services** and review only `+ sku=cpu-general-hour quantity=1`: it passes." | src/spend/devflow.py:10 | typed the whole line on the page: pass, $66 a month; an empty text and the line with SKU in capitals were refused
- "One row is accepted and two are rejected with a reason, and the completeness target turns to missed." | src/spend/lake.py:38 | sent the sample file: accepted 1, rejected rows 1 and 2, completeness 98.5% missed; the wrong key gave 401
- "Moves a saving from proposed to verified, and counts it as captured only then" | src/spend/engine.py:151 | captured stayed $0 through accepted and implemented; proposed straight to verified gave 409
- "This desk shows which team is heading over budget, what caused a sudden spike, which savings are marked verified, and what a proposed code change will cost." | src/spend/engine.py:151 | R1 counted as captured after Mark verified; the status is set by a person
- "Code does the money math." | src/spend/engine.py:58 | read ai.py, devflow.py and api.py: model text goes into text fields only; no figure is parsed back into the store
- "`engine.py` computes forecasts, spike sizes and savings totals. The model receives finished figures." | src/spend/engine.py:145 | read: savings_summary adds the estimates in the sample data and the amounts sent with Mark verified
- "Limit: the page records 85% of estimates as captured, so $8,330 is unmeasured." | src/spend/static/index.html:64 | R1 with an estimate of $9,800 showed $8,330 after Mark verified
- "The forecast repeats the last 7 days, so a fixed spike still raises it." | src/spend/engine.py:66 | read: the run rate is the plain mean of the last 7 days
- "Dollar amounts in model text are checked." | src/spend/ai.py:33 | fake gateway said "$999,999": replaced, with a note. To break it: "999999 dollars more, up 800 percent" passed, and a proposal reason with "$5,000,000" passed; both are in the limit
- "If one is more than about 1 percent off the data, a rule-based text replaces the model's, and the page says so." | src/spend/ai.py:39 | same runs; pull request comments use the same tolerance in devflow.py; tests test_model_explanation_with_invented_figure_is_replaced and test_model_comment_with_invented_figure_is_replaced
- "The agent has three actions to choose from." | src/spend/ai.py:10 | fake gateway asked for delete_account, a saving of another team, assignee root and a threshold of 10: each rejected with a reason and replaced. A reply whose tool is a JSON list ends in a server error and makes no proposal
- "Limit: approving tighten_alert only writes a line under Activity." | src/spend/api.py:190 | fake gateway proposed it, approved it: only the log changed
- "A person approves before a saving moves." | src/spend/api.py:178 | R1 stayed proposed after eight proposals; approve without a token gave 401; a second approve gives 409 (test_agent_proposal_requires_approval_then_accepts_saving). A person can also press Mark accepted without the agent
- The arrow from devflow.py to the model gateway, marked optional | src/spend/devflow.py:63 | with a fake gateway, reviewing the blocked diff sent it one request; the diff that passes sent none
- "It works without a model." | src/spend/llm.py:22 | the whole Try it walk was done with no gateway set; texts were labelled rule-based
- "It checks the last three days and ignores an excess under $300." | src/spend/engine.py:82 | read; tests test_two_planted_anomalies_found_with_drivers and test_quiet_series_has_no_anomaly
- "65 days of rows for four teams, from a fixed seed." | src/spend/data.py:43 | the page showed 65 day partitions and 780 rows

pytest: 27 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.
- A real model: no gateway address was available. The model path was run with the fake gateway.

## Pictures

Pending. Suggested: main.webp is the top of the page after a reset; after.webp is the first spike after **Agent: propose action**.

## Unsure

None.
