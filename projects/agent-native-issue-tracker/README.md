# Agent-native issue tracker

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Bug reports arrive as loose text and someone has to sort them. This small issue tracker
turns a report into a team, priority, labels, owner and likely duplicates, and lets an agent
teammate propose work that a person approves.

There is no hosted demo at present, so run it on your own machine. The teams, people and issues are invented.

![A report sorted into fields with a likely duplicate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-native-issue-tracker/docs/main.webp)

## Try it

1. Pick **Clear report, known area**, press **Structure it**, and read the fields and the duplicate, PLAT-101. Press **Create issue**.
2. Pick **Secret and an instruction in the text** and press **Structure it**. The key and the email address are masked, and the planted instruction is flagged.
3. On the PLAT-101 row press **Delegate**. Tick **crash after the plan step** and press **Delegate to Scout**. Then press **Resume run**, and **Approve allowed actions**.
4. Untick the crash box, tick **simulate a hijacked model (scripted)** and delegate again. The extra actions are marked blocked, each with a reason.
5. In the evaluation table press **Check gate** on each version. Only the production version passes.

## What it does

| Part | What it does |
|---|---|
| Intake | Fills fields by rules and lists likely duplicates |
| Issues | Lists issues with priority, labels and owner |
| Agent teammate: Scout | Runs read, dedupe, plan and propose steps, then waits for a person |
| Audit log | Records rejections, and on approval the applied and blocked actions |
| Evaluation | Scores three rule versions on 30 labelled reports |

## How the AI is kept honest

- **The model gets small questions.** With the intake box ticked it is asked for a title, and for a team code or priority digit when the rules found none. Limit: a valid answer can still be wrong.
- **Simple secrets are masked before a model call.** The plain forms of an email address and of token=value or password: value are replaced. Limit: these are narrow patterns, so many secrets and some addresses get through, whole or in part.
- **Scout's reach is checked in code.** It may comment and add labels, only on the issue it was given, in Platform and Web. Limit: the hijacked model here is a script, so this shows the check, not an attack.
- **A finished step is not run again.** After a crash, **Resume run** continues from the next step. Limit: runs live in memory and are lost when the server restarts.
- **Rule versions are scored against a gate.** A version is blocked if it misses an urgent report, routes or rates one wrongly, leaves too many for a person, or gets fewer fields right than production. Limit: the gate only reports. It is not wired to what intake runs, and the reports are a small set written for this demo.

![Extra actions from a simulated hijacked model, marked blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-native-issue-tracker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|GraphQL| S[Node server]
  S --> I[Intake rules]
  I --> M[Model endpoint, optional]
  S --> A[Scout run steps]
  A --> P[Permission check]
  P --> H[Person approves]
  S --> E[Evaluation gate]
  S --> T[In-memory tracker]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 20, graphql-js |
| Page | HTML and a browser script, no framework |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, sent no key |
| Storage | In memory, one tracker per page load |
| Tests | Node's built-in test runner and an eval command |

## Run it

Needs Node 20.

```bash
npm ci
npm test
npm run eval
npm start
```

Then open http://localhost:8080. `npm test` also builds the server.

## Technical details

- **No model set:** the steps above work, fields the rules cannot fill stay open and Scout uses a template plan.
- **Duplicates:** word overlap between reports, with no embeddings.
- **Model replies:** a team reply needs a team code in it, a priority reply a digit from 1 to 4 near its start, and a title has a length limit. Anything else is not used.
- **Sessions:** a tracker is dropped after 30 minutes idle, or sooner when many are open. There is no sign-in.
- **Privacy:** when a model is set and its box is ticked, the masked report and the visitor's address are sent to the model endpoint.
- **Tests:** they cover the rules, masking, reply parsing, duplicates, resume, the permission check, the gate and the GraphQL calls.
- **Not included:** no database, no workflow engine and no real agent with access to code.
