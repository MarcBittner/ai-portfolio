# Query tier merge gate

A small review step for Terraform changes to a geospatial search service on AWS. It reads the
plan and answers four questions before the change merges: is access still narrow, is stored data
safe, will someone be paged, and does the service hold the expected peak?

**Live demo: [query-tier-gate.demo.tanglement.ai](https://query-tier-gate.demo.tanglement.ai)**

All services, numbers and plans are made up.

## Try it

Press **Take the tour**, or pick a change and press **Run the gate**. Paste your own
`terraform show -json` output (test data only) under **Your own plan**.

## In a pipeline

```yaml
# GitLab
merge-gate:
  script:
    - terraform plan -out=tfplan && terraform show -json tfplan > plan.json
    - PYTHONPATH=src python3 -m querygate.gate plan.json --peak 60 --seconds 1.5 --db-limit 400
```

Exit 0: can merge. 1: blocked. 2: the plan could not be read.

## Limits

It judges only the resource types listed on the page. A service is matched to its task definition
by family name. Values Terraform does not know until apply are not judged.

## Run it

```bash
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn querygate.api:app --port 8080
```
