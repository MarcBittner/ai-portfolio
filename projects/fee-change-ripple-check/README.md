# One fee change, from request to closed audit point

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fee-change-ripple-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)
![ASP.NET Core 10](https://img.shields.io/badge/ASP.NET%20Core-10-512BD4?logo=dotnet&logoColor=white)
![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)

A bank wants to change one thing in its fee system. Someone has to find what else breaks, test it,
give a date and show the auditors that their point is closed. This app does that with five
small programs that really run.

**Live demo: [fee-change-ripple-check.demo.tanglement.ai](https://fee-change-ripple-check.demo.tanglement.ai)**

The bank, accounts, people and audit point are made up.

![The five programs with the ones the change touches marked and why](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fee-change-ripple-check/docs/screenshot.png)

## Try it

1. Open the page. **The change** is **Student waiver up to 25, new reason code**. All five programs are marked. The ledger file box says the new code `STUDENT` does not fit its column.
2. With **First attempt** chosen, press **Run the tests**. 5 of 9 cases fail, all in the ledger file. The nightly line is 37 characters long and the loader reads 34.
3. Choose **Fixed version** and press **Run the tests**. All 9 cases pass. The loader has to be released before the file writer.
4. Press **Approve my own fee change**. You are refused. Audit point A-14 turns **Closed**, with its proof.

The other two choices under **The change** move the touched programs, cases and dates.

## What it does

| Part | What it does |
|---|---|
| What the change touches | Five programs, each marked touched or not, with the reason. One manual step is listed by hand |
| Test cases | Made-up accounts at the edges: turning 26, leap day, joint account. Today and changed, field by field |
| Plan with dates | Steps, who does them, days, how the days were reached, and dates |
| Audit point A-14 | One person must not both change a fee and approve it. Shows Open or Closed and the proof |
| Print the change document | What, why, what is touched, diagram, results, plan and way back |
| Reset sample data | Drops your copy |

## Why it is built this way

- **The database says who reads a column.** Each program hands over the statements it reads with. The app makes a temporary view from each and asks PostgreSQL's catalog which columns it uses. A test adds a new reader and it appears.
- **The compiled programs say who knows a shared rule.** Each program is its own assembly. The app reads which shared types it refers to. This is coarse: using a type counts as being touched.
- **Tests run the old and the new side by side.** Each gets a fresh copy inside a transaction that is rolled back. Today's programs also run on the changed database, to check the way back.
- **A file is checked against its reader before release.** Every writer and loader pair is run. If today's loader refuses the new file, the plan releases the loader first.
- **The database holds the two-person rule.** A check constraint and a trigger refuse a direct insert too. The proof tries four things and rolls them back. Remove the rule and the point is Open again.

![Failed cases, and the ledger line that is too long](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fee-change-ripple-check/docs/detail.png)

## Who runs it this way

- [Pact, can-i-deploy](https://docs.pact.io/pact_broker/can_i_deploy): before a release, check that the new version works with the versions already running. The interface check does this for one file. It does not use Pact.
- [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html): change an interface in three steps, expand, migrate, contract. The fixed account number change builds the first step and plans the other two.
- [NIST SP 800-53 control AC-5](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-5/): separation of duties. The two-person rule is one small case of it.

## Architecture

```mermaid
flowchart LR
  P[Page] --> D[ASP.NET Core desk]
  D --> I[Impact: catalog and assemblies]
  D --> B[Test bench and planner]
  D --> A[Audit proof]
  B --> S[Account service]
  B --> F[Fee calculator]
  B --> L[Ledger file and loader]
  B --> T[Statement printer]
  B --> R[Branch screen]
  I --> G[(PostgreSQL)]
  B --> G
  A --> G
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, plain JavaScript |
| API and programs | C#, ASP.NET Core 10, minimal API |
| Data | PostgreSQL 15 in the container, through Npgsql |
| Code references | `System.Reflection.Metadata` |
| Tests | xUnit against a real PostgreSQL |
| Container | Docker, on a `python:3.11-slim` base that other demos share |

## Run it

Needs the .NET 10 SDK and a PostgreSQL server whose user may create schemas. Put your own user, password and database in the address.

```bash
cd projects/fee-change-ripple-check
export DATABASE_URL=postgres://user:password@localhost:5432/feecheck
dotnet test tests/FeeChange.Tests
dotnet run --project src/Desk
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text, no file upload. A cookie names your own copy of the system.
- **Limits:** runs take turns. At most 40 visitor copies are kept. A restart empties them.
- **Memory:** about 160 MB used under a 256 MB limit, after a burst of runs.
- **Data:** made up, including the 12.00 monthly fee.
- **Tests:** age edges, the broken ledger line, release order, dates, audit point, guided path.
- **Assumption:** age is counted on the fee date, and a leap-day birthday counts on 1 March in other years.
- **Assumption:** a joint account is waived when any holder qualifies.
- **Assumption:** one person per role, no month-end release, made-up day counts.
- **Blind spot:** a statement a program does not hand over is not seen. Neither is anything done by hand.
- **Left out:** public holidays, sign-in, a real ledger system, and building the move and remove steps.
- **Main choice:** ask the catalog and the compiled code. The option not taken was a hand-kept list of dependencies, which goes stale.
- **At ten times the size:** work out dependencies once per build, queue test runs, and follow single fields instead of whole types.
- **People's data:** none is held. A real fee system holds birth dates and balances, and the bank's privacy duties would apply. This demo does not assess them.
