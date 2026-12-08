# aws-console-walkthrough-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Teaching someone (or something) how the AWS console works means showing a real fault, the exact clicks that fix it, and proof that the fix worked. This app does that on a synthetic account: EC2 instances, S3 buckets, IAM roles and VPC networking, with one seeded mistake per scenario. It finds the cause, writes the console walkthrough (service, page, resource, field, value), adds the CLI and Terraform equivalents, and exports the result as a training record only after it has re-run the checks on a copy of the account and seen them pass.

**Live:** https://aws-console-walkthrough-lab.demo.tanglement.ai. No real AWS account is used or needed.

## Try this (about 3 minutes)

1. Open the live page. The first scenario is preloaded: SSH to a web server times out. Press **Diagnose and write the walkthrough**. Four checks run in the order a person would walk them (public address, route table, network ACL, security group). One fails: the security group has an SSH rule, but for a different address range.
2. Read the walkthrough: each step has the console path (`EC2 › Network & Security › Security Groups › sg-… › Edit inbound rules`), what to click and the value to enter. Below it, the page shows the failing-check count after each step (1 → 0) and the CLI and Terraform for the same change. Note the fix adds your single address, not `0.0.0.0/0`.
3. Switch to variant **#1, #2, #3**. Same task and different cause each time: a missing internet-gateway route, a low-numbered network ACL deny, no public IP.
4. Variant **#5** is a healthy control. Nothing fails and no steps are written.
5. Pick **An application role gets AccessDenied on a bucket**. Variants show the four IAM mistakes people actually make: a policy that lists the bucket ARN but not `/*`, a missing action, a permission boundary that caps the role, and a bucket-policy Deny aimed at a replaced VPC endpoint.
6. Pick **A private instance cannot reach S3** (endpoint not associated, endpoint policy, outbound rule, no path at all) and **Audit: is this bucket readable by the internet?** (Block Public Access settings).
7. Open **Eval table** (per scenario: root cause right, fix verified, record valid, false alarms on healthy cases) and **Dataset (.jsonl)**, the validated records.

## Why it is built this way

- **Code decides, the model narrates.** The IAM evaluator, the route and network ACL walk and the Block Public Access audit are plain tested code. The model only writes the short trainer note, and any account id or number in it that the code did not compute makes the page discard it and show the computed text instead.
- **A fix counts only once it is proved.** Each step is applied to a copy of the account and the checks run again. A record whose steps cite a resource that does not exist, or whose fix leaves a check failing, is rejected, not exported.
- **Smallest safe change.** The fixes add one address rather than opening SSH to the world, widen a boundary by one action rather than deleting it, and each scenario lists the tempting wrong fix.
- **Console, CLI and Terraform side by side.** The same change is shown in the three forms a cloud team uses.
- **The eval cannot pass by memorising.** Resource ids and addresses come from the seed; the answer key is the injected fault; healthy cases must produce no steps.
- **Honest labels.** The trainer note says which tier answered (fallback model on CPU, or computed text).

## Run locally

```
pip install -e .[dev]
uvicorn consolelab.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to use the shared gateway; without it the page uses the computed text and says so.

## Technical details

- Python 3.11, FastAPI, one static page, standard library only for the engines (`ipaddress`, `fnmatch`). No database; scenarios are rebuilt from `(kind, seed)`. 256 MB container, `GET /health`.
- `account.py` builds the account and the injected fault. `iam.py` evaluates explicit deny, permission boundary and identity policy with `StringEquals` and `StringNotEquals` conditions. `checks.py` holds the checks (network ACLs are first-match by rule number; security groups are allow-only). `fixes.py` has one op per console edit with click path, CLI, Terraform and an `apply` used for the proof. `diagnose.py` assembles and validates the record. `narrate.py` calls the gateway and checks its output.
- Endpoints: `GET /api/scenarios`, `GET /api/scenarios/{kind-seed}`, `POST /api/scenarios/{id}/diagnose`, `POST /api/scenarios/{id}/note`, `GET /api/eval`, `GET /api/dataset.jsonl`.
- Simplifications, stated: one region, one account, no cross-account trust, no SCPs, IPv4 only, the S3 prefix list is modelled as a destination label.
