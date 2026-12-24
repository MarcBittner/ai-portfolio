# Green status evidence check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://green-status-evidence-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An engineering leader with several product teams hears "green" on Monday and learns too late that a school date will be missed. This demo checks what each team said against its tickets, releases and defects. When the date will not hold, it finds the scope cut that makes the date and costs schools the least. Then it writes the note that asks for a decision.

**Live demo: [green-status-evidence-check-demo.tanglement.dev](https://green-status-evidence-check-demo.tanglement.dev)**

The teams, records and dates are invented.

![Three teams: what each one reports and what its records say](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/green-status-evidence-check/docs/screenshot.png)

## Try it

1. Press **Check Assessment**. The team reports green and "80% done". The records show 48% done by size and a 32 in 100 chance of making the date. Two problems are marked **Left out of the report**.
2. Press **Apply the smallest cut**. The district comparison report and its export are deferred. The plan is now **On track**, at 89 in 100.
3. Press **Slip Platform to February 22, 2027**. The same plan drops to 16 in 100 and is **Likely to miss**.
4. Press **Apply the smallest cut** again. A fixed-form test that does not wait on Platform replaces adaptive question selection. The district comparison report comes back. The plan is at 88 in 100.
5. Press **Write escalation note** for the dates, the cuts and the decision needed. Then press **Defer** under "Screen reader support in the test player". It is refused, because it is a legal requirement.

## What it does

| Part of the page | What it does |
|---|---|
| Records say | Sets each team's reported status beside a status worked out from its records, with four delivery measures |
| The report says | Takes the report claim by claim: it holds, it does not hold, or a problem was left out |
| Work left in this release | Lets you defer an item, use a smaller version or put it back, and recalculates the date |
| Records behind this check | Lists the tickets, sprints, releases and defects the numbers come from |

![The plan after Platform slipped: the claims, the second cut and the escalation note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/green-status-evidence-check/docs/detail.png)

## Why it is built this way

- **Teams are judged on what they said.** Each claim is quoted from the report. A problem the report does not mention gets its own label. The quotes were picked by hand: the demo does not read free text.
- **The date is a chance, not an average.** The work left is simulated 4,000 times at the pace of the last 8 weeks. "On track" needs 85 runs in 100. The model is simple: one pool of capacity per team, with work taken in list order.
- **The cheapest cut is found by comparing the allowed plans.** The one that makes the date and gives up the least value is applied. Accessibility and student privacy work is not up for cutting. The value scores are invented.
- **Code checks the note when a language model words it.** A draft that drops a cut, or adds a date or a number, is replaced by the rule-based note. The check does not catch a wrong statement made without a date or number, so a person should read the note before sending it.

## Architecture

```mermaid
flowchart LR
  B[React page, plan kept in the address] -->|plan| S[Node server]
  S --> D[Sample records in code]
  S --> F[Simulation and cut rules]
  S --> C[Claim checks]
  S -->|optional| M[Language model]
  M --> N[Note check]
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | Node 22, no server framework |
| Data | Sample records in the code, no database |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080. Or use Docker:

```bash
docker build -t green-status-evidence-check .
docker run -p 8080:8080 green-status-evidence-check
```

## Technical details

- **Where things are:** `src/forecast.ts` simulates the work, `src/plan.ts` holds the cut rules, `src/review.ts` checks the claims, and `src/note.ts` writes and checks the note.
- **Visitors:** the plan is in the page address and travels with each request. The server keeps no plan, so visitors do not see each other's cuts, and reload, back and a server restart keep the plan. **Reset sample data** clears it.
- **Language model:** `LLM_GATEWAY_URL` points at an OpenAI-compatible server. `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional. Without the address, or after 10 seconds with no answer, the note is written by rules. The page says which one you are reading.
- **Tests:** the verdicts, the claim labels, refused cuts, the Platform slip and recovery, the note check, a model that is down or silent, bad input, and two visitors with different plans.
- **Not included:** sign-in, links to a real ticket or release system, saved history, and moving people between teams.
