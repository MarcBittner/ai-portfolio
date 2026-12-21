# multi-site-unit-rental-console

Live demo: https://multi-site-unit-rental-console.demo.tanglement.ai

A console for a chain of storage facilities. Renters search every available unit across 24 sites and rent one. Managers run a delinquency report. This demo uses it to show three jobs of a full-stack engineer on a production B2B SaaS product: ship a feature that scales, fix a slow report fast, and review a patch while holding a sprint commitment.

## Try it (three minutes)

1. Open **1 · Find and rent units**. The list is every available unit of 50 sq ft or more across 24 sites, eight per page. The query plan under the table shows the composite index doing the work. Press **Next page**: the page key is the last unit id, so page 400 costs the same as page 1.
2. Press **Two renters at once** on any unit. Both requests race; one gets `201`, the other `409 unit_taken`, and exactly one active lease exists. The unique index and a single guarded `UPDATE` do this, not the screen.
3. Open **2 · Production incident**. Press **Run report: one query per lease**. About 840 queries and two to four seconds for one facility. The plan has no index on `payments.lease_id`.
4. Press **Apply index**, run the same report again (milliseconds), then **Run report: single joined query**. The runs table shows the same 62 delinquent leases every time, so the fix changed speed and not the answer. **Roll back index** puts the incident back.
5. Open **3 · Review and sprint**. Press **Review this patch** on the hotfix as first written: six findings on five rules (SQL built from strings, a query inside a loop, `SELECT *`, a debug log, no test), changes requested. Switch to the reviewed patch: approved.
6. On the sprint board the commitment starts **at risk** (day 5 of 10, 21 points committed, 8 done). **Cut from sprint** unstarted items until 5 points are gone and it turns **on track**. **Add as 8 points** and it flips back, with the number of points to cut.

## What it shows

| Need | Where |
|---|---|
| Features that scale on a relational database | `src/units.ts`: keyset paging, composite and partial indexes, one grouped query for the occupancy rollup |
| React and TypeScript front end on top of it | `web/app.tsx` |
| Fix production issues fast | `src/incident.ts`: both report versions, query plan, index as a reversible migration; `test/app.test.ts` proves they return the same rows |
| Code review | `src/review.ts`: rules applied to the added lines of a unified diff, with file and line |
| Delivering inside a sprint | `src/sprint.ts`: forecast from committed points, done points and days left |

## Technical details

- Node 22.20 running TypeScript directly (type stripping, no build step for the server), `node:sqlite` as the SQL engine, React 18 bundled with esbuild. SQL is plain and portable (`CASE`, `GROUP BY`, `LEFT JOIN`, partial index); it was written to move to MySQL or PostgreSQL by changing the driver and the `EXPLAIN` call.
- The data is seeded deterministically at start: 24 facilities, 24,000 units, about 20,000 leases, about 40,000 payments. A restart resets all state.
- Timings are measured inside the process. The "1 ms round trip" figure is an estimate (`ms + queries`) for a database on another host; it is labelled as such on screen.
- Rental concurrency: `BEGIN IMMEDIATE`, then `UPDATE units SET status='occupied' WHERE id=? AND status='available'`; zero changed rows means `unit_taken`. A unique partial index on active leases is the backstop.
- Input is validated per parameter (400 with a code), bodies are capped at 32 KB, all SQL is parameterised.
- `npm test` runs 7 tests against a small seed; `npm run typecheck` runs `tsc`. The Dockerfile runs both before it builds the image. Endpoints: `/health`, `/api/units`, `/api/facilities`, `/api/leases`, `/api/incident`, `/api/incident/index`, `/api/review`, `/api/sprint`.
