# Which of the assistant's changes do you take?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://line-plan-partial-approval-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
![Recorded Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A clothing brand plans a season in a list of everything it will sell, called a line plan. An assistant
proposes changes to it. This app lets a person take some and refuse others, and keeps the season one
that can still be made.

**Live demo: [line-plan-partial-approval-demo.tanglement.dev](https://line-plan-partial-approval-demo.tanglement.dev)**

The brand, its items, prices and people are made up. So is the mill's smallest order of 3,000 yards.

![Three proposed fabric changes above the season's figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/line-plan-partial-approval/docs/screenshot.png)

## Try it

1. Press **Ask the assistant**. Eight price changes appear, each with its reason and its effect on the season. The season's markup (share of sales left after cost) still reads 57.6%.
2. In **Request**, pick the linen shirts one and press **Ask the assistant**. Each of the three cards says it only works together with the other two. Press **Yes to this and item 8, 9**: all three are taken and markup reads 58.4%.
3. Open **Record and undo** and press **Undo this request**. The plan returns to 57.6%, and the record keeps every line.
4. Tick **Add to its instructions**. The 40 test requests appear side by side, without and with the sentence.

## What it does

| Part | What it does |
|---|---|
| Request | One of three ready requests, and one optional sentence for the assistant |
| Season figures | Markup, items under $50 and fabrics below the smallest order, before and now |
| Proposed changes | A yes and a no on each. A change that cannot be taken says why |
| Saying yes as | A merchandiser may take anything. A pricing lead may take prices only |
| Record and undo | Who asked, what was proposed, who said yes, and what going back would change |
| The whole plan | All 24 items, editable by hand |
| Comparison | 40 requests, each with its tool calls, cost and steps |

## Who runs it this way

- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) suggests starting with 20 to 50 tasks, grading the end state, and testing where an agent should not act.
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) describes agents that pause for human feedback at checkpoints.

The fields of the line plan and the markup formula are this app's own choices: (sales minus cost) divided by sales.

## How the AI is kept honest

- **It cannot write.** It has tools that read the plan and one that proposes. Only a person's yes moves a value.
- **Code checks each proposal** against a JSON Schema, the price steps, the fabric library, arrival months and locked items. A percentage the person did not type is refused.
- **A partial yes is worked out each time.** After every answer, code tries each waiting change on the plan as it stands. If a fabric would fall short, it finds the smallest set that fixes it.
- **Undo is not an old copy.** A field's value is the last change that still counts. A later hand edit stays and is named. If going back would leave a fabric short, nothing moves. A test runs 300 random orders against a full replay.
- **The test answers were set first.** Each request's right end state is a set of rules on the plan. 15 of the 40 are rightly left alone.

![After one no, the other two changes cannot be taken](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/line-plan-partial-approval/docs/detail.png)

## What the runs gave

| | Done right, without | Done right, with |
|---|---|---|
| 24 requests used while building | 21 | 21 |
| 16 set aside | 15 | 16 |

The sentence mended two requests and broke one. A sign test cannot tell that from chance. The instructions were not changed after the runs were recorded.

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> A[agent.ts: loop and tools]
  T[(recordings)] --> A
  A -->|reads| P[Plan in memory]
  S --> L[ledger.ts: yes, no, undo]
  L --> R[rules.ts: limits and figures]
  L --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Server | Node 22 `http`, bundled with esbuild |
| Checks | Ajv for the JSON Schema |
| Data | In memory, one plan per visitor |
| AI | Recorded turns of a Claude model, made through the Claude command line |
| Tests | Vitest |
| Container | Docker |

## Run it

Needs Node 22.

```bash
cd projects/line-plan-partial-approval
npm ci
npm run build
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no free text. A random cookie names the visitor's plan.
- **Limits:** plans live in memory for up to 500 visitors and are lost on restart. A record holds 400 lines. A request body holds 2,048 characters.
- **Data:** all made up, in `src/core/data.ts`. The requests are in `src/core/tasks.ts`.
- **Recorded answers:** each turn is used only if the instructions, request, plan and tool results match what it was made from. `npm run record` needs the Claude command line.
- **Cost:** reported tokens at $2 per million in and $10 out, from the [list price](https://platform.claude.com/docs/en/about-claude/pricing), read January 1, 2027. The command line's fixed 1,189 tokens per call are left out. Cached input is priced as plain input.
- **Tests:** rules, answers, undo, roles, route spellings and all 80 recorded runs.
- **Not built here:** the container image and an ARM build, since no container engine was running.
- **Assumptions:** planned pieces do not change with price, and there is no sales forecast.
- **Left out:** a live model call, free-text requests, sign-in and a database. The roles show the server's check and are not security.
- **Main choice:** undo derives values from the changes that still count. The other option, restoring a snapshot, would overwrite later hand edits.
- **At ten times the size:** the search for changes that work together tries every subset, so it would need to search per fabric. Plans would move to a database.
- **Legal duties:** the app collects no personal data and holds its plans only in the server's memory.
