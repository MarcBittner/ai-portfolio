# Work trucks: what fits, what it carries, when it is ready

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://upfit-truck-inventory-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQL Server](https://img.shields.io/badge/SQL_Server-CC2927)](https://www.microsoft.com/sql-server)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A fleet buyer needs a truck that carries a certain load with a certain body on it. The bare truck
comes from one company and the body from another, so the dealer often cannot say what fits, how much
it will carry or when it is ready. This app keeps one record per truck and answers that.

**Live demo: [upfit-truck-inventory-demo.tanglement.dev](https://upfit-truck-inventory-demo.tanglement.dev)**

All trucks, bodies, dealers and prices are invented.

![Truck search with matches and the reasons others do not match](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/upfit-truck-inventory/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Find a truck**, keep **Body** at **Service body** and **Payload needed (lb)** at 4000, and press **Find trucks**. Four trucks match: one ready, one at the upfitter, two that can be built. Below, each other truck gives its reason.
2. On the first row, press **Two buyers at once**. One buyer gets the truck. The other is told that someone got there first.
3. On another row, press **Write listing**. A model writes the listing if one is connected and its draft passes the checks. If not, you get a plain template and the reason.
4. Open **Upfitter feed**. Press **Upfitter finishes NL-5508**, **Send that message again**, **A late, older message** and **A body that does not fit**. The results read Applied, Duplicate, Ignored and Rejected.
5. Open **Agent change review** and press **Show more matches: allow 6 in. of cab-to-axle slack**. The change is blocked. You see the signed-off answer it breaks and the trucks it would offer wrongly.

## What it does

The app has three tabs.

| Tab | What it does |
|---|---|
| Find a truck | Search by body and payload, reserve a truck, write a listing |
| Upfitter feed | Progress messages from the body builders, and what each one changed |
| Agent change review | Proposed rule changes, run against signed-off answers and the trucks in stock |

## How the AI is kept honest

- **The model only words the listing.** Fit, payload and price are worked out in code, and the model gets the finished facts. Without a model, or when it does not answer within 20 seconds, the same facts are shown as a template.
- **A draft with a strange number is thrown away.** Each number written in digits must be one of the facts for that truck. A number in words, or a true number in the wrong place, gets through. So the note on the page, which says that all numbers and claims were checked, promises more than the check does.
- **Risky sales words are refused.** A list catches words such as warranty, financing, discount and mileage. The list is fixed: a test draft that invented a heated cab was accepted. A person should read a listing before it is used.
- **An agent's rule change meets signed-off answers first.** Five answers approved by an upfitter must stay the same, or the change is blocked. A pass only means "ready for human review", because five cases do not cover each truck. The three changes on the page are samples, and the live rules stay as they are.
- **Two buyers do not both get the truck.** One SQL statement reserves it, and only if the version is unchanged and no one holds it. The in-memory store does the same under a lock. A reservation has no expiry and lasts until the reset.

![A blocked rule change with the signed-off case it breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/upfit-truck-inventory/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[API under /api/v1]
  G[Coding or sales agent] -->|find_trucks, check_fit| M[/mcp/]
  A --> S[Search] --> R[FitRules]
  M --> S
  A --> RR[RuleReview] --> R
  A --> L[Listing: facts, model, checks]
  A --> T[IStore]
  S --> T
  T --> Q[(SQL Server or memory)]
```

`Domain.cs` holds the fit rules that search, feed, review and agents share.

## Stack

| Layer | Choice |
|---|---|
| Server | C#, .NET 8, ASP.NET Core controllers |
| Database | SQL Server through Microsoft.Data.SqlClient, or in memory |
| Screen | React 18, TypeScript, Vite |
| Agents | Two read-only MCP tools at `/mcp` |
| Tests | xUnit |

## Run it

Needs Docker. For the tests, also the .NET 8 SDK. Run from this folder, then open http://localhost:8080.

```sh
docker build -t upfit-truck-inventory .
docker run -p 8080:8080 upfit-truck-inventory
dotnet test tests/UpfitInventory.Tests
```

`SQLSERVER_CONNECTION` switches the store to SQL Server. `LLM_GATEWAY_URL` turns the model on. The app calls `/v1/chat/completions` there and sends no key and no model name.

## Technical details

- **Privacy:** no accounts. The model gets the truck's facts, not the buyer's name.
- **Limits:** visitors share the data. In memory, a restart clears it, and message ids are forgotten after 10,000.
- **Tests:** the fit rules, the review, the listing check, the race, repeated messages and MCP. The project's CI script runs the API tests on SQL Server too.
- **Not included:** sign-in, roles, cancelling a reservation, a message queue.
