# Harness Diagram Merge Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://harness-diagram-merge-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Two engineers edit the same wiring diagram at once. One makes a wire thinner to save weight, the
other gives a sensor more power. Both edits are fine alone. Together the sensor loses the voltage
it needs. This app merges the edits, calculates the wiring again, and says what broke and how to fix it.

**Live demo: [harness-diagram-merge-check-demo.tanglement.dev](https://harness-diagram-merge-check-demo.tanglement.dev)**

The rover, its loads and its limits are invented.

![Two engineers' views of one wiring harness, each with live currents and voltages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/harness-diagram-merge-check/docs/screenshot.png)

## Try it

1. Press **1. Harness goes offline and thins W3 to 18 AWG**, then **2. Payload raises LIDAR to 110 W**. The left drawing says **Working offline, 1 edit waiting**. The right one still passes every rule.
2. Press **3. Harness reconnects**. Both edits land, and the table shows LIDAR at 22.36 V and 22.38 V with either edit alone, but 21.04 V with both. It needs 22 V. **Release to build** is now refused.
3. Type `W3` in **Wires to leave alone** and press **Find a fix**. With W3 locked, the rule search offers LIDAR its own feed from the fuse panel. Press **Apply fix**, then **Release to build** and **Download wire list**.
4. Press **Reset sample data**. In the left drawing press **Work offline** and set **Gauge** to 18 AWG. In the right drawing click the **W3** label and set **Gauge** to 12 AWG. Press **Reconnect** on the left. Neither value is lost: the page holds the late one and asks you to choose.

## What it does

| Part | What it does |
|---|---|
| Two drawings | Each is a separate live connection. Drag parts, edit wires and loads, add or delete wires, work offline |
| Drawing status | Current revision, copper weight, every broken rule, and the release button |
| Merge result | The failing value with each side's edits alone and with both |
| Held edits | Values changed on both sides, settled by a person |
| Fix finder | Wiring changes that clear every rule, with the copper each one adds |
| Revisions | Who changed what |

## How the AI is kept honest

- **A model's fix is solved before it is shown.** The change is made on a copy of the drawing and every rule runs again. If one still fails, the change is thrown out and the page says why.
- **It may only change wires.** An answer that lowers a load, shortens a wire, adds one shorter than the route it follows, or touches a wire you locked is refused by code.
- **It works without a model.** A search tries one and two wire changes and a separate feed, and offers the lightest that pass. The page says whether a model or the search found each fix.
- **The solver writes the numbers.** Voltages and weights beside a fix are calculated, never copied from the model's answer.
- **A fix fits one revision.** If anyone edits the drawing after a fix was tested, applying it is refused.

![The merge result: each edit passes alone, both together fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/harness-diagram-merge-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Harness drawing] <-->|WebSocket| R[Room: orders and merges edits]
  B[Payload drawing] <-->|WebSocket| R
  R --> S[Solver: voltage, current, heat]
  R --> F[Fix search]
  F --> S
  M[Language model, optional] --> C[Answer checks] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 19, SVG, Vite |
| Server | Python 3.11, FastAPI, WebSockets |
| Solver | NumPy |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/harness-diagram-merge-check
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
sh start.sh                  # http://localhost:8080
```

## Technical details

- **Merging:** each edit carries an id and the revision it was made on. Edits to different values both land. A value someone else changed since then is held. Positions on the sheet take the last move.
- **Dropped lines:** unanswered edits stay in the page and are sent again after a reconnect. The server remembers each id, so an edit lands once.
- **Solver:** loads draw constant power, and wire resistance rises with heat. Newton's method finds the voltages, inside a loop that settles wire temperatures. If no steady state exists, the page says so.
- **Rules:** minimum load voltage, 105 °C insulation, fuses loaded to 80 percent at most, and fuses small enough to protect the wires behind them.
- **Privacy:** no sign-in. Each visit opens its own drawing under a random address, and anyone with that address can edit it. Drawings live in memory only and are lost on restart. With a model connected, the drawing's values are sent to it.
- **Limits:** cooling and bundling are simple estimates, and loops are treated roughly when checking fuses. This is not a certified design tool. A drawing stops at 24 wires and 300 revisions. The server sends the whole drawing on each change, which suits this size only.
- **Not included:** undo, new parts, accounts, saved files. Closing the page loses edits made offline.
