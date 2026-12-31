# Is this change to a learning company's Google Cloud safe?

A pull request changes the Terraform of a made-up learning company. Open Policy Agent checks the Terraform plan.
The page says whether the merge is blocked, names the line, gives the reason and shows the fix as a diff. Apply
the fix and the same checks run again. When they pass, the merge still waits for a person.

**Live demo: [tf-merge-check.demo.tanglement.ai](https://tf-merge-check.demo.tanglement.ai)**

## What is real

| Part | Where |
|---|---|
| Terraform for each change, google provider 6.14.1 | `terraform/` |
| Plan JSON from `terraform plan` and `terraform show -json` (Terraform 1.9.8) | `app/data/plans/` |
| Five rules in Rego, run by the released `opa` 1.23.3 program on every press | `policy/gcp.rego` |
| The agent's five comments: answers of a Claude model, recorded once | `app/data/agent.json`, prompt in `scripts/agent_prompt.txt` |

The plans were made without a Google account: the provider has a placeholder token, planning runs with
`-refresh=false`, and the "already set up" state is built by `scripts/make_plans.py`. No model runs when the page
is used. The agent can only comment; no comment changes what the rules decide. The rules are examples, not a full
review of a Google Cloud setup.

This follows the way Open Policy Agent documents checks on Terraform plans:
<https://www.openpolicyagent.org/docs/terraform>.

## Run

    pip install fastapi==0.115.6 uvicorn==0.34.0 pytest httpx
    python3 scripts/get_opa.py bin/opa
    pytest -q
    uvicorn app.main:app --port 8080

To rebuild the plans: `python3 scripts/make_prs.py && TERRAFORM=/path/to/terraform python3 scripts/make_plans.py`.
