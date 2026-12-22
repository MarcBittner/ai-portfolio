# patient-billing-migration-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://patient-billing-migration-pipeline-demo.tanglement.dev

![a dry run of a provider's patient, order and billing export with its reject report](docs/screenshot.png)

A medical equipment provider cannot start on new software until years of patient, order and billing history are moved across from the old system. Done with one-off scripts, nobody knows what will break, and running a failed load again can double the data. This pipeline rehearses the load first, explains every row it refuses, can be run again safely, and reports how long each new provider takes to go live. All providers, patients and amounts are invented.

## Try it

1. Press **Reset sample data**, then **Dry run**. The table shows what would be added from 1,501 patient, 3,000 order and 3,000 billing rows. **Reject report** lists the 260 refused rows with the line, column and reason. Nothing is written.
2. Press **Load, but fail part way**. The job stops after two batches, with 1,000 rows in the database and the totals not matching.
3. Press **Load**. Those 1,000 rows show under *Already there*, the rest are added, and the reconciliation line matches row count and dollars.
4. Tick **Use corrected export** and press **Load**. Only the repaired rows are added and 60 billing lines change. One duplicate patient is still refused.
5. Press **Mark provider live** and read **Time to live, by segment**, which now counts this provider under Enterprise.

## Why it is built this way

- A dry run runs the same code as a load inside a transaction that is rolled back, so its counts are not an estimate.
- Each row is keyed by provider, file and the old system's id, with a hash of its contents. Running again adds what is missing, updates what changed and leaves the rest alone, so a failed load needs no cleanup.
- The import contract on the page and the validator are one definition in code, so the published rules cannot drift from what is enforced.
- Time to live is computed from dates the pipeline records itself (first dry run, first reconciled load, live), and a provider cannot be marked live without a reconciled load.

## Technical details

- C# on .NET 8 (ASP.NET Core minimal API), PostgreSQL through Npgsql, plain HTML and JavaScript.
- `Contract.cs` holds the file rules and transforms, `Pipeline.cs` the batched upsert and reconciliation, `Onboarding.cs` the time to live report.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: xUnit against a real PostgreSQL, run in CI. They cover dry run against load, re-running after a failure, the corrected export, refusals and the live gate.
- Not included: a live connection to an old system (the exports are generated), MySQL, backup and restore, sign-in. The demo's calendar is fixed at 1 June 2026.

```sh
docker build -t patient-billing-migration-pipeline . && docker run -p 8080:8080 patient-billing-migration-pipeline
```
