# cloud-posture-pr-gate

A check that runs on a pull request to cloud infrastructure. A change that opens a public bucket, hands out a wide IAM role, exposes a port, leaves a database unencrypted or ships a privileged pod **fails, with the fix written out**. Every pass or fail is stored as SOC 2 evidence.

**Live:** https://cloud-posture-pr-gate.demo.tanglement.ai (synthetic data, no sign-in)

## Try it (about 2 minutes)

1. Press **Run the gate** on pull request #214, which shares robot camera clips with a vendor. It fails: the bucket is public and the uploader role can do anything.
2. Read the diff under each finding. The IAM fix grants only what the role was seen using.
3. Press **Ask the model for a fix**. The gate re-scans the model's answer and says whether it holds.
4. Press **Apply all fixes**, then **Run the gate** again. It passes.
5. Under **SOC 2 evidence**, see both runs against each control, then press **Try to tamper**.

#215 covers an open SSH port, a public load balancer with no WAF and an unencrypted database. #216 covers a Google Cloud bucket open to everyone and a privileged Kubernetes pod.

## Why it is built this way

- **Code decides, the model proposes.** The verdict is the same every time. A model fix counts only if the re-scan is clean, nothing is deleted, and an IAM policy grants nothing the access log does not show.
- **A failure comes with the next step.** Engineers get a diff, not a ticket.
- **No guessing.** A wide role with no access log is reported to its owner instead of being narrowed blind.
- **Unreadable means blocked.** A file the gate cannot parse does not pass.
- **Evidence is a by-product.** The record an auditor needs is written by the check itself, and an edit to it is detected.

## What it is not

The rules are a focused set of seven, and the Terraform reader handles plain resource blocks, not modules or variables. The evidence log is in memory. A passing run is not a SOC 2 report.

## Run it

```bash
cd projects/cloud-posture-pr-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn posturegate.api:app --port 8080
PYTHONPATH=src python -m posturegate.evaluate   # labelled cases; exits 1 on a miss
pytest -q && ruff check src tests
```

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `blocks.py` splits Terraform and Kubernetes files into resources; `rules.py` holds each rule with its fix and SOC 2 criterion; `gate.py` applies fixes and judges proposals; `evidence.py` is a SHA-256 hash chain.
- Rules: `S3-PUBLIC`, `GCS-PUBLIC`, `IAM-WIDE`, `NET-OPEN`, `LB-NO-WAF`, `DATA-PLAIN`, `K8S-PRIV`.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). Without it the page still works and says that no model answered.
