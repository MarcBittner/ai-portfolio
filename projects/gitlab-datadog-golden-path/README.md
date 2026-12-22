# gitlab-datadog-golden-path

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gitlab-datadog-golden-path-demo.tanglement.dev

![golden path desk](docs/screenshot.png)

A platform team looks after services that many product teams ship. Before a release goes to production, someone has to know that the pipeline passed, that production still matches its template, and that the service has not already failed too often this month. This demo puts those answers on one screen and gives a new service the same setup as all the others. All services and numbers are invented.

## Try it

1. Press **Reset sample data**, then **Promote to production** with **eligibility-lookup** selected. It is refused: two production settings were changed by hand.
2. Press **Apply Terraform to fix drift**, then **Promote to production** again. **Production** now reads 5.3.0.
3. Click **notice-delivery**. Both burn-rate monitors read **firing**. Press **Roll back** and they turn **quiet**.
4. Under **Add a service**, type `payment-status-api` in **Service name** and `payments` in **Team**, then press **Create from golden path**.
5. In **File**, pick `.gitlab-ci.yml`, `main.tf` or a module to read what the new service receives. Press **Run pipeline**, then **Promote to production**.

## Why it is built this way

- One template produces the pipeline, the Terraform and the monitors, so a new service cannot start without an objective or an alert.
- Alerts use two windows each. The long one shows the problem is real, the short one shows it is still happening.
- Production deploy is manual and waits for the error budget check, so a service that is already failing does not get a new release by default.
- Changes made by hand are shown as drift and undone by applying the template again.

## Technical details

- Python 3.11 and FastAPI, one plain HTML page, one container. State is in memory, shared by visitors and cleared on restart.
- The screen simulates pipeline runs, deploys, traffic and drift. It does not call GitLab, AWS or Datadog.
- The generated files are real: a GitLab CI pipeline with GitLab-managed Terraform state, an AWS module (image repository, encrypted log group), a Datadog module (availability objective, two burn-rate monitors, latency monitor) and `ci/slo_gate.py`, which reads the Datadog SLO history API.
- The app sends DogStatsD request metrics tagged `env`, `service` and `version` when `DD_AGENT_HOST` is set.
- Tests cover the gate rules, the alerts, the generated pipeline, the gate script against a stand-in Datadog response, the metrics packet and the API.
- Not included: sign-in, a database, the service's own container image and compute, the CI variables a real project would need.

```sh
docker build -t golden-path . && docker run -p 8080:8080 golden-path
```
