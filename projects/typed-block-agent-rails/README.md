# Rails that let a coding agent change a product safely

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://typed-block-agent-rails-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An online community product is built from blocks such as courses, events and payments. A team
wants AI coding agents to change those blocks without breaking the product. This app ranks the
next features and refuses bad changes with a reason an agent can act on.

**Live demo: [typed-block-agent-rails-demo.tanglement.dev](https://typed-block-agent-rails-demo.tanglement.dev)**

The community, the requests and the agents are all invented.

![An agent refused twice and accepted on the third round](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/typed-block-agent-rails/docs/main.webp)

## Try it

1. Press **Rank requests**. Four requests are listed by score, with the ones that fit the budget marked this cycle.
2. Set **Effort budget** to 8 and press **Rank requests** again. The bundle price request moves to later.
3. With "Add a paid workshop event" chosen, press **Run the agent**. Two rounds are refused (an invented field, then a past date) and the third is merged.
4. Press **Check the change** with the prefilled text. Removing the payment block is refused because a paid course needs one.
5. Press **Call tools/list and propose_change** to see the checks offered as tools an agent can call.

## What it does

| Part | What it does |
|---|---|
| Scope the next feature | Scores four requests as value times confidence divided by effort |
| Hand a task to an agent | Replays a scripted agent until a change passes or its tries run out |
| Try your own change | Checks a list of add, update and remove steps that you type |
| The same rails over MCP | Lists the blocks, reads the space and checks a proposed change |

## Why it is built this way

- **Each block type lists its fields in one place.** A change that leaves a block with a text where a number belongs, or with an invented field such as `price` on an event, is refused with a path and a code. Limit: field names that every object has, such as constructor, and impossible dates such as 31 February get through.
- **A scripted task sets how far a change may reach.** Each task names the block types and the number of steps it allows, and changing an existing block of another type is refused. Limit: your own changes and the MCP tool may touch all block types unless the caller narrows them.
- **Rules across blocks are checked on the result.** A paid course needs a payment block, and an event date may not be before the demo's fixed date of 2026-12-01. Limit: only the rules written in `rails.ts` are checked.
- **A change is tried on a copy.** A refused change leaves the space as it was. Accepted changes are not saved either: each check starts again from the same starting space.

![A refused change with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/typed-block-agent-rails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Node server]
  A[Agent over MCP] --> S
  S --> R[Shape] --> C[Task scope] --> F[Block fields] --> I[Cross-block rules]
  S --> Q[Request ranking]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js, its built-in web server |
| Page | One HTML file with its script inside |
| Agent interface | JSON-RPC tools at `/mcp` |
| Tests | Node's test runner |

## Run it

Needs Node 22.

```bash
cd projects/typed-block-agent-rails
npm install
npm test
npm start   # http://localhost:8080
```

## Technical details

- **No model is called.** The agents are fixed scripts, so every run gives the same result.
- **Order of checks:** shape of the steps, then task scope, then block fields, then cross-block rules. The first stage with a problem stops the check.
- **Limits:** a space holds at most 12 blocks, your own change may have at most 5 steps, and the routes that read a request body turn away one over 100,000 characters.
- **Privacy:** there is no sign-in and nothing you type is stored.
- **Code:** `src/check.ts` holds the field checks, `blocks.ts` the block types, `rails.ts` the stages, `tasks.ts` the agents, `scope.ts` the ranking and `mcp.ts` the tools.
- **Tests:** they cover several of the refusals, the untouched space, the scripted tasks, the MCP tools and the ranking.
- **Not included:** a real model, saved spaces and accounts.
