# Warehouse device ring rollout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://warehouse-device-ring-rollout.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A bad screen update can stop packing stations, scales and scanners in every warehouse at
once. This app ships a build in stages, stops at the stage whose health checks fail, and
has a model name the likely cause from the device logs.

**Live demo: [warehouse-device-ring-rollout.demo.tanglement.ai](https://warehouse-device-ring-rollout.demo.tanglement.ai)**

Devices, sites, faults and logs are invented. No real device is contacted.

![A rollout stopped at the first warehouse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-device-ring-rollout/docs/main.webp)

## Try it

1. With the first release (port 8443) selected, press **Ship it**. The test bench passes, the first warehouse fails, and 24 of 35 devices are never touched.
2. Click a red device to see its failed checks and its log.
3. Press **Ask the model**. It names a cause and some devices that show it, and code checks them against the logs.
4. Read the firewall change, then press **Approve fix and ship again**. The three rings turn healthy.
5. Pick each other release and press **Ship it**. Then press **Run evaluation**.

## What it does

| Part | What it does |
|---|---|
| Pick a release and ship it | Four releases: three with a planted fault and one clean fix |
| Pipeline and rings | Test bench, one warehouse, then the others, with the devices each ring reached |
| Why did it fail? | A cause, its evidence, the checks and a proposed fix |
| After the fix | The same release shipped again with the fault turned off |
| How well do the checks work? | Labelled cases for the gate, the log rules and the evidence check |

A device is healthy when its interface container runs, it reaches the API through the
site firewall, the API answers the new calls and the first screen is drawn.

## How the AI is kept honest

- **Rings limit the damage.** A ring with too many unhealthy devices stops the rollout, and later rings do not start. Limit: the last ring tolerates one unhealthy device.
- **Rollback needs no model.** The stop decision is plain code. Limit: "rolled back" is a status in a simulation, and nothing is redeployed.
- **A model's cause must match the cited logs.** The cause must be a known one, and each cited device must have failed with that cause's error line. Limit: its written reason is not checked, and one device is enough.
- **A person approves the fix.** The server refuses approval until a diagnosis has produced a fix. Limit: no name is asked, and the fix is written in advance for the planted fault.

![A diagnosis with its evidence checks and the proposed change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-device-ring-rollout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[domain.py: devices, rings, checks]
  A --> L[llm.py: diagnosis]
  L --> D
  A --> E[evaluate.py: labelled cases]
  E --> D
  L -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| State | The last 300 runs, in memory |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest, ruff and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/warehouse-device-ring-rollout
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m wdrollout.evaluate
uvicorn wdrollout.api:app --port 8080   # open http://127.0.0.1:8080
```

For a model diagnosis, set `LLM_GATEWAY_URL` to a gateway that accepts chat-completions
requests. The request sends no key and no model name.

## Technical details

- **Without a model:** **Use the log rules only** matches a known error line in each failed log. The same rules answer with no gateway set, or when a model answer fails the check.
- **What the model sees:** the causes and their error lines, the release note, the failure count and the logs of two failed devices. The gateway also gets an address for the caller, which a forwarding header can set.
- **Malformed replies:** some replies of the wrong shape, such as a cause given as a list, make the request fail.
- **Gate limits:** the faults are planted per release, so each result is known in advance. The evaluation cases were written with the rules and catch regressions only.
- **Not included:** a real pipeline, SSH, firewall or containers.
