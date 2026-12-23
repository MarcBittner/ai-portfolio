# Match run release gate

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Apache Iceberg](https://img.shields.io/badge/Apache_Iceberg-2C6EBB)](https://iceberg.apache.org/)

Live: https://match-run-release-gate-demo.tanglement.dev

![The release gate failing a run on precision, lost field values and an engine disagreement](docs/screenshot.png)

Company and people data arrives from several sources that spell the same thing differently. A batch job merges it into one profile each, and a small change to that job can merge two different companies or blank out good values. This demo checks a changed run against the production one and refuses to publish it when something got worse. All records are invented.

## Try it

1. Open the page. **Run A: add the vendor feed, loosen matching** is selected and **Release gate** shows three **FAIL** rows: precision, lost field values, and two SQL engines picking different values.
2. Press **Publish this run**. It is refused and the message names the failed checks.
3. Open **Matching quality**. Under **False links** you see Aldergate Analytics merged with Aldergate Capital, a subsidiary on the same web domain.
4. Choose **Run B: add the vendor feed, guarded**, open **Release gate** and press **Publish this run**. All five checks pass and **Publication history** gains a new Iceberg snapshot marked **(live)**.
5. Open **Golden records**, type `Aldergate`, press **Search** and press a profile ID to see which source won each field. Then go back to **Release gate** and press **Roll back** to return to the first snapshot.

**Review queue** lets you mark a close pair **Same** or **Different**. The runs and the gate are recalculated.

## Why it is built this way

- **The gate compares with production, on the same records.** Recall is measured on the records production already had, so adding a source cannot hide that old links broke.
- **Rules link, a veto blocks.** A shared domain links two companies only when the names also match. Two records that give both a different phone and a different city are never put in one cluster.
- **The same ranking SQL runs twice.** Engines sort missing values differently. A ranking that leaves the order implicit gives different profiles on different engines, and the gate catches it.
- **A publish is an Iceberg snapshot.** Rolling back moves the table to the earlier snapshot without recomputing anything.

## Technical details

- Python 3.11 and FastAPI (`/docs`). One plain HTML page, no build step.
- Matching: blocking, deterministic rules, then a weighted score per field in the Fellegi-Sunter style, joined with union-find. The weights are set by hand, not learned.
- Survivorship: one SQL statement with a window function, ranked by source trust and record age. It runs on DuckDB and on SQLite.
- Storage: an Apache Iceberg table through PyIceberg, with a local SQLite catalog. Published profile IDs are kept, and a merged ID redirects to the survivor.
- Tests (pytest): refusal of the loose run, publish and rollback, reviewer decisions, ID redirects, the engine ordering case and the subsidiary rule.
- Not included: Spark, Hive or Trino, cloud storage, sign-in, scheduled runs. The data set is a few hundred records, so this shows the checks, not their cost at scale. State is shared by all visitors and resets on restart.

```sh
docker build -t match-run-release-gate . && docker run -p 8080:8080 match-run-release-gate
```
