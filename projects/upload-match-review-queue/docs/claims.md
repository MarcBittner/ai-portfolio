# Claims checked

- "A person decides each match." | src/reviewqueue/pipeline.py:207 | live step 2: decision without claim refused; pytest
- "The model only rewords a note." | src/reviewqueue/note.py:54 | stubbed checks; "Please remove" passed the filter
- "One claim holds an item." | src/reviewqueue/pipeline.py:191 | live step 3: second reviewer refused
- "The chain check finds a plain edit." | src/reviewqueue/pipeline.py:72 | live step 5: edited entry found; a cut-off log verified as intact; recomputed hashes also pass
- "Missed edits are reported." | src/reviewqueue/evalset.py:14 | ran the eval: cropped 0 of 60, mirrored 0 of 60, unlisted 2 of 300
- "The server refuses a decision without a live claim or a written reason of 8 characters." | src/reviewqueue/pipeline.py:216 | read; live refusal
- "up to four attempts per run, with waits of at least 2, 4 and 8 simulated seconds" | src/reviewqueue/pipeline.py:154 | live: outage row gave up after 4 attempts
- "a valid delivery that reuses a sender and key is ignored, even if its content differs" | src/reviewqueue/pipeline.py:109 | resubmitted a seen key with another seed: ignored
- "At most 100 workspaces are kept." | src/reviewqueue/api.py:33 | read
- "A gateway reply of an unexpected shape can fail the note request." | src/reviewqueue/note.py:25 | stubbed null content: AttributeError

## Not run

- The git clone line. Docker was not used. The other commands ran on a copy.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
