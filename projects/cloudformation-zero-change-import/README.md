# CloudFormation to Terraform, with zero changes

An assistant for moving an old CloudFormation stack into Terraform without touching anything that is running. It writes the Terraform with `import` blocks, compares it with the real state of each resource, and keeps the apply locked until the plan changes nothing.

**Live:** https://cloudformation-zero-change-import.demo.tanglement.ai · All data is made up (a fictional classroom-supplies fundraising site).

## Try it (about three minutes)

1. The page opens on a stack that has been edited by hand for years. It is **Blocked**: the database was encrypted after the template was written, so applying the template as it stands would destroy it and create an empty one.
2. Press **Change the code to match what is running**. The plan becomes 5 to import, 0 to change, 0 to destroy. Every edit is listed, along with the risks it kept (an open SSH port, an old database version) so they get fixed later as their own changes.
3. Type a name and press **Approve and import**.
4. Press **Delete the old stack**. Refused: CloudFormation would delete the database on the way out. Tick the `DeletionPolicy: Retain` box and try again.
5. Pick the notifications stack to see a custom resource that the tool will not guess about.
6. Press **Ask the model to write it** for the pull request description, then **Run the labelled cases**.

## Why it is built this way

- The converted code is only a guess until it matches reality. Templates drift; the running resource is the truth during a migration.
- Migrating and improving are two changes. The import keeps today's behaviour, warts and all, and writes the warts down.
- Deleting the old stack is the step that loses data, so it has its own check.
- Code makes every decision. The model writes one paragraph, and the paragraph is discarded if it names a resource that is not in the plan or calls a plan with changes safe.

## Technical details

Python 3.11, FastAPI, one static page, no database.

- `template.py` reads JSON or YAML with short tags (`!Ref`, `!Sub`); YAML aliases are rejected.
- `mapping.py` covers RDS instances, S3 buckets with versioning, SQS queues, security groups and SNS topics. It records which attributes force a replacement and what the provider assumes when the code is silent. Anything else stays in CloudFormation.
- `plan.py` generates the HCL and predicts the plan from the running state you give it. It does not call AWS. On a real account, `terraform plan` has the last word.
- `SKILL.md` is the same procedure written for a coding agent.
- The language model is reached through a shared gateway (`LLM_GATEWAY_URL`). Without it, everything works and the text says it was written by code.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn cfnimport.api:app --port 8080
python -m cfnimport template.yaml running.json   # exit 0 zero changes, 1 changes, 2 would destroy
```
