# Which truck requests may an agent enter alone?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://truck-request-entry-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pdfplumber](https://img.shields.io/badge/pdfplumber-PDF-555555)](https://github.com/jsvine/pdfplumber)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

An insurer gets emails from brokers asking to add a truck to a company's policy. Someone has to type each one into the policy system.
This app lets the insurer set the rule for what an agent (a program that reads and types) may enter alone, shows what the rule costs and lets through, and shows how a later fault is caught.

**Live demo: [truck-request-entry-watch.demo.tanglement.ai](https://truck-request-entry-watch.demo.tanglement.ai)**

The insurer, brokers, trucks and letters are all made up.

![The rule, the four figures and one request sent to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/truck-request-entry-watch/docs/screenshot.png)

## Try it

1. Press **Start over**. Of 120 past requests, 73 are entered alone, 47 go to a person and 4 are entered wrongly. The person's work takes 8 hours, against 20 by hand.
2. Tick **Vehicle number (VIN, the truck's serial)**. The figures move to 72, 48 and 3.
3. Under **Show**, pick **A slip the check digit misses**. The number passes its own sum, but the insurer's vehicle list does not have it. Press the **Enter** button for the number **in the vehicle list**. The count becomes 121 past requests.
4. Press **Run 144 new requests (6 more weeks)**. Broker C has changed its form. It is noticed at the 4th request on the new form, after 3 wrong entries. Only Broker C stops.
5. Set **Of 100 entered alone, a person checks** to 20. A person's check then finds it at the 2nd request, after 2 wrong entries.

**Tour in 4 steps** on the page walks the same path.

## What it does

| Part | What it does |
|---|---|
| Rule | A value limit, fields to match against the client's lists, and the share checked afterwards |
| One request | The page as read, the doubtful place marked, and the saved entry or a question for a person |
| Six weeks later | 144 new requests, plus repeats and corrections, entered one by one |
| How sure can you be? | How many of 100 could still be wrong |

## Why it is built this way

- **The sum is code, not judgment.** Position 9 of a vehicle number is a check digit set by federal rule. But B, K, S and 2 count the same, so one read for another passes. A second source finds it.
- **Fixed forms are read by their places.** When Broker C puts the date signed in the start date's place, every check on the page passes. The reader has no script for this fault.
- **Watch after launch.** A change is noticed by a random check, or by the broker's last 10 requests: 6 or more starting on the day sent, or under 85% of the form's labels in their known places.
- **Judge what is saved.** The agent reads the entry back from the client's system. If an answer comes too late, it reads before it sends again.
- **Zero seen is not zero.** The page uses the exact binomial limit at 95 of 100 certainty.

![Six weeks later: one broker stopped, entries to correct](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/truck-request-entry-watch/docs/detail.png)

## How the AI is kept honest

Two brokers write free letters, read by a Claude model. Each letter was asked once while building. Prompt and answer are saved unedited in `recorded.json`, and the page says they are recorded. Code accepts a value only with quoted words that stand in the letter and hold it. A start date needs only the quote, as it may be worked out from "today". In the 40 past letters the model read every field as written.

## Who runs it this way

- Sending missing or unsure fields to a person, plus a random share whatever the confidence: [Amazon A2I activation conditions](https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-json-humantaskactivationconditions-textract-example.html). It takes no new customers, so it is only the pattern here.
- The check digit: [49 CFR 565.15](https://www.law.cornell.edu/cfr/text/49/565.15).
- Low likeness to the known document as a sign of a changed form: [Azure Document Intelligence, accuracy and confidence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept/accuracy-confidence).
- Judging the end state, tests before launch and watching after: [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> R[rules.py: who enters]
  A --> W[watch.py: six weeks]
  P[PDF requests] --> D[read.py: pdfplumber]
  M[recorded Claude answers] --> D
  D --> A
  A --> G[agent.py] -->|HTTP| C[client system] --> S[(SQLite)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Reading | pdfplumber; PDFs made by ReportLab |
| Client system | A second HTTP service in the same process, SQLite |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Then open http://localhost:8080.

```bash
cd projects/truck-request-entry-watch
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m truckentry
```

## Technical details

- **Privacy:** nothing a visitor sends is kept. The browser holds the rule and decisions, and each run's entries are deleted.
- **Limits:** a typed answer is at most 40 characters. No model is called while the app runs.
- **Data:** made from a fixed seed. Some requests carry typing slips or gaps.
- **Tests:** reading, rules, the exact limit, late answers, repeats, corrections and the watch.
- **Assumptions:** a person needs 10 minutes per request and 4 per check. The client allows 2 wrong in 100.
- **Client system:** it takes one entry twice as two. A save still running when the agent reads back could be sent twice; a system that accepts a request key would close that.
- **Left out:** a sign-in, real email, more than one client, and holding a single page for low likeness. That rule would catch this change at the first page.
- **Main choice:** fixed places for fixed forms, not a model for every page. It is cheap and repeatable, and it needs the watch.
- **At ten times the size:** read and enter through a queue, keep the weekly figures in a database, and sample more for new brokers.
- **Data and law:** real requests would hold company names and policy numbers, best kept in the client's systems. Legal duties are for the client's counsel.
