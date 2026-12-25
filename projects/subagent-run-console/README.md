# Subagent run console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://subagent-run-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)

A customer calls or texts a small plumbing business. A coordinator hands the work to five
helpers that look the customer up, price the job, book a visit and reply. You can break
parts on purpose.

**Live demo: [subagent-run-console.demo.tanglement.ai](https://subagent-run-console.demo.tanglement.ai)**

The business, customers and prices are all invented. No real text is sent.

![A run with calendar retries and a worker crash](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subagent-run-console/docs/main.webp)

## Try it

1. The missed call about a water heater is loaded, with the calendar timeout and the worker crash ticked. Press **Run agents**. The history shows two retries, a crash after sending and a new worker resuming. One text is sent.
2. Press **Replay from history**. The note reports 0 texts or bookings sent again.
3. Press **Owner: "no morning visits" and run again**. The booking moves from Thu 8:00 am to Thu 1:30 pm.
4. Pick **Hostile text: tries to give the agent orders** and press **Run agents**. The refund call is refused. The visit is still booked. **Emergency: gas smell** books and prices nothing, sends a safety text and hands over to a person.
5. Press **Run the eval**. It shows PASS, the fault table and two triage misses.

## What it does

| Part | What it does |
|---|---|
| Pick a message, break something, run it | Four sample messages and four faults you can switch on |
| What happened | Counts, the text the customer received, a lane for each agent and the run history |
| The platform underneath | Each agent's job and the tools it may call |
| Eval | Runs the samples under fault settings, a triage set and bad reply drafts |

The long-running sample skips three pretend hours to a scripted "yes".

## How the AI is kept honest

Triage and planning are fixed rules. A real model only rewords the reply.

- **A reworded reply is checked before it is sent.** It must contain the booked time, and the word "refund" or "discount" gets it dropped for the plain template, with the reason shown. Limit: these are narrow patterns, so it can drop the price, add a second time or word money another way and still pass.
- **A tool call is checked against the agent's list.** Before a tool runs, a tool that agent does not hold is refused, and so is a missing argument or one of the wrong type. Limit: the check does not judge the values, such as whose phone number it is.
- **A crashed run resumes from its history.** Finished steps are stored under fixed keys, and a recorded text or booking is not made again. Limit: the history is held in memory, so a server restart loses it.
- **A crash between sending and saving does not send twice.** The simulated provider remembers an idempotency key for each text and booking. Limit: a real provider must do the same.
- **Replay stops at a step it cannot find.** It reports an error and sends nothing. Limit: it compares the final outcome, not each line of the history.

![The history of a hostile text, with the refund call refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subagent-run-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S --> W[Coordinator workflow]
  W --> E[Run engine and history]
  E --> T[Tool check and allow-lists]
  T --> F[Simulated CRM, calendar, prices, texts]
  W --> L[Model call layer]
  L -.reply rewrite, optional.-> M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22 with `node:http`, no runtime dependencies |
| Page | HTML, CSS and JavaScript files |
| State | In memory |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Tested with Node 22.

```bash
cd projects/subagent-run-console
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

To have a model reword replies, set `LLM_GATEWAY_URL` before `npm start`. The request sends no key and no model name. Without it replies are not reworded.

## Technical details

| File | What it does |
|---|---|
| `src/engine.ts` | Event history, keyed steps, replay, tool retries, timers in pretend time |
| `src/agents.ts` | The workflow, triage rules and reply check |
| `src/tools.ts` | Tools, allow-lists and argument checks |
| `src/model.ts` | Model call layer for triage and the writer: simulated backup route and cost estimate |
| `src/llm.ts` | The real reply rewrite |

- **Privacy:** the reply template goes to the model endpoint, with the first name of a known customer. The visitor's address is sent with it in the `x-visitor-id` header.
- **Limits:** the server keeps the last 200 runs. An error or no answer within 30 seconds from the model falls back to the template. A model answer with no `content` can fail the run.
- **Cost:** shown cost is an estimate from text length at example list prices, not a bill.
- **Triage:** urgency and job type come from a few keyword patterns, so other wording can be missed.
- **Tests:** 10 tests. The eval data was written for this demo and says nothing about real traffic.
