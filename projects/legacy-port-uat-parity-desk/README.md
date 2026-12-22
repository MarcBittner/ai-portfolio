# legacy-port-uat-parity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://legacy-port-uat-parity-desk.demo.tanglement.ai

![old and new benefit calculations side by side with five differences](docs/screenshot.png)

A benefit calculator is being moved from an old desktop form, backed by SQL Server, to a web application, and claimants must be paid exactly as before. This desk maps where each rule lives in the code and database, runs the same claims through the old and new calculation and sorts the differences for acceptance testing. The claims are invented.

## Try it

1. Open **Start here: system map**. Each rule is listed with its old code, new code, database value and T-SQL object.
2. Press **1 Requirements**. Type a question in the box under rule **R2** and press **Add note**. It appears on the rule.
3. Press **2 Legacy vs port**. It reads **5 differ of 10 claims**, with the likely rule for each.
4. Press **3 UAT triage**. Press **Apply fix and re-run** on **UAT-2** (high): four claims still differ. Apply the other two fixes and the screen reads **all claims match**. **Reset the walk-through** starts over.
5. Press **4 SQL Server objects** and open each file: tables, function, stored procedures and nightly job.

## Why it is built this way

- The seeded faults are ones a port really produces: rounding half to even, a waiver lost past a week limit and a recovery cap taken on the wrong base.
- The rule named for each mismatch is found by applying one fix at a time and seeing which changes the result.
- The rules exist in T-SQL as one inline table-valued function, so a whole table of claims is checked in one set-based query. A test holds it to the same figures as the old form.
- The parity procedure takes the JSON the web API already returns, so no second export format has to be kept in step.

## Technical details

- C# ASP.NET Core 8 minimal API, React 18 served as static files with no build step.
- SQL Server (T-SQL), in [`src/ParityDesk.Api/sql`](src/ParityDesk.Api/sql): tables with keys, checks and a filtered index, `dbo.fn_ClaimOutcome`, `dbo.usp_RefreshExpectedOutcomes`, `dbo.usp_RunParity` and a SQL Server Agent job.
- What runs where: the live page calculates in C# and keeps rule values and each visitor's audit trail in SQLite in memory. It shows the T-SQL files but does not run them. The tests run them against SQL Server 2022, including starting the Agent job.
- Tests (xUnit): rule maths, attribution, severity, per-visitor state, and the SQL Server objects. `ci.sh` starts the SQL Server container; without `PARITY_SQL` set the SQL tests are skipped.
- Not included: a real desktop client, PDF forms, sign-in.

```sh
docker build -t legacy-port-uat-parity-desk . && docker run -p 8080:8080 legacy-port-uat-parity-desk
```
