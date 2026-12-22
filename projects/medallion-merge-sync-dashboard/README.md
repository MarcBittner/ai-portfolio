# medallion-merge-sync-dashboard

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://medallion-merge-sync-dashboard-demo.tanglement.dev

![dashboard with totals by client and month after two loads](docs/screenshot.png)

An agency keeps sales, ad spend and hours in three separate systems, and each sends its export in its own way. This demo merges them into one dashboard, and shows that sending the same export twice changes nothing. All data is invented and generated in code.

## Try it

1. Press **Reset**, then **1. Load export 1**. The tables fill and the dashboard appears.
2. Press **2. Load export 2**. It overlaps the first: changed deals are updated, new ones added, and one bad row is quarantined.
3. Press **3. Replay export 2**. The run reports 0 rows changed in any table.
4. Set **Data path** to **live-shaped (NDJSON export round trip)**, press **Reset**, then load exports 1 and 2 again. The totals are the same as before.
5. Open **silver_deals** under **The MERGE statements the warehouse runs** to read the SQL.

## Why it is built this way

- Each table has one owning source. The one table that joins sources must point at a written decision, or it is refused.
- Loads merge on the business key and the newest `updated_at` wins, so a retry or a resent export is safe.
- The app reads through one repository layer and only the sync writes the read model, so there is one place where that data can change.
- Both data paths run the same normalization code, so the screens never branch on where data came from.

## Technical details

- TypeScript (strict), Next.js 15, React 19, tRPC 11, Zod 3, Jest.
- `lib/merge.ts` is the merge engine and prints the matching BigQuery `MERGE` per table from `lib/governance.ts`. The demo runs the TypeScript version and does not call BigQuery.
- `lib/pipeline.ts` loads bronze, merges silver and builds gold; `lib/sync.ts` updates the read model; `lib/repository.ts` is the read path; `server/trpc.ts` the routers.
- `infra/` holds example Terraform, Terragrunt and deploy pipeline files. They are not applied.
- Tests (Jest) cover replay, updates and inserts, quarantine, stale duplicates, matching results on both data paths, table ownership and input checks.
- Not included: a real warehouse or database. State is in memory and resets on restart.

```sh
docker build -t medallion-merge-sync-dashboard . && docker run -p 8080:8080 medallion-merge-sync-dashboard
```
