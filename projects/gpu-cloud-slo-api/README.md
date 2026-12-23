# gpu-cloud-slo-api

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gpu-cloud-slo-api-demo.tanglement.dev

![service levels, paging and signals for a GPU cluster](docs/screenshot.png)

Whoever runs a GPU cloud gets warnings from servers, graphics cards and network gear all day. Most never hurt anyone. This app works out which warnings come before customers lose work, builds the service levels from those, and pages a person only when the allowance for bad time is being used up quickly. All the data is invented.

## Try it

1. Open the page. Every warning counts as bad time, so all three cards read **budget spent** and burn paging sends 252 pages, 200 of them for nothing.
2. Press **Keep only signals that predict user impact**. The cards read **within budget**, and burn paging drops to 46 pages with none for nothing. It pages 48 of 55 failures, down from 54.
3. Under **Signals**, tick **System pod restarting** under **In SLO**. It was followed by user impact only 1 % of the time; watch **Node ready to run jobs** change.
4. Under **Diagnose**, press **Show evidence** on the first row. You see which warnings fired on that machine and how long before customers were hit.
5. Under **API for platform administrators**, press **Prometheus rules**. The alert rules for your choice appear with the request that made them.

## Why it is built this way

- A warning is judged by what followed it, not by how severe it sounds. A lost power supply backup sounds serious and never stopped a job here.
- Paging watches how fast the error budget burns over a long and a short window, so a brief blip stays quiet and a recovered fault stops paging.
- Paging is judged per group of eight machines. Across the whole cluster one broken machine would be diluted away.
- The definition travels in the request. Two people can compare two definitions and nobody changes a shared setting.

## Technical details

Go 1.22, standard library only. One binary holds a seeded simulator (32 nodes, 30 days, five-minute steps, 12 signals, 55 user-visible failures of which 3 have no warning), the SLI and burn-rate evaluation, the HTTP API and one static page.

| Request | Returns |
|---|---|
| `GET /api/v1/reliability` | every SLO, error budget and paging quality |
| `GET /api/v1/slos`, `/signals`, `/alerts`, `/incidents`, `/incidents/{id}` | the parts on their own |
| `GET /api/v1/rules` | Prometheus recording and alert rules |
| `GET /metrics` | SLO state in Prometheus text format |
| `GET /openapi.json` | the API description |

Query parameters: `signals`, `target_node`, `target_gpu`, `target_fabric`, `fast_burn`, `slow_burn`.

Tests cover which signals are kept, that the choice restores the budgets and removes noise, that both burn windows are needed, and the API's answers and rejections.

Not included: live collection from any of these sources, storage, authentication. The signal names are illustrative, the rules expect a metric named `platform_signal_firing`, and they have not been loaded into a Prometheus server.

Run it: `go run .` then open http://localhost:8080
