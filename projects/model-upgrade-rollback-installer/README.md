# Model upgrade installer with automatic rollback

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-upgrade-rollback-installer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A vendor's software often runs inside the customer's own systems, where a bad upgrade is hard to
undo. This app upgrades a hospital risk model, tries the new version on the hospital's own
patients first, and puts things back if a check fails.

**Live demo: [model-upgrade-rollback-installer.demo.tanglement.ai](https://model-upgrade-rollback-installer.demo.tanglement.ai)**

All patients are invented, and the cluster is simulated.

![An upgrade that failed its checks and was rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-upgrade-rollback-installer/docs/main.webp)

## Try it

1. On the regional hospital, press **Approve and upgrade**. The release passes its own test cohort, fails on the hospital's patients and is rolled back. The database hash after matches the one before.
2. Press the button that adds the unit mapping to the site's config and upgrades again. The upgrade goes through.
3. Pick **Multi-hospital network** and approve. A batch runs out of memory, is halved and carries on.
4. Pick **Clinic group, two releases behind**, or choose a fault under **Break something**. Each run is blocked or rolled back, with the reason.
5. Press **Write the note**, then **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Pick a customer environment | Four invented sites, plus a menu of faults to inject |
| Preflight | Bundle digest, upgrade path, migration and worker memory, checked before the database changes |
| Upgrade | Migrate, compare versions, score patients in batches, switch or roll back |
| Handoff note | A short message to the customer's team |
| Does the installer get it right? | Nine labelled runs with the expected outcome of each |

## How the AI is kept honest

- **The model only words the note.** Code decides to block, switch or roll back. The note button runs the upgrade again and describes that run.
- **The new version is compared on the site's own patients.** Limits apply to the shift in mean risk and in the share flagged high risk. A change within both limits passes these two checks.
- **A rollback is checked by hash.** Table columns and rows are hashed before the upgrade and after the rollback. Indexes and triggers are not part of the hash, and a crash mid-run does not trigger a rollback.
- **A migration containing DROP, RENAME, DELETE, TRUNCATE or UPDATE is refused.** It is a word match. Another kind of breaking change, such as altering a column type, passes it.

![The health checks on the site's own patients](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-upgrade-rollback-installer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Preflight] --> C[Migrate and compare] --> S[Backfill and switch]
  C -->|check fails| R[Roll back]
  C & S --> D[(SQLite in memory)]
  A -->|optional| M[Model gateway for the note]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Database | SQLite, a new in-memory one per run |
| AI | An external model gateway, or a template |
| Tests | pytest, and the labelled runs |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m upgrader.evaluate
uvicorn upgrader.api:app --port 8080
```

## Technical details

- **Sites and data:** 6,000 to 60,000 invented patients per run, seeded from the site name.
- **The planted fault:** version 1.5 drops a unit conversion that 1.4 had. One site reports creatinine in µmol/L.
- **Simulated:** readiness, latency and worker memory. The SQL, scoring, comparisons and hashes are real code.
- **Approval:** an upgrade is refused with an empty operator name. The name is not verified.
- **Model use:** set `LLM_GATEWAY_URL` to use a model. Without it the note is a template. The facts of the run and an address read from the request are sent to the gateway.
- **One at a time:** upgrade runs and the eval share a lock.
- **Not included:** a real cluster or customer database, a manual revert button, saved history and sign-in. The models have made-up weights and this is not a medical device.
