# Claims

- "Code validates the settings." | src/rehydrate/spec.py:32 | local walk step 1; pytest passed
- "A size or role from the model that is outside the list is not used." | src/rehydrate/spec.py:52 | read of validate()
- "The limit: a number from the model can pass just because its digits appear inside another number in the text." | src/rehydrate/intake.py:34 | Python: _supported('min_size', 4, 'port 8443') is True
- "Rules decide the guardrail result." | src/rehydrate/guard.py:14 | local walk step 2: eight findings
- "It misses a standalone ingress resource and an IPv6 open rule, so a clean result is not a security review." | src/rehydrate/guard.py:14 | Python: both passed with no finding
- "A failed canary stops the rebuild." | src/rehydrate/rollout.py:28 | local walk step 3: blocked, approve button off
- "The canary results are scripted per image." | src/rehydrate/rollout.py:7 | read of CANDIDATES
- "A model cause is marked as a hypothesis." | src/rehydrate/diagnose.py:111 | read of diagnose()
- "It needs a listed cause and a real line number." | src/rehydrate/diagnose.py:75 | read of parse_proposal()
- "The code does not check that the line supports the cause." | src/rehydrate/diagnose.py:75 | read of parse_proposal()
- "Eight problems are listed, each with its fix." | src/rehydrate/guard.py:14 | local walk step 2
- "2. Press **Load the hand-built sample**, then **Check**. Eight problems are listed, each with its fix." | src/rehydrate/guard.py:14 | local walk step 2

## Not run

- The model paths with a real model: no live demo and no endpoint here.
- A deployment of the template.

## Pictures

- Pending. The picture script needs a live address and there is none; take them from a local run.

## Unsure

- None.
