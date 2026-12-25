# Patient Record Exchange Pattern Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://record-exchange-pattern-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Three teams each built their own way to send patient records to partners, and each has its
own mix of mistakes. This desk shows the harm per team, moves them onto one shared
method, and shows who would break before that method is changed.

**Live demo: [record-exchange-pattern-demo.tanglement.dev](https://record-exchange-pattern-demo.tanglement.dev)**

All patients, teams and partners are invented.

![Three teams compared on the same patient records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/record-exchange-pattern-desk/docs/main.webp)

## Try it

1. Read the **Pods** table. The badge says 3 of 3 pods unsafe, with counts under **Wrong patient**, **Lost**, **IDs in logs** and more.
2. Press **Payer exchange**. Request CLM-2 reads **Another patient's record was sent**: that pipeline matched on a chart number alone.
3. Press **Move all pods to the shared pattern**. The badge turns to **All pods safe**. Open **Audit trail** to see each step.
4. Under **Change the pattern**, press **Require a purpose of use on every request**. All six payer requests would break, and the rollout order puts that team last.
5. Press **Rotate the tokenization key**. No request is rejected, but four research patient tokens change, so old study extracts stop joining.

## What it does

| Part | What it does |
|---|---|
| Pods table | Counts seven kinds of harm per team, with a switch between own pipeline and shared pattern |
| Request list | The outcome of each request for one team and the fields on it, even when delivery failed |
| Adapter panel | The field names and date format that team writes |
| Audit trail | Each step of the shared pattern, with a hash |
| Change the pattern | Previews three rule changes and gives a rollout order |

## Why it is built this way

- **Shared code does the safety work.** Under the shared pattern a team supplies a field map and a date format. Matching, field limits, retries and audit are one piece of code, and research requests also get a consent check. The limit: the three teams and their data are written into that code base.
- **A chart number is not proof of identity.** The shared pattern matches a keyed token of name and birth date, and marks a request for review when it finds no single patient. The limit: the name is reduced to the letters a to z, so a name with accented letters may fail to match.
- **Each purpose gets a short list of fields.** On the shared pattern, a field added to the record is held back until someone adds it to the list. The limit: the purpose is set per team, not per request.
- **Rollout order comes from a rerun.** Each preview runs all three teams before and after the change. The limit: it only knows the invented requests in the demo.

![The preview of a rule change, with what breaks and the rollout order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/record-exchange-pattern-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|REST| A[FastAPI]
  G[GraphQL client] --> A
  A --> E[Engine: match, limit, deliver, audit]
  E --> D[Invented patients and requests in code]
  E --> R[Simulated partner]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Strawberry GraphQL |
| Page | React 18, TypeScript, Vite |
| Data | Python source, no database |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node with npm.

```bash
cd projects/record-exchange-pattern-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
cd web
npm ci
npm run build
cd ..
pytest
uvicorn recordx.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Interfaces:** REST under `/api` with its description at `/docs`, and GraphQL at `/graphql` for the totals per team.
- **Delivery is simulated:** a lost acknowledgement is retried, and on the shared pattern a partner that stays down ends in "held for replay" after three tries, and on a team's own pipeline it ends as lost. No replay is built.
- **Privacy:** the data is invented. The logged identifiers are simulated: the server returns them in its reply, and no real log is written. The demo token keys are in the source and protect nothing real.
- **State:** each run or preview starts again from the same data, so the page holds the switches, the chosen team and the open preview, and they reset on reload.
- **Not included:** sign-in, a real message queue, a review screen, key management and fuzzy matching.
