# rent-feed-normalizer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://rent-feed-normalizer-demo.tanglement.dev

![three rent feeds loaded, refused rows and a GraphQL answer](docs/screenshot.png)

Property managers send rent rolls in whatever shape their software exports: a spreadsheet with dollar strings, JSON with rent in cents, a pipe-separated file with European decimals. Before anyone can ask a question of that data it has to be one correct table. This app builds that table, says why it refused each bad row, and answers queries on it. All properties and rents are invented.

## Try it
1. Press **Reset**, then **Run feed A**. Six units go in and two rows are refused, each listed with its reason.
2. Press **Run feed B**, then **Run feed C**. Unit `101` also arrives as `0101`, and is matched to the same row. Newer feeds update older values.
3. Press **Run all three again**. Nothing is inserted or updated: rows read as unchanged or older and skipped.
4. Press **Run query**. Then change `"vacant"` to `"occupied"` in the query box and run it again.
5. Press **Add 200,000 units**, then **Query without index** and **Query with index**, and compare the two times.

## Why it is built this way
- A row that cannot be read is never dropped or guessed at. It is stored with its line, a reason code and the text, so someone can fix the source.
- Each row is keyed by property and unit, so a feed sent twice or out of order leaves the table correct.
- The database also enforces that rent is positive and status is one of three values.

## Technical details
- Python 3.11, FastAPI, Strawberry GraphQL at `/graphql`, SQLite in memory standing in for a production SQL database.
- `normalize.py` holds the field rules, `pipeline.py` the load, `scale.py` the index comparison.
- One table is shared by all visitors and resets on restart.
- Known fault: after the index has been used once, the plan text under **Query without index** still names the index. The measured time is correct.
- Tests: pytest covers parsing per feed, unit matching, re-runs, newest wins, reject reasons, GraphQL and the query plan.
- Not included: file upload, sign-in, lasting storage.

```sh
docker build -t rent-feed-normalizer . && docker run -p 8080:8080 rent-feed-normalizer
```
