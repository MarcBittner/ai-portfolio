# Firsthand: transfer portal intelligence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://transfer-portal-intelligence-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
![Claude Opus 5.5](https://img.shields.io/badge/Claude-Opus_5.5-D97757)

When a college player transfers, a coach has minutes to decide whom to trust, a player has to keep a
secret, and an agent has to prove whom he speaks for. Firsthand is one record for all of them, for football
and men's basketball: every fact shows who said it and since when.

**Live demo: [transfer-portal-intelligence-demo.tanglement.dev](https://transfer-portal-intelligence-demo.tanglement.dev)**

**Real:** 32,499 college players, their schools, statistics, moves and public portal reports, each with source and date.
**Invented:** every player marked as invented. Agents, health, classes, pay and messages exist only there.

![A player's page with the new transfer law switched on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/player.webp)

## Try it

1. On the first page, start **It's January 5 and I need a tackle**. Four steps lead from the question to the board.
2. On a player's page, switch between **Today's rule** and **Law signed**. Two facts change, everything else stays.
3. **Coach, Destinations review:** a roster lists M. Raslow, and two brothers fit. The rules refuse. Press **Ask AI**, then decide.
4. **Player:** correct your weight, press **Advance one day**, and open the page the coaches see.
5. **General manager, Pay ranges:** look for a group that is too small to show.

## Who it is for

| Portal | What it answers |
|---|---|
| Coach and staff | Who could play for us, who says so, and why is he on our list? |
| General manager | Can we afford him, and where are we thin? |
| Agency | Which clients need me today, and which teams will be short at their position? |
| Player | What do coaches see, what does my own school see, and is it right? |

One visitor can be all four. What the player corrects, the coach sees; what the agency claims, the player settles.

## How it is kept honest

- **Three marks.** From the school or public record, from the player, or worked out by us. What nobody has said is "unknown", with the day we last looked.
- **A transfer is four facts:** he said so, his school filed it, he picked a school, he enrolled. A football date before the window opens on January 4 is a report, not an entry.
- **Nothing private stands beside a real name,** and nothing guesses who will leave.
- **The forecast is about teams, and it shows its test.** It names teams that will be short at a position. On a window it had not seen, 55% of the football teams it named took a transfer there, against 42% for a simple rule. In basketball it does not clearly beat the rule at the same length, and the page says so.
- **Search answers come from the matching rows.** A player who was not in them cannot appear, and a reason with a number that is not in his row is replaced.
- **A pay range needs 8 contracts.** A cut that would reveal the remainder of a group is refused too.
- **AI suggests, a person approves.** Clear roster matches are made by rules, and each decision is logged and can be undone.

![Two brothers who both fit one roster listing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/transfer-portal-intelligence/docs/review.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N -->|supabase-js| S[Supabase API and Auth]
  S --> D[(Postgres with row-level security)]
  N -->|structured output| C[Claude Opus 5.5]
  P[Public rosters, statistics, portal reports] --> Y[data/build_*.py] --> D
  F[Invented season from a fixed seed] --> D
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

The real players are not in this repository. `data/build_football.py` and `data/build_basketball.py` make the tables from downloaded files, and `data/load.sh` loads them. Without them the invented season works alone.

## Technical details

- **Privacy:** each visitor is an anonymous Supabase user. Boards, lists, corrections, decisions and the current day belong to that user through row-level security. `supabase/tests/isolation.mjs` tests this with direct API calls.
- **Rules are dated settings:** `lib/law.ts` holds each rule with its source, so a new date is an entry and not a release.
- **Queries:** simple reads and writes go through `supabase-js`. Larger ones are SQL functions that run with the caller's permissions, except the accuracy score, which returns only totals.
- **AI limits:** calls are capped per visitor and per day (`ASK_DAY_CAP`). Without a model, rules answer and the page says so.
- **Limits:** the free sources do not hold starts for the 2026 football season or head coaches for the 2026-27 basketball season. Eligibility is worked out from class and seasons and is not a ruling.

## Data credits

SportsDataverse (cfbfastR and hoopR, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), [CollegeFootballData.com](https://collegefootballdata.com) and [CollegeBasketballData.com](https://collegebasketballdata.com). Reshaped by us. Not connected with the NCAA, any school or any of these services.
