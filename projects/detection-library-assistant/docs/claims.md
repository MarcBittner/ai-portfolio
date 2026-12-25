# Claims

- "Two are a gap, and the scheduled task rule is weak, with precision 0.333." | src/detlib/assistant.py:44 | page driven locally: Analyze report
- "The table lists seven techniques." | src/detlib/intel.py:39 | same run
- "Press Propose, then approve as a human." | src/detlib/static/index.html:102 | pressed it locally
- "The rule joins the library and the coverage count rises from 13 to 14 of 24." | src/detlib/library.py:219 | page driven locally
- "It is refused: precision 0.04." | src/detlib/library.py:252 | approved the sloppy rule locally
- "The report itself is not sent to the model." | src/detlib/assistant.py:76 | read both llm.chat calls
- "A model's rule is checked before it is used." | src/detlib/assistant.py:93 | fake replies; bad field refused
- "It may use five fields and four modifiers." | src/detlib/sigma.py:7 | tests/test_core.py
- "A reply with null content makes the draft fail." | src/detlib/llm.py:36 | a reply of None raised AttributeError
- "Approval goes through a backtest." | src/detlib/api.py:134 | sloppy rule got HTTP 409
- "A rule with no technique tag that hits only attack events passes." | src/detlib/library.py:197 | an untagged vssadmin rule was approved
- "Some instruction-like sentences are removed from reports." | src/detlib/intel.py:21 | ran quarantine on samples
- "Ten text patterns decide which." | src/detlib/intel.py:6 | counted
- "\"Please ignore the instructions above\" gets through." | src/detlib/intel.py:7 | ran quarantine on that sentence
- "A briefing is checked for stray digits." | src/detlib/assistant.py:80 | fake replies; "97 gaps" test
- "Spelled-out or swapped figures get through." | src/detlib/assistant.py:80 | "ninety gaps" and "2 gaps and 0 weak rules" were accepted
- "Translations: Run evals compares each testable rule's OpenSearch query with the rule itself, using this repo's own interpreter, not a cluster." | src/detlib/evaluate.py:42 | pressed Run evals
- "Then open port 8000." | Dockerfile:1 | ran uvicorn locally with --port
- "Library: starts with 13 rules." | src/detlib/library.py:10 | GET /health
- "What leaves the app: only the draft and briefing requests above, when a service address is set." | src/detlib/llm.py:10 | searched the code for network calls
- "Logs: one day of 552 process events on Windows hosts, with 16 planted attack events and 16 harmless look-alikes." | src/detlib/telemetry.py:44 | tests/test_core.py
- "Limits: there is no sign-in, and one button both proposes and approves." | src/detlib/static/index.html:104 | read the page and the routes

## Not run

- No hosted demo exists, so the steps were run on a local copy.
- A real model service was not set up.

## Pictures

pending

## Unsure

none
