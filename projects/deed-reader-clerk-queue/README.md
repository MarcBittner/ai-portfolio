# Deed Reader with a Clerk Queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deed-reader-clerk-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When a property is sold, a tax office has to put the new owner on its list, usually by retyping the deed.
A mistake sends the tax bill to the wrong person.
This app reads the deed, says how sure it is about each detail, and asks a clerk about the unclear ones.

**Live demo: [deed-reader-clerk-queue.demo.tanglement.ai](https://deed-reader-clerk-queue.demo.tanglement.ai)**

The sample names, parcels and deeds are invented.

![A deed with a smudged parcel number, the values that were read, and a suggested correction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deed-reader-clerk-queue/docs/main.webp)

## Try it

1. Visitors share one queue, so press **Start over** if it is shown. Keep the sample "A clean warranty deed" and press **Read the deed**. Each field passes. Press **Approve and update the tax roll** and the new owners appear in **Tax roll (sample county)**.
2. Pick **2. A smudged scan** and read it. The parcel number has letters in it. Press "Use 14-032-019", then approve.
3. Pick **3. The seller is not the owner on record** and read it. The reason beside the seller names the owner on the list. Press **Return to filer**.
4. Pick **4. Only half the property changes hands** and read it. Tick **I checked this** beside the price and approve. The old owner stays on the list next to the new one.
5. Press **Read with AI too** on a deed to add a model as a second reader. If no model answers, the page says so and uses its rules alone.

## What it does

| Part | What it does |
|---|---|
| The deed | Holds a sample or your own made-up text, up to 4,000 characters |
| What was read | Shows each value with its confidence and the reason |
| Clerk queue | Lists the last 30 deeds read: ready, needs a clerk, approved or returned |
| Tax roll | Shows the owner on record for five parcels |

## How the AI is kept honest

The model is optional. Fixed rules read the deed first, and the model gives a second reading that code compares with theirs.

- **The model cannot change the tax roll.** It returns six values, and only a person's approval writes a new owner. The model can still raise or lower a confidence score, which decides what the clerk is asked to check.
- **Model values are looked for in the deed.** Code compares words, split at anything but plain letters and digits, and drops a value it cannot find. Part of a number can pass, and so can real text in the wrong field: a document number offered as the price was kept, at 70% confidence.
- **Disagreement goes to a clerk.** If both values are in the deed and differ in plain letters or digits, confidence falls below the 85% line. Accented letters are read as gaps, so some differences are missed.
- **Unclear fields block approval.** The clerk must correct or tick each one. A tick cannot supply a missing parcel number or new owner. A typed parcel number that is on the roll is accepted, and the seller is not compared again.
- **A partial sale keeps the current owner.** This needs the word "undivided" before "interest", with at most 60 characters and no full stop, even in a number, between them. A deed that said only "a one-half interest" was marked ready.

![A half share after approval, with both owners on the tax roll](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deed-reader-clerk-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[Fastify API]
  A --> R[Rules reader]
  A -.->|optional| M[Model gateway]
  R --> C[Checks: compare, tax roll, confidence]
  M -.-> C
  C --> Q[(Queue in memory)]
  Q --> K[Clerk approves or returns]
  K -->|approve| T[(Tax roll in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Fastify |
| Screen | React 18, bundled with esbuild |
| Model | A gateway that takes no key and no model name, optional |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the rules read alone.

## Technical details

- **Rules:** `src/rules.ts` finds the values with text patterns written for deeds like the samples. Other wording can leave fields empty, and the clerk fills them in.
- **Checks:** `src/check.ts` holds the 85% line, the owner check, the parcel repair and the warnings for trustees and token prices.
- **Model failures:** an error, a wait of more than 60 seconds or a reply with no readable JSON object falls back to the rules.
- **Privacy:** with a gateway set, pressing **Read with AI too** sends the deed text and the visitor's network address to the model gateway. Paste only made-up deeds.
- **API:** its page is at `/docs`.
- **Limits:** visitors share one queue and one tax roll. The queue keeps the last 30 deeds, and all of it resets on restart.
- **Tests:** they cover the five samples, invented and conflicting model values, the approval rules, the shared owner and a missing model.
- **Not included:** reading scanned images, sign-in, a database and a link to a real tax system.
