# Claims

- "A question that matches none is declined, and keyword matching can pick the wrong claim." | src/sealed/ask.py:41 | read route(); live SOC 2 question declined
- "Most of its longer words have to appear in the evidence." | src/sealed/ask.py:51 | read grounded()
- "A false sentence can still pass." | src/sealed/ask.py:60 | read grounded(): word overlap only
- "The name is typed text and is not checked against anyone." | src/sealed/installer.py:167 | read install(): only empty names refused
- "The task's data has to be listed as allowed to leave, with the partner's own key and an allowlisted address." | src/sealed/installer.py:106 | read findings(); live scenario 4 failed one check
- "The page opens on a pharma partner with the installer's defaults: 7 of 9 checks fail." | src/sealed/scenarios.py:16 | live page
- "Nine checks on an editable partner file, with a suggested fix for each failure" | src/sealed/installer.py:11 | live page
- "Six invented environments, among them an altered bundle and a small GPU" | src/sealed/scenarios.py:16 | live page
- "Five claims built from evidence rows and signed" | src/sealed/report.py:19 | live page
- "Checks the rules against hand-written answer keys" | src/sealed/evaluate.py:10 | live page: regression gate PASS

## Not run

None. The five Try it steps were run on the live address with Chromium; tests (22 passed) and the eval were run on this machine.

## Pictures

Pending.

## Unsure

Nothing.
