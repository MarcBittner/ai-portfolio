# Agent telemetry routing desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

![Following one agent run, with the broken hop marked](docs/screenshot.png)

Engineers on a government-cloud Kubernetes platform start running LLM agents inside their CI/CD pipelines. Someone has to decide how those agents are traced, which of the resulting logs the security team pays to keep in its SIEM, and which cluster problems page a human. This app shows those decisions on a made-up AKS cluster in Azure Government.

**Live:** https://agent-telemetry-routing-desk.demo.tanglement.ai · All data is made up. Nothing connects to a real cloud.

## Try it (about 3 minutes)

1. **Follow an agent** opens on a run whose trace is broken. Each agent has a short-lived identity. The timeline shows pipeline job, agent plan, model gateway calls, repo read and merge request. Red marks the hop that dropped the trace id and the identity, and the fix names the service.
2. **Log routing**: all events go to the SIEM at first (volume and monthly cost shown). Press `tuned` to route by rule: audit and errors to the SIEM, the rest local, debug dropped. Press `audit-kept-local` to see the check that audit events must always reach the SIEM fail.
3. **Cluster alerts**: a node that is not ready, one under memory pressure and one with heavy CPU throttling, each with the Prometheus expression that fires.
4. **Gov boundary**: one exporter still sends to a commercial endpoint; the row says what to change.

## Technical details

- FastAPI, one static page, no database; the data is generated from fixed seeds so every run is the same.
- Trace analysis (`core.analyse_trace`) walks parent ids, trace ids and the identity on every span. A break is a span with no parent or a changed trace id.
- Routing (`core.route`) is first-match-wins over `service` and `level`; cost uses a flat per-GB SIEM price scaled to 40 GB/day of raw logs. It is a model, not a quote.
- Alert expressions are standard `kube-state-metrics`, `node_exporter` and cAdvisor series; the demo evaluates simple thresholds over the made-up node table instead of running Prometheus.
- No model is called. It is a design aid for the telemetry plan, not a FedRAMP assessment.
- Tests: `pip install -e .[dev] && pytest`.
