# Priced backup service offers from a runbook

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

An IT provider that sells backup as a service has to say what each customer is really
getting and what it costs. This app reads a backup and restore runbook, matches its
wording to a service tier, lists what is missing for the next tier, and prices it.

No live demo runs at present, so run it on your own machine with the commands below.

All runbooks, partners, prices and costs are invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-service-offer-builder/docs/main.webp)

## Try it

Start the app (see Run it) and open http://127.0.0.1:8071.

1. Press **4-hourly, immutable, second region**. The runbook supports Silver. You see the gaps to Gold, a monthly price, the sizing and a price for each tier.
2. Under **Review gate demo**, press **Check an over-promising draft**. The draft is blocked, with each reason listed.
3. Press **Runbook with gaps (not sellable yet)**. The page lists what is still missing for the entry tier and marks the price as indicative.
4. Press **Runbook that tries to promote itself**. The text asks to be classed as Gold, and it stays Bronze.
5. Press **Show adoption tracker** to see which invented partners launched after a workshop and which stalled.

## What it does

| Part of the page | What it does |
|---|---|
| Pick a runbook | Five samples, or edit the text and press Build offer |
| Runbook assessment | Tier supported and the gaps to the next one |
| Priced offer | Monthly price, price per TB, sizing and cost parts |
| Tier ladder | The price of each tier for the same footprint |
| Compliance fit | GDPR, HIPAA and SOC2, judged from the runbook and the offered tier |
| Service description | Short customer copy, then the review gate's verdict |
| Roadmap recommendations | Roadmap items that match a partner's gaps or needs |
| Adoption tracker and eval | Workshop-to-launch figures, and the built-in test cases |

## How the AI is kept honest

A model is optional. It writes the service description and the roadmap notes. Without one, templates are used.

- **Code computes the tier and the price.** Patterns read the runbook and arithmetic prices it. The limit: the patterns match words, not meaning. "There is no off-site copy" still counts as an off-site copy, and "Immutability is not enabled" still counts as immutable.
- **The description is written from computed facts, not from the runbook text.** The model gets the tier, its targets and retention, whether it is immutable, and the price. The limit: its wording can still be wrong in ways the gate does not check.
- **Template text is labelled as a template.** For example, the label reads that no gateway is configured, or that a draft was blocked. The limit: the label says nothing about whether the text is right.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-service-offer-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Runbook text] --> P[Pattern reader] --> T[Tier and gaps] --> C[Price calculator]
  C --> F[Computed facts] --> M[Model or template] --> G[Review gate]
  G -->|passed| S[Service description]
  G -->|blocked| X[Template] --> S
  Q[Partner gaps] --> Y[Tag match against roadmap] --> N[Model or template note] --> H[Review gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Python code, with no database |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8071.

```bash
cd projects/msp-service-offer-builder
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Reading:** backup frequency is read from words like nightly or hourly, or "every N hours". Other phrasings can be missed or misread.
- **Tiers:** the tier targets, margins and storage costs are in `catalog.py`. They are planning inputs, not market prices.
- **Sizing:** one full copy plus the daily change over the offered tier's retention period, divided by the tier's data reduction ratio.
- **Price:** storage, operations labour and a fee for each workload, divided by one minus the margin. Ticking the sovereign region box raises the cost.
- **Compliance:** a yes or a list of missing items from a few stated commitments. It is not a compliance assessment.
- **Data handling:** the runbook is read on the server and is not saved. With a gateway set, computed facts, roadmap entries, partner customer counts and the visitor's address are sent to it.
- **Tests:** the eval cases were written to the tier rules and the review gate. They catch regressions and do not score a model.
- **Not included:** no sign-in, and no backup system is contacted.
- **Container:** the `Dockerfile` serves on `$PORT`, and answers at `/health`.
