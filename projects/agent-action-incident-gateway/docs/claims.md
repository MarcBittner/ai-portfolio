# Claims

Local app in a clean virtual environment, walked with Playwright. `python -m pytest -q`: 18 passed. `python -m actiongate.evaluate`: 24 of 24.

- "The model only proposes a call." | src/actiongate/api.py:123 | Read task(); test_model_proposal_is_still_policed passed.
- "The same policy code then decides it." | src/actiongate/api.py:123 | Read task().
- "The decision is plain code." | src/actiongate/domain.py:135 | Read decide().
- "Outside text locks changes." | src/actiongate/gateway.py:118 | Ran steps c and e on the local app.
- "A second person approves a role or a production deploy." | src/actiongate/gateway.py:135 | Approving as dana was refused.

- "Once an agent reads the public comment in a session, its pull requests, deploys and role requests in that session are refused, until the session's state is cleared." | src/actiongate/domain.py:136 | Read decide(): T1 applies to tools marked write; taint is stored per session.
- "A refusal under the credential, outside-text or changed-server rule opens one alone." | src/actiongate/detect.py:12 | Read PAGE_ALONE.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
