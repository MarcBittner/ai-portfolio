# price-book-cutover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://price-book-cutover-desk-demo.tanglement.dev

![prices that differ between old and new systems](docs/screenshot.png)

A fuel and convenience store chain is moving its price list from an old system to a new platform. One wrong rounding rule changes a price on the shelf or at the pump. This desk lets a chain move only after the new platform prices every item exactly as the old one does. All data is invented and held in memory.

## Try it
1. Press **Get a token**, then **Check the first-draft port**: 19 of 24 prices differ, each with the rule that was missed.
2. Press **Shadow with the first-draft port**. The move is refused.
3. Press **Check the corrected port** (0 differ), then **Shadow with the corrected port**, **Serve from the new platform** and **Call the price API**.
4. Press **Set coffee to $1.79 in store 1**, **Publish**, then **Deliver the same events again**. The repeat changes nothing.
5. Press **Write Parquet and read it back**, then **Run the checks** to see that one chain cannot read or change another's prices.

## Why it is built this way
- A chain must run in shadow with no differences before the new platform can serve it, and it can be rolled back.
- Money is held as whole thousandths of a dollar, so no rounding happens by accident.
- A price change and its event are saved together, and writes check the version, so a repeated event is harmless.
- The database itself enforces that a chain sees only its own rows.

## Technical details
- TypeScript on Node 22, PostgreSQL through PGlite (in process) with row-level security, Parquet files.
- `src/db.ts` (schema and new price rules), `src/legacy.ts` (old rules), `src/platform.ts` (comparison and routing).
- Stand-ins: the old system is TypeScript that copies its rules; the price table, publisher and file store run in memory; sign-in tokens are issued by the demo.
- Tests (`npm run typecheck && npm test`) run during the image build.
- Not included: a real legacy database or cloud services.

```sh
docker build -t price-book-cutover-desk . && docker run -p 8080:8080 price-book-cutover-desk
```
