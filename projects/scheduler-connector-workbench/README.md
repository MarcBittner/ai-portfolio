# Scheduler connector workbench

[![Live demo](https://img.shields.io/badge/live-demo-2563eb)](https://scheduler-connector-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![license](https://img.shields.io/badge/license-proprietary-lightgrey)
![C#](https://img.shields.io/badge/C%23-.NET%208-512bd4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET%20Core-minimal%20API-512bd4)
![model](https://img.shields.io/badge/model-via%20shared%20gateway-0f766e)

A company's job scheduler starts work in other systems every night: a warehouse load, a data job, a finance extract. When the reply to that start is lost, someone has to know whether the work ran once, twice or not at all. This app runs those jobs through one connector engine, next to the quick script most integrations start as, so the difference shows.

**Live: https://scheduler-connector-workbench-demo.tanglement.dev**

The customers, numbers and target systems are invented or simulated.

![One job run two ways after a lost reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scheduler-connector-workbench/docs/screenshot.png)

## Try it

1. Open the page. **Run one job** has already run a Snowflake statement with the reply lost. The **Quick wrapper script** started 2 runs and loaded 24,960 rows. The **Connector engine** started 1 and loaded 12,480.
2. Set **Target system** to *Databricks job run* and **What goes wrong** to *The job never finishes*, then press **Run job**. The script gives up and leaves the job running. The engine returns exit 3 and cancels it.
3. Under **Run the nightly chain**, press **Run chain**. The warehouse load fails, and the two jobs after it show *Not started*.
4. Under **New customer**, press **Draft and test settings**. A password in the note is removed, settings are drafted, and each check shows Pass or Fail. Edit the note and draft again.
5. Read **What should become a product feature?** It sorts customer requests into settings that exist, features to build and one-off scripts.

## Screens

| Section | What it does |
|---|---|
| Run one job | Runs the script and the engine against the same fault, with exit code, run count, rows and job log |
| Run the nightly chain | Four dependent jobs; a failed step holds the ones after it |
| New customer | Turns a plain note into connector settings, then tests them |
| Product features | Counts which requests repeat across customers |

## How the AI is kept honest

The model only proposes settings. Code decides whether they are accepted.

- **The draft is a fixed set of fields.** A reply that does not parse, or names another system, falls back to keyword rules and the page says so. Limit: the rules read only simple wording.
- **Changed numbers have to come from the note.** A timeout the customer did not write fails the check, with hours converted to minutes. Limit: it matches digits, not what they refer to.
- **Settings have to survive eight faults.** The same engine runs each one and compares exit code and run count. Limit: the faults run against a simulator, not the real service.
- **The model cannot set the secret, and passwords written the usual way are removed from the note before it is sent.** Limit: a secret pasted without a word like password or token is not caught.

![Drafted settings and the checks they passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scheduler-connector-workbench/docs/draft.png)

## Why it is built this way

Each target system differs in how it starts a job, reports state and cancels. That part is one small class per system. Retries, timeouts, sign-in renewal and exit codes live once in the engine, so a fix reaches each connector. Systems also differ on duplicates: a request key, a chosen run id, or nothing, in which case the engine searches before sending again.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[ASP.NET Core API]
  A --> E[Connector engine]
  E --> C[Connector per system]
  C --> S[In-memory simulator]
  A --> D[Drafting and checks]
  D --> E
  D --> G[Model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Language | C# on .NET 8 |
| Server | ASP.NET Core minimal API |
| Calls to targets | HttpClient over an in-memory handler |
| Page | HTML, CSS and plain JavaScript |
| Model | Shared gateway, chat completions |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. The model is optional.

```sh
cd projects/scheduler-connector-workbench
dotnet test tests/Workbench.Tests
PORT=8080 dotnet run --project src/Workbench
```

Set `LLM_GATEWAY_URL` to draft with a model.

## Technical details

- The four systems are simulated. Request and response shapes follow the public Snowflake SQL API, Databricks Jobs API and Airflow 2 REST API in simplified form. The ERP is a generic batch interface. No connection to a real account is made.
- Time is virtual, so a 30 minute timeout runs instantly.
- Airflow reports no partial state, so rejected rows there end as success.
- The drafting note is limited to 1,500 characters and is sent to the model gateway after redaction. The app stores nothing.
- Not included: z/OS and IBM i connectors, sign-in to real systems, a secret store, and a saved connector catalogue.
