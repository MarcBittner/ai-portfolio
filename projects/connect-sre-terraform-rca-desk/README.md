# Contact center reliability desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://connect-sre-terraform-rca-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The people who run a phone support center on Amazon Connect have three recurring questions.
Is this infrastructure change safe to apply? Which change broke the calls? Did the recovery
drill meet its targets? This app answers them on sample data with rules you can read.

**Live demo: [connect-sre-terraform-rca-desk-demo.tanglement.ai](https://connect-sre-terraform-rca-desk-demo.tanglement.ai)**

The plans, incidents and drills are invented. Nothing calls AWS.

![A blocked infrastructure change with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connect-sre-terraform-rca-desk/docs/main.webp)

## Try it

1. Press **Rename the production Connect instance alias and tighten the recordings bucket**. The verdict is BLOCK, with each finding, its reason and read-only AWS commands to run first.
2. Press **Add an overflow queue and raise a Lambda timeout**. The verdict is APPLY with no findings.
3. Press **Answered contacts fell to zero after a flow publish**. The app names a concurrency change just before the drop, shows the fall and the time to recover, and lists follow-ups.
4. Press **Latency alarm with only an unrelated change in the window**. No incident is declared.
5. Press **Failover with a stale replica**. The drill fails both its recovery time and its data loss target.

## What it does

| Part | What it does |
|---|---|
| Terraform plan review | Reads a sample plan and returns apply, review or block with findings and check commands |
| Incident RCA | Compares a metric's lowest point with its average before onset and picks a likely change |
| Disaster-recovery drill | Works out recovery time and data loss from the drill's timestamps and passes or fails it |

## Why it is built this way

- **The verdict comes from a short list of rules.** It flags replacing a Connect instance, number, flow, queue, bucket or key, versioning or key rotation going off on a bucket or key, and a security group rule with 0.0.0.0/0. Deleting a Connect instance outright is not flagged, and neither is an IPv6 range.
- **Evidence is a command to run, not a result.** For a changed resource of a known type the app prints a read-only AWS command. It does not run it, so the reader has to.
- **A small dip is not called an incident.** The lowest point of the series must be about 20 percent or more under the average before onset, and suspects are changes in the 15 minutes before onset. Among several, a change whose detail mentions concurrency wins, which is a rule of thumb for this scenario.
- **A drill without a data check fails.** Recovery time and data loss are recomputed from timestamps against 60 and 15 minutes, and unchecked restored data fails the drill however fast it was. The times carry no date, so a drill crossing midnight would be scored wrongly.

![An incident with its timeline and likely cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/connect-sre-terraform-rca-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Rules engine]
  F[Sample plans, incidents, drills] --> E
  E --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, served by Uvicorn |
| Page | One plain HTML file with its own script |
| Data | Synthetic estate held in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/connect-sre-terraform-rca-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Input:** the app reviews its three sample plans, two incidents and three drills. It has no upload and takes no plan or log of yours.
- **Sample shapes:** they follow the style of `terraform show -json`, CloudTrail and CloudWatch.
- **Follow-ups:** the incident follow-ups are fixed text for the sample scenario, not derived from the cause.
- **Recovery time of an incident:** taken from a recovery point stored with the sample, not detected from the metric.
- **Privacy:** there is no sign-in and nothing is stored. No model is used.
- **Tests:** verdicts for the three plans, both incidents, drill scoring and some of the API routes.
