# Fix plan by open route

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fix-plan-by-open-route-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A head of security has more tickets than engineer hours. This app reads AWS exports, a scan and the
ticket list, finds the routes from the internet to customer data, and picks the tickets that cut them
in the hours each team has. On Friday it checks whether the work that says done is really done.

**Live demo: [fix-plan-by-open-route-demo.tanglement.dev](https://fix-plan-by-open-route-demo.tanglement.dev)**

The company, its systems and its customers are invented.

![The plan for the week, with customers within reach before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-plan-by-open-route/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The plan brings the customers within reach from 218 to 81. The same hours spent by scanner score leave it at 218.
2. Press **Add 1 IT hour**. The number falls to 0. SEC-212 comes in, SEC-214 drops out. You now sign 4 exceptions instead of 3.
3. Open **Open routes**. The first route takes seven steps from the build server to the project database.
4. Open **Check the work** and press **Play the week**. Six tickets say done, four are proven, and 218 customers are still within reach. One port was closed for IPv4 only.
5. Press **Finish SEC-203 and check again**, then **Scan again for SEC-192 and check again**. The number is 0. Press **Write the brief**.

## Screens

| Screen | What it does |
|---|---|
| Plan of the week | The chosen tickets with a reason each, hours per team, what more hours would buy, and the exceptions to sign |
| Open routes | Each route step by step, with the tickets that would cut it |
| Check the work | Holds done tickets against fresh files and counts the customers within reach again |
| Leadership brief | The decision needed, the open risk, the exceptions and the check, as text to copy or save |
| Files | The nine input files, to edit, paste or load |

## Why it is built this way

- **Customers within reach decide, then routes, then due dates.** A score of 9.8 waits when no outsider can get to it. The limit: customers count equally, and the plan is only as good as the list of where their data is.
- **With up to 14 useful tickets on routes the planner tries each choice that fits.** A test compares it with a full search of the sample for seven hour budgets. Above that it builds the plan step by step and says so.
- **A doubt counts for the attacker.** A condition the app cannot judge is taken as met and shown on the route. The limit: bucket policies, key policies and organisation policies are not read, so a route can be missed.
- **Done means seen in the files.** A patch needs a scan dated after the ticket was closed. The limit: AWS exports carry no date, so the check trusts that they are fresh.
- **Your files stay in the browser tab.** The page is served with `connect-src 'none'`, which tells the browser to block requests from scripts. The server has no address that takes a file.

![The check finds a port that is still open over IPv6](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-plan-by-open-route/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Exports, scan, tickets] --> P[parse.ts]
  P --> G[graph.ts: routes]
  I[iam.ts: who may do what] --> G
  N[net.ts: who can connect] --> G
  G --> L[plan.ts: choice of tickets]
  L --> B[brief.ts]
  F --> C[check.ts: is it really done]
  C --> B
  S[FastAPI] -. serves the page .-> P
```

## Stack

| Layer | Choice |
|---|---|
| Page and logic | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/fix-plan-by-open-route
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn fixplan.main:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** files live in the tab's session storage and go when the tab is closed. Real exports name people and systems, so treat a saved brief as confidential.
- **Duties on the data:** the app holds no customer records, only the size of each group. Account names in `iam.json` are personal data.
- **Limits:** one account, 2 MB a file. Load balancer targets, network ACLs and prefix lists are not read. Of the ways to gain rights, only a role or user that may change its own policies is followed.
- **Assumptions:** a console password without MFA counts as stolen. A machine an outsider controls can connect out freely.
- **Tests:** the routes of the sample were worked out by hand first.
- **Main choice:** a search over facts an outsider holds. A plain path search was not taken, because a database needs a login and a network way together.
- **Left out:** live AWS access, sign-in, ticket sync and a model. The rules give an answer that can be checked line by line.
- **At ten times the size:** the search should move to a worker, and the plan to an integer solver.
