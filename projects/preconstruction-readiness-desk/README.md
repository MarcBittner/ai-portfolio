# Design package readiness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://preconstruction-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a fiber or data center design is priced and sent to the field, someone has to know it
is complete. This app checks each design package against written standards, blocks release
while a check fails, and shows who has the hours to fix it.

**Live demo: [preconstruction-readiness-desk-demo.tanglement.dev](https://preconstruction-readiness-desk-demo.tanglement.dev)**

All packages and engineers are invented.

![Four design packages, two of them blocked, and the review of the first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/preconstruction-readiness-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Open findings reads 9, PKG-101 shows seven, and D. Rios is over capacity.
2. In the PKG-101 review, press **Draft RFI** on the first finding. A request for information appears, with who wrote it.
3. Press the other button on each of the seven findings, such as "Reissue BOM at rev D". Then press **Release to estimating and field**. Released reads 1 of 4 and the lessons log lists seven entries.
4. Set the engineer for PKG-102 to N. Okafor. D. Rios drops to 14 h of 32 h.
5. Press **Export review to Excel** to get a Findings sheet and a Workload sheet.

## What it does

The page has these main parts.

- **Packages:** soonest bid first, with status, open findings and the assigned engineer.
- **Readiness review:** each failed standard with its evidence, a fix button and **Draft RFI**.
- **Workload:** hours assigned against weekly capacity, with work outside an engineer's specialty flagged.
- **Lessons log:** which standard failed and how it was closed.

## How the AI is kept honest

- **The checks are code, not a model.** Cable slack, conduit fill and link loss are calculated, and the rest compare stored fields. Drafting a request does not open or close a finding.
- **A draft needs the package id and a question mark.** A draft in text that lacks them is swapped for a house template, and the page says why. This is a text match.
- **Draft numbers are compared with the evidence.** A plain number found in neither the evidence nor the package id rejects the draft. Numbers in other forms, and invented facts, can pass.
- **The server refuses to release a package with an open finding.** The greyed out button is only a convenience. The fix buttons edit sample data, so they prove nothing about real drawings.

![A drafted request for information, with what was checked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/preconstruction-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> R[Standards in code] --> D[(Sample data in memory)]
  A --> M[Model gateway] --> C[Draft check] --> P
  C -->|fails| T[House template] --> P
  A --> X[Excel export]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Excel export | openpyxl |
| Page | One HTML file with its own script |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/preconstruction-readiness-desk
pip install -e ".[dev]"
pytest -q
uvicorn readiness.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Standards:** 10% cable slack and 40% conduit fill. Loss uses 0.5 dB per km, 0.3 dB per splice and 0.75 dB per connector pair, against each package's budget.
- **Other checks:** matching drawing and parts list revisions, an open RFI, a redline not in the drawings, an unapproved submittal, and a second review on large-customer packages.
- **Sharing:** one set of data for all visitors. It is reset on restart or with the reset button.
- **Privacy:** there is no sign-in. With a model configured, the finding is sent to the gateway. Nothing is sent to a design team.
- **Without a model:** with no gateway set, the template writes the RFI and the page says so.
- **Tests:** pytest covers the math, release blocking, reassignment, the Excel export and the draft number check.
- **Not included:** importing drawings, building model checks, a database and accounts.
