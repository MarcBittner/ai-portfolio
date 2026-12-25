# Claims

- "The model fills in a plan, and code writes the SQL." | src/embedded_analytics/spec.py:89 | read compile_sql; fake model replies
- "The plan holds a measure, a grouping, filters, a number of days, an order and a limit." | src/embedded_analytics/spec.py:25 | read KEYS
- "A plan with an unknown field is rejected." | src/embedded_analytics/spec.py:49 | a plan with tenant_id was rejected and the rules planner answered
- "The limit: an allowed plan can still be the wrong one, and some bad replies give a server error." | src/embedded_analytics/ai.py:58 | content null gave HTTP 500
- "Some questions are refused before a model is asked." | src/embedded_analytics/engine.py:63 | three Isolation probes refused with no SQL
- "A pattern catches phrases such as \"all tenants\"." | src/embedded_analytics/planner.py:13 | same probes
- "The limit: it misses other wording, and the query still reads only the caller's rows." | src/embedded_analytics/engine.py:35 | every query carries the token's tenant_id
- "A model sentence is checked before it is shown." | src/embedded_analytics/ai.py:65 | called check_summary directly
- "Code looks for numbers that are not in the report, and for the top item and value." | src/embedded_analytics/ai.py:69 | read check_summary
- "The limit: these text checks can be fooled, and the meaning is not checked, so \"lowest\" said of the top item passes." | src/embedded_analytics/ai.py:74 | check_summary accepted "ach is lowest at <top value>"
- "Scores the rules planner on 52 labelled questions" | src/embedded_analytics/evaluate.py:1 | ./run.sh eval: 36 and 16 questions, all exact

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local server.
- No real model gateway was used; a local stand-in sent replies. The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
