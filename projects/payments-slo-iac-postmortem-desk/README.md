# Payments SLOs, Terraform and blameless post-mortems on Google Cloud

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A fictional card-payments platform runs on Google Cloud: card authorization, virtual card issuing and expense sync. This is the reliability engineer's desk for it, in three screens: set measurable promises and see when they are at risk, keep the monitoring that enforces them in Terraform, and turn an incident into a blameless write-up whose actions are mostly automation.

**Live:** https://payments-slo-iac-postmortem-desk-demo.tanglement.ai · all data is generated and nothing touches a cloud account.

## Try it (about three minutes)

1. **Promises.** Open "Issuer-gateway timeout shortened in a release". Card authorization shows a 100x burn over one hour and 17x over six, so the page alert fires while the other two services stay quiet. Switch to "Database connections exhausted at month-end batch": the burn is 12x, below the 14.4x page line, so only the ticket alert fires. That is the gap the third screen reads out.
2. **Infrastructure code.** Choose "someone loosened the page alert in the console". The plan shows one high-risk update (threshold 36.0 live, 14.4 in code). Choose the orphan policy: a low-risk destroy. Open the generated Terraform to see the SLO and alert resources for `dev` or `prod`.
3. **Post-mortem.** Pick an incident. The timeline uses the same burn numbers as screen one, the contributing factors name systems and conditions, and the actions split into automation and process. Paste your own write-up into the box: "human error" or "Dana forgot to" is flagged with a reason.

## Why it is built this way

Alerts fire on how fast the error budget burns across a long and a short window together, so a blip does not page and a real outage does. Slow burns that stay under the page line still get a ticket. The Terraform is generated from the same SLO definitions the dashboard reads, so a hand edit shows up as a plan diff rather than as a surprise during the next incident.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Run: `pip install -e .[dev] && uvicorn sredesk.api:app --app-dir src`; tests: `pytest -q`.
- `slo.py`: 720 hourly (requests, bad) points per service from a seeded generator; burn rate = bad ratio over a window / (1 - target); page = 14.4x over 6 h and 1 h, ticket = 1x over 72 h and 6 h. Hourly resolution means the short windows are coarser than a real 5-minute window.
- `iac.py`: renders `google_monitoring_slo` and `google_monitoring_alert_policy` resources per environment, computes a plan against a simulated live state, and checks that every service has an SLO and both alerts.
- `incident.py`: scenario timelines whose numbers are filled from `slo.py`, and a rule-based blameless-language check (regex phrases and "Name + verb" subjects). It is a lint, not a judge.
- Endpoints: `/health`, `/api/slo/{scenario}`, `/api/iac/hcl/{env}`, `/api/iac/plan/{env}/{scenario}`, `/api/incident/{scenario}`, `POST /api/blameless`.
