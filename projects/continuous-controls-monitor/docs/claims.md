# Claims

- "Code decides every result." | src/gct/engine.py:48 | tests passed; live run
- "Fixed rules compute each pass, fail and verdict, and a missing setting counts as a failure." | src/gct/engine.py:11 | test_missing_field_fails_and_selftest_all_ok; live Test the tests
- "Drafts are checked before the page shows them." | src/gct/static/index.html:74 | read modelBox: text shown only when the check passed
- "The check rejects a figure whose digits appear nowhere in the facts, and a fix note without the resource name." | src/gct/draft.py:58 | test_verifiers_reject_invented_and_overstated_text
- "Some wrong figures get through, and it cannot judge meaning: a note saying SSH is not open passed on the live demo." | src/gct/draft.py:72 | live page Draft fix note with model
- "Words such as "all" or "every" are rejected, as is a plain opening yes, no or partly that differs from the computed verdict." | src/gct/draft.py:87 | tests; read verify_answer
- "A sentence that says "everything is encrypted" still passes if the draft also names a failure." | src/gct/draft.py:12 | called verify_answer with that sentence
- "Some questions never reach a model." | src/gct/draft.py:42 | live FedRAMP question
- "The word list is short, so other wording, such as "audited", is not caught." | src/gct/draft.py:13 | "Are you SOC 2 audited?" was planned as evidence
- "A waiver covers one test on one resource." | src/gct/engine.py:44 | waiver test; live waive
- "The demo's date is fixed, so a waiver made in the app does not run out, and anyone can make one." | src/gct/engine.py:6 | read AS_OF and the waive route
- "The log counts 10 failures in 22 checks and ends with exit code 1." | src/gct/engine.py:64 | live page
- "The gate runs again with 9 blocking failures" | src/gct/engine.py:48 | live page
- "every visitor sees the same audit log." | src/gct/api.py:198 | read the route
- "No key is needed, and without a gateway the plain answers still work." | src/gct/api.py:110 | tests with a failing gateway

## Not run

- The model was not reached from a local run; drafting was tried on the live address only.

## Pictures

- Pending, added later by script.

## Unsure

- The live model answered from a fallback tier in a few milliseconds, which looks like a cached reply.
