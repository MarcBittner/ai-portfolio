# holdings-feed-incremental-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://holdings-feed-incremental-lab-demo.tanglement.dev

![run log, quarantined rows and changed rows after three daily feeds](docs/screenshot.png)

An investment data team receives position files every day, and some rows are wrong, repeated or sent twice. This demo loads those files, sets bad rows aside with the reason, updates only what changed and passes only the changes on to the teams that use them. All holdings are invented.

## Try it
1. Press **Reset**, then **Load batch 1** and **Load batch 2**. The **Quarantine** table names the rule that stopped each bad row, and the run log counts one duplicate.
2. Press **Replay batch 2** before loading batch 3. The replay line shows 0 inserted, 0 updated and 0 downstream rows. Then press **Load batch 3**.
3. Click a row under **Quarantine** or **Downstream changes**. **Lineage** shows that holding from raw file to published change.
4. Press **Pipeline review**. Full refresh and incremental load give the same result, and the incremental load scans fewer rows (51 against 86).

The data is shared by all visitors, so **Reset** first.

## Why it is built this way
- Rows merge on portfolio and security, so a repeated file cannot count a position twice.
- Bad rows are kept with a named rule, so the feed owner can fix the source and nothing vanishes silently.
- Downstream teams get only changed rows, which keeps their jobs small.
- The recommendation to load incrementally rests on running both ways over the same input.

## Technical details
- Python 3.11, FastAPI, in-memory DuckDB. Every transformation is SQL, with an upsert merge and row hashes to detect change.
- Layers: raw, curated, changes, plus quarantine and a run log. `feeds.py` holds the batches and `pipeline.py` the load, gates, merge, lineage and review.
- State resets on restart.
- Known limit: replaying an older batch after a newer one puts the older values back without publishing a change. A real pipeline must compare the as-of date before updating.
- Tests: pytest on each batch, replay safety, incremental against full refresh and the API, run in CI.
- Not included: file ingestion from storage, scheduling, a warehouse, sign-in.

```sh
docker build -t holdings-feed-incremental-lab . && docker run -p 8080:8080 holdings-feed-incremental-lab
```
