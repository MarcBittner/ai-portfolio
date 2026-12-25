# What does this change do to the automatic shutdown?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bwr-change-impact-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

An engineer updating a reactor's controls needs to know what a change does to the automatic
shutdown, which a drawing may not show. This app checks a change package against requirements,
tries single equipment failures and lists checks to run again.

**Live demo: [bwr-change-impact-review-demo.tanglement.dev](https://bwr-change-impact-review-demo.tanglement.dev)**

The plant, the design and the numbers are invented. This is not an engineering tool for a real plant.

![A change package returned with the requirements it breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bwr-change-impact-review/docs/main.webp)

## Try it

1. Open the page. **CP-101** is selected and reads: Return the package: 3 requirements not met. The response is too slow, the filter adds too much and the reset clears itself.
2. Set **Input filter (ms)** to 5 and **Half scram reset** to **Operator resets**. The requirements are now met, and a written 10 CFR 50.59 evaluation is still needed.
3. Press **CP-102**. One failed input card now defeats the shutdown.
4. In the **Input card** column, set channel A2 to "Card A2" and channel B2 to "Card B2". No two channels share a card, and the change screens out.
5. Press **Download review record** for a Markdown file of the findings.

## What it does

| Part | What it shows |
|---|---|
| Change package | The installed design and prepared packages, including a revised one |
| Proposed design | Input cards, power supplies, trip unit and other settings, open to editing |
| Requirements and traceability | Status, evidence, owner and verification for each requirement |
| Single-failure analysis | What happens when one transmitter, input card or power supply fails |
| Licensing basis | Suggested answers to screening questions under 10 CFR 50.59, the US rule on changes |

The shutdown, called a scram, needs one of two channels in trip system A and one of two in B.

## Why it is built this way

- **Failures are tried one at a time, in both directions.** The app looks for a shutdown that would not happen and one that happens for no reason. The limit: only transmitters, input cards and power supplies are failed.
- **A changed input means verify again.** A requirement that is still met gets that status when a design setting it depends on changed. The limit: those dependencies are hand-written, and a parent requirement is marked too.
- **The licensing screen only suggests.** The determination stays with an engineer. The limit: it asks four fixed questions.

![Two channels on one input card defeating the shutdown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bwr-change-impact-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] -->|design| A[FastAPI app]
  A --> T[Requirement checks]
  A --> F[Single failures through trip logic]
  F --> T
  T --> S[Screening questions]
  T --> P
  F --> P
  S --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file |
| Data | none stored |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/bwr-change-impact-review
pip install -e ".[dev]"
pytest -q
uvicorn bwrchange.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **API:** the page sends the design to `/api/review` and `/api/record`. FastAPI serves its own description at `/docs`.
- **Input:** a card or supply table sent to the API names channels A1, A2, B1 and B2. The filter takes 0 to 200 ms.
- **Privacy:** there is no database and no sign-in. No model is used.
- **Tests:** the trip logic, each change package, shared card and shared supply failures, and the API.
- **Not included:** a full failure analysis with rates, common cause analysis, or more than one trip parameter.
