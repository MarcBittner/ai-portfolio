# cluster-layer-change-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cluster-layer-change-desk-demo.tanglement.dev

![blast radius of a prod node size change](docs/screenshot.png)

A platform team runs dozens of Kubernetes clusters from shared configuration. A one line change to a shared setting can rebuild node pools in production, or quietly stop an alert from ever firing. This desk shows which clusters a change reaches, what it does to each one and where it must stop, before anything is applied. The fleet is invented.

## Try it

1. Press **Bigger prod nodes**. The counts read 14 of 24 stacks touched, 14 node pools replaced, 2 keep an override. Scroll to the bottom of the table: those 2 say which cluster layer pins them.
2. Click the stack **aws-use1-prod-a**, then the tab **stack.tfvars.json**. The diff shows the machine type going from `m6i.2xlarge` to `m6i.4xlarge`.
3. Press **Approve and apply prod (14)**. The rows turn to *applied*. Nothing real is changed.
4. Press **Trim scrape jobs to save metrics cost**. 23 stacks are blocked because the Cilium alert would go blind, and **Apply dev** is disabled.
5. In **Fleet today** at the bottom, `aws-apse1-prod-a` already has a blind alert, `DnsServfail`, caused by its own cluster override.

## Why it is built this way

- Five layers (global, cloud, environment, region, cluster), later wins, and every value remembers which layer set it. That answers "why did this cluster not change?".
- Alerts and collector scrape jobs come from the same configuration, so a change that removes a metric is caught as a blind alert.
- A block comes only from what the change itself alters. Existing problems show in the fleet table and do not stop unrelated work.
- Waves go dev, staging, prod. Prod always needs an approval, and a blocked stack stops its wave on the server, not only on the button.

## Technical details

- Python 3.11, FastAPI, one plain HTML page. Config, plan and gates live in `src/layerdesk/`.
- For each cluster it generates Terraform variables, a Spacelift stack entry, an OpenTelemetry collector config, Prometheus alert rules and a Grafana dashboard.
- `terraform/gcp` and `terraform/aws` hold the GKE and EKS stacks those variables feed. They passed `terraform validate`; the generated rules passed `promtool check rules` and the collector configs `otelcol validate`. Those three checks were run by hand, not in CI.
- The plan preview is computed from the layers. It does not run `terraform plan` or call any cloud, and it does not call Spacelift.
- Tests (pytest, run in CI): layer precedence, blast radius counts, every block rule, wave order, and that generated files parse and match the Terraform variables.
- Not included: sign-in, stored history (plans are kept in memory), VM workloads outside the clusters.

```sh
docker build -t cluster-layer-change-desk . && docker run -p 8080:8080 cluster-layer-change-desk
```
