# Claims

Run on local copies: the memory store on port 8400, and SQL Server 2022 (the `mcr.microsoft.com/mssql/server` image) on port 8401. Page steps in Chromium, the rest with HTTP calls and sqlcmd.

- "The order and its posting job are saved together." | src/OrderLedger.Api/Db/002_procs.sql:96 | read usp_PlaceOrder and MemoryStore.PlaceOrder; with the ERP off, placed orders were saved as Pending; `dotnet test` with SQL Server: 114 passed
- "The same request sent again does not make a second order." | src/OrderLedger.Api/Db/002_procs.sql:107 | same key and body: 201 then 200; changed quantity or body: 409; 20 parallel calls with one key: one 201 and nineteen 200, on both stores; a new key with the same body: a new order
- "A lost reply does not post a second sale entry." | src/OrderLedger.Api/MemoryStore.cs:184 | lost reply injected: order Pending with one journal, then Posted with still one journal, on both stores; unique index at src/OrderLedger.Api/Db/001_schema.sql:89
- "Repair adds to the ledger instead of editing it." | src/OrderLedger.Api/LedgerRepair.cs:21 | page: changed amount, Repair added a $5.00 adjustment and left the changed sale; deleted entry, Repair posted it again. sqlcmd update and delete on the journal tables: ledger_immutable errors
- "If you wait about 30 seconds, they are set aside as DeadLetter, and **Repair** queues them again." | src/OrderLedger.Api/Sync.cs:54 | page with ERP off: attempts 1 to 5 at about 0, 2, 6, 14 and 30 seconds, then DeadLetter; Repair returned it to Pending
- "**Retries:** by default, after a failed post the worker waits 2, 4, 8 and 16 seconds." | src/OrderLedger.Api/Sync.cs:54 | same run as above
- "The memory store holds at most 400 orders." | src/OrderLedger.Api/MemoryStore.cs:6 | read the check in PlaceOrder under its lock; not filled to 400 by hand
- "Takes an order for up to five sample products and reduces their stock" | src/OrderLedger.Api/Catalog.cs:5 | page shows five products; quantity 9 of an item with 8 in stock: "Not enough stock"
- "Each client address gets 120 writes and 600 API reads per one-minute window by default." | src/OrderLedger.Api/Hosting.cs:25 | 130 quick writes after the other probes: the last ones got 429; the read figure was read in code only

## Not run

- The live address: this session's network refuses the host.
- The Run it block was run on a copy: `npm ci`, `npm run build`, `dotnet test`, and `dotnet run` with `--webroot`, which served the page and its script on port 5000. The test run in that shell had no `ORDERLEDGER_SQL`.
- `docker build`, the deploy scripts and the .NET Framework smoke project: not run; the README does not print them.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- Nothing kept that was not tried or read in code.
