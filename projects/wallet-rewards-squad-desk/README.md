# Wallet Rewards: Two Squads, One Quarter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-rewards-squad-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A mobile wallet pays people rewards to come back, and some rewards attract scripts instead of
customers. This app is for the manager of the two squads behind it. It reads each reward
experiment, fits the quarter to the people who are really there, and shows why a request is in
or out.

**Live demo: [wallet-rewards-squad-desk-demo.tanglement.dev](https://wallet-rewards-squad-desk-demo.tanglement.dev)**

The wallet, the engineers, the experiments and all figures are invented.

![The desk with reward experiments, expected results and the quarter roadmap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-rewards-squad-desk/docs/main.webp)

## Try it

1. In **Reward experiments**, find **Season progress bar** and press **Add a week of traffic** three times. The call changes from "Keep running" to "Ship", and expected retention rises from 20.4% to 21.8%.
2. In **Quarter roadmap**, tick **Commit first** for **Rewards center redesign**. It becomes "Committed". The farming check and the weekly digest change to "Does not fit".
3. In **Engineers and their growth goals**, move the senior engineer of the **Retention squad** to the **Activation squad**. Both capacities are worked out again, and one more retention item drops out. Move a second engineer the same way and the app refuses, because a squad must stay at 2 to 4 people.
4. Under **What the team learned**, press **Draft a research question** for **Seven-day streak bonus**. You get one question, and the line below says who wrote it.

## What it does

| Part | What it does |
|---|---|
| Reward experiments | Gives each test a call: ship, keep running, stop or drop, with the figures behind it |
| Quarter roadmap | Ranks requests per squad and commits them until the engineer-weeks run out |
| Engineers and their growth goals | Moves people between squads and matches each growth goal to committed work |
| What the team learned | Keeps the lesson of each finished test and drafts a question for research |
| Update for product, design and research | A plain summary, rebuilt from the current plan |

## How the AI is kept honest

- **The model writes one thing.** It drafts the research question. The calls, scores, plan and forecast are arithmetic in `src/desk.ts`. The question itself is still model text, so read it before you use it.
- **A reply in the wrong form is thrown out.** It must be a single question of at most 35 words, with no digits. If not, a question written in advance is shown, with the reason. This checks form, not sense: a figure in words, such as "two thirds", gets through.
- **A good lift does not save a farmed reward.** The streak bonus raised retention from 18.0% to 21.8%, and the call is still "Stop", because suspected farming rose from 1.0% to 6.2% of wallets. The rule needs a rise of more than half that is unlikely to be chance. A smaller rise passes.
- **A stopped reward stays out of the plan.** Its score is zero, and **Commit first** does not bring it back. This covers requests tied to a test. An untested idea uses a confidence typed into the sample data.
- **It works without a model.** With no gateway, or one that fails, the prewritten question appears and says no model wrote it. Only the two failed experiments in the sample have one.

![What the team learned from three experiments, with the streak bonus stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-rewards-squad-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: React] -->|choices| S[Node server]
  S --> D[Experiment calls, roadmap and forecast]
  D --> B
  S -->|failed experiment| M[Model gateway, optional]
  M --> C[Form check] --> B
  P[Prewritten question] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Server | Node 22 with its built-in HTTP server, no runtime packages |
| Data | Typed sample data in `src/data.ts`, no database |
| AI | A chat-completions gateway set with `LLM_GATEWAY_URL`, optional |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
cd projects/wallet-rewards-squad-desk
npm install
npm run build
npm test
export LLM_GATEWAY_URL=...   # optional, a chat-completions gateway
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the server keeps no state. Your changes live in the page and are sent with each request, so a reload starts again. When a gateway is set, it receives the experiment result and the visitor's IP address.
- **Statistics:** a test needs enough wallets for 80% power at the 5% level before it can ship or drop. Checking a test every week raises the chance of a false win, and the app does not correct for that.
- **Capacity:** a 12 week quarter, minus time away, times 0.8, minus the share kept for exploration.
- **Limits:** added weeks repeat the rates seen so far, so they shrink doubt and cannot change a trend. Requests are not checked against the skills of a squad. Request bodies stop at 10,000 bytes.
- **Tests:** cover the calls, the roadmap, squad limits and rejected model replies.
- **Not included:** sign-in, saved plans, or a link to an analytics or ticket system.
