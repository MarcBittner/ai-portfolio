# Engineering Deployment Kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://engineering-deployment-kit-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A tool that sizes the equipment of a data centre has to fit each customer's own standards, drawings
and task tracker. This app reads a customer's standards, works out the cooling and power they need,
compares that with the customer's model, and delivers the package (equipment sizes, drawing layer names
and a document list) or holds it with a list of open items.

**Live demo: [engineering-deployment-kit-demo.tanglement.ai](https://engineering-deployment-kit-demo.tanglement.ai)**

The three customers and their projects are invented.

![A held package: three open items after reading the standards and sizing the hall](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-deployment-kit/docs/main.webp)

## Try it

1. Press **1. Hyperscale hall: read the standards and size it**. The package is held with three open items: a drawing layer without a rule, one cooling unit too few (22 of 23) and two UPS modules too few (26 of 28).
2. Press **2. Hyperscale: add the missing CAD layer rule**. The layer item is gone and two are left.
3. Press **3. Hyperscale: regenerate the BIM schedule and deliver**. The counts now match and the package is delivered.
4. Press **4. Edge sites: a standard the engine cannot model**. This customer asks for 2N+1 power. The engine does not support that, so the package is held.
5. Press **5. Colocation build: the other customer's formats**. The tracker items now use other field names, and the package is held for one missing cooling unit.

## What it does

| Part | What it does |
|---|---|
| Deployment stages | Five stages, from reading the standards to the package, each marked OK or open |
| Engine sizing | Load, cooling units, UPS modules and generators, worked out from the standards |
| CAD/BIM layer mapping | Each drawing layer next to the customer's own name for it |
| Open items | What blocks the package, with how serious it is |
| Document register | Five document numbers in the customer's format |

## Why it is built this way

- **A line that is not understood becomes an open item.** Eleven rules read the standards, and a rule has to match the whole line. Limit: a line that is missing is not reported. Without the power redundancy line the app assumes 2N and can still deliver. Without the racks, margin or document number line the run stops with an error.
- **An open item holds the package.** Layers without a rule, counts that differ from the model, and document numbers in the wrong format all count. Limit: the comparison covers cooling units and UPS modules. Generators are sized but not compared.
- **An unsupported standard blocks delivery.** The engine knows N, N+1, N+2 and 2N. Another value is written down as a serious open item. Limit: the page still shows sizes for that customer, worked out with a stand-in value.
- **Open items use the customer's field names.** The same item is a "title" for one customer and a "subject" for another, with due dates counted back from the deadline. Limit: the text is shown on the page, not sent. The field names come from the sample settings, not from the standards document.

![A standard the engine does not support, and the package on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-deployment-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|customer and options| A[FastAPI app]
  A --> P[pipeline.py: five stages]
  P --> S[standards.py: read the document]
  P --> E[engine.py: sizes]
  P --> C[connectors.py: layers, counts, documents, tracker items]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Data | Three sample customers in `standards.py`, no database |
| Tests | pytest with the FastAPI test client, ruff for style |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://127.0.0.1:8031>.

```bash
cd projects/engineering-deployment-kit
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Sizing:** racks times power per rack, plus the customer's margin. Cooling gets another 10%. A cooling unit loses 1% of its capacity for each degree above 35 C. The generator is the smallest standard size that fits, or several of the largest.
- **Regenerating the model:** step 3 copies the engine's counts into the sample model. No drawing file is read or written.
- **Layer rules:** a new rule is accepted as given. The app does not check that the name follows the customer's scheme.
- **Date:** the sample is fixed at 21 December 2026, with the deadline 10 days later.
- **Privacy:** there is no sign-in, and the app saves nothing a visitor does.
- **Tests:** unknown lines and values, heat and redundancy, the missing layer rule, a count that differs, the unsupported standard, document numbers, field names, and the API.
- **Not included:** uploading your own standards, real CAD or tracker connections, and a package file to download. No language model is called.
