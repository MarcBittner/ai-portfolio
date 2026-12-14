# appsec-scanner-orchestration

Security teams run several open-source scanners and get several piles of output in different shapes. This service pulls them into one stream: it normalizes the output, merges duplicates, decides what is a real page and what is noise, ranks what is left by reachability, chains findings into proof-of-concept attack paths and writes Kyverno policies so the Kubernetes mistakes cannot ship again.

The target is a made-up payments service (Python FastAPI back end, TypeScript React front end, Postgres, Helm on EKS, Terraform). The scanner output is recorded in each tool's own shape (semgrep, trivy, gitleaks, checkov). Every name, advisory id and secret is invented, no socket is opened and nothing real is scanned.

**Live:** https://appsec-scanner-orchestration.demo.tanglement.ai (synthetic data only; the developer notes use the shared free gateway and are labelled with the tier that answered).

## Try this (about two minutes)

1. Press **Run all four scanners**. 18 raw lines become 17 findings (two semgrep rules fire on the same SSRF line) and 12 open ones.
2. Press **Open the SSRF finding**. It ranks first: reachable from an unauthenticated webhook, and two rules agree. The developer note is written by the model and labelled; the verdict and the reasons come from code.
3. Press **Show the cloud-credentials chain**: SSRF, a node metadata setting and a wildcard IAM policy become one critical path to customer statements. Cutting the metadata setting breaks it.
4. Press **Generate the Kyverno policies**: only the open Kubernetes findings get one (no privilege escalation, no mutable image tag, a generated default-deny NetworkPolicy).
5. Read the table at the bottom: pages with and without orchestration, scored against seeded labels.

## What it shows

- Adapters for four tools with different schemas into one finding model, and a dedupe key that merges rules from different tools.
- Triage with reasons: test-only files, dev-only dependencies, a sanitized sink, a documented placeholder secret and an unfixable base-image advisory are suppressed or tracked, each with the reason on the finding.
- Chaining: a chain is reported only when every link is an open finding; suppress one and the chain disappears.
- Policy-as-code generated from findings.
- The model only phrases the developer note; every status, score and chain is code, and without a gateway a deterministic template is used and labelled.

## Limits

The target and its labels are synthetic and seeded by the author, so the 12-of-12, zero-false-alarm result shows the pipeline's mechanics, not a real-world hit rate. The proof-of-concept steps are simulated in-process.

## Run locally

```bash
cd projects/appsec-scanner-orchestration
./run.sh setup
./run.sh eval
./run.sh serve   # http://127.0.0.1:8031
```

## Technical details

Python 3.11, FastAPI, pydantic; single-file browser UI. `core.py` normalizes, dedupes and triages; `chains.py` joins findings; `kyverno.py` renders policies; `evaluate.py` scores against `data.TRUTH`. Endpoints: `GET /health`, `POST /api/scan`, `POST /api/explain`, `GET /api/evaluate`, `GET /api/target`. Tests: `tests/` (pytest).
