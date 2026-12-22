# price-book-cutover-desk

Moving a fuel and convenience price book from SQL Server and .NET to a multi-tenant cloud platform, one chain at a time, without changing a price by accident. TypeScript on Node, with PostgreSQL, a DynamoDB-style price table and Parquet files.

**Live:** https://price-book-cutover-desk-demo.tanglement.dev (made-up data; the free instance may take a minute to wake).

## Try it (about three minutes)

1. **Sign in** as one of three chains. The token names the chain, and that claim is the only source of the tenant.
2. **Check the first-draft port.** It misprices items, and each row names the rule it missed: pump prices end in 9/10 of a cent, .NET rounds half to even, SQL Server matches SKUs without case, and a store override of 0 means no override. The corrected port matches every price.
3. **Move the chain.** Shadow is refused while any price differs. The new platform serves only after shadow, and rollback is always open.
4. **Change a price and publish it.** A function writes the event to the price table. Deliver the same events again and they are ignored.
5. **Export to the data lake.** A Parquet file is written and read back, with matching row count and total.
6. **Isolation.** Row-level security and token signing stop one chain reading or writing another's data.

## What is real and what is a stand-in

| Part | Here |
|---|---|
| New price rules | SQL function in real PostgreSQL (PGlite, in process) with row-level security |
| Legacy system | TypeScript that reproduces the .NET and SQL Server rules; neither product runs here |
| Price table | In-memory table with DynamoDB-style keys and a conditional write on version |
| Publisher | Lambda-shaped handler called in process |
| Data lake | Real Parquet bytes under S3-style keys, held in memory |
| Identity | HS256 JWT issued by the demo itself |

## Technical details

```
npm ci
npm run typecheck && npm test
npm start          # http://localhost:8080
docker build .     # runs the typecheck and tests
```

Money is held in integer mills (thousandths of a dollar). `src/db.ts` has the schema and the ported rules, `src/legacy.ts` the legacy rules, `src/platform.ts` the parity check and the per-tenant route.
