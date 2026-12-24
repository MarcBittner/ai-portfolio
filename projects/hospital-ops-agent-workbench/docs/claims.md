# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "The model does not choose the steps." | projects/hospital-ops-agent-workbench/src/opsbench/engine.py:109 | With a stand-in gateway that gave eight different replies, the outcome and steps of the same request did not change. The request "please send P-104 to cardiology" went to referral on the word "send", so the README names it.
- "The limit is the keywords: the word \"send\" alone is enough to start a referral." | projects/hospital-ops-agent-workbench/src/opsbench/engine.py:72 | "send " is in the tuned keyword list; tried as above.
- "A summary with a new number is dropped." | projects/hospital-ops-agent-workbench/src/opsbench/api.py:28 | Stand-in reply "P-101 is cleared; 47 beds are open." was dropped and the code's wording shown. Break attempts: "P-101 was refused by the payer." and "Forty-seven beds are free for P-101." were kept, so the README names both.
- "A failed step goes to a person." | projects/hospital-ops-agent-workbench/src/opsbench/engine.py:77 | C3 stops at "not cleared", C5 at "payer authorization denied", unknown patient P-999 at the first step; each ends as escalated with no action after it.
- "Two versions of the rules are scored side by side." | projects/hospital-ops-agent-workbench/src/opsbench/evaluate.py:1 | Pressed Run regression: fixed by v2: C8, C11; new regressions: none.
- "The app works without a model." | projects/hospital-ops-agent-workbench/src/opsbench/llm.py:41 | Ran without a gateway: C1, C3, C5, C10 gave the same outcomes, with the note "no model configured: deterministic template used".
- "The first gets 83% right, the tuned one 100%." | projects/hospital-ops-agent-workbench/tests/test_core.py:38 | Pressed the button: v1 83% and 83%, v2 100% and 100%. 10 of 12 is 83%.
- "The rules were tuned on the same 12 requests, so 100% here says little about new wording." | projects/hospital-ops-agent-workbench/src/opsbench/engine.py:70 | The tuned list holds the very words of the two requests the first list missed.
- "**Tests:** 14 tests cover the procedures, the two versions of the rules, the number check and the web calls." | projects/hospital-ops-agent-workbench/tests/test_core.py:5 | pytest -q: 14 passed.

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.
- A real model: none is reachable from here. A local stand-in gateway gave good and bad replies.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
