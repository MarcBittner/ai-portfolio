# engineering-telemetry-hub

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://engineering-telemetry-hub-demo.tanglement.dev

![telemetry hub screen](docs/screenshot.png)

A platform team running GPU and cluster software needs to know whether a red build means a real bug, and whether its services are slower than usual. Every team sends test results and service timings to one place. The hub says which tests are broken and which are only flaky, what got slower in the newest release, and which team to alert when a service drifts. All data is invented.

## Try it

1. Press **Reset sample data**. Under **Tests that need an owner**, `TestQuotaAdmission` is **broken** and two other tests are **flaky**.
2. Press **Send a retried CI run**. One test fails and then passes on the same commit, so `TestTopologyAwarePlacement` joins the list as **flaky**.
3. Press **Send the same report again**. The line under the buttons says nothing was counted twice.
4. Press **Send slow staging samples**. Under **Service baselines by environment**, the first row turns **drifting** and shows the team channel that gets the alert.
5. Scroll to **Slower in the newest release** to see the upgrade test that nearly doubled in time.

## Why it is built this way

- A test is called flaky only when the same commit both passed and failed. One that fails on every attempt is broken, so a retry never hides a real bug.
- Uploads are identified by service, CI run and attempt. A CI job can safely send its report again.
- A baseline is the median of earlier samples with a band based on their normal spread. Three high samples in a row are needed, so one spike does not page anyone.
- Who owns each service is a file in the repository, so changing an owner is a reviewed change. A service with no owner cannot send test results.

## Technical details

- Go 1.22, `net/http`, PostgreSQL through pgx. Prometheus metrics at `/metrics`.
- `POST /api/v1/runs` takes JUnit XML or JSON. `POST /api/v1/samples` takes service timings. Queries: `/api/v1/overview`, `/api/v1/tests`, `/api/v1/tests.csv`, `/api/v1/baselines`, `/api/v1/daily`.
- The same binary is the command line tool: `telemetryhub push report.xml`, `telemetryhub tests`, `telemetryhub drift` (exit code 3 when something drifts).
- Raw results are kept 30 days (`RETENTION_DAYS`). Daily totals per test stay after that. The public demo also keeps at most 1500 runs.
- Owners and baseline rules are in `config/ownership.json`. A Kubernetes manifest is in `deploy/`.
- Tests cover the flaky and broken rules, baselines, report parsing, and the API against a real PostgreSQL.
- Not included: sign-in, OpenTelemetry ingest, sending the alert to chat, schema migrations.

```sh
docker build -t telemetry-hub . && docker run -p 8080:8080 telemetry-hub
```
