# Automated underwriting

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/auto-underwriting-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/auto-underwriting-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![C#](https://img.shields.io/badge/C%23-12-239120?logo=csharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![SQL Server](https://img.shields.io/badge/SQL%20Server-2022-CC2927?logo=microsoftsqlserver&logoColor=white)](https://www.microsoft.com/sql-server)
[![Angular](https://img.shields.io/badge/Angular-21-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![Live demo](https://img.shields.io/badge/Live%20demo-open-2ea44f)](https://underwriting.demo.tanglement.ai)

A loan application goes in, and a decision comes out with its reasons.

**Live demo:** https://underwriting.demo.tanglement.ai (all data is made up)

## What it does

| Step | What happens |
|---|---|
| 1. Pull data | Gets a credit report, an income check and an identity check. |
| 2. Apply rules | Checks credit, debt, collateral, job history and lending limits. |
| 3. Decide | Approves, approves with conditions, declines, or refers to a person. |
| 4. Review exceptions | A person decides anything unclear or missing. |

Every decision can be explained and replayed, and every action is logged. Overturning a decline takes two people.

## Try the live demo

Press each sample applicant and read its decision.

| Sample applicant | Result |
|---|---|
| Clean file | Approved, with a risk tier and rate range. |
| Thin credit file | Too little credit history, so a person reviews it. |
| Too much debt | Declined, with the reasons. |
| Credit bureau down | No credit report, so a person reviews it. |
| Identity mismatch | A person reviews it. It is never declined automatically. |

Then:

1. In **Review queue**, pick a reviewer, claim a case, and approve or decline it with a reason.
2. Open the **Too much debt** application and request an override. A different reviewer has to approve it.
3. Press **Replay this decision**. The same inputs and rules give the same answer.
4. Under **Break a data source**, take one down and submit again. The application goes to review.
5. Read the audit log to see who did what, and when.

## Run it locally

Needs the .NET 8 SDK and Node 22. Run these from `projects/auto-underwriting`, then open http://localhost:5000.

Without a database:

```bash
cd web && npm ci && npm run build && rm -rf ../src/Underwriting.Api/wwwroot && cp -r dist/web/browser ../src/Underwriting.Api/wwwroot && cd ..
Demo__Enabled=true dotnet run --project src/Underwriting.Api
```

With SQL Server (needs Docker):

```bash
docker run -d -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True'
Demo__Enabled=true Store__Kind=sqlserver ConnectionStrings__Sql="$SQL" Pii__Pepper='local-dev-only-pepper-not-a-real-secret' dotnet run --project src/Underwriting.Api
```

Tests (leave out `UNDERWRITING_SQL` to skip the database tests):

```bash
UNDERWRITING_SQL="$SQL" dotnet test tests/Underwriting.Tests
```

As a container, on http://localhost:8080:

```bash
docker build -t auto-underwriting . && docker run -p 8080:8080 -e Demo__Enabled=true auto-underwriting
```

## Technical details

**Stack:** C# 12, ASP.NET Core 8, SQL Server, Angular 21. The rules library also runs on .NET Framework 4.8.

<h3>Layout</h3>

- `src/Underwriting.Contracts`: rules engine, money math and review workflow. Pure, `netstandard2.0` and `net48`.
- `src/Underwriting.Api`: ASP.NET Core 8 minimal API, data-pull adapters, SQL Server and in-memory stores that pass the same contract tests.
- `src/Underwriting.Api/Db`: schema and stored procedures, applied at start (`Db__Migrate=false` turns that off).
- `web/`: Angular 21.
- Data providers are fakes. Picking a reviewer name stands in for single sign-on.
- [`docs/api.md`](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/auto-underwriting/docs/api.md): the HTTP API.

<h3>Decision record and replay</h3>

Each decision stores its inputs, every data-pull result, the rule-set version, every rule outcome and the result. Rule sets are versioned, effective-dated data. Replay re-runs the stored inputs under the stored version and compares a canonical fingerprint. Money is integer cents; ratios are `decimal`, rounded half-up to four places; the monthly payment rounds up to the next cent.

<h3>Reg B / ECOA</h3>

- No prohibited-basis attribute is a rule input. A test pins the exact list of inputs.
- A decline carries up to four principal reason codes, ranked by impact (12 CFR 1002.9). A reviewer's decline must name them too.
- An identity mismatch or fraud alert always goes to a person, even when another rule would decline: the credit and income data may be someone else's.
- When stated and verified income disagree and a debt ratio fails, the case goes to a person.
- This is a demonstration, not a compliance review. It sends no adverse-action notices.

<h3>Review queue</h3>

- Claiming takes a lease (`Review__LeaseSeconds`); an abandoned case becomes claimable again. In SQL, `UPDLOCK, READPAST, ROWLOCK` give concurrent reviewers different cases.
- Service levels: 4 hours for a failed pull, 8 for conflicting data, 24 otherwise.
- Four-eyes: overriding a system decline, or approving a referral in which a rule failed outright, needs two different reviewers.
- Changes to a case are guarded by a row version. Review actions also carry an `Idempotency-Key`: a retry changes nothing, and the same key with a different action is refused.
- The audit trail is append-only; only the demo reset clears it.
- Reviewer identity is the `X-Reviewer` header, honoured only with `Demo__Enabled=true`. A real deployment needs SSO before anyone can review.

<h3>Resilience</h3>

The three providers are called concurrently, each with a timeout, bounded retry with jitter and a circuit breaker. A pull that fails turns into a review case; no value is filled in. In the demo each provider can be made slow or broken.

<h3>Personal data</h3>

The SSN is stored as its last four digits and an HMAC-SHA256 keyed with `Pii__Pepper`, which is kept outside the database and git. It is never logged. In demo mode only SSNs starting with 9, which are never issued, are accepted.

<h3>SQL design</h3>

All access is through stored procedures in schema `uw`, so the app can run with an EXECUTE-only login (`deploy/sql/least-privilege.sql`). Submission is idempotent on `Idempotency-Key` (the same key with a different body is refused), and application, decision, review case and audit rows commit together. The free demo database has a single owner login, so it does not use the restricted one.

<h3>Benchmarks</h3>

BenchmarkDotNet 0.14.0, `--job short` (3 iterations, wide error bars), AMD Ryzen 9 5950X, .NET 8. [Raw output](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/auto-underwriting/benchmarks/results.md).

| Benchmark | Mean | Allocated |
|---|---:|---:|
| Evaluate all rules, approval | 5.4 us | 2.9 KB |
| Evaluate all rules, decline | 5.8 us | 3.5 KB |
| Fingerprint a result for replay | 3.3 us | 3.5 KB |

```
dotnet run -c Release --project benchmarks/Underwriting.Bench -- --filter '*' --job short
```

<h3>Tests and CI</h3>

xUnit tests cover the rules, the review workflow, the data pulls and the API.
The SQL Server tests run when `UNDERWRITING_SQL` is set.

CI runs:

- Build with warnings as errors, and tests against a SQL Server 2022 container.
- Angular and Docker builds.
- The rules library on .NET Framework 4.8 on Windows.
- NuGet and npm audits, Trivy and CodeQL (C# and TypeScript).

<h3>Deploy</h3>

- Live demo: a Docker container on an Oracle Cloud server (`scripts/deploy-oracle.sh auto-underwriting` from the repository root). The database is SQL Server on MonsterASP.NET's free plan, in its own `uw` schema, with no uptime guarantee and no backups.
- Before either on-premises script, build the web app (`npm ci && npm run build` in `web/`), or it deploys with no UI and no warning.
- Windows and IIS: `deploy/onprem/deploy-iis.ps1`. CI runs its publish step.
- Linux and systemd: `deploy/onprem/deploy-systemd.sh`. Not run in production.
- Both on-premises scripts turn the demo off, so nobody can submit or review until real sign-in exists. A redeploy keeps the connection string and the SSN hash key.
- Restricted database login: deploy once as the database owner, run `deploy/sql/least-privilege.sql`, then redeploy with that login and `--no-migrate` (`-NoMigrate` on Windows). To upgrade the schema later, redeploy once with the owner login and `--migrate` (`-Migrate`).
