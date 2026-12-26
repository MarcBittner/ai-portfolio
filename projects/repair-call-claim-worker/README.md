# Repair call claim worker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://repair-call-claim-worker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/repair-call-claim-worker/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A repair shop calls the company behind a vehicle service contract. The car is on the lift, and the shop needs to know what will be paid. Someone must check the contract, price each line and save an authorization in an older claim system. This demo does that work on written sample calls, even when the claim system does not answer.

**Live demo: [repair-call-claim-worker-demo.tanglement.dev](https://repair-call-claim-worker-demo.tanglement.dev)**

All contracts, calls and amounts are invented.

![A repair call with its contract, the price of each line and the button that authorizes it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-call-claim-worker/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **Read the call**. The result is "Not decided yet: exact odometer missing". The shop said "just over 98,000, I think", and this contract ends at 100,000 miles.
2. Press **Ask the shop**. The shop reads out 98,412. The result becomes "Authorize $876.00 of $1,807.00 asked", and the table under it gives the reason and clause for each line.
3. Leave **Administrator's system** on "Saves it, but the reply is lost" and press **Authorize $876.00**. The call changes to "Write not confirmed". The authorization is in the administrator's table, but the worker does not know that, so the shop gets no number.
4. Press **Look it up, then finish**. The worker finds A-41201, sends nothing again and tells the shop the number. The table still has one row.
5. Press **Replay past calls**. Six calls that people already decided are run again: 3 same, 1 different amount, 2 not decided, 0 opposite. In the different one the person paid $285.00 more, for labor hours counted twice.

## What it does

| Part of the page | What it shows |
|---|---|
| The call | The shop's words, with the sentences the claim was taken from marked |
| Contract | The terms, the result of each check, and the clauses in full |
| Repair lines | What the shop asks, what the contract pays, and why |
| Saved in the administrator's system | The rows in the other database |
| Replay past calls | The worker's answers beside earlier decisions by people |

## Why it is built this way

- **The model reads, code decides.** A model can turn the call into claim fields. Written rules check the contract and work out the money. The rules cover the nine parts and two plans of the sample data, not a real contract.
- **A model reading must match the call.** Code compares its quotes and numbers with the shop's words. One mismatch, and written rules read the call instead. The page says which of the two was used. When only the model could name the part, the claim goes to a person.
- **After a lost reply, look first and send second.** The administrator's system here saves whatever it is sent, twice if asked twice. The worker notes the write before sending it, and looks up the contract and repair order before it sends again. This protects against the worker's own repeats, not against a person who saves the same claim by hand in between.
- **Doubt goes to a person.** A doubtful cause, a mileage that went down, a VIN that does not match and an amount over $2,500 go to an adjudicator. The demo stops there: it has no queue for adjudicators.

![The same call after the lookup: one saved row, and the shop has its number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/repair-call-claim-worker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[API]
  A --> R[Reader]
  R -->|when set| M[Model gateway]
  M -->|checked against the call| R
  R --> D[Coverage and payment rules]
  D --> S[(Worker database)]
  D -->|write, look up| T[(Administrator's database)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Uvicorn |
| Page | React, TypeScript, Vite |
| Data | Two SQLite files, one for each system |
| Model | A chat address set by `LLM_GATEWAY_URL`, or none |
| Tests | pytest, Vitest |

## Run it

```bash
docker build -t repair-call-claim-worker .
docker run --rm -p 8080:8080 repair-call-claim-worker    # http://localhost:8080
```

Run the tests with Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Code:** `reader.py` turns the call into fields, `rules.py` decides in whole cents, `store.py` holds the steps, `admin.py` stands in for the administrator's system, and `replay.py` compares with past decisions.
- **Without a model:** written rules read the call. They know the phrases in the sample calls and few others. The counts in step 5 are for this case.
- **With a model:** the address must serve `/v1/chat/completions` without a key or a model name. A dead address is waited for 15 seconds, then left alone for 60.
- **Tests:** contract limits, labor overlap, price caps, wrong and broken model replies, a lost reply, a write that did not arrive, a saved row that differs, and a second call about the same repair.
- **Shared by visitors:** everyone sees the same five calls. They start over after a restart, after **Reset sample data**, or when someone opens the page and nobody has used it for 30 minutes.
- **Not included:** phone audio, sign-in, a real claim system and payments. The shop's answers are written in advance.
