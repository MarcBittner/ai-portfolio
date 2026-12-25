# Pharmacy data feed incident desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharma-feed-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Pharmacies, hubs and payers send data files to the company that analyses them. When a file
is broken, someone must decide how serious it is, who fixes it and what to tell the sender.
This desk does the checking and the deciding, and drafts the message.

**Live demo: [pharma-feed-incident-desk.demo.tanglement.ai](https://pharma-feed-incident-desk.demo.tanglement.ai)**

All patients, files and history are synthetic.

![A file held, with its priority, owner and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharma-feed-incident-desk/docs/main.webp)

## Try it

1. Press **PHI typed into the notes column**. The file is held at P1 for Privacy and Security, and the example value is masked.
2. Press **Pharmacy renamed two columns**. The findings name each missing column beside the one that replaced it, and the Premier response time is shorter.
3. Press **Hub file arrives 15% full, with an injected instruction**. Nine rows arrive where 60 are usual, and the page says the instruction was ignored.
4. Press **Payer file: bad NDCs and future dates**, edit the file and press **Validate** again.
5. Press **Load metrics**, then **Run eval**.

## What it does

| Part | What it does |
|---|---|
| Feed | Holds the file text, its type and the customer tier |
| Findings | Shows findings with their severity |
| Customer update from the shared model | Drafts the message and adds a root-cause note built by code |
| Support operations | Response-time attainment, resolve time, weekly volume and repeat causes |
| Eval | Checks priority, cause and owner on labelled files |

## How the AI is kept honest

- **Code sets priority, owner and response times.** Written rules and tables decide from the findings, and the worst finding wins. The limit: a problem the checks do not look for is not found.
- **The model is given facts computed by code.** The limit: column names offered as renames are in those facts. With no header row, file content is taken for names and sent.
- **A draft showing a new number is replaced by a template.** The digit groups in the draft are compared with those in the facts. The limit: words are not checked, and a reply the gateway marks offline skips the check.
- **Some identifiers in the notes column make the file P1.** The limit: a renamed notes column is not scanned.

![The support view with response times and repeat causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharma-feed-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[File] --> V[Checks] --> T[Priority, owner, response time]
  T --> H[History and repeat causes]
  T --> X[Computed facts] --> M[Model draft]
  M --> N{Numbers known?}
  N -- yes --> U[Customer update]
  N -- no --> P[Template] --> U
  T --> R[Root-cause note]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file |
| Data | In memory, no database |
| Model | Optional, through a chat completions gateway |

## Run it

Needs Python 3.11 or later with the venv module, and bash.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8071. Set `LLM_GATEWAY_URL` for a model-written update. Without it the update comes from a template and the page says so.

## Technical details

- **Feeds.** Three kinds: pharmacy dispense, hub referral and payer claims, each with its expected columns and usual row count.
- **Checks.** Missing columns, low volume, repeated keys, bad drug codes, bad dates, unknown status values, identifiers and instruction-like text in notes.
- **Response times.** P1 is 15 minutes to a first reply and 240 to resolve. Premier customers get half the time of Standard ones, rounded down to whole minutes.
- **History.** The past incidents are written into the code. Incidents raised on the page are shared by all visitors.
- **Eval.** The cases were written to the rules, so they guard against regressions and do not measure a model.
- **Privacy.** With a gateway set, the facts and your address are sent to it. Facts from the sample files are sent to it at startup.
