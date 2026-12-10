# Terraform IAM reach review

A pull request reviewer that looks past the diff. It takes a Terraform plan, traces it to the IAM permissions each service actually runs with, and shows the evidence behind every finding.

**Live:** https://terraform-iam-reach-review.demo.tanglement.ai. All data is fictional.

![a three-line change that gives an internet-facing function access to customer data](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **PR #482**. The diff adds three lines to a policy called `log_shipping`. The verdict is **Block**: the role is shared, so an internet-facing webhook can now read customer exports.
2. Follow the numbered chain under the finding: service, role, policy, statement, data tag. Click any `E` chip to see the raw record.
3. Press **Write the comment with the model**. The comment is checked against the findings before it is shown.
4. Pick **PR #490**. The diff is harmless, but the cloud account refused one IAM read. The answer is **Cannot verify**, never Pass, and nobody can approve it.
5. Pick **PR #486** (one action on one queue): **Pass**.
6. Open the **Eval** tab to compare it with a reviewer that reads only the diff.

"More pull requests" has a privilege escalation, a policy attached by hand in the console, an explicit Deny that makes an alarming change safe, and a policy that is only known after apply.

## Why it is built this way

- **Code decides, the model writes.** Findings and verdicts come from tested rules, so the same plan always gets the same answer. A comment that approves a blocked change, cites evidence that does not exist or names an unknown service is dropped.
- **The unit is the running service.** A policy change matters through every service that uses the role, not only the one the author had in mind.
- **The plan is not the whole account.** Policies attached outside Terraform are read from the account and counted.
- **A missing answer is not a clean answer.** A denied call, a truncated page or a value known only after apply stops the pass.

## Run it

```sh
pip install -e '.[dev]'
uvicorn iamreach.api:app --port 8080          # web page

terraform show -json plan.out > plan.json
python -m iamreach plan.json --live live.json  # CI mode: exit 1 unless the verdict is Pass
python -m iamreach eval                        # labelled cases
pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model. Without it the comment is written by rules and labelled so.

## Technical details

Python 3.11, FastAPI, one static page, no database. Reviews and their hash-chained audit logs are held in memory.

| Module | Does |
|---|---|
| `graph.py` | joins plan JSON and the account read into service, role and policy, before and after |
| `iam.py` | policy evaluation: wildcard matching, explicit Deny wins, conditional Deny is not trusted |
| `review.py` | capabilities gained per service, severity, verdict, evidence chain |
| `narrate.py` | model comment and the checks it has to pass |
| `evaluate.py` | labelled cases against this reviewer and a diff-only baseline |

The live account read is a JSON file, `{"roles": {"<name>": {"attached": [{"name", "document"}]} | {"error": "..."}}}`. The demo does not call AWS.

Limits: AWS only. It checks a fixed set of capabilities (read or delete data tagged `pii`, `secret` or `payment`; IAM writes; PassRole with function creation). It does not evaluate conditions on Allow statements (they count as possible), permission boundaries, service control policies, resource policies, `NotAction` or `NotResource` (reported as unreadable). The eval cases were written alongside the rules, so they catch regressions and do not measure accuracy on unseen code.
