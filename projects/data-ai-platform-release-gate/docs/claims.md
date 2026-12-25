# Claims

- "It says FAIL, with 1137 duplicate readings and a 26.4 s recovery against a 26 s target." | src/release_gate/replay.py:36 | live page drill on the draft
- "3 of 5 pass." | src/release_gate/assistant.py:47 | live page assistant tests on the draft
- "It is blocked by the two failing runs and four high findings." | src/release_gate/gate.py:19 | live page: replay, tests, SEC-01, 02, 05, 06
- "A pass counts for the settings it was run on." | src/release_gate/gate.py:17 | pytest test_template_reaches_prod_only_with_evidence_for_this_version
- "Results come from the server." | src/release_gate/gate.py:19 | read gate.promote
- "A high finding blocks staging, and an open finding of either severity blocks prod." | src/release_gate/gate.py:22 | live page: medium finding passed staging, blocked prod
- "The limit: fix-by dates are counted from today at each review (high 5 days, medium 15), so none becomes overdue." | src/release_gate/controls.py:5 | read findings(): due is today plus days
- "Product and team names start with a letter and are 3 to 31 lowercase letters, digits or dashes." | src/release_gate/spec.py:12 | read the field pattern; second reader got 422 for ab, 1ab and 32 letters

## Not run

- The Dockerfile was not built. The tests were run with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
