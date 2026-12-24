# What was run to check the README

App run locally with `uvicorn exceptions_model.api:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 7 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "Drivers now write new codes, 53 of 60 notes go to the large model, and an "ALARM" appears." | src/exceptions_model/pipeline.py:220 | Pressed the button after shipping: 60 notes, 53 sent to the large model, ALARM at 88%
- "Trains a candidate, lists the ten checks, and ships or rolls back" | src/exceptions_model/pipeline.py:168 | Counted the rows of the gate table: 4 + 3 + 3 = 10
- "Exact copies of the test notes are kept out of training." | src/exceptions_model/pipeline.py:27 | Compared the 96 test notes with the training pool, the reviewed notes and the notes of both days: no exact copy. The page reads 8 copies of test notes removed
- "At the start, the 96 test notes also use other phrasings than the training notes." | src/exceptions_model/data.py:45 | Compared the two lists of phrasings; 8 labels, 4 phrasings, 3 variants = 96
- "The buttons can change that: 14 of the 60 notes in Run a normal day use test phrasings, and Add reviewed notes to training data puts the ones under review into the next training." | src/exceptions_model/data.py:156 | Repeated the draw with its fixed seed: 14 of 60. After shipping, the normal day left 4 notes to review, all with test phrasings, one of them "cust this box is for another route !!"; adding them took the next training from 307 to 323 reviewed rows (pipeline.py:78)
- "A copy with one letter changed is not caught." | src/exceptions_model/pipeline.py:27 | Read: only equal texts are removed
- "Hard cases have their own checks." | src/exceptions_model/pipeline.py:175 | Gate table: one 80% row for each of the three groups; two problems scored 83%
- "Safety words send a note to a person." | src/exceptions_model/model.py:98 | Routed "nobody home and loose dog in yard": person. "pitbull charged at me": not caught by the list, confidence 0.19, waits for the large model
- "Doubtful notes are not guessed." | src/exceptions_model/pipeline.py:102 | Routed "xyzzy": confidence 0.15, not decided. Update day: ALARM at 88%
- "If more than 30% go there in a day, the alarm shows." | src/exceptions_model/pipeline.py:16 | Update day: 88%, ALARM. Normal day: 4 of 60, Within limits
- "A blocked release cannot ship." | src/exceptions_model/pipeline.py:192 | Trained with distill only: button disabled; pytest calls ship directly and gets an error
- "The final test day in step 5 replays the same notes that were just added to the training data, so it shows the loop works, not how well the model copes with new codes." | src/exceptions_model/data.py:145 | Read: fixed seed, so the same 60 notes. In the browser: 14 notes added, then 0 of 60 sent to the large model
- "It first learns from the stand-in's probabilities, then from 307 reviewed notes." | src/exceptions_model/data.py:121 | Read from the page: 307 notes labelled by a person

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
