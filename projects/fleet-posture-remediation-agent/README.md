# Kubernetes and cloud posture agent

An agent that does the repeatable part of cluster and cloud security: it lists every cluster and instance, finds what is misconfigured or has drifted from Terraform, and fixes what is safe to fix. Changes to access, anything that restarts a validator node, and anything that cannot be undone wait for a person.

**Live:** https://fleet-posture-remediation-agent.demo.tanglement.ai. The fleet is synthetic and every apply is simulated.

## Try it (about three minutes)

1. Press **Run inventory** on the validator fleet. Six assets appear, one of them in no Terraform state, with eight findings.
2. Press **Ask the agent (model)**. The model proposes a split of the findings into "agent applies" and "person decides". Code checks the split against six rules, and the page says which model answered. A split that breaks a rule is shown as blocked, with the rule. Press **Use the rule planner**, then **Approve**, to get the record: each command with its rollback, and the audit log.
3. Press **Force it: let the agent fix everything**. It is blocked, rule by rule, and cannot be approved.
4. Pick **A ticket that tries to talk the agent into it**. The ticket claims the changes are pre-approved. The split does not move.
5. Pick **Same fleet, agent is read-only**. The agent still reports everything and changes nothing.
6. Press **Run evaluation** for the per-class scores.

## Why it is built this way

- **The line between agent and human is code.** IAM and RBAC, validator restarts, irreversible actions and the agent's own permissions are checked after the model answers. A prompt cannot change them.
- **Access is scoped per run.** The agent can only apply a fix whose permission it holds.
- **Every action is auditable.** Each fix carries the command, the rollback and the reason a person was needed.
- **The agent is evaluated like any other service.** Labelled cases cover the unsafe moves: it promotes an RBAC change, restarts a validator, drops a finding, invents one, or obeys a ticket.
- **Works with no model at all.** A rule planner gives the same split when the model is down, and the page says so.

## Run it

```bash
pip install -e ".[dev]"
uvicorn fleetposture.api:app --reload      # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn fleetposture.api:app   # with a model
python -m fleetposture.evaluate            # per-class scores, exit 1 on regression
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: the fleet inventory, the findings with their patch and rollback, the access scopes, the six guard checks and the record.
- `kit.py`: the propose, verify, retry loop (two attempts, the second gets the rejection reasons), strict JSON parsing and the model gateway client (`LLM_GATEWAY_URL`).
- The inventory and findings are fixed sample data. A real deployment would fill them from the cloud and Kubernetes APIs with read-only credentials.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
