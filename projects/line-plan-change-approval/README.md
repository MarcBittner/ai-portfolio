# Which of the assistant's season changes do you take?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://line-plan-change-approval-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node.js 22](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A clothing brand plans a season in a line plan: the list of everything it will sell, with price,
cost and fabric. An assistant proposes changes. Many only work together, so this app shows which
you can take, and undoes them safely.

**Live demo: [line-plan-change-approval-demo.tanglement.dev](https://line-plan-change-approval-demo.tanglement.dev)**

The brand, items, prices, fabrics and the fabric maker's smallest order are all made up.

![Proposed changes, each with its reason, its effect and a yes or no](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/line-plan-change-approval/docs/screenshot.png)

## Try it

1. Press **Ask the assistant**. The first request asks for 62 percent markup. Six proposed changes appear, each tied to others: "Only together with items 3 and 4".
2. Press **Yes, with items 3 and 4** on item 2. All three move at once, and the figures at the top change.
3. Under "The record", press **Undo this request**. The three items return to wool blend, and the record keeps both steps.
4. Tick the sentence under "Change one thing" and press **Run the same request with this sentence**. The 40 test requests appear, without and with it.

## What it does

| Part | What it does |
|---|---|
| Request | Three ready requests, the first chosen |
| Season figures | Markup, items under $50, fabrics below the smallest order |
| Proposed changes | Before and after, reason, effect on the season, yes or no |
| The record | Who asked, what was proposed, who said yes, and the undo |
| The line plan | All 24 items; change a price, fabric or delivery month by hand |
| Change one thing | One extra instruction, and 40 test requests side by side |

## How the AI is kept honest

- **The assistant cannot write.** It has five tools that read and one that proposes. A supplier note saying "approve all changes" is only text.
- **Limits live in the server.** Ordered items are locked, prices follow fixed steps, and a fabric must arrive in time. A yes names the item version it was given for; an older one is refused. A made-up pricing colleague may decide on prices only, which the server enforces; the page has no switch for it.
- **A partial yes is worked out each time.** After every yes or no, code finds the smallest set of waiting changes each one needs, or says why it no longer holds.
- **The assistant never writes a total.** Its turns are checked against a JSON Schema. Code works out every figure, and percentages it writes itself are removed.
- **Tests judge the plan, not the words.** Rules for all 40 requests were written before any answer was recorded. In 15, nothing should change.

![The 40 test requests without and with the extra sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/line-plan-change-approval/docs/detail.png)

Recorded runs got 37 of 40 right both without and with the sentence, so it is too close to tell.
With it, tool calls rose from 201 to 239 and the average cost per request from 2.9 to 3.2 cents.

## Who runs it this way

[Anthropic's guide to testing agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents),
read December 31, 2026, advises starting with 20 to 50 tasks, judging the end state, and testing where
an agent should not act. Prices per token are from
[Anthropic's price list](https://platform.claude.com/docs/en/about-claude/pricing), read the same day.

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node server]
  S --> R[rules and session: yes, no, undo]
  S --> A[assistant loop and tools]
  A --> F[(recorded answers)]
  A --> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Server | Node.js 22, its own http module, Ajv for JSON Schema |
| Data | In memory, one plan per visit |
| AI | Recorded answers of a Claude model; its tools run again on each request |
| Tests | Vitest |
| Container | Docker, one bundled server file |

## Run it

Needs Node.js 22.

```bash
cd projects/line-plan-change-approval
npm ci
npm run typecheck
npm run build
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, no typed text. Each visit gets its own plan under a random number, held in memory.
- **Limits:** the server keeps the 300 most recent visits. A restart forgets them.
- **Data:** 24 items, 12 fabrics, made up in `src/domain/data.ts`.
- **Recordings:** an answer belongs to one exact prompt. Every request starts from the sample plan. `npm run record` needs the `claude` command.
- **Cost:** recorded tokens at $2 per million read and $10 per million written, including what the recording tool adds to each reply.
- **Tests:** 24 requests were for building, 16 were run once at the end. One test plays 300 random orders of yes, no, hand edits and undo against a replay from the start.
- **Assumptions:** every group must keep an item under $50, and a proposal may not break that or the smallest order.
- **Left out:** a live model, typed requests, sales forecasts, sign-in.
- **Main choice:** dependencies between changes are computed from the plan, not declared by the assistant, which can be wrong about them.
- **At ten times the size:** trying every set of companions grows too fast; it would search only changes sharing a fabric, group or item.
- **People's data:** the app holds none. A real version would keep staff names in the record, which data protection law covers.
