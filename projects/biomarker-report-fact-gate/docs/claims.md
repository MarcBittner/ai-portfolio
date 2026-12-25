# Claims behind the README

The "Run it" commands were run in a copy of the project on Python 3.13, with port 18731 in place of 8080. The Try it steps were done in Chromium on the live address. The "probe" lines below are direct calls to `check()` and `live.run()` on a local copy.

- "Some status, trend and diagnosis wording is flagged." | src/biomarkerfacts/checker.py:61 | Probe: the two quoted sentences were flagged; the two sentences under Limit raised no finding
- "The member view takes the model's text only when no check fires." | src/biomarkerfacts/live.py:40 | Probe with stand-in replies: a false 500 gave the standard text; an empty reply for Member 5 was passed through
- "The checker is tested on planted faults." | src/biomarkerfacts/gate.py:76 | Live page part 4: 21/21 caught, 0 false alarms
- "It catches 21 of 21 and raises no alarm on the clean reports." | src/biomarkerfacts/gate.py:76 | Same
- "The page counts 4 ungrounded numbers, 4 omitted flags and 10 cases of missing uncertainty." | src/biomarkerfacts/writers.py:51 | Live page, step 1: 1/5 passed, 4, 4, 10
- "In the text box, change 104 to 127 and press Check my edit." | src/biomarkerfacts/data.py:25 | Member 1's previous ApoB is 104. The live run changed the current value to 127; the probe changed 104 to 127 and got the finding

## Not run

Nothing in Try it was left unrun.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
