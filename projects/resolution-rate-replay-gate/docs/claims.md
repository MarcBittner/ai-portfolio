# Claims in the README and what was run

- "The live agent closes 47% of tickets, but only 27% correctly, and sends $72.97 wrongly." | src/replaygate/gate.py:32 | counted by hand from data.py: 7 of 15 closed, 4 of 15 correct, 19.99 + 12.99 + 39.99 = 72.97; page and README step walked in a browser against the container
- "It now closes 80% of tickets, above the 70% target." | tests/test_rules.py:41 | pytest; 12 of 15 by hand
- "Only 47% are closed correctly, and $174.96 is sent wrongly." | tests/test_rules.py:42 | pytest; 19.99 + 12.99 + 39.99 + 89.00 + 12.99 = 174.96 by hand
- "The agent closes 73% of tickets, all of them correctly, and sends $0.00 wrongly." | tests/test_rules.py:55 | pytest; 11 of 15 closed and 11 of 15 correct on the page
- "Five settings an engineer can switch, with buttons for the shortcut and for the four fixes" | src/replaygate/static/index.html:34 | counted five boxes; page and README step walked in a browser against the container
- "The limit: 15 tickets are far too few for a real decision." | src/replaygate/data.py:25 | counted the list: 15 tickets
- "**A closed ticket counts only if it matches the agreed outcome.**" | src/replaygate/gate.py:11 | pytest: the shortcut closes more tickets, and wrong ones stay out of the correct rate
- "**The server replays the tickets again before a change goes live.**" | src/replaygate/api.py:46 | sent a publish request with failing settings straight to the server: 409, version unchanged
- "**A change is refused if it breaks a ticket the live version gets right.**" | tests/test_rules.py:47 | pytest; the shortcut was also refused after version 2 was live, naming five tickets
- "A reply with a number that is not in the facts, or a refund claim the rules do not recognise as honest, is replaced by a fixed reply." | tests/test_rules.py:105 | pytest with 13 bad drafts and 4 honest ones; a fake model server that promised a refund
