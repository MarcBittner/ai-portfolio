# Claims checked for the README

- "Runs finish without error, but the cost objective is burning." | src/docplatform/scorecard.py:44 | the live demo showed success 100.0% and cost 33.8% burning 13.2x.
- "Redelivered messages were written again, so reported savings are too high." | src/docplatform/pipeline.py:104 | diagnosed on the live demo: 146 duplicate rows.
- "Four simulated hours, four objectives and two charts" | src/docplatform/pipeline.py:11 | counted on the live demo.
- "The rules scored on 60 seeded hours" | src/docplatform/evaluate.py:5 | four scenarios times 15 seeds; ran the eval on the live demo.
- "It is rejected if it cites no existing evidence id." | src/docplatform/note.py:16 | read check(); the tests cover it.
- "Where a change is proposed, the server refuses an empty name." | src/docplatform/api.py:98 | pressed Approve with the name empty on the live demo.
- "It counts duplicates from redelivery in the simulator." | src/docplatform/scorecard.py:32 | read slo_table().
- "it passes if each class is diagnosed in at least 14 of 15 hours and each change lowers the burn it targets." | src/docplatform/evaluate.py:29 | ran python -m docplatform.evaluate: exit 0.

## Not run

Nothing in Try it was skipped.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
