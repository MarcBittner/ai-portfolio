# storage-cluster-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://storage-cluster-review-desk-demo.tanglement.dev

![weekly review screen](docs/screenshot.png)

A manager who runs reliability for a cloud storage service has to know which storage clusters will hurt customers next, whether the uptime promised in contracts will hold, and whether security patches will land on time. This demo puts those answers on one page, names who to escalate to, and drafts the weekly report to leadership. The clusters, incidents and vulnerabilities are invented.

## Try it

1. Open the page. In **Early warning**, find **eu-central-003**: upload latency is still under its paging threshold, and the row says how many days are left before the pager would fire.
2. Read **Recurring causes and action plans**: repeated incidents are grouped by cause, each with an owner, a due date and a test that shows the fix worked.
3. In **Security patch schedule**, note the missed deadlines. Set **Hosts drained per night** to 7 and press **Replan**: the line reads **0 deadlines missed**.
4. Set it to 64 and press **Replan**: waves are marked **capped by capacity**, because no cluster may drop below the hosts it needs to serve peak load.
5. Press **Draft weekly report**. The page says whether a model or the built-in rules wrote the summary, and shows the facts behind it. A rejected model draft is shown with the reason.

## Why it is built this way

- A fixed threshold fires when customers already feel the problem. A straight-line fit over 14 days gives the owning team days of notice, and the same idea is exported as alert rules for the monitoring system to run.
- Code computes every figure. The model only words the summary, and its draft is thrown away if it states a figure that is not in the facts, leaves out a cluster that needs action, reports a missed patch deadline when none is missed, or says a limit is exceeded where it is not.
- Patching is planned against capacity, not only dates: a wave is limited to the spare hosts in that cluster, counting hosts already unhealthy.
- A missed deadline is shown before the night it happens, while there is still time to change the plan.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one static page, no database. The figures are generated in code, so a restart changes nothing.
- `/metrics` in Prometheus format, `/alert-rules.yml` using `predict_linear` for Prometheus or VictoriaMetrics, `/grafana-dashboard.json`.
- Patch runbooks drain hosts through IPVS with `ipvsadm`. Nothing is run against real machines.
- Tests cover the trend forecast, SLA states, the capacity floor in every wave, the report checker and each endpoint.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rules summary is used.
- The checker does not prove the wording is right, so a person reads the report before sending it.
- Not included: sign-in, live metric collection, ticket creation, seasonal forecasting.

One command to run it locally:

```sh
docker build -t storage-cluster-review-desk . && docker run -p 127.0.0.1:8080:8080 storage-cluster-review-desk
```
