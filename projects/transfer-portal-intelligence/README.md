# Transfer Portal Intelligence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transfer-portal-intelligence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
![Claude Opus 5.5](https://img.shields.io/badge/Claude-Opus_5.5-D97757)

College coaches have days to find and check replacements when players transfer. This app
tracks who enters the transfer portal, answers questions about them in plain English, and
works out where each player landed.

**Live demo: [transfer-portal-intelligence-demo.tanglement.dev](https://transfer-portal-intelligence-demo.tanglement.dev)**

All athletes, schools, conferences and agencies are invented.

![Ask AI answering a question about offensive linemen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/ask.png)

## Try it

1. On **Search**, ask `best available left tackle over 300 pounds`. The answer names players, gives a reason for each, and says what the data cannot tell you.
2. Press **Advance one day**. New entries, commitments and roster listings arrive, and every screen updates.
3. Open **Destinations review** and press **Ask AI** on a case. It suggests a match and says what to check first. You approve or reject it.
4. Save a search as a **smart list**, advance another day, and see who joined or left it.

## Screens

| Screen | What it does |
|---|---|
| Search | Filters, or a question in plain English |
| Smart lists | Saved searches that update themselves and show who joined and left |
| Team pages | Departures, arrivals and open roster spots for each program |
| Athlete profiles | Each field with its source, and a flag where they differ |
| Activity feed | Entries, commitments, withdrawals and agent changes, for everyone or just who you follow |
| Destinations review | Unclear roster matches, decided by a person |
| Insights | Entry volume, commitment rate and time to commit |
| Data pipeline | Each feed's freshness, and the rows rejected with the reason |

## How the AI is kept honest

- **Search answers come from the matching rows.** Claude sets the filters, then reads the players who matched. A player who was not in those rows cannot appear in the list, and a reason with a number that is not in that player's row is replaced with the row's own facts.
- **Clear matches never need AI.** Rules link the obvious ones. AI only suggests on the unclear ones, and a person decides.
- **Evidence is checked.** A field cited for a match is removed if the records do not agree on it.
- **Accuracy is on the page.** The review screen shows precision and recall against a hidden answer key that visitors cannot read.
- **It still works without AI.** If no model answers, a rule-based parser and comparison take over, and the page says so.

![A suggested match, with what to check first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/review.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N -->|supabase-js| S[Supabase API and Auth]
  S --> D[(Postgres with row-level security)]
  N -->|structured output| C[Claude Opus 5.5]
  F[Portal, JUCO, high school and roster feeds] --> V[Row checks] --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 (App Router), React 19, Tailwind CSS |
| Data | Supabase: Postgres, Auth and row-level security |
| AI | Claude Opus 5.5 through the Anthropic TypeScript SDK, with structured outputs |
| Tests | Jest, a direct API check of visitor isolation, and a Playwright walk of the screens |

Supabase is self-hosted here from its open-source images.

## Run it

Needs Node 22 and a Supabase project with anonymous sign-ins on and the files in `supabase/migrations` applied in order.

```bash
export SUPABASE_URL=...  SUPABASE_ANON_KEY=...  SUPABASE_SERVICE_KEY=...
export ANTHROPIC_API_KEY=...   # optional
npm install
npm run dev
npm test
```

## Technical details

- **Privacy:** each visitor is an anonymous Supabase user. Lists, notes, follows, decisions and the current day belong to that user through row-level security. Shared tables are read-only, and the answer key has no visitor policy. `supabase/tests/isolation.mjs` tests this with direct API calls.
- **Queries:** simple reads and writes go through `supabase-js`. Larger ones are SQL functions that run with the caller's permissions. The accuracy score is the exception: it can read the answer key, and returns only totals.
- **Service key:** used only by the server for the first data load and cleanup, never in the browser bundle.
- **AI limits:** calls are capped per visitor per hour and in total per day (`ASK_DAY_CAP`). A second model endpoint can be set with `LLM_GATEWAY_URL`.
- **Data:** generated from a fixed seed, so every install starts with the same athletes. Visitor sessions are removed after 6 hours.
- **Limits:** eligibility and the calendar are simplified. This is not an NCAA compliance tool.
