# Name search and ingest tuning desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://entity-search-ingest-tuning-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

Screening analysts search large lists of names, and the lists keep growing as new batches
arrive. A slow lookup holds up their work. This demo loads invented name records, searches
them two ways and shows an engineer which queries are the slow ones.

**Live demo: [entity-search-ingest-tuning-desk.demo.tanglement.ai](https://entity-search-ingest-tuning-desk.demo.tanglement.ai)**

The sample records are invented. Visitors share one store.

![A search answered from the trigram index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/entity-search-ingest-tuning-desk/docs/main.webp)

## Try it

1. Press **mohammed al rashid**. The index answers, and the result says how few rows it read.
2. Press **Search (full scan)**. The same name is found by reading each row.
3. Press **al (too short)**. A query that short has no trigram (a run of three characters), so it falls back to a scan and says so.
4. Press **Ingest sample batch**. It reports added, updated, unchanged and rejected records with the time of each stage, or refuses the batch when the store is nearly full.
5. Press **Run benchmark**. It times nine sample queries in index and scan mode. **Show index profile** lists the most common trigrams.

## What it does

| Part | What it does |
|---|---|
| Search the entity store | Matches part of a name, by index or full scan, and shows the plan and up to 20 results |
| Ingest a batch | Checks, normalises and stores a batch, and lists rejected records with reasons |
| Benchmark | Median and 95th percentile times, rows read and whether both ways found the same number of matches |
| Index profile | Stored rows, trigram counts and the first load's stage times |

## Why it is built this way

- **The index is checked against a plain scan.** It picks candidate rows from trigram lists, then keeps the current rows that contain the query text. Tests compare hits from both ways for sample queries. Neither way matches Muhammad to Mohammed.
- **A short query falls back to a scan.** A query left with one or two characters after normalising has no trigram to look up. The limit: that query costs a read of each stored row.
- **A record sent again unchanged is skipped.** While the store has room, no new row is written for it.
- **In an accepted batch, a record that fails a check is listed with its reason.** The other records still load. A `null` item or a value of the wrong type is different: the whole request fails.
- **Production queries are shown, not run.** The page prints a SQL Server and an Elasticsearch form of your query. The demo contains neither system.

![The benchmark table comparing both ways](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/entity-search-ingest-tuning-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[ASP.NET Core API]
  A --> I[Ingest: check, normalise, store]
  A --> S[Search: index or scan]
  A --> B[Benchmark]
  I --> M[(Rows and trigram index in memory)]
  S --> M
  B --> S
```

## Stack

| Layer | Choice |
|---|---|
| Language and API | C# on .NET 8, ASP.NET Core minimal API |
| Index | Trigram posting lists written in the project |
| Page | One HTML file with its script inline |
| Store | In memory |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK.

```sh
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/entity-search-ingest-tuning-desk
dotnet test tests/SearchDesk.Tests
dotnet run --project src/SearchDesk.Api
```

Then open http://localhost:5000.

## Technical details

**Normalising.** The capitals A to Z are lower cased, many accented letters are folded to plain ones and punctuation is treated as a word break, so Al-Rashid and al rashid meet.

**Data.** The app generates 20,000 records at start and adds a few planted names. A record without an id gets one from its normalised name and country.

**Limits.** A query that is blank or longer than 100 characters is refused. A batch is 1 to 5,000 records, and the store holds 60,000 rows including replaced versions. A second benchmark is refused while one is running. Times on this small in memory store do not predict a real database.

**Privacy.** There is no sign-in, and other visitors can search the records you post. Do not post real names.

**Not included.** SQL Server, Elasticsearch, fuzzy or phonetic matching, sign-in and storage on disk.
