# Claims behind the README

App runs used the "Run it" commands on Python 3.13, driven in a local Chromium. Model runs used a local stand-in gateway with fixed replies.

- "A number that is not in the lab results blocks the report." | src/biomarkerfacts/checker.py:54 | Changed 112 to 127 in the text box: "127 is not a value, prior value or reference bound in the panel". Attempts to break it: value and previous value swapped, and a number in words, gave no finding, which is the stated limit
- "Status, trend and diagnosis wording are checked by code." | src/biomarkerfacts/checker.py:45 | Confident writer: 4 wrong trend, 5 overclaim. Attempts to break it: the three quoted sentences gave no finding, which is the stated limit
- "A model's report is shown only if the checks pass." | src/biomarkerfacts/live.py:29 | Stand-in reply "Your ApoB is 500 mg/dL.": two findings, standard text shipped
- "A test reply with a false value of 500 was blocked, and the standard text was shown." | tests/test_api.py:39 | Same run as the line above
- "A writer with one failed check is refused." | src/biomarkerfacts/gate.py:25 | Promote on the confident writer: refused, production writer unchanged
- "The checker is tested on planted faults." | src/biomarkerfacts/gate.py:76 | See the next line
- "It finds 21 of 21 and raises no alarm on the clean reports." | src/biomarkerfacts/gate.py:76 | Page part 4: "21/21 seeded faults caught", 0 false alarms
- "The page counts 4 invented numbers, 4 results left out, and 10 edge results stated without caution." | src/biomarkerfacts/writers.py:51 | Pressed the button: 1/5 passed, 4 ungrounded number, 4 omitted flag, 10 missing uncertainty
- "the current production writer is one value in memory, shared by all visitors until **Reset production** or a restart." | src/biomarkerfacts/api.py:18 | Read the code: one module-level value, no session

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.
- A real language model: a stand-in gateway with fixed replies was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
