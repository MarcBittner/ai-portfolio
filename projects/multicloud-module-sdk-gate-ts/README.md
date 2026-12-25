# Shared cloud module gate: checking changes before other teams get them

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Vitest](https://img.shields.io/badge/Vitest-6E9F18?logo=vitest&logoColor=white)](https://vitest.dev/)

A platform team writes one building block for cloud storage, and many other teams use it on two
clouds. One careless change can break all of them. This app checks each proposed change, says how
big a release it is, and drafts a fix when a check fails.

The module and the change requests are invented. Nothing touches a real cloud.

![The six open change requests with their declared release size](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-module-sdk-gate-ts/docs/main.webp)

## Try it

1. Start it as in Run it and open the page. Six merge requests are listed, three by an agent and three by people.
2. Press **Run pipeline** on "Rename store_name to name". The contract job fails: it was declared a minor release but needs a major one. The release job is skipped.
3. Press **Apply fix and re-run pipeline**. The pipeline is ready and the release job waits for a person.
4. Press **Run pipeline** on "Customer-managed key input". The policy gate fails because the Azure side is missing. Apply the fix to see it pass.
5. Press **Ask the agent**. You see the tools it called and a merge request note that says who wrote it.

## What it does

| Part | What it does |
|---|---|
| Open merge requests | Six sample changes to the module |
| Drafted fix | Lists the edits and runs the pipeline again |
| Generated code | Terraform for AWS and Azure, a typed SDK and the composition |
| Agent over MCP | Calls the platform's tools and writes the note |
| The pipeline file | Shows the matching GitLab CI file |

## Why it is built this way

- **The smallest allowed release size comes from comparing the two interfaces.** A removed input, a changed type or default, or a new required input with no default is major; a new optional input is minor. The next tag uses the declared size. Limit: it compares the typed description, not how the Terraform behaves.
- **A failed job skips the jobs after it.** Jobs run as validate, policy gate, contract check, then a manual release. Limit: the pipeline view shows only the first failing job's findings.
- **One typed description writes both clouds.** The policy gate fails a change whose input has no mapping for one cloud. Limit: the Terraform is a sketch and was not tried against a provider.
- **Code decides and the model writes.** Fixes are drafted by code and judged by running the pipeline again. A model only words the note. Limit: the check on its note is narrow, as described below.

![A failed pipeline and its drafted fix for the renamed input](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multicloud-module-sdk-gate-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One HTML page] --> S[Node server]
  C[Coding assistant] -->|/mcp| S
  S --> T[Seven tools]
  T --> G[Generator]
  T --> R[Rules and pipeline]
  S --> A[Agent] --> T
  A -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript 5, Node 22, the built-in `http` module |
| Screen | One HTML page with plain script |
| Agent protocol | MCP over HTTP JSON-RPC, written by hand |
| Tests | Vitest |

## Run it

The project declares Node 22.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

To list the tools, send the JSON-RPC method `tools/list` to `/mcp`.

## Technical details

- **Policy rules:** public access off by default, encryption on by default, a tags input, and a mapping on both clouds.
- **Model:** off unless `LLM_GATEWAY_URL` is set. Its note is replaced by a code-written one if it is under 20 characters, lacks the release size word, or says "safe to merge", "approved", "all checks pass" or "ready to merge" while the pipeline is not ready. Once the drafted fix passes, those phrases are allowed. Other wording is not checked.
- **State:** the sample changes are fixed in the code. There is no database.
- **Access:** there is no sign-in, including on `/mcp`.
- **Tests:** they cover the public access and cloud mapping rules, the version logic, the pipeline, the MCP calls and the note check.
- **Not included:** a real GitLab runner, `terraform validate`, or a release.
