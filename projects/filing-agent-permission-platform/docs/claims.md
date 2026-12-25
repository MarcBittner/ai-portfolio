# Claims

- "Its reply is reduced to known actions on known returns, at most three, and each is checked like any other call." | src/filing_authz/planner.py:58 | pytest test_model_reply_is_filtered_to_known_calls
- "The check requires both the agent's tool and the person's right." | src/filing_authz/policy.py:38 | pytest test_agent_never_exceeds_its_user
- "Limit: the check only knows an agent is calling if the caller names it." | src/filing_authz/policy.py:38 | check() for a manager's submit with no agent returned allow
- "Company, role, jurisdiction and, for submitting and certificates, a dollar limit decide." | src/filing_authz/policy.py:43 | live demo steps 1 to 3 and the TENANT and JURISDICTION samples
- "Limit: dropping the newest entries, or recomputing the hashes from the changed one on, is not detected, because the chain is not anchored elsewhere." | src/filing_authz/audit.py:24 | edited entry 2 and recomputed later hashes: verify ok; second reader dropped the last 3 entries: ok
- "A change is blocked if a hand-labelled decision flips, and the page lists the rights it would add." | src/filing_authz/gate.py:103 | live demo step 5; gate.review for all five changes
- "The first one that fails decides." | src/filing_authz/policy.py:26 | read check(); live demo cards
- "Gate: 26 decisions in six classes, plus a list of the rights a change would add." | src/filing_authz/gate.py:8 | gate.review reports total 26, six classes

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
