# Fragmented-data entity resolver

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resolver-ts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
![Claude Opus 5.5](https://img.shields.io/badge/Claude-Opus_5.5-D97757)

The same person shows up in several systems under different spellings, with no shared ID.
This app links those records, asks a model about the unclear pairs, and leaves those for a
person to decide. It scores the links against an answer key.

**Live demo: [resolver-ts-demo.tanglement.dev](https://resolver-ts-demo.tanglement.dev)**

All athletes, schools, customers and addresses are invented.

![A grey-zone pair with the model's proposal and the fields it cites](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fragmented-data-entity-resolver/docs/main.webp)

## Try it

1. The page opens on **College transfers**. Press **2 · Review queue**.
2. Press **Ask AI** on the first pair. You see a proposal, the fields it cites and who answered.
3. Press **Approve merge** or **Reject**. Then open **1 · Transfers** to see the counts.
4. Press **4 · Accuracy** for precision and recall by source pair.
5. Press **Customer records**, then **Sources vs linker view** to see raw records beside the tokens.

## Screens

| Screen | What it does |
|---|---|
| Transfer portal athlete resolver | Athlete listings from three sources: transfers, review queue, athletes and accuracy |
| Customer records | Records from three business systems: link, entities, review queue and eval |
| Review queue | A pair side by side, its field matches, the proposal and the two decision buttons |
| Audit log | Your decisions, the proposal for each and whether you overrode it |
| Source records | Raw records from the sources, and for customers the first forty beside their tokens |

## How the AI is kept honest

- **The model only proposes.** Its answer is stored beside the pair and links nothing by itself.
- **A merge answer is held to the match card.** If it cites no agreeing field, or cites a known field that does not agree, it becomes unsure. A reject answer is not checked this way.
- **Rules settle the clear pairs.** Code merges or rejects them and queues the rest. On the invented data the rules link 58 of 72 true college pairs with no wrong link.
- **The customer matching code compares tokens.** It scores keyed hashes and Bloom filters, not raw values. The limit: the same server also holds the raw records, and the default salt is public.
- **A fallback is labelled.** If Claude does not answer, a gateway model or a rule proposer does, and the pair shows which one.

![Precision and recall against the answer key, three ways](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fragmented-data-entity-resolver/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N --> E[Engine: blocking, rules, eval]
  N -->|supabase-js| S[Supabase API and Auth]
  S --> D[(Postgres with row-level security)]
  N -->|grey-zone pair| C[Claude Opus 5.5]
  N -.->|fallback| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19, Tailwind CSS |
| Data | Supabase: Postgres, Auth and row-level security |
| AI | Claude Opus 5.5 through the Anthropic TypeScript SDK, with a JSON schema |
| Tests | Jest, with an accuracy gate |

## Run it

The tests and the accuracy gate need only Node 22.

```bash
npm ci
npm test
npm run eval
npm run lint && npm run typecheck
```

The app also needs a Supabase project with anonymous sign-ins on and the files in `supabase/migrations` applied in order.

```bash
export SUPABASE_URL=...  SUPABASE_ANON_KEY=...  SUPABASE_SERVICE_KEY=...
export ANTHROPIC_API_KEY=...   # optional
npm run dev                    # http://127.0.0.1:3000
```

## Technical details

- **Data:** 113 athlete records and 134 customer records. Customer blocking leaves 528 of 8911 possible pairs to compare.
- **Reviewer score:** the third accuracy row assumes a reviewer who is right on each queued pair. It comes from the answer key, not from your clicks.
- **Privacy:** decisions, proposals and the audit log are limited to an anonymous Supabase user by row-level security.
- **Model limits:** Asks sent to Claude have a daily cap, set by `ASK_DAY_CAP` and counted in memory.
- **Sessions:** a visitor is created on the first write, not on a page view.
- **Limits:** this shows the shape of privacy-preserving linkage and is not a security guarantee.
