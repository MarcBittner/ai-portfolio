# A ship maintenance assistant that asks before it changes anything

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

Crews and shore teams want to ask for a record or a job change in plain words. This app answers
within each person's permissions, and a change waits until someone allowed to approve it does.

This demo is not hosted. Run it locally with the commands below. All data is invented.

![An answer with its tool call and the approval queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vessel-ops-agent-approval-desk/docs/main.webp)

## Try it

1. Leave **Signed in as** on Ben, the deckhand, and press **Which work orders are overdue**. The tool call is denied.
2. Switch to Ana, the chief engineer, and press it again. She gets the list. Press it once more and the answer comes from the cache.
3. Press **Complete WO-1003**. The job stays open. Press the approve button in the queue, and the job and the audit trail change.
4. In the release board choose ticket T8, enter 10 business days and press **Recalculate**. The plan ends after the target and the gate closes.

## What it does

| Part | What it does |
|---|---|
| Ask the agent | Plans tool calls for a plain request and shows each with its result |
| Approval queue | Approve or reject proposed changes, with an audit trail |
| Same tools over MCP | Runs the same tools for another assistant at `/mcp` |
| Release board | Ticket plan, critical path, a slip test and the evaluation cases |

## Why it is built this way

- **The agent proposes, a person approves.** The change tool adds an item to the queue. A person with write permission accepts or rejects it, and may be the one who asked.
- **Permission is checked where tools run.** The chat and the MCP route call the same function. The caller names the person, since there is no sign in. Without a name, the MCP route acts as Ben.
- **The planner is rules.** No language model is called. Model names, token counts and prices on screen are illustrations.
- **The release gate runs the evaluation cases.** It stays closed if the evaluation pass rate is under 90 percent or the plan ends after the target.

![The release board with the gate closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vessel-ops-agent-approval-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[Rule planner]
  M[MCP client] --> T[Permission check and tools]
  A --> T
  T --> S[(In-memory records)]
  T --> Q[Approval queue]
  Q -->|approved| S
```

## Stack

| Layer | Choice |
|---|---|
| Service | C# and ASP.NET Core minimal API |
| Page | One HTML file, with its script library kept in the repository and no build step |
| Data | In memory |
| Tests | xUnit, plus ten evaluation cases |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/vessel-ops-agent-approval-desk
dotnet test tests/VesselDesk.Tests
dotnet run --project src/VesselDesk.Api   # http://localhost:5000
```

## Technical details

- **Tools:** search records, run an overdue or expiring certificates report, and propose completing or deferring a job.
- **Cache:** read-only answers are kept by person, offline choice, wording and data version.
- **Clock:** the app uses a fixed date, so lateness does not move.
- **Not included:** a database, sign in, a real language model. Data is lost on restart.
