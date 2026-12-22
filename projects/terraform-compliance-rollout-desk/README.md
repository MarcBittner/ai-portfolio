# terraform-compliance-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://terraform-compliance-rollout-desk-demo.tanglement.dev

![blocked pipeline with drift and compliance failures](docs/screenshot.png)

A team running health-care systems on AWS needs its infrastructure to match the code, pass its compliance rules and ship without outages. This desk finds changes made by hand, checks the controls and only releases through a staged rollout that backs itself out. The estate is simulated and nothing touches a cloud account.

## Try it
1. The page opens with five hand edits ticked. Press **Run drift and compliance pipeline**: the gate is **blocked** by 5 drift findings and 4 high compliance findings.
2. Press the **Apply** button under each of the five drift findings. Each shows its Terraform change. The gate turns **green, deploy allowed**.
3. In **3. Safe release** choose **Canary** and **Error spike appears at 25% traffic**, press **Run release**: it rolls back at 25% of traffic.
4. Choose **Blue-green** with the same fault and press **Run release**: all traffic meets the fault before it rolls back.
5. Press **Reset to all hand edits**, then **Run release**: the gate blocks the deploy.

## Why it is built this way
- The checks parse the real Terraform files in `infra/`, so a change to a file changes the result.
- Each finding names its HIPAA, SOC 2 and ISO 27001 control.
- A release cannot start while drift or a high finding is open, and rollback needs no person.

## Technical details
- Python 3.11, FastAPI, one static page, its own reader for the Terraform subset used.
- `hclread.py`, `drift.py`, `compliance.py`, `rollout.py`, `pipeline.py`; example modules in `infra/` and a pipeline in `pipelines/ci.yml`. API: `GET /api/estate`, `POST /api/pipeline`, `POST /api/fix`, `POST /api/release`.
- Tests (pytest): parsing, drift, compliance mapping, the gate, each fix and each rollout fault.
- Not included: real `terraform`, AWS, OPA or Argo CD runs. The stage names show where they would sit.

```sh
docker build -t terraform-compliance-rollout-desk . && docker run -p 8080:8080 terraform-compliance-rollout-desk
```
