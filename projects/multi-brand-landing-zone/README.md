# multi-brand-landing-zone

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![screen](docs/screenshot.png)

A company that runs several storefront brands wants to add one more. You describe the change in plain words. A language model reads it, code checks it against the rules, and you get the Terraform, Argo CD and alerting files for the new brand. A person approves before anything syncs.

**Live:** https://multi-brand-landing-zone.demo.tanglement.ai. The company, brands and traffic are fictional, and nothing touches a real cloud.

## Try it in three minutes

1. Keep **New brand, passes** and press **Plan it**. The table shows each value and whether the model or the parser read it. Five gates pass.
2. Press **Sync** before approving: it is refused. **Approve**, then **Sync**. The audit log holds three chained entries.
3. Open the generated files: the organization and guardrail policy, one stack per environment, the Argo CD sets (production syncs by hand), the checkout burn-rate rules and the pipeline.
4. Pick **Risky ask, blocked** and plan it. A public bucket, admin access, skipping approval, an impossible availability target and a budget that cannot work are all refused, with reasons.
5. Under **Checkout SLO alerts**, compare the payment outage (page) with the slow leak (ticket) and the short blip (nothing).
6. Run the offline eval.

## Why it is built this way

- The model only reads and writes prose. A value it returns is dropped unless the request actually says it, and no model output is ever pasted into Terraform or YAML.
- Gates are plain code, so request text cannot talk its way past them.
- One burn-rate table drives both the Prometheus rules and the in-page evaluation, so they cannot drift apart.
- Cost is checked against the budget before approval, next to the availability target, because the two trade against each other.

## Technical details

Python 3.11, FastAPI, one static page. State is in memory.

| File in `src/landingzone/` | What it does |
|---|---|
| `intent.py` | request to typed intent; model proposal checked against the text, deterministic parser underneath |
| `gates.py` | region, availability target, budget, card-data isolation, forbidden asks |
| `render.py` | Terraform (AWS Organizations, SCP, VPC, private EKS, KMS, S3, budgets), Argo CD ApplicationSets, PrometheusRule groups, GitHub Actions with OIDC |
| `burn.py` | multiwindow burn-rate alerting: page at 14.4x (1h and 5m) or 6x (6h and 30m), ticket at 1x (3d and 6h) |
| `note.py` | incident note; rejected if it states a number that is not in the computed facts |
| `audit.py` | approval state machine and hash-chained log |

Model calls go to the shared gateway (`LLM_GATEWAY_URL`). Without it, or if it fails, the parser and a facts-only note are used and the page says so.

```
pip install -e ".[dev]" && pytest -q
python -m landingzone.evaluate        # offline eval, non-zero exit on regression
uvicorn landingzone.api:app --port 8080
```

Limits: the generated files are a skeleton (no NAT or ingress, no state backend, cost figures are a rough floor, not a quote). The Terraform passes `terraform validate` and the alert rules pass `promtool check rules`; neither has been applied to an AWS account. The eval set is small and hand-written, and the parser does not handle phrasing far from it.
