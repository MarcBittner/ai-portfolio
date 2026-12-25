# Claims in the README of multisource-supplier-ingest-api

- "Press **Consume, crash after 100 rows**, then **Consume all (replay from last commit)**. Lag returns to 0, and the page reports 41 duplicate writes ignored." | src/supplieringest/stream.py:33 | walked on the live address with a headless browser, 2026-12-24: "Duplicate writes ignored by the index: 41", lag 0 in all partitions
- "Press **Validate** on the supplier portal pull. It is quarantined with 19 of 231 rows bad, and the publish button is greyed out." | src/supplieringest/data.py:58 | walked on the live address with a headless browser, 2026-12-24: "19 of 231 rows bad (8.2%)", publish button disabled
- "It is quarantined with 19 of 231 rows bad, and the publish button is greyed out." | src/supplieringest/data.py:58 | walked on the live address with a headless browser, 2026-12-24
- "One adapter per source shape." | src/supplieringest/adapters.py:30 | tests/test_flow.py and the four feeds validated on the live page
- "A quarantined feed is refused." | src/supplieringest/api.py:72 | local server: publish before validate gave "validate the feed first", after validate gave "feed is quarantined: 8.2%"
- "One supplier goes to one partition." | src/supplieringest/stream.py:18 | tests/test_flow.py test_same_supplier_always_lands_in_the_same_partition passed
- "A replay writes nothing twice." | src/supplieringest/index.py:16 | walked on the live address with a headless browser, 2026-12-24: 41 duplicates ignored, 540 records after replay
- "A search reads one customer." | src/supplieringest/index.py:30 | local server: tenant=acme gave "unknown tenant"; live page: switching the drop-down changed the hits

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
