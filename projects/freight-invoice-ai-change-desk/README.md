# Freight billing change desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://freight-invoice-ai-change-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://dotnet.microsoft.com/languages/csharp)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)](https://dotnet.microsoft.com/apps/aspnet)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

An AI coding tool can quickly write a billing change that charges freight customers
wrongly. This desk tests each proposed change against the billing rules, shows the money
or query effect, and refuses to approve a change that fails a check.

**Live demo: [freight-invoice-ai-change-desk.demo.tanglement.ai](https://freight-invoice-ai-change-desk.demo.tanglement.ai)**

The invoices and rules are invented. The three drafts stand in for AI output and were written in advance.

![A proposed billing change, its code differences and the knowledge files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/freight-invoice-ai-change-desk/docs/main.webp)

## Try it

1. Press **Reset demo** if you have been here. On **Add the 18% fuel surcharge**, press **Run checks**. 2 of 3 checks fail, and all 40 sample invoices are billed wrongly, 247.64 too high in total. Press **Approve**. It is refused.
2. Press **Ask AI reviewer**. The panel shows the model's findings or a note. A note says `billing-rules.md` was not given to it. Tick **billing-rules.md** and ask again.
3. Press **Corrected change**, then **Run checks**, then **Approve**. A fix appears under **Knowledge files**. **Download SKILL.md** puts the ticked files into one instruction file for a coding tool.
4. Choose **Speed up the open invoices list** and press **Run checks**. The faster query would chase 10971.75 that should not be collected. **SQL sent to the database** shows the query.
5. Choose **Tidy up the detention charge** and press **Run checks**. It would lose 1380.00 of waiting-time charges. Press **Send back**.

## What it does

| Part | What it does |
|---|---|
| Work items | Three proposed changes |
| AI draft and Corrected change | Shows the chosen version's differences from the code in use today |
| Run checks | Runs three checks on the chosen version and states the effect |
| Knowledge files | The team's rules. You pick which files the reviewer gets |
| Ask AI reviewer | Asks a model which rules the draft breaks |
| Approve and Send back | Marks a passing version approved, or a change sent back. Send back does not undo an approval |

## How the AI is kept honest

- **Checks decide approval, the model does not.** On **Approve**, the server runs the checks again for that version and refuses it if one fails. Each change has only three checks.
- **Findings are filtered by rule ID.** A finding the server reads under an ID outside the ticked files is removed, and the panel says how many such findings there were. The server reads only lines in its own format, so a finding written another way is not filtered.
- **Each kept finding is set against the checks.** It is marked confirmed if a check for that rule fails, not confirmed if those checks pass, or as having no check. When the model's reply can be read, failing rules with no kept finding are named. "Confirmed" backs the rule, not the reason.
- **The code on screen comes from the files that are built.** The build compiles each version and also packs its source text into the app. The page compares that text with today's code, with Current, Draft and Fixed removed from class names.
- **A missing model does not stop the checks.** With no gateway set, an error status or a reply that is not the expected JSON, the panel tells you to rely on the checks. A reply that does not follow the line format gets a note that nothing was taken from it. The server may wait 60 seconds first.

![Check results for a proposed billing change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/freight-invoice-ai-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  C[Current, draft and fixed code] --> K[Checks]
  A --> K
  K -->|Entity Framework Core| D[(SQLite or SQL Server)]
  A -->|optional| M[Model gateway]
  R[Knowledge files] --> A
  M --> J[Compare findings with checks] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 8, ASP.NET Core, Entity Framework Core |
| Page | HTML, CSS and plain JavaScript |
| Data | SQLite in memory, or SQL Server when `BILLING_SQL` is set |
| AI | A chat completions gateway, if you set one, at `LLM_GATEWAY_URL` |
| Tests | xUnit, mostly through the API |

## Run it

Needs the .NET 8 SDK. Then open http://localhost:8080.

```bash
cd projects/freight-invoice-ai-change-desk
dotnet test tests/BillingDesk.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/BillingDesk.Api
```

For a model, set `LLM_GATEWAY_URL`.

## Technical details

- **Privacy:** there is no sign-in. A cookie holds a random id, and each id has its own decisions and verified fixes.
- **What the model gets from the page:** a fixed instruction, the ticked rules, the change request, the AI draft's code and, in a header, a random id.
- **Gateway:** the server calls `/v1/chat/completions` with no API key and no model name, so the gateway must need neither. Write its address with `http://` or `https://`.
- **Visitor limit:** decisions are held in memory for 1000 visitors. A new one pushes out an older one, whose decisions are lost. A restart clears them.
- **Tests:** `DeskTests.cs` tests the API and the checks. `ci.sh` runs it on SQLite and on SQL Server 2022.
- **Not included:** running code that a visitor or a model submits.
