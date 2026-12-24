# Patient and Billing Migration Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-billing-migration-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A medical equipment provider cannot start on new software until its old patients, orders and
bills are moved over. This app tries the load first, explains each row it refuses, and can run
again after a failure without doubling the data.

**Live demo: [patient-billing-migration-pipeline-demo.tanglement.dev](https://patient-billing-migration-pipeline-demo.tanglement.dev)**

The providers, patients and amounts are invented.

![A dry run with row counts per file and the reject report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-billing-migration-pipeline/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Dry run**. The page says that nothing was written. The table shows what a load would add, and the **Reject report** says "260 rows refused" with the line, the column and the reason.
2. Press **Load, but fail part way**. The job stops after 2 batches. The line under the table says that 1000 of 7241 rows are in PostgreSQL.
3. Press **Load**. The first 1000 patients count as "Already there", the rest are added, and the database matches the export.
4. Tick **Use corrected export** and press **Load**. The repaired rows are added and 60 billing lines change. One row, a repeated patient, is still refused.
5. Press **Mark provider live**. In **Time to live, by segment**, the live count for Enterprise goes from 4 to 5.

## What it does

| Part of the page | What it does |
|---|---|
| Migration run | Dry run, load, a load that fails, and the comparison with the database |
| Reject report | The first 15 refused rows on the page, and the full list as CSV |
| Time to live, by segment | Median days from contract to live, split into three stages |
| Import contract | The columns and rules for the three files, with templates |
| Check your own rows | Checks rows that you paste, without storing them |

## Why it is built this way

- **A dry run uses the same code as a load.** It writes inside one database transaction and then rolls it back, so its counts are not an estimate. They hold until the data changes. It does record the date of the first dry run for the time report.
- **A failed load can be run again.** Rows are keyed by provider, file and the old system's id, with a hash of the content. A new run adds what is missing, updates what changed and skips the rest. It does not delete, so a row that disappears from a later export stays in the database.
- **A load ends with a comparison.** The app compares the number of rows and the billed total with the export. After the corrected export, loading the first export again gave the message "the database does not match this export". The comparison would miss two wrong amounts that cancel out.
- **Going live needs a matching load.** The server refuses to mark a provider live before one load has matched. An earlier match is enough. A later load that does not match does not take it away.

![The result of a second load after a failure, with the comparison line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-billing-migration-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|JSON| A[API in Program.cs]
  A --> P[Pipeline: batches and comparison]
  S[Sample exports] --> P
  P --> C[Contract: rules and row checks]
  A --> O[Onboarding: dates and time report]
  P --> D[(PostgreSQL)]
  O --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file with its own script |
| Service | C# on .NET 8, ASP.NET Core minimal API |
| Data | PostgreSQL through Npgsql |
| Tests | xUnit against a real PostgreSQL |

## Run it

Needs the .NET 8 SDK and a PostgreSQL server. Replace `user` and `password` with your own. The tests empty the tables they use, so give them a database without other data.

```bash
cd projects/patient-billing-migration-pipeline
createdb migration
DATABASE_URL=postgres://user:password@localhost:5432/migration dotnet test tests/Migration.Tests
DATABASE_URL=postgres://user:password@localhost:5432/migration dotnet run --project src/Migration.Api
```

The last command prints the address to open.

## Technical details

- **Privacy:** there is no sign-in, and visitors to the live demo share one database. Do not paste real patient rows. The check does not store them, but it does send them to the server.
- **Data:** two sample providers with generated exports, and eight earlier providers for the time report. The demo's calendar is fixed at 1 June 2026.
- **Batches:** a load commits 500 rows at a time, and one run goes at a time.
- **Limits:** the row check takes up to 20,000 characters and one file at a time, so it cannot tell if a patient or an order exists.
- **Tests:** they cover dry run against load, a new run after a failure, the corrected export, refusal reasons, commas inside quotes, and the rule for going live.
- **Not included:** a connection to an old system, file upload for a full export, and undo of a finished load.
