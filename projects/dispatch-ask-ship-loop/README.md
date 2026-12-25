# From a vague dispatch request to a measured change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dispatch-ask-ship-loop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A delivery dispatcher says jobs sit too long before a driver takes them, and little else.
This app lists what to ask, replays a sample day under a new assignment rule, and says
whether the target was met.

**Live demo: [dispatch-ask-ship-loop.demo.tanglement.ai](https://dispatch-ask-ship-loop.demo.tanglement.ai)**

The demo address currently forwards to this folder on GitHub, so run the app with the steps under Run it. The jobs, drivers, people and messages are invented.

![The walkthrough with the before and after table and the weekly note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispatch-ask-ship-loop/docs/main.webp)

## Try it

1. With the first sample loaded, press **Find the missing scope**. All five facts are missing and five questions appear.
2. Press **Fill in the answers from the stakeholder** to see sample answers.
3. Press **Run the comparison**. For flatbed jobs, p90 time to assign falls from 62 to 20 minutes, and the 10 minute target is not met.
4. Press **Review it** on the first patch. Three rules fire. Press **Reviewed version of the same consumer**, then **Review it** again, and none fire.
5. Press **Eval** at the top for precision and recall per class.

## Screens

| Screen | What it does |
|---|---|
| Walkthrough | The request, the missing facts, the replay with its weekly note, and the patch review |
| Eval | Scores for fact detection and review rules on small labelled sets |

## How the AI is kept honest

- **Code computes the numbers and the verdict.** The replay, the percentiles and "met" or "not met" come from TypeScript. Limit: the comparison is fixed to flatbed jobs and a 10 minute target, whatever request you type.
- **Rules decide the patch review.** A model comment is shown as advice beside them. Limit: the rules match text, so a lower-case `select` with no limit passes.
- **Patterns decide which facts are missing.** The facts are owner, metric, target, constraint and deadline. Limit: a passing "today" counts as a deadline, and a model's question is not checked against its fact.
- **The walkthrough runs without a model.** Questions come from templates and the note from code. Limit: there is then no model comment on the patch.

![Three review rules firing on the sample patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispatch-ask-ship-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> G[Scope patterns]
  S --> R[Replay over an in-process message bus]
  S --> V[Review rules]
  S -. optional .-> M[Model gateway] --> N[Number check on the note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 20, using `node:http` |
| Page | Plain HTML, CSS and JavaScript |
| Data | Sample jobs and drivers from a fixed seed, held in memory |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, not required |
| Tests | The `node:test` runner |

## Run it

Needs Node 20. From the repository root:

```bash
cd projects/dispatch-ask-ship-loop
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Replay:** 60 jobs and 9 drivers. One policy assigns waiting jobs every 12 minutes, the other tries again every minute, picking the nearest idle driver with matching equipment.
- **Why the target is missed:** 18 flatbed jobs share 2 flatbed drivers.
- **Message bus:** an in-process stand-in for a message queue. Each assignment is published twice and the copy is dropped by its key.
- **Review rules:** missing duplicate protection, unbounded query, query in a loop, empty catch and SQL joined from strings.
- **Eval:** 8 labelled messages and 6 labelled patches, too few to say how well it works on new text. `npm run eval` exits with an error if a class falls below 0.90.
- **Custom requests:** once you press **Find the missing scope** on your own text, the stakeholder answers are those of the first sample.
- **Not included:** a real queue, a database or real dispatch data.
