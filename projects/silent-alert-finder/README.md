# silent-alert-finder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://silent-alert-finder-demo.tanglement.dev

![coverage of 36 clusters with one blind alert traced](docs/screenshot.png)

A platform team runs dozens of Kubernetes clusters from shared settings. If one setting stops a metric before it is stored, the alert on that metric never fires and the dashboard stays quiet. This demo finds those alerts, shows which setting caused each one, and plans the fix. The clusters and settings are invented.

## Try it

1. The top of the page reads **83** alerts that cannot fire, on **28** clusters.
2. In the table, click the red square for **aws-use1-prod-1** in the **Cilium** column. The right panel shows the metric passing **Scrape** and stopping at **Relabel filter**, set by layer **cloud.aws**.
3. Press **Check change**. The layer is `env.prod` and the pattern `kube_pod_.*`. The message says the change is blocked, and the new blind spots turn yellow. Press **Clear change**.
4. Under **Root causes and rollout**, find **18 blind: dropped by collector**. Press **Apply dev**, **Apply staging**, then each **Approve and apply prod** button. The count at the top drops to **65**.
5. Press **Show Terraform for alert rules**. Below the alerts is a guard per cluster that raises an alert when a metric stops arriving.

## Why it is built this way

- Each alert is traced hop by hop, because "the alert exists" says nothing about whether its metric arrives.
- Settings are merged global, cloud, env, region, cluster, and each value remembers its layer, so the fix lands where the mistake is.
- The fix for a cost filter keeps the filter and excludes only the series an alert reads. Prometheus regexes have no lookahead, so it marks those series first and the drop rule skips them.
- Guards use `absent_over_time` against the list of clusters. A guard built from the cluster's own metrics could not fire when everything goes to the wrong tenant.

## Technical details

- Python 3.11 and FastAPI, with one static page. Settings are in `config/layers.yaml`, alerts in `config/alerts.yaml`.
- For each cluster it renders an OpenTelemetry Collector config (Prometheus receiver, remote write to a Mimir tenant).
- `terraform/alerts` holds the Mimir rule groups and guards. `terraform/stacks` declares one Spacelift stack per cluster, with staging after dev and prod after staging. Both passed `terraform validate`; neither is applied anywhere.
- Tests (pytest) cover each seeded fault, the layer order, that applying every fix leaves nothing blind, the rendered relabel rules, rollout order and input checks. CI runs them with ruff.
- Not included: a real Prometheus, Mimir or cloud account. Sample counts are fixed estimates, and rollout progress lives in the browser tab.

```sh
docker build -t silent-alert-finder . && docker run -p 8080:8080 silent-alert-finder
```
