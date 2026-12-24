# What was run to check the README

- "Five accounts turn to Verified removed." | src/closeout/engine.py:135 | By hand: 7 accounts, 1 has a single owner, 1 times out, 7 - 2 = 5. The same in the browser
- "The two that need you move to the top" | src/closeout/static/index.html:117 | Browser at 1360 and 390 px: Social publishing, Cloud console, then the removed ones
- "Rotate 3 shared secrets" | src/closeout/engine.py:65 | Counted the list: 3 names. Pressed in the browser: 3 rows change to Rotated
- "Two follow-ups with due dates appear" | src/closeout/engine.py:169 | tests/test_rules.py, and pressed in the browser. With the laptop checked in first there is one
- "Pressing Close ticket earlier is refused, with a list of what is still open." | src/closeout/engine.py:163 | Pressed on the first screen: 11 items, 7 accounts + 3 secrets + 1 laptop lock. Skipping Run offboarding left the lock out before; now it is refused
- "Removed means read again and found empty." | tests/test_rules.py:44 | An app that answers OK and keeps its sessions stays open
- "A timeout means unknown." | tests/test_rules.py:173 | Timed out before and after the removal was sent: both stay unknown until a retry
- "The only owner is replaced before removal." | tests/test_rules.py:53 | Direct removal refused; the leaver, a former id and free text refused as the new owner
- "The vault goes before the shared secrets." | tests/test_rules.py:83 | Pressed Rotate first in the browser: refused
- "one cookie gives each browser its own ticket." | tests/test_api.py:52 | Two browsers at once walked the whole path without touching each other
- "The server keeps the 500 used most recently, in memory only." | src/closeout/api.py:19 | 505 visitors in tests/test_api.py leave 500 tickets
- "After a restart the page says that the ticket was started again." | src/closeout/api.py:53 | Restarted the container under an open page and pressed a button
- "No language model is used." | src/closeout/api.py:9 | Read the imports: no HTTP client in src
