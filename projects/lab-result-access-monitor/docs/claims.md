# Claims

- "Read the summary line: 553 record accesses become 5 cases." | src/pram/monitor.py:168 | live page and monitor.summary(): 553 events, 5 cases
- "The page shows 55 accesses refused and 0 legitimate ones blocked." | src/pram/monitor.py:164 | ticked all three boxes on the live page
- "**Rules decide what is flagged.**" | src/pram/monitor.py:47 | read monitor.py: no model call; live page lists the cases before any model button is pressed
- "The limit: the weights and signals were written for this made-up log." | src/pram/monitor.py:13 | read monitor.py and seed.py
- "**A reason counts, not the time of day.**" | src/pram/monitor.py:57 | live page: night reads with an on-call page are under Looked odd, was fine
- "The after-hours rule on the same log leaves 116 lines to read and catches 4 of 5 incidents." | src/pram/evaluate.py:16 | python -m pram.evaluate: rows_to_review 116, caught 4
- "**The model's wording is checked.**" | src/pram/explain.py:25 | explain.verify on sample strings; live answer showed the accepted note
- "The limit: numbers written as words and other accusations pass, and a name part inside another word counts." | src/pram/explain.py:27 | verify accepted 'nine hundred records' and 'probably selling the data'
- "A reply of the wrong shape leaves the request unfinished." | src/pram/gateway.py:30 | stub reply {} raised KeyError in the thread; job stayed pending
- "**Controls are tried on the log first.**" | src/pram/monitor.py:143 | replay with each control alone and all three
- "The limit: "legitimate" means a read that no signal flagged, so the count cannot show a mistake the signals share." | src/pram/monitor.py:164 | read replay(): legit_blocked = blocked - flagged
- "**Break-glass:** a reason that starts with `break-glass:` counts as cover, and its text is not judged." | src/pram/monitor.py:57 | read signals()

- "**Data:** generated from a fixed seed: 9 staff and services, 86 patients and 14 days, with planted incidents and look-alikes that were in fact fine." | src/pram/monitor.py:168 | monitor.summary() returned staff 9, patients 86
- "**Signals:** a bulk export and a service account outside its scope are flagged even with an assignment." | src/pram/monitor.py:50 | read signals(): both checks run before the assignment test
- "Ticked alone, the export limit allows 15 patient records in an hour." | src/pram/monitor.py:157 | replay bulk alone: 46 exports, 31 refused

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a fresh copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
