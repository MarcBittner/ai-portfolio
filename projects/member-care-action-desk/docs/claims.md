# Claims checked for the README

- "Code decides whether a gap exists, and the model only words one message per run." | src/care_desk/agent.py:77 | live page: first action written by the model, the second "standard template"
- "A draft with a listed clinical word is replaced by the template." | src/care_desk/agent.py:51 | tests/test_core.py feeds a draft naming metformin: replaced; a draft naming insulin and asthma passed
- "An action that fails a check is not queued for approval." | src/care_desk/api.py:74 | live page, No consent on file: no Approve button; read decide(): 409 for unqueued ids
- "Each plan has its own rules." | src/care_desk/agent.py:62 | tests/test_api.py: nw-001 under bluepeak returns 404
- "**Gaps:** share of days covered by recent refills against the plan's bar; a missing or old mammogram for women of screening age; and a recent emergency visit with no outpatient follow-up within a week." | src/care_desk/gaps.py:56 | read the code
- "**Record check:** it checks some required fields of five FHIR resource types, not the full standard." | src/care_desk/fhir.py:6 | read the code

## Not run
- ./run.sh serve was not run as printed (it reloads and waits).
- A model call against a local gateway: none here. Model drafts were seen on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
