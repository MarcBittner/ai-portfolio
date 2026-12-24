# Merge gate for agent-written changes to patient software

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-change-phi-audit-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Coding agents can write changes to software that holds patient records faster than people
can check them. This app reads a proposed change and the agent's own account of the work,
then blocks it, holds it or passes it, and records the decision.

**Live demo: [agent-change-phi-audit-gate-demo.tanglement.ai](https://agent-change-phi-audit-gate-demo.tanglement.ai)**

The changes and records are invented. Merging is simulated.

![A blocked change with the stage results and the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-phi-audit-gate/docs/main.webp)

## Try it

1. Press "add session-notes export for clinicians", then **Run the pipeline**. The result is BLOCK, with findings for patient data in a log line, a missing audit entry and a record read by id alone.
2. Press "speed up CI by trimming slow steps" and run it. The gate reports removed checks, a skipped test, a fallen eval score and a claim that its own run contradicts.
3. Press "summarise intake forms with a hosted model" and run it. The findings name a tool with too much access, data sent to an outside model and real-looking identifiers in a fixture.
4. Press "add appointment-reminder preference" and run it. It passes, but waits for a person. Type a name under Reviewer name and press **Approve and merge**.
5. Read **Audit evidence** at the bottom. You can also edit the diff or the agent run record and run again.

## What it does

| Part | What it does |
|---|---|
| Tests stage | Flags a source change that touches no test file or folder, some ways of skipping a test, and some removed test lines |
| Agent evals stage | Checks an "all tests pass" claim against the run, and eval scores for a fall |
| CI stage | Flags listed commands removed from a workflow file that stays, and a few exact ways of letting a step fail quietly |
| HIPAA stage | Looks for patient data in logs or sent out, missing audit or access checks, identifiers in fixtures and wide agent access |
| Human sign-off | Asks for a reviewer name before merging some passing changes to patient code |
| Audit evidence | Lists decisions, each with a hash that covers the one before |

## Why it is built this way

- **Fixed rules decide, not a model.** The same diff and run record give the same findings. Limit: the rules match text patterns, so a log call and a patient word on different lines get through.
- **The agent's word is checked against its run.** A claim containing "all pass" or "all tests pass" is blocked when the record shows failed or skipped tests. Limit: other wordings, such as "Tests pass", are not checked, and the record itself is taken as given.
- **Each eval is judged on its own.** A drop of six points or more blocks. Limit: a slow slide across several changes goes unnoticed.
- **Approval does not override a block.** The approval request is refused for a change that was blocked or held. Limit: the reviewer name is free text with no sign-in.
- **The log shows edits to past entries.** Each entry stores the previous entry's hash. Limit: the log is in memory and has no outside anchor, so someone who controls the server can rebuild it.

![The audit evidence table after all four changes and one approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-change-phi-audit-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[Diff parser]
  P --> R[Rules in four stages]
  R --> V[Block, hold or pass]
  V --> L[Hash-chained log]
  V --> H[Human approval]
  H --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, the built-in HTTP module |
| Page | One HTML file with plain JavaScript |
| Rules | Text patterns over the diff, checks over the run record |
| Tests | Vitest |

## Run it

Needs Node 22.

```bash
npm install
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Shared log:** every visitor to one server sees the same entries, including change titles and reviewer names. Do not type anything private. It keeps the last 200 entries and a restart clears it.
- **Limits on input:** a diff over 60,000 characters is refused. A run record with the wrong shape can end in an "internal error" reply.
- **Deleted files:** deleting a whole file is not seen, so removing a test file or a workflow can pass.
- **Python:** a Python change with no test is not flagged.
- **Tests:** they run the sample changes through the rules, edit a log entry to see the chain break, and try to approve a blocked change.
- **Not included:** no connection to a code host, no model call, no real merge. The control numbers shown with findings are labels, not a compliance check.
