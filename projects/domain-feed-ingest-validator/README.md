# Domain feed ingest validator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://domain-feed-ingest-validator-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A data team gets a new list of web domains and their network addresses, and has to decide
whether to trust it. This app checks each row against written rules, shows what the list adds
to the data already held, and loads it only if few enough rows are bad.

**Live demo: [domain-feed-ingest-validator-demo.tanglement.ai](https://domain-feed-ingest-validator-demo.tanglement.ai)**

All domains, addresses and registrars are made up.

![The four candidate data sets and a validation report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/domain-feed-ingest-validator/docs/main.webp)

## Try it

Used the page before? Press **Reset** first.

1. Beside **Registrar dump, well formed**, press **Validate**. The verdict is ACCEPT, with 0 of 240 rows bad and 239 new domains. Press **Publish clean rows**. The table shows 240 rows spread over four partitions, all waiting.
2. Press **Consume, crash after 100 rows**. The message says 60 rows were committed and 40 were written but not committed.
3. Press **Consume all**. The other 180 rows are read, including those 40 again. The index ignores the 40 repeats and lag returns to 0.
4. Beside **Resolver export with duplicates and bad rows**, press **Validate**. The verdict is QUARANTINE: 6 of 231 rows are bad, over the 2% limit. **Publish clean rows** is greyed out.
5. In the search box, type `192.0.2.1` and press **Search**. You see the records on that address and the domains that share it.

## What it does

| Part | What it does |
|---|---|
| Candidate data sets | Four sample feeds. **Validate** shows the verdict, each rule with its count, an example row where the count is above 0, and how many domains are new |
| Publish to the partitioned log | Puts the clean rows of an accepted feed into a simulated log, reads them into the index, and shows each partition's lag |
| Search the index | Finds records by part of a domain or by a whole address, and lists related domains |

## Why it is built this way

- **A bad feed is held back as a whole.** When more than 2% of rows are bad, the feed is quarantined and the server refuses to publish it, even through the API. At 2% or less it is accepted, so up to that share of bad rows can arrive in an accepted feed. Those failing rows do not go into the log.
- **A crash before a commit does not double a row in the index.** The reader commits its place after each batch of up to 50 rows in a partition. After a crash it reads the unfinished batch again, and the index drops a row whose domain, address and time it already holds. The same pair at another time is a new record.
- **One domain stays in one partition.** The partition is a CRC32 checksum of the domain name, split four ways. Rows for one domain are read in the order they were added. Order across partitions is not kept.
- **Added value is counted by domain name.** New domains are counted among the rows kept for loading: those the index does not hold when you press **Validate**. A new address for a domain already held adds nothing to the figure. Validate a published and consumed feed again and it shows 0 new domains.

![The partition table after a crash, with rows written but not committed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/domain-feed-ingest-validator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Four sample feeds] --> A
  A --> V[Row rules]
  V -->|accepted feed, clean rows| L[Log with 4 partitions]
  L -->|consumer, commits per batch| I[In-memory index]
  A -->|search| I
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its script inline |
| Data | Sample feeds built in code from fixed seeds, held in memory |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. Then open http://localhost:8080.

```bash
cd projects/domain-feed-ingest-validator
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn feedcheck.api:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in. A cookie holds a random id. Once you validate a feed or press a consume button, the server keeps your own log, index and reports in memory. Until then you read a shared starting copy.
- **Visitor limit:** the server keeps state for 100 visitors. A new one pushes out whoever last validated, published or consumed longest ago, who then starts over.
- **Rules:** they check the name against a pattern and length limits (underscores are allowed), that the address parses, that the first-seen time carries a time zone and falls between 1985 and 1 December 2026, and that the registrar is not empty. Upper case is lowered. The messy sample feed also has 10 exact repeats, which are set aside and not counted as bad.
- **Data:** the index starts with 300 records.
- **Tests:** `tests/test_flow.py` covers the name, address, upper-case and repeat rules, refused publishing, crash and replay, search, and separation between visitors.
- **Limits:** there is no upload for your own feed. The log models partitions, offsets and replay in one process; it is not a message broker. A restart clears the data. No AI model is used.
