# Claims checked

- "It does not override a parsed value that passes the checks." | src/tenantproof/spec.py:86 | test_model_cannot_invent_values passed
- "A rationale is dropped if it is over 700 characters or has a number in digits that the facts lack." | src/tenantproof/llm.py:69 | read grounded() and record.write; no gateway run showed the fixed text
- "A blocked run cannot be approved." | src/tenantproof/runs.py:88 | planted network fault: the approve button was disabled; test_api_flow got 409
- "A platform that denies the tenant its own resources fails too." | src/tenantproof/isolation.py:45 | test_deny_everything_fails_the_positive_control passed
- "The limit: the risky request check is a short pattern list, and "make the bucket public" passes it." | src/tenantproof/spec.py:30 | spec.risks on a request with "make the bucket public with owner permissions" found nothing
- "Plants five faults and checks that each fails its own test" | src/tenantproof/platform.py:66 | "Run the offline eval": every row 3 / 3, fields 14 / 14

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
