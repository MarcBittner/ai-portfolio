# Automated underwriting

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/auto-underwriting-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/auto-underwriting-ci.yml)

**Live demo:** https://underwriting.demo.tanglement.ai · **Code:** https://github.com/MarcBittner/ai-portfolio/tree/main/projects/auto-underwriting

A loan application goes in. A decision comes out, with the reasons.

1. **Pull data:** credit report, income check, identity check.
2. **Apply rules:** credit score, debt, collateral, job history and lending limits.
3. **Render a decision:** approve, approve with conditions, decline, or refer.
4. **Route exceptions:** anything unclear or missing goes to a person.

All data is made up.

## Try it in two minutes

Submit each preset applicant and open its decision.

| Preset | What happens |
|---|---|
| Clean file | Approved, with a risk tier and rate range. |
| Thin credit file | Too little credit history. Sent to review. |
| Too much debt | Declined, with the reason. |
| Credit bureau down | The credit report cannot be fetched. Sent to review, never guessed. |
| Identity mismatch | Sent to review, never declined automatically. |

Then:

1. In the review queue, pick a reviewer, claim a case, and approve or decline it with a reason.
2. On the declined application (Too much debt), request an override as one reviewer. A different reviewer has to approve it.
3. Press **Replay** on any decision. The same inputs and rules give the same answer.
4. Read the audit log: who did what, and when.

## Run it

Needs the .NET 8 SDK and Node 22.

```
# no database: in-memory store
cd web && npm ci && npm run build && rm -rf ../src/Underwriting.Api/wwwroot && cp -r dist/web/browser ../src/Underwriting.Api/wwwroot && cd ..
Demo__Enabled=true dotnet run --project src/Underwriting.Api

# SQL Server
docker run -d -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your-Passw0rd!' -p 1433:1433 mcr.microsoft.com/mssql/server:2022-CU16-ubuntu-22.04
export SQL='Server=localhost,1433;Database=master;User Id=sa;Password=Your-Passw0rd!;TrustServerCertificate=True'
Demo__Enabled=true Store__Kind=sqlserver ConnectionStrings__Sql="$SQL" Pii__Pepper='local-dev-only-pepper-not-a-real-secret' dotnet run --project src/Underwriting.Api

# tests, including the SQL Server ones
UNDERWRITING_SQL="$SQL" dotnet test tests/Underwriting.Tests

# container
docker build -t auto-underwriting . && docker run -p 8080:8080 -e Demo__Enabled=true auto-underwriting
```

## Deploy

- **Live demo:** a Docker container on an Oracle Cloud server (`scripts/deploy-oracle.sh auto-underwriting` from the repository root). The database is SQL Server on MonsterASP.NET's free plan, in its own `uw` schema. No uptime guarantee, no backups.
- **Windows and IIS:** `deploy/onprem/deploy-iis.ps1`. CI runs its publish step.
- **Linux and systemd:** `deploy/onprem/deploy-systemd.sh`. Written, not run in production.

Both on-premises scripts turn the demo off, so nobody can submit as a reviewer until real sign-in exists. A redeploy keeps the connection string and the SSN hash key. For the restricted database login: deploy once as the database owner, run `deploy/sql/least-privilege.sql`, then redeploy with that login and `--no-migrate` (`-NoMigrate` on Windows). Later redeploys keep that setting; to upgrade the schema, redeploy once with the owner login and `--migrate` (`-Migrate`).

The data providers are fakes. Picking a reviewer name stands in for single sign-on.

## Why this fits an automated underwriting lead role

- It is the whole job in miniature: pull data, apply rules, decide, route exceptions.
- The stack: C#, ASP.NET Core Web API, SQL Server schema and stored procedures, Angular, Git and CI. The rules library also runs on .NET Framework 4.8, for older systems.
- Lending concerns are built in: explainable declines, replayable decisions, two-person overrides, an audit trail, little stored personal data.

## Technical details

**Layout**

- `src/Underwriting.Contracts`: rules engine, money math and review workflow. Pure, `netstandard2.0` and `net48`.
- `src/Underwriting.Api`: ASP.NET Core 8 minimal API, data-pull adapters, SQL Server and in-memory stores that pass the same contract tests.
- `src/Underwriting.Api/Db`: schema and stored procedures, applied at start (`Db__Migrate=false` turns that off).
- `web/`: Angular 21.
- [`docs/api.md`](docs/api.md): the HTTP API.

**Decision record and replay**

Each decision stores its inputs, every data-pull result, the rule-set version, every rule outcome and the result. Rule sets are versioned, effective-dated data. Replay re-runs the stored inputs under the stored version and compares a canonical fingerprint. Money is integer cents; ratios are `decimal`, rounded half-up to four places; the monthly payment rounds up to the next cent.

**Reg B / ECOA**

- No prohibited-basis attribute is a rule input. A test pins the exact list of inputs.
- A decline carries up to four principal reason codes, ranked by impact (12 CFR 1002.9). A reviewer's decline must name them too.
- An identity mismatch or fraud alert always goes to a person, even when another rule would decline: the credit and income data may be someone else's.
- This is a demonstration, not a compliance review. It sends no adverse-action notices.

**Review queue**

- Claiming takes a lease (`Review__LeaseSeconds`); an abandoned case becomes claimable again. In SQL, `UPDLOCK, READPAST, ROWLOCK` give concurrent reviewers different cases.
- Service levels: 4 hours for a failed pull, 8 for conflicting data, 24 otherwise.
- Four-eyes: overriding a system decline, or approving a referral in which a rule failed outright, needs two different reviewers.
- Changes to a case are guarded by a row version. Review actions also carry an `Idempotency-Key`: a retry changes nothing, and the same key with a different action is refused.
- The audit trail is append-only; only the demo reset clears it.
- Reviewer identity is the `X-Reviewer` header, honoured only with `Demo__Enabled=true`. A real deployment needs SSO before anyone can review.

**Resilience**

The three providers are called concurrently, each with a timeout, bounded retry with jitter and a circuit breaker. A pull that fails turns into a review case; no value is filled in. In the demo each provider can be made slow or broken.

**Personal data**

The SSN is stored as its last four digits and an HMAC-SHA256 keyed with `Pii__Pepper`, which is kept outside the database and git. It is never logged. In demo mode only SSNs starting with 9, which are never issued, are accepted.

**SQL design**

All access is through stored procedures in schema `uw`, so the app can run with an EXECUTE-only login (`deploy/sql/least-privilege.sql`). Submission is idempotent on `Idempotency-Key` (the same key with a different body is refused), and application, decision, review case and audit rows commit together. The free demo database has a single owner login, so it does not use the restricted one.

**Benchmarks**

BenchmarkDotNet 0.14.0, `--job short` (3 iterations, wide error bars), AMD Ryzen 9 5950X, .NET 8. [Raw output](benchmarks/results.md).

| Benchmark | Mean | Allocated |
|---|---:|---:|
| Evaluate all rules, approval | 5.4 us | 2.9 KB |
| Evaluate all rules, decline | 5.8 us | 3.5 KB |
| Fingerprint a result for replay | 3.3 us | 3.5 KB |

```
dotnet run -c Release --project benchmarks/Underwriting.Bench -- --filter '*' --job short
```

**CI**

Build with warnings as errors, tests against a SQL Server 2022 container, Angular build, Docker build, .NET Framework 4.8 on Windows, NuGet and npm audits, Trivy, CodeQL (C# and TypeScript).
