# Storage vault health desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A storage service splits each file into 20 pieces on 20 machines, and any 17 can rebuild
it. The person on call needs to know which groups of machines are close to losing data and
what is safe to restart. This app shows both and drafts the incident note.

No public demo is running at present, so start it on your own machine with **Run it** below.

The fleet, faults and figures are invented.

![Vault health scoreboard after a rack loses power](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-vault-health-desk/docs/main.webp)

## Try it

Start the app and open port 8080 of your machine.

1. Press **1. Rack loses power**. One vault shows as unreadable, and a separate alert names the rack that lost power.
2. Press **2. Draft the incident brief**. An impact line, a likely cause and next actions appear, each citing alert ids, with a table of follow-up actions.
3. Press **3. Patch everything now (refused)**. The restart is refused and names the vaults that would be left without enough pieces.
4. Press **4. Patch one safe wave**. A small wave is approved, applied in the simulation and written to the audit log.
5. Press **5. Quiet week (no incident)**, where no alert pages and no incident is declared. Then press **6. Show the eval**.

## What it does

| Part | What it shows |
|---|---|
| Vault health scoreboard | Spare pieces, machines down, failed drives and downtime budget for each vault |
| Alerts | Faults grouped by the rack or drive batch they share |
| Incident brief and review draft | Impact, cause, next actions and follow-up owners |
| Patch waves | A plan, an approval step and an audit log |
| Eval | Scores on injected faults and checks on the restart rule |

## How the AI is kept honest

- **A model draft is screened.** Both lines have to cite real alert ids, and the cause has to name a shared fault if one was found. A check for invented figures catches some and not others. Wrong wording can still pass, so a person reads it.
- **A restart that leaves no spare is refused.** If a vault being restarted would have no spare piece meanwhile, the approval fails. Applying needs an approval and checks the rule again.
- **No paging alert, no incident.** The app says so without asking a model.

![A refused restart with the vaults named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-vault-health-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Simulated fleet] --> A
  A --> D[Alert rules]
  A --> P[Restart planner]
  D --> R[Brief writer and checks]
  R -.optional.-> G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Page | One static HTML file |
| Model | A gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/storage-vault-health-desk
pip install -e ".[dev]"
pytest -q
python -m vaulthealth.evaluate
uvicorn vaulthealth.api:app --port 8080
```

## Technical details

- **Fleet:** 8 vaults of 20 machines across 20 racks, with three scenarios.
- **Alerts:** a rack alert needs 3 machines down together. A drive batch alert needs 5 failures at 3 times the rate of the rest.
- **Waves:** at most 2 machines of a vault restart in a planned wave.
- **Endpoints:** `/metrics` in Prometheus format and `/alert-rules.yml`.
- **State:** held in memory for each browser session.
- **Limits:** rebuild time is not simulated, and the eval guards against regressions on invented faults. It does not measure accuracy on a real fleet.
