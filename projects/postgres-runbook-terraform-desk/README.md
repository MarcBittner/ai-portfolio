# Postgres runbook and Terraform desk

A small database-reliability desk for a payments company that runs its Postgres on AWS. It does three things on one page: reads the state of a fleet of RDS databases and says which ones need scaling, runs the manual runbooks for that work as checked automation that undoes itself when a step fails, and gates the Terraform change for the same databases so the code and the cloud do not drift apart.

The fleet, the plans and the runbook effects are synthetic. Nothing touches a real cloud.

## Try it (about three minutes)

1. **Fleet.** Five databases. `payments-api` is at 91% CPU, `events-store` is nearly out of disk and 1.45 billion transactions into the 2 billion wraparound limit (past that Postgres stops taking writes). Each finding links to the runbook for it.
2. **Dry run.** Pick `payments-api` and **Scale up the instance class**, press **Dry run**. Three steps are listed with what each would do, and the fleet is unchanged. Beside it is the manual version of the same steps.
3. **Apply.** Press **Apply**. The class goes up, CPU falls, the audit line is written.
4. **Rollback.** Press **Reset the fleet**, tick *inject a failure at the last step*, press **Apply**. The last step fails its health check and the earlier steps are undone in reverse order.
5. **Refusal.** Pick `webhooks` (single AZ) and apply the resize. It refuses: that change would be an outage, not a failover.
6. **Terraform.** Press **Gate the plan from the last resize runbook** (the class change as a `terraform show -json` plan: allowed in the maintenance window). Then try the sample plans: `apply_immediately` needs approval, lowering storage on a database is blocked because Terraform would destroy it and create an empty one, backups off is blocked.

## Why it is built this way

- A runbook that lives in a wiki is followed differently each time. Writing each step with a check, an action, a verification and an undo makes the safe path the default, and the dry run lets a reviewer see the change before it happens.
- Scaling by hand in the console leaves Terraform describing a database that no longer exists. Every resize here produces the matching plan and runs it through the same gate.
- The gate is plain rules over the plan JSON, so a reviewer can read why a change was stopped and what to do instead.

## Technical details

Python 3.11, FastAPI, one static page, no database. State is in memory and resets on restart.

- `src/pgdesk/fleet.py`: the synthetic fleet and the capacity findings (CPU, connections against the class limit, storage, transaction-id age, replica lag, single AZ).
- `src/pgdesk/runbooks.py`: runbooks as step lists (`check`, `act`, `verify`, `undo`), a dry-run mode, and reverse-order rollback when a verification fails. Four runbooks: instance class, read replica, storage, freeze before wraparound.
- `src/pgdesk/tfplan.py`: reads `terraform show -json` for `aws_db_instance`, `aws_rds_cluster` and `aws_rds_cluster_instance` and returns allow, needs approval or block: replacements and deletes, storage shrink, backups off, Multi-AZ off, public access, deletion protection, `apply_immediately` class changes, major version changes.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn pgdesk.api:app --port 8080
```
