# Claims checked for the README

- "**A tool floor holds over the model.**" | src/surgical_intake/agent.py:110 | tests/test_api.py: model says self_care on c01, raised to urgent_escalate
- "**The gate blocks a version that under-triages a built-in red-flag case.**" | src/surgical_intake/evals.py:42 | cli gate v1-guideline-only: blocked, exit 1; escalate-all blocked on over-triage
- "**A text reply with no disposition word is rejected.**" | src/surgical_intake/agent.py:104 | tests: "banana" rejected; "not urgent_escalate" accepted
- "It under-triages the four drug-interaction cases that v3 catches." | src/surgical_intake/agent.py:19 | scored v2: under on c09, c10, c11, c12, c22; v3: c22 only
- "Tools: 9 guidelines matched by keywords, 8 red-flag patterns and 4 drug-interaction rules." | src/surgical_intake/data.py:91 | counted in data.py
- "Data: 24 invented cases in four groups" | src/surgical_intake/data.py:7 | counted in data.py
- "It is blocked for under-triaging 8 of 8 dangerous cases." | src/surgical_intake/evals.py:42 | live page: Check gate on v1

## Not run
- ./run.sh serve was not run as printed (it reloads and waits).
- A model call against a local gateway: none here. A model answer was seen on the live address.
- The review buttons in the page were not clicked; tests/test_api.py covers the review and add-to-eval calls.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
