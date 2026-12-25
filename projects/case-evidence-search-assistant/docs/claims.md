# Claims checked for the README

- "A shown answer points to text that is on the page." | src/casefile/answer.py:127 | pytest test_every_claim_cites_text_on_the_page passed; a stand-in model quoting "the" with the sentence "Atlas Freight owns it." was shown as written
- "Without a model, a weak word match gives \"Not found\"." | src/casefile/answer.py:62 | asked "When did the alarm company call?": it returned the trigger passages; "Who killed the watchman?" gave Not found
- "Some identifiers are masked before indexing." | src/casefile/index.py:36 | redact() left "512 44 9087", "DOB: 04/09/1971" and a lower case address unchanged
- "A corrected figure is flagged." | src/casefile/index.py:105 | pressed the first question on the live demo: the 21:40 passage was marked and listed second
- "The log is hash-chained." | src/casefile/store.py:48 | pytest test_audit_chain_detects_tampering passed; read verify_chain(), which has no expected length or head
- "When did the alarm company call?" | src/casefile/answer.py:62 | ran it: two trigger passages came back, not the 21:49 call
- "the question, up to six masked passages and the visitor's address are sent out." | src/casefile/answer.py:79 | read _model() and chat()
- "eight invented documents are written into the code." | src/casefile/corpus.py:18 | /health on the live demo reported 8 documents

## Not run

- `.venv/bin/uvicorn` on port 8080: the server ran on another port with the same command.
- The model option against a real model: a stand-in was used.

## Pictures

pending

## Unsure

nothing
