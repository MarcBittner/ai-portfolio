# Delivery, infrastructure code and self-healing on Google Cloud

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small data and AI platform runs on Google Cloud: two FastAPI services and an ETL worker on Cloud Run, a Next.js console on Vercel, a React Native app on Expo, with BigQuery, Firestore, Cloud Storage and Vertex AI Search underneath. This is the platform engineer's side of it, in three screens: ship changes safely, keep the cloud equal to the code, and fix what breaks before a person is woken, with nobody being the only one who can.

**Live:** https://gcp-delivery-drift-self-heal.demo.tanglement.ai · the platform is fictional, every number is generated, and nothing touches a cloud account.

## Try it (about three minutes)

1. **Ship.** Pick `ingest-api` and the `bad-release` change. Tests pass, the new revision gets 10% of traffic, the gate sees 6.4% errors and sends traffic back to the old revision. Switch to `failing-test` and nothing is built. Switch the service to `console-web` or `field-app` and the same idea runs on Vercel and Expo. The pipeline file for each service is generated and shown underneath.
2. **Infrastructure as code.** Open `security-slip`. A bucket was opened up by hand, point-in-time recovery was switched off, and an unknown bucket exists. The plan marks the security items high risk, fixes the managed ones, and leaves the unknown bucket for a person instead of deleting it. Below, render the same code for `staging` and see a different, smaller environment with a stable fingerprint.
3. **Detect and self-heal.** `etl-stalled` and `bad-revision` fix themselves, verify the signal recovered, and page nobody. `agent-quota` cannot be fixed automatically, so it escalates, and because the primary on-call does not answer, the secondary takes it. The table under it shows who can deploy each service and flags `field-app`: one person only.

## Why it is built this way

- **A gate that can say no.** The canary or end-to-end check decides promotion, and a failure reverses the release without a person in the loop.
- **Code is the source of truth.** The plan changes only what the code owns. Anything it does not know about is reported, never removed.
- **Heal, then check it healed.** An automatic fix counts only if the signal is back under its threshold afterwards; otherwise it escalates with the evidence attached.
- **No single person.** Escalation has three levels with timeouts, and the coverage table checks for services only one person can deploy.

## What it does not do

It generates its signals and its "live" state instead of reading Cloud Monitoring or the Google APIs, and the workflow files and Terraform are rendered text that is not applied anywhere.

## Technical details

Python 3.11, FastAPI, one static page, no database, no model calls.

- `pipeline.py` renders a GitHub Actions workflow per service kind (Cloud Run, Vercel, Expo) and simulates a run per change type.
- `iac.py` renders Terraform for Cloud Run, BigQuery, Firestore, Cloud Storage and Vertex AI Search from one spec, diffs it against a generated live snapshot, and applies the plan to managed resources only.
- `ops.py` generates an hour of signals, evaluates alert rules (threshold held for a number of minutes), runs the remediation, verifies it against the signal, and walks the escalation ladder.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn platformops.api:app --port 8080
```
