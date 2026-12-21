# Claims and eligibility desk

A small working desk for the people who keep health-plan claims correct. It answers four questions a clinic or operations team asks every week, on 120 fictional members and about 400 claims.

- Which claims will bounce? No eligibility on the date of service, or a procedure that needs a prior authorization and has none.
- Which numbers look wrong? Paid above allowed, allowed above billed, the same procedure billed twice.
- Can we change the schema while the reports keep running? A plan-name column moves into its own table in steps, with a rollback.
- Who looked at which patient, and would anyone notice a pattern? Masked names, reasons on every reveal, an audit trail that cannot be edited, an alert with a runbook.

## Try it (about three minutes)

1. **Claims and PHI.** Patients show as `M*** A.` with a birth year only. Type a reason, press Reveal on three claims. The third raises an alert.
2. **SQL reporting.** Run "Claims with no eligibility on the date of service". Then press the agent proposal that deletes rows, and the one that selects patient names. The gate blocks both and prints why. The safe proposal runs.
3. **Safe migration.** Press "try cutover now": refused, because some members have no plan yet. Then expand, backfill three times, resolve the leftover alias, cutover. Roll back and go forward again.
4. **Audit and alerts.** Switch the role to `compliance_auditor`. Read the trail, the alert and its runbook, press "Try to edit row 1" and read the database's refusal.

## Why it is built this way

- **PHI is minimized in the data layer, not only in the screen.** Free SQL runs over three views that carry no name, no birth date and a one-way member reference, in a copy of the data that has no base tables at all. A gate in front of it is a second layer.
- **Agent-written SQL is reviewed by code.** The proposals in the demo are examples of what a coding agent returns. The gate that judges them is deterministic: one statement, read only, allowed views, no comments. No model is called anywhere in this demo, and the page says so.
- **Migrations are a state machine.** Each step is allowed only from the right phase, cutover compares row count and paid total before and after and refuses if a claim would lose its plan, and contract is the only step that cannot be undone.
- **The audit trail is append-only twice.** Database triggers reject UPDATE and DELETE, and each row carries the hash of the one before, so an edit made around the triggers breaks the chain and the page shows where.

## Technical details

- Stack: TypeScript (strict) on Node 22, React 18 bundled with esbuild, SQLite through `node:sqlite`. No web framework: `node:http`, `node:test`.
- Data model: `members`, `eligibility` (date spans), `authorizations` (CPT and date span), `claims`, `audit`, plus `plans` and `members.plan_id` once the migration expands. Seed is deterministic and plants the problems the reports find.
- State is one in-memory database per browser session (30 minute idle expiry, 60 sessions at most). "Reset data" starts over.
- Roles: `care_coordinator` (reveal), `billing_analyst` (reveal, SQL, migrate), `compliance_auditor` (SQL, read audit, never reveal). A denied reveal is itself an audit entry.
- Alert rule: three reveals by one actor in ten minutes. Runbook text is in `src/session.ts`.
- Tests (`npm test`): report results on the seeded data, planted problems found, views carry no PHI, migration order and rollback, hash chain and trigger refusal, alert window with an injected clock, gate verdicts on four proposals, sandbox without base tables, and the HTTP routes.
- Run: `npm ci && npm test && npm run build && npm start` (port from `$PORT`, default 8080). `GET /health` returns 200. Container memory 192 MB in `oracle.conf`.
