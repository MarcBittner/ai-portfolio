# Claims

- "**A model fact needs a quote from the message.**" | src/gate/engine.py:66 | POST /api/bad-readings, three claims refused
- "Code checks that the quoted text appears in the message before using it." | src/gate/engine.py:66 | read verify(); tests/test_engine.py invented quote is dropped
- "The limit: that does not prove the quote says what the model claims, so "14 weeks" can pass as 14 months and produce an answer." | src/gate/engine.py:79 | verify() with tenure_months 14 and quote "14 weeks ago": accepted
- "**A disagreement goes to a person.**" | src/gate/engine.py:241 | tests/test_engine.py model_disagreement_goes_to_a_person
- "When a model value passes the quote check and differs from the built-in reader's, no answer is given." | src/gate/engine.py:241 | same test
- "The limit: a fact only the model found has nothing to disagree with, and the specialist step does not compare again." | src/gate/engine.py:237 | stub headcount the reader did not find: answered
- "**The score counts wrong answers.**" | src/gate/evaluate.py:52 | python -m gate.evaluate: wrong_answers empty, gate pass
- "The labelled cases pass when none is answered wrongly and the made-up claims are refused." | src/gate/evaluate.py:52 | python -m gate.evaluate
- "The limit: they test the built-in reader, not the model, and it does not understand "not"." | src/gate/evaluate.py:42 | engine.run of "We are not having a baby, I just want a holiday." was answered as bonding
- "| Pick a request | Six sample messages |" | src/gate/domain.py:44 | live page lists six
- "Specialist entries, shared by all visitors" | src/gate/api.py:20 | read: one module-level list; GET /api/audit takes no user

## Not run

- Nothing from Try it or Run it was skipped. Try it was done on the live demo; Run it in a copy of the folder.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
