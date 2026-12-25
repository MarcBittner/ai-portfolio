# Where the README's claims come from

Each line: the sentence, where the code does it, what was run. The numbers belong to the sample data right after a reset.

- "Under **Hospital group North** the upgrade to 2.8.0 has stopped after batch 36 of 61." | src/upgrader/seed.py:6 | container started, heading read in the browser
- "Building goes on at batch 37 and takes about 15 seconds." | src/upgrader/worker.py:12 | button pressed in the container: log says batch 37, 25 batches at 0.6 seconds, last batch 15 to 16 seconds later
- "To see a crash, press **Kill worker** on the way: **Scores from an unfinished batch** stays 0." | tests/test_api.py:46 | worker killed in the browser and in the test, rows after the checkpoint counted
- "It is refused: 220 patients have an outdated score, because a nightly load landed after their batch was built." | tests/test_upgrade.py:67 | guided path walked in the container, 220 on screen: 217 changed, 3 merged
- "Press **Rebuild** 220 patients, then **Cut over to** 2.8.0 again." | tests/test_upgrade.py:82 | guided path walked in the container; the test shows that only the affected patients change
- "Now 2.8.0 is live, and the customer's own worklist grows from 421 to 590 patients." | src/upgrader/model.py:8 | both counts worked out from the exported records by a separate script with the weights of each release: 421 and 590
- "**A batch and its checkpoint are saved in one transaction.**" | tests/test_upgrade.py:30 | the connection is closed after half a batch is written: table and checkpoint are as before
- "**The cut-over compares fingerprints of the records, not row counts.**" | tests/test_upgrade.py:99 | one corrected value, one deleted record, one late record and one new patient: each stops the cut-over
- "**Loads can commit while the upgrade runs or switches.**" | tests/test_upgrade.py:110 | a load commits between the check and the switch; its refresh waits, then brings the new release up to date
- "**A running worker is recognised by a database lock, not a status field.**" | tests/test_api.py:64 | lock held, then dropped: the state goes from running to stopped
