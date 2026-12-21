# Fragmented-data entity resolver

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resolver-ts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Supabase](https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white)](https://supabase.com/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
![Claude Opus 5.5](https://img.shields.io/badge/Claude-Opus_5.5-D97757)

The same person shows up in several systems under different spellings, with no shared ID. This app links those records into one entity per person, asks an AI to triage the unclear cases, keeps a person in charge of the final call, and scores every link against a hidden answer key. All data is invented.

Two data sets run on the same engine. The site opens on **college transfers**; **customer records** are one click away at `/customer`.

![Ask AI on a grey-zone pair, with the fields it relied on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fragmented-data-entity-resolver/docs/readme-ask.png)

## College transfers (opens first)

Portal entries, new-school rosters and JUCO records list the same athletes with nicknames, typos, abbreviated schools, position changes and missing fields. The app works out where each portal entry landed (113 records, 6,328 possible pairs).

1. **1 · Transfers**: every portal entry, its destination, and the rule or reviewer that linked it.
2. **2 · Review queue**: 19 same-name athletes the rules will not link. **Ask AI** gives a verdict and the fields it relied on; a person approves or rejects, and the destination updates.
3. **4 · Accuracy**: precision and recall per source pair against the hidden answer key. The rules alone link 58 of 72 true pairs with no wrong links; the rest go to a person.

The traps are brothers from the same town, two athletes with the same name and position, and a namesake in another sport. Listings are public, so nothing is masked in this data set.

## Customer records (`/customer`)

Records for the same people sit in a CRM, a billing tool and a support desk (134 records, 8,911 possible pairs, 528 left after blocking). The linker sees only hashes and Bloom filters, never a raw email address, phone number or birth date.

1. **1 · Link** shows how many pairs were merged by rule, sent to review or rejected.
2. **2 · Entities**: each person is one entity. Every field says which record it came from, every link says which rule joined it. Values are masked.
3. **3 · Review queue**: ten grey-zone pairs. **Ask AI**, then approve or reject. Namesakes with different emails are the traps.
4. **Audit log** lists each decision and whether you overrode the proposal.
5. **4 · Eval**: precision and recall per source pair, three ways (rules only, rules plus proposer, plus reviewer), and the regression gate.

![Eval tab: precision, recall and the regression gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fragmented-data-entity-resolver/docs/readme-eval.png)

## Why it is built this way

- **Tokens, not records.** Each source normalises its own data and sends keyed hashes for exact fields and Bloom-filter encodings for names and addresses.
- **Rules decide the clear cases.** Shared email, phone plus birth date and similar rules merge; vetoes (conflicting birth dates, same surname but a different given name) keep households and twins apart.
- **The AI only proposes, and only on the grey zone.** It sees a masked match card. If it cites evidence the card does not contain, the proposal is downgraded to "unsure". If Claude is busy or over its limit, a shared free-model gateway answers, then a rule-based proposer; the label says which one produced each answer.
- **A person approves.** Nothing the AI says changes an entity until someone clicks.
- **Measured.** `npm run eval` prints the same table every time and fails if a floor in `lib/engine/gate.*.json` is broken.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N -->|supabase-js| S[Supabase API and Auth]
  S --> D[(Postgres with row-level security)]
  N -->|structured output| C[Claude Opus 5.5]
  N -.->|fallback| G[LLM gateway]
  N --> E[Engine: tokens, blocking, rules, eval]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 (App Router), React 19, Tailwind CSS |
| Data | Supabase: Postgres, Auth and row-level security |
| AI | Claude Opus 5.5 through the Anthropic TypeScript SDK, with structured outputs |
| Tests | Jest, `parity/check.mjs` against a running app, and `supabase/tests/isolation.mjs` for visitor isolation |

Supabase is self-hosted here from its open-source images (`supabase/infra/up.sh`).

## Run it

Needs Node 22 and a Supabase project with anonymous sign-ins on and the files in `supabase/migrations` applied in order (`supabase/infra/migrate.sh` does this on the server that runs them).

```bash
export SUPABASE_URL=...  SUPABASE_ANON_KEY=...  SUPABASE_SERVICE_KEY=...
export ANTHROPIC_API_KEY=...   # optional
npm ci
npm run dev        # http://127.0.0.1:3000
npm test           # engine, API handler and middleware tests
npm run eval       # accuracy table and regression gate
npm run lint && npm run typecheck
BASE_URL=http://127.0.0.1:3000 node parity/check.mjs   # prints "parity: all equal"
```

| Variable | Use |
|---|---|
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Server-side API access as the visitor |
| `SUPABASE_SERVICE_KEY` | Server only: first data load, the answer key, clean-up |
| `ANTHROPIC_API_KEY` | Enables Claude for Ask AI; without it the fallbacks answer |
| `ASK_DAY_CAP` | Claude calls allowed per day (default 400); each visitor and each client address also has an hourly cap |
| `LLM_GATEWAY_URL` | Second model endpoint tried when Claude declines |
| `LINK_SALT` | Key for the demo tokens (a public default is used if unset) |
| `COMMIT` | Shown by `/health`; read from `commit.txt` if unset |

## Technical details

- **Engine** (`lib/engine`): `tokens.ts` makes HMAC-SHA256 tokens and 512-bit Bloom filters; `customer.ts` and `sports.ts` block, apply the ordered rules and vetoes, and score the grey zone; `engine.ts` builds entities with per-field provenance; `evaluate.ts` scores pairs after transitive closure and applies the gate. Scores round half to even, so a score on a threshold lands the same way on every run.
- **Parity:** `parity/golden.json` holds the reference results the engine must reproduce. `test/parity.test.ts` checks the engine against it, and `parity/check.mjs` checks a running app.
- **Privacy:** each visitor is an anonymous Supabase user. Decisions, proposals and the audit log belong to that user through row-level security. The answer key has no visitor policy. `supabase/tests/isolation.mjs` tests this with direct API calls.
- **Sessions:** a visitor is created on the first decision, not on a page view, and at most 30 per client address per hour. Visitors idle for 6 hours are removed by `rs_evict`.
- **Limits:** the salt is public and the data synthetic, so this shows the shape of privacy-preserving linkage rather than a security guarantee. Container image is built with `npm ci` from the committed lockfile.
