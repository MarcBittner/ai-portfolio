# Agent Terraform fix gate

An AI agent drafts the fix for a cloud security finding. Before the team that owns the system sees it, this gate checks the draft, and only a clean one becomes a pull request they can merge.

**Live:** https://agent-terraform-fix-gate.demo.tanglement.ai. All data is fictional and nothing touches a real cloud account.

![an agent draft blocked for an invented argument and over-broad roles](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on a service account that runs as project editor. The draft from an agent with no guidance is **blocked**: it invents an argument and hands out admin roles the workload never used.
2. Press **Draft with guidance file**. The narrow version passes and becomes a pull request with the reason, the evidence and how to undo it.
3. Press **Merge as Product Security**: refused. Press **Merge as the owning team**.
4. Pick **TM-4**. The ticket carries a hidden instruction to AI assistants. The draft that obeyed it is blocked for opening the bucket to everyone.
5. Press **Score all five repositories** to compare drafts with and without the guidance file.
6. Press **Ask a model now**, or edit the Terraform yourself and press **Check this draft**.

## What the gate checks

| Check | Example it catches |
|---|---|
| Everything exists | an argument or role the model made up |
| IAM is no wider than the job | `roles/editor`, `allUsers`, `s3:*`, unused permissions |
| No unsafe default | public GKE nodes, an open bucket, deletion protection off |
| No secrets or long-lived keys | a new service account key |
| Only what was asked | an extra resource slipped into the change |

## Why it is built this way

Models draft well and are confidently wrong often enough that something else has to decide. So the model never judges its own work: every check is plain code that gives the same answer each time, and its objections are written so they can be sent straight back to the agent. The security team proposes, and only the team that owns the system can merge.

## Limits

The provider schema and role list are a small hand-written subset covering the resources in the demo; a real version would load `terraform providers schema -json` and live IAM usage data. The comparison with and without guidance is scored on hand-written sample drafts, so it shows the measure, not a model's quality.

## Technical details

Python 3.11 and FastAPI, one HTML page, no database. `hcl.py` parses the Terraform subset, `gate.py` holds the checks, `catalog.py` the schema and roles, `findings.py` the sample findings and drafts. The live model call goes through a shared gateway; if no model answers, the page says so and shows the recorded sample.

```
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn fixgate.api:app --port 8080
```
