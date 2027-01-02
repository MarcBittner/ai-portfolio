# Which new column is the old one?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://renamed-column-repeat-proof-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 10](https://img.shields.io/badge/.NET-10-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A lab changed its file overnight. One date column is gone and two new ones came. This page shows which
one is the old column, using results the lab had already sent before.

**Live demo: [renamed-column-repeat-proof-demo.tanglement.dev](https://renamed-column-repeat-proof-demo.tanglement.dev)**

Clinic records, partners, patients, engineers and all figures are made up. No real patient data.

![Three incoming files, one held, with the two new date columns to choose from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renamed-column-repeat-proof/docs/screenshot.png)

## Try it

1. Read the first screen. Two files are loaded. The lab file is held, and `REPORT_DT` is preselected because its name is closest to the missing `RESULT_DT`.
2. Press **Compare with what we already have**. `COLLECT_DT` matches our records in 61 of 62 repeated results, `REPORT_DT` in 14. With `REPORT_DT`, 20 patients would show an older result as their newest.
3. Press **Load the lab's file**. The server refuses and names three rows that speak against `REPORT_DT`.
4. Choose **COLLECT_DT** and press **Load the lab's file** again. 58 results are added and 62 updated. One changed line of the settings file appears, with **Download lab.json**.

**Show me how (4 steps)** walks through the same. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Three files | Shows which are loaded and which is held |
| Comparison and load | Counts each candidate column, then loads the whole file or nothing |
| Settings change | Writes the next version of the lab's JSON with who, when and the counts |
| How often is this right? | Three ways of checking over 120 made-up file changes |

## Why it is built this way

- **The repeated rows are the proof.** A lab sends a result as preliminary and later as final, so part of today's file is already in our records. No one has to know the right column beforehand.
- **Only rows that can tell are counted.** A row where both dates are the same proves nothing. A column needs 20 such rows and 95 percent agreement, and no other column may pass. Both limits are this demo's own choice. Rows marked corrected are counted apart.
- **Every loaded column is tested every morning.** A column can keep its name and type and change its meaning. A check of names and types passes it.
- **The key is never guessed.** With new record numbers nothing repeats, so the file is held. Rows are never matched on patient and date.
- **Each partner is one JSON file.** One program reads all three, and a test searches the code for their names.

The count, with the truth written down by the generator before the checker saw a file:

| Way of checking | Wrong column loaded | Stopped though it could be settled |
|---|---|---|
| Check of names and types | 48 | 36 |
| Same, plus closest name | 61 | 14 |
| Repeated rows | 1 | 0 |

The one mistake is a column whose new meaning differs in too few rows to fall under 95 percent. The repeated-row way is no better than the plain check on extra columns, new column order and files with too few rows. All files are made up.

![The comparison result, the refused column and the changed settings line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renamed-column-repeat-proof/docs/detail.png)

## Who runs it this way

- [Azure Data Factory metadata-driven copy](https://learn.microsoft.com/en-us/azure/data-factory/copy-data-tool-metadata-driven): one control table, one row per object, and a `CopyActivitySettings` column that defines column mapping.
- [Its column mapping](https://learn.microsoft.com/en-us/azure/data-factory/copy-activity-schema-and-type-mapping): a `TabularTranslator` with source and sink names. The settings files here use that shape. It was not run on Azure.
- [Validate schema](https://learn.microsoft.com/en-us/azure/data-factory/data-flow-source) stops a run when the incoming data does not match. That is the first check in the table above, and this demo keeps it.
- The [HL7 observation segment](https://hl7.eu/refactored/segOBR.html) keeps the clinically relevant time of a test apart from the time the result was reported.
- [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core): .NET 10 is supported until November 14, 2028.

Only the last page opened from the build machine; the others were read as search excerpts. The comparison with repeated rows is this demo's own addition.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core minimal API]
  J[One JSON file per partner] --> A
  S[Seed files: records held, today's files] --> A
  A --> C[Comparison]
  A --> L[Loader]
  A --> N[Count of 120 changes]
  G[Generator with fixed seeds] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Code | C# on .NET 10, ASP.NET Core minimal API |
| Page | Plain HTML, CSS and JavaScript |
| Data | CSV and JSON files |
| Tests and container | xUnit, Docker |

## Run it

Needs the .NET 10 SDK. The page is then at `http://localhost:8080`.

```bash
cd projects/renamed-column-repeat-proof
dotnet test tests/ColumnProof.Tests
dotnet run --project src/ColumnProof -c Release
```

## Technical details

- **Privacy:** no sign-in, no uploads, nothing a visitor does is stored. The load state travels with the request.
- **Limits:** the files are simple CSV without quoted commas, and a request body is capped at 4 KB.
- **Data and tests:** `tools/Generator` writes every file from fixed seeds. xUnit tests cover the rule.
- **Assumption:** partners send some records again with the same number.
- **Left out:** a team board, charts, uploads and a model. None is needed to answer the one question.
- **Main choice:** evidence from repeated rows. Not taken: closest column name, which loaded more wrong columns here.
- **Ten times the size:** records move into a database and the comparison reads only the repeated keys.
- **At work (a plan, not run):** Azure Functions started by the arriving file, Azure SQL for records, Entra ID for sign-in.
- **Data held and duties:** invented data in memory. Real patient files bring health data duties to check first; none is claimed as met.
