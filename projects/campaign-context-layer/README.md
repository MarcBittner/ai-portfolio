# campaign-context-layer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://campaign-context-layer-demo.tanglement.dev

![question about cost per referral, the answer table and the SQL behind it](docs/screenshot.png)

A healthcare marketing agency loads ad, referral and client files every night, and its teams ask an AI assistant about the results. One bad file can put a wrong number in front of a client. This demo tests each load, holds it back if a test fails, and lets questions reach only numbers that have one agreed definition. All data is invented.

The first visit after a quiet spell can take about a minute.

## Try it

1. Press **Cost per referral by service line** under **Ask about campaign results**. A table appears with the definition, the SQL and the limits of the data.
2. Press **Load tonight's files**. The banner turns to **Held**, two rows under **Data quality tests** show failures, and a note says a patient name column was dropped.
3. Press **Write note** at the bottom. No client note is written while the load is held.
4. Press **Quarantine bad rows and rerun**. The banner turns to **Published**, and **Write note** now gives the new week's figures.
5. Press **Referrals by channel**, then **Which patients were referred?**. Both are refused, each with its reason.

## Why it is built this way

- New data is published only when every test passes. An old correct week is safer than a new wrong one.
- Questions pick a metric and a split. Nobody, including a language model, writes SQL. Ratios are computed from totals in one place.
- The notes an AI reads about each table (knowledge cards) are generated from the same YAML that documents and tests the tables.
- Silver models list their columns by name, so a patient field sent by a vendor goes no further.

## Technical details

- Python 3.11, FastAPI, DuckDB. The page is plain HTML and JavaScript.
- `dbt/` is a dbt project: bronze, silver and gold models, generic tests and metric definitions. CI runs `dbt build` on a clean night and on the bad night. The running app executes the same model files and tests with its own small runner, so it does not start dbt per click.
- Common wording is matched by word rules. Other wording goes to a language model when `LLM_GATEWAY_URL` is set, and only a metric and split that exist in the layer are accepted.
- Tests: pytest, covering the hold and release, the ratio, the refusals, bound filter values, the model check and the dbt build.
- The data lives in memory. It resets on restart and visitors share it.
- Not included: Snowflake (the SQL has only been run on DuckDB), a scheduler, sign-in and incremental models.

```sh
docker build -t campaign-context-layer . && docker run -p 8080:8080 campaign-context-layer
```
