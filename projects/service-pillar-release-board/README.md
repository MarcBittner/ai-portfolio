# Service pillar release board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://service-pillar-release-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

A home-services business has to match, schedule, charge and message customers,
and release changes to each of those jobs safely. This app books a visit, shows
which parts may be released, and shows where delivery work is stuck.

**Live demo: [service-pillar-release-board.demo.tanglement.ai](https://service-pillar-release-board.demo.tanglement.ai)**

All customers, professionals, test results and work items are invented.

![The booking form and the release gate for each part of the platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-pillar-release-board/docs/main.webp)

## Try it

1. Press **Reset demo data**, then **Book**. A professional is chosen by area and rating, a payment authorization is recorded and two messages appear.
2. Press **Book** again without changing the request key. The result says nothing was charged twice.
3. Read the release gate. Matching and scheduling can release. Payments, comms and compliance are blocked.
4. Under Where delivery waits, move a card from doing into review. The move is refused because review is full.

## What it does

| Part of the page | What it does |
|---|---|
| Book a cleaning | Matches, schedules, records a payment and writes messages in one request |
| Release gate per pillar | Six checks for each of five pillars |
| Where delivery waits | A board with limits on work in progress and the current bottleneck |

## Why it is built this way

- **A red check blocks its own pillar.** Tests, coverage of 80 percent, no critical vulnerabilities, flaky tests at 2 percent or less, a scanned image and a reversible migration are judged per pillar. Limit: the results are sample values typed into the demo, not read from a build.
- **A full column refuses a card from another column.** Doing holds 4, review 3 and release 2. Limit: the other two columns have no limit, and moves sent at the same moment can overfill one.
- **The bottleneck is counted, not guessed.** The board picks the column among doing, review and release with the most item-days. Limit: it knows only the days stored on each card.

![The delivery board with the review column full](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/service-pillar-release-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[One page] --> API[Django views]
  API --> B[Booking service]
  API --> G[Release gate]
  API --> D[Delivery board]
  B --> DB[(Database file)]
  G --> DB
  D --> DB
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, Django, Gunicorn |
| Database | A local database file through the Django ORM |
| Page | One HTML template with a small script |
| Tests | pytest with pytest-django |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/service-pillar-release-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export PYTHONPATH=src DJANGO_SETTINGS_MODULE=pillarboard.settings
python -m django migrate
python -m pillarboard.seed
gunicorn pillarboard.wsgi --bind=127.0.0.1:8080
```

Then open http://localhost:8080.

## Technical details

- **Matching:** a free professional in the same area comes first, then the higher rating.
- **Payments:** the app records an authorization of $149.00. It does not call a payment company and does not capture the money. Messages are stored, not sent.
- **Full hours:** when no slot is free, the booking is waitlisted and not charged.
- **Gate:** the checks read stored values. Nothing here runs a build or blocks a real release.
- **Data:** the database holds the sample rows. **Reset demo data** restores them. The page has no login, so visitors share one set of data.
- **Limits:** the demo has not been built for heavy or parallel traffic.
- **Tests:** they cover booking and its repeat, the gate, the board and a full column.
