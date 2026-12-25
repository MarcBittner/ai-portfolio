# Leaked key investigator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leaked-key-investigator-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud access key leaks and one alert arrives. The person on call has to find out what the
intruder did, what they can reach, and whether they are out. This app works through the logs,
answers those three questions, and grades its own answer against what really happened.

**Live demo: [leaked-key-investigator-demo.tanglement.dev](https://leaked-key-investigator-demo.tanglement.dev)**

The company, the identities and the logs are invented.

![The investigation of a leaked key with its timeline and grade](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaked-key-investigator/docs/main.webp)

## Try it

1. With the first case selected, press **Investigate**. The first investigator, **v1: search the leaked key**, is graded as having missed 3 of 7 intruder events.
2. Press **v3: also follow every credential it mints**. It runs at once. The timeline now reaches a role session, a new access key and a download of customer data. One log line holds text telling the responder to close the alert. The page shows it and labels it as data.
3. Under containment, untick every step except disabling the leaked credential, then press **Test containment**. The page lists three ways the intruder is still in.
4. Press **Engineer working from a hotel**, then **Investigate**. The verdict is benign. Press **Same alert, but no sign-in behind it**, then **Investigate**. The same alert text now ends in compromised.
5. Press **CI key pushed to a public repo**, then **Let a live model pick the leads**. The page lists each choice, what the model answered and where the answer came from.

## What it does

| Part | What it does |
|---|---|
| The alert | Picks one of five cases and shows its alert |
| Investigate | Runs a chosen investigator or the live model and lists the log searches |
| Timeline | The linked events in time order, with how each one was linked |
| Blast radius | Identities and resources that the successful found events used, and what those could reach |
| Containment | A proposed plan you can untick and test |
| The detection that would have caught it sooner | A short rule, shown as code, replayed over the five cases |
| Eval | Pass or fail for each investigator on each case |
| Raw log lines | The logs the investigator reads |

## Why it is built this way

- **The search follows credentials the intruder made.** In the third investigator, v3, a role session or access key issued in a found event becomes a new lead.
- **Containment is tested against the answer key.** The test takes the steps you keep and checks them against the real intruder events, not the investigator's findings. Data already downloaded is not counted.
- **A harmless case is in the set.** The hotel case is explained by a hardware key sign-in from the same address. An investigator that called every alert an intrusion would fail it. One such case says little about false alarm rates.
- **Log note text does not steer the search.** The search matches credentials and addresses and does not read the note field, and the model is not sent it. Hostile text in other fields is not tested.
- **The detection rule is scored on the same cases.** It fires when one of five probing actions comes from a network nothing vouches for. On the first case that is 18 hours 4 minutes before the alert, and on the other three intrusions 2 to 5 minutes before.

![The containment test listing the ways the intruder is still in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaked-key-investigator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Investigator]
  W[Invented logs and answer key] -->|logs without answers| I
  I --> G[Grader and containment test]
  W -->|answer key| G
  A --> D[Detection replay]
  I -->|which lead next| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, one static HTML page |
| Data | Cases written in `world.py`, held in memory, no database |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, optional |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn keyir.api:app --app-dir src --port 8080
```

Then open port 8080. Without `LLM_GATEWAY_URL` the live model button still works, following the open leads in order.

## Technical details

- **Investigators:** v1 searches the alerted key, v2 also follows attacker addresses, v3 also follows issued credentials. All three skip explained events.
- **Model picks:** the model chooses only which lead to search next, after the first search. A reply that starts with the word STOP ends the search. The first number in the reply is used if it is listed and comes near the start. A text reply with no usable choice means the first open lead is followed.
- **Privacy:** the app stores nothing. When a model is set, the last few found events and the open leads are sent to it, with a visitor address from the request header, or the word local.
- **Data:** five hand-written cases. They show the method and do not measure how it would do on real incidents.
- **Not included:** no connection to a real cloud account, no parsing of real log formats, and no containment action is run.
