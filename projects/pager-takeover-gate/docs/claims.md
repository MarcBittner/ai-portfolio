# Where the README's claims come from

- "The alarm watched the total, which peaked at 5.83 % and needed more than 10 %." | src/pagergate/replay.py:130 | errors and requests of the four site groups added up over each 15 minutes of INC-2107 with a separate loop: highest share 5.83 %
- "The incident now pages after 3 minutes." | tests/test_api.py:71 | the guided path in a browser; by hand: the 10-minute errors of the group west are 6, 17, 26 in the first three minutes, and the limit is 24
- "**The replay decides, not the model.**" | src/pagergate/suggest.py:64 | tests/test_suggest.py with seven bad answers, and a container with a gateway that answers nonsense
- "It works without a model." | src/pagergate/suggest.py:51 | containers without an address, with a dead address, with one that answers 500 and with one that hangs: a rule answered each time, at most 29 seconds later
- "No resident tag in an alert." | src/pagergate/replay.py:150 | tests/test_hostile_input.py and tests/test_suggest.py: grouping, filter and message
