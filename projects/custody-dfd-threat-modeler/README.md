# Threat review for a Bitcoin custody design

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://custody-dfd-threat-modeler.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A team that holds Bitcoin for customers has to decide whether a design is safe enough to
build. This app lists the security threats in a description of the system, scores them,
says ship or hold, and shows which single change helps most.

**Live demo: [custody-dfd-threat-modeler.demo.tanglement.ai](https://custody-dfd-threat-modeler.demo.tanglement.ai)**

The systems are invented. No real chain, keys or funds are involved.

![A withdrawal design with its verdict, exposure score and suggested changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/custody-dfd-threat-modeler/docs/main.webp)

## Try it

1. Press **Load** in the card **Withdrawal path v1 (as drawn by the team)**. The verdict is HOLD, with critical threats and an exposure score of 314.
2. Under "Biggest wins", press **Apply** on the first row. Exposure drops to 294, and a line counts what closed since you loaded the design.
3. Press **Load** in the card **Withdrawal path v2 (after the first review)**. One threat is left and the verdict is SHIP WITH CONDITIONS.
4. In the ledger's row, set `restore_tested` to true. The verdict becomes SHIP.
5. Press **Design review note** to read the written summary, or **Download CSV** for the full list.

## What it does

- **Components and flows:** the design as two tables. Change a setting, such as whether a signing key is in a hardware security module, and the model runs again.
- **Result:** the verdict, the open exposure (the sum of likelihood times impact), and counts by rating and by STRIDE, a common set of six threat types.
- **Biggest wins:** up to five single changes, ordered by how much exposure each removes.
- **Threat register:** every threat with its control and framework references. Open ones also get a due date.

The page edits settings only. It does not draw a diagram, and it has no button to add a
component. A new design can be sent to the API.

## Why it is built this way

- **Threats come from the design.** Rules run over flows, processes, stores, signers and outside parties, so a component sent through the API with its settings is scored by the same rules. They read what the design declares, not a real system.
- **The verdict is a fixed rule.** Any open critical threat means HOLD, and so do three high ones. A remaining high or medium means SHIP WITH CONDITIONS. No model is involved.
- **A suggested change is measured before it is shown.** The app applies it to a copy of the design and scores the copy. It tries one setting at a time, not combinations.
- **Threats that are not open stay visible.** The register keeps them, marked mitigated. That also covers a check that does not fit the part, such as traffic inside one zone.

![The suggested changes after one has been applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/custody-dfd-threat-modeler/docs/after.webp)

A threat scores higher when its flow starts on the internet, or when an internet flow
reaches the component. The rating sets the due date: 7 days for critical, 30 for high and
90 for medium.

## Architecture

```mermaid
flowchart LR
  B[Browser page holds the design] -->|JSON| A[FastAPI app]
  A --> V[Design checks]
  V --> R[Threat rules]
  R --> S[Scores and verdict]
  R --> N[Try each fix on a copy]
  S --> B
  N --> B
  S --> X[CSV and review note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML page with an inline script, no build step |
| Storage | No database; the design travels with each request |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or later and a Unix shell.

```bash
cd projects/custody-dfd-threat-modeler
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8079.

## Technical details

- **Privacy:** there are no accounts, and the server keeps no design between requests. The page holds it, so a reload starts over.
- **Sample designs:** two versions of a withdrawal path and a Lightning payout add-on.
- **API:** `POST /api/analyze`, `/api/register.csv` and `/api/review.md` take a design. `/api/apply` takes a design and a change, and `/api/compare` takes two designs. `GET /api/samples` lists the samples.
- **Input checks:** an unknown zone, kind or flow end gets HTTP 422, as does an unknown text value for a setting with a drop-down. Some bodies of the wrong shape, such as a component that is not an object, end in a server error.
- **References:** each rule names OWASP, NIST or CIS entries. They are a starting map, not an audit result.
- **Tests:** `tests/` covers the sample designs, each signer control, the internet likelihood rule, the measured changes, the exports and the API.
- **Not included:** reading real infrastructure or cloud settings, assessing a real system, or replacing a reviewer.
