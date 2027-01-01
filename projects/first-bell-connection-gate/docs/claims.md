# Claims in the README

- "The cap frees connections, the rollout goes through, and everybody is served from 08:57." | tests/test_fixes.py:92 | pytest, and the plan played in a browser: recovered 08:57, rollout finished 08:58
- "Only **Put a pooler in front** may ship without a condition." | tests/test_fixes.py:44 | pytest: cap and raise are held, the smaller pool has a condition, the pooler ships
- "The answer is **Hold**: connections run out at 08:39, `classroom-api` answers 400 of 700 requests a second, and `overnight-risk-digest` does not run." | tests/test_rules.py:106 | pytest and the first screen; by hand: 4 pods x 0.5 core / 5 ms = 400
- "The rollout hangs, because new pods wait for connections that the old pods hold." | tests/test_fixes.py:92 | pytest: the step never finishes and there is no recovery

## Changed only for this machine
- The image was built with a copy of the Dockerfile that adds the certificate of the build machine's proxy. It ran read-only with 192 MB and half a processor.
