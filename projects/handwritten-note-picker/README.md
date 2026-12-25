# Handwritten note picker

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQL Server](https://img.shields.io/badge/SQL_Server-optional-CC2927)](https://www.microsoft.com/sql-server)

A sales team can write only so many notes by hand. This app picks the business customers
where a note should add the most, drafts the letter and checks it before approval. It also
shows, from past results, whether letters led to more meetings.

Every business, person and number is invented, and nothing is mailed.

![This week's list of accounts that should get a handwritten letter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/handwritten-note-picker/docs/main.webp)

## Try it

1. Start it as in Run it. Under **This week's list**, drag the **Letters we can send** slider. The list grows or shrinks. Open the line that says how many accounts were left out to read why.
2. Press **Write letter** on an account. A full letter appears, with a note saying who wrote it. With no model set up, that is a template.
3. Press **Approve for mailing**. The page answers "Passed every check. Queued for the pen."
4. Press **Add a risky line**, then **Approve for mailing** again. The page says "Not sent" and names each problem.
5. Press **Pass** on an account. It moves to the left out list and the next ones move up.

## What it does

| Part | What it does |
|---|---|
| This week's list | Ranks accounts by yearly value times the measured gain in meetings for that kind of account, with a small minimum |
| The letter | Drafts the note, lets a rep edit it, and checks it at approval |
| Did the letters work? | Compares meetings per 100 accounts, mailed against held back, with a 95% range |

Some accounts are left out with a reason: they asked not to be contacted, have an open
complaint, have no verified address, got a letter in the last 45 days, or spoke with a rep
in the last 5 days. About 20% of the accounts that would be picked are held back to compare
against. The choice comes from a hash of the week and the account, so reloading does not move
an account within the same week.

## How the AI is kept honest

- **The model writes one opening line and code writes the rest.** The greeting, the body, the closing and the signature come from a template for that kind of account. This holds for the drafted text only: a rep can edit any of it.
- **A drafted line that fails a check is dropped.** The template is used instead. When the dropped line has text, the page can show it with the reason. The checks are simple rules, so a claim worded another way can pass.
- **A rep's edit is checked too.** Approval runs the letter through the checks for length, names, a short list of offer words, some tracking phrases, some phrases that sound like reading from a file, digits that are not in the account note, and bracketed placeholders. An offer such as "half off" is not on the list and passes.
- **Weak evidence is labeled.** When the 95% range for a kind of account includes zero, the page does not say that letters add meetings. The range is a normal approximation, which is rough for small groups.

![A letter stopped at approval, with each problem named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/handwritten-note-picker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core minimal API]
  A --> S[(In-memory store or SQL Server)]
  A -->|optional| M[Model gateway]
  M --> C[Letter checks]
  A -->|approval| C
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core minimal API |
| Page | Plain HTML, CSS and JavaScript |
| Data | Seed data in memory, or SQL Server with stored procedures |
| AI | A chat endpoint you point it at, not needed to run |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Run this from the project folder.

```bash
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/NotePicker.Api   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to have a model write the opening line. Set the ConnectionStrings__Sql variable to
use SQL Server: the app creates its tables and procedures at startup. Run the tests with
`dotnet test tests/NotePicker.Tests`.

## Technical details

- **Privacy:** there is no sign-in. When a model is set up, the private note about the account is sent to it, along with the caller's forwarded address as a visitor id.
- **Nothing from your visit is stored.** Approvals and passes are held by the open page, so a reload clears them. The numbers of passed accounts are sent to the server in the address, where a log can keep them.
- **Past results:** the meeting counts are fixed, invented figures. The app does not record new outcomes.
- **Ranking:** a kind of account with no measured gain still gets a small score, so it can still be picked.
- **Limits:** draft requests are capped at 30 per one-minute window for the whole app, and an approval request at 8 KB. A letter may be at most 420 characters, not counting outer spaces.
- **SQL Server:** the ranking is also written as a stored procedure. A test compares it with the in-memory code, and is skipped unless `NOTEPICKER_SQL` is set.
- **Not included:** a CRM import or saved approvals.
