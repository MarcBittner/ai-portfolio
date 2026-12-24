# Plant Security Readiness Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://plant-security-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A new fuel component plant has to link its offices, machines and classified systems
without opening a door to attackers. This desk helps the head of security: it checks each
planned connection, shows what blocks each milestone, and writes the brief for leadership.

**Live demo: [plant-security-readiness-desk-demo.tanglement.dev](https://plant-security-readiness-desk-demo.tanglement.dev)**

The plant, its connections, dates and team are all invented.

![Three milestones at risk above the table of connections](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-security-readiness-desk/docs/main.webp)

## Try it

1. Press **Reset sample plant**. The three milestone cards at the top read "At risk" and name the roles that lack people.
2. Under **1. Connections between zones**, find **Machine tool vendor maintenance** and press **Apply fix**. The row changes to "Meets standard".
3. In the form below the table, set **To** to **Safety systems** and press **Review connection**. A new last row reads "Breaks standard" and says to remove the connection.
4. Under **3. Security team**, set **Governance, risk and compliance** to 1 and press Tab. The first and third milestones change to "On plan". The first production run stays at risk.
5. Read **4. Brief for leadership**. It lists the decisions still needed. Press **Copy brief** to take the text with you.

## What it does

| Part | What it does |
|---|---|
| Milestones | A card for each of three dates: open items, status, and roles without enough people |
| Connections between zones | Eight sample links checked against the standard, and the five that fail it each with the reason and a fix |
| Review a new connection | A form for a planned link: from, to, how it is carried and which protections it has |
| What blocks each milestone | Open items with a reference, an owner and the effort in person-weeks |
| Security team | People per role, to test a hire before asking for it |
| Brief for leadership | Plain text with the status of each milestone and the decisions needed |

## Why it is built this way

- **The standard is code.** The same connection with the same protections gets the same answer, so engineers can check a design before they build it. It judges only what is typed in: a protection that is ticked but not installed still passes.
- **A failed connection comes with a way forward.** The desk names the protections to add, moves the job to scanned media, or says to remove the link. This covers the eight zones and eight protections it knows, and it does not weigh cost.
- **No network link into safety systems passes.** Adding protections does not change that answer. The rule is for networks: removable media that is scanned and logged is accepted.
- **Milestone status is calculated.** It comes from open connections, missing evidence and team size, and nobody types it in. A role is short when its open work is more than its people times the weeks left. Each milestone is counted alone, so work shared by two dates is not added up.
- **The server stores no edits.** The page sends its changes with each request. The price is that a reload starts again from the sample plant.

![The eight connections, with what breaks and the fix for the ones that fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/plant-security-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page, holds the edits] -->|POST /api/assess| A[FastAPI]
  A --> V[Input checks]
  V --> R[rules.py: connection standard]
  D[data.py: invented plant] --> R
  R --> M[Milestone and staffing sums]
  M --> L[Brief for leadership]
  L --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Input checks | Pydantic |
| Page | HTML, CSS and JavaScript with no build step |
| Data | Python constants in `data.py`, no database |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer. No keys and no database.

```bash
cd projects/plant-security-readiness-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn plantsec.api:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Rules:** `src/plantsec/rules.py` holds the connection checks, the fixes, the milestone sums and the brief. It uses no model and no outside service.
- **References:** each finding points to a requirement number in NIST SP 800-171. Two milestones point to NIST SP 800-82 and 10 CFR Part 95. They are pointers for the reader. This is not a compliance assessment.
- **Effort:** fixing a connection counts as 2 person-weeks for security architecture. Evidence items carry their own invented effort.
- **Brief:** it asks leadership to approve at most three connection fixes at a time, then lists the roles to open.
- **Limits:** up to 20 proposed connections, and 0 to 20 people per role. A proposed connection from a zone to itself is refused.
- **Privacy:** no sign-in and no stored visitor data. What you type goes to the server for the check and is not kept.
- **Tests:** they check that the suggested fix passes for each pair of zones, by network and by media, and that the plant reaches "ready" once fixes and evidence are in.
- **Not included:** saved history, user accounts, and reading real firewall rules.
