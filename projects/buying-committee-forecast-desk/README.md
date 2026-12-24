# Buying Committee Forecast Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://buying-committee-forecast-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://pydantic.dev/)

A sales team can have one keen engineer at a customer and a forecast that says the deal is
almost won. This desk compares the stage each rep claims with the stage the logged activity
supports, and shows which people still have to be won over.

**Live demo: [buying-committee-forecast-desk-demo.tanglement.dev](https://buying-committee-forecast-desk-demo.tanglement.dev)**

All accounts, people and activity are invented.

![Four deals, with the stage the rep claims beside the stage the evidence supports](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/buying-committee-forecast-desk/docs/main.webp)

## Try it

1. Read the headline: reps call $730K commit and the evidence supports $0. Press the first account in the table. **Exit criteria** lists what is met and what is missing.
2. Under **Log an activity**, set **Person** to the Chief AI Officer and **What it shows** to **Budget owner confirmed**, then press **Add activity**. The deal moves from **Technical validation** to **Business case**.
3. Press the second account. Log one activity with **Security review passed** and one with **Signature process known**. The deal reaches **Commit**, and the headline now supports $265K.
4. Press the third account and look at **Threads to open next**. Two drafts quote a dated public signal. The third person gets no draft, because there is nothing recent to quote.
5. Press **New logos** to see new accounts ranked by their signals. **Reset sample data** clears what you logged.

## What it does

The app has two screens, **Open deals** and **New logos**. The other four parts appear when you open an account.

| Part | What it does |
|---|---|
| Open deals | Every deal with the rep's stage, the evidence stage, and who is engaged, stale or missing |
| Exit criteria | What each stage needs, marked met or missing |
| Log an activity | Adds a call, meeting, workshop, proof of value or email reply, and what it showed |
| Threads to open next | The people to reach, each with a draft that quotes a real signal |
| Governance questions to be ready for | What an engineer and a Chief AI Officer will ask about each AI system |
| New logos | New accounts with a score, the signals behind it and an opening note |

## Why it is built this way

- **The stage comes from evidence.** Each stage has fixed criteria, such as a technical buyer describing the problem. A deal stops before the first stage that has one missing.
- **Old contact does not count.** A group with no activity in the last 30 days turns stale, and a stale group does not meet a criterion that asks for active people.
- **One contact is a risk.** The page counts the deals that rest on fewer than two active groups.
- **A draft needs something real to quote.** It is a fixed text around the newest signal for that person's group. No signal means no draft. No language model is used.
- **Questions come from gaps.** An AI system with no decision log or no named owner gets a question about it, and so does one that sends personal data to the model. A missing test set counts only when the system affects people.

![Drafts that quote a signal, one person with nothing to quote, and the governance questions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/buying-committee-forecast-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page, holds what you logged] -->|POST /api/desk| A[FastAPI]
  A --> V[Check person, date and count]
  V --> E[Rules in engine.py]
  D[Sample accounts in data.py] --> E
  E -->|stages, criteria, drafts, questions| B
  B -->|GET /api/prospects| A
```

## Stack

| Layer | Choice |
|---|---|
| Page | plain JavaScript, HTML and CSS, no build step |
| API | Python 3.11, FastAPI, Pydantic |
| Rules | plain functions in `src/committee_desk/engine.py` |
| Data | sample records in `src/committee_desk/data.py`, no database |
| Tests | pytest through the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest
uvicorn committee_desk.app:app --port 8080
```

## Technical details

- **Privacy:** what you log stays in your browser tab and travels with each request. The server stores nothing, so visitors never see each other's activity, and a page reload clears it.
- **Checks:** an account takes at most 50 added activities. A person must belong to the account, and a date must fall in the year up to the sample date, 2026-03-16.
- **Stages:** commit also needs at least three of the four groups active. The groups are AI engineering, AI operations, data platform and executive sponsor.
- **Scores for new accounts:** points depend on the kind of source, from 10 for a conference talk to 30 for an incident note. A signal older than 30 days counts for a third.
- **Tests:** they check that the forecast is not backed at the start, that new evidence moves a stage, that old activity goes stale, and that every draft quotes a real signal.
- **Not included:** sign-in, a link to a sales system, saved history, and sending. Drafts are only shown.
