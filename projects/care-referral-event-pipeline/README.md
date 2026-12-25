# Care Referral Event Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-referral-event-pipeline-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A care coordinator needs to know why a patient was sent to a care team. This app takes a
referral, masks some identifiers, applies benefit rules and creates tasks, writing each step
to a log you can read.

**Live demo: [care-referral-event-pipeline-demo.tanglement.ai](https://care-referral-event-pipeline-demo.tanglement.ai)**

The patients, rules and notes are made up.

![A submitted referral next to its event log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-referral-event-pipeline/docs/main.webp)

## Try it

1. Press **Submit referral** with the filled-in form. The status reads "routed", four care queues appear, and the stored note shows labels in place of the phone, SSN, member number and birth date.
2. Read the event log. It names what was found by kind and the rule behind each program.
3. Press **Send it again (same key)**. The same referral comes back as a duplicate, and the log does not grow.
4. Press **Submit with a timeout**. A StageRetried line appears and the referral still routes.
5. Press **Replay the log and compare**. It reports that the log rebuilds the same state.

## What it does

| Part | What it does |
|---|---|
| Submit a referral | Takes an alias, age, income, conditions, mobility and a free-text note |
| Event log | Lists recent events |
| Replay the log and compare | Rebuilds each referral's status from events |
| Why it is built this way | Lists five design decisions with a trade-off each |

## Why it is built this way

- **Some identifiers are masked before the first event is written.** Patterns search the note for dashed SSNs, phone numbers like 415-555-0142, dates like 1947-03-02 from 1900 to 2099 and member numbers of 10 to 16 digits that pass a checksum. Limit: names, email addresses, dotted numbers, forms like 415 555 0142 and some numbers joined to a word go through. The alias field is not searched.
- **A resend with the same key does not create a second referral.** Limit: keys last until restart, and a different valid form sent under an old key is ignored.
- **A routed program is logged with the rule that fired.** A referral that matches no rule goes to human review. Limit: there are four made-up rules, and they are not benefit policy.
- **A failing stage is retried, then parked.** The third failure for one referral puts it in a dead letter list. Limit: the timeout on the page fails once, so you see a retry there, not a dead letter.
- **The log can rebuild a referral's status.** Limit: the replay compares statuses only, not tasks or notes.

![The event log after a retried stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-referral-event-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Intake: key check and masking]
  I --> L[Event log in memory]
  L --> S[Stages: masking record, eligibility, routing]
  S --> L
  A --> P[Replay]
  P --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Log and state | In memory |
| Page | One HTML file with inline script |
| Tests | pytest, plus a Playwright walk script |

## Run it

Needs Python 3.11 or newer. Then open port 8080 on your machine.

```bash
cd projects/care-referral-event-pipeline
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn care_referral_pipeline.api:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in. The log, including the alias and the masked note, is shared and readable by anyone who opens the app. Type made-up text only.
- **Processing:** the stages run one after another inside the request. There is no queue service or database.
- **Input:** an alias of up to 60 characters, age 0 to 120, income 0 to 1000, conditions 0 to 20 and a note of up to 2000 characters.
- **Masking detail:** an SSN with area 000, 666 or 900 and up, group 00 or serial 0000 is left as typed.
- **State:** it is lost on restart.
- **Tests:** they include masking, routing, duplicates, retry, dead letter and replay.
- **Not included:** a model, a durable event stream, real eligibility rules and links to care systems.
