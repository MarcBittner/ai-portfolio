# Automated underwriting

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://underwriting.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927?logo=microsoftsqlserver&logoColor=white)
![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)

A lender has to answer a loan application quickly and be able to say why. This app gathers
the applicant's data, applies the lending rules, gives a decision with its reasons, and sends
unclear cases to a person.

**Live demo: [underwriting.demo.tanglement.ai](https://underwriting.demo.tanglement.ai)**

All applicants and data are invented, and the three data providers are fakes.

![Sample applicants on the left and a decision trace on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auto-underwriting/docs/main.webp)

## Try it

1. Press **Reset demo data**, then **Clean file**. It is approved, and the decision trace shows the data pulled and each rule.
2. Press **Too much debt**. It is declined, with the reason the applicant would be given. Press **Replay this decision** and the trace reports a match.
3. Below that, fill in why the decline should be overturned and press **Request override**. Change **Acting as** to another name, press **Claim next case**, write a reason and press **Approve**.
4. Press **Credit bureau down**. A case appears in the review queue instead of a decision. Press **Claim next case** and decide it.

The demo is shared with other visitors.

## What it does

| Part | What it does |
|---|---|
| Submit a loan application | Submits a sample applicant at one click, or the made-up one you type |
| Decision trace | Shows the data pulls, the facts, each rule and the result |
| Claim next case | Claims an open case for the acting reviewer, picked by due time, passing over cases that wait for information |
| Request override | Opens a second look at an application the rules declined |
| Reset demo data | Clears applications, cases and the audit log, and restores the providers |

The page also has provider switches, an audit log and the rules.

## Why it is built this way

- **Rules are data with a version.** Each decision stores its inputs, data pulls, rule version and result, and a replay runs the rules again and compares. The limit: a replay does not pull the data again.
- **A failed data pull goes to a person.** The case is referred even if another rule fails. The limit: a file with no credit score is not a failed pull, and it can still be declined if a different rule fails.
- **Doubt about identity blocks an automatic decline.** An identity mismatch or fraud alert refers the case, since the credit data may be someone else's. So does a failed debt ratio when stated and verified income differ by more than about 20% of the stated figure. The limit: this rests on what the providers report.
- **Overturning a decline takes two reviewer names.** The one who asks cannot approve, and only an application the rules declined can be reopened. The limit: the name picker stands in for sign-on, so one visitor can play both.
- **The Social Security number field is not kept in full.** The app keeps its last four digits and keyed hashes. The limit: the name box is screened for only some ways of typing a number, so an oddly spaced one gets through and is stored with the name.

![A review case that needs a second reviewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/auto-underwriting/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[ASP.NET Core API]
  A --> P[Three fake data providers]
  A --> R[Rules engine library]
  A --> W[Review workflow]
  A --> S[(SQL Server or in-memory store)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular |
| API | C#, ASP.NET Core minimal API on .NET 8 |
| Rules and review | A C# library targeting .NET Standard 2.0 and .NET Framework 4.8 |
| Data | SQL Server through stored procedures, or memory |
| Tests | xUnit |

## Run it

Needs Node and a current .NET 8 SDK; version 8.0.134 fails to compile one file. This
runs with the in-memory store. Then open port 5000.

```bash
cd projects/auto-underwriting/web
npm ci
npm run build
cd ..
dotnet test tests/Underwriting.Tests
Demo__Enabled=true ASPNETCORE_WEBROOT=../../web/dist/web/browser \
  dotnet run --project src/Underwriting.Api
```

For SQL Server, set `Store__Kind=sqlserver`, `ConnectionStrings__Sql` and `Pii__Pepper` (32
characters or more). The HTTP routes are listed in [docs/api.md](docs/api.md).

## Technical details

- **Privacy:** the demo accepts only Social Security numbers that start with 9.
- **Providers:** they are called together, each attempt with a time limit, with retries and a circuit breaker.
- **Money:** amounts are whole cents, ratios are `decimal` to four places, and the monthly payment rounds up.
- **Retries:** sending the same application again with the same key returns the first one; a changed loan amount or term under that key is refused.
- **Review:** a claim lasts 5 minutes by default. A case is due in 4 hours after a failed pull, 8 for conflicting data and 24 otherwise.
- **Limits:** by default the demo stores at most 500 applications. With the demo off, nobody can submit or review, because there is no real sign-in.
- **Tests:** 251 pass without a database, on the in-memory store. The SQL Server runs need `UNDERWRITING_SQL`.
- **Not included:** real providers, adverse action notices, compliance review.
