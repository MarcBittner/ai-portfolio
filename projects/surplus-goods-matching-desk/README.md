# Place surplus goods with the right charities, and prove each match was allowed

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A brand has 4,800 cartons of oat milk that expire in nine days. Several charities could use it, but only some have cold storage, valid tax-exempt status on the delivery date, room on their dock this week, and enough shelf life left on arrival. This demo shows the desk that finds them: describe what you need to place in plain words, see which charities pass or fail each check and why, approve a split, follow the shipments, and read the impact report.

**Live demo:** https://surplus-goods-matching-desk-demo.tanglement.ai (all data is made up)

## Try it (about three minutes)

1. The page opens with a request typed in: *chilled yogurt or milk in New Jersey*. Press **Find lots**. A model turns the words into filters; the line under the box says which model did it.
2. Press **Match** on a lot. The desk splits it across charities, nearest and neediest first, and shows every check with its reason. Below that, the charities it **ruled out** and why.
3. Under **Try to override the checks**, pick Capital Neighbors Aid (its tax-exempt status has lapsed) and press **Approve anyway**. The approval is refused with the reason.
4. Press **Approve** on a proposed line. A shipment appears; press **Advance** to move it to in transit, then delivered.
5. The impact report updates: units placed, meals, retail value, charities served, and a stock check that must add up.

## What it is

| Part | What it does |
|---|---|
| Relational schema | Charities, needs, lots, allocations and an audit table, with foreign keys and check constraints that refuse a negative stock or a lot over-allocated |
| Compliance checks | Tax-exempt status on the delivery date, category, cold chain, hazardous goods, shelf life at delivery, weekly dock capacity, quantity left |
| Allocation engine | Splits one lot across the charities that pass every check, ordered by unmet need and distance |
| The gate | Re-runs every check inside one transaction at approval, so a stale proposal, a double click or a manual override cannot overbook a lot or a charity |
| Model: search | Turns a plain-words request into filters. Only categories and regions from the known lists are accepted; anything else falls back to keyword rules, and the page says so |
| Model: briefing | Writes a short note on the split. A note naming a charity or quoting a figure that is not in the plan is replaced by a template |
| Shipments and impact | Status tracking, and a report computed by SQL from the allocations |

## Checks

`npm run eval` reads five sample requests and runs 100 seeded random sequences of valid and invalid approvals. After each sequence stock must add up, no charity may be over capacity, and no rule may be broken. The tests also confirm those runs fail when the checks are bypassed, so they can catch a regression.

## Run it

Needs Node 22.18 or later.

```bash
cd projects/surplus-goods-matching-desk
npm ci && npm run build && npm start   # http://localhost:8080
npm test && npm run typecheck && npm run eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on; without it the desk uses the keyword rules and templates and labels them.

## Technical details

- TypeScript on Node 22 (type stripping, no transpile step for the server), React 18 and esbuild for the page, embedded SQL (Node's built-in SQLite) so the demo needs no database service and fits a 256 MB container. The DDL is plain relational SQL with constraints; the only dialect-specific parts are the autoincrement keys and the comma-joined category list.
- One shared database for all visitors; requests that touch it are queued and the body size is capped.
- Approval is one transaction: re-check, a conditional `update lots set remaining = remaining - n where remaining >= n`, insert, audit row.
- Shelf life is measured at the delivery date, which is today plus transit days from the lot's region to the charity's.
- Models answer through the gateway with a timeout; any error, offline tier or unusable reply falls back to the built-in path and is labelled.
