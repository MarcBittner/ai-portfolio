# member-record-sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://member-record-sync-demo.tanglement.dev

![member record pipeline screen](docs/screenshot.png)

A credit union takes on a second bank. Both systems hold people, sometimes the same person, and some rows are wrong. This demo brings over only what changed, holds bad rows back for their owner, and keeps one trusted record per member. All data is invented.

## Try it

1. Press **Reset sample data**. 70 changes are waiting.
2. Set **Bank feed** to **down** and press **Run pipeline**. The run shows **Failed**, the later activities are **Skipped** and no member is published.
3. Set **Bank feed** to **healthy** and press **Run pipeline** again. The core copy shows **Reused**, members appear and three rows sit under **Data quality alerts**.
4. Press **Load next day's changes**, then **Run pipeline**. Only six rows move. A balance that jumped is held as a fourth alert.
5. In the **C-0007** row, change the value to `ben.fischer@example.com` and press **Release**. Then press **Tune the lookup** to compare the query with and without an index.

## Why it is built this way

- A watermark per source advances only when the whole run succeeds, so a failed night loses nothing and a repeat run moves nothing.
- A bad row is held and the rest still load. One typo should not stop the whole feed.
- The merge is one SQL statement with stated rules: the core system wins on name, the newest non-empty email and phone win, balances add up.
- People are matched only on birth date, tax ID digits and last name together. It can miss a changed surname, which is safer than joining two people.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQL on SQLite, plain HTML and JavaScript.
- The pipeline is a JSON definition in the shape of an Azure Data Factory pipeline (`src/member_sync/pipeline/pl_member_sync.json`). A small runner in this project reads it and applies `dependsOn` and `retry`. It has not been deployed to Azure.
- Change capture reads a change log with insert, update and delete rows.
- Tests (pytest, run in CI): first load, repeat run, updates and deletes, retry, restart after failure, release of a held row, index use.
- Not included: sign-in, streaming, schedules. Data is held in memory, resets on restart and is shared by all visitors.

```sh
docker build -t member-record-sync . && docker run -p 8080:8080 member-record-sync
```
