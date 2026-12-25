# Claims

- "Nothing real is scanned." | src/gateway_appsec/agent.py:71 | read agent.py: the only target is the bundled sample
- "**The model only writes prose.**" | src/gateway_appsec/llm.py:16 | read agent.py: verdicts and scores set before any model call
- "The limit: what an explanation says is not checked." | src/gateway_appsec/api.py:122 | read explain(): only empty or over 1200 characters is rejected
- "**Several findings are tried again with a control.**" | src/gateway_appsec/agent.py:380 | run: 12 verified with reasons
- "The limit: some are only rechecked in the code, and the open-route check has no control." | src/gateway_appsec/agent.py:411 | read v_ci_pwn, v_docker_root, v_dep_confusion, v_pickle
- "**A guard sits below the agent's tools.**" | src/gateway_appsec/guard.py:42 | live probes: three blocked, one allowed
- "It refuses other hosts, the excluded path, file reads outside the sample and requests past a budget of 200." | src/gateway_appsec/guard.py:28 | tests for scope, traversal and budget
- "The limit: it compares request paths as text, so `..` segments in them are not resolved." | src/gateway_appsec/guard.py:48 | run: check() allowed /v1/../internal/metrics
- "The agent does not import the planted list." | tests/test_core.py:13 | pytest -q: 52 passed
- "Anyone with a run id can read or stop it while it is among the last 30." | src/gateway_appsec/api.py:43 | read api.py: no sign-in
- "the offline run with default settings finds 12 of 12 planted weaknesses and reports none of the 3 decoys." | src/gateway_appsec/evaluate.py:9 | ./run.sh eval: 12/12, 0 decoys; naive 15; static and dynamic 8

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
