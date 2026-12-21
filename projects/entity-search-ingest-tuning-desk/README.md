# entity-search-ingest-tuning-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)

A small working version of a back-end problem in identity and risk screening: millions of name records arrive from many sources, and analysts search them for people spelled a dozen ways. The service has to ingest batches without duplicating or losing records, answer a lookup fast, and tell an engineer which queries are the slow ones.

It is C# / ASP.NET Core 8. It holds 20,000 invented records and shows three things you can press:

1. **Search** a name two ways, a full scan (what a `LIKE '%name%'` does in SQL Server) and a trigram index (what an n-gram analyzer does in Elasticsearch). The page shows time, rows read, the plan, and the equivalent production query.
2. **Ingest** a batch with new, repeated, changed and bad records. Each stage is timed and every rejected record says why. Re-sending a batch changes nothing.
3. **Benchmark** nine queries in both modes with median and 95th percentile, and check both modes return the same matches.

**Live:** https://entity-search-ingest-tuning-desk-demo.tanglement.ai

## Try this (about 3 minutes)

1. Open the page and press **mohammed al rashid** (index). It reads a few dozen rows; press **Search (full scan)** and it reads all of them.
2. Press **al (too short)**. The planner cannot use a trigram, falls back to a scan, and says so.
3. Press **Ingest sample batch**, then **Run benchmark**. The slow queries in the last table are the short and common ones.

## Technical details

- This is an in-process model of the design. There is no Elasticsearch or SQL Server in the container; the equivalent queries are shown as text and are not run.
- `Text.cs`: normalisation (lower case, diacritic and punctuation folding) so spelling variants meet in the index.
- `TrigramIndex.cs`: posting lists per trigram; a query intersects the shortest list first, then verifies each candidate, so results equal a scan.
- `Engine.cs`: ingest pipeline (validate, normalise, write) under a reader-writer lock; ids make ingest idempotent; a changed record tombstones the old row; limits of 5,000 records per batch and 60,000 rows.
- `Bench.cs`: warm-up, 15 timed runs, p50/p95.
- `tests/SearchDesk.Tests`: xunit; the key test is that index and scan return identical hits. Run `dotnet test tests/SearchDesk.Tests`.
- Docker: listens on `$PORT`, `GET /health`.
