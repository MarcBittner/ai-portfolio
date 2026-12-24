# Major Account Adoption Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://major-account-adoption-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Hono](https://img.shields.io/badge/Hono-E36002?logo=hono&logoColor=white)](https://hono.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A software vendor has a few very large customers whose teams adopt its developer platform one workload at a
time. This app is for the people who look after them. It shows which account is at risk, what
blocks the next workload, and how large a commitment the usage can carry.

**Live demo: [major-account-adoption-desk-demo.tanglement.dev](https://major-account-adoption-desk-demo.tanglement.dev)**

The accounts, people, usage and prices are invented.

![The portfolio scorecard above one account plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/major-account-adoption-desk/docs/main.webp)

## Try it

1. In **Portfolio scorecard**, open the enterprise software account, the last row. Its largest workload is waiting on a legal review.
2. Press **Mark cleared** on that workload. Yearly spend that is blocked falls from $5.58M to $3.66M, and moving the workload to production becomes a next action.
3. Under **Structure the commit**, set **Average yearly commit ($)** to 5,000,000. The deal turns to "Over-committed", with the gap per year and who must approve.
4. Press **Use suggested commit**. The figure becomes 1,050,000 and the deal fits the forecast.
5. Under **Executive business review**, press **Draft opening with AI**. You get one paragraph, and the line below it says who wrote it and what was checked.

## What it does

| Part | What it does |
|---|---|
| Portfolio scorecard | Health, run rate, growth, commitment pace, blocked spend and first action per account |
| Account plan | The workloads of one account with stage, yearly value and blocker |
| Next best actions | Ranks falling usage first, then blockers, commercial steps and expansion |
| Structure the commit | Sets forecast against commitment per year and names the approvals |
| Executive business review | Drafts the opening paragraph for the meeting |
| Signals for Product | Requests from blocked workloads, ranked by the spend that waits on them |

## How the AI is kept honest

- **The model writes one paragraph.** Health, actions, forecast and deal checks are arithmetic in `src/rules.ts`. The model gets a short list of facts and returns the opening text. A person should still read it before a customer does.
- **A figure outside the facts is thrown out.** Each figure in the draft must appear in the facts it was given. It is a match on digits. "Forty percent" in words passes, and so does a real figure used in the wrong place.
- **Common promises are blocked.** A draft with "guarantee", "we promise" or "free of charge" is dropped, as is one that does not name the account. Other wording passes, such as "has our word".
- **It works without a model.** If a draft is refused or no model answers, a standard opening built from the same facts appears, with the reason. It is plain text put together by code.

![The drafted opening with its source and the check result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/major-account-adoption-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] -->|cleared blockers, terms| S[Hono on Node]
  D[Sample accounts] --> R[Rules: health, actions, forecast, deal]
  S --> R --> B
  R -->|facts| M[Model gateway, optional]
  M --> C[Figures, name and promise check]
  C --> B
  T[Standard opening] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Hono on Node 22, bundled with esbuild |
| Data | Sample accounts in `src/data.ts`, no database |
| AI | A chat-completions gateway set with `LLM_GATEWAY_URL`, optional |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/major-account-adoption-desk
npm install
npm run build
npm test
export LLM_GATEWAY_URL=...   # optional, a chat-completions gateway
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the server keeps no state. Cleared blockers and deal terms live in the page and go away on reload. When a gateway is set, it receives the account facts and the visitor's IP address, if the proxy in front of the app passes one on in the header it reads. Without that header, as in a local run, the word "local" is sent instead.
- **Forecast:** today's usage plus the room left in each workload, weighted by stage and cut to 0.4 of that while a blocker is open. New use ramps up over 18 months.
- **Commit:** the suggestion is 90% of the average yearly forecast, rounded down to $50,000. It assumes 3 years, 15% discount and a ramp. Change those and it may no longer fit.
- **Approvals:** over 15% discount goes to the deal desk, over 25% also to finance. Multi-year or ramped terms go to legal. A gap to the forecast goes to finance.
- **Limits:** stage weights are set by hand, not learned from past deals.
- **Not included:** sign-in, saved plans, or a link to a CRM or billing system.
