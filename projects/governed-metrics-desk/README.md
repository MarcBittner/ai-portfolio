# governed-metrics-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://governed-metrics-desk-demo.tanglement.dev

![morning data checks all passing and late shipping by factory](docs/screenshot.png)

A home goods store sells online and wholesale and makes its own products. Teams ask for the same numbers and get different answers, and a broken overnight load can reach a report before anyone notices. This desk gives each number one definition, checks every new load before showing it, and lets people ask in plain words. All data is invented.

The first visit after a quiet spell can take about a minute.

## Try it

1. Under **Morning load** choose **Half of yesterday's orders never arrived**, then press **Run load and checks**. **Volume** and **Anomaly** fail, the banner reads **Held**, and reports keep the last good numbers.
2. Press **Ask** with the question **Which factory is shipping late?** Factory 3 is at the top of the table. Open **SQL that ran** to see the query.
3. Press **What is our profit margin?** The desk refuses, because no one has defined it, and the question appears under **Requests for new numbers**.
4. Read **Why two reports disagree** to see how gross sales becomes net revenue.
5. Press **Reset** to return to today's good load.

## Why it is built this way

- A load that fails any test is not published. An old correct number is safer than a new wrong one.
- Definitions live in one file, `metrics.yml`. The pick lists, the question box and the SQL all read it, so two screens cannot disagree.
- A language model may only choose among defined numbers. It never writes SQL, and requests for undefined numbers are refused before it is called.
- Reports read a daily summary instead of every order, so a question scans fewer rows.

## Technical details

- Python 3.11, FastAPI, DuckDB. One static page.
- dbt models and tests (freshness, volume, anomaly, uniqueness, not null, accepted values). The image build compiles them; the app runs that compiled SQL against DuckDB on each load.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, word matching reads the question and the answer says so.
- Tests: pytest loads each broken feed, checks which tests fail and that published numbers do not move, and runs every number against every split. Run in CI.
- Not included: a cloud warehouse, a scheduler, sign-in, per-user data access. Data resets on restart, and visitors share it.

```sh
docker build -t governed-metrics-desk . && docker run -p 8080:8080 governed-metrics-desk
```
