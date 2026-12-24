# Agent Integration Recipes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-integration-recipes-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![MCP](https://img.shields.io/badge/MCP-SDK-444444)](https://modelcontextprotocol.io/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

People who build AI agents want them to use a customer's business apps. The hard part is not the
first call. It is the expired login, the rate limit and the customer who removes access. This app
lets you run three use cases, cause those faults on purpose, and copy the code.

**Live demo: [agent-integration-recipes-demo.tanglement.dev](https://agent-integration-recipes-demo.tanglement.dev)**

All apps, accounts and tickets are invented.

![A run that meets an expired login and a rate limit and still finishes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-integration-recipes/docs/main.webp)

## Try it

1. Type "Brief me on the support ticket before I reply" and press **Find a recipe**. The page names the match and says whether a model or keywords found it.
2. Under **Break something first**, set **App** to the CRM, tick **Expire the access token** and **Hit the rate limit**, and press **Run agent**. The trace shows a 401, a new token pair, a 429 with a wait of 250 ms, and then success.
3. Untick both, tick **User removes access** and run again. The agent stops and asks for a new connection. The count under **Access removed** goes up by one.
4. Press **Write it up** for a short post made from your last run, or **Copy code** for a script.
5. Ask for "order me lunch". There is no recipe for it, and the request is kept for the product notes.

## What it does

| Part of the page | What it does |
|---|---|
| Pick a use case | Finds one of three recipes from plain words |
| Run the agent | Runs it over MCP and shows each call, wait and retry |
| Build and share it | The code as a script, and a post about the last run |
| What builders run into | Counts of runs, copies and faults for each recipe |
| Notes for product and engineering | Four notes: three from those counts, one from requests that matched no recipe |

## How the AI is kept honest

- **A model may choose a recipe, not write the steps.** The steps are fixed code, and an unknown answer falls back to keywords. Limit: the reply is searched for a recipe id. "NONE of bugs-to-chat" was read as that recipe.
- **An expired token is refreshed once.** The old refresh token is traded for a new pair and the call goes on. Limit: a second 401 in the same call ends it with an error.
- **Removed access stops the agent.** It asks the user to connect again and does not retry. Limit: pressing **Run agent** again connects the sample app by itself. A real app would need the user.
- **The agent does not see a token.** Tokens stay on the server, behind the MCP tools. Limit: the workspace id in the address is the only key. Whoever has the copied code can call the tools in that sample workspace.

![A run that stops because the user removed access](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-integration-recipes/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> P[Recipe picker]
  P -.->|if configured| L[Model endpoint]
  S --> A[Agent client]
  A -->|MCP| M[MCP server]
  X[Copied script] -->|MCP| M
  M --> C[Refresh, wait, stop]
  C --> W[(Simulated business apps)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, `node:http` |
| Agent tools | `@modelcontextprotocol/sdk`, with inputs checked by `zod` |
| Page | HTML and one TypeScript file |
| Data | In memory, one workspace per browser |
| Model | An optional one, at the address in `LLM_GATEWAY_URL` |
| Tests | The test runner built into Node |

## Run it

Needs Node 22.

```bash
cd projects/agent-integration-recipes
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** each browser has its own workspace, and the server keeps up to 300. With a model configured, your request and the workspace id go to it.
- **Copied code:** it needs `npm install @modelcontextprotocol/sdk`, and calls the sample workspace at the address the page was loaded from.
- **Limits:** a call gives up after 4 tries. The apps, their tokens and their faults are simulated in `src/providers.ts`.
- **Counts:** the table starts from invented history. Your own runs are added to it.
- **Label:** when a model's answer is neither a recipe nor "none", the page still says "no model answered".
- **Tests:** 10 tests cover refresh, waiting, removed access, the three recipes over MCP, the notes, and the copied script run as a separate program.
- **Not included:** real sign-in with real apps, stored tokens, and an agent that plans its own steps.
