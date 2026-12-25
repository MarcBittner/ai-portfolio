# Claims checked for the README

- "Status, completeness, correctness, freshness and extractor version of four sources" | src/collector/sources.py:33 | live page: four rows with those columns
- "The four sources are a web page, a JSON API, an XML feed and a CSV export." | src/collector/sources.py:33 | live page sources table
- "Four sources against seven kinds of upstream change, using the rules writer" | src/collector/evaluate.py:40 | python -m collector.evaluate: 28/28
- "A model only proposes a column mapping." | src/collector/repair.py:56 | live page: the model's incomplete mapping was discarded and the rules writer's used
- "It is asked only when a failed batch has every row fetched but changed column names, and its answer must name five different real columns." | src/collector/repair.py:64 | tests/test_collector.py feeds unknown columns: discarded
- "A batch that fails a check loads no rows." | src/collector/pipeline.py:175 | pressed button 1: held sources show 67% complete, nothing new loaded
- "The limit: up to a fifth of the overlapping records may differ and still pass, and new records are not compared with any held record." | src/collector/pipeline.py:139 | altered one held value: batch passed with 7 of 8 agree; divided only the new rows by 1000: passed
- "A new extractor needs an approval." | src/collector/pipeline.py:196 | POST /api/approve without a proposal returns 409 (tests)
- "The server runs the checks again on the newest held batch before it accepts one." | src/collector/pipeline.py:202 | tests/test_collector.py approves the old extractor: ValueError
- "**Data:** each source shows a sliding window of 12 records that gains 4 each cycle, so fetches overlap." | src/collector/sources.py:16 | read the code
- "- **Sessions:** the server keeps 100, and a restart clears them." | src/collector/api.py:18 | read the code
- "**Eval:** 28 cases." | src/collector/evaluate.py:40 | python -m collector.evaluate: total 28/28

## Not run
- A model call against a local gateway: none here. Step 2 was run on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
