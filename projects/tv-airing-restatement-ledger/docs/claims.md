# What backs the README

- "The sent report says $21,780, the ledger now says $21,190, and the table names the messages in between." | tests/test_desk.py:21 | hand sum in the test; page opened
- "A pipeline where the last file overwrites the others would add $950." | tests/test_desk.py:30 | `pytest -q`; pressed in the page
- "The missing log clears the hold." | tests/test_desk.py:38 | `pytest -q`; pressed in the page
- "Send corrected report now files version 2, and version 1 stays as it was sent." | tests/test_desk.py:72 | `pytest -q`; sent in the page, then compared with version 1
- "The ledger ends at one result." | tests/test_desk.py:85 | 60 shuffled orders in the test, 100 in the page
- "Overwriting ends at many." | tests/test_desk.py:85 | 32 different totals from 100 orders in the page
- "400 messages, 1,500 logged spots and 200 KB per copy, unreadable lines included in the 400." | src/airledger/store.py:13 | `pytest -q`; 29,000 unreadable lines pasted into a container with 128 MB
