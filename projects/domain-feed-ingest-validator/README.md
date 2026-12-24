# domain-feed-ingest-validator

Internet-scale domain and DNS data only helps if each new feed is checked before it is trusted. This page takes four made-up candidate data sets and does what a data engineer does with a new one: it validates every row against written rules, measures how much the feed adds to what is already held, refuses to publish a feed whose bad rows pass a threshold, streams the clean rows through a partitioned log, shows consumer lag per partition, and lets you crash the consumer mid-batch and replay without writing a single duplicate. A search box over the index pivots from a domain to the other domains that share its addresses.

**Live:** https://domain-feed-ingest-validator-demo.tanglement.ai · all names and addresses are made up (reserved example ranges).

## Try this (about three minutes)

1. **Well formed registrar dump.** Press "Validate": accepted, 0 bad rows, mostly new domains. Press "Publish clean rows": 240 rows spread over four partitions, lag shown for each.
2. **Crash and replay.** Press "Consume, crash after 100 rows", then "Consume all". Lag returns to 0 and the index ignores every replayed duplicate write.
3. **Resolver export with duplicates and bad rows.** Quarantined: 6 bad rows of 231 (impossible addresses, malformed and over-long names); 10 exact repeats are set aside and not counted as bad. Upper-case names are normalised, not rejected. Publishing is refused.
4. **Partner feed with broken timestamps.** Quarantined: future dates, 1970 epoch zeros, missing registrars, text in the address column.
5. **A feed we mostly hold already.** Accepted, but the added value is about 10%: most of it is already in the corpus.
6. **Search** `harbor`, or an address such as `192.0.2.1`, and follow the pivot to the other domains on the same address.

## Why it is built this way

- A feed is judged by rules a person can read, with the failing rows shown, not by a single score.
- The same domain always goes to the same partition, so one domain's records stay in order.
- Offsets are committed after a batch, so a crash replays that batch; the index write is keyed on domain, address and time, so replay changes nothing.

## Run it locally

```bash
cd projects/domain-feed-ingest-validator
pip install -e ".[dev]"
PYTHONPATH=src uvicorn feedcheck.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page; in memory, 128 MB container, `GET /health`, `$PORT`.
- **Rules** (`validate.py`): name syntax (63/253 limits, underscores allowed), address literal, first-seen between 1985 and now, registrar present, duplicate (domain, address, time). Limit: more than 2% bad rows quarantines the feed.
- **Visitors:** each has their own index and log, kept by a cookie, 100 at most, in memory.
- **Log** (`stream.py`): 4 partitions chosen by CRC32 of the domain, a consumer group with committed offsets, lag per partition, a simulated crash before commit. It models broker semantics in one process; it is not a broker.
- **Index** (`index.py`): inverted maps by domain and by address; idempotent writes.
- **Data:** deterministic, generated from fixed seeds in `data.py`.
