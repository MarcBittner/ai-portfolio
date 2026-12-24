# Transfer Portal Intelligence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transfer-portal-intelligence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
![Claude Opus 5.5](https://img.shields.io/badge/Claude-Opus_5.5-D97757)

College coaches have days to find and check replacements when players transfer. This app
tracks who enters the transfer portal, answers questions about them in plain English, and
works out where each player landed.

**Live demo: [transfer-portal-intelligence-demo.tanglement.dev](https://transfer-portal-intelligence-demo.tanglement.dev)**

All athletes, schools, conferences and agencies are invented.

![Ask AI answering a question about offensive linemen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/ask.webp)

## Try it

1. On **Search**, press the question `best available left tackle over 300 pounds`. The filters appear, with "300 lb or more". The answer names players, gives reasons, and says what the data cannot tell you.
2. Press a player's name. **Where each field came from** lists every source, and flags the fields where they disagree.
3. Open **Destinations review**. The first case fits two brothers, and only one has the listed class and height. Press **Ask AI** to see what it would check. Approve the wrong one and precision falls below 100%. Press **Undo** to try again.
4. Press **Advance one day**. New entries, commitments and roster listings arrive.
5. Set filters and press **Save list**. Advance a few days, and **Smart lists** shows who joined and left. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Search | Filters, or a question in plain English |
| Smart lists | Saved searches that update themselves and show who joined and left |
| Team pages | Departures, arrivals and open roster spots for each program |
| Athlete profiles | Each field with its source, and a flag where they differ |
| Activity feed | Entries, commitments, withdrawals and agent changes, for everyone or who you follow |
| Destinations review | Unclear roster matches, decided by a person |
| Insights | Entry volume, commitment rate and time to commit |
| Data pipeline | Each feed's freshness, and the rows rejected with the reason |

## How the AI is kept honest

- **Search answers come from the matching rows.** Claude sets the filters, then reads the players who matched. A player who was not in those rows cannot appear in the list, and a reason with a number that is not in that player's row is replaced with the row's own facts. The summary sentence above the list is not checked this way.
- **Clear matches never need AI.** Rules link a listing only when the previous school and the first name agree and no other player comes close. AI only suggests on the rest. A person decides.
- **Evidence is checked.** A field cited for a match is removed if the records do not agree on it. A class one year on or a height one inch off counts as close, not as agreement.
- **The review can go wrong, and the score shows it.** Some listings fit two brothers, and some belong to a newcomer who only shares a name. Precision and recall use a hidden answer key that visitors cannot read.
- **It still works without AI.** If no model answers, a rule-based parser and comparison take over, and the page says so.

![Two brothers who both fit one roster listing, with what to check first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/review.webp)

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
| App | TypeScript, Next.js 16 (App Router), React 19, Tailwind CSS |
| Data | Self-hosted Supabase: Postgres, Auth and row-level security |
| AI | Claude Opus 5.5 through the Anthropic TypeScript SDK, with structured outputs |
| Tests | Jest with the SQL run in a real Postgres, a direct API check of visitor isolation, and a Playwright walk of the screens |

## Run it

Needs Node 22 and a Supabase project with anonymous sign-ins on and the files in `supabase/migrations` applied in order.

```bash
export SUPABASE_URL=...  SUPABASE_ANON_KEY=...  SUPABASE_SERVICE_KEY=...
export ANTHROPIC_API_KEY=...   # optional
npm ci
npm test
npm run dev
```

## Technical details

- **Privacy:** each visitor is an anonymous Supabase user. Lists, notes, follows, decisions and the current day belong to that user through row-level security. Shared tables are read-only, and the answer key has no visitor policy. `supabase/tests/isolation.mjs` tests this with direct API calls.
- **One rule picks every value:** roster feed first, then portal, JUCO and high school, then the newest. Search, profiles and team pages all show that value.
- **Queries:** simple reads and writes go through `supabase-js`. Larger ones are SQL functions that run with the caller's permissions, except the accuracy score: it reads the answer key and returns only totals.
- **Service key:** used only by the server for the first data load and cleanup, never in the browser bundle.
- **AI limits:** calls are capped per visitor and per day (`ASK_DAY_CAP`). A second model endpoint can be set with `LLM_GATEWAY_URL`.
- **Data:** generated from a fixed seed, so every install starts with the same athletes. A new version of the data replaces the old at the next start. At most 200 visitors are kept, each for up to 6 idle hours.
- **Limits:** eligibility and the calendar are simplified. Not a compliance tool.
