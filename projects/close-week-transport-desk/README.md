# Close Week Transport Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://close-week-transport-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Before the books close, an SAP finance team must choose which finished changes still go to production. A change can
carry a colleague's untested work with it, or undo last week's emergency fix. This desk finds those traps, plans the
imports within the team's hours, and shows the manager which step gets the most in.

**Live demo: [close-week-transport-desk-demo.tanglement.dev](https://close-week-transport-desk-demo.tanglement.dev)**

The health plan, its team, transports and costs are invented.

![This week: the costliest trap, the steps that help most, and the queue with a reason for each decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-week-transport-desk/docs/screenshot.png)

## Try it

1. **This week** shows 11 transports. 6 can go before the freeze, 5 wait, and waiting costs $98,200. Press **See what it would break** on the provider payment fix.
2. The table marks `FDVK900401` in red. It is a half-tested accrual change in the same program, and it would go live too.
3. Press the first **Add to plan**. The plan now has the developer release the fix again without that change. It moves to Tuesday, and the cost of waiting falls to $36,600.
4. Open **This week** again. The next step gets the revenue change in, but takes 6 hours of incident work off the senior developer and pushes out the allocation job. Press **Add to plan** to see it, then **Undo**.
5. Open **Import list** and press **Copy the list**. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| This week | The decision on each transport with its reason, the steps that save most, the team's hours and the dates |
| Import list | The imports in order, who watches each one, and what must be released again after the close |
| Your own queue | Takes your queue, live imports and team by paste or file |

Press a transport's name to see what production would hold after it, and to change its test, approver, costs or hours.

## Why it is built this way

- **Whole objects move, not lines.** An SAP transport exports the full object as it stood at release. So the desk replays the imports object by object and shows which changes are inside. It works from object names and release times and does not read the code.
- **Rules and replay check each other.** The planner uses rules between transports. The replay knows none of them. A test compares the two on 2,000 random queues of up to five transports, against each possible plan.
- **Each step is tried before it is offered.** The saving is the difference between two full plans, so it includes what the step pushes out. Steps are tried one at a time, not in
  pairs. A planned step is not a done one: the badge then says "if tested", "if approved" or "if released again".
- **A failed test gets no way around it.** The same goes for a change its own developer approved. The desk offers a second approver, not an exception. It trusts the test result you give it.

![The fix released again: production no longer gets the half-tested change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/close-week-transport-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, queue kept in the browser] -->|queue, live imports, team, dates| A[FastAPI]
  A --> P[Planner: cheapest set that fits] --> R[Replay: what production holds]
  P --> S[Steps: change one thing, plan again]
  R --> W[Reasons and import list]
  S --> W --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Page | TypeScript, React 18, Vite |
| Data | No database: the browser keeps the queue |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/close-week-transport-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn transportdesk.main:app --port 8080
```

## Technical details

- **Cost of waiting:** the cost of missing the close, plus a daily cost until the import. Both are estimates you enter.
- **Planning:** two imports before the freeze. The search tries combinations and drops those that cannot win. If a queue is too tangled to finish, the page says a cheaper plan may exist.
- **Close programs:** a program that runs in the close needs a number of night runs before the freeze. You set the number.
- **A new release:** built on production after the first import, so it can only make the second.
- **Privacy:** the queue stays in the browser's local storage. The server plans it and keeps no copy.
- **Limits:** 14 transports, 12 people, two imports. Dependencies come from the `uses` column, so one that is left out is not seen.
- **Not included:** an AI model, sign-in, a connection to a live SAP system, import by itself, customizing keys inside a table.
