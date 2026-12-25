# Claims and how each was checked

- "Under **Causes**, four findings sit under one change, a storage rollout." | src/aedm/library.py:53 | live page: Nov 23 showed CHG-418 with 4 findings
- "Code decides what passes." | src/aedm/engine.py:14 | .venv/bin/pytest -q (13 passed; test_missing_field_fails)
- "Limit: the four weekly snapshots are generated in code, not collected from a cloud." | src/aedm/library.py:47 | read the code
- "It is rejected if it brackets no control id, puts a control id from outside the facts in square brackets, has a digit string not found in them, or uses "all", "every", "fully" or "always". It also needs a word such as "fails" or "not" when something fails." | src/aedm/draft.py:71 | called verify_answer: "One fails [C07]." and "All fine, fails none [C03]." rejected, "Encryption passes [C03]." rejected
- "Limit: the check looks at words, so "No bucket fails [C03]" would pass." | src/aedm/draft.py:71 | called verify_answer with that sentence: accepted
- "The model's step is rejected for more than 30 words, square brackets, digits the code did not give it, no mention of the team's first word, or the words "decrypt" or "disable"." | src/aedm/draft.py:55 | called verify_note: decrypt and "77 days" rejected; pytest test_verifiers
- "Limit: a harmful step in other words, such as "remove encryption", passes." | src/aedm/draft.py:13 | called verify_note with "Platform should remove encryption from the buckets.": accepted
- "Questions with certain words skip the model." | src/aedm/engine.py:6 | live page: the FedRAMP question showed the fixed reply and no model wording; "certified" gave kind authorization
- "Limit: it is a word list, so a question about an "ATO" is treated as an ordinary request." | src/aedm/engine.py:6 | request_plan with "Do you hold a FedRAMP ATO for S3 buckets?" returned evidence for C03 and C04
- "**Limits:** there is no database." | src/aedm/api.py:15 | read the code

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, run over HTTP, without clicking the page.
- All Try it steps were run on the live address. The uvicorn command was not started on its own; the venv, install and pytest commands were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
