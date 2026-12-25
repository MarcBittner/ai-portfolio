# Dataverse release gate: check a solution before it moves

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dataverse-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

A manufacturer is about to move a new Dynamics 365 and Power Platform solution into
production. A typed-in development address or a missing column can break it. This demo reviews
the release first, says what blocks it and why, and shows which users reach which records.

**Live demo: [dataverse-release-gate-demo.tanglement.dev](https://dataverse-release-gate-demo.tanglement.dev)**

The solutions, users and records are invented.

![A release blocked for production, with each finding and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataverse-release-gate/docs/main.webp)

## Try it

1. The page opens with **Release** set to "Field Service work orders 2.4" and **Target environment** set to "Prod". The verdict starts "Blocked for Prod: 7 blockers, 1 warning".
2. Press **Apply fix** on the ReserveParts row. The blocker count drops to 6.
3. Under "Who can reach which records", keep **User** on the field technician and **Table** on workorder, and set **Action** to "Write". Only the technician's own record is allowed, with the reason on each row.
4. Press **Write design record** for a review note with the decision and the open items.
5. Set **Release** to "Customer Service cases 3.0". One finding says the Copilot agent can quote a credit limit to anyone who asks.

## What it does

| Part | What it does |
|---|---|
| Release review | A verdict and a list of blockers and warnings, each with a fix |
| Who can reach which records | Applies the release's security roles to sample records |
| Design review record | Writes the decision and open items as Markdown |
| Solution manifest | The release as JSON, which you can edit and review again |

## Why it is built this way

- **The checks are code, not a model.** The same manifest and target give the same findings, and each comes from a named rule in the code. A fault no rule describes passes unseen.
- **You can break a release yourself.** Edit the manifest and press **Review edited manifest**. The manifest is a simplified shape made for this demo, not the Dataverse solution file.
- **The server keeps no release.** The page holds it and sends it when it asks for a review, a fix, a record or access. A reload loses your edits.
- **Access follows privilege depth.** Users, units and records are fixed in code, and sharing and teams are not considered.

![Which work orders one technician may change, with a reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dataverse-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page holds the manifest] --> A[ASP.NET Core API]
  A --> G[Release rules]
  A --> C[Access check]
  A --> R[Design record]
  S[Three sample releases] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, .NET 8, ASP.NET Core minimal API |
| Page | Plain HTML and JavaScript |
| Data | Sample releases written in code |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. The page is then at http://localhost:8080, unless `PORT` is set.

```bash
cd projects/dataverse-release-gate
dotnet test tests/ReleaseGate.Tests
dotnet run --project src/ReleaseGate
```

## Technical details

- **Privacy:** there is no sign-in and no database.
- **What is checked:** managed export, publisher prefix, connections, typed-in addresses and ids, environment values, plug-ins marked `sync` that call out, missing columns, alternate keys on listed tables, organization-wide delete, and the agent's data and hand-off.
- **Typed-in addresses:** only flow step values are searched, for `http://`, `https://` or an id written as a GUID with dashes. A production address is flagged too.
- **Apply fix:** the values it writes are stand-ins. For a missing column on a table that only the target has, the next review stops with an error.
- **Request size:** the server takes request bodies up to 64 KiB.
- **Tests:** 13 xUnit test cases cover the three samples, their fixes, privilege depth and the API.
- **Not included:** a connection to a Dataverse environment and solution layering analysis.
