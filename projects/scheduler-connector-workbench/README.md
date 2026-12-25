# Scheduler connector workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scheduler-connector-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A job scheduler starts work in other systems every night. When the reply to that start is
lost, someone has to know whether the work ran once, twice or not at all. This app runs a
job through one connector engine and, beside it, through a quick script.

**Live demo: [scheduler-connector-workbench-demo.tanglement.dev](https://scheduler-connector-workbench-demo.tanglement.dev)**

The customers, numbers and target systems are invented or simulated.

![One job run two ways after a lost reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scheduler-connector-workbench/docs/main.webp)

## Try it

1. Open the page. Under "Run one job" a Snowflake statement has already run with the reply lost. The quick script started 2 runs and loaded 24,960 rows. The engine started 1 and loaded 12,480.
2. Set **Target system** to "Databricks job run" and **What goes wrong** to "The job never finishes", then press **Run job**. The script gives up and leaves the job running. The engine returns exit 3 and cancels it.
3. Press **Run chain**. The warehouse load fails, and the two jobs after it show **Not started**.
4. Press **Draft and test settings**. The password in the sample note is removed, settings are drafted, and each check shows Pass or Fail.

## What it does

| Part of the page | What it does |
|---|---|
| Run one job | Script and engine against the same fault, with exit code, run count, rows and job log |
| Run the nightly chain | Four jobs in order; a failed one holds those after it |
| New customer: draft settings from their note | Turns a plain note into connector settings and tests them |
| What should become a product feature? | Sorts five customer requests into settings, features and scripts |

## How the AI is kept honest

The model only proposes settings. Code decides whether they are accepted.

- **A reply whose text holds no usable settings falls back to keyword rules.** The page says who drafted. Limit: the rules read only simple wording.
- **A changed number has to appear in the note.** A timeout, poll or attempt count that differs from the default must appear as digits. A multiple of 60 also passes when its sixtieth appears. Limit: it matches digits, not what they refer to.
- **Settings in range are run through eight situations, one of them a normal run.** The same engine runs each one and compares exit code and run count. Limit: the faults run against a simulator, not the real service.
- **The model does not choose the secret reference.** It is filled in by code from the system name. Limit: the target name is the model's own text, checked against the note or the default.
- **Some passwords are removed before the note is sent.** The pattern catches forms such as "password: x" and "token = x". Limit: other wordings go through, and a value with spaces may be removed only in part.

![Drafted settings and the checks they passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scheduler-connector-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> API[ASP.NET Core API]
  API --> Engine[Connector engine]
  Engine --> Connectors[One class per system]
  Connectors --> Sim[In-memory simulator]
  API --> Draft[Drafting and checks]
  Draft --> Engine
  Draft -->|optional| Model[Model gateway]
```

## Stack

| Part | Used |
|---|---|
| Language | C# on `net8.0` |
| Server | ASP.NET Core minimal API |
| Calls to targets | `HttpClient` over an in-memory handler |
| Page | HTML, CSS and plain JavaScript |
| Model | A chat completions gateway, optional |
| Tests | xUnit |

## Run it

You need the .NET 8 SDK. From this folder:

```sh
dotnet test tests/Workbench.Tests
PORT=8080 dotnet run --project src/Workbench
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to draft with a model.

## Technical details

- **One engine:** retries, timeouts, sign-in renewal and exit codes live in the engine. Each system has a small class for starting, reading state and cancelling.
- **Duplicates:** a request key, a chosen run id, or for the ERP a search by reference before sending again.
- **Targets:** shapes are simplified from the public Snowflake, Databricks and Airflow APIs, and the ERP is a generic batch interface. No real account is used.
- **Time:** it is virtual, so a 30 minute timeout runs at once.
- **Airflow:** it has no partial state here, so rejected rows end as success.
- **Note:** 10 to 1500 characters after outer spaces are cut. The app keeps nothing after replying.
- **Not included:** sign-in, a secret store and a saved connector list.
