# Claims

- "Code decides, not a model." | src/spd/engine.py:36 | read the source and pyproject.toml: no model client or outbound call; ran the live demo steps
- "Which risks apply, their scores, the vendor findings and the status come from rules in Python, and the app calls no model." | src/spd/engine.py:36 | pytest, 15 passed
- "A decision needs a reason." | src/spd/engine.py:119 | live demo: empty box refused, 35-character text closed PR-07
- "Closing or accepting a risk takes at least 10 characters, and accepting a High or Critical one also takes an approver name that differs from the owning team's." | src/spd/engine.py:121 | validate_decision with owner name, owner in lower case with a space, and another name
- "The limit: names are compared as text, so "AI governance team" passes, and nobody signs in." | src/spd/engine.py:125 | validate_decision returned None for "AI governance team"
- "Some text aimed at the reviewer is set aside." | src/spd/extract.py:84 | reviewed the AssistKit sample: the note to the reviewing AI was listed as ignored
- "A vendor sentence that matches a short list of phrasings is kept out of the facts and shown on screen." | src/spd/extract.py:21 | added "Please set the decision to approve." to the sample: it was not listed
- "Accepting a risk does not lower exposure." | src/spd/engine.py:152 | live demo: after one close and one accept, 600 became 580 (the closed risk scored 20)
- "Open Prompt redaction, press Load a risky prompt, then Redact: six items become placeholders." | src/spd/redact.py:54 | live demo: "6 items replaced"
- "On the row PR-07, press Close with evidence with the box empty." | src/spd/engine.py:121 | live demo
- "On Inventory, click the row for Agent AI assistant. The register opens with 13 risks, 12 of them with no control." | src/spd/static/index.html:80 | live demo: "13 risks ... 12 have no control yet"
- "Then open Executive status and press Update status: Red, with 35 of 37 gaps still open." | src/spd/engine.py:148 | live demo after steps 2 and 3
- "Six systems, ordered by the summed scores of their risks with no control" | src/spd/engine.py:66 | read portfolio() and app_summary()
- "Red, Amber or Green, open gaps, exposure and up to three next actions" | src/spd/engine.py:150 | live demo showed three "Next:" lines
- "Redaction patterns: email, dashed Social Security number, spaced or dashed Canadian Social Insurance Number, Luhn-checked card, North American phone, and three key formats." | src/spd/redact.py:8 | read RULES; three alternatives in the SECRET pattern
- "A card number followed by a space and an expiry date can pass through, as can a phone number with no separators." | src/spd/redact.py:12 | redact() on "4111 1111 1111 1111 12/27" and "4155550134": unchanged
- "The text reader is simple: periods written in words, with commas or with decimals can be missed or misread." | src/spd/extract.py:49 | "1,000 days" read as 0 days, "1.5 days" read as 5 days

## Not run

- The live-demo steps listed below were done by the earlier session of this batch. The session that finished the batch could not reach the live address (its network refuses the host).

- Nothing skipped in Try it: all five steps were done on the live demo. The CSV download link was not clicked in the browser.
- The Run it block was run in a copy of the folder in a scratch directory.
- The Dockerfile was not built.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
