# Orbit data freshness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://orbit-data-freshness-slo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A network of radars tracks objects in orbit. When its data arrives late, a collision
warning is late too. This app shows the on-call engineer which stage is falling behind,
what probably caused it, and which fixes are safe to run.

**Live demo: [orbit-data-freshness-slo.demo.tanglement.ai](https://orbit-data-freshness-slo.demo.tanglement.ai)**

The radar sites, services, readings and incidents are invented, and the fixes are simulated.

![Four pipeline stages with burn rates, one of them paging](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/orbit-data-freshness-slo/docs/main.webp)

## Try it

1. The page opens on "Orbit updates go stale after a release". The orbit-determination stage is paging and the others are quiet.
2. Press **Run the investigation**. The rules give a cause and light up the evidence. A configured model is also asked for a reading.
3. Press **Move radar-site-2 to its backup link**. It is blocked, with the reason. Then press **Roll the EKS deployment back to the previous image**: the 5-minute burn rate drops and the alert goes quiet.
4. Press **Write the postmortem** for the summary, timeline, follow-ups and audit log.
5. Press **A breakup event floods the pipeline**, then **Run the investigation** and **Replay the late observations**. The replay is blocked because some observations have no id.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Five seeded incidents, including a harmless two-minute spike |
| Freshness SLOs and error budget | Shows each stage's target, burn rates and remaining budget |
| Investigate | Rules give a verdict, sometimes "unknown", and a model may add a second opinion |
| Act | Five actions that pass through a gate before they run |
| Postmortem and control evidence | A written report, and some audit entries mapped to NIST 800-53 controls |
| Check the checker | Runs the rules and gate over 40 variants |

## How the AI is kept honest

- **Rules pick the cause.** The suggested action and the gate follow the rules, not the model. The limit: the rules are hand-written patterns for these incidents.
- **A model's citations are checked.** In a reply that names a listed cause, a cited item that starts with an unknown evidence id gets the reading marked rejected. The limit: further ids in the same item or in the model's sentence are not checked, and a real id proves nothing about the cause.
- **Figures in the model's summary are looked up.** A made-up figure such as 987654 gets the model's summary replaced by one from code. The limit: the check is crude, and numbers in words, stray commas or known pieces put together wrongly get through.
- **A fix runs after the gate allows it and an approver is sent.** The limit: nobody signs in, the approver box is prefilled, and two spaces count as a name.
- **A changed audit entry shows up.** Each entry is hashed with the hash before it, and a check recomputes them. The limit: the hashes use no secret key, so recomputing them passes, and so does removing the last entries.

![A blocked failover and an approved rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/orbit-data-freshness-slo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Seeded telemetry] --> A
  A --> R[Burn rates and rules]
  A -->|if configured| M[Model gateway]
  A --> G[Action gate]
  A --> L[Audit log and postmortem]
  R --> Y[deploy/rules.yaml]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Data | Seeded telemetry and incidents held in memory |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Deploy files | Alert rules in YAML, a Terraform file and an Argo Rollouts canary |
| Tests | pytest and a regression script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/orbit-data-freshness-slo
pip install -e ".[dev]"
pytest -q
python -m orbitslo.evaluate
uvicorn orbitslo.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to add the model. Without it the rules run alone and the page says so.

## Technical details

- **Alerts:** a page compares a long and a short window: 1 hour with 5 minutes, or 6 hours with 30 minutes. A ticket uses 3 days with 6 hours.
- **Budget:** the data covers three days. The rest of the 30-day window is assumed to burn at 20% of budget.
- **Deploy files:** `deploy/rules.yaml` is generated from the SLO definitions, and a test compares them. The demo does not apply the Terraform or run the canary.
- **Privacy:** there is no sign-in. The model receives the incident evidence, with the incident id as a visitor id.
- **State:** up to 200 incident sessions in memory, lost on restart.
- **Eval:** the variants were written alongside the rules. It says nothing about real incidents.
- **Not included:** real telemetry, real production changes, an assessed control mapping.
