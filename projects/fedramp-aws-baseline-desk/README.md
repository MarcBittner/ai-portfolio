# FedRAMP AWS baseline desk

A small desk for running AWS under an audit baseline. A new service comes from one template, every Terraform plan is checked against the baseline controls before anyone approves it, and a drift check compares what the code says with what the account holds and lists the images that need patching.

**Live:** https://fedramp-aws-baseline-desk-demo.tanglement.dev · All data is made up. Nothing touches a real cloud.

## Try it (about three minutes)

1. **Blueprint to service.** Press **Create** on the default request. It is read into a service type, name, environment and backup days. The Terraform module call and pipeline file come out of the template, and the generated plan passes every control.
2. Press **Try: public database, no backup**. Refused, with the reason. The template has no setting for it.
3. **Plan gate.** Press **New service from the baseline module**: audit-ready. Then **Quick database for a demo**: four controls fail (encryption, public access, backups, tags). **Open SSH to the world** and **Old image on a new host** each fail one.
4. **Drift and patch debt.** Press **Run drift check**: the database was changed by hand in the console, log retention was cut, a hotfix rule opened SSH outside Terraform, and the bastion image is 96 days old. **Run with no drift** shows the clean state.

## Why it is built this way

- Controls are code a reviewer can read, named after the FedRAMP control they support, so an audit question has a test behind it.
- The same checks run on the plan before apply and on the live snapshot after, so a manual change shows up as drift instead of as an audit finding.
- Self-service means templates with fixed inputs. A request for something the template does not allow is refused, not worked around.

## Technical details

Python 3.11, FastAPI, one static page, no database, no state between requests.

- `src/fedbase/controls.py`: seven controls (SC-28, SC-7, AU-11, CP-9, AC-6, CM-8, SI-2) over `terraform show -json` resource changes.
- `src/fedbase/drift.py`: declared against live by address; reports changed, missing and unmanaged resources and the patch queue.
- `src/fedbase/scaffold.py`: keyword reading of a request into template inputs; renders the module call and pipeline file. No model call.

```sh
pip install -e '.[dev]'
uvicorn fedbase.api:app --port 8080
pytest -q
```
