# Mailbox Move Wave Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mailbox-move-wave-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that moves its email to a new Microsoft 365 tenant does it over several weekends. When a person and a shared
mailbox move on different weekends, that person is locked out on Monday. This app plans the weekends by who really uses
whose mailbox, and says what to do when one mailbox fails on the night.

**Live demo: [mailbox-move-wave-desk-demo.tanglement.dev](https://mailbox-move-wave-desk-demo.tanglement.dev)**

The company, people and mailboxes are invented.

![Weekends as columns, with red lines where access is cut](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailbox-move-wave-desk/docs/screenshot.png)

## Try it

1. The first screen shows a plan by department. It locks 89 people out of a mailbox they work in. Each red line is access that stops.
2. Press **Regroup by who uses what**. About half as many people are locked out, and the lost access-days fall from 428 to about 70.
3. Under **Split access**, press **Keep together** on a pair. The plan is worked out again, and the message shows the cost before and after.
4. Open **Move night**, tick **Helpdesk** and press **Work out who to hold back**. Press **Hold this group** on the cheapest.
5. Open **Files for a weekend** and pick `weekend-2-rights.ps1`. It gives back the access whose two ends have arrived.

## What it does

| Part | What it does |
|---|---|
| Rules | Kind of move, people per weekend, weekends booked, closed weekends |
| Map | Every person and shared mailbox by weekend, with the access each Monday lacks |
| Split access | Each cut pair, how often it is used, and why the plan leaves it apart |
| Move night | Who to hold back when mailboxes fail, and what each choice costs |
| Files for a weekend | Address list, PowerShell and a call list for the help desk |
| Desk size | What larger or smaller weekends would change |
| Left out | Permission rows that do not decide the plan, with the reason |
| Your own export | Reads your files, or the ones the included script collects |

## Why it is built this way

- **Use counts, not permission alone.** Old exports are full of access nobody uses. Each pair is weighed by the days it was used in the last 90, so the plan cuts idle access first. Without a usage file every right counts as used daily, and the screen says so.
- **The kind of move changes the advice.** Between two tenants every right stops until both sides have moved. In a hybrid move from on-premises Exchange most rights keep working after a step by hand.
- **The hold on move night is exact.** Holding too few people cuts access. Holding too many wastes the weekend. The smallest-loss group is a minimum cut, and tests compare it with every possible group on 40 small cases.
- **A rule that cannot be met is said out loud.** Too few weekends, or a department with every weekend closed, gives the reason and a button that repairs it.
- **Exports stay in the browser.** A list of who reads whose mail is sensitive. The server only sends the page and has no upload route, and the page may only connect to its own server.

![Three choices after a mailbox failed on move night](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailbox-move-wave-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[collect-mailbox-rights.ps1] --> C[Four CSV files]
  C --> E[Pairs of person and mailbox]
  subgraph Browser
    E --> W[Planner in a web worker]
    W --> M[Map and split access]
    M --> N[Move night: minimum cut]
    N --> W
    M --> F[Weekend files]
  end
  S[FastAPI] -->|page and script only| Browser
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 19, Vite, a web worker, SVG |
| Server | Python 3.11, FastAPI, only for the built files and `/health` |
| Scripts | PowerShell for Exchange Online |
| Tests | Vitest, pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
WEB_DIST=web/dist uvicorn wavedesk.main:app --port 8080
```

## Technical details

- **Privacy:** nothing is stored. A reload returns to the sample, so visitors cannot affect each other.
- **Planner:** simulated annealing with fixed seeds, then repeated moves of whole teams. It matches the best of all assignments on 40 small estates. On large ones it is good, not proven best: a later replan can find a slightly better one.
- **Costs:** a manual fix counts as 0.25 access-days, a late cancellation as 1 per person, an extra weekend as 10. They are set in `rules.ts`.
- **Input:** nested groups are opened, deny entries cancel grants, deleted accounts and inherited rights are left out, and an account that opens a third of all mailboxes is set aside. Up to 3,000 mailboxes.
- **PowerShell:** four tests run the collector and the rights script in a real PowerShell with stand-ins for the Exchange commands. They are skipped where `pwsh` is missing. Nothing has been run against a live tenant.
- **Limits:** one weekend per week. Copy speed, Teams, files, devices and the final domain switch are not planned. The hybrid rules are simplified, so test calendar pairs first.
