# Senior living reliability desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ehr-wfm-reliability-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![React 18](https://img.shields.io/badge/React-18-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1)

Care communities run their shifts on software for health records and staff hours. When the
medication round slows down or orders go missing, caregivers feel it first. This desk shows
which service needs a person now, records what happened, and rehearses getting orders back.

**Live demo: [ehr-wfm-reliability-desk.demo.tanglement.ai](https://ehr-wfm-reliability-desk.demo.tanglement.ai)**

All residents, communities and traffic are invented. Visitors share one set of data.

![Service levels with medication pass marked Page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-wfm-reliability-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Service levels**, medication pass is marked Page and resident chart Ticket, and each card says why.
2. Press **Page on-call**, then **Acknowledge as** SRE on call (SRE is the reliability team).
3. Fill in **Resident impact** with the name Harold Quimby in it, then **Root cause**, **Action item**, **Action owner** and **Due date**. Press **Publish review and close**. The saved review shows [resident] in place of the name.
4. Open **Recovery drill** and press **1. Run a bad release**. Orders drop from 24 to 12 and the noon doses read 0 mg. Press **2. Restore to just before it**, then **3. Swap restored orders in**.
5. Open **Ops handover**. Press **Move to SRE** on "Restart the payroll export job". It is refused for missing access. Tick **access** and press it again.

## Screens

| Screen | What it does |
|---|---|
| Service levels | Four services with how fast each is using up its allowed failures, and a Page, Ticket or Healthy mark |
| On-call and reviews | Acknowledge an incident and publish its review. Escalating it asks for a new acknowledgement |
| Recovery drill | Damage the medication orders, rebuild a copy, check it and swap it in |
| Ops handover | Routine tasks, the hours they cost product teams, and what each needs before SRE takes it |

## Why it is built this way

- **A page needs a fast burn that is still going on.** Both the last hour and the last five minutes must use the failure budget at 14.4 times the allowed rate. The button shows only on a service marked Page, but the server itself does not check this before paging.
- **The restored orders are checked before the swap.** They are rebuilt into a separate table from a change log. The swap is refused unless the copy's checksum matches the one taken before the release. The limit: this is a replay of 24 rows, not a database backup.
- **Review text is scrubbed before it is stored.** It replaces a listed resident name written as a separate word, and some patterns, such as a date written as 01/05/2027 or a ten digit phone number with dashes. On its own, a date written 2027-01-05 or an unbroken phone number gets through.
- **A task moves to SRE with a runbook, an alert and access.** The server refuses the move while one is missing. The boxes are a self report and nothing verifies them.

![The restored copy with a matching checksum](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-wfm-reliability-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[ASP.NET Core API]
  A --> B[Burn rate rules]
  A --> S[Review scrubber]
  A --> D[(PostgreSQL)]
  D --> J[Order change log, written by a trigger]
  J --> C[Restored copy]
```

## Stack

| Layer | Choice |
|---|---|
| API | C# on ASP.NET Core minimal API, Npgsql |
| Database | PostgreSQL |
| Web | React 18 and TypeScript, built with Vite |
| Tests | xUnit against a real PostgreSQL, Vitest for the page's sums |
| Infrastructure file | Terraform for AWS ECS Fargate |

## Run it

You need the .NET 8 SDK, Node and a PostgreSQL server. The first line below starts one with Docker.

```sh
docker run -d -p 127.0.0.1:55432:5432 -e POSTGRES_PASSWORD=desk postgres:16
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/ehr-wfm-reliability-desk
export DATABASE_URL=postgres://postgres:desk@localhost:55432/postgres
cd web
npm ci
npm run build
npm test
cd ..
dotnet test tests/DeskTests
dotnet run --project src/Desk
```

Then open http://localhost:8080. The app and the tests rewrite their tables, so use a database you can lose.

## Technical details

**Data.** Invented traffic in five minute buckets, six residents with four medication orders each, and six operations tasks. The data is rebuilt when the app starts and when you press Reset sample data.

**Rules.** A ticket needs a burn of 6 times over both six hours and thirty minutes. An incident can be escalated from SRE on call to the SRE lead to the VP of Software Engineering. A review needs an acknowledgement, all four text fields and a due date.

**Privacy.** There is no sign-in, so anyone can read what you type. The scrubber is a short set of patterns, not a privacy control. Do not enter real details.

**The restore.** The screen shows the measured restore time beside a 30 minute objective. On so few rows it says nothing about a large database.

**Infrastructure.** `infra/main.tf` describes the service and alarms with the same page and ticket windows. Nothing here applies it.

**Not included.** A real telemetry feed, a paging provider, sign-in, and health privacy controls such as access audit and encryption.
