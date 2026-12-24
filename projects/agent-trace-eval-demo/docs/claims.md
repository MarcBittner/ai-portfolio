# Claims

- "Code decides pass or fail." | src/trace_eval/scorers.py:14 | pytest passed; live page shows the check that failed
- "Four fixed checks read each trace: order of steps, facts backed by a tool result, hand-off to a person, and call and time budget." | src/trace_eval/scorers.py:46 | read SCORERS
- "A model only explains." | src/trace_eval/llm.py:24 | live page: Explain with a model returned text and a tier label; no score uses it
- "The gate reads each kind of request." | src/trace_eval/evaluate.py:54 | trace-eval --candidate v3-lite: BLOCKED on account_change
- "A drop of more than five points in one kind blocks the version, even if the total rose." | src/trace_eval/evaluate.py:10 | v3-lite total 84.3% against 62.7%, still blocked
- "A judge is checked before it scores." | src/trace_eval/judges.py:8 | live page: length-judge REFUSED, no run recorded
- "It must reach 85% agreement and kappa 0.70 on 24 labelled traces." | src/trace_eval/judges.py:8 | live Judge audit
- "A stored run can be replayed." | src/trace_eval/registry.py:79 | live page: Re-run & compare showed reproduced
- "The first passes fewer cases; the second passes them all." | src/trace_eval/agents.py:9 | live page: 63% then 100%
- "If another visitor did this first, the buttons read In eval set." | src/trace_eval/static/index.html:1 | live page after pressing all four
- "v1-prod has four planted bugs, v2-fixed repairs them, and v3-lite repairs them but skips the identity check." | src/trace_eval/agents.py:9 | read CANDIDATES

## Not run

`pip install -e ".[dev]"` and uvicorn are run in a copy of the folder.

## Pictures

Pending; a script adds them.

## Unsure

None.
