# Claims checked

- "Jobs can show what products hide." | lib/catalog.ts:57 | live Revenue by job table: announce Month 2 41%, be-found 88%, both featured listing
- "The featured listing serves two jobs: one keeps 88% of buyers into month 2, the other 41%." | lib/data.ts:57 | same table on the live address after Reset sample data
- "The limit: the sample data was generated with different cancel rates for each job." | lib/data.ts:57 | read the CHURN table used by seed()
- "Revenue is credited only when the 95% interval sits above zero." | lib/metrics.ts:73 | live Holdout proof: All visitors credits $6,008; slow days interval starts below zero and credits $0
- "A one-time price is only for a job that happens once." | lib/store.ts:26 | posted a one-time order for be-found: 400; for announce: 201
- "A reset gives back the same starting data." | lib/store.ts:8 | pressed Reset sample data after a test order: revenue back to $23,709; npm test "is deterministic"
- "rises by $29" | lib/catalog.ts:5 | live Place test order: $23,709 to $23,738

## Not run

Every Try it step was run on the live address. npm ci, npm test (6 of 6) and npm run dev were run; the API was called locally.

## Pictures

Pending.

## Unsure

Nothing.
