# Claims

- "A field the rule reader finds in your words beats the model." | src/dbplatform/spec.py:128 | live Try it step 1: rows marked request; merge() code read
- "The model only fills fields the reader did not find, and a public exposure suggested by the model is ignored." | src/dbplatform/spec.py:131 | merge() read; pytest 11 passed
- "Code gives the verdict, not the model." | src/dbplatform/policy.py:28 | live: risky sample blocked on three rules
- "Public exposure, fewer than three production replicas and too little capacity are blocked by ordinary functions." | src/dbplatform/policy.py:30 | live: risky sample blocked on all three
- "An approval is tied to the files you reviewed." | src/dbplatform/api.py:87 | pytest test_apply_gates: stale plan_id answers 409
- "The apply call carries a hash of the three files and is refused if the files would now differ." | src/dbplatform/render.py:70 | pytest test_apply_gates
- "An explanation is checked before it is shown." | src/dbplatform/llm.py:80 | llm.explain read; pytest test_model_replies_are_checked
- "A model explanation that is over 600 characters, or has a run of digits not found in the facts, is replaced with fixed text." | src/dbplatform/llm.py:71 | llm.py read; reader stubs: 601 characters and an unknown number gave fixed text

## Not run

- Nothing: all five Try it steps were pressed on the live address; install, tests and eval ran locally (11 passed, 28/35).

## Pictures

- pending

## Unsure

- none
