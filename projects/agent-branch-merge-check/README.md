# Agent Branch Merge Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-branch-merge-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/aspnet/core/)

An engineer runs three coding agents at once. Each branch is right, each test is green, and the merge has
no conflict. Together they still send a refill that one ticket wanted to hold. This app merges the branches,
runs the code, and shows the decisions that changed only because of the merge.

**Live demo: [agent-branch-merge-check-demo.tanglement.dev](https://agent-branch-merge-check-demo.tanglement.dev)**

The clinic rules, tickets and code are invented and are no medical advice.

![Three green branches that must not be merged together yet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-branch-merge-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says **Every test is green. Do not merge** all three yet: 12 of 486 tried cases get a decision that no ticket asked for, and in 8 more two tickets disagree.
2. Press **Go to the choice you have to make**. One ticket wants to ship a bridge supply, another wants to book a visit. Choose `BookVisit`.
3. Press **Ask for a repair**. One line of the merged file changes, and the page says **All three branches can go in together.**
4. Press **Edit the merged file**, change `365` in the condition with `DaysLeft` to 400, and press **Check my edit**. The ten tests stay green, but the page reports cases that go against your own choice.
5. Press **Copy the tests**. You get two xUnit tests that fail on the plain merge.

## What it does

| Part | What it does |
|---|---|
| What each agent was asked and what it did | Ticket, tests alone and after the merge, and the decisions each branch changes |
| Decisions the merge changed | One example per kind of case: before, each branch alone, merged, and the line that decides |
| The merged file | Ask for a repair, edit it yourself, or copy instructions for your agent |
| Which branches fit together | Each pair merged on its own, so you know what can go in today |
| Use your own branches | Two or three versions of one C# file, with tickets and tests |

## How the AI is kept honest

- **Green tests are not taken as proof.** `Checker.cs` runs base, branches and merge on the same cases. If one branch changes a decision, the merge must give that answer. Limit: only the tried cases are compared.
- **The cases come from the code.** `Cases.cs` takes the limits compared with an input, and the values next to them. Limit: over 20,000 combinations it tries a fixed sample, and the page says so.
- **A disagreement between tickets goes to a person.** The app asks for no repair until you have chosen. Limit: it sees that decisions differ, not which one is good care.
- **A model's repair has to pass the same check.** `Repair.cs` shows the file only if it builds, the tests pass and no finding is open. Otherwise the sample falls back to a prepared repair, and the page says which one you see. Limit: your own code has no prepared repair.
- **Text that looks like a patient is refused first.** `PatientData.cs` stops on social security numbers, email addresses, phone numbers, birth dates and record numbers before code is run or sent to a model. Limit: it does not recognise names.

![Both kinds of cases settled, and the line that the repair changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-branch-merge-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files and choices] --> A[ASP.NET Core API]
  A --> P[PatientData: refuse]
  P --> M[TextMerge: three-way]
  M --> C[Compiler: Roslyn and allowed types]
  C --> R[Runner: child process]
  R --> K[Checker: rule and findings]
  K --> B
  A --> F[Repair]
  F -->|optional| L[Language model]
  L --> K
```

## Stack

| Layer | Choice |
|---|---|
| API and page | C# on .NET 8, ASP.NET Core, Razor Pages, Swashbuckle |
| Building the branches | The C# compiler as a library (`Microsoft.CodeAnalysis.CSharp`) |
| Screen | JavaScript and CSS without a framework |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/agent-branch-merge-check
dotnet test tests/BranchMerge.Tests
dotnet run --project src/BranchMerge.Api --urls http://localhost:8080
```

## Technical details

- **Privacy:** the server stores no file. The browser keeps your files and choices and sends them with each check, so a restart loses nothing.
- **Running foreign code:** only listed types are allowed, so files, network, threads, clock and reflection are refused at build time. The code then runs in a child process with a memory limit and 8 seconds. This is a guard for a demo, not a hardened sandbox.
- **Limits:** one file, two or three branches, 20,000 characters and 600 lines each. The method must be public and static and take a record or plain values. One check runs at a time.
- **Model:** set `LLM_GATEWAY_URL` to an address that speaks the OpenAI chat format, with `LLM_API_KEY` and `LLM_MODEL` if it needs them.
- **API:** `POST /api/check` gives the same report to a script. The description is under `/swagger`.
- **Tests:** the counts for the sample were worked out by hand.
- **Not included:** a link to a repository, code that needs a database, more than one file, and sign-in.
