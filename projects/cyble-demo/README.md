# Exposure Briefing Dashboard

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cyble-demo/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A leadership team needs to know what outsiders can see of its company and what to fix first. This
app turns a list of open problems into a score, a short roadmap and a paragraph for the board.

**Live demo: [none, run it on your own machine](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cyble-demo/README.md#run-it)**

The built-in hosts, people, leaked logins and findings are invented.

![The brief screen with the posture score and headline counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyble-demo/docs/main.webp)

## Try it

1. Open **1. Brief**. A dial shows a score of 88 out of 100, grade B, beside counts of hosts, expiring certificates, leaked logins and open findings.
2. Open **2. Exposure feed**, then **Findings mapped to SOC 2** (an audit standard). Set F-01 to remediated. Back on the brief, the score is 90 and the grade is A.
3. Go back to the feed. Under **Exposed credentials**, press **Force reset** on the admin rows. When the last one is done, the open critical finding tied to them closes.
4. Under **External assets**, show forgotten hosts and press **Claim and monitor**. Name a team in up to 40 characters. The share of monitored assets rises on **3. CTO view**.
5. On that screen read the measures, the roadmap and the board summary. **Reset demo data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Brief | Score dial, grade, headline counts and an optional domain lookup box |
| Exposure feed | External assets, exposed credentials and findings, each with its own tab |
| CTO view | Time to fix, open critical count, monitored share, posture score and trend, top roadmap items and a board paragraph |

## Why it is built this way

- **The headline numbers come from the current records.** Score, grade, coverage, time to fix, roadmap and board paragraph are computed by code when asked for. The limit: the earlier weeks of the trend and the earlier fix times are fixed sample values.
- **Accepting a risk is not counted as a fix.** An accepted finding leaves the open count and adds nothing to mean time to remediate. The limit: it leaves the score too, so accepting can raise it.
- **Resetting accounts can close a linked finding.** At a reset, one finding closes if every admin record is now reset, another if all records are, provided it is still open or in progress. The limit: a reset is a flag here, and no account system is called.
- **The roadmap ranks by score points per engineer-day.** It shows up to three themes of findings that are open or in progress. The limit: the weights and effort estimates are made up.
- **The domain lookup is off unless switched on.** With `CYBLE_LIVE_SCAN=1` it queries the public certificate logs at crt.sh for a domain. It does not check that you own that domain.

![The leadership view with the roadmap and board paragraph](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cyble-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Scoring and roadmap code]
  S --> D[In-memory records from seed data]
  A -->|optional| C[Public certificate logs]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page with an inline SVG dial and trend line |
| Data | Seed lists in code, held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/cyble-demo
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cyble_demo.api:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Data:** 40 hosts, 14 leaked-login records on 9 accounts (names masked on the page) and 15 findings, dated as of 2026-12-15.
- **Scoring:** the score is 100 minus a weight for each finding that is open or in progress: 1.5 for critical, 0.75 for high and 0.25 for medium, rounded to a whole number.
- **Audit mapping:** findings are tagged with SOC 2 criteria for illustration. No certification is claimed.
- **Shared state:** the server process holds one copy of the data, with no sign-in. A visitor's change or reset reaches others on that server at their next load, and a restart restores the seed.
- **Privacy:** an owner name you type is visible to other visitors of that server. When the lookup is switched on, a domain that passes the format check is sent to crt.sh.
- **Page text:** the lookup box says it is switched off on this host even if you switch it on.
- **Limits:** no ports are scanned, and the breach records are invented.
