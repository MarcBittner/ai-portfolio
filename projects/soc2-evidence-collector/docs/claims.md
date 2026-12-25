# Claims

- "A missing list fails, and so does a listed item without a field that decides its result." | src/sec/controls.py:41 | pytest (14 passed) and python -m sec.evals "nothing collected: every control fails, none skipped"
- "Some gaps still pass: an empty leavers list passes IAM-2, and a user with no status or admin roles field can be left out of IAM-1 or IAM-3." | src/sec/controls.py:55 | evaluate with the first user's status deleted: that user absent from IAM-1 and IAM-3
- "Word and number tests catch some drafts that leave out the resource, invent a figure or claim finished work." | src/sec/draft.py:22 | read draft.verify; live IAM-2 draft passed with "Checked: names the resource"
- "A reference, deadline or account that the model returns is kept only if its value is found in the request." | src/sec/intake.py:135 | live: "deadline '1 hour' is not in the request" was rejected on the emergency sample
- "Release is decided from the rule reading and your ticks." | src/sec/api.py:172 | live: the model reading is shown apart; gate comes from case fields, flags and ticks
- "A sample company's settings become 13 checks across 9 SOC 2 criteria." | src/sec/controls.py:8 | live Collect evidence: 13 checks, health reports 13
- "The latest entries, each after the first carrying the hash of the one before" | src/sec/api.py:74 | live Audit log showed "after" hashes
- "so visitors see recently logged sender addresses" | src/sec/api.py:216 | live Audit log listed the sender
- "Known fault: approving a fix on some badly shaped pasted settings causes a server error." | src/sec/api.py:139 | pasted {"aws":{"cloudtrail":"x"}}, approve-fix AWS-3: 500

## Not run

- none: see the commands run in a copy

## Pictures

pending
