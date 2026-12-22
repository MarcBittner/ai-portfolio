# erp-sync-runner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://erp-sync-runner-demo.tanglement.dev

![buyer check and the records that need a person](docs/screenshot.png)

A wholesale apparel brand keeps prices and stock in its business system, and shop buyers order from a separate platform. When the copy between them fails, a buyer sees an old price or "out of stock", and someone in support has to find out why. This demo runs that copy, survives the usual failures, and lets support see and fix each record that did not land. The brand, accounts and numbers are invented.

## Try it

1. Press **Reset sample data**. Under **Buyer check**, Hillcrest Country Club wants 24 grey quarter zips. It sees $55.10 each and 0 in stock, with a note that a newer price is held.
2. Leave **Acting as** on *Support* and press **Approve price**. It is refused. Change **Acting as** to *Account manager* and press **Approve price** again. The price becomes $29.45 each.
3. In the SAP-504 row, change **Item code** from `QZIP-GREY-L` to `QZIP-GRY-L` and press **Fix and replay**. Buyer check now shows 48 in stock.
4. Press **Run NetSuite price lists**. The first read fails and the connection drops partway through the write. Both are retried, and the run writes 0 records because every good one is already there.

## Why it is built this way

- Each record has a key made from its source id and version. The key and the new value are saved in one transaction, so a retry or a second run cannot apply it twice.
- A bad record stops on its own, with its reason. The rest of the run carries on, and nobody has to rerun everything to fix one line.
- A price drop of more than 20% waits for an account manager. A typing slip in the business system should not reach a buyer's order.
- Sync behaviour (steps, retry count, wait times, approval limit) is one JSON file, so a new feed does not need new retry code.

## Technical details

- C# on .NET 8 (ASP.NET Core minimal API), PostgreSQL 15 through Npgsql with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- The business systems are stand-ins inside the app. `pipelines.json` sets the faults: one failed read per run and one dropped connection during the first write.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: xUnit for the rules and the API against a real PostgreSQL, Vitest for the screen helpers.
- Not included: sign-in (the role is a drop-down), a real connector, scheduled runs, several brands.

```sh
docker build -t erp-sync-runner . && docker run -p 8080:8080 erp-sync-runner
```
