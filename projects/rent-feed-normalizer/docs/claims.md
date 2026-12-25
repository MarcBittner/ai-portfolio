# Claims

- "**The bad sample rows are kept with a reason.**" | src/rentfeed/pipeline.py:30 | live walk: five refused rows listed
- "Each is stored with the feed, line and original values." | src/rentfeed/pipeline.py:32 | read run()
- "The limit: some other malformed input stops the load." | src/rentfeed/api.py:51 | read rejects()
- "**Rows are matched by property and unit number.**" | src/rentfeed/pipeline.py:45 | pytest test_unit_ids_match_across_vendors
- "So 0101 and 101 are one unit." | src/rentfeed/normalize.py:39 | pytest
- "The limit: unit numbers written another way can fail to match." | src/rentfeed/normalize.py:39 | read unit_id
- "**An older date does not overwrite a newer one.**" | src/rentfeed/pipeline.py:54 | live walk: four rows older and skipped
- "The limit: two different rows with the same date leave whichever loads last." | src/rentfeed/pipeline.py:54 | read run()
- "**The table has its own checks.**" | src/rentfeed/db.py:9 | read SCHEMA
- "It rejects a zero or negative number as a rent, and a status outside its list." | src/rentfeed/db.py:10 | second reader: direct inserts of 0 and -1 refused
- "The limit: it does not check that a rent is sensible." | src/rentfeed/db.py:9 | read SCHEMA
- "Six units go in and two rows are refused, each with a reason." | src/rentfeed/feeds.py:10 | live walk
- "Runs a CSV file, a JSON list or a pipe file through the same rules" | src/rentfeed/feeds.py:92 | live walk
- "Nothing is inserted or updated." | src/rentfeed/pipeline.py:45 | live walk of Run all three again

## Not run

- All Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.
