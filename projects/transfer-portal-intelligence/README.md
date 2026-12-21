# Transfer Portal Intelligence (synthetic demo)

A purpose-built demo of a transfer portal intelligence tool: athlete search with plain-English filters, smart lists, insights, team pages, athlete profiles with field sources, an activity feed, AI-resolved transfer destinations and a data pipeline view.

- Self-hosted Supabase (Postgres, Auth, row-level security), Next.js (App Router), React, TypeScript, Tailwind CSS. The Supabase services (supabase/postgres, PostgREST, GoTrue) run as our own containers behind one path proxy; this is not Supabase's hosted service.
- The schema lives in `supabase/migrations/`; all reads and writes go through `@supabase/supabase-js` and `@supabase/ssr`, and the queries too large for the client are SQL functions called with `rpc` (SECURITY INVOKER).
- All athletes, schools, conferences and agencies are invented, from a fixed seed. Eligibility and the calendar are simplified; no claim of NCAA compliance.
- Each visitor is an anonymous Supabase user. Their day cursor, lists, notes, follows and review decisions are private to `auth.uid()` through row-level security (on for every table; the shared tables are read-only to visitors and `truth_key` has no visitor policy). Stored sessions are capped at 200 and removed after 6 hours.
- The service key is used only by the seed and the cleanup on the server, never in the browser bundle.
- Ask AI uses Claude Opus 5.5 (`ANTHROPIC_API_KEY`) with structured outputs: one call sets the filters, a second reads the matching rows and names the best fits. Athletes and numbers in the picks are checked against the rows. Calls are capped per visitor and per day (`ASK_DAY_CAP`). Without the key, the shared gateway (`LLM_GATEWAY_URL`) is used. With both down, a rule-based parser and a rule-based comparison answer instead and say so.

Run: set `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_KEY` (a Supabase stack with the migrations applied; `supabase/infra/` holds the container setup), then `npm install && npm run dev`. Tests: `npm test` (the database tests run only when `TPI_LIVE=1` and the Supabase variables are set).
