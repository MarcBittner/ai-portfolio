# Leave squad sprint desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leave-squad-sprint-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)](https://learn.microsoft.com/aspnet/core/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A manager of a small team that builds employee leave software needs to know early what will
slip. This app shows the work that will miss the current two-week sprint and why, checks two
design choices, and shows whether each engineer has work that helps them grow.

**Live demo: [leave-squad-sprint-desk.demo.tanglement.ai](https://leave-squad-sprint-desk.demo.tanglement.ai)**

The team, the stories and the state leave rule are all invented.

![The sprint board with the forecast headline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-squad-sprint-desk/docs/main.webp)

## Try it

Visitors share one board, so start with **Reset sample data**.

1. The headline reads 17 of 28 open points will miss the sprint, with 2 stories blocked.
2. Press **Get the product decision**. The headline drops to 15, and LV-206 is now at risk because Dana does not have time for both stories.
3. In the team table, in the row for Luis, press "Give LV-208 to Luis". Luis now has a story for that goal and the headline drops to 13.
4. Press "Publish CertificationReminderSent instead". The page says no story writes into another domain.
5. Press **Replay: overwrite the rule** and 3 past decisions would change. Press **Replay: effective-dated versions** and they are reproduced.

## What it does

| Part | What it does |
|---|---|
| Delivery | Lists the stories with owner, points and status; at-risk rows carry the reason |
| Domain boundaries | Flags a story that writes a table its domain does not own, and offers an event instead |
| Replay | Runs seven past leave cases against two ways of storing a rule change |
| Team | Load against time left, and whether each engineer has an unblocked story for their growth goal |
| Update for Product | **Draft the update with AI** writes a short note |

## How the AI is kept honest

- **The forecast is plain arithmetic.** Each engineer has four days left times their points per day. Stories in progress count first, and blocked stories are at risk. The model does not set any figure on the board.
- **A model draft is checked before it is shown.** It is replaced by a plain template if it leaves out an at-risk story id or names an id written like LV-999 that is not on the board. The check uses the board as it was when the button was pressed.
- **The model is optional.** Without `LLM_GATEWAY_URL`, the plain template is shown.

![The replay table for the overwritten rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-squad-sprint-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| A[ASP.NET Core API]
  A --> P[Planner: forecast and boundaries]
  A --> R[Replay: past cases]
  A --> U[Update]
  U -.->|optional| G[Model gateway]
  U --> K[Draft check or template]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, ASP.NET Core minimal API |
| Screen | React 18, TypeScript, Vite |
| Model | An HTTP gateway, optional, set by `LLM_GATEWAY_URL` |
| Tests | xUnit for the server, Vitest for the headline text |

## Run it

Needs the .NET 8 SDK and Node.js.

```bash
cd projects/leave-squad-sprint-desk
dotnet test tests/SquadDesk.Tests
cd web && npm ci && npm test && npm run build -- --outDir ../src/SquadDesk.Api/wwwroot && cd ..
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/SquadDesk.Api
```

Then open http://localhost:8080 in a browser. A `Dockerfile` is included.

## Technical details

- **Replay:** the recorded decisions are computed with the rule in force on each start date. The effective-dated design uses the same lookup, so it matches by construction. The demo shows what overwriting would change.
- **Boundaries:** each story lists the tables it would write. The check compares that list with the domain's tables; it does not read any code.
- **State:** in memory and shared by visitors. A restart resets it.
- **Privacy:** there is no sign-in. The model gateway receives the sprint figures, the at-risk stories and the visitor's forwarded address.
- **Not included:** a database, a real issue tracker, and any real leave law.
