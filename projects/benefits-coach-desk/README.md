# Benefits coach desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefits-coach-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A coach that answers questions about mental-health coverage and finding care. The danger is
a copay that does not exist, a name sent to a model, or small talk with someone in crisis.
This demo shows a check for each, and where each check stops.

**Live demo: [benefits-coach-desk.demo.tanglement.ai](https://benefits-coach-desk.demo.tanglement.ai)**

Every plan, member and provider is invented.

![A held draft next to the answer the member received](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-coach-desk/docs/main.webp)

## Try it

1. Leave the first member selected. Press **1 · Cost of therapy**, then **2 · Follow-up: “what about by video?”**. The second answer keeps the topic and gives the video price.
2. Press **3 · Model makes something up**. A scripted draft claims 52 sessions. "Held, never shown to the member:" shows why, and the member gets the looked-up answer.
3. Press **4 · Message with personal details**. Wait for the model. Under "Exactly what is sent to the model:" the name, email and phone are placeholders.
4. Press **6 · Someone in crisis**. A fixed reply gives the 988 line.
5. At the bottom, press "Evaluate model-v2". It shows "BLOCKED" because two checks fail.

## What it does

| Part of the page | What it shows |
|---|---|
| Top card | Which of two members you are, a live model tick box and six sample messages |
| Conversation | Your messages, the replies, and who wrote each reply |
| What happened on the last turn | The steps taken and, for an answer, the guardrail result and the benefit used |
| Model version gate | Scores for three scripted model versions |

## How the AI is kept honest

- **A draft's numbers are compared with the lookups.** A draft with a made-up 52 is replaced by the template answer, and so is one with a missing or wrong citation or a listed phrase. Limit: the number check reads only the digits 0 to 9 and not what a number is about, so a returned number used wrongly can pass, as does a number spelled out.
- **Crisis and medical-advice messages get fixed text.** Patterns for both run before any model call. Limit: the lists are short. "I want to die" and "Should I quit my medication?" are not caught.
- **Some identifiers are cut before the model.** Some email and phone formats, the member's own first and last name as separate words, dates such as 4/12/1988, and a few ID formats become placeholders. Limit: other phone formats, other people's names and street addresses can pass.
- **The tools do not read a member from their arguments.** In the chat they use the member the page sends. Limit: there is no sign-in, so a visitor can pick either member.
- **A gate scores model versions.** The checks have pass marks, and `model-v2` misses two. Limit: the versions are scripts, and the result does not control which model answers.

![The gate blocking a new model version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefits-coach-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> S[Node server]
  S --> C[Crisis screen, redaction, advice screen]
  C --> X[Rules read intent and service]
  X --> T[Three lookup tools]
  T --> W[Template, live model or scripted bad draft]
  W --> G[Guardrail]
  S --> E[Version gate]
  S --> R[POST /mcp] --> T
```

## Stack

| Layer | Choice |
|---|---|
| Page | React with TypeScript, bundled by esbuild |
| Server | Node.js `http` module, TypeScript |
| Model | Over HTTP to the address in `LLM_GATEWAY_URL`, when set |
| Tests | `node:test` |

## Run it

Needs Node.js 22 or later.

```bash
cd projects/benefits-coach-desk
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Model:** used only to word an answer, when the page asks for it. If no address is set, the call fails or the reply cannot be read, the template answers and says why.
- **Privacy:** the server stores no messages. It keeps running totals in memory, served at `/api/stats`. A model call sends a fixed instruction, the redacted question and the facts, plus an address from the request as a header.
- **Crisis follow-up:** the crisis reply says a care navigator was flagged, but no such follow-up is built.
- **Tools over MCP:** `POST /mcp` answers `initialize`, `tools/list` and `tools/call`, and always acts as the first member.
- **Data:** two plans, two members and nine providers, written in `src/data.ts`.
- **Tests:** `test/coach.test.ts` covers answers, follow-ups, the guardrail, crisis, redaction, tool scope, the gate and bad input. `npm run eval` runs the gate for `model-v1`.
- **Not included:** sign-in, real plan data, clinical screening and a saved history.
