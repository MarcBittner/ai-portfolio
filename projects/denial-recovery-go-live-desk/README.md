# Denial Recovery Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://denial-recovery-go-live-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Whoever rolls out a claim denial service to medical practices has to know which ones will miss
go-live or the recovery they bought, and why. This desk shows that for each customer and works
through the claim file problem blocking one of them.

**Live demo: [denial-recovery-go-live-desk.demo.tanglement.ai](https://denial-recovery-go-live-desk.demo.tanglement.ai)**

The practices, people, payers and claims are invented.

![The customer board with status, stage and recovery against contract](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-recovery-go-live-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Customers** shows 4 of 8 at risk, with the recovery sold and recovered so far.
2. Press **Claim files**. It reads 24 of 50 claims matched. Tick **Ignore leading zeros** and **Ignore practice prefix (NG-)**, then press **Run claim match**. It reads 48 of 50, under the 98 percent bar.
3. Press **Add to client request list** to draft the message asking for the two missing claims. Nothing is sent.
4. Press **Customers**, then **Northgate Orthopedics**. Press **Mark received** on the training session and on the missing rows. Each exit criterion reads **Met**.
5. Press **Team** and set **Pay on** to **Customer outcomes**: a different person earns most. Type 12 into **New product rollouts next quarter** and press **Plan capacity**.

## Screens

| Screen | What it does |
|---|---|
| Customers | Lists status, stage and recovery for each practice, with its exit criteria and requests |
| Claim files | Matches the remittance file against the practice's claims export |
| Team | Splits a bonus pool under two pay rules and estimates hires |

## Why it is built this way

No language model is used.

- **An open exit criterion sets the stage.** The first one in order decides. The limit: any visitor can mark a request received or lower the match bar.
- **Cleanup rules are switches.** **Run claim match** applies them and lists the claims still unmatched. The limit: claims are matched by id, and a differing billed amount still counts as a match.
- **Recovery is judged against the contract.** A live pilot below 90 percent of pace is at risk. The limit: recovered amounts are fixed sample figures.
- **Pay and capacity are plain arithmetic.** The points rule and hours are written on the Team screen. The limit: the hours for each stage are chosen constants.

![Claims matched against the export with two still missing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-recovery-go-live-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Claim file parsers]
  P --> M[Matcher]
  M --> R[Stage, risk, pay and capacity rules]
  A --> S[(Memory: sample customers)]
  S --> R
  R --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | None, state is lost on restart |
| Page | One HTML file and one script, no build step |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/denial-recovery-go-live-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn golive.api:app --port 8080
```

## Technical details

- **Files read:** the claim and adjustment segments of an 835 remittance, and a CSV claims export. Both are generated in code.
- **Go-live clock:** day 42 is the go-live date. A practice that is not live is at risk past it, and on watch with 10 days or less left.
- **Pilot:** the window is 90 days. A met target reads as converted.
- **Bonus:** under customer outcomes, a met target counts twice.
- **Shared state:** visitors to the demo change the same customers.
- **Not included:** sign-in, file upload, full X12 validation.
