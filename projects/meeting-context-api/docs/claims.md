# Claims

- "Each item cites a transcript line." | src/meeting_context/extract.py:62 | live runs showed a "line N" button on every item; validate drops a model item with an unknown line (tests/test_app.py, line 99).
- "Some suggestions are filtered out." | src/meeting_context/extract.py:27 | probe: "Maybe let's go with blue", "What if we agreed: blue" and "Should we? Agreed." gave no decision; "Just a thought, let's go with blue." gave one.
- "The model adds to the rules list." | src/meeting_context/extract.py:138 | probe of validate: "shipping the red light" accepted against "We are not shipping the red light", and a task accepted on a question line.
- "Redaction runs before storage and the model call." | src/meeting_context/api.py:77 | pytest (redaction and prompt tests); probe: a lowercase speaker label, "priya", "Zed" and a +44 number stayed.
- "The model reads the first 60 lines." | src/meeting_context/extract.py:144 | read of the prompt build.
- "A small hard set of indirect phrasing is not part of that bar, and the rules find none of its items." | src/meeting_context/evalset.py:14 | ./run.sh eval: hard set found 0 of 2 decisions and 0 of 2 actions.
- "the core set was written alongside the rules, and tests require 0.9 precision and recall on it." | src/meeting_context/evals.py:6 | ./run.sh test passed, 12 tests.
- "Eval: the core set was written alongside the rules, and tests require 0.9 precision and recall on it." | src/meeting_context/evals.py:6 | ./run.sh test passed, 12 tests.

## Not run

- No step needs a model gateway. The `LLM_GATEWAY_URL` route was not run locally. The live model replied with text that was not valid JSON.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
