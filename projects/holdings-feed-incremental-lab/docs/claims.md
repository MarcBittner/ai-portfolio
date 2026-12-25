# Claims

- "One curated row per portfolio and security." | src/lab/pipeline.py:15 | PRIMARY KEY (portfolio, security_id); live Load 1, 2, 3, Replay 2: replay line 0 inserted, 0 updated
- "The curated table has that pair as its primary key, so replaying a file does not add a second position." | src/lab/pipeline.py:15 | live replay of batch 2: 0 inserted; test_replay_is_idempotent passed
- "Bad rows are kept, not dropped." | src/lab/pipeline.py:60 | live: four rows in quarantine after batches 1 and 2
- "Old files do not undo new ones." | src/lab/pipeline.py:85 | test_replay_after_a_newer_batch_keeps_newer_values passed; second reader loaded 3 then 1: older rows counted unchanged
- "The quarantine table lists four bad rows, each with the rule that stopped it." | src/lab/feeds.py:32 | live Reset, batch 1, batch 2: missing_price, negative_quantity, price_outlier, unknown_security
- "The run log counts one duplicate." | src/lab/feeds.py:35 | live batch 2 row: duplicates 1
- "Both load styles give the same curated result. The page reports 51 rows scanned for the incremental one and 86 for a full refresh, without counting the curated rows the incremental load compares against." | src/lab/pipeline.py:161 | live Pipeline review: yes; 86 (17 + 33 + 36) against 51 (17 + 16 + 18)
- "Runs the three files both ways and prints four written recommendations" | src/lab/pipeline.py:169 | live Pipeline review printed four lines
- "The limit: the load does not catch two different quantities for the same pair inside one file." | src/lab/pipeline.py:68 | batch 1 plus a second quantity for one pair: applied, inserted 18, quarantined 1

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
