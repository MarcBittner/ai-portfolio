# Pump History Upload Service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pump-history-upload-service-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core on .NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An insulin pump sends its history to a web service, and a care team reads a report made from
it. The same records may arrive twice, a block can go missing, and new pump software can change
the format. This service stores each record once, says what is missing, and sets aside a batch
it cannot read.

**Live demo: [pump-history-upload-service-demo.tanglement.dev](https://pump-history-upload-service-demo.tanglement.dev)**

All patients, pumps and readings are invented.

![The upload queue above the care team report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-history-upload-service/docs/main.webp)

## Try it

1. Press **Reset**, then **Upload from pump**. The queue shows 292 new records, and the report shows time in range.
2. Press **Upload from pump** again. The new row has 0 new records and 292 already stored. The report stays the same.
3. Set **Patient** to `patient-102` and **Batch** to **History with a missing block**, then upload. The report warns that 60 records are missing. Send **Full day of history** for the same patient and the warning goes away.
4. Choose `patient-103` and **New firmware, mixed units**, then upload. The row reads "Dead letter" and names record 147.
5. Press **Deploy parser v2**, then **Replay** on that row. The same upload is processed and its report appears.

## What it does

| Part of the page | What it is for |
|---|---|
| Send an upload | Pick a patient and a sample batch, and send it as the pump would |
| Upload queue | New, already stored and changed records for each upload, and why a batch was held |
| Care team report | Time in range, missing records, bolus insulin units and a chart of the last day |

## Why it is built this way

- **Sending history again adds no copies.** A record is known by its pump serial and sequence number, and the database allows one row for each pair. A pump that restarts its numbering would look like changed records, and a person would have to sort that out.
- **A changed record does not replace the stored one.** The upload is marked for review and the first value stays. Other new records in that upload are still stored. There is no screen to accept the new value.
- **An unreadable record holds back its whole batch.** Half a day of history would look complete when it is not. The cost is that good records in the batch wait until someone fixes the parser and replays it.
- **Low coverage hides the percentages.** Below 70 percent of the expected sensor readings, the report gives no time in range. A gap at the very start or end of a pump's history is not listed as missing, because there is no record on the far side of it.

![A batch held as a dead letter because parser v1 cannot read its units](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-history-upload-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Pump or sample page] --> A[REST API]
  A -->|upload document| L[(LiteDB)]
  A -->|queued row| Q[(PostgreSQL)]
  W[Background worker] -->|claims next upload| Q
  L --> W
  W -->|records, in one transaction| Q
  Q --> R[Care team report]
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core on .NET 8 |
| Queue and records | PostgreSQL through Npgsql |
| Upload documents | LiteDB, an embedded document database |
| API page | Swashbuckle, served at `/swagger` |
| Tests | xUnit against a real PostgreSQL |

## Run it

Needs the .NET 8 SDK and an empty PostgreSQL database.

```bash
cd projects/pump-history-upload-service
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
export ASPNETCORE_URLS=http://127.0.0.1:8080
dotnet test tests/PumpHistory.Tests
dotnet run --project src/PumpHistory.Api
```

Then open http://127.0.0.1:8080. The service clears its tables at each start unless `KeepData` is `true`. The tests clear them too.

## Technical details

- **Privacy:** there is no sign-in, and the service does not record who asked. Started as above, it writes the address of each request to its console log, with the patient ID if the address holds one. Visitors share the data, so use only the samples.
- **Queue:** a table claimed with `FOR UPDATE SKIP LOCKED` stands in for a message bus. A pump's later upload waits while an earlier one is queued.
- **Documents:** the event records are kept as sent, including fields the parser does not know. Unknown fields outside the records are dropped.
- **Limits:** an upload holds 1 to 2,000 records, and the demo holds 100 uploads. A glucose reading outside 20 to 600 is treated as unreadable.
- **Data:** the samples come from code and are dated to the day before.
- **Tests:** `docs/design.md` lists eight requirements. One test fails if a requirement has no test, or if a test names a requirement that is not listed.
- **Not included:** patient consent, a real message bus and the pump's own transfer protocol. **Deploy parser v2** only switches on a rule already in the code. `deploy/chart` is a Helm chart that the demo does not use. This is not a medical device.
