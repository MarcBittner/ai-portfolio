# Care Worklist Query Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://care-worklist-query-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![Entity Framework Core](https://img.shields.io/badge/Entity_Framework_Core-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/ef/core/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A coding agent rewrites the query behind a clinic's daily list. The code is shorter and faster, and some
patients are gone from the list. This app runs the old and the new code on the same patients, shows who is
missing, and says what those patients have in common, before anyone approves the change.

**Live demo: [care-worklist-query-review-demo.tanglement.dev](https://care-worklist-query-review-demo.tanglement.dev)**

All patients, results and agent attempts are invented.

![A faster query that loses 78 lab orders, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-worklist-query-review/docs/screenshot.png)

## Try it

1. Read the verdict. The change sends 1 query instead of 612, and 78 of 220 lab orders are gone.
2. Press **Keep as a test** on each of the three reasons. The tests fail, as they should.
3. Press **Get the next attempt**. Without a model you get the prepared second attempt. Paused members are back, and the kept test for results older than 30 days still fails.
4. Press it again. All kept tests pass and the verdict is **Can merge**. **Show as xUnit tests** gives you the file.
5. Open **Refills that run out this week**. The list is right, and the change still goes back: it sends 575 queries where one was enough.

## What it does

| Part | What it does |
|---|---|
| Verdict | One of four words, with the findings behind it |
| What the changed rows have in common | Names the facts that missing, new or changed rows share, and lets you keep one as a test or mark it as intended |
| What it costs the database | Compares the queries sent and rows fetched, for the whole clinic and for half of it |
| Tests you kept | Runs each kept example alone in a small database, and writes the tests as xUnit code |
| Back to the agent | Writes the brief for the agent and gets its next attempt |
| The code | Takes your own C# for both sides, and shows the SQL that EF Core writes |

## How the AI is kept honest

- **An attempt is judged by running it.** The agent's text about its change is not read. The verdict comes from the two lists and the database counters, on this invented data only: a case that is not in the data is not seen.
- **A reason must separate the rows.** A fact counts only if at least three changed rows share it and no unchanged row has it. Rows without such a fact are counted and named as unexplained.
- **Slow code is found by growth.** The code runs on the clinic and on half of it. If the number of queries grows and is higher than today, the change goes back.
- **The brief carries no patient row.** It holds counts and shared facts, and a test looks for patient names in it. Code that you paste yourself is sent as it is when a model is connected.
- **A model's code passes the same gate.** It is compiled and checked before it replaces yours. If that fails, or no model is set, you get the prepared attempt, and the page says so.

![The second attempt: one kept test still fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-worklist-query-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Razor Page] -->|both methods and kept tests| G[Syntax and member check]
  G --> C[C# compiler]
  C --> R[EF Core on SQLite: whole clinic, half, kept examples]
  R --> D[Row comparison, shared facts, counters]
  D -->|verdict and brief| P
  D -->|brief| M[Optional language model]
  M -->|next attempt| G
```

## Stack

| Layer | Choice |
|---|---|
| App | C# on .NET 8, ASP.NET Core with Razor Pages |
| Data | Entity Framework Core on in-memory SQLite, with the SQL Server provider for its SQL text |
| Compiler | Microsoft.CodeAnalysis |
| Page | JavaScript without a framework |
| Tests | xUnit |

## Run it

Needs Docker.

```bash
docker build -t care-worklist-query-review .
docker run -p 8080:8080 care-worklist-query-review
```

Then open http://localhost:8080. The tests need the .NET 8 SDK:

```bash
dotnet test tests/QueryReview.Tests
```

## Technical details

- **Pasted code:** only listed syntax and members pass, such as queries, `foreach` and `if`. Files, network, raw SQL, writes and other loops are refused with the line number. A run stops after 6 seconds or too much memory. The database is read-only.
- **SQL Server:** none runs here. The page shows the text EF Core writes for it. Counts and index use come from SQLite and can differ there.
- **Model:** `LLM_GATEWAY_URL` points to a chat completions address. `LLM_MODEL` and `LLM_API_KEY` are optional. Calls stop at 150 a day.
- **Privacy:** your code and kept tests stay in your browser. The server runs them and stores nothing. Reviews run one at a time.
- **Tests:** the rule for the lab list is worked out from the patients without EF Core and compared with the review. The written xUnit file is compiled and run against a bad and a good attempt.
- **Limits:** three lists with fixed row types, 900 patients and 4,000 characters of code for each side.
- **Not included:** sign-in, a pull request connection, reading a whole repository.
