# pharmacy-agent-runtime

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pharmacy-agent-runtime-demo.tanglement.dev

![A diversion review waiting for approval, with each tool call listed](docs/screenshot.png)

A hospital pharmacy has several jobs an AI assistant could help with: spotting missing controlled-substance doses, reacting to a drug shortage, catching overcharges. Building a separate assistant for each one repeats the same safety work every time. This demo runs all three on one shared engine, so permissions, approval and the record of what happened are built once. All data is invented.

## Try it

1. With **Northfield Medical Center** selected, press **Run diversion review**. You see a summary, then each tool call, who chose it and what it returned.
2. Press **Approve: open a case for a pharmacist to review**. The case is filed and your approval appears as the last row.
3. Press **Send a bad model reply**. The model asks to file a price dispute from the diversion agent. The table shows the refusal and the run carries on.
4. Choose **Lakeside Community Hospital** under **Hospital** and press **Run contract price check**. That hospital has not enabled it, so nothing is read.
5. Press **Run release checks** at the bottom. Every agent runs at every hospital against three kinds of model behaviour: 18 of 18 passed.

## Why it is built this way

- An agent is only a declaration: a goal, the tools it may read, the one action it may propose and a summary. A new workflow adds no new engine code.
- The model proposes the next tool and the runtime decides. One function checks hospital access, the agent's tool list, order and approval, so every agent gets the same rules.
- Anything that changes a record waits for a person.
- The summary is built by code from tool results. A wrong model answer can change the order of steps, never a number.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), React 18 and TypeScript built with Vite, one Docker image.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it does not answer, the agent's own step order is used and the screen says so.
- Tests: pytest covers the runtime rules, the 18 release checks and the API; Vitest covers the trace text. Both run in CI.
- Not included: sign-in, real pharmacy data feeds, a database. Runs are held in memory and lost on restart.

```sh
docker build -t pharmacy-agent-runtime . && docker run -p 8080:8080 pharmacy-agent-runtime
```
