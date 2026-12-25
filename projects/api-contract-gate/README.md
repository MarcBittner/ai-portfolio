# API contract gate

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A team that changes a shared API can break the apps of other teams without knowing it.
This app shows which changes break callers, whose code stops compiling, and proposes a
way to ship the change anyway.

There is no hosted demo at the moment; run it locally as below. The API, the teams and their code are invented.

![A proposed API change marked blocked, with the changes and the code that stops compiling](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-contract-gate/docs/main.webp)

## Try it

1. Open the page. **Rename a field, require another** is loaded and checked. You see "BLOCKED", a list of contract changes, and the lines in two teams' code that no longer compile.
2. Press **Ask the model for a repair plan**. A table lists each repair and who chose it. Press **Load the repaired spec into the editor**, and the verdict turns to "PASS".
3. Press **Rename a field, require another** again, then **Draft the migration notice**. You get a message to the affected teams.
4. Under **Generated from the spec**, press **TypeScript client**, **Gateway route table** and **MCP tools for agents**.
5. Press **Remove an endpoint, tighten a scope**. One of its changes compiles cleanly and is still marked breaking.

## What it does

| Part | What it does |
|---|---|
| Run the gate | Compares your edited spec with the base one and type-checks the calling code |
| Ask the model for a repair plan | Writes repairs into the spec you last ran, then runs the gate on the result |
| Draft the migration notice | A short notice built from up to five of the breaking changes |
| Generated from the spec | A typed client, a gateway route table and tool definitions for AI agents |
| The teams that call this API | The three sample callers, with their source |
| How well does the gate do | Labelled edits, run when the server starts |

## How the AI is kept honest

- **Code gives the verdict.** A contract diff, a lint of the spec and the TypeScript compiler decide "PASS" or "BLOCKED"; the model is not asked. Limit: the diff reads only part of OpenAPI. A change inside a oneOf block, or a narrower enum on a query parameter, can pass.
- **The model picks from a short list.** For repairs, it is asked only where something was removed: restore it, or restore it as deprecated. Limit: one run handles the first 12 breaking changes, and a restored parameter gets no deprecation mark.
- **Compiling is not enough.** A changed `x-scope` compiles cleanly, so the diff blocks it on its own. Limit: the compiler checks the three sample callers in `src/consumers.ts`, not real repositories.

![The repair table and the second run of the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-contract-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Node server]
  S --> D[Contract diff and lint]
  S --> G[Generated TypeScript client]
  G --> C[TypeScript compiler on sample callers]
  S -->|repair and notice| M[Optional model gateway]
  M --> K[Code checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node.js with `node:http`, no web framework |
| Page | A single HTML file with inline script |
| Gate | A diff written here plus the TypeScript compiler API; `yaml` reads specs |
| Model | Optional, over HTTP to the address in `LLM_GATEWAY_URL` |
| Tests | `node:test` |

## Run it

Needs Node.js 22.

```bash
cd projects/api-contract-gate
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a model name in the request. When it is unset, rules choose the repairs and the notice is a template.
- **Repair failures:** a repair can end in an error instead of a result, for example after an endpoint was moved to a new path.
- **Removal date:** the repair and the template use the first day of the month that follows the date 90 days from today.
- **Input limits:** a spec over 64,000 characters or with more than 60 get, post, put, patch or delete operations is rejected.
- **Privacy:** a pasted spec is parsed and type-checked, not run. With a model set, change descriptions are sent to that server, along with the caller's address.
- **Data:** one base spec and three sample changes in `samples/`. The evaluation set was written next to the rules, so it does not measure accuracy.
- **Command line:** `src/cli.ts` compares two spec files and exits 0 on pass, 1 on block and 2 on bad input.
- **Tests:** `tests/gate.test.ts` runs the samples, the repairs and the notice checks.
- **Not included:** sign-in, reading real repositories, and request or response bodies other than JSON.
