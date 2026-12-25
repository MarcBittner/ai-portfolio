# Assistant release studio

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://assistant-release-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A shop owner wants an assistant to answer shoppers but cannot tell whether it is safe to
turn on. This prototype lets people who are not engineers set it up, try it, see why it
said something, fix what fails and release it.

**Live demo: [assistant-release-studio-demo.tanglement.dev](https://assistant-release-studio-demo.tanglement.dev)**

The store, products and shopper messages are invented.

![A shopper question, the guessed reply and two failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-release-studio/docs/main.webp)

## Try it

1. Press **2. Test**. Under **Shopper says**, "Can I send it back if it doesn't fit?" is picked. The assistant guesses, and **Why it said this** shows low confidence and two failed checks.
2. Press "Connect the returns source", then **Show sources with answers**. The reply now gives the store's policy.
3. Press **3. Trust**. Press **Hand refunds to a person**, then **Block unapproved discounts**. The page shows 6 of 6 tests passing.
4. Press **4. Ship**, then **Ship to 10% of shoppers**. The release is simulated and nothing leaves the page.

## What it does

| Part | What it does |
|---|---|
| Configure | Set the name, tone, channels, knowledge sources and rules |
| Test | Ask one of the sample shopper questions and see why it answered that way |
| Trust | Run the sample questions as tests, apply fixes and review replies you flagged, as the rules wrote them |
| Ship | Send a simulated release |

## How the AI is kept honest

- **Rules write the reply.** The answers and checks come from `src/engine.ts`; a model is called only when you press **Reword with model**. Limit: an accepted rewording replaces the reply in the preview, and it can change the meaning.
- **A failing question offers a fix.** The button names one setting, and the Test screen says why it matters. Limit: a question with two failed checks offers one fix at a time.
- **Release waits for the tests and a channel.** The button is off while the latest score shows a failing test or no channel. Limit: the gate is in the page, and a quick click before a new score arrives gets through.

![The release screen with all tests passing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-release-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Express server]
  A --> E[Rules, checks and release gate]
  A -->|Reword with model| M[Optional model gateway]
  M --> G[Rewrite check]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript and React, bundled with esbuild |
| Server | TypeScript on Express |
| Model | Over HTTP to the address in `LLM_GATEWAY_URL`, when set |
| Tests | `node:test` run through tsx |

## Run it

Needs Node.js 20 or later.

```bash
cd projects/assistant-release-studio
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Model:** the server posts the checked reply and the chosen tone to `/v1/chat/completions`, with no model name. It also passes on an address taken from the request. With no gateway set, the rewrite call returns the checked reply with a note that the model is unavailable. Limit: a reply to the rewrite that arrives after you change the question is shown under the new question.
- **Privacy:** the server does not keep your settings. Your flags stay in the open page, and both are lost on reload.
- **Data:** one product text, two policy texts and six shopper questions, all written in the code.
- **Tests:** `tests/core.test.ts` covers the release gate, the fixes, rejected rewrites and the rewrite API.
- **Not included:** a real assistant or store connection, free-typed shopper questions, sign-in and saved settings.
