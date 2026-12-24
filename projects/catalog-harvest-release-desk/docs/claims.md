# Claims and how each was checked

The 36 and the match score were also worked out by hand. The score for pa.mars.0046.v2: 4 of 6 title words are shared,
so 55 x 4/6 = 36.7, plus 25 (file), 10 (period) and 10 (area) is 81.7, held at 79 because the digits differ.

- "Without a DOI on both, a new identifier whose title has different digits is never matched without a person." | src/harvestdesk/rules.py:179 | pytest -q tests/test_rules.py -k revision_number
- "Runs the same rules on two `data.json` files you paste. Nothing is stored" | src/harvestdesk/service.py:315 | pytest -q tests/test_api.py -k not_stored: the board is the same before and after
- "Nothing is stored" | tests/test_api.py:165 | pytest -q tests/test_api.py -k not_stored
- "The Earth observation archive sent 60 of 96 records." | tests/test_api.py:45 | pytest -q -k short_read; POST /api/reset, GET /api/sources/earth on the container
- "A plain sync removes 36 datasets." | tests/test_api.py:45 | worked by hand: EO-0050 and EO-0062 to EO-0096 are not in the first three pages, 1 + 35 = 36
- "This desk removes 0." | tests/test_api.py:45 | pytest -q -k short_read
- "One dataset is removed after two nights missing, another waits." | tests/test_api.py:51 | pytest -q -k short_read
- "Press Publish 6 changes." | tests/test_api.py:45 | counts: 1 removed, 3 updated, 2 added, on the container
- "13 datasets look deleted, but 11 only changed identifier." | tests/test_api.py:58 | Reset, then Planetary science archive on the container
- "Then press Publish 13 changes, or 14 if you approved." | tests/test_api.py:67 | both answers posted to the container, publishable read back
- "It exits 0 when the harvest can go out as is, 3 when someone should look, 2 when a file cannot be read." | tests/test_api.py:195 | pytest -q -k pipeline_step; the Run it commands, exit 0
- "Limits: 500 datasets and 1,000,000 characters in each box." | src/harvestdesk/service.py:9 | 501 rows and 1,000,001 characters posted to /api/check, both refused
- "79 of 100" | src/harvestdesk/rules.py:179 | hand calculation above; the same number on the container
