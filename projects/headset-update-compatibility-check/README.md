# Will this platform update break headsets already in classrooms?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://headset-update-compatibility-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 10](https://img.shields.io/badge/.NET-10-512BD4)
![Angular 22](https://img.shields.io/badge/Angular-22-DD0031?logo=angular&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![SQL Server 2022](https://img.shields.io/badge/SQL_Server-2022-CC2927)

Some headsets at a nursing school run an older app that cannot be updated today. Before a change ships, this page
says whether every headset can still report results, and shows each result counted once.

**Live demo: [headset-update-compatibility-check.demo.tanglement.ai](https://headset-update-compatibility-check.demo.tanglement.ai)**

Patients, classes, learners, headsets and results are made up. The headsets are simulated.

![The page refusing a rename, with the request an older headset sends and the answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headset-update-compatibility-check/docs/screenshot.png)

## Try it

1. The page opens on **Rename secondsTaken to durationSeconds** and reads "Do not ship: the two older headsets could no longer send results". It shows the changed line, the request and the answer.
2. Under **Update waiting to ship**, choose **Rename the field, still accept the old name** and press **Check this update**. It reads "Safe to ship".
3. Press **Start the class**, then **Drop its connection**. Headset 5 holds four results while the others report.
4. Press **Bring it back**. The headset sends its results twice: 52 sent, 48 stored, 4 repeats not counted again.
5. Press **Send one result again with another score**. The answer is `409 Conflict`, the score stays, and the instructor's list shows the refusal.

## What it does

| Part | What it does |
|---|---|
| Check this update | Says ship or do not ship for one of five changes |
| Run the class | Six simulated headsets report eight patient care steps |
| Close the class | Keeps later results and marks them late |
| Reset sample data | Returns to the first visit |
| `check <update>` | The same check as a command: exit 0, 1 (do not ship) or 2 (could not run) |

## Why it is built this way

- **Two checks must both pass.** [oasdiff](https://github.com/Tufin/oasdiff) compares the OpenAPI descriptions of the released and updated service. Then all 48 headset requests are played against the updated one. If the two disagree, it does not ship.
- **The database decides what is a repeat.** Each result has an id made on the headset, under a unique constraint. Same content gets the same answer; other content gets `409`.
- **An installed app does not change.** Older headsets call `/api/v1`, newer ones `/api/v2`, with fixed request shapes.
- **A new column must not break the old release.** The migration only adds a nullable column, and a test runs the old insert afterwards.
- **A token is good for one class.** Routes are closed unless marked public, and a test tries protected ones with altered addresses.

## Who runs it this way

- The [xAPI communication standard](https://raw.githubusercontent.com/adlnet/xAPI-Spec/master/xAPI-Communication.md) for learning records says a record with a known id changes nothing, and that the store should answer `409 Conflict` if the content differs. This project follows that idea. It is not an xAPI implementation.
- [oasdiff](https://github.com/Tufin/oasdiff) finds breaking changes between two OpenAPI documents, from the command line or in a pipeline. The image runs version 1.47.0.

![The class list after a headset sent its results twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/headset-update-compatibility-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> S[ASP.NET Core: released service]
  S --> C[Update check]
  C --> U[Same service with the update]
  C --> O[oasdiff]
  S --> H[Simulated headsets]
  H -- HTTP and token --> S
  H -- HTTP and token --> U
  S --> D[(SQLite or SQL Server)]
  U --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular 22, TypeScript |
| API | C#, ASP.NET Core on .NET 10, JWT bearer tokens |
| Data | SQLite on the demo, SQL Server 2022 in tests |
| Comparison | oasdiff 1.47.0 |
| Tests | xUnit, Vitest |
| Container | Docker on `python:3.11-slim` |

## Run it

Needs the .NET 10 SDK, Node 22.22.3 or newer, and Go to install oasdiff.

```bash
cd projects/headset-update-compatibility-check
go install github.com/oasdiff/oasdiff@v1.47.0
export PATH="$PATH:$(go env GOPATH)/bin"
(cd web && npm ci && npm run build && npm test)
dotnet test tests/Platform.Tests
dotnet run --project src/Platform.Api -c Release -- check rename-field   # exits with 1
WEB_DIST="$PWD/web/dist" dotnet run --project src/Platform.Api -c Release
```

Then open http://localhost:8080. To test against SQL Server, set `TEST_SQLSERVER` to a connection string whose login may create databases.

## Technical details

- **Pipeline:** `ci.sh` tests on SQLite and SQL Server. `ci/platform-update-check.yml` is a workflow for a repository of its own.
- **Privacy:** no sign-in, free text or upload. A class idle 30 minutes is removed when the next starts.
- **Limits:** 100 classes, 12 waiting checks, 16 KB per request.
- **Data:** the demo database is emptied at each start.
- **Tests:** repeats, 40 copies at once, a stop before answering, offline order, late results, access, migration.
- **Assumption:** one scored result per headset and step.
- **Left out:** headset graphics and full xAPI, which do not decide whether an update is safe.
- **Updates:** the five are compiled in; a real pipeline would build the branch.
- **Main choice:** replay after comparing. Not taken: trusting the comparison alone.
- **Ten times the size:** recorded requests per app version, class state outside memory, SQL Server.
- **Legal duties:** made-up data, held in the container. US student records fall under [FERPA rules](https://studentprivacy.ed.gov/ferpa); a deployment's duties were not assessed.
