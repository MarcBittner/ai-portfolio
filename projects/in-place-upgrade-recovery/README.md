# In-place upgrade recovery

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://in-place-upgrade-recovery-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Some health software runs inside the customer's own database. A new release may have to score each
patient again while people keep working, and it can break half-way. This demo picks up such an
upgrade after a crash. It continues where it stopped, and it refuses to switch users over while a
patient's new score is out of date.

**Live demo: [in-place-upgrade-recovery-demo.tanglement.dev](https://in-place-upgrade-recovery-demo.tanglement.dev)**

The customers, patients and records are invented. The first crash is part of the sample data. The ones you cause are real.

![An upgrade that stopped after batch 36 of 61](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-place-upgrade-recovery/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Under **Hospital group North** the upgrade to 2.8.0 has stopped after batch 36 of 61. Users still read 2.7.4.
2. Press **Resume from checkpoint**. Building goes on at batch 37 and takes about 15 seconds. To see a crash, press **Kill worker** on the way: **Scores from an unfinished batch** stays 0. Then resume again.
3. Press **Cut over to** 2.8.0. It is refused: 220 patients have an outdated score, because a nightly load landed after their batch was built. The table shows the score held and the score they should have.
4. Press **Rebuild** 220 patients, then **Cut over to** 2.8.0 again. Now 2.8.0 is live, and the customer's own worklist grows from 421 to 590 patients. **Roll back to** 2.7.4 undoes it.
5. Open **Clinic network East** and press **Start upgrade**. Preflight refuses, because two things need the customer. Press **Run as customer administrator** under each failed check, then **Start upgrade**.

## What it does

- **Preflight** checks the installed release, the product's rights and the customer's own views, and shows the statement to run where the customer can fix it.
- **Resume from checkpoint** goes on after the last finished batch.
- **Cut over to** the new release happens in one transaction, after each score is compared with the records.
- **Land a nightly load** adds late labs, corrected values, merged duplicates and new patients at a moment you choose.
- **Roll back to** the old release first brings its scores up to date.

![The refused cut-over, with the scores held and the scores they should be](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/in-place-upgrade-recovery/docs/detail.png)

## Why it is built this way

- **A batch and its checkpoint are saved in one transaction.** A killed worker leaves no half-finished batch to clean up. This holds because scores and checkpoint are in the same database.
- **The cut-over compares fingerprints of the records, not row counts.** A count would miss a corrected value. The fingerprint finds changed records only. It does not judge whether the new scores are good.
- **Loads can commit while the upgrade runs or switches.** Cut-over, roll-back and the refresh after a load take turns on one row of the product's own table. A change to the structure of the customer's tables would still have to wait for an open batch.
- **A running worker is recognised by a database lock, not a status field.** When its connection dies, the database drops the lock. A host that vanishes from the network is noticed only when the database gives up on the connection.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|starts, kills| W[Worker process]
  A -->|preflight, cut-over, roll-back| P
  W -->|batch and checkpoint in one transaction| P[(Product schema)]
  C[(Customer records)] -->|read only| W
  P -->|stable view| R[(Customer reports)]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Uvicorn |
| Data | PostgreSQL 15 in the image, through psycopg |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest against a real PostgreSQL |

## Run it

From the root of the repository, with Docker. Then open http://localhost:8080.

```bash
cd projects/in-place-upgrade-recovery
docker build -t in-place-upgrade-recovery .
docker run --rm -p 8080:8080 in-place-upgrade-recovery
```

The tests need Python 3.11 or later and a throwaway PostgreSQL. In a second terminal, from the root of the repository:

```bash
cd projects/in-place-upgrade-recovery
docker run -d --name upgrade-test-db -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:17
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/postgres
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Rights:** the product works under its own database role, which can read the customer's records and not change them. The demo itself connects as an administrator and then takes that role, so this shows the rights and is no security boundary.
- **Your own database:** the image starts its own PostgreSQL, or uses `DATABASE_URL`. That user must be allowed to create roles. The app drops and recreates its own `north_` and `east_` schemas at start.
- **Tests cover:** a batch that dies half-way, a killed worker, a resumed run that must equal an unbroken one, corrected, deleted, late and new records, a load that commits during the cut-over, roll-back, and preflight.
- **Not included:** a real model (the score is a fixed formula in `model.py`), sign-in, several workers per environment, a check for free disk space, and removal of the old table.
- **Pace:** batches pause for 0.6 seconds so that you can watch them.
- **Shared:** visitors work on the same data. The API is listed under `/docs`.
