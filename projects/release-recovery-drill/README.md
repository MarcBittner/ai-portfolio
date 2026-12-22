# release-recovery-drill

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-recovery-drill-demo.tanglement.dev

![recovery drill screen](docs/screenshot.png)

A team running a workflow platform on Kubernetes usually plans to undo a bad release with `helm rollback`. That puts the old program back but leaves the database, the waiting jobs and the search index as the new release made them. This demo deploys a release, lets you try to recover it, and shows what is still broken after each step. All data is invented.

## Try it

1. Keep **2.2 Rename owner to team** selected and read the verdict: **helm rollback is NOT enough**.
2. Press **Deploy release**, then **Roll back app**. Two checks fail: the API cannot read workflow runs, and the worker cannot handle 3 queued jobs.
3. Press **Restore database snapshot**. The API works again, but runs 101, 102 and 103 are gone and search points at them.
4. Press **Replay accepted writes**, then **Rebuild job queue**. All 5 checks pass.
5. Press **2.2 Add team beside owner**, then **Deploy release** and **Roll back app**. The same change, made in two steps, rolls back with all checks passing.

## Why it is built this way

- The verdict comes from reading the migration SQL, and the drill then runs it. A test requires the two to agree for every release.
- A statement the gate does not recognise is treated as unsafe, so a new kind of change stops the pipeline instead of passing it.
- The job queue and search index are kept outside the database snapshot, because a database backup does not cover them.
- `--atomic` is offered only when rollback is safe. On a breaking migration it would put old pods back on a changed database.

## Technical details

- Python 3.11 and FastAPI. One static page, no build step.
- Each request builds a fresh SQLite database, applies the real migration files in `deploy/releases/`, and takes and restores the snapshot with SQLite's backup API. SQLite stands in for Postgres; the queue and index are in memory.
- `deploy/` holds a Helm chart (API deployment, disruption budget, pre-upgrade migration job), Terraform for EKS and RDS, and a GitLab CI pipeline whose `rollback-gate` job runs `python -m recoverdrill.gate`. The chart was checked with `helm lint` and the Terraform with `terraform validate`. None of it has been applied to an AWS account, and the pipeline has not run on GitLab.
- Tests cover the verdict against the drill for every release, each failure, full recovery, the order of actions, the gate's exit codes and the API.
- Not included: a real cluster, timing of recovery, sign-in.

```sh
docker build -f Dockerfile -t release-recovery-drill . && docker run -p 8080:8080 release-recovery-drill
```
