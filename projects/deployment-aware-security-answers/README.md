# Deployment-Aware Security Answers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deployment-aware-security-answers-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

An architect at a software vendor answers security questionnaires for several large customers. The standard answers were written for the version the vendor runs itself. In the customer's own cloud or data center, some are wrong. This demo finds those before they go out. It also finds sent answers that turn wrong when the customer changes the deployment.

**Live demo: [deployment-aware-security-answers-demo.tanglement.dev](https://deployment-aware-security-answers-demo.tanglement.dev)**

The vendor, the customers and the answers are invented.

![The desk: 7 of 12 standard answers are untrue for one customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-aware-security-answers/docs/screenshot.png)

## Try it

1. The desk opens on **Harrow Valley Health**: "7 of 12 standard answers are untrue". Each one is crossed out, with what is true for **Customer cloud** below it.
2. Press **Fix all 8**. Five drafts get an approved answer that fits. Three have none and go to the teams that own them. Press **See Waiting on other teams**: *Backup and recovery* is late. **Put first** is refused, because Dunmore Rail would then be late. **Escalate** brings it to Wed 3 Mar.
3. Press **Send 9 answers**, then **Read what the customer received**. The reply takes back a sales promise from 12 Feb and gives a date for the three open answers.
4. Press **Add the new rule**: nothing may leave their network. Customer cloud now fails. Press **Move to On-premises**. The first line reads "3 of the 9 answers you sent Harrow Valley Health are no longer true".
5. Press **Send corrections**. Two answers are replaced. One is withdrawn, because no approved answer exists yet, and Infrastructure gets the request.

**Reset sample data** starts over.

## What it does

| Part of the page | What it does |
|---|---|
| Customers in review | Six customers by review date, each with its most urgent state |
| Their questions | Each draft or sent answer, and whether it is true here |
| Which deployment meets their rules | Checks four deployments against the rules the customer set, and names the rule that breaks |
| Waiting on other teams | Open requests of the whole desk, with the day each is done and the day it is needed |
| What the customer has received | Replies and corrections as sent, and a cover note |

## Why it is built this way

- **Code compares each answer with the facts of the deployment.** An answer lists what it claims, such as who holds the encryption keys. One table holds what is true per deployment. The same check serves drafts and sent answers. The limit: a person enters the claims, the app does not read them from the text.
- **A missing answer goes to its owner, not to a model.** A finished answer joins the library and serves the next customer with the same question. The limit: here the teams are simulated, and their answers come from the facts table.
- **A sent answer that became untrue is withdrawn without waiting for a new one.** The customer should stop relying on it. The limit: someone has to press the button, and no real mail goes out.
- **A language model may write the cover note only.** Code checks the deployment name, the dates, the numbers and a list of banned claims. If the check fails or no model answers, a standard text is used and the page says so. The limit: the check does not judge the meaning of each sentence.

![After the move to On-premises: sent answers that are now untrue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deployment-aware-security-answers/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> D[Desk: customers, library, team queues]
  D --> R[Rules: true here, deployment passes, finish day]
  F[Facts per deployment] --> R
  A -->|cover note only| M[Model, optional]
  M --> C[Check by code] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI |
| Page | React 18, TypeScript, Vite |
| State | In memory, one copy of the sample per browser tab |
| Tests | pytest and Vitest |

## Run it

With Docker, on port 8080:

```bash
docker build -t deployment-aware-security-answers .
docker run -p 8080:8080 deployment-aware-security-answers
```

Without Docker, with Python 3.11 and Node 22:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm test && npm run build && cd ..
python -m answerdesk
```

## Technical details

- **Files:** `rules.py` holds the decisions, `desk.py` the state and actions, `data.py` the invented data, `ai.py` the cover note and its check.
- **Visitors:** each tab gets its own copy, and the server keeps the latest 300. A restart brings the sample back, and the page says so at the next step.
- **Dates:** the calendar starts on Monday 1 March 2027 and moves with **Next working day**. A finish day comes from playing the team queues ahead with the code that runs a real day.
- **Model:** `LLM_GATEWAY_URL` is the address of a gateway that speaks the OpenAI chat format, picks the model and needs no key. Without it the standard text is used.
- **Tests:** untrue and expired answers, refused sending, queues, a change of deployment, corrections, reuse, separate visitors, and a model that fails or strays.
- **Not included:** sign-in, import of questionnaire files, real sending, public holidays.
