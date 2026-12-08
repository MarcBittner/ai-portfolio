# cycleledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/ci.yml)
[![Ruby 3.1](https://img.shields.io/badge/ruby-3.1-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 7.2 API](https://img.shields.io/badge/Rails-7.2%20API-CC0000?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

![cycleledger](docs/screenshot.png)

A Rails API for a high-volume campaign-contributions data layer: Postgres partitioned by election cycle, itemized vs unitemized rollups, query plans exposed, and a read-only-guarded natural-language query copilot.

**Live:** https://cycleledger-jxmr.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Call `GET /rollups?cycle=2024` on the live demo.
2. Call `GET /plan?cycle=2024` to see partition pruning.
3. `POST /ask` a plain-English question and read the guarded SQL it ran.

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
