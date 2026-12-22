# legacy-port-uat-parity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://legacy-port-uat-parity-desk.demo.tanglement.ai

![old and new benefit calculations side by side with five differences](docs/screenshot.png)

A benefit calculator is being moved from an old desktop form to a web application, and claimants must be paid exactly as before. This desk writes the rules down, runs the same claims through the old and new calculation and sorts the differences for acceptance testing. The claims are invented.

## Try it
1. Press **1 Requirements**. Type a question in the box under rule **R2** and press **Add note**. It appears on the rule.
2. Press **2 Legacy vs port**. It reads **5 differ of 10 claims**, with the likely rule for each.
3. Press **3 UAT triage**. Press **Apply fix and re-run** on **UAT-2** (high): four claims still differ.
4. Apply the other two fixes. The screen reads **all claims match**, and **2 Legacy vs port** shows parity. **Reset the walk-through** starts over.

## Why it is built this way
- The seeded faults are ones a port really produces: rounding half to even, a waiver lost past a week limit and a recovery cap taken on the wrong base.
- The rule named for each mismatch is found by applying one fix at a time and seeing which changes the result.
- Questions for the business owner sit on the rule, so the answer stays with it.

## Technical details
- C# ASP.NET Core 8 minimal API, React 18 served as static files with no build step. SQLite in memory holds rule parameters and each visitor's audit trail.
- `Core.cs`: old rules, ported rules and parity. `Store.cs`: the SQL table. Endpoints include `/api/map`, `/api/parity`, `/api/defects` and `/health`.
- Tests (xUnit): rule maths, attribution, severity and per-visitor state.
- Not included: SQL Server, stored procedures, a real desktop client, PDF forms.

```sh
docker build -t legacy-port-uat-parity-desk . && docker run -p 8080:8080 legacy-port-uat-parity-desk
```
