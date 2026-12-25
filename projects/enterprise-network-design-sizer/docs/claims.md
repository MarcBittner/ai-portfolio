# Claims

- "It reads READY TO QUOTE, with 18 access points, 8 access switches and a hardware total of $73,380." | src/sizer/design.py:151 | pressed Generate design in a local Chromium: 18, 8, $73,380, ready
- "Code decides the design." | src/sizer/api.py:85 | read build() and llm.py: no model reply reaches the design
- "Items come from phrase matching, at the first note line that matches, so a need worded another way is missed." | src/sizer/discover.py:49 | read extract(): one regex per rule, break at the first hit
- "A reply with a digit group that is not in the computed facts, or over 500 characters, gives way to a fixed template." | src/sizer/llm.py:33 | stand-in server replied 999: template; grounded() of 501 characters: False
- "Commas and points split a number, so a new decimal made of known digits passes and a correct "73,380" is rejected." | src/sizer/llm.py:29 | the second reader faked both replies
- "Numbers in words and misused numbers pass too." | src/sizer/llm.py:33 | grounded("twelve hundred 3 3", "3") returned True
- "The line under a rejected summary still starts with "Written by the model"." | src/sizer/static/index.html:110 | read the line that writes it; the rejected reply keeps the model's tier
- "A model's answer is rejected if it holds none of their ids, after spaces and hyphens are read as underscores." | src/sizer/llm.py:80 | test_opinion_agrees_differs_and_rejects: "the sun" rejected; the second reader got "security compliance" accepted
- "The app takes the first type in its own list that the reply mentions, so "not reliability" counts as reliability." | src/sizer/llm.py:80 | stand-in replied "not reliability, cost_commercial": reliability
- "A failed check marks the design blocked." | src/sizer/design.py:151 | ran every planted defect on the clinic design: all blocked (tests/test_design.py)
- "There are seven checks, and the materials list is still shown." | src/sizer/design.py:149 | pressed Generate design for the clinics: blocked, with bill of materials
- "They mostly test the sizing code's own output, so with the built-in data the address check is the one that fails." | src/sizer/design.py:202 | built all three customers: the only fail is addressing
- "The sign-in check, run when the notes ask for 802.1X, counts RADIUS servers without testing the fallback." | src/sizer/design.py:228 | read validate(): len(radius) >= 2 when dot1x is on
- "The locked clinic keeps its subnet." | src/sizer/design.py:257 | pressed Apply fix and regenerate: only river/staff renumbered
- "This holds for the button: the API also accepts a new subnet for the locked one." | src/sizer/api.py:43 | built with renumber lake/staff: ready, locked subnet moved
- "Switches are the cheapest of three models that fits the ports plus 25% spare and keeps power draw within 90% of the budget." | src/sizer/design.py:59 | read pick_switches(); tests pass
- "Eval: 10 labelled note lines, three unchanged designs, 23 planted defects, hand-worked access point counts for seven floors, and the fix applied to the blocked design." | src/sizer/evaluate.py:30 | ran python -m sizer.evaluate: PASS, 10/10, 23/23
- "Tests: 28, run with pytest." | tests/test_design.py:6 | pytest: 28 passed

## Not run

- The live address was not opened: this session's network refuses the host. The Try it steps were done on a local copy with no model server; the model cases were run against a stand-in server through the API.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
