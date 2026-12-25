# Endpoint fleet migration planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-fleet-migration-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An IT team is moving its laptops to a new management server. Some
machines are broken, some are just silent, and some are retired but still listed. This app sorts
them out, checks device rules before they ship, and shows how a phased move would go.

**Live demo: [endpoint-fleet-migration-planner.demo.tanglement.ai](https://endpoint-fleet-migration-planner.demo.tanglement.ai)**

The fleet and its faults are invented; no real agent or management server is contacted.

![Fleet health with the devices grouped by cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-fleet-migration-planner/docs/main.webp)

## Try it

1. **Fleet health** opens first. It shows 240 devices that should exist, 209 enrolled, 174 healthy and 5 records for retired machines.
2. Click the mdm_conflict row, then a device, then **Explain with the model**. You see a short note, where it came from, and a Model second opinion line.
3. Open **Config as code**. The merge is blocked: one proposed policy passes and two fail. Below, the server differs from git in four places, with a recovery plan.
4. Open **Policy drafting** and press **encryption, macOS**, then **encryption, all platforms**. You see the query, where it came from, and what the linter found.
5. Open **Rollout gates**. Wave 2 is paused on employee impact, from two tools fighting. It also shows the verdict after fixes.

## Screens

| Screen | What it does |
|---|---|
| Fleet health | Counts, causes grouped by operating system, device logs and the evidence |
| Config as code | A proposed policy change, and where the server has drifted from git |
| Policy drafting | A request becomes an osquery query and a lint; a passing query gets a dry run |
| Rollout gates | Four waves with their gates, verdicts and any findings |
| Coexistence | How each capability is split between the two tools |
| Eval | Per-cause results and a regression gate, with no model call |

## How the AI is kept honest

- **Rules set the diagnosis.** Ordered rules read device fields and log text, and the first match wins. The model's second opinion is only shown beside it.
- **A model note is screened.** A note with a run of digits that is not in the facts, or longer than 500 characters, is swapped for a template. A wrong statement with no new digits passes.
- **A model query has to pass the linter.** It is then compared with a stock query, and a gap over 20 points in pass rate is flagged, with an empty dry run counted as zero. The linter reads an unquoted name right after FROM or JOIN, so a second table in a comma list goes unchecked. The stock queries cover only encryption, agent version and operating system version.
- **A dry run separates silence from failure.** "Cannot evaluate" means SQLite raised an error on that device. "No data" means the diagnosis says the device is not reporting. The devices are small in-memory SQLite databases.

![A rollout wave paused on its employee impact gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-fleet-migration-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Generated fleet] --> D[Diagnosis rules]
  A --> D
  A --> C[Config and drift]
  A --> L[Linter and dry run]
  A --> R[Rollout waves]
  L --> S[SQLite in memory]
  F --> L
  F --> R
  A --> X[Coexistence and eval]
  A -->|model requests| M[Model server, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| Dry run | SQLite from the standard library |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-fleet-migration-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m fleetmig.evaluate
uvicorn fleetmig.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** the fleet is rebuilt at start and the code keeps no record of what you type. With a model set, device details go to it for notes and second opinions, and your request, platform and table list for drafts. A caller address goes too.
- **Data:** a seeded generator makes 245 records with eight injected causes. The diagnosis does not read the injected label.
- **Waves:** the first wave is one device per mix of operating system, tool and network. Its only gate is that coverage, so faulty devices do not hold it. Later waves check enrollment, freshness and employee impact.
- **Projections:** "after fixes" assumes each finding in that wave is repaired, and devices not yet migrated count as healthy.
- **Eval:** the fleet plus 12 hand-written edge cases, 16 labelled queries for the linter, and the rollout sequence. The faults are injected, so the per-cause rows show consistency, not accuracy on a real fleet.
- **Model failures:** with no server, or a refused connection, templates or the rules' answer are shown. A reply of an unexpected shape can cause a server error.
- **API:** `/api/dryrun` does not require a passing lint.
