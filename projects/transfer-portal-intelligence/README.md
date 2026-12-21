# Transfer Portal Intelligence (synthetic demo)

A purpose-built demo of a transfer portal intelligence tool: athlete search with plain-English filters, smart lists, insights, team pages, athlete profiles with field sources, an activity feed, AI-resolved transfer destinations and a data pipeline view.

- Next.js (App Router), React, TypeScript. Postgres runs in process (PGlite), so the whole demo is one container.
- All athletes, schools, conferences and agencies are invented, from a fixed seed. Eligibility and the calendar are simplified; no claim of NCAA compliance.
- Each visitor gets a cookie and their own day cursor, lists, notes, follows and review decisions. Stored sessions are capped at 200 and expire after 6 hours.
- The language model is reached through the shared gateway (`LLM_GATEWAY_URL`). With the gateway down, a rule-based parser and a rule-based comparison answer instead and say so.

Run: `npm install && npm run dev`. Tests: `npm test`.
