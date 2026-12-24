# Crew Time Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://crew-time-golive-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A construction company that moves to a new time tracking product brings a messy employee
spreadsheet, and later asks questions the automated help cannot answer. This desk finds what
would break the first payroll, shows the evidence behind each ticket with ways to fix it, and
publishes a help article for the next client who asks.

**Live demo: [crew-time-golive-desk-demo.tanglement.dev](https://crew-time-golive-desk-demo.tanglement.dev)**

The client, crew, hours and tickets are invented.

![New client setup with the import problems marked in the spreadsheet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crew-time-golive-desk/docs/main.webp)

## Try it

1. On **1. New client setup**, set **Phase** to **Cost code** and press **Check import**. Five problems are listed, and their cells are marked in the spreadsheet.
2. Press each "Change to" button, then **Mark done** on the two remaining steps. The label turns to **Ready to go live**.
3. Open **2. Escalated tickets**. On T-1041, read the evidence and press **Turn on daily overtime for this company**. Then press **Publish help article**.
4. Open **3. Automated help** and press **Ask automated help**. The question that had to go to a person now gets the new article. A product feedback item is listed below it.

**Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| New client setup | Maps spreadsheet columns, checks the rows and tracks the go-live steps. The bad cells in the sample come with a suggested value. A missing or doubled column does not |
| Escalated tickets | Three client questions, each with evidence, two ways to fix it and what each one means |
| Automated help | Answers a typed question from the published articles, and lists feedback for the product team |

## Why it is built this way

- **Go-live waits for clean data.** The test payroll and training steps stay locked until the import check finds no problem. A bad cell or a missing column locks go-live again. The check looks at form, not sense: an hourly rate of 9999 passed.
- **Daily overtime is not counted twice.** Hours over 8 in a day are overtime and are left out of the 40-hour week. A week of 43.5 hours gives 5.5 overtime hours with the daily rule and 3.5 without it. Only these two rules exist, so double time and rest-day rules are not covered.
- **Each fix says what it means for the client.** A ticket offers two, such as changing the company setting or correcting one week by hand. The app records the choice and does not recalculate the export.
- **Automated help says when it has no answer.** It needs two words in common with an article's keywords, and uses no language model. Two words can match by chance: "Does the crew app cost anything per code?" got the article on adding a cost code.

![A ticket with its evidence and two ways to fix it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/crew-time-golive-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[Import checks] --> G[Setup steps]
  A --> T[Tickets with evidence and fixes]
  T -->|publish| K[Help articles]
  A --> Q[Keyword match] --> K
```

## Stack

| Layer | Choice |
|---|---|
| Screen | HTML, CSS and JavaScript with no framework |
| API | Python 3.11, FastAPI, Pydantic |
| Data | In memory, with the samples in `data.py` and `tickets.py` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/crew-time-golive-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn golive.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Import checks:** missing or doubled column mappings, shared employee IDs, blank or text pay rates, unknown jobs, and cost codes with a stray space or not set up.
- **Suggested values:** simple rules and fixed sample answers. The rate offered for a blank one is a placeholder, so a person has to know the real one.
- **Overtime:** worked out from hours for each day, at 1.5 times the rate.
- **Articles:** each ticket carries one that is already written. It can be published only after a fix is chosen.
- **Privacy:** there is no sign-in. State is shared by visitors and cleared by a reset or restart.
- **Tests:** cover the overtime math, the import checks, the go-live lock, and publishing an article that then answers the question.
- **Not included:** sign-in, more than one client, file upload, links to real payroll or accounting.
