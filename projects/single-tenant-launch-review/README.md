# Single-tenant launch review

![First-draft tenant for a bank: not ready, with the gaps in order](docs/screenshot.png)

Selling to a large bank usually means giving it its own copy of the product, then getting through its security review. This page takes one tenant template and shows the four things the team owning that deployment needs: the Terraform, a security review checklist with the line that proves each item, a test of losing a whole cloud region, and answers to the bank's security questions.

**Live:** https://single-tenant-launch-review.demo.tanglement.ai (all tenants are made up; nothing is deployed)

## Try it (about 3 minutes)

1. The **first-draft bank** is already loaded. It is not ready: read the gaps, listed with blockers first and a rough effort for each.
2. Press **Apply the fixes**. The Terraform changes, every check passes and the recovery test passes.
3. Pick the first-draft bank again and ask **"If a whole cloud region goes down..."**. A model drafts the answer; it is shown only if it matches the review.
4. Try an **overclaim**: an answer that says yes while a gap is open, hides the gap, or invents a number. Each is rejected with the reason.

## Why it is built this way

- One set of settings drives the Terraform, the checklist and the recovery test, so they cannot disagree.
- The model writes, code decides. A security answer that overstates what is in place is worse than no answer.
- A restore nobody checked counts as a failed test, however fast it was.
- Gaps become a roadmap: what stops the deal first, then the quickest wins.

## Technical details

Python 3.11, FastAPI, one static page, no database.

```bash
cd projects/single-tenant-launch-review
pip install -e ".[dev]"
PYTHONPATH=src uvicorn launch.api:app --port 8080
ruff check src tests && pytest -q
```

- `tenant.py`: the template, eight controls with their SOC 2 criteria, the region-loss test and the roadmap order.
- `answers.py`: the model prompt and the check: the yes/partly/no claim must match the findings, every open gap must be cited, and no number may appear that is not in the evidence.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint. Unset or busy, the built-in answer is shown and labelled.
- Limits: the recovery test is arithmetic on the template, not a real failover. The check covers the claim, citations and numbers, not every sentence the model writes. The control list is illustrative, not a full SOC 2 mapping.
