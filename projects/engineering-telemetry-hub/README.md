# Engineering Telemetry Hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://engineering-telemetry-hub-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A team running GPU and cluster software needs to know whether a red build is a real bug, and
whether its services are slower than usual. Other teams send it test results and service measurements.
The app sorts broken tests from flaky ones, shows what got slower, and names the owning team.

**Live demo: [engineering-telemetry-hub-demo.tanglement.dev](https://engineering-telemetry-hub-demo.tanglement.dev)**

The services, tests, teams and measurements are invented.

![Tests that need an owner and service baselines by environment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-telemetry-hub/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Tests that need an owner**, `TestQuotaAdmission` is "broken" and two other tests are "flaky".
2. Press **Send a retried CI run**. One test fails and then passes on the same commit, so `TestTopologyAwarePlacement` joins the list as "flaky".
3. Press **Send the same report again**. The line under the buttons says nothing was counted twice.
4. Press **Send slow staging samples**. Under **Service baselines by environment**, the first row turns "drifting" and shows the owning team's channel.
5. Scroll to **Slower in the newest release** to see the upgrade test that nearly doubled in time.

## What it does

| Part | What it does |
|---|---|
| Send telemetry | Buttons that post sample reports and timings, and restore the sample data |
| Tests that need an owner | Broken and flaky tests, with pass rate, evidence and team |
| Service baselines by environment | Latest value and trend for each series; usual value and alert line once it has enough samples |
| Releases | Per release: results not skipped, their pass rate, and the median time of passed tests |
| Slower in the newest release | Slower tests, with their time before and now |
| Command line | The same program sends an XML test report, lists bad tests, and reports drift |

## Why it is built this way

- **A flaky verdict needs one commit with both a pass and a fail.** The limit: results are grouped by commit alone, so a pass in prod and a fail in dev on one commit also counts as flaky.
- **A resent report is not counted twice.** The database holds one run per service, CI run and attempt. A different report under those three is dropped as a duplicate. Once the stored run has been purged, sending it again adds to the daily totals again.
- **A drift needs the three newest samples above the alert line.** The line is the median of up to 30 older samples plus a band from their spread, with a floor per metric. With fewer than 13 samples the state is "learning". No alert is sent; the table shows the channel.
- **Ownership is a file in the repository.** A report or sample for a service that is not listed there is refused. The limit: there is no sign-in, so whoever can reach the server can send data as a listed service.

![One service marked drifting, with the channel of its owning team](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-telemetry-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  CI[CI job or command line] -->|XML or JSON| S[Go server]
  B[Browser page] --> S
  O[config/ownership.json] --> S
  S -->|pgx| D[(PostgreSQL: runs, results, daily totals, samples)]
  S --> M[Prometheus metrics]
```

## Stack

| Layer | Choice |
|---|---|
| Server and command line | Go 1.22, standard library `net/http` |
| Data | PostgreSQL 15 through `pgx` |
| Metrics | Prometheus Go client at `/metrics` |
| Page | One HTML page with its styles and script, embedded in the binary |
| Deploy | Docker image with its own PostgreSQL, and a Kubernetes manifest in `deploy/` |

## Run it

Needs Go 1.22 or later and a PostgreSQL database that can be wiped.

```bash
export DATABASE_URL="postgres://USER:PASSWORD@localhost:5432/DBNAME?sslmode=disable"
go test ./...
go run . serve
```

Then open http://localhost:8080.

## Technical details

- **Endpoints:** `POST /api/v1/runs` takes XML test reports or JSON and `POST /api/v1/samples` takes service measurements. `/api/v1/overview`, `/api/v1/tests`, `/api/v1/tests.csv`, `/api/v1/baselines` and `/api/v1/daily` read them back. `POST /api/v1/reset` restores the sample data without sign-in.
- **Command line:** `go run . tests` lists broken and flaky tests. `go run . drift` lists the series; the built program exits with code 3 when one is drifting. `-url` picks the server.
- **Limits:** an XML report is at most 1 MiB, a run at most 2000 test cases, and a sample list at most 200. The store keeps at most 1500 runs and 200 samples per series.
- **Retention:** raw results older than 30 days (`RETENTION_DAYS`) are purged each hour. Daily totals stay until the next reset or restart.
- **Privacy:** one shared store, with no per-visitor data. Each server start replaces its contents with the sample data.
- **Tests:** verdicts, baselines, XML parsing, the sample data and the API. The API test is skipped without `DATABASE_URL`.
- **Not included:** sign-in, OpenTelemetry ingest, sending alerts to chat, schema migrations.
