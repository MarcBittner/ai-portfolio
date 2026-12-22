# aks-incident-cause-finder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aks-incident-cause-finder-demo.tanglement.dev

![on-call queue and the cause of the first incident](docs/screenshot.png)

An on-call engineer is told that something is broken and has to find out why. This demo takes three alerts from a crypto transfer platform on Azure Kubernetes Service (AKS): failing transfers, a jump in the log bill and slow quotes. For each one it tests the likely causes against requests, logs, pods and deploys, proposes a lasting fix and drafts the postmortem. All data is invented.

## Try it

1. The page opens on **Transfers are failing**. The green box says **bad deploy**: the new version fails 17.9% of requests, the old one 0.04%.
2. Click **Log Analytics bill jumped**. Requests look healthy, yet one debug message has multiplied the log volume. The box shows the extra gigabytes and dollars a day.
3. Under **Causes tested**, open any **Azure Monitor query** to see how you would check that line on a real system.
4. Press **Replay with the fix**. A table compares the same traffic with and without the fix, and a green line appears on the charts.
5. Press **Draft postmortem**. You get a timeline, impact, evidence, the causes ruled out and the actions with an owner for each. Change **Log price per GB, USD** and press it again to reprice the impact.

Click **Quotes are slow** as well: a service was deployed just before the slowdown, but it was a different service, so the deploy is ruled out and load is blamed.

## Why it is built this way

- A cause is named only when all of its checks pass and no other cause also does. Otherwise the screen says no single cause is supported.
- The analyzer never sees which fault was injected. It reads only the telemetry and the list of changes, and the tests run it on 25 different random data sets per incident.
- Log ingestion has its own alert. A logging change breaks no requests, so error alerts would never fire.
- The rules are plain code, not a language model, so an engineer can see why each cause was kept or dropped.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). One static page with SVG charts, no build step.
- `telemetry.py` creates four hours of per-minute data for four services from a fixed seed. `analyze.py` holds the three alert rules (including a two-window error budget burn rate) and the cause checks. `remedy.py` writes the fix, a Terraform `azurerm_monitor_scheduled_query_rules_alert_v2` rule with its query, and the postmortem.
- Tests: the right cause on 25 seeds for each incident, silence on healthy services, the replayed fix, and the API.
- Not included: a connection to a real Azure subscription or cluster. The queries and Terraform are shown as text and have not been run or applied. The replay is a simulation.

```sh
docker build -t aks-incident-cause-finder . && docker run -p 8080:8080 aks-incident-cause-finder
```
