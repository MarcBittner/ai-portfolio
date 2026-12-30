# Release night gate

Releases that run after hours often depend on someone reading several files by hand. This app reads the five files of one
scheduled release, says go or no-go with the reasons, and writes the Bash script for the release window.

**Live demo: [release-night-gate.demo.tanglement.ai](https://release-night-gate.demo.tanglement.ai)**

The service and its files are synthetic. Nothing is deployed and nothing you paste is stored.

## Try it

The page opens with a blocked release filled in: press **Check the release**, or **Start the tour**.

## What it checks

| File | Blocks | Warns |
|---|---|---|
| JUnit XML | a failed or errored test | skipped tests |
| Trivy JSON | a critical vulnerability with no live waiver | high, or waived |
| `terraform show -json` | a data store destroyed or replaced; an admin or database port open to 0.0.0.0/0 | other destroys |
| Kubernetes YAML | an image with no fixed tag | no limits, no readiness probe, may run as root |
| Databricks job (Jobs API 2.1) | | all-purpose cluster, no retries, no timeout, no failure notice |

A missing file is a blocker. The checks are fixed rules; no model is used.

## Limits

Each check sees only the patterns above. The script is written for review by a person and has not been run against a
real cluster. Security groups written as separate `aws_vpc_security_group_ingress_rule` resources are not read.

## Run it

```
pip install -e ".[dev]"
pytest -q
uvicorn nightgate.api:app --app-dir src --port 8080
```
