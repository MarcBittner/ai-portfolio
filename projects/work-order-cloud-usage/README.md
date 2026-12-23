# work-order-cloud-usage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://work-order-cloud-usage-demo.tanglement.dev

![cloud usage and compliance screen](docs/screenshot.png)

A cloud engineer on a government program has to show each month what every Work Order used in AWS and Azure, how much prepaid capacity went unused, what is not tagged, and which workloads sit at the wrong impact level (IL2, IL4, IL5). This page works that out, checks a Terraform plan for security problems and writes the monthly report. All resources, prices and Work Orders are invented.

## Try it

1. Under **Tagging compliance**, on the `vm-gpu-training` row, pick **WO-002** and press **Apply tags**. **Cost assigned to a Work Order** rises from 85.4% to 98.2% and a Terraform block with the new tags appears.
2. Under **Workload placement across impact levels**, on the `eks-partner-gateway` row, press **Plan move to AWS IL5**. **Below required impact level** drops from 1 to 0 and the projected month cost goes up.
3. Under **Terraform plan check**, change `0.0.0.0/0` in the text box to `10.8.0.0/16` and press **Check plan**. **Open plan findings** drops from 5 to 4.
4. Press **Download POA&M CSV** to get the four open items as a file.
5. Under **Monthly report**, press **Build monthly report** to read the report with your changes in it.

**Reset sample data** puts everything back.

## Why it is built this way

- A workload may run at or above its data's impact level, never below. Running higher is allowed but flagged, because it costs more.
- Unused prepay and overrun are projected from month to date use, so there is still time to act.
- The plan check reads `terraform show -json`, the resolved plan, not the source files, so variables and modules are already filled in.
- Your changes stay in your browser and are sent with each request. Visitors cannot affect each other.

## Technical details

- Python 3.11, FastAPI (`/docs`), one plain HTML page with no build step.
- `rules.py` holds the usage, reservation, tagging, placement and plan checks. `data.py` holds the sample data.
- Plan checks cover open ingress (SC-7), wildcard IAM (AC-6), IL5 peering to a lower level (AC-4), old TLS (SC-8) and public storage (SC-7). The control labels are NIST 800-53 identifiers.
- Tests: pytest for the rules and the API, run in CI.
- Not included: connections to real cloud accounts or billing APIs, a full control catalog, sign-in. The plan check is a small rule set and does not replace an assessment.

```sh
docker build -t work-order-cloud-usage . && docker run -p 8080:8080 work-order-cloud-usage
```
