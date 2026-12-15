# artifact-demo

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-checks%20API-009688.svg) ![React](https://img.shields.io/badge/React%2018-TypeScript%20SVG%20canvas-61dafb.svg)

**Live:** https://artifact-demo.demo.tanglement.ai

A verified copilot on a live schematic canvas: a synthetic sensor board is drawn as a pannable, zoomable system schematic, design-check findings pin to their parts, a proposed fix appears as a dashed ghost edit, the rules re-check the edited design, and a named reviewer approves it into a checkpoint with a diff. The bill of materials stays blocked until every finding is cleared. All boards, parts and people are synthetic.

Independent portfolio demo built for Artifact; not affiliated with Artifact and not their product.

## Try it (about three minutes)

1. Hover a finding in the list: its net lights up on the canvas. Drag to pan, scroll or use the buttons to zoom.
2. Pick the U3 decoupling finding and press **Propose a fix**. A dashed capacitor C4 appears beside U3.
3. Press **Re-check**: the Decoupling rule flips to pass and the other four rules are unchanged.
4. **Send to review**, sign as the required reviewer (the page names who, per rule) and **Approve**. Checkpoint v2 lists the added part. Signing as the wrong reviewer is refused.
5. Clear the remaining findings, then **Export BOM**. Before that the export returns 409.

## Why this fits Artifact

Artifact builds a collaborative, version-controlled ECAD tool with automated design checks, an AI copilot, checkpoints and release with required reviewers, in React, TypeScript and Python. This demo builds that loop at small scale, as a working system:

- **A canvas, not a form.** Findings sit on a rendered system schematic (SVG, React and TypeScript), pinned to the part or net they concern.
- **The copilot proposes, code decides.** Each finding is a calculation you can read. A proposed change is applied to a copy of the design as a ghost edit, and every rule runs again on the edited graph. It can be approved only if the finding clears and nothing new appears.
- **Checkpoints and required reviewers.** Approving creates a named version with a diff. Power rules need the power lead, signal rules the signal lead.
- **Release gate.** The BOM export is refused until no finding is open.

Not claimed: real-time multi-user collaboration, physics simulation beyond the rule checks, ECAD library depth. Everything runs on one invented board.

## Where AI is used

Nowhere on the guided path. Proposals come from a rules engine, labelled "Rules engine (no model)". If `LLM_GATEWAY_URL` is set, the page offers to ask a model for the proposal instead; the answer is applied to a copy, re-checked by the same rules, and thrown away if it fails. A model never decides a pass, a fail or an approval.

## Run it

```bash
cd projects/artifact-demo
pip install -e ".[dev]"
(cd web && npm ci && npm run build && npm test)
STATIC_DIR=web/dist uvicorn artifactdemo.api:app --port 8080
pytest -q
```

State is per visitor session (a cookie) and held in memory; **Reset the board** restores the seed.

## Technical details

| Piece | File |
| --- | --- |
| KiCad netlist (S-expression) reader | `src/artifactdemo/netlist.py` |
| Electrical checks and change verification | `src/artifactdemo/physics.py` |
| Component coordinates and bus rows for the SVG | `src/artifactdemo/layout.json` |
| Proposals: rules engine, optional model answer re-checked | `src/artifactdemo/proposer.py` |
| Ghost edit, per-rule re-check, checkpoint diff, BOM, sessions | `src/artifactdemo/review.py` |
| REST API and static page | `src/artifactdemo/api.py` |
| SVG canvas (pan, zoom, pins, ghost parts) | `web/src/Canvas.tsx`, `web/src/wires.ts` |
| Panels and review flow | `web/src/App.tsx` |

| Endpoint | What it does |
| --- | --- |
| `GET /api/state` | design, layout, findings, proposals, checkpoints, BOM gate |
| `POST /api/proposals` | propose a fix and return its ghost edit |
| `POST /api/proposals/{id}/recheck` | rule-by-rule pass or fail on the edited design |
| `POST /api/proposals/{id}/decision` | approve or reject; needs the required reviewer (403 otherwise, 422 if missing) |
| `GET /api/bom/export` | BOM as CSV, 409 while findings are open |
| `POST /api/reset` | restore the seeded board for this session |
| `GET /health` | 200 |

The board is the same invented sensor board as the schematic intake demo (regulator, MCU, I2C sensor, LED), ported into this project with its own layout. Tests: `pytest` for the checks and review flow, `vitest` for the canvas and the ghost edit.
