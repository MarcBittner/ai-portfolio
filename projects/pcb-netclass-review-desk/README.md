# Circuit board net-class review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pcb-netclass-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A circuit board drawn by an automatic router still needs an engineer to check it. This app
circles rule violations on the board, shows a proposed change where it can find one, and
waits for you to approve it.

**Live demo: [pcb-netclass-review-desk.demo.tanglement.ai](https://pcb-netclass-review-desk.demo.tanglement.ai)**

The boards are invented.

![A circuit board with violations circled and a proposed fix below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pcb-netclass-review-desk/docs/main.webp)

## Try it

1. The first violation, a narrow trace on VBUS_5V, is already selected. The change is drawn in green and listed as a diff. Press **Approve fix**.
2. Pick the violation on 3V3_RAIL, tagged **needs engineer**. The page says that widening the trace would create new spacing violations.
3. Press the button labelled "Suggest a class for VIN_48V", then **Approve class**. A spacing violation between TEMP_SENSE and VIN_48V appears.
4. Press **Explain the risk**. The line under the answer says whether a model or the checker wrote it.
5. Press **Run eval** to see how many planted faults are caught and fixed. **Reset board** starts over.

## What it does

| Part | What it does |
|---|---|
| Board | Draws traces and vias and circles violations |
| Selected violation | Shows the measurement, the diff or why there is none, and the explanation |
| Violations | Marks each one "fix ready" or "needs engineer" |
| Eval: planted faults | Reports results per rule |

The rules cover trace width, trace spacing, via count and length matching within a differential pair.

## How the AI is kept honest

- **Violations and fixes come from code, not the model.** Geometry checks measure a simplified board: spacing is checked between traces, while vias are only counted.
- **An offered fix has been re-checked.** It is applied to a copy of the board and the four rules run again. The violation must be gone, with no new one. A violation already listed can still get worse, because the comparison uses rule and net names, not distances.
- **A name rule can overrule a suggested class.** If the name rules read a net as high voltage and the model names a different class, high voltage is suggested. After a check for USB names, the rules look for 24V, 36V, 48V or 60V, or HV as its own underscore-separated word. You can also pick another class before approving.
- **Explanations get a narrow number check.** Some standalone numbers in the model's answer are compared with the checker's violation and fix sentences, and a mismatch brings back those sentences. Numbers joined to letters, written in words or used wrongly can get through.
- **The page asks before it changes the board.** It records a change when you press **Approve fix** or **Approve class**. The API replays whatever steps a caller sends: it rejects an unverified fix, but accepts a class step that lowers a net's class.

With no model configured, name rules suggest the class, the checker's sentences explain the violation, and the page says so.

![The spacing violation that appears once VIN_48V has a class](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pcb-netclass-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|approved steps| A[FastAPI]
  A --> R[Replay on the sample board]
  R --> C[Rule checks]
  C --> F[Fix candidates, re-checked]
  A --> S[Suggest and explain]
  S -.->|optional| M[Chat-completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with inline script and SVG |
| Model | Optional chat-completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/pcb-netclass-review-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m pcbreview.evalrun
uvicorn pcbreview.api:app --port 8080   # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to the base address, without `/v1`, of a chat-completions endpoint that needs no key. Set `LLM_MODEL` if the endpoint requires a model name.

## Technical details

- **No database:** the page holds the approved steps and sends them along. The server replays them from the sample board, so reloading starts over.
- **What the model receives:** the class list and net names for a suggestion; the violation and fix sentences for an explanation. It also gets an `x-visitor-id` header.
- **Limits:** a request takes up to 30 steps. Traces are line segments on two layers. Pads, copper pours, impedance and thermal rules are not modelled, and the rule values are illustrative.
- **Eval:** 25 planted faults per rule on simple parallel routes, with a fixed seed. Passing does not show how it would do on a production board.
