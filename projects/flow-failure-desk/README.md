# Flow Failure Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flow-failure-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)

A support team looks after automated flows for several customers. A flow is a small program
that passes work between systems, such as sending approved invoices to accounting. When one
stops, pressing resubmit can make it worse. This desk shows why each run failed, tries the
fix on a copy, and only then lets it go live.

**Live demo: [flow-failure-desk.demo.tanglement.ai](https://flow-failure-desk.demo.tanglement.ai)**

All customers, flows and runs are invented, and the environments are simulated.

![Five open cases, and the cause, fix and checks for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flow-failure-desk/docs/main.webp)

## Try it

1. Under **Open support cases**, press the case for **Approved invoice to accounting**. You see the failed step, the cause, who fixes it, and two errors under **Flow checks on the current version**.
2. Press **Resubmit as it is**. All 3 runs fail again, and 3 duplicate rows are written.
3. Press **Apply fix in Test**. The lines that change in the flow are shown in red and green.
4. Press **Replay failed runs**. All 3 runs succeed, with no duplicate rows.
5. Press **Promote to Production**. You get a release note, and a customer update that is drafted but not sent.

## What it does

| Part | What it does |
|---|---|
| Open support cases | Five cases, the longest open first |
| Failed step | The step, the error code and the message from the run |
| Flow checks | Errors that block a release, and warnings that do not |
| Change made in Test | The changed lines, or the setting that has to change instead |
| Replay in Test with the fix | Every step of every failed run, with its result |
| Release note | What changed, what was verified, and any manual step |

## Why it is built this way

- **The errors come from running the flow.** `Runner.cs` walks the flow definition step by step against a simulated environment. Change either one and the result changes.
- **A retry alone is not enough.** The invoice flow writes a row before the call that fails. The fix adds a retry, and also updates the row by invoice number instead of creating a second one. A test shows that the retry alone still duplicates.
- **The server decides on promotion.** One blocking check, one failed replay or one duplicate row refuses it, with the reasons listed.
- **Some causes are not in the flow.** An expired connection or a missing permission is fixed in the environment. The release note lists that as a manual step.
- **The fix is made on a copy.** The flow and its environment are copied before a fix is applied. A test checks that the live environment of one case stays as it was. It does not check the live flow.

![The changed lines of the flow, and the replay in which all three runs succeed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flow-failure-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[ASP.NET Core API]
  A --> C[Cases: flow, environment, failed runs]
  C -->|copy with the fix| R[Flow runner]
  C -->|as it is| R
  R --> G[Promotion gate]
  K[Flow checks] --> G
  G -->|note, or blockers| B
```

## Stack

| Layer | Choice |
|---|---|
| API | C# on .NET 8, ASP.NET Core minimal API |
| Flow definitions | JSON objects built in C# with `System.Text.Json`, not read from files |
| Page | one HTML file with no build step |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. There is no database.

```bash
dotnet test tests/FlowDesk.Tests
PORT=8080 dotnet run --project src/FlowDesk.Api
```

## Technical details

- **Five causes:** an API that limits its callers (429), an expired connection (401), a missing table permission (403), a renamed list column (400), and an agent that gets no reply when an order is not found (404).
- **No model runs here.** The causes are rules keyed to the error code, and the customer update is a fixed text filled in from the case.
- **The flow format:** triggers, actions, `runAfter` and `retryPolicy`, in the shape Power Automate uses. The runner models the operations that fail in these cases, and treats the rest as done.
- **Privacy:** nothing is stored. Each click is worked out from the fixed sample cases, so visitors never see each other.
- **Data:** `src/FlowDesk.Api/Cases.cs` holds every customer, flow and run.
- **Tests:** they check that every case fails as reported, passes with its fix, and cannot be promoted without it.
- **Not included:** sign-in, a link to a real tenant, and sending.
