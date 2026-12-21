# donation-match-desk-ts

Surplus goods leave a brand's warehouse and have to land with a charity that can take them: the right kind of goods, close enough to arrive before they expire, with cold storage if needed, and in good standing. This is a TypeScript and React app that does that job end to end: donations come in, charities are checked and ranked, the load is split across them, each shipment moves from booked to delivered, and an impact report counts what arrived.

Everything is fictional and bundled in the app: 4,000 charities and eight incoming donations. Nothing real is read or sent.

**Live:** https://donation-match-desk-ts.demo.tanglement.ai

## Try this (about three minutes)

1. Pick **Bagged salad and greens**. The list ranks charities that take fresh produce within 900 miles. Each row shows its checks in words: "Needs cold storage and has none", "Verification lapsed", "5 days transit, 4 days to expiry (too tight)". Ineligible charities sort last.
2. Click **Explain** on the top row. A short model-written reason appears, and is used only if every number in it appears in the checks; otherwise the plain text shows. The label says which answered.
3. Click **Allocate**. The load is split across eligible charities, no one taking more than 35% of it or more than they have free this week.
4. In **Shipments**, advance one through **Book truck**, **Mark picked up**, **Mark delivered**. The **Impact report** counts only delivered pounds.
5. In **Ask in plain words**, search "Which charities in Ohio take fresh produce and have cold storage?". The page shows how the question was read and by what.

## Why it is built this way

- **The data lives in a relational schema.** `src/schema.sql` has the tables, foreign keys, check constraints and two views: unallocated inventory per donation and free weekly capacity per charity. Matching, allocation and the report are SQL over those views. It is plain SQL (no vendor extensions beyond `FILTER`) so it ports to Postgres; the hosted demo runs it on the SQLite built into Node because an in-process Postgres needed over 400 MB and the container has 256 MB. Only SQLite has been run here.
- **Compliance is plain code.** Each check is a named rule with a sentence a coordinator can read, and a charity that fails any rule can never receive an allocation.
- **The model suggests; rules decide.** Search turns a question into a small filter that is validated against a fixed list (a made-up category or state is dropped), then runs a parameterised query. If the model does not answer, built-in rules read the question and the page says so.
- **Allocation is explicit.** Best-scored eligible charities first, capped by share and free capacity. The leftover is shown, not hidden.
- **Tests.** The compliance rules, cold chain, shelf life against distance, share caps, capacity never going negative, the four-state shipment order and its log, impact counting, filter validation, model fallback and the HTTP layer.

## Technical details

- Node 22 runs the TypeScript directly; `node:sqlite` for storage, React 18 bundled with esbuild.
- Distance is haversine in SQL; transit is distance over 450 miles per day.
- Score = 0.4 proximity + 0.35 capacity fit + 0.25 need, minus 0.25 per failed check.
- LLM calls go through a shared gateway (`LLM_GATEWAY_URL`) with a per-visitor header; without it the rules answer.
- Request bodies are capped at 4 KB.

```bash
npm install
npm test
npm run typecheck
npm run build:web
npm start           # http://localhost:8092
```
