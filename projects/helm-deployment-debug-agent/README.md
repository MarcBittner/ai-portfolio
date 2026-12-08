# helm-deployment-debug-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![debug screen](docs/screenshot.png)

A debugging assistant for a customer's failing Helm release. Paste the release's values file, the logs and the call notes. It reads the logs, checks every suspicion against the values and the recorded state of the cluster, drafts a values patch, and runs a chart linter and cluster checks over that patch before calling it ready. If the fix is not in the chart, it says so and drafts the case for the product team. A language model writes the update to the customer; it never decides anything.

**Live:** https://helm-deployment-debug-agent.demo.tanglement.ai. All customers and clusters are invented.

## Try it in three minutes

1. Press **1. Healthy install**. The call notes become requirements and risks (each quoting the line it came from), no fault is found, the patch is empty and every check passes.
2. Press **2. Failed upgrade**. The upgrade timed out. The logs show a refused image pull and a volume claim that stays Pending. The diagnosis confirms both against the values and the cluster (the registry credentials were rotated and the storage class was renamed), and finds a third fault no log shows yet: the readiness probe checks the wrong port. The patch fixes all three and the validator passes. Press **Load the customer's own attempt** and **Validate**: their fix does not pass, and the page says which checks still fail.
3. Press **3. Old cluster**. The chart renders an API version the customer's Kubernetes does not have. The patch switches the autoscaler off as a workaround and a product case is opened. The ingress certificate does not exist and only the customer can supply it, so the patch is **not** marked ready.
4. Press **Write**. Choose the customer update or the case for product. The text is labelled with the model tier that wrote it. Open **Eval** for nineteen labelled scenarios.

## Why it is built this way

- Code decides, the model narrates. What is wrong, what the patch is and whether it is ready come from tested functions. The model phrases computed facts, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown and the label says so.
- A log line is a hypothesis. A fault is reported as confirmed only when the values or the cluster state agree. A log that claims something the recorded state does not support stays "unconfirmed", gets no patch, and keeps the release from being called ready.
- A patch is ready only when the validator passes on the text you can see: the text is parsed again and checked, not the object that produced it. You can edit it and re-run the same checks.
- Some problems are not configuration. They get a workaround, an owner and a written case, not a longer pilot.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/helm-deployment-debug-agent
pip install -e ".[dev]"
uvicorn helmdebug.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m helmdebug.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written updates.

## Technical details

- **Chart model** (`chart.py`). A fictional chart with defaults, a schema, a renderer that emits the fields the checks need (Deployment, Service, PersistentVolumeClaim, Ingress, NetworkPolicy, Role, HorizontalPodAutoscaler), and `apply_ops` for set and rename patches. Values are YAML.
- **Linter and cluster checks** (`chart.checks`). Thirteen rules, one row each in the validator table: schema keys (with a did-you-mean rename), probe port against container port, requests against limits, image pull against the registry's secret, storage class, ingress class, ingress certificate, memory limit against the observed 14-day peak plus headroom, requests against the largest free node, egress to the auth service under a default-deny namespace, Role for the service account, and API versions against the cluster's Kubernetes minor. Each failing rule carries evidence lines, an owner and, where one exists, a fix as patch operations.
- **Diagnosis** (`engine.diagnose`). Eleven regex families read the release logs and give hypotheses with line numbers. They are joined with the rule results: confirmed (log and state agree), latent (state says it will fail, no log yet), unconfirmed (log only).
- **Patch** (`engine.generate`). All fixes are applied to the pasted values, dumped as YAML, parsed again and validated. The simulated rollout shows what would be ready or what would fail. Product-owned findings are listed as escalations.
- **Analysis** (`engine.analyze`). Call notes are matched line by line against requirement and risk patterns; every item keeps its `notes:<line>` source. Faults only the customer can fix raise a date risk when the notes mention a deadline or freeze.
- **Model path** (`llm.py`). One call per write-up to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 90, the visitor id forwarded; the tier and label are shown. The guided inputs are identical every time, so the gateway serves them from its cache (their prompts are in `projects/llm-gateway/prewarm.jsonl`). A gateway error, an offline tier or an ungrounded reply falls back to the template.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Nineteen scenarios (a customer plus faults injected by hand, expected causes and ready/blocked written first, including a log that lies and a fault with no log) and seven patch cases (a bad port, the customers' own attempts, broken YAML, a bad quantity, a valid change). Per-cause precision and recall. The gate needs 100% on ready/blocked and on patch cases and 90% on exact causes. The faults are injected by the author, so this checks the logic on known cases, not coverage of real clusters.
- **Limits.** There is no live cluster and no real `helm`: the chart, the renderer and the cluster snapshots are small models of the real thing. The linter is not `helm lint`. The small CPU model can phrase things loosely, which is why its label is always shown.
- **Hosting.** One container, 192 MB, no database, state rebuilt on start. Python 3.11, FastAPI, PyYAML, a single static page.
