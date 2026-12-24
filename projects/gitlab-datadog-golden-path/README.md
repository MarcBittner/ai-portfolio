# Golden Path Desk for GitLab and Datadog

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gitlab-datadog-golden-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A platform team looks after services that many product teams ship. Before a release goes live, someone
has to know that its tests passed, that production still matches its template, and that the service has
not failed too often this month. This app answers that on one screen, and gives a new service the same
setup as the others.

**Live demo: [gitlab-datadog-golden-path-demo.tanglement.dev](https://gitlab-datadog-golden-path-demo.tanglement.dev)**

All services and numbers are invented. The app does not connect to GitLab, Datadog or a cloud account.

![Four services with their error budget, alerts and release status](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gitlab-datadog-golden-path/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Promote to production** with `eligibility-lookup` selected. It is refused, because two production settings were changed by hand.
2. Press **Apply Terraform to fix drift**, then **Promote to production** again. The **Production** column now reads 5.3.0.
3. Click `notice-delivery`. Both monitors read "firing". Press **Roll back** and they turn quiet.
4. Under **Add a service**, type `payment-status-api` in **Service name** and `payments` in **Team**. Press **Create from golden path**, then pick a file under **File** to read what the service receives.
5. Press **Promote to production**. It is refused, because the pipeline has not run. Press **Run pipeline** and promote again: version 0.1.0 goes live.

## What it does

| Part | What it does |
|---|---|
| Services on the platform | Versions, availability, error budget left, alerts and whether a release may go out |
| Promotion gate | Five checks for the selected service, each with its result and detail |
| Datadog burn-rate monitors | A fast and a slow monitor, with the current rate and the threshold |
| Terraform drift in production | Settings that differ from the template, shown when there are some |
| Add a service | Creates a service and five files: pipeline, Terraform, two modules and a gate script |

## Why it is built this way

- **One failed check stops the release.** The gate looks at the pipeline, an error budget of at least 25%, the alerts, drift and the metric tags. Limit: the pipeline, the traffic and the drift are simulated. Each sample service carries the right tags, so that check does not fail here.
- **An alert needs two time windows.** The fast monitor looks at 1 hour and 5 minutes, the slow one at 6 hours and 30 minutes, and both windows have to be over the limit. Limit: errors that stay under 6 times the allowed rate raise no alert. They show up later as a smaller budget.
- **A new service gets its pipeline, objective and alerts together.** They come from one template, filled in with the name, team, target and latency limit. Limit: they are text to copy. The app's tests read the pipeline as YAML but do not run it, or the Terraform.
- **The generated pipeline checks the error budget before production.** The production job is started by hand and waits for the gate script. Limit: a first release has no objective to read, so the script lets it pass. It also passes if the id of the objective cannot be read.

![A refused release, with the gate checks and the settings changed by hand](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gitlab-datadog-golden-path/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser] -->|JSON| A[FastAPI app]
  A --> P[platform.py: services, gate, alerts]
  A --> T[templates.py: files for a new service]
  T --> M[Terraform modules: service, observability]
  T --> S[slo_gate.py]
  P -->|same budget formula| S
  A -.->|only if an agent address is set| D[telemetry.py: request metrics]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, served by Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Generated files | GitLab CI, Terraform for AWS and Datadog, and a Python gate script |
| Tests | pytest with the FastAPI test client, and PyYAML to read the pipeline |

## Run it

Needs Python 3.11 or newer. Start in the repository root, then open <http://localhost:8080>.

```bash
cd projects/gitlab-datadog-golden-path
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn goldenpath.api:app --port 8080
```

## Technical details

- **Error budget:** the share of allowed failures over 30 days that is left. A rollback calms the alerts, but the budget already spent stays spent.
- **Modules:** `service` holds an image store, a log group kept for 365 days or more, and an encryption key. `observability` holds the availability objective, the two burn-rate monitors and a latency monitor.
- **Gate script:** `ci/slo_gate.py` reads the objective's history from Datadog and exits 1 when less than 25% of the budget is left.
- **Metrics:** the app sends a count and a duration for each request when `DD_AGENT_HOST` is set.
- **Privacy:** there is no sign-in. Services you add are held in memory, shared by everyone who has the page open, and gone after a restart. The desk holds 20 services at most.
- **Tests:** the gate's rules, the alerts, the generated pipeline, the gate script against a made-up answer from Datadog, the metrics, and the API.
- **Not included:** the service's own image and servers, and the secrets a real pipeline needs. No language model is called.
