# Will this change make us miss a power market bid?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bid-deadline-infra-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A power trading firm has to file its bids by fixed times each day. The people who run its
cloud platform need to know if an upgrade, a failure or a new project puts a filing at risk.
This app answers that and builds a quarter plan from the same numbers.

**Live demo: [bid-deadline-infra-desk-demo.tanglement.dev](https://bid-deadline-infra-desk-demo.tanglement.dev)**

The firm, its platform, its bid times and its failure rates are all invented.

![A change check showing which bid runs would be missed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bid-deadline-infra-desk/docs/main.webp)

## Try it

1. Under **Check a change before you apply it**, keep **EKS version upgrade** and set **Start time** to 09:00. Press **Check change**. Two bid runs are missed, and the earliest safe start is 12:15.
2. Press **Check Terraform plan** with the sample plan that is already in the box. At 09:00 one bid run is missed. Set **Start time** to 20:00 and press it again. The answer is now safe.
3. Under **What if something fails?**, keep **Dagster control plane**, 08:30 and 90 minutes. Press **Simulate failure**. Two bid runs are missed.
4. Under **What should Infrastructure do this quarter?**, keep 10 in **Engineer weeks available** and press **Build plan**. A table shows what to do and what waits. A memo sums it up.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Check a change | Picks one of seven kinds of change and a start time, and shows the effect on each bid run |
| Check Terraform plan | Reads the JSON from `terraform show -json` and maps its resources to parts of the platform |
| Bid deadlines table | For each run: when data is ready, the deadline, run length, spare minutes and status |
| Simulate failure | Takes one part of the platform down for 5 to 720 minutes |
| Build plan | Fits projects into the engineer weeks you have, and writes a short memo |

## Why it is built this way

- **One rule judges each bid run.** A run needs one unbroken healthy stretch, at least as long as the run, between data ready and deadline. The change check, the failure view and the plan all call the same function for it. The limit: the plan scores the GitHub project differently, as a quarter of a Dagster outage.
- **Dependencies are followed all the way down.** A network change reaches all five bid runs, though no run names the network. It reaches them through the cluster and what sits on it. The limit: the dependency map is written by hand, so a missing link stays missing.
- **An unmapped resource type goes to a person.** A changed Terraform resource whose type matches no rule is listed for hand review, and the answer is not "safe". The limit: most rules match only the start of the type name, so a Route 53 record is counted as a network route.
- **Projects are ranked by return per week.** The order is missed bids avoided a year per engineer week. The plan walks down that order and takes what still fits. The memo gives the cost of each project it picks, but not of those that wait. The limit: this is a simple greedy pick, not the best possible mix.

![The quarter plan with chosen and deferred projects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bid-deadline-infra-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] -->|JSON| A[FastAPI app]
  A --> E[engine.py: deadlines, plan reader, ranking]
  E --> D[data.py: invented platform, bid times, backlog]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with inline styles and script |
| Data | Python dictionaries and lists in `data.py`, with no database |
| Tests | pytest on the engine and the API |

## Run it

Needs Python 3.11 or newer. Run from `projects/bid-deadline-infra-desk`, then open http://localhost:8080 in a browser.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn bidinfra.app:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in and no database. A pasted plan is sent to the server, read, and not saved by the app.
- **Safe start:** the search moves in 15-minute steps from the time you asked, within the same day, and stops at the first time where each bid run is on time. It offers no start where the change would run past midnight. It ignores unmapped resources.
- **Tight:** a run is marked tight when an outage overlaps its window and leaves less than 30 minutes spare without missing.
- **One apply:** resources in one plan are treated as changing side by side. Each part is down for as long as its slowest resource.
- **Skipped entries:** resources whose only actions are `no-op` or `read` are left out.
- **A known rough edge:** a plan whose changed resources are all unmapped also says no safe start is left today.
- **Input limits:** a pasted plan is capped at 200,000 characters, and the quarter plan takes 0 to 52 weeks.
- **Not included:** a connection to a live cloud account, cluster or warehouse, and any handling of weekends or market holidays.
