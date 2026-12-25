# Listing marketing in the agent's own voice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-brand-marketing-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A real estate agent needs posts and emails about a listing that sound like them and do not
get the facts wrong. This app drafts the copy, checks it, lets the agent approve or reject
it, and counts which prompt earns approval.

**Live demo: [agent-brand-marketing-studio-demo.tanglement.dev](https://agent-brand-marketing-studio-demo.tanglement.dev)**

All agents, homes and past review results are invented.

![A social post draft with its quality checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-brand-marketing-studio/docs/main.webp)

## Try it

1. On **Create**, keep 214 Alder Street, Social post and the v2 prompt. Press **Generate draft**. The draft appears with its checks and the steps the app took.
2. At the end of **Caption**, type a space and then "Great for kids." and press **Approve**. The page refuses, and the message names "Fair housing wording".
3. Delete those words and press **Approve**. If the checks pass, the draft is saved as approved, or as edited when the words differ from the draft.
4. Open **Results and decisions**. A table compares the two prompt versions, and a second one counts why drafts were rejected.
5. Under "What to build next", choose Build for an idea, type a reason and press **Save decision**. The choice is shown under the idea.

## Screens

| Screen | What it does |
|---|---|
| Create | Pick a listing, channel and prompt version, then review the draft and its checks |
| Results and decisions | Approval rates per prompt, reject reasons, and three product ideas to decide on |

The channels are a social post, a lead nurture email, a search ad and the title and description of a listing page.

## How the AI is kept honest

- **Approval runs the checks again on the server.** The text you send is checked, not the draft's first result, and a failed check blocks approval. The limit: the checks are simple text rules, so a passing draft still needs reading.
- **Numbers written in digits are compared with the listing.** A price of $650k on a $685,000 home is stopped. A number in words, or a real number used for the wrong fact ("2 bed" on a three bed home), passes. The word "million" is not read.
- **Some risky phrases are screened.** The list has phrases such as "great for kids". A reworded one, such as "ideal for families", passes. This is not legal review.
- **Model replies must have the right shape.** A reply with no JSON object of the expected fields, or an unreachable model, leads to a retry or to a built-in template writer. The page names who wrote the draft.
- **A model gets at most two tries.** When a first draft fails a check, the app can ask once more, naming what failed. If that also fails, the built-in templates write the copy. The limit: on v1, "Sounds like this agent" is not retried. A v1 draft that fails that check alone is shown as it is.

![The message shown when an edited draft fails a check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-brand-marketing-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Node HTTP server]
  S --> D[(PostgreSQL)]
  S --> W{Model gateway set and free?}
  W -->|yes| G[Chat completions gateway]
  W -->|no| T[Template writer]
  G -->|no usable draft| T
  G --> C[Checks]
  T --> C
  C --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | TypeScript on Node, with Zod for request and reply shapes |
| Data | PostgreSQL through the `pg` driver |
| AI | A chat completions gateway if you set one, otherwise templates |
| Tests | Node's test runner: the checks, the writer and the API against a real database |

## Run it

Needs Node (the Dockerfile uses 22) and a running PostgreSQL database. Run from this folder, with your own database address. The Dockerfile here packs its own PostgreSQL instead.

```bash
npm ci
npm run build
DATABASE_URL=postgresql://postgres@localhost:5432/postgres npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions gateway. The app sends no key and no model name.

## Technical details

- **Privacy:** there are no accounts. Visitors share one database, so counts and decisions are seen by others, drafts can be read through the API, and **Reset sample data** clears them for everyone. The first address in the `x-forwarded-for` header is passed to the model gateway.
- **Limits on the model:** new drafts are sent to the model at most once in two seconds, and the templates write the others. Each model call is stopped after 50 seconds.
- **Data:** the results screen starts with 20 invented reviews per prompt version. The data is reset each time the server starts.
- **Prompt versions:** the first v1 prompt holds the writing rules and the listing facts, with nothing about the agent. The v2 prompt also holds the agent's voice, phrases, banned words, story and sign off.
- **Tests:** `npm test` after a build, with `DATABASE_URL` set. The tests clear the drafts and ideas in that database.
- **Not included:** sign-in, posting to social accounts, sending email.
