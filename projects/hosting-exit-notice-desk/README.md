# Hosting exit notice desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hosting-exit-notice-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A platform team is moving its clients, one by one, from an old hosting contract to AWS. Months
before the last client moves, someone must decide: send notice on the old contract, buy an
extension, or let it renew for a year. This app prices the three answers, rules out the unsafe
ones, and shows which change to the plan would alter the decision.

**Live demo: [hosting-exit-notice-desk-demo.tanglement.dev](https://hosting-exit-notice-desk-demo.tanglement.dev)**

The team, clients, contracts and figures are invented.

![The decision screen with the three answers priced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-exit-notice-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. On paper everyone is off by 4 July, before the term ends. The app still says to send notice and buy the 3-month extension. At the pace of the finished moves, clients go dark in 20 of 100 runs.
2. Under **What would change the answer**, press **Take** beside "Pause Developer portal". The answer becomes **Send notice. Leave when the term ends.** and the expected cost falls from $17.96M to $17.06M.
3. Select **Skylark Air** in the timeline, leave **Weeks of extra work** at 4 and press **Rehearsal failed**. The answer goes back to the extension.
4. Press **Find a better plan**. It moves Fernhill Grocers, the client with the most room, to the end. Notice is safe again, at $16.95M.
5. Open **Decision note** for the text to send to finance, with **Copy note** and **Download note**.

## Screens

| Screen | What it does |
|---|---|
| Decision | The answer and its reasons, the three options priced, the changes worth making, a timeline per client, and who is free for client moves |
| Your figures | Contract terms, AWS commitment, team and other work to edit, plus two lists to paste or load from CSV. **Use these figures** runs them |
| Decision note | The decision, the reasons and what it rests on, as plain text |

## Why it is built this way

- **Slips come from the team's own record.** Each simulated run draws planned against actual weeks from the finished moves. It redraws the record itself first, because nine moves are weak evidence. It assumes the next clients slip like the last ones.
- **Going dark is a limit, not a price.** If clients could still be on the old platform when the supplier may switch it off, in more runs than you accept, that option is ruled out however cheap it is. You set the limit. The app does not know what an outage costs.
- **A slip can cost a season.** A client that misses its last weekend before a change freeze waits until the freeze ends. An average delay would hide that. Cutovers are placed on weekends only.
- **People are the real constraint.** Clients that accept only US staff wait for US staff. Other clients get staff in India first, so the scarce people stay free. It counts people per skill, not names or holidays.
- **AWS savings count only when they lower the bill.** Each commitment year costs the usage or the commitment, whichever is higher. Discounts and credits are left out.

![The timeline of client moves with change freezes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hosting-exit-notice-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the plan] -->|whole plan as JSON| A[FastAPI]
  L[CSV lists] --> B
  A --> V[Plan checks] --> D[Prices the three answers]
  D --> S[Week by week simulation]
  D --> M[Tests each single change]
  A --> F[Search for a better plan] --> S
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Simulation | NumPy |
| Screens | TypeScript, React 18, Vite |
| Tests | pytest, Ruff, Vitest |

## Run it

Needs Python 3.11 and Node 22, from this folder.

```bash
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest -q
python -m uvicorn exitdesk.main:app --port 8080
```

## Technical details

- **Privacy:** the plan lives in your browser. The server gets it with each request, answers and keeps nothing, so visitors never see each other's plan and a restart loses nothing.
- **Simulation:** 2,000 runs, or 1,000 with more than ten clients. The seed is fixed, so a new figure comes from your change and not from chance.
- **Costs:** what the old contract takes after the term ends, the AWS bill of the listed commitment years, and the price of paused work, contractors and freeze credits. A begun holdover month is billed whole. Paused work and contractors are paid until the last cutover.
- **Search:** it tries new orders and pauses step by step, then checks the winner on other runs. It can miss the best plan, and the screen says so.
- **Limits:** 20 clients, 10 pieces of other work, three years ahead. Answers are worked out one at a time, so visitors may wait. Pages still load meanwhile.
- **Tests:** schedules, contract costs and AWS bills are checked against small cases worked out by hand. The search is compared with every possible order on a small plan.
- **Contract terms assumed:** the extension must be bought with the notice, for the whole contract.
- **Not included:** live billing data, partial shutdown of the old contract, AWS discounts and credits, sign-in. No language model is used.
