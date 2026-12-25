# Is this number real, or did a data feed break?

[![Live demo: not deployed](https://img.shields.io/badge/live_demo-not_deployed-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)

A client's ad spend looks far higher than usual this morning. This app tests the data before
the report goes out, says whether to publish, hold or ask an analyst, and drafts the note that
explains it.

**Live demo: [none yet, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/campaign-data-health#run-it)**

The clients and their data are invented.

![A held report after a unit error in the social ads feed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-data-health/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://127.0.0.1:8040.

1. The page opens on the case where social ad spend jumped overnight. The verdict reads "Do not publish: social ads data is wrong", because the feed sent cents that were read as dollars.
2. Press **Approve**. The line beside it says the decision was logged and the action is simulated.
3. Press **Draft client note**. The line under the note says whether a model wrote it or the built-in template is shown.
4. Press **Social spend more than doubles**. Ads, site and orders moved together and the data tests pass, so the change is called real. **Sessions fall, nothing else does** is called "Not sure".
5. Press **Ask** to run the sample question, then **Run the evaluation** at the bottom.

## What it does

| Part of the page | What it shows |
|---|---|
| Verdict | Publish, hold or ask an analyst, with the reason |
| This morning's run | Load, test and publish steps with their states |
| Last 21 days | Four measures against the usual for that weekday |
| Data tests | Test results with their SQL |
| Next 14 days | The forecast with today trusted, and with the failed sources set aside |
| Let the model write it up | A client note or an engineer note |
| Ask this client's data | A plain question turned into a total for spend, clicks, sessions or revenue |
| Delivery promise | On-time share for each feed and the error budget left |
| How often is the verdict right? | The rules scored against planted problems, beside a plain alert |

## How the AI is kept honest

- **Code gives the verdict, and the model is not asked.** Data tests run as SQL, and a move must pass both a statistical score and a 25% size limit. The limits are fixed and were written for the planted problems, so they say nothing about new kinds of failure.
- **A note's digits are checked against the facts.** The check does not read units or meaning, so wrong sentences can get through and are labelled as checked.
- **A client note is not sent the held figures.** Unless the verdict is a real change, the client facts carry no measure values. The Ask box is different: it returns totals that include failed data, with a warning.
- **The model does not pick the client.** Each client and case has its own in-memory database, and the client comes from the page. There is no sign-in, so a visitor can select any client, and, without a model, "revenue of juniper" with another client selected returns the selected client's total.
- **With the tests passing, an unconfirmed move is marked "Not sure".** A move is flagged when it passes both limits. It counts as real when the flagged measures move the same way and include an ad measure and a site or order measure. With no flagged move the result is all clear. A failed test holds the feed, whatever moved. No analyst queue exists: the page only says so.

![Data tests with their SQL and the failed cost per click check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-data-health/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded generator] --> S[(SQLite, one per client and case)]
  R[React page] --> D[Django JSON views]
  D --> C[Tests, anomalies, verdict]
  C --> S
  D --> A[Note and question code]
  A --> S
  A --> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, Django 5 with JSON views and no ORM, Gunicorn |
| Page | React 18, built with esbuild |
| Data | SQLite in memory |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and ruff for lint |

## Run it

Needs Python 3.11 or newer, Node and npm.

```bash
cd projects/campaign-data-health
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8040
```

## Technical details

- **Privacy:** the gateway receives the facts for a note or the question you type, and, in `x-visitor-id`, the last `x-forwarded-for` entry or else the connection address. Decisions are held in memory, at most the last 500, with that address.
- **Limits:** a question must be 3 to 200 characters. A query names one of four measures and may name one feed. A badly shaped model reply can cause a server error.
- **Data:** three clients, four feeds and 56 days each, from a seeded generator, with at most one planted problem on the last day.
- **Evaluation:** seven cases, three clients and eight seeds. It passes when each case reaches 95% on verdict and blamed feed.
- **Not included:** real feeds and sign-in.
