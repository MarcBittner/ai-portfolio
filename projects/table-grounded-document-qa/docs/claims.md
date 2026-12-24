# Claims in the README and what backs them

- "Table answers mark their cells." | src/docqa/qa.py:74 | tests/test_app.py; asked for "the average Q1 revenue at Oakmere" and "in 2019": both returned the one Q1 cell, which the README says
- "With no match, it declines." | src/docqa/qa.py:36 | tests/test_app.py; "Total Q1 revenue at Atlantis?" returned the grand total, which the README says
- "The trained model has one small job." | src/docqa/roles.py:101 | rebuilt the model and the benchmark here
- "The known misses are on the page." | src/docqa/bench.py:16 | read off the benchmark: reworded row name 0 of 40 for both layout readings in both sets
- "On restyled reports the model got 25 of 40 totals right and the rules got none." | src/docqa/bench.py:50 | the benchmark built here: totals row, restyled set, 0 and 25 of 40
- "**Plain text** says 908, which is wrong." | src/docqa/api.py:21 | read off the page as it opens
- "**Layout + rules** and **Layout + PyTorch** say 908,000, and the cell is boxed on the page." | src/docqa/tables.py:114 | read off the page as it opens
- "Two cells are boxed, and the steps show the subtraction and the step from thousands to dollars: 32,000." | src/docqa/qa.py:128 | clicked through on a local copy
- "The small trained model finds it: 9,311,000." | src/docqa/api.py:22 | clicked through on a local copy
- "Both layout readings say 693,000." | src/docqa/qa.py:97 | downloaded the first PDF, uploaded it and asked

## Not run

- Try it on the live address: this machine's network refuses it. The steps were clicked through on a local copy.
- `docker build`: the PyTorch download address in the Dockerfile was not reachable, so the README gives the commands without Docker.
- The smaller CPU version of PyTorch from `ci.sh`: same address. The default version was installed instead.

## Pictures

Both pending, taken later by a script.

- `docs/main.webp`: the page as it opens, with the three answers and the boxed cell on page 2.
- `docs/after.webp`: step 2, the two boxed cells and the steps under Layout + PyTorch.
