# SaaS License Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://saas-license-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

People leave a company and their software seats often stay. This app checks every seat in
twelve apps against the staff roster, lists what to revoke or fix, adds up the saving,
and estimates what new hires would cost.

**Live demo: [saas-license-desk-demo.tanglement.ai](https://saas-license-desk-demo.tanglement.ai)**

The company, its 18 people, the apps' seats and the prices are invented.

![Findings from the seat check, with the monthly saving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-license-desk/docs/main.webp)

## Try it

The demo state is shared by all visitors.

1. Press **Reset demo data**, then **Run reconcile**. You see 42 findings and $754.68 a month that could be reclaimed.
2. Press **Reclaim** on the first row. The seat count and monthly spend drop, and `Reclaimed this session` counts it.
3. Leave `New hires` at 25 and press **Forecast**. The table shows the added cost and which apps run past their bought seats. Enter 34 and Slack also changes price tier.
4. Press **Triage** on the stolen laptop text already in the box. You see priority P1 and the steps to follow.
5. Under `New hire standard stack`, press **Show stack and cost**. Each app says whether a seat is free.

## What it does

| Part | What you get |
|---|---|
| Seat check | Leavers with access, seats unused over 60 days, apps over their bought seats |
| Register gaps | Apps with no owner or no enforced MFA, and overlapping tools |
| Register | Owner, tier, seats and monthly cost per app, also as CSV |
| Forecast | Cost and seats for up to 200 new hires |
| Triage | A request sorted into five types, with a priority and written steps |
| New hire | The standard apps and monthly cost for five roles |

## Why it is built this way

- **Plain rules, no model.** Each finding comes from the code with its evidence beside it. The limit: the only sign of use is each seat's last login.
- **Leave is not treated as dormant.** A person on leave gets no dormant or leaver finding. The limit: the demo's date is fixed, so idle days do not grow.
- **Only seat findings can be reclaimed.** The server refuses to reclaim any other kind. The limit: there is no owner approval step, one call removes the seat.
- **Unmatched requests are labelled.** A request with text but no keyword is filed as a general access request and says so. The limit: keywords match inside any text, so "I lost my password" is filed as a lost laptop.

![The forecast and a triaged request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-license-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Invented roster and seats] --> C[Rules in core.py]
  B[Browser page] --> API[FastAPI app]
  API --> C
  C --> S[Seat state in memory]
  C --> F[Findings, forecast and steps]
  F --> API
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, no database |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer, bash and git. The page is then on port 8071, unless `PORT` is set.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/saas-license-desk
./run.sh setup
./run.sh test
./run.sh serve
```

## Technical details

- **Finding ids:** they are renumbered after each change. An id from an old list, or an old page on a shared demo, can reclaim a different seat.
- **Saving:** the sum of seat prices for leaver and dormant findings. It does not check contract terms.
- **Forecast:** only Google Workspace, Slack, 1Password and Jamf grow with headcount. Tier prices are illustrative.
- **Privacy:** no sign-in and no real data. The server does not keep the text of a request. Reclaimed seats come back with a reset or a restart.
- **Data:** the roster and seat lists are in `data.py`, the rules in `core.py`.
- **Not included:** real HR or app connections, and any change to a real account.
