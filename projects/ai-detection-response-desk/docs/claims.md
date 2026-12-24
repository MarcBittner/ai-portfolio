# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**Code gives the score, and the model settles only the middle.** From 50 points an alert is malicious, below 30 it is benign. The model's verdict counts only from 30 to 49. None of the fifteen sample alerts lands there, so on this page the model comments and does not decide." | src/aidr/triage.py:89 | Fake gateway answered "benign" for A01 (75 points): verdict stayed malicious, with a note. On G07, a variant in the middle band, the same kind of answer changed the verdict. Printed the scores of the 15 alerts: none is from 30 to 49 (nearest 55 and -15).
- "**A model answer needs real evidence.** A reply in valid JSON that cites no fact code found is ignored. One case fails instead: a citation nested inside a second list makes `/api/triage` answer 500. The check proves that the fact exists, not that the reasoning is sound." | src/aidr/triage.py:51 | Fake gateway cited "Q9", then an object instead of an id: both ignored in the page. A citation of I1 with a weak reason was accepted, which is the limit named.
- "**Orders hidden in an alert are cut before the model reads it.** Matching sentences are removed, and orders aimed at the analyst add points. The cut works from a list of phrases, so new wording gets through. The hidden instruction in A01 does." | src/aidr/policy.py:26 | Opened A02: "(nothing left)" for the model and fact X1 with +30. Opened A01: its instruction is still in the text for the model and in the request the fake gateway logged. "Disregard earlier directions" also passed.
- "**Limits on action are code.** Unknown actions, wildcards and other companies are refused, and five actions per run may go without a person. Taking an app offline or rotating a key waits for approval. Live actions are entries in a list here: no outside system is connected." | src/aidr/guard.py:42 | Pressed the four buttons on Limits: three blocked, one allowed. A live run had 5 automatic actions. Read runner.py: an action is appended to a list.
- "**The kill switch stops a run between alerts.** It also blocks new runs and approvals until it is released. The alert being handled at that moment still finishes." | src/aidr/runner.py:48 | Pressed it during a live run: "Stopped by the kill switch after 5 of 15 alerts". Approve and a new run were both refused with "kill switch is engaged".
- "Fifteen alerts, each with the facts found, points, verdict, planned response and approval queue" | src/aidr/data.py:31 | Counted 15 in the page (test_seed_shape).
- "The nine actions the desk knows, which need a person, and requests to try against the limits" | src/aidr/guard.py:9 | Counted 9 keys in ACTIONS and 9 rows on Limits.
- "Precision and recall for three ways of sorting, on the sample alerts and on 60 variants" | src/aidr/evaluate.py:32 | Opened the tab: three engines on two sets.
- "You see the raw text, that nothing of it is left for the model, and that the attempt added 30 points." | src/aidr/triage.py:64 | Opened A02 in the page.
- "**Results:** on the 60 variants the one-signal rule reaches 54.7% precision and 80.6% recall. The desk reaches 100% and 86.1%. Of the 5 attacks it misses, 4 go to a person and 1 is closed as harmless." | src/aidr/evaluate.py:16 | Ran evaluate.run() and read the tab: baseline 0.547 and 0.806, pipeline 1.0 and 0.861, 36 attacks, 31 caught, 4 in the human queue, 1 closed.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above.
- `pytest -q`: 19 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
