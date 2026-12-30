# On-prem AI rollout planner

Turns the answers from a customer discovery call into a starting GPU size, the questions still open,
Kubernetes manifests and proof-of-concept checks for a model platform that runs on the customer's own
hardware.

**Live demo: [onprem-ai-rollout-planner-demo.tanglement.dev](https://onprem-ai-rollout-planner-demo.tanglement.dev)**

The sample customer is invented. The planning figures (tokens a second per GPU, memory overhead, log
space) are assumptions for the demo, not measurements. The manifests are a starting point: image names
are placeholders and they have not been applied to a cluster by the app.

## Try it

1. Press **Start guided tour**.
2. Press **Clear answers**: every missing answer becomes a question and no size is given.
3. Press **Sample customer**, pick a 70B model at fp16 on an L40S with 2 GPUs a node, and build: the
   model does not fit on a node, and the page says so.

## API

`GET /api/sample`, `POST /api/plan` with the same fields, `GET /health`. A wrong value returns 422 and
a `detail` that starts with the field name.

## Run it

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn rollout.api:app
```
