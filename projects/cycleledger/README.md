# cycleledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![Ruby 3.1](https://img.shields.io/badge/ruby-3.1-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 7.2 API](https://img.shields.io/badge/Rails-7.2%20API-CC0000?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

![cycleledger](docs/screenshot.png)

A Rails API for a high-volume campaign-contributions data layer: Postgres partitioned by election cycle, itemized vs unitemized rollups, query plans exposed, and a read-only-guarded natural-language query copilot.

**Live:** https://cycleledger-jxmr.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo: it is a one-page UI. Pick a cycle and read who raised what.
2. See the query plan below it: only that cycle's partition is read.
3. Click a suggested question (or type one) and read the guarded SQL it ran. The `DROP TABLE` chip shows the guard rejecting a write.

The same three things are plain JSON for scripts: `GET /rollups?cycle=2024`, `GET /plan?cycle=2024`, `POST /ask`. `GET /` returns the page to a browser and the endpoint list to anything else.

## Architecture

- Table declaratively partitioned by cycle; rollups split at $200.
- The query plan is a first-class artifact served over the API.
- NL→SQL passes a read-only guard and runs in a read-only transaction.
- **Rails 7.2 API** on PostgreSQL, ingest on Sidekiq; offline canned-question mapper with no keys.

## Run locally

```bash
cd projects/cycleledger
./run.sh setup     # bundle install, db:prepare, seed
./run.sh serve     # http://127.0.0.1:8080
./run.sh test      # minitest
```

## Tests

minitest suite; run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
