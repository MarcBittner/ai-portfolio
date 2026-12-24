# Headless Content Unstuck Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://headless-content-unstuck-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A developer's page is broken, and the content system says nothing useful. This desk holds six
such questions. You see the broken page, change one setting at a time until it works, and get a
reply with a code sample that matches the fix.

**Live demo: [headless-content-unstuck-desk-demo.tanglement.dev](https://headless-content-unstuck-desk-demo.tanglement.dev)**

The developers, the coffee shop site and the content API are invented.

![A question about a missing page, with the developer settings and the broken result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-content-unstuck-desk/docs/main.webp)

## Try it

1. Open the first question, **New page is a 404 on my preview site**. The page shows a 404 and **Still broken**.
2. Set **version** to `draft` and press **Run their page**. Now it is a 401, because a public token cannot read drafts. Set **Access token** to `preview` and run it again. The menu appears, marked **Fixed**.
3. Press **Draft reply with AI**. The reply shows who wrote it and what was checked. If no model answers, you get a written template.
4. Open **The testimonial block just disappears**. Set **Component map key** to `testimonial` and run it.
5. Open **Post authors are still IDs after resolving**. Set **Author lookup** to `second request (by_uuids)` and run it. The names appear, and **What to write or report next** gains a product gap.

## What it does

| Part | What it does |
|---|---|
| Questions | Six questions, each with what counts as solved |
| Their setup | The token, request settings and code choices of that developer |
| What their visitors see | The page built from the API response, with the requests sent |
| Code sample that goes with the reply | The request or component map with your settings in it |
| What to write or report next | A topic for each solved question, and a product gap when there is one |

## How the AI is kept honest

- **The fault is reproduced, not described.** The page calls the API with the developer's settings and draws what comes back. The limit: the API is a small imitation inside this app, not a real content system.
- **Fixed means that the page shows it.** Each question has a test on the drawn page, such as the author names being there. The limit: it is one test per question. The German page counts as fixed once its headline is in German.
- **An AI reply must name the fix.** A reply without the right setting is replaced by the template. The limit: the check looks for a word. A reply that advised against `draft` passed it.
- **Replies with web links or code blocks are dropped.** This stops made-up addresses that start with http. The limit: an address written without http got through.
- **The code sample does not come from the model.** Code builds it from the settings you chose. The limit: it is a starting point, and the app does not run it.

![The same page fixed, with the drafted reply and the code sample](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headless-content-unstuck-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Question and settings] --> L[Load the page]
  L -->|HTTP| A[Imitation content API]
  A --> L
  L --> V[Page as visitors see it]
  V --> T{Test for this question}
  T -->|fixed| C[Code sample]
  T -->|fixed, button| R[Reply route]
  R --> M[Language model]
  M --> K[Check the reply]
  K -->|fails| W[Written template]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19 |
| Content API | Two Next.js routes that serve sample content |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | Vitest, 15 tests |

## Run it

Needs Node 22.

```bash
export LLM_GATEWAY_URL=...   # optional
npm ci
npm test
npm run dev   # http://localhost:3000
```

## Technical details

- **The six faults:** an unpublished page, unresolved relations, a missing language setting, a wrong component name, an old cache version, and relations two levels deep.
- **Silent faults:** the API ignores a second-level relation without a warning, and an unmapped block is skipped. The page adds a note where a block is missing.
- **Tokens:** the two access tokens are demo values in the code. They open nothing outside this app.
- **Model call:** it sends no key and stops after 30 seconds. The model gets the question and the known cause, and does not search for the cause itself.
- **Data:** the content is fixed. Your settings and solved questions stay in the page and are gone on reload.
- **Tests:** each question starts broken and passes after its fix. Token rules, one-level relations and rejected replies are tested too.
- **Not included:** sending the reply, a real content system and new questions of your own.
