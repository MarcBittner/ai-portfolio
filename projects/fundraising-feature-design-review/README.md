# Fundraising feature design review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fundraising-feature-design-review-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)](https://learn.microsoft.com/aspnet/core/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A nonprofit wants donors to give every month. Getting that wrong can charge a donor twice.
This app walks the work before release: review the design document, review the first code
change with a reason on each comment, then run the donation logic and watch what repeats do.

**Live demo: [fundraising-feature-design-review-demo.tanglement.ai](https://fundraising-feature-design-review-demo.tanglement.ai)**

All donors and amounts are invented.

![The design review with its findings on the first draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fundraising-feature-design-review/docs/main.webp)

## Try it

1. The first draft is already in the box. Press **Review this doc**. Seven findings appear, two of them marked as blockers.
2. Press **Load revision**, then **Review this doc**. Round 2 is approved and shows 7 resolved.
3. Under Code review that teaches, press **Review this code**. Four comments appear, each with a line number, why it matters and what to try.
4. Press **Donate pressed 3 times, no key**, then **Donate pressed 3 times, with a key**. The first charges Ana three times, the second once.
5. Press **Make schedule**. A pledge of $100.00 over 3 months splits into 33.34, 33.33 and 33.33.

## What it does

| Part | What it does |
|---|---|
| Design doc review | Checks an edited or pasted document against seven written rules |
| Code review | Matches four patterns in a pull request and explains each comment |
| Donation runs | Repeated presses without a key, with a key, and many donors submitting twice |
| Pledge schedule | Splits a pledge into monthly installments |

## Why it is built this way

- **Findings come from written rules, not a model.** The same text gets the same findings. The rules only look for certain text anywhere in the document, even inside longer words, so a page of keywords with no design is approved.
- **Each code comment explains itself.** A comment carries the reason and a suggested fix. The four patterns are plain text matches: they can fire on a comment or an ordinary string.
- **One submission key records one gift.** Inside a write transaction the code looks the key up first, so a repeat of the same donor and amount with the same key returns the first gift. A unique index on the key backs this up. The same key with another donor or amount is an error. A request with no key gets no such protection.
- **Money is stored as whole cents.** A pledge is divided in cents and the remainder goes to the earliest months, so the installments add up to the pledge.

![A repeated donation with and without a submission key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fundraising-feature-design-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] -->|JSON| A[ASP.NET Core API]
  A --> R[Reviews: document and code rules]
  A --> S[Scenarios]
  S --> G[GiftStore]
  G --> D[(SQLite, a new file per run)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, ASP.NET Core minimal API |
| Store | SQLite through `Microsoft.Data.Sqlite` |
| Screen | One plain HTML page |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/fundraising-feature-design-review
dotnet test tests/FundDesk.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/FundDesk.Api
```

Then open http://localhost:8080 in a browser. A `Dockerfile` is included.

## Technical details

- **Routes:** the main ones are below. The page also fetches the sample documents and the sample code.

| Route | Does |
|---|---|
| `POST /api/scenarios/{name}` | `retry-unprotected`, `retry-protected`, `rush` |
| `GET /api/pledge?cents=&count=` | Installment schedule, 1 to 120 months |
| `POST /api/design/review` | Reviews a design document |
| `POST /api/code/review` | Reviews a code snippet |
| `GET /health` | Health check |

- **The rush run:** a parallel loop submits for 40 donors, then a second loop submits again with the same keys. The two submits of one donor do not overlap.
- **SQLite:** it keeps the demo free of a database server. No payment provider is called, so "charged" means a gift row was written.
- **Privacy:** there is no sign-in. The review routes do not save what you paste.
- **Not included:** a recurring charge job, payment handling, or donor accounts.
