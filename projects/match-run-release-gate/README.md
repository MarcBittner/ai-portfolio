# Match run release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://match-run-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Iceberg](https://img.shields.io/badge/Iceberg-2C6EBB)](https://iceberg.apache.org/)

Company and people data arrives from several sources that spell the same thing differently. A
batch job merges it into one profile each, and a small change to that job can merge two different
companies or blank out good values. This demo checks a changed run against the one in
production, and refuses to publish it when something got worse.

**Live demo: [match-run-release-gate-demo.tanglement.dev](https://match-run-release-gate-demo.tanglement.dev)**

All records are invented.

![The release gate failing a run on precision, lost field values and an engine disagreement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-run-release-gate/docs/main.webp)

## Try it

1. Open the page. **Run A: add the vendor feed, loosen matching** is selected, and **Release gate** shows three "FAIL" rows: precision, lost field values, and two SQL engines that pick different values.
2. Press **Publish this run**. It is refused, and the message names the failed checks.
3. Open **Matching quality**. The first false links show a company merged with its own subsidiary, because both use one web domain.
4. Press **Run B: add the vendor feed, guarded**, open **Release gate** and press **Publish this run**. The five checks pass, and **Publication history** gains a snapshot marked "(live)".
5. Open **Golden records**, type `Capital` and press **Search**. Press a profile ID to see which source won each field. Then open **Release gate** and press **Roll back** to return to the first snapshot.

## Screens

| Screen | What it does |
|---|---|
| Release gate | Five checks, three of them against production, the publish and rollback buttons, and the publication history |
| Matching quality | Precision and recall per segment, the effect of other thresholds, and examples of wrong and missed links |
| Review queue | Pairs close to the threshold, where a person marks **Same** or **Different** |
| Golden records | Search for a profile, and the source, trust and age behind each value |

## Why it is built this way

- **A failed check stops the publish.** The server runs the checks again when you press the button, so a stale page does not get past them. The checks are only as good as the labelled answers behind precision and recall, which real data often lacks.
- **Recall is compared on the records production already had.** Adding a source therefore does not hide that old links broke. A fall of up to half a percentage point is let through.
- **In Run B, a shared web domain alone does not merge two companies.** The domain rule also asks for similar names. The total score can still link them: "Ironvale Capital" and "Ironvale" are linked that way, and two made-up companies with different names but the same domain, phone, city and industry just reached the limit. Two companies with different phones and different cities stay apart, until a reviewer marks them **Same**.
- **The same ranking runs on two SQL engines.** DuckDB and SQLite sort missing values differently, so a ranking that leaves the order open gives different profiles. The check sees only differences that this data brings out.
- **A rollback moves back to the earlier snapshot.** Each publish is an Apache Iceberg snapshot, and nothing is calculated again. The history is lost when the server restarts.

![The guarded run passing the five checks, with its snapshot live in the publication history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/match-run-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> F[FastAPI]
  F --> M[match.py: pairs, rules, scores, clusters]
  M --> S[master.py: one value per field]
  S --> D[(DuckDB)]
  S --> Q[(SQLite)]
  D --> G[runs.py: five checks]
  Q --> G
  M --> G
  G -->|pass| I[(Apache Iceberg table)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Query engines | DuckDB, fed through `pyarrow`, and SQLite |
| Storage | Apache Iceberg table through `pyiceberg`, with a local SQLite catalog |
| Screen | One HTML page with its script inside, no build step |
| Tests | pytest, with ruff as the linter |

## Run it

Needs Python 3.11 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn matchgate.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Matching:** records are first grouped by name, web domain, email or phone. Pairs in a group are linked by a rule or by a weighted score per field. The weights are set by hand, not learned.
- **Picking values:** one SQL statement ranks the values and keeps the first for each field. Production and Run B rank by the trust in the source, then by age. Run A ranks by age first.
- **Profile IDs:** published IDs are kept. When two profiles merge, the older ID stays and the other one points to it.
- **State:** visitors share one state. **Reset demo** clears it, and so does a restart.
- **Data:** 320 records from four sources, generated from a fixed seed. This shows the checks, not their cost on large data.
- **Tests:** they cover the refused run, publish and rollback, reviewer decisions, ID redirects, the engine difference and the subsidiary rule.
- **Not included:** sign-in, cloud storage, scheduled runs and a distributed engine.
