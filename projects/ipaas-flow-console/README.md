# Keep orders moving between shop, finance and warehouse

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ipaas-flow-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An online shop's orders have to reach the finance system, then the warehouse, and tracking has to
come back. When one record fails, someone needs to see which field broke and send it again. This
app runs those three flows from configuration and shows each step.

**Live demo: [ipaas-flow-console.demo.tanglement.ai](https://ipaas-flow-console.demo.tanglement.ai)**

All shops, customers and orders are invented, and the systems on each end are simulated. No model is used.

![A shop order run through its steps into the finance record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ipaas-flow-console/docs/main.webp)

## Try it

1. The demo is shared, so press **Reset demo** first. Pick the sample ending in "Clean order" and press **Run flow**. The steps and the mapped record appear.
2. Pick the one ending in "Order with a new product SKU" and run it. It fails at the product code, and the flow shows an alert.
3. In the error box type an item code, press **Add lookup entry**, then **Re-run**. The order goes through and the alert clears.
4. Run "Clean order" again: it is marked duplicate and nothing is written.
5. Run the sample "Released order, US destination" to see the warehouse request, then "Tracking file with a malformed date" to see a failed field.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Flows and health | Run and failure counts, open failure alerts and an on or off switch per flow |
| Run a flow | Picks a sample, lets you edit it, runs it and shows the steps |
| Field mappings | The header field rules for the chosen flow |
| Lookup tables | The code translations each flow uses |
| Run log and audit trail | A log of runs, with status and detail |

## Why it is built this way

- **Flows are data.** Fields, lookups and targets are listed in one catalog file, and the engine reads them. Limit: on screen you can add a missing lookup entry and switch flows, not edit field mappings.
- **Some failures name the field.** An unknown lookup code and a value a transform rejects are reported against the field. Limit: the order id and the presence of order lines are not checked, and a few values cause a server error.
- **A repeat of a delivered key is skipped.** Each flow keeps the key of each success: order id, order reference or, for tracking, the file name. Limit: the same rows under a new file name go again, keys live in memory.
- **Transforms are a fixed list.** A mapping can name upper, trim, money in cents, ISO date or whole number. Limit: a new transform needs code.

![A failed run with the field and the fix form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ipaas-flow-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app] --> E[Mapping engine]
  C[Catalog of flows] --> E
  E --> R[Simulated delivery]
  E --> L[Run log]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Formats | CSV and SOAP XML from the standard library |
| Data | In memory |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ipaas-flow-console
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn flowconsole.api:app --port 8000
```

Then open http://127.0.0.1:8000 in a browser.

## Technical details

- **Tests:** one test currently fails. It checks a warehouse request with two order lines, and the reader in the code keeps only the last line.
- **Whole files:** if one row of a tracking file fails, no row is delivered.
- **Privacy:** there is no sign-in, and visitors share the runs and lookup tables. **Reset demo** puts them back.
- **Targets:** nothing is sent over the network. The warehouse message is built and shown.
- **Not included:** real connectors, schedules, stored history and user code in mappings.
