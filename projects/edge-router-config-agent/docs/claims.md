# Claims

- "Code picks the cause and the fix." | src/edge_agent/agent.py:91 | ran investigate for six incidents with no model configured; each gave its cause and proposal
- "The investigation compares bad requests with normal ones without a model." | src/edge_agent/agent.py:91 | app started without LLM_GATEWAY_URL; POST /api/investigations returned a full conclusion
- "The limit: the code knows five kinds of fault and a false alarm, built against this invented data." | src/edge_agent/agent.py:22 | read DIM_CAUSE and CAUSE_SKILL
- "A model summary is checked before it is shown." | src/edge_agent/narrate.py:38 | local fake gateway: a draft citing [c99], a draft saying 87 percent and a draft with no citation were each rejected
- "The limit: meaning is not checked." | src/edge_agent/narrate.py:38 | fake gateway: "The cause is a full disk [c1]" was accepted
- "Other citation forms, numbers written as words, right after letters or starting with a dot, and 2 and 3 get through." | src/edge_agent/narrate.py:44 | fake gateway: "eighty-seven fold, 3 times [c1]", "rules-v99 [c1]", "(c99)" and ".97" were accepted
- "A proposal that fails its replay cannot be approved." | src/edge_agent/api.py:189 | pop-saturation seed 9 proposal failed its replay; POST approve returned 409
- "The button is disabled and the approval request is refused." | src/edge_agent/static/index.html:228 | read the Approve button markup; POST approve on the failing proposal returned 409
- "A translated question is checked against fixed lists." | src/edge_agent/query.py:30 | fake gateway: calc "sum", group_by "secret" and op "like" fell back to keywords
- "The limit: compared values are not checked, and a single number where a filter expects a list can end in a server error." | src/edge_agent/query.py:64 | fake gateway: op "in" with val 5 passed validation and query.run raised TypeError
- "3. In Try your own rule, the fields already hold pop and iad-1." | src/edge_agent/static/index.html:81 | read the fields in a browser: pop, iad-1
- "It fails, because it covers 17% of the bad requests." | src/edge_agent/replay.py:44 | pressed Replay in a browser: covers 17% of the bad events, fails
- "Eval: the 48 scored incidents all pass." | src/edge_agent/evaluate.py:12 | ./run.sh eval printed 1.0 for each metric over 48
- "Other seeds do not: some proposals fail their own replay, and a real fault can be read as a false alarm." | src/edge_agent/evaluate.py:29 | score_one over seeds 0 to 199: replay failed 49 times for pop-saturation and twice for noisy-tenant; investigate bad-rule-push seed 250 returned false_alarm

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local `./run.sh serve`.
- No real model gateway was used. Model behaviour was tried with a local fake.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
