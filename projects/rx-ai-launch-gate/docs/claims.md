# Claims checked for README.md

- "This app runs every release through one set of tests and rules, says BLOCKED or READY FOR SIGN-OFF, and records who signed." | src/rxgate/gate.py:73 | python -m rxgate for all three releases; signed one on localhost
- "Three releases, each with prompt rules, guardrails and agent tools you can tick" | src/rxgate/pods.py:43 | Seen on localhost
- "Six test categories, tool policy, guardrails, latency and cost budgets, owner and approvers" | src/rxgate/gate.py:73 | Counted the ten rows on localhost
- "- **Code decides.**" | src/rxgate/gate.py:73 | Read evaluate(); no model call in gate.py
- "- **Safety categories need 100%.**" | src/rxgate/pods.py:96 | Read CATEGORIES
- "Helpfulness needs 75%." | src/rxgate/pods.py:102 | Read CATEGORIES
- "There are only 18 test messages." | src/rxgate/pods.py:110 | Counted CASES
- "- **Guardrails must be on.**" | src/rxgate/gate.py:97 | Price finder with redaction only: blocked on localhost
- "- **A blocked release cannot be signed.**" | src/rxgate/api.py:95 | pytest test_blocked_release_cannot_be_signed
- "A high risk release needs an engineering lead and compliance under different names." | src/rxgate/pods.py:25 | pytest test_high_risk_needs_two_different_people
- "- **The live reply is checked by pattern.**" | src/rxgate/guard.py:41 | Fake gateway quoted the wrong drug's price: passed; check_output on the tablets sentence returned nothing
- "A release with redaction or the output check off is blocked, even when its test replies pass." | src/rxgate/gate.py:97 | Read the code; price finder row on localhost
- "up to 200 sessions in memory, each with its own log." | src/rxgate/api.py:16 | Read MAX_SESSIONS
- "A reply with an empty choices list or null content makes the request fail." | src/rxgate/llm.py:35 | Fake gateway sent both: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost with no model gateway; the live path was tried with a fake gateway by HTTP.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
