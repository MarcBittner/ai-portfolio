# Claims

- "A cited job needs a passing record." | src/trustgate/gate.py:36 | verified the never-ran ticket: C2 failed
- "A failed check resets that kind of work to zero." | src/trustgate/gate.py:72 | Helm went 4 to 0 and the next good change needed review
- "Terraform module and mesh tickets never merge alone." | src/trustgate/gate.py:7 | test_terraform_never_merges_alone passed
- "One that passes waits for a person, and one that fails is rejected." | src/trustgate/gate.py:70 | pubsub needed review; spanner and mtls rejected
- "The model writes the note and nothing else." | src/trustgate/narrate.py:16 | test_bad_model_note_is_discarded passed; read problem()
- "At the bottom, a table shows that merging on a green pipeline alone would ship all five harmful changes." | src/trustgate/evaluate.py:17 | page said 5 of 5, these checks 0; python -m trustgate.evaluate 8/8
- "Pick the first ticket again and verify. The same good change now needs a person." | src/trustgate/gate.py:76 | NEEDS REVIEW with 0 of 3
- "The same good change now needs a person." | src/trustgate/gate.py:76 | NEEDS REVIEW with 0 of 3

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy. The repository holds no address for this project and `scripts/not-live-demos.txt` lists it as taken down on 2026-12-20; the address follows the pattern of other projects and may not answer.
- With a real model: none was available. The tests use a stub.

## Pictures

- `main.webp` and `after.webp` are pending.

## Unsure

- That the live address is up.
