# What backs the README

Each line: the sentence, where the code is, what was run.

- "The model does not do the arithmetic." | src/advisorygate/assist.py:21 | pytest (7 passed); browser walk shows 9.7 for Alder; tried a draft with "19.7": it passes, so the limit is stated
- "Permissions apply before the prompt is built." | src/advisorygate/contract.py:47 | drafted as each user and read the prompt sent to a fake gateway; typed a tax id into a note: it went through, so the limit is stated
- "A note that reads like an instruction is held back." | src/advisorygate/assist.py:80 | browser walk with Cedar; a reworded instruction was not caught, so the limit is stated
- "Code reads each draft before you do." | src/advisorygate/assist.py:91 | fake gateway returned a promise of growth: rejected and replaced; "5 million dollars" passed, so the limit is stated
- "Switching off a control turns the gate to Hold." | src/advisorygate/gate.py:62 | ran the gate with each control off: 13, 11 and 8 of 14 cases pass; pytest test_each_control_is_load_bearing
- "The letter says equity is 9.7 points above its target." | src/advisorygate/assist.py:35 | browser walk as Advisor North with Alder

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- A real language model: a fake gateway was used for the pass and the reject case. The browser walk used the template.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
