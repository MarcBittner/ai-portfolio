# Report tie-out desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://report-tieout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A sales and finance team sees one bookings figure on the Power BI dashboard and another in
NetSuite, and nobody trusts either. This desk splits the difference into named reasons, with the
records behind each one. It keeps mistakes in the report apart from real business differences,
and says when the report is fit to publish.

**Live demo: [report-tieout-desk-demo.tanglement.dev](https://report-tieout-desk-demo.tanglement.dev)**

All accounts and figures are invented.

![The dashboard total against NetSuite, with the difference split into five reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/report-tieout-desk/docs/main.webp)

## Try it

1. On **Tie-out**, read **Power BI Bookings** ($445,600), **NetSuite sales orders** ($394,750) and **Difference** ($50,850). The red message starts with "Do not publish".
2. Click **Entered twice in Salesforce**. You see the two copied deals and what each one adds.
3. Tick **Leave out test accounts**, **Month by Pacific close date** and **Count each NetSuite order once**. The message turns to "Ready to publish", and the **DAX** and **SQL that runs here** change with each tick.
4. Press **Draft note with AI**. A short note for the business partner appears, and the line above it says whether a model or a template wrote it. Nothing is sent.
5. Open **Access test** and press **Run access test** for a "Pass". Untick **Apply the role filter** and press it again for a "Fail".

## Screens

| Screen | What it does |
|---|---|
| Tie-out | Compares the two totals, lists the reasons and shows the measure as DAX and SQL |
| Metric dictionary | Shows three reports that all say "Bookings" with three numbers, and the agreed definition of each metric |
| Access test | Checks that a regional manager sees only their own region's total |

## How the AI is kept honest

- **The numbers do not come from the model.** SQL works out both totals and plain code sorts the difference into reasons before a model is asked. The model only words the note.
- **Dollar figures in a draft get a simple check.** Code reads the digits right after each dollar sign. A draft is thrown away if they are not a figure from the tie-out, or if the difference is missing. The check ignores cents and words after the number: "$50,850.99" and "$394,750 million" passed. It also misses numbers without a dollar sign and wrong wording.
- **The page says who wrote the note.** If the gateway is missing or answers with an error, or the draft fails the check, a plain template is shown with the reason. A gateway reply with `null` as its text is not handled: the request ends in an error and no template appears. This label tells you the source, not whether the text reads well.
- **The verdict comes from rules.** With this data, only one of the 16 rule choices gives "Ready to publish": the one with all four rules ticked. The verdict is a message. The app has no publish button and changes nothing in a real report.
- **The difference is fully accounted for.** A test tries each rule choice and finds zero cents unexplained. A reason can still be too broad: an order with no matching deal is filed under the month difference, whatever caused it.

![The corrected report, ready to publish, with only late orders and changed amounts left](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/report-tieout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> F[FastAPI]
  F --> M[measures.py: totals and reasons]
  F --> C[catalog.py: dictionary and access test]
  M --> D[(SQLite in memory)]
  C --> D
  F --> N[note.py: draft and figure check]
  N -->|optional| G[Model gateway]
  N -->|no answer or bad figure| T[Plain template]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite in memory: a small star schema with opportunities, orders and payments |
| Screen | HTML, CSS and plain JavaScript, no build step |
| AI | Optional model behind a gateway, called at `/v1/chat/completions` |
| Tests | pytest, with ruff as the linter |

## Run it

Needs Python 3.11 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tieout.api:app --port 8080
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL` the note uses the template.

## Technical details

- **Power BI model:** `model/definition/` holds tables, relationships, DAX measures, a Power Query step and a row filter role in Power BI's text format. It has not been opened in Power BI Desktop.
- **SQL and DAX:** the numbers on the page come from SQL. The DAX next to it is written to say the same thing, but it is not executed here.
- **Model gateway:** the request carries no key and no model name, so the address must point at a gateway that supplies both.
- **Access test limits:** it compares totals, not single rows, and the user names are a list on the page. There is no sign-in.
- **Data:** generated from a fixed seed at start. Visitors only read it.
- **Time zone:** Pacific time is a fixed eight hours behind UTC, so daylight saving time is ignored.
- **Tests:** they cover the explained difference, the verdict, the three reports, the row filter, the note check and the API.
- **Not included:** connections to the source systems, scheduled refresh, and sending the note.
