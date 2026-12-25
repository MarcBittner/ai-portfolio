# Claims

- "Code decides and the model phrases." | src/orr/narrate.py:68 | read; live review page loaded with scores before any model call
- "Some made-up details get the summary dropped." | src/orr/narrate.py:55 | read valid(); pytest
- "A check id in capitals, a listed hyphenated service id, or digits that are not in the facts bring back a summary written by code." | src/orr/narrate.py:65 | read valid()
- "Error budgets are arithmetic." | src/orr/slo.py:25 | live Error budget tab
- "The service tier sets the target, and the good and total counts for 30 days give what is left." | src/orr/slo.py:54 | read propose()
- "Changes wait for approval." | src/orr/api.py:183 | live: Approve changed status to approved and logged
- "Hostile log lines are screened." | src/orr/incidents.py:199 | orr.evaluate: injected log line blocked PASS
- "Verdict: a failed launch blocker means not ready." | src/orr/checks.py:213 | live Edge function runtime showed not ready
- "Otherwise a gap or a score under 85 means ready with conditions." | src/orr/checks.py:214 | read
- "Budget policy: by the share left, to one decimal: above 50% ships as usual, above 25% reviews risky changes, above zero allows only fixes and reliability work, and at zero or below releases stop." | src/orr/slo.py:13 | read
- "Escalation: if the top cause scores under 0.6, or leads the next only narrowly, the replay pages a person instead of proposing a change." | src/orr/incidents.py:211 | read; pytest
- "Storage: runs are in memory, the latest 60." | src/orr/api.py:19 | read

## Not run
- `python3 -m venv .venv` and the uvicorn line: the writing machine's Python has no venv pip support; installed with uv, ran pytest (74 passed) and `python -m orr.evaluate` (GATE PASS). Try it steps pressed on the live address.

## Pictures
- pending

## Unsure
- none
