# Aid Slice Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aid-slice-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A student aid office is replacing its old DB2 system one function at a time, while colleges keep
using it. This app decides when one function may move to the new service. After the move, it shows
whether the office can still go back without losing a student's record.

**Live demo: [aid-slice-cutover-desk-demo.tanglement.dev](https://aid-slice-cutover-desk-demo.tanglement.dev)**

All students, colleges and amounts are invented.

![The switch decision with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aid-slice-cutover-desk/docs/screenshot.png)

## Try it

Press **Reset sample data** first: visitors share it.

1. The page says **Not yet**: 6 of 48 requests get a different answer from the new service. Press **Match the old rule**. The traffic is replayed, all 48 agree, and the page says **Ready to switch**.
2. Press **Switch writes to the new service**. The question changes to whether you can still go back.
3. Press **Save certification**. The form is set to a withdrawal and to a relay that stops before sending. The payment run, which still reads DB2, would now pay $1,600.00 too much.
4. Press **Switch back to the old system**. It is refused, and the message names the student and the values that would be lost.
5. Press **Restart the relay**. The change arrives, the amounts agree, and the page says **Way back is open**.

Then save again with **Status** Certified, **Credits** 7.5 and **Relay failure** None. The old column holds whole numbers only, so the way back closes again.

## What it does

| Part | What it does |
|---|---|
| Verdict | The checks for the next switch, and what the payment run would pay now |
| Same request, two answers | Compares both systems, explains each difference, and lets policy accept it |
| Certify a student, and break the relay | Saves a real change and stops the relay at one of three points |
| The same students in both databases | Row by row state, with the DB2 bytes. **Run old job ADJ041 by hand** changes DB2 directly |
| What happened | Each save, delivery, repeat and refusal |
| Could your own slice go back? | The same check on rows you paste or open as CSV |

## Why it is built this way

- **Enough traffic is not the right traffic.** The switch needs 40 compared requests and 3 of every kind. Replay **Ordinary week** and it fails, because no withdrawal was seen. A changed rule discards the earlier comparisons.
- **A crash cannot lose a change.** The row and its outbound change are saved in one transaction. The relay sends from there, and may send twice. The receiver remembers what it applied and skips repeats.
- **An empty queue is not proof.** The way back depends on comparing rows, not on queue length. That is how the old job's direct change to DB2 is found. The relay will not overwrite it, and a person chooses which value to keep.
- **One bad value does not block the rest.** A change that DB2 cannot hold is parked. Other students' changes continue, and a later valid version replaces it.
- **Developers do not decide what is paid.** Only the policy role can accept a different amount. Only the release role can switch, and a college can certify only its own students. The API checks this on signed tokens.

![A refused switch back, with the stopped relay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aid-slice-cutover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> F[ASP.NET Core facade]
  F -->|old side owns| O[(DB2 stand-in and outbox)]
  F -->|new side owns| N[(SQL Server stand-in and outbox)]
  O <--> R[Relay and partitioned event log]
  N <--> R
  O --> C[Row comparison]
  N --> C
  C --> G[Switch gate]
  G --> F
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, .NET 8, ASP.NET Core minimal API, JWT bearer tokens |
| Data | Three SQLite files: old side, new side, event log |
| Page | TypeScript, React 18, Vite |
| Tests | xUnit, Vitest |

## Run it

Needs Docker. Tests need the .NET 8 SDK and Node 22.

```bash
docker build -t aid-slice-cutover-desk .
docker run --rm -p 8080:8080 aid-slice-cutover-desk   # http://localhost:8080
dotnet test tests/SliceCutover.Tests
(cd web && npm ci && npm test)
```

## Technical details

- **Stand-ins:** there is no DB2, SQL Server or Kafka server here. The two databases are separate files that share no transaction. The old side stores packed decimals, big-endian integers and EBCDIC text (CCSID 37). The event log has three partitions chosen by student, and committed offsets.
- **Sign-in:** `Access.cs` issues 15-minute tokens for any role, in place of an OpenID Connect provider.
- **Two visitors:** saving needs the row version you saw, and switching needs the current ownership number. Otherwise the API answers 409.
- **Restart:** a restart on the same disk keeps the state and delivers what was waiting. A new disk gets the sample.
- **Privacy:** pasted rows are checked in memory and never stored. Saved notes are visible to all until a reset.
- **Limits:** one process and one lock. Several instances would need the ownership check inside each transaction. Own rows: 2,000 per side and 1 MB per request.
- **Tests:** award amounts, DB2 bytes, relay stops, parallel writers, roles and damaged files.
- **Not included:** the payment run itself, and moving the read side.
