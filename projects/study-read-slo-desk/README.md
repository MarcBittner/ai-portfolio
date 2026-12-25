# Study read SLO desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://study-read-slo-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)](https://prometheus.io/)
[![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)](https://grafana.com/)

A hospital sends scans to remote doctors who read them and send reports back. When that chain breaks,
this desk shows which hospital is waiting, what to do first, whether a software change may go out,
and what to tell people.

**Live demo: [study-read-slo-desk-demo.tanglement.dev](https://study-read-slo-desk-demo.tanglement.dev)**

The hospitals, incidents and numbers are invented.

![The desk, with hospitals and the promises made to doctors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-read-slo-desk/docs/main.webp)

## Try it

1. The page opens on **Normal day**. Under **What is happening** choose **Reports to one hospital have stopped**. The headline says 1 of 5 hospitals is affected, with 4 studies delayed and 1 of them urgent.
2. In the table, Mesa County General shows **Stopped** under **Report gets back**. The two other steps stay **OK**.
3. Under **Can we ship this?** choose **Viewer: larger image cache** and press **Check release**. The answer is "HOLD", because an incident is open.
4. Choose **Report delivery: retry and alert when a hospital stops acknowledging**. The box **This is a reliability fix** is now ticked. Check again: the answer is "SHIP TO ONE HOSPITAL FIRST".
5. Under **Tell people** press **Handoff to the Australian team**. The message gives the state, the next action and the budgets left.

## What it does

| Part | What it does |
|---|---|
| What is happening | Picks one of five written scenarios |
| Who is affected | Shows each hospital's three steps, delayed studies and urgent ones |
| What we promise clinicians, and whether we are keeping it | Three promises, each with its failure budget over 28 days |
| Can we ship this? | Judges one of four listed changes |
| Tell people | Gives a message for radiologists and operations, or a handoff to the next team |
| Why one late study at night does not page anyone | Compares a plain burn-rate alert with this desk's on two night cases |
| Take it to Grafana | Links to the dashboard file, the alert rules and the metrics |

A failure budget is how many late or failed studies a promise allows.

## Why it is built this way

- **An open incident holds changes that are not marked as fixes.** The release check treats a slowed or degraded service as an incident too. During an incident, a marked fix goes to one hospital first. The limit: the desk believes whoever ticks the box.
- **Outside an incident, the budget decides.** Each change lists the promises it could break, and the one with the least budget left counts. With 25% or less left, the answer is not a plain `SHIP`. The limit: those lists are written by hand.
- **One late study at night does not fire the burn alert.** At low volume, a single bad study makes a plain burn-rate alert fire. This one also asks for 3 bad studies in the last hour. The limit: 1 or 2 real failures stay quiet too, so a separate rule watches urgent studies waiting over 5 minutes.
- **The table is about hospitals and studies, not servers.** The limit: counts come from fixed shares and are rounded, so a hospital can show Slow with 0 delayed studies.
- **Alert rules and the dashboard start from the page's promises.** Both use the promises in `domain.py`, and a test compares the saved copies with freshly generated ones. The limit: after a change, someone has to run `scripts/generate.py` again.

![A release check during an open incident](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/study-read-slo-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Web page] --> A[FastAPI app]
  A --> E[Budget, alert and release rules]
  E --> D[Promises, hospitals, scenarios]
  A --> O[Metrics, alert rules, dashboard]
  O --> D
  O --> E
  P[Prometheus] -->|reads metrics| A
  G[Grafana] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Alerts | Prometheus rules, tested with promtool |
| Dashboard | Grafana, loaded from a JSON file |
| Example service | Kubernetes example with zone spread, probes and a disruption budget |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in `projects/study-read-slo-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn readslo.api:app --port 8080

# stop it with Ctrl+C; with Docker, this starts the desk, Prometheus and Grafana
docker compose -f observability/docker-compose.yml up --build
```

Uvicorn serves the desk at http://localhost:8080. Docker serves Grafana at http://localhost:3000.

## Technical details

- **Privacy:** there is no patient data and no sign-in.
- **Data:** the scenarios are fixed tables, and each promise starts from a fixed count of past failures. The desk does not read a real system.
- **Release answers:** `SHIP`, `SHIP TO ONE HOSPITAL FIRST` or `HOLD`.
- **Burn alert:** the last hour and the last 5 minutes must both burn faster than 14.4 times the allowed rate, with at least 3 bad studies in the hour.
- **Metrics:** `/metrics` serves numbers for Prometheus. Docker starts it with the stopped reports scenario.
- **Tests:** pytest covers the rules and the app. The alert rule tests in `observability/rules.test.yml` run with promtool through `ci.sh`, in Docker.
- **Not included:** sending of pages or messages, and history between visits.
