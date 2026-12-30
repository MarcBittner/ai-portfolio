# Suite install preflight

An install or upgrade of Maximo Application Suite 9 depends on the cluster, storage, database, Kafka, certificates and
recovery all being ready. This app takes those answers and returns the blockers, the worker sizing, a go-live plan with
a rollback for each step, and a read-only `oc` check script.

**Live demo: [suite-install-preflight.demo.tanglement.ai](https://suite-install-preflight.demo.tanglement.ai)**

The sites and figures are synthetic. The version lists and sizes are sample rules, not IBM's support matrix. Nothing
you enter is stored.

## Try it

Pick one of the three sites, change any answer and press **Check readiness**, or **Start the tour**.

## Limits

The app checks what you enter; it does not connect to a cluster. The script has not been run against a real cluster.
The checks are fixed rules; no model is used.

## Run it

```
pip install -e ".[dev]"
pytest -q
uvicorn preflight.api:app --app-dir src --port 8080
```
