# Verified copilot on a schematic canvas

[![Live demo: none listed](https://img.shields.io/badge/live_demo-none_listed-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/artifact-demo#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An engineer checking a circuit board design has to find the faults, fix them and get the fix
signed off. This app marks faults on a drawing of the board, suggests a part change, checks it
with code, and will not export the parts list until the faults are cleared.

**Live demo: [no public address is listed, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/artifact-demo#run-it)**

The board, its parts and the reviewers are invented.

![The board drawing with its findings and a proposed capacitor](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/artifact-demo/docs/main.webp)

## Try it

1. In the findings list, choose "U3 has no decoupling capacitor" and press **Propose a fix**. A dashed capacitor marked "proposed" appears on the drawing.
2. Press **Re-check**. The Decoupling row turns to Pass and the other four rows are unchanged.
3. Press **Send to review**. Pick the other lead under **Reviewer** and press **Approve**: it is refused. Then press **Sign as** and **Approve**. Checkpoint v2 lists the added part.
4. Press **Clear the remaining** to approve a fix for each open finding, then press **Export BOM**. The parts list appears as CSV.

## What it does

| Part | What it does |
|---|---|
| Canvas | Draws the board; drag to pan, scroll to zoom |
| Findings | Lists the open faults; choosing one shows its figures |
| Propose and verify | Shows a suggested change as a dashed edit and re-runs the five rules |
| Review and release | Takes a reviewer's approval or rejection |
| Checkpoints | Lists the imported board and each approved version with what changed |
| Bill of materials | Lists the parts and exports them once findings are cleared |
| Reset the board | Restores the starting design |

## How the AI is kept honest

- **Code computes the findings.** Five rules cover regulator heat, capacitor voltage margin, LED current, pull-up timing and decoupling. A change of an allowed kind passes when its finding clears and no new one appears. Limit: no check that such a part exists, so a thermal resistance of 0 passes.
- **The server re-checks a change at approval.** Limit: the page lets you open the review tab and approve without pressing **Re-check** first.
- **Each rule needs one named lead.** Power rules need the power lead and signal rules the signal lead. The other lead's name gets a 403. Limit: there is no login, so a caller can send that name. **Clear the remaining** approves each fix under the required lead's name with no one signing.
- **The parts list export waits for the findings.** It answers 409 while any finding is open. Limit: the parts table itself is visible before that.
- **A model is optional and its change is re-checked.** A change that fails the check is dropped and code proposes instead, with a note. Limit: some badly shaped replies, such as an empty list of choices, end in a server error.

![The five rules re-run on the edited design](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/artifact-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> N[Netlist reader]
  A --> R[Electrical rules]
  A --> P[Proposer]
  P -->|optional| G[LLM gateway]
  P --> R
  A --> S[(Sessions in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | React, TypeScript, Vite, an SVG drawing |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 or newer, and Node with npm.

```bash
cd projects/artifact-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm run build
npm test
cd ..
STATIC_DIR=web/dist uvicorn artifactdemo.api:app --port 8080
```

Then open port 8080 on your machine. With `LLM_GATEWAY_URL` set, a selected finding offers a box to ask a model for the proposal.

## Technical details

- **Board:** one invented sensor board with five planted faults, written in KiCad netlist text and read back by the app.
- **State:** each visitor gets a session, found by a cookie and kept in memory. Past 300 sessions, the least recently used one is dropped.
- **Waiting:** if the server sends nothing for 6 seconds, the page tries once more, and after a second silence shows an error. A slow model can trigger this.
- **Privacy:** when you ask the model, your address (from `x-forwarded-for`, or "anon") goes to the gateway as `x-visitor-id`, with the finding and part.
- **Not included:** user accounts, several people editing together, uploading your own design, circuit simulation beyond the rules.
