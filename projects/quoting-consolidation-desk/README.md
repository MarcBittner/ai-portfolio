# Quoting consolidation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://quoting-consolidation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A manufacturer with three old quoting systems wants one platform, but the old systems hold pricing
rules and shop floor data that few people have written down. This app prices past quotes again on
the new platform and says which old system can be switched off.

**Live demo: [quoting-consolidation-desk.demo.tanglement.ai](https://quoting-consolidation-desk.demo.tanglement.ai)**

The systems, rules and quotes are invented.

![Three quoting systems with their verdicts and the totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quoting-consolidation-desk/docs/main.webp)

## Try it

1. Read the totals: 59 of 72 past quotes would change and 0 of 3 systems are safe to retire.
2. Under the machining system, press Move "**Drawing revision to the shop**", then Move "**Export control flag to the shop**". Unmarked export-controlled jobs drop from 3 to 0.
3. Press Move "**Titanium tool wear**". The total price difference falls to 18,504 and the machining system reads "REDIRECT".
4. Press Move "**Tight tolerance inspection**", then Move "**Small lot set-up**". It reads "RETIRE" and the totals show 1 of 3.
5. Press Inspect Sheet metal quoter to see its rules, changed quotes and decision note. Press **Start again** to reset.

## What it does

| Part | What it does |
|---|---|
| Totals | Quotes that would change, price difference, unmarked export jobs, systems safe to retire |
| System cards | A verdict and reason for each system, with the team's estimate beside the days the rules add up to |
| Rules to move | What each rule does, where it was found, past jobs it touches and days to move it |
| Quotes that would change | Old price, platform price, lost data and the rules behind the gap |
| Decision note | A short written verdict, what is still to move and a question if the team's figure is too low |

## Why it is built this way

- **Past quotes are the test.** Each system's quotes are priced with all of its listed rules, then with the rules moved so far. Limit: both prices come from this demo's rule list, not from a real old system.
- **Matching price is not enough.** A job can cost the same and still reach the factory without its drawing revision, export control flag or material certificate. Limit: these three fields are what the demo tracks.
- **The verdict is a fixed rule.** Retire means no quote changes and no field is lost. Redirect means no field is lost and price differences total at most 2% of quoted value. Limit: the 2% line is a constant in the code.
- **Estimates can be challenged.** Each card shows the team's figure next to the sum of days for the rules. Limit: the day counts are invented inputs.

![The machining system after its rules have moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/quoting-consolidation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page, holds moved rules] --> A[POST /api/replay]
  A --> E[Replay engine]
  E --> D[Invented rules and past jobs]
  E --> V[Verdicts, gaps and notes]
  V --> P
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Input checks | Pydantic list of rule names, unknown names answered with error 422 |
| Page | HTML, a stylesheet and a script |
| Data | Written in the code |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn consolidate.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Pricing.** A job's price is material plus machine hours, times quantity. Price rules then multiply the total or add a charge.

**State.** The page keeps the list of moved rules and sends it with each replay. The server keeps no record between requests, so visitors do not affect each other.

**Data.** There are 24 invented past jobs for each system, built by `src/consolidate/data.py`. No model is used.

**Tests.** They cover the verdicts, the unmarked export jobs, the estimate note and the API.

**Not included.** Sign-in, a database, links to real quoting, CAD or ERP systems, and the access controls that export-controlled data would need.
